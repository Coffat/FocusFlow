"""PDPL / GDPR permanent account deletion (FR-PROFILE-002)."""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

import structlog

from src.account.application.ports.auth_ports import (
    OtpRepositoryPort,
    RefreshTokenRepositoryPort,
)
from src.account.application.ports.payment_ports import PaymentTransactionRepositoryPort
from src.account.application.ports.user_consent_repository_port import UserConsentRepositoryPort
from src.account.application.ports.user_repository_port import UserRepositoryPort
from src.account.domain.exceptions.account_deletion import (
    AccountDeletionBlockedError,
    AccountDeletionForbiddenError,
    AccountDeletionInvalidPasswordError,
    AccountDeletionNotFoundError,
)
from src.account.domain.models.user import CURRENT_PRIVACY_POLICY_VERSION
from src.account.domain.models.user_consent import ConsentPurpose, ConsentSource
from src.account.domain.services.password_hasher import PasswordHasher
from src.account.public_api import AccountDeletedEvent
from src.shared_kernel.application.audit import AuditLogRepositoryPort, emit_audit_event
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork

_logger = structlog.get_logger(__name__)

DELETE_ACCOUNT_OTP_PURPOSE = "delete_account"


class OAuthTokenRevokerPort(Protocol):
    async def revoke_token(self, refresh_token: str) -> bool: ...


def anonymized_email_for(user_id: UUID) -> str:
    digest = hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:24]
    return f"deleted_{digest}@anonymized.focusflow.local"


class DeleteAccountUseCase:
    """Verify password or OTP, revoke OAuth, anonymize PII, purge data, and notify other contexts."""

    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        payment_repo: PaymentTransactionRepositoryPort,
        refresh_token_repo: RefreshTokenRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
        otp_repo: OtpRepositoryPort | None = None,
        consent_repo: UserConsentRepositoryPort | None = None,
        audit_log_repo: AuditLogRepositoryPort | None = None,
        oauth_token_revoker: OAuthTokenRevokerPort | None = None,
        token_decryptor: Callable[[str], str] | None = None,
        scrub_workflows: Callable[[UUID], Awaitable[int]] | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._payment_repo = payment_repo
        self._refresh_token_repo = refresh_token_repo
        self._outbox_repo = outbox_repo
        self._uow = uow
        self._otp_repo = otp_repo
        self._consent_repo = consent_repo
        self._audit_log_repo = audit_log_repo
        self._oauth_token_revoker = oauth_token_revoker
        self._token_decryptor = token_decryptor
        self._scrub_workflows = scrub_workflows

    async def execute(
        self,
        *,
        user_id: UUID,
        current_password: str | None = None,
        otp_code: str | None = None,
        now: datetime | None = None,
    ) -> None:
        effective_now = now or datetime.now(UTC)
        encrypted_tokens_to_revoke: list[str] = []
        auth_method = "password"

        async with self._uow:
            user = await self._user_repo.find_by_id_for_update(user_id)
            if user is None or str(user.email).endswith("@anonymized.focusflow.local"):
                raise AccountDeletionNotFoundError("Tài khoản không tồn tại.")
            if (user.role or "").upper() == "ADMIN":
                raise AccountDeletionForbiddenError("Tài khoản quản trị viên không thể tự xóa.")

            has_password = bool(current_password and current_password.strip())
            has_otp = bool(otp_code and otp_code.strip())
            if not has_password and not has_otp:
                raise AccountDeletionInvalidPasswordError(
                    "Vui lòng nhập mật khẩu hiện tại hoặc mã OTP xác thực."
                )

            if has_otp and not has_password:
                auth_method = "otp"
                if self._otp_repo is None:
                    raise AccountDeletionInvalidPasswordError(
                        "Xác thực bằng OTP chưa sẵn sàng trong hệ thống."
                    )
                is_valid, message, _ = await self._otp_repo.verify_and_consume_otp(
                    purpose=DELETE_ACCOUNT_OTP_PURPOSE,
                    identifier=str(user.email).lower().strip(),
                    user_otp=str(otp_code).strip(),
                )
                if not is_valid:
                    raise AccountDeletionInvalidPasswordError(message)
            else:
                if not PasswordHasher.verify_password(str(current_password), user.password_hash):
                    raise AccountDeletionInvalidPasswordError("Mật khẩu hiện tại không chính xác.")

            if await self._payment_repo.has_pending_for_user(user_id):
                raise AccountDeletionBlockedError(
                    "Còn giao dịch thanh toán đang chờ xử lý. Vui lòng hoàn tất hoặc hủy trước khi xóa."
                )

            get_tokens = getattr(self._user_repo, "get_encrypted_oauth_tokens", None)
            if callable(get_tokens):
                encrypted_tokens_to_revoke = list(await get_tokens(user_id))

            policy_version = (
                getattr(user, "privacy_policy_version", None) or CURRENT_PRIVACY_POLICY_VERSION
            )
            if self._consent_repo is not None:
                for purpose in (
                    ConsentPurpose.TERMS_AND_PRIVACY,
                    ConsentPurpose.ANALYTICS,
                    ConsentPurpose.AI_MEMORY_PERSONALIZATION,
                ):
                    await self._consent_repo.append_consent(
                        user_id=user_id,
                        purpose=purpose,
                        granted=False,
                        policy_version=policy_version,
                        source=ConsentSource.ACCOUNT_DELETED,
                        created_at=effective_now,
                    )

            await self._user_repo.anonymize_and_purge_user(
                user_id,
                anonymized_email=anonymized_email_for(user_id),
                password_hash=PasswordHasher.hash_password(secrets.token_urlsafe(32)),
                deleted_at=effective_now,
            )
            if self._scrub_workflows is not None:
                await self._scrub_workflows(user_id)
            if self._audit_log_repo is not None:
                await self._audit_log_repo.append(
                    action="ACCOUNT_DELETED",
                    resource_type="user",
                    actor_user_id=user_id,
                    target_user_id=user_id,
                    resource_id=str(user_id),
                    metadata_json={"auth_method": auth_method},
                    created_at=effective_now,
                )
            await self._outbox_repo.add_events(
                [AccountDeletedEvent(aggregate_type="User", aggregate_id=user_id, user_id=user_id)]
            )
            await self._uow.commit()

        # Best-effort Google OAuth revocation outside DB transaction; never blocks deletion.
        if (
            encrypted_tokens_to_revoke
            and self._oauth_token_revoker is not None
            and self._token_decryptor is not None
        ):
            for enc_token in encrypted_tokens_to_revoke:
                try:
                    raw_token = self._token_decryptor(enc_token)
                    await self._oauth_token_revoker.revoke_token(raw_token)
                except Exception as exc:
                    _logger.warning(
                        "account_delete_oauth_revoke_failed",
                        user_id=str(user_id),
                        error_type=type(exc).__name__,
                    )

        try:
            await self._refresh_token_repo.revoke_all_for_user(str(user_id))
        except Exception:  # Redis unreachable must not undo the deletion.
            _logger.warning("account_delete_revoke_failed", user_id=str(user_id))

        emit_audit_event(
            "ACCOUNT_DELETED",
            actor_id=str(user_id),
            target_id=str(user_id),
            after={"auth_method": auth_method},
        )
        _logger.info("account_deleted", user_id=str(user_id))

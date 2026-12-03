"""GDPR permanent account deletion (FR-PROFILE-002)."""

from __future__ import annotations

import hashlib
import secrets
from uuid import UUID

import structlog

from src.account.application.ports.auth_ports import RefreshTokenRepositoryPort
from src.account.application.ports.payment_ports import PaymentTransactionRepositoryPort
from src.account.application.ports.user_repository_port import UserRepositoryPort
from src.account.domain.exceptions.account_deletion import (
    AccountDeletionBlockedError,
    AccountDeletionForbiddenError,
    AccountDeletionInvalidPasswordError,
    AccountDeletionNotFoundError,
)
from src.account.domain.services.password_hasher import PasswordHasher
from src.account.public_api import AccountDeletedEvent
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork

_logger = structlog.get_logger(__name__)


def anonymized_email_for(user_id: UUID) -> str:
    digest = hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:24]
    return f"deleted_{digest}@anonymized.focusflow.local"


class DeleteAccountUseCase:
    """Verify password, anonymize PII, purge learner data and notify other contexts."""

    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        payment_repo: PaymentTransactionRepositoryPort,
        refresh_token_repo: RefreshTokenRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._user_repo = user_repo
        self._payment_repo = payment_repo
        self._refresh_token_repo = refresh_token_repo
        self._outbox_repo = outbox_repo
        self._uow = uow

    async def execute(self, *, user_id: UUID, current_password: str) -> None:
        async with self._uow:
            user = await self._user_repo.find_by_id_for_update(user_id)
            if user is None or str(user.email).endswith("@anonymized.focusflow.local"):
                raise AccountDeletionNotFoundError("Tài khoản không tồn tại.")
            if (user.role or "").upper() == "ADMIN":
                raise AccountDeletionForbiddenError("Tài khoản quản trị viên không thể tự xóa.")
            if not PasswordHasher.verify_password(current_password, user.password_hash):
                raise AccountDeletionInvalidPasswordError("Mật khẩu hiện tại không chính xác.")
            if await self._payment_repo.has_pending_for_user(user_id):
                raise AccountDeletionBlockedError(
                    "Còn giao dịch thanh toán đang chờ xử lý. Vui lòng hoàn tất hoặc hủy trước khi xóa."
                )
            await self._user_repo.anonymize_and_purge_user(
                user_id,
                anonymized_email=anonymized_email_for(user_id),
                password_hash=PasswordHasher.hash_password(secrets.token_urlsafe(32)),
            )
            await self._outbox_repo.add_events(
                [AccountDeletedEvent(aggregate_type="User", aggregate_id=user_id, user_id=user_id)]
            )
            await self._uow.commit()
        try:
            await self._refresh_token_repo.revoke_all_for_user(str(user_id))
        except Exception:  # Redis unreachable must not undo the deletion.
            _logger.warning("account_delete_revoke_failed", user_id=str(user_id))
        _logger.info("account_deleted", user_id=str(user_id))

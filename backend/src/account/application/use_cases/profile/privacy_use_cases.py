"""PDPL privacy settings, consent management, AI memory purge, and delete-OTP use cases."""

from __future__ import annotations

from uuid import UUID

from src.account.application.dtos.profile import (
    AcceptConsentsRequestDTO,
    ConsentRecordDTO,
    DeleteAiMemoryResponseDTO,
    PrivacySettingsResponseDTO,
    UpdatePrivacySettingsRequestDTO,
)
from src.account.application.ports.auth_ports import EmailServicePort, OtpRepositoryPort
from src.account.application.ports.learner_memory_repository_port import (
    LearnerMemoryRepositoryPort,
)
from src.account.application.ports.user_consent_repository_port import UserConsentRepositoryPort
from src.account.application.ports.user_repository_port import UserRepositoryPort
from src.account.domain.exceptions.auth_exceptions import RateLimitError
from src.account.domain.models.user import CURRENT_PRIVACY_POLICY_VERSION
from src.account.domain.models.user_consent import (
    ConsentPurpose,
    ConsentSource,
    UserConsentRecord,
)
from src.shared_kernel.application.audit import AuditLogRepositoryPort, emit_audit_event
from src.shared_kernel.application.uow import AsyncUnitOfWork

DELETE_ACCOUNT_OTP_PURPOSE = "delete_account"


def _to_consent_dto(record: UserConsentRecord) -> ConsentRecordDTO:
    return ConsentRecordDTO(
        id=str(record.id),
        purpose=record.purpose.value,
        granted=record.granted,
        policy_version=record.policy_version,
        source=record.source.value,
        created_at=record.created_at,
    )


def _build_privacy_response(
    user: object, history: list[UserConsentRecord]
) -> PrivacySettingsResponseDTO:
    age_verified = bool(getattr(user, "age_verified_16_plus", False))
    policy_version = getattr(user, "privacy_policy_version", None)
    return PrivacySettingsResponseDTO(
        learner_memory_enabled=bool(getattr(user, "learner_memory_enabled", True)),
        analytics_consent_enabled=bool(getattr(user, "analytics_consent_enabled", False)),
        processing_restricted=bool(getattr(user, "processing_restricted", False)),
        age_verified_16_plus=age_verified,
        privacy_policy_version=policy_version,
        requires_consent=(not age_verified) or (not policy_version),
        consent_history=[_to_consent_dto(item) for item in history],
    )


class GetPrivacySettingsUseCase:
    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        consent_repo: UserConsentRepositoryPort,
    ) -> None:
        self._user_repo = user_repo
        self._consent_repo = consent_repo

    async def execute(self, *, user_id: UUID) -> PrivacySettingsResponseDTO:
        user = await self._user_repo.find_by_id(user_id)
        if user is None:
            raise ValueError("Không tìm thấy tài khoản người dùng.")
        history = await self._consent_repo.list_by_user_id(user_id, limit=100)
        return _build_privacy_response(user, history)


class UpdatePrivacySettingsUseCase:
    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        consent_repo: UserConsentRepositoryPort,
        uow: AsyncUnitOfWork,
        audit_log_repo: AuditLogRepositoryPort | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._consent_repo = consent_repo
        self._uow = uow
        self._audit_log_repo = audit_log_repo

    async def execute(
        self,
        *,
        user_id: UUID,
        request: UpdatePrivacySettingsRequestDTO,
        ip_hash: str | None = None,
        user_agent: str | None = None,
    ) -> PrivacySettingsResponseDTO:
        async with self._uow:
            user = await self._user_repo.find_by_id_for_update(user_id)
            if user is None:
                raise ValueError("Không tìm thấy tài khoản người dùng.")
            policy_version = (
                getattr(user, "privacy_policy_version", None) or CURRENT_PRIVACY_POLICY_VERSION
            )

            changes: dict[str, bool] = {}
            consents_to_record: list[tuple[ConsentPurpose, bool]] = []
            if request.learner_memory_enabled is not None:
                changes["learner_memory_enabled"] = request.learner_memory_enabled
                consents_to_record.append(
                    (ConsentPurpose.AI_MEMORY_PERSONALIZATION, request.learner_memory_enabled)
                )
            if request.analytics_consent_enabled is not None:
                changes["analytics_consent_enabled"] = request.analytics_consent_enabled
                consents_to_record.append(
                    (ConsentPurpose.ANALYTICS, request.analytics_consent_enabled)
                )
            if request.processing_restricted is not None:
                changes["processing_restricted"] = request.processing_restricted
                consents_to_record.append(
                    (ConsentPurpose.PROCESSING_RESTRICTION, request.processing_restricted)
                )

            updated = await self._user_repo.update_privacy_settings(
                user_id,
                learner_memory_enabled=request.learner_memory_enabled,
                analytics_consent_enabled=request.analytics_consent_enabled,
                processing_restricted=request.processing_restricted,
            )
            for purpose, granted in consents_to_record:
                await self._consent_repo.append_consent(
                    user_id=user_id,
                    purpose=purpose,
                    granted=granted,
                    policy_version=policy_version,
                    source=ConsentSource.PRIVACY_SETTINGS,
                    ip_hash=ip_hash,
                    user_agent=user_agent,
                )
            if self._audit_log_repo is not None and changes:
                await self._audit_log_repo.append(
                    action="USER_PRIVACY_SETTINGS_UPDATED",
                    resource_type="user_privacy",
                    actor_user_id=user_id,
                    target_user_id=user_id,
                    resource_id=str(user_id),
                    metadata_json=changes,
                )
            history = await self._consent_repo.list_by_user_id(user_id, limit=100)
            await self._uow.commit()

        if changes:
            emit_audit_event(
                "USER_PRIVACY_SETTINGS_UPDATED",
                actor_id=str(user_id),
                target_id=str(user_id),
                after=changes,
            )
        return _build_privacy_response(updated or user, history)


class AcceptConsentsUseCase:
    """Record required terms/privacy & age 16+ consent (e.g., for new Google SSO accounts)."""

    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        consent_repo: UserConsentRepositoryPort,
        uow: AsyncUnitOfWork,
        audit_log_repo: AuditLogRepositoryPort | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._consent_repo = consent_repo
        self._uow = uow
        self._audit_log_repo = audit_log_repo

    async def execute(
        self,
        *,
        user_id: UUID,
        request: AcceptConsentsRequestDTO,
        ip_hash: str | None = None,
        user_agent: str | None = None,
    ) -> PrivacySettingsResponseDTO:
        if request.terms_privacy_accepted is not True:
            raise ValueError("Bạn phải đồng ý Điều khoản sử dụng và Chính sách bảo mật.")
        if request.age_confirmed_16_plus is not True:
            raise ValueError(
                "Bạn phải xác nhận từ đủ 16 tuổi trở lên để sử dụng FocusFlow theo PDPL."
            )
        policy_version = (request.policy_version or CURRENT_PRIVACY_POLICY_VERSION).strip()[:32]

        async with self._uow:
            user = await self._user_repo.find_by_id_for_update(user_id)
            if user is None:
                raise ValueError("Không tìm thấy tài khoản người dùng.")

            updated = await self._user_repo.update_privacy_settings(
                user_id,
                analytics_consent_enabled=request.analytics_consent,
                age_verified_16_plus=True,
                privacy_policy_version=policy_version,
            )
            for purpose, granted in (
                (ConsentPurpose.TERMS_AND_PRIVACY, True),
                (ConsentPurpose.AGE_CONFIRMATION_16_PLUS, True),
                (ConsentPurpose.ANALYTICS, request.analytics_consent),
            ):
                await self._consent_repo.append_consent(
                    user_id=user_id,
                    purpose=purpose,
                    granted=granted,
                    policy_version=policy_version,
                    source=ConsentSource.PRIVACY_SETTINGS,
                    ip_hash=ip_hash,
                    user_agent=user_agent,
                )
            if self._audit_log_repo is not None:
                await self._audit_log_repo.append(
                    action="USER_CONSENTS_ACCEPTED",
                    resource_type="user_consent",
                    actor_user_id=user_id,
                    target_user_id=user_id,
                    resource_id=str(user_id),
                    metadata_json={
                        "policy_version": policy_version,
                        "analytics_consent": request.analytics_consent,
                    },
                )
            history = await self._consent_repo.list_by_user_id(user_id, limit=100)
            await self._uow.commit()

        emit_audit_event(
            "USER_CONSENTS_ACCEPTED",
            actor_id=str(user_id),
            target_id=str(user_id),
            after={
                "policy_version": policy_version,
                "analytics_consent": request.analytics_consent,
            },
        )
        return _build_privacy_response(updated or user, history)


class PurgeAiMemoryUseCase:
    """Immediately hard-delete learner memory items and concept masteries (PDPL right to erasure)."""

    def __init__(
        self,
        *,
        learner_memory_repo: LearnerMemoryRepositoryPort,
        uow: AsyncUnitOfWork,
        audit_log_repo: AuditLogRepositoryPort | None = None,
    ) -> None:
        self._learner_memory_repo = learner_memory_repo
        self._uow = uow
        self._audit_log_repo = audit_log_repo

    async def execute(self, *, user_id: UUID) -> DeleteAiMemoryResponseDTO:
        async with self._uow:
            (
                deleted_memories,
                deleted_masteries,
            ) = await self._learner_memory_repo.purge_all_for_user(user_id)
            if self._audit_log_repo is not None:
                await self._audit_log_repo.append(
                    action="USER_AI_MEMORY_PURGED",
                    resource_type="learner_memory",
                    actor_user_id=user_id,
                    target_user_id=user_id,
                    resource_id=str(user_id),
                    metadata_json={
                        "deleted_memory_items": deleted_memories,
                        "deleted_concept_masteries": deleted_masteries,
                    },
                )
            await self._uow.commit()

        emit_audit_event(
            "USER_AI_MEMORY_PURGED",
            actor_id=str(user_id),
            target_id=str(user_id),
            after={
                "deleted_memory_items": deleted_memories,
                "deleted_concept_masteries": deleted_masteries,
            },
        )
        return DeleteAiMemoryResponseDTO(
            deleted_memory_items=deleted_memories,
            deleted_concept_masteries=deleted_masteries,
        )


class RequestDeleteAccountOtpUseCase:
    """Send a 6-digit OTP to authenticated user's email for passwordless/Google SSO account deletion."""

    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        otp_repo: OtpRepositoryPort,
        email_service: EmailServicePort,
    ) -> None:
        self._user_repo = user_repo
        self._otp_repo = otp_repo
        self._email_service = email_service

    async def execute(self, *, user_id: UUID) -> str:
        user = await self._user_repo.find_by_id(user_id)
        if user is None or str(user.email).endswith("@anonymized.focusflow.local"):
            raise ValueError("Không tìm thấy tài khoản người dùng.")
        clean_email = str(user.email).lower().strip()
        cooldown = await self._otp_repo.get_cooldown_remaining(
            DELETE_ACCOUNT_OTP_PURPOSE, clean_email
        )
        if cooldown and cooldown > 0:
            raise RateLimitError(f"Vui lòng đợi {cooldown} giây trước khi yêu cầu gửi lại mã OTP.")
        otp_code = self._otp_repo.generate_otp()
        await self._otp_repo.save_otp(
            DELETE_ACCOUNT_OTP_PURPOSE,
            clean_email,
            otp_code,
            {"user_id": str(user_id)},
        )
        await self._email_service.send_otp_email(clean_email, otp_code, DELETE_ACCOUNT_OTP_PURPOSE)
        return "Mã xác thực OTP xóa tài khoản đã được gửi đến email của bạn."

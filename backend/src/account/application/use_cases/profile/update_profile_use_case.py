from uuid import UUID

from src.account.application.dtos.profile import (
    LearnerSrlProfileDTO,
    ProfileResponseDTO,
    UpdateProfileRequestDTO,
)
from src.account.application.ports.learner_profile_repository_port import (
    LearnerProfileRecordDTO,
    LearnerProfileRepositoryPort,
)
from src.account.application.ports.user_repository_port import UserRepositoryPort
from src.account.application.use_cases.profile.aggregate_srl_profile_use_case import (
    COLD_START_MIN_SESSIONS,
)
from src.shared_kernel.application.uow import AsyncUnitOfWork


def _to_srl_profile_dto(record: LearnerProfileRecordDTO | None) -> LearnerSrlProfileDTO:
    if record is None or record.is_cold_start:
        return LearnerSrlProfileDTO(
            total_completed_sessions=record.total_completed_sessions if record is not None else 0,
            is_cold_start=True,
            min_sessions_required=COLD_START_MIN_SESSIONS,
            optimal_focus_duration_mins=None,
            estimation_bias_factor=None,
            weekly_completion_rate=float(record.weekly_completion_rate)
            if record is not None
            else 0.0,
            peak_productivity_slots=[],
            last_aggregated_at=record.last_aggregated_at if record is not None else None,
        )

    return LearnerSrlProfileDTO(
        total_completed_sessions=record.total_completed_sessions,
        is_cold_start=False,
        min_sessions_required=COLD_START_MIN_SESSIONS,
        optimal_focus_duration_mins=record.optimal_focus_duration_mins,
        estimation_bias_factor=float(record.estimation_bias_factor),
        weekly_completion_rate=float(record.weekly_completion_rate),
        peak_productivity_slots=list(record.peak_productivity_slots),
        last_aggregated_at=record.last_aggregated_at,
    )


class UpdateProfileUseCase:
    """Updates learner profile information (full_name and IANA timezone)."""

    def __init__(
        self,
        user_repo: UserRepositoryPort,
        uow: AsyncUnitOfWork,
        learner_profile_repo: LearnerProfileRepositoryPort | None = None,
    ) -> None:
        self.user_repo = user_repo
        self.uow = uow
        self.learner_profile_repo = learner_profile_repo

    async def _load_srl_profile(self, user_id: UUID) -> LearnerSrlProfileDTO | None:
        if self.learner_profile_repo is None:
            return None
        record = await self.learner_profile_repo.get_by_user_id(user_id)
        return _to_srl_profile_dto(record)

    async def execute(self, user_id: UUID, dto: UpdateProfileRequestDTO) -> ProfileResponseDTO:
        user = await self.user_repo.find_by_id(user_id)
        if not user:
            raise ValueError("Không tìm thấy tài khoản người dùng.")

        async with self.uow:
            updated_user = await self.user_repo.update_profile(
                user_id=user_id,
                full_name=dto.full_name,
                timezone=dto.timezone,
            )
            await self.uow.commit()

        target_user = updated_user or user
        srl_profile = await self._load_srl_profile(user_id)
        return ProfileResponseDTO(
            id=str(target_user.id),
            email=target_user.email,
            full_name=dto.full_name,
            timezone=dto.timezone,
            role=target_user.role,
            tier=target_user.tier,
            premium_expires_at=getattr(target_user, "premium_expires_at", None),
            created_at=(
                target_user.created_at.isoformat()
                if hasattr(target_user.created_at, "isoformat")
                else str(target_user.created_at)
            ),
            srl_profile=srl_profile,
            requires_consent=(
                not bool(getattr(target_user, "age_verified_16_plus", False))
                or not getattr(target_user, "privacy_policy_version", None)
            ),
            learner_memory_enabled=bool(getattr(target_user, "learner_memory_enabled", True)),
            analytics_consent_enabled=bool(
                getattr(target_user, "analytics_consent_enabled", False)
            ),
            processing_restricted=bool(getattr(target_user, "processing_restricted", False)),
            age_verified_16_plus=bool(getattr(target_user, "age_verified_16_plus", False)),
            privacy_policy_version=getattr(target_user, "privacy_policy_version", None),
        )

    async def get_profile(self, user_id: UUID) -> ProfileResponseDTO:
        user = await self.user_repo.find_by_id(user_id)
        if not user:
            raise ValueError("Không tìm thấy tài khoản người dùng.")
        srl_profile = await self._load_srl_profile(user_id)
        return ProfileResponseDTO(
            id=str(user.id),
            email=user.email,
            full_name=user.full_name,
            timezone=user.timezone,
            role=user.role,
            tier=user.tier,
            premium_expires_at=getattr(user, "premium_expires_at", None),
            created_at=(
                user.created_at.isoformat()
                if hasattr(user.created_at, "isoformat")
                else str(user.created_at)
            ),
            srl_profile=srl_profile,
            requires_consent=(
                not bool(getattr(user, "age_verified_16_plus", False))
                or not getattr(user, "privacy_policy_version", None)
            ),
            learner_memory_enabled=bool(getattr(user, "learner_memory_enabled", True)),
            analytics_consent_enabled=bool(getattr(user, "analytics_consent_enabled", False)),
            processing_restricted=bool(getattr(user, "processing_restricted", False)),
            age_verified_16_plus=bool(getattr(user, "age_verified_16_plus", False)),
            privacy_policy_version=getattr(user, "privacy_policy_version", None),
        )


class GetProfileUseCase:
    """Retrieves current learner profile."""

    def __init__(
        self,
        user_repo: UserRepositoryPort,
        learner_profile_repo: LearnerProfileRepositoryPort | None = None,
    ) -> None:
        self.user_repo = user_repo
        self.learner_profile_repo = learner_profile_repo

    async def execute(self, user_id: UUID) -> ProfileResponseDTO:
        user = await self.user_repo.find_by_id(user_id)
        if not user:
            raise ValueError("Không tìm thấy tài khoản người dùng.")
        srl_profile: LearnerSrlProfileDTO | None = None
        if self.learner_profile_repo is not None:
            record = await self.learner_profile_repo.get_by_user_id(user_id)
            srl_profile = _to_srl_profile_dto(record)
        return ProfileResponseDTO(
            id=str(user.id),
            email=user.email,
            full_name=user.full_name,
            timezone=user.timezone,
            role=user.role,
            tier=user.tier,
            premium_expires_at=getattr(user, "premium_expires_at", None),
            created_at=(
                user.created_at.isoformat()
                if hasattr(user.created_at, "isoformat")
                else str(user.created_at)
            ),
            srl_profile=srl_profile,
            requires_consent=(
                not bool(getattr(user, "age_verified_16_plus", False))
                or not getattr(user, "privacy_policy_version", None)
            ),
            learner_memory_enabled=bool(getattr(user, "learner_memory_enabled", True)),
            analytics_consent_enabled=bool(getattr(user, "analytics_consent_enabled", False)),
            processing_restricted=bool(getattr(user, "processing_restricted", False)),
            age_verified_16_plus=bool(getattr(user, "age_verified_16_plus", False)),
            privacy_policy_version=getattr(user, "privacy_policy_version", None),
        )

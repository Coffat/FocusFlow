from typing import Any
from uuid import UUID

from src.account.application.dtos.profile import (
    LearnerSrlProfileDTO,
    NotificationPreferencesDTO,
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


def _to_notification_preferences_dto(user: Any) -> NotificationPreferencesDTO:
    raw = getattr(user, "notification_preferences", None)
    if not isinstance(raw, dict):
        return NotificationPreferencesDTO()
    return NotificationPreferencesDTO(
        overdue_task_alerts=bool(raw.get("overdue_task_alerts", True)),
        dormant_roadmap_reminders=bool(raw.get("dormant_roadmap_reminders", True)),
    )


class UpdateProfileUseCase:
    """Updates learner profile information (full_name, IANA timezone, notification_preferences)."""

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
            raise ValueError(f"User not found: {user_id}")

        prefs_payload = (
            dto.notification_preferences.model_dump()
            if dto.notification_preferences is not None
            else None
        )

        async with self.uow:
            if prefs_payload is not None:
                updated_user = await self.user_repo.update_profile(
                    user_id=user_id,
                    full_name=dto.full_name,
                    timezone=dto.timezone,
                    notification_preferences=prefs_payload,
                )
            else:
                updated_user = await self.user_repo.update_profile(
                    user_id=user_id,
                    full_name=dto.full_name,
                    timezone=dto.timezone,
                )
            await self.uow.commit()

        target_user = updated_user or user
        srl_profile = await self._load_srl_profile(user_id)
        resolved_prefs = (
            dto.notification_preferences
            if dto.notification_preferences is not None
            else _to_notification_preferences_dto(target_user)
        )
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
            notification_preferences=resolved_prefs,
        )

    async def get_profile(self, user_id: UUID) -> ProfileResponseDTO:
        user = await self.user_repo.find_by_id(user_id)
        if not user:
            raise ValueError(f"User not found: {user_id}")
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
            notification_preferences=_to_notification_preferences_dto(user),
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
            raise ValueError(f"User not found: {user_id}")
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
            notification_preferences=_to_notification_preferences_dto(user),
        )

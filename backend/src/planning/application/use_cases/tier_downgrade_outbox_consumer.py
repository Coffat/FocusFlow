from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from src.evaluation.public_api import ScheduleChangeLogPort
from src.planning.application.ports.planning_repository_ports import (
    OfficialScheduleRepositoryPort,
    RoadmapRepositoryPort,
)
from src.planning.application.services.repo_lock import call_for_update
from src.planning.domain.models.roadmap import (
    FREE_MAX_ACTIVE_ROADMAPS,
    RoadmapStatus,
    select_roadmaps_to_pause_for_edf,
)
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork


class HandleUserDowngradedToFreeEventUseCase:
    """Idempotent Planning Outbox consumer enforcing EDF active cap on tier downgrade (UC-ACC-10, BR-DOWN-01/02)."""

    EVENT_TYPE: str = "UserDowngradedToFreeEvent"
    CONSUMER_NAME: str = "planning.user_downgraded_edf_consumer"
    DEFAULT_CHANGE_LOG_REASON: str = "Tự động tạm dừng bớt lộ trình để ưu tiên mục tiêu gần hạn hơn khi gói dịch vụ chuyển về miễn phí"

    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
        schedule_change_log_port: ScheduleChangeLogPort | None = None,
        schedule_repo: OfficialScheduleRepositoryPort | None = None,
    ) -> None:
        self._roadmap_repo = roadmap_repo
        self._outbox_repo = outbox_repo
        self._uow = uow
        self._change_log_port = schedule_change_log_port
        self._schedule_repo = schedule_repo

    async def execute(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        max_active_roadmaps: int = FREE_MAX_ACTIVE_ROADMAPS,
        expired_at: datetime | None = None,
        now: datetime | None = None,
    ) -> int:
        effective_now = now or datetime.now(UTC)
        effective_max_active = max(0, int(max_active_roadmaps))

        async with self._uow:
            if await self._outbox_repo.is_event_processed(event_id, self.CONSUMER_NAME):
                return 0

            active_roadmaps = await call_for_update(
                self._roadmap_repo.list_by_user_id,
                user_id,
                status=RoadmapStatus.ACTIVE.value,
            )
            active_only = [r for r in active_roadmaps if r.status == RoadmapStatus.ACTIVE]
            excess_roadmaps = select_roadmaps_to_pause_for_edf(
                active_only,
                max_active=effective_max_active,
            )

            paused_count = 0
            for roadmap in excess_roadmaps:
                # BUSR-07: EDF tier-downgrade pause never increments reschedule_count / weekly_reschedule_used
                roadmap.pause(effective_now)
                await self._roadmap_repo.save(roadmap)
                paused_count += 1

                if self._change_log_port is not None:
                    schedule_id = None
                    if self._schedule_repo is not None:
                        schedule = await self._schedule_repo.get_by_roadmap_id(roadmap.id)
                        if schedule is not None:
                            schedule_id = schedule.id

                    diff_payload: dict[str, Any] = {
                        "reason": "premium_expired_edf",
                        "counts_toward_budget": False,
                        "max_active_roadmaps": effective_max_active,
                    }
                    if expired_at is not None:
                        diff_payload["expired_at"] = expired_at.isoformat()

                    await self._change_log_port.record_change_log(
                        roadmap_id=roadmap.id,
                        schedule_id=schedule_id,
                        trigger_type="TIER_DOWNGRADE_EDF",
                        reason=self.DEFAULT_CHANGE_LOG_REASON,
                        affected_tasks_count=0,
                        total_shifted_minutes=0,
                        diff_payload=diff_payload,
                        now=effective_now,
                    )

            await self._outbox_repo.mark_event_processed(event_id, self.CONSUMER_NAME)
            await self._uow.commit()
            return paused_count

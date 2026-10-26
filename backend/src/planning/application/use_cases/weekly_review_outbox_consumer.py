from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from src.planning.application.ports.planning_repository_ports import RoadmapRepositoryPort
from src.planning.application.services.repo_lock import call_for_update
from src.planning.domain.models.roadmap import RoadmapStatus
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork


class HandleWeeklyReviewCompletedEventUseCase:
    """Idempotent Planning Outbox consumer resetting `weekly_reschedule_used = 0` on Weekly Review completion (FR-REPORT-002)."""

    EVENT_TYPE: str = "WeeklyReviewCompleted"
    CONSUMER_NAME: str = "planning.weekly_review_completed_consumer"

    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._roadmap_repo = roadmap_repo
        self._outbox_repo = outbox_repo
        self._uow = uow

    async def execute(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        now: datetime | None = None,
    ) -> int:
        effective_now = now or datetime.now(UTC)

        async with self._uow:
            if await self._outbox_repo.is_event_processed(event_id, self.CONSUMER_NAME):
                return 0

            reset_count = 0
            if roadmap_id is not None:
                roadmap = await call_for_update(
                    self._roadmap_repo.get_by_id_for_user,
                    roadmap_id,
                    user_id,
                )
                if roadmap is not None:
                    roadmap.reset_weekly_reschedule_budget(effective_now)
                    await self._roadmap_repo.save(roadmap)
                    reset_count = 1
            else:
                active_roadmaps = await call_for_update(
                    self._roadmap_repo.list_by_user_id,
                    user_id,
                    status=RoadmapStatus.ACTIVE.value,
                )
                for roadmap in active_roadmaps:
                    roadmap.reset_weekly_reschedule_budget(effective_now)
                    await self._roadmap_repo.save(roadmap)
                    reset_count += 1

            await self._outbox_repo.mark_event_processed(event_id, self.CONSUMER_NAME)
            await self._uow.commit()
            return reset_count

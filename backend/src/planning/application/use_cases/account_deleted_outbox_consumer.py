from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from uuid import UUID

from src.planning.application.ports.planning_repository_ports import (
    GoalRepositoryPort,
    RoadmapRepositoryPort,
)
from src.planning.application.services.repo_lock import call_for_update
from src.planning.domain.models.roadmap import RoadmapStatus
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork


class HandleAccountDeletedEventUseCase:
    """Idempotent Outbox consumer archiving roadmaps/goals and purging personal content (PDPL)."""

    EVENT_TYPE: str = "AccountDeletedEvent"
    CONSUMER_NAME: str = "planning.account_deleted_archive_consumer"

    def __init__(
        self,
        *,
        goal_repo: GoalRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
        purge_knowledge_sources: Callable[[UUID], Awaitable[int]] | None = None,
        scrub_proposals_and_goals: Callable[[UUID], Awaitable[int]] | None = None,
        scrub_workflows: Callable[[UUID], Awaitable[int]] | None = None,
    ) -> None:
        self._goal_repo = goal_repo
        self._roadmap_repo = roadmap_repo
        self._outbox_repo = outbox_repo
        self._uow = uow
        self._purge_knowledge_sources = purge_knowledge_sources
        self._scrub_proposals_and_goals = scrub_proposals_and_goals
        self._scrub_workflows = scrub_workflows

    async def execute(self, *, event_id: UUID, user_id: UUID, now: datetime | None = None) -> int:
        effective_now = now or datetime.now(UTC)
        async with self._uow:
            if await self._outbox_repo.is_event_processed(event_id, self.CONSUMER_NAME):
                return 0
            roadmaps = await call_for_update(self._roadmap_repo.list_by_user_id, user_id)
            archived = 0
            for roadmap in roadmaps:
                if roadmap.status in (RoadmapStatus.ARCHIVED, RoadmapStatus.COMPLETED):
                    continue
                roadmap.archive(effective_now)
                await self._roadmap_repo.save(roadmap)
                goal = await self._goal_repo.get_by_id(roadmap.goal_id)
                if goal is not None:
                    goal.archive(effective_now)
                    await self._goal_repo.save(goal)
                archived += 1
            if self._purge_knowledge_sources is not None:
                await self._purge_knowledge_sources(user_id)
            if self._scrub_proposals_and_goals is not None:
                await self._scrub_proposals_and_goals(user_id)
            if self._scrub_workflows is not None:
                await self._scrub_workflows(user_id)
            await self._outbox_repo.mark_event_processed(event_id, self.CONSUMER_NAME)
            await self._uow.commit()
            return archived

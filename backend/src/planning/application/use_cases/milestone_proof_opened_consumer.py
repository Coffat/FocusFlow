"""Planning consumer of `MilestoneProofOpened`: marks the milestone as awaiting its verdict."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from src.planning.application.ports.planning_repository_ports import (
    MilestoneRepositoryPort,
    RoadmapRepositoryPort,
)
from src.planning.public_api import MILESTONE_PROOF_OPENED_EVENT_TYPE
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork


class HandleMilestoneProofOpenedEventUseCase:
    """Idempotent: moves `milestones.proof_status` to PENDING_REVIEW (SRS UC-20)."""

    EVENT_TYPE: str = MILESTONE_PROOF_OPENED_EVENT_TYPE
    CONSUMER_NAME: str = "planning.milestone_proof_opened_consumer"

    def __init__(
        self,
        *,
        milestone_repo: MilestoneRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._milestone_repo = milestone_repo
        self._roadmap_repo = roadmap_repo
        self._outbox_repo = outbox_repo
        self._uow = uow

    async def execute(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        milestone_id: UUID,
        opened_at: datetime,
        now: datetime | None = None,
    ) -> bool:
        """Returns True when the milestone moved to PENDING_REVIEW."""
        effective_now = now or datetime.now(UTC)
        async with self._uow:
            if await self._outbox_repo.is_event_processed(event_id, self.CONSUMER_NAME):
                return False
            changed = False
            milestone = await self._milestone_repo.get_by_id(milestone_id)
            # Defense in depth: the milestone must belong to a roadmap owned by the event's user.
            if (
                milestone is not None
                and (await self._roadmap_repo.get_by_id_for_user(milestone.roadmap_id, user_id))
                is not None
            ):
                changed = milestone.record_proof_opened(opened_at=opened_at, now=effective_now)
                if changed:
                    await self._milestone_repo.save_proof_status(milestone)
            await self._outbox_repo.mark_event_processed(event_id, self.CONSUMER_NAME)
            await self._uow.commit()
            return changed

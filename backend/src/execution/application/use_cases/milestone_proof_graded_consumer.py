"""Execution consumer of `MilestoneProofGraded`: verifies the milestone's Key Takeaways (UC-20)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from src.execution.application.ports.study_session_repository_port import (
    StudySessionRepositoryPort,
)
from src.execution.public_api import MILESTONE_PROOF_GRADED_EVENT_TYPE
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork


class HandleMilestoneProofGradedEventUseCase:
    """Idempotent: moves takeaways out of PENDING_PROVE and records AI alignment flags."""

    EVENT_TYPE: str = MILESTONE_PROOF_GRADED_EVENT_TYPE
    CONSUMER_NAME: str = "execution.milestone_proof_graded_consumer"

    def __init__(
        self,
        *,
        study_session_repo: StudySessionRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repo = study_session_repo
        self._outbox_repo = outbox_repo
        self._uow = uow

    async def execute(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        milestone_id: UUID,
        passed: bool,
        takeaway_alignment: Mapping[str, str] | None = None,
        now: datetime | None = None,
    ) -> int:
        """Returns the number of takeaways whose verification changed."""
        effective_now = now or datetime.now(UTC)
        alignment = {str(k): str(v) for k, v in (takeaway_alignment or {}).items()}
        async with self._uow:
            if await self._outbox_repo.is_event_processed(event_id, self.CONSUMER_NAME):
                return 0
            changed = 0
            for note in await self._repo.list_takeaways_for_milestone(user_id, milestone_id):
                if note.record_prove_verdict(
                    passed=passed,
                    alignment_flag=alignment.get(str(note.id)),
                    now=effective_now,
                ):
                    await self._repo.upsert_study_note(note)
                    changed += 1
            await self._outbox_repo.mark_event_processed(event_id, self.CONSUMER_NAME)
            await self._uow.commit()
            return changed

from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID

from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork


class HandleAccountDeletedEvaluationUseCase:
    """Idempotent Outbox consumer purging reviews, proofs, and pause records (PDPL)."""

    EVENT_TYPE: str = "AccountDeletedEvent"
    CONSUMER_NAME: str = "evaluation.account_deleted_purge_consumer"

    def __init__(
        self,
        *,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
        purge_user_evaluation_data: Callable[[UUID], Awaitable[int]],
    ) -> None:
        self._outbox_repo = outbox_repo
        self._uow = uow
        self._purge_user_evaluation_data = purge_user_evaluation_data

    async def execute(self, *, event_id: UUID, user_id: UUID) -> int:
        async with self._uow:
            if await self._outbox_repo.is_event_processed(event_id, self.CONSUMER_NAME):
                return 0
            deleted_count = await self._purge_user_evaluation_data(user_id)
            await self._outbox_repo.mark_event_processed(event_id, self.CONSUMER_NAME)
            await self._uow.commit()
            return deleted_count

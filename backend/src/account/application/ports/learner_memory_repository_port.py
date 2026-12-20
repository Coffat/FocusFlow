from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from src.account.domain.models.learner_memory import (
    LearnerConceptMastery,
    LearnerMemoryItem,
)


class LearnerMemoryRepositoryPort(Protocol):
    async def list_active(self, user_id: UUID) -> list[LearnerMemoryItem]: ...

    async def get_owned(self, memory_id: UUID, user_id: UUID) -> LearnerMemoryItem | None: ...

    async def save(self, item: LearnerMemoryItem) -> LearnerMemoryItem: ...

    async def has_rejected_key(self, user_id: UUID, memory_key: str) -> bool: ...

    async def reset_profile(self, user_id: UUID) -> None: ...

    async def purge_all_for_user(self, user_id: UUID) -> tuple[int, int]:
        """Hard-delete learner memory items and concept masteries; return (memories, masteries)."""
        ...

    async def list_concept_masteries(
        self,
        user_id: UUID,
        concept_keys: Sequence[str] | None = None,
    ) -> list[LearnerConceptMastery]: ...

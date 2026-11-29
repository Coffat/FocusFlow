"""Domain events emitted by Evaluation Bounded Context."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from src.shared_kernel.domain.events import DomainEvent

__all__ = ["WeeklyReviewCompletedEvent"]


@dataclass(frozen=True, kw_only=True)
class WeeklyReviewCompletedEvent(DomainEvent):
    """Persisted to transactional outbox when a Weekly Review completes (FR-REPORT-002)."""

    user_id: UUID
    roadmap_id: UUID | None = None
    aggregate_type: str = "AIReview"
    override_event_type: str = "WeeklyReviewCompleted"

    @property
    def event_type(self) -> str:
        return self.override_event_type

    def to_payload(self) -> dict[str, Any]:
        return {
            "user_id": str(self.user_id),
            "roadmap_id": str(self.roadmap_id) if self.roadmap_id is not None else None,
        }

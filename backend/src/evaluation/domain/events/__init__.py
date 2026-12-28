"""Domain events emitted by Evaluation Bounded Context."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from src.shared_kernel.domain.events import DomainEvent

__all__ = [
    "MilestoneProofGradedEvent",
    "MilestoneProofOpenedEvent",
    "WeeklyReviewCompletedEvent",
]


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


@dataclass(frozen=True, kw_only=True)
class MilestoneProofOpenedEvent(DomainEvent):
    """Persisted to the outbox when a Prove Mode attempt is created and awaits grading (UC-20).

    Consumer: planning moves `milestones.proof_status` to PENDING_REVIEW.
    """

    user_id: UUID
    milestone_id: UUID
    proof_id: UUID
    opened_at: datetime
    aggregate_type: str = "MilestoneProof"
    override_event_type: str = "MilestoneProofOpened"

    @property
    def event_type(self) -> str:
        return self.override_event_type

    def to_payload(self) -> dict[str, Any]:
        return {
            "user_id": str(self.user_id),
            "milestone_id": str(self.milestone_id),
            "proof_id": str(self.proof_id),
            "opened_at": self.opened_at.isoformat(),
        }


@dataclass(frozen=True, kw_only=True)
class MilestoneProofGradedEvent(DomainEvent):
    """Persisted to the outbox when a Prove Mode attempt is graded (UC-20).

    Consumers: planning sets `milestones.proof_status`; execution updates the milestone's Key
    Takeaways (`verification_status`, `alignment_flag`).
    """

    user_id: UUID
    milestone_id: UUID
    roadmap_id: UUID | None = None
    proof_id: UUID
    passed: bool
    score: int
    attempt_no: int = 1
    mistake_categories: tuple[str, ...] = ()
    # note_id (str) -> alignment flag
    takeaway_alignment: tuple[tuple[str, str], ...] = ()
    aggregate_type: str = "MilestoneProof"
    override_event_type: str = "MilestoneProofGraded"

    @property
    def event_type(self) -> str:
        return self.override_event_type

    def to_payload(self) -> dict[str, Any]:
        return {
            "user_id": str(self.user_id),
            "milestone_id": str(self.milestone_id),
            "roadmap_id": str(self.roadmap_id) if self.roadmap_id is not None else None,
            "proof_id": str(self.proof_id),
            "passed": self.passed,
            "score": self.score,
            "attempt_no": self.attempt_no,
            "mistake_categories": list(self.mistake_categories),
            "takeaway_alignment": {note_id: flag for note_id, flag in self.takeaway_alignment},
        }

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from src.planning.domain.exceptions.planning_exceptions import (
    InvalidMilestoneSequenceError,
)
from src.shared_kernel.domain.base import Entity, generate_uuid7


class MilestoneStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class MilestoneProofStatus(StrEnum):
    """Prove Mode verdict for a milestone (SRS UC-20, `milestones.proof_status`)."""

    UNVERIFIED = "UNVERIFIED"
    PENDING_REVIEW = "PENDING_REVIEW"
    PROVEN = "PROVEN"
    NEEDS_REVIEW = "NEEDS_REVIEW"


@dataclass
class Milestone(Entity):
    """Milestone entity within a Roadmap (UC-07 / FR-PLAN-001)."""

    roadmap_id: UUID = field(default_factory=generate_uuid7)
    sequence_order: int = 1
    title: str = ""
    description: str | None = None
    phase_name: str | None = None
    phase_order: int | None = None
    learning_outcomes: tuple[str, ...] = ()
    completion_criteria: str | None = None
    estimated_effort_minutes: int = 60
    required_concepts: tuple[str, ...] = ()
    unverified_concepts: tuple[str, ...] = ()
    prerequisite_milestone_ids: tuple[UUID, ...] = ()
    status: MilestoneStatus = MilestoneStatus.PENDING
    proof_status: MilestoneProofStatus = MilestoneProofStatus.UNVERIFIED
    created_at: datetime = field(default_factory=lambda: datetime.min)
    updated_at: datetime = field(default_factory=lambda: datetime.min)

    def __post_init__(self) -> None:
        if isinstance(self.status, str):
            self.status = MilestoneStatus(self.status)
        if isinstance(self.proof_status, str):
            self.proof_status = MilestoneProofStatus(self.proof_status)
        if self.sequence_order < 1:
            raise InvalidMilestoneSequenceError(message="Thứ tự cột mốc phải lớn hơn hoặc bằng 1.")
        if not self.title or not self.title.strip():
            raise InvalidMilestoneSequenceError(message="Tiêu đề cột mốc không được để trống.")
        self.title = self.title.strip()
        if self.phase_name is not None:
            cleaned_phase = self.phase_name.strip()
            self.phase_name = cleaned_phase if cleaned_phase else None
        if self.phase_order is not None:
            if int(self.phase_order) < 1:
                raise InvalidMilestoneSequenceError(
                    message="Thứ tự giai đoạn phải lớn hơn hoặc bằng 1."
                )
            self.phase_order = int(self.phase_order)
        self.learning_outcomes = tuple(
            outcome.strip() for outcome in self.learning_outcomes if outcome.strip()
        )
        self.required_concepts = tuple(
            concept.strip() for concept in self.required_concepts if concept.strip()
        )
        self.unverified_concepts = tuple(
            concept.strip() for concept in self.unverified_concepts if concept.strip()
        )
        if self.estimated_effort_minutes <= 0:
            raise InvalidMilestoneSequenceError(
                message="Thời lượng ước tính của cột mốc phải lớn hơn 0 phút."
            )

    def approve(self, now: datetime) -> None:
        if self.status == MilestoneStatus.PENDING:
            self.status = MilestoneStatus.APPROVED
            self.updated_at = now

    def reset_to_pending(self, now: datetime) -> None:
        if self.status == MilestoneStatus.APPROVED:
            self.status = MilestoneStatus.PENDING
            self.updated_at = now

    def progress_status(self, task_statuses: Collection[str]) -> MilestoneStatus:
        """Learning progress read from the milestone's tasks; the stored status is only approval."""
        counted = [s for s in task_statuses if s != "CANCELLED"]
        if self.status == MilestoneStatus.PENDING or not counted:
            return self.status
        if all(s == "COMPLETED" for s in counted):
            return MilestoneStatus.COMPLETED
        if any(s in ("COMPLETED", "IN_PROGRESS") for s in counted):
            return MilestoneStatus.IN_PROGRESS
        return MilestoneStatus.APPROVED

    def record_proof_opened(self, *, opened_at: datetime, now: datetime) -> bool:
        """An attempt awaits grading. Returns True when the stored state changed.

        Outbox delivery is unordered, so an attempt opened before the stored verdict is ignored.
        """
        if self.proof_status in (
            MilestoneProofStatus.PROVEN,
            MilestoneProofStatus.PENDING_REVIEW,
        ):
            return False
        if self.proof_status == MilestoneProofStatus.NEEDS_REVIEW and opened_at <= self.updated_at:
            return False
        self.proof_status = MilestoneProofStatus.PENDING_REVIEW
        self.updated_at = now
        return True

    def record_proof_result(self, *, passed: bool, now: datetime) -> bool:
        """Apply a graded Prove Mode verdict. Returns True when the stored state changed.

        A milestone once PROVEN stays PROVEN: a later spaced-repetition miss is tracked on
        concept mastery, not by revoking the milestone verdict.
        """
        if self.proof_status == MilestoneProofStatus.PROVEN:
            return False
        target = MilestoneProofStatus.PROVEN if passed else MilestoneProofStatus.NEEDS_REVIEW
        if self.proof_status == target:
            return False
        self.proof_status = target
        self.updated_at = now
        return True


def validate_milestone_sequence(
    milestones: Sequence[Milestone],
    *,
    enforce_ai_bounds: bool = False,
) -> None:
    """Validate a non-empty adaptive milestone list with contiguous 1..N ordering.

    ``enforce_ai_bounds`` remains for compatibility. FR-PLAN-001 no longer
    imposes a pedagogical count bound.
    """
    count = len(milestones)
    _ = enforce_ai_bounds
    if count == 0:
        raise InvalidMilestoneSequenceError(message="Danh sách cột mốc không được rỗng.")

    orders = sorted(m.sequence_order for m in milestones)
    expected = list(range(1, count + 1))
    if orders != expected:
        raise InvalidMilestoneSequenceError(
            message=f"Thứ tự các cột mốc phải liên tục từ 1 đến {count}."
        )

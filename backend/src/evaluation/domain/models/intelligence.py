from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from uuid import UUID

from src.shared_kernel.domain.base import generate_uuid7, utc_now


@dataclass
class MilestoneProof:
    milestone_id: UUID
    user_id: UUID
    status: str
    questions: list[dict[str, Any]]
    answers: list[dict[str, Any]] = field(default_factory=list)
    score: int | None = None
    confidence: float | None = None
    corrective_action: str | None = None
    id: UUID = field(default_factory=generate_uuid7)
    created_at: datetime = field(default_factory=utc_now)
    submitted_at: datetime | None = None
    # --- Prove Mode v2 ---
    attempt_no: int = 1
    # Server-only per-question metadata (role, concept_keys, assessment_focus); never sent to client.
    question_meta: list[dict[str, Any]] = field(default_factory=list)
    question_scores: list[dict[str, Any]] = field(default_factory=list)
    answer_evidence: list[dict[str, Any]] = field(default_factory=list)
    mistake_taxonomy: list[dict[str, Any]] = field(default_factory=list)
    takeaway_alignment: list[dict[str, Any]] = field(default_factory=list)
    grounding_snapshot: dict[str, Any] = field(default_factory=dict)
    next_attempt_allowed_at: datetime | None = None
    graded_at: datetime | None = None

    @property
    def is_graded(self) -> bool:
        return self.score is not None and (
            self.graded_at is not None or self.submitted_at is not None
        )


@dataclass
class WeeklyReview:
    roadmap_id: UUID
    user_id: UUID
    period_start: date
    period_end: date
    quantitative_summary: dict[str, Any]
    strengths_feedback: str
    bottlenecks_feedback: str
    action_recommendations: str
    user_reflection_payload: dict[str, Any]
    id: UUID = field(default_factory=generate_uuid7)
    generated_at: datetime = field(default_factory=utc_now)
    review_cycle: str = "WEEKLY"  # WEEKLY | MONTHLY
    # Measurable commitments for the next period: {id, text, metric_key?, target_value?, comparator?}
    action_items: list[dict[str, Any]] = field(default_factory=list)
    # How the PREVIOUS period's action items turned out: {id, text, status, actual_value?}
    action_followup: list[dict[str, Any]] = field(default_factory=list)
    model_used: str | None = None


# A weekly or monthly SRL review; the historical class name is kept for compatibility.
PeriodicReview = WeeklyReview

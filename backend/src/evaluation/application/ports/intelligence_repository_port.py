from datetime import date
from typing import Any, Protocol
from uuid import UUID

from src.evaluation.domain.models.intelligence import MilestoneProof, WeeklyReview


class DuplicateWeeklyReviewConflictError(Exception):
    """Raised when a weekly review for `(roadmap_id, period_start, period_end)` already exists."""

    def __init__(
        self,
        message: str = "Bản tổng kết cho lộ trình và kỳ này đã tồn tại.",
        *,
        existing_review: WeeklyReview | None = None,
    ) -> None:
        super().__init__(message)
        self.existing_review = existing_review


class EvaluationIntelligenceRepositoryPort(Protocol):
    async def create_proof(
        self,
        *,
        milestone_id: UUID,
        user_id: UUID,
        questions: list[dict[str, Any]],
        attempt_no: int = 1,
        question_meta: list[dict[str, Any]] | None = None,
        takeaway_alignment: list[dict[str, Any]] | None = None,
        grounding_snapshot: dict[str, Any] | None = None,
    ) -> MilestoneProof: ...

    async def list_milestone_attempts(
        self, milestone_id: UUID, user_id: UUID
    ) -> list[MilestoneProof]:
        """All proofs of a milestone for the owner, oldest first (retake policy input)."""
        ...

    async def get_owned_proof(self, proof_id: UUID, user_id: UUID) -> MilestoneProof | None: ...

    async def get_latest_milestone_proof(
        self, milestone_id: UUID, user_id: UUID
    ) -> MilestoneProof | None: ...

    async def list_milestone_proofs(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 20,
    ) -> list[MilestoneProof]: ...

    async def save_proof(self, proof: MilestoneProof) -> None: ...

    async def get_user_proof_metrics(self, user_id: UUID) -> dict[str, Any]: ...

    async def create_weekly_review(
        self,
        *,
        roadmap_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        reflection: dict[str, Any],
        quantitative_summary: dict[str, Any] | None = None,
        strengths_feedback: str | None = None,
        bottlenecks_feedback: str | None = None,
        action_recommendations: str | None = None,
        model_used: str = "deterministic-fallback",
    ) -> WeeklyReview: ...

    async def save_weekly_review(
        self,
        review: WeeklyReview,
        *,
        model_used: str = "deterministic-fallback",
    ) -> None: ...

    async def get_weekly_review_for_period(
        self,
        roadmap_id: UUID,
        period_start: date,
        period_end: date,
        cycle: str = "WEEKLY",
    ) -> WeeklyReview | None: ...

    async def latest_weekly_review(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        cycle: str = "WEEKLY",
    ) -> WeeklyReview | None: ...

    async def list_weekly_reviews(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 12,
        cycle: str = "WEEKLY",
    ) -> list[WeeklyReview]: ...

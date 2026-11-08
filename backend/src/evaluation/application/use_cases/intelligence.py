from __future__ import annotations

from uuid import UUID

import structlog

from src.evaluation.application.dtos.intelligence import (
    MilestoneProofSummaryDTO,
    ProveAnswerFeedbackSchema,
    ProveGradingLLMOutput,
    ProveQuestionItemSchema,
    ProveQuestionsLLMOutput,
    WeeklyReviewLLMOutput,
    WeeklyReviewResponseDTO,
)
from src.evaluation.application.ports.intelligence_repository_port import (
    EvaluationIntelligenceRepositoryPort,
)
from src.evaluation.application.use_cases._eval_support import (
    classify_ai_failure_reason,
    close_read_transaction,
    record_eval_workflow,
)
from src.evaluation.application.use_cases.periodic_review import (
    GenerateMonthlyReviewUseCase,
    GenerateWeeklyReviewUseCase,
    WeeklyReviewWriteScope,
    WeeklyReviewWriteScopeFactory,
    review_to_dto,
)
from src.evaluation.application.use_cases.prove_mode import (
    GenerateMilestoneProofUseCase,
    GetLatestMilestoneProofUseCase,
    SubmitMilestoneProofUseCase,
)
from src.evaluation.domain.exceptions import (
    EvaluationResourceNotFoundError,
    ProofAlreadyGradedError,
    ProveGradingUnavailableError,
)
from src.planning.public_api import (
    MilestoneExecutionContextDTO,
    MilestoneOwnershipQueryPort,
    PlanningExecutionBridgePort,
)

logger = structlog.get_logger(__name__)

_PROVE_PASS_THRESHOLD = 70
_PROVE_ILLUSION_CONFIDENCE_THRESHOLD = 0.8
_PROVE_ILLUSION_SCORE_THRESHOLD = 60

__all__ = [
    "EvaluationResourceNotFoundError",
    "GenerateMilestoneProofUseCase",
    "GenerateMonthlyReviewUseCase",
    "GenerateWeeklyReviewUseCase",
    "GetLatestMilestoneProofUseCase",
    "GetLatestWeeklyReviewUseCase",
    "ListMilestoneProofsUseCase",
    "ListWeeklyReviewsUseCase",
    "ProofAlreadyGradedError",
    "ProveAnswerFeedbackSchema",
    "ProveGradingLLMOutput",
    "ProveGradingUnavailableError",
    "ProveQuestionItemSchema",
    "ProveQuestionsLLMOutput",
    "SubmitMilestoneProofUseCase",
    "WeeklyReviewLLMOutput",
    "WeeklyReviewWriteScope",
    "WeeklyReviewWriteScopeFactory",
]


_classify_ai_failure_reason = classify_ai_failure_reason
_close_read_transaction = close_read_transaction
_record_eval_workflow = record_eval_workflow


class GetLatestWeeklyReviewUseCase:
    def __init__(
        self,
        repository: EvaluationIntelligenceRepositoryPort,
        ownership: MilestoneOwnershipQueryPort | None = None,
    ) -> None:
        self._repository = repository
        self._ownership = ownership

    async def execute(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
    ) -> WeeklyReviewResponseDTO:
        if roadmap_id is not None and self._ownership is not None:
            if not await self._ownership.roadmap_belongs_to(roadmap_id, user_id):
                raise EvaluationResourceNotFoundError
        review = (
            await self._repository.latest_weekly_review(user_id)
            if roadmap_id is None
            else await self._repository.latest_weekly_review(user_id, roadmap_id=roadmap_id)
        )
        if review is None:
            raise EvaluationResourceNotFoundError
        return review_to_dto(review)


class ListWeeklyReviewsUseCase:
    """Lists reviews of one cycle (WEEKLY by default; MONTHLY for the monthly history)."""

    def __init__(
        self,
        repository: EvaluationIntelligenceRepositoryPort,
        ownership: MilestoneOwnershipQueryPort | None = None,
        *,
        cycle: str = "WEEKLY",
    ) -> None:
        self._repository = repository
        self._ownership = ownership
        self._cycle = cycle

    async def execute(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        limit: int = 12,
    ) -> list[WeeklyReviewResponseDTO]:
        if roadmap_id is not None and self._ownership is not None:
            if not await self._ownership.roadmap_belongs_to(roadmap_id, user_id):
                raise EvaluationResourceNotFoundError
        safe_limit = max(1, min(int(limit), 50))
        if self._cycle == "WEEKLY":
            reviews = await self._repository.list_weekly_reviews(
                user_id, roadmap_id=roadmap_id, limit=safe_limit
            )
        else:
            reviews = await self._repository.list_weekly_reviews(
                user_id, roadmap_id=roadmap_id, limit=safe_limit, cycle=self._cycle
            )
        return [review_to_dto(review) for review in reviews]


class ListMilestoneProofsUseCase:
    def __init__(
        self,
        repository: EvaluationIntelligenceRepositoryPort,
        *,
        planning_bridge: PlanningExecutionBridgePort | None = None,
        ownership: MilestoneOwnershipQueryPort | None = None,
    ) -> None:
        self._repository = repository
        self._planning_bridge = planning_bridge
        self._ownership = ownership

    async def execute(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        limit: int = 20,
    ) -> list[MilestoneProofSummaryDTO]:
        if roadmap_id is not None and self._ownership is not None:
            if not await self._ownership.roadmap_belongs_to(roadmap_id, user_id):
                raise EvaluationResourceNotFoundError

        milestones_by_id: dict[UUID, MilestoneExecutionContextDTO] = {}
        if self._planning_bridge is not None:
            roadmaps = await self._planning_bridge.get_user_roadmaps_context(
                user_id,
                roadmap_id=roadmap_id,
            )
            if roadmap_id is not None and not roadmaps:
                raise EvaluationResourceNotFoundError
            roadmap_ids = [r.roadmap_id for r in roadmaps]
            if roadmap_ids:
                milestones_by_id = await self._planning_bridge.get_milestones_context(roadmap_ids)

        safe_limit = max(1, min(int(limit), 100))
        proofs = await self._repository.list_milestone_proofs(
            user_id,
            roadmap_id=roadmap_id,
            limit=safe_limit,
        )

        fallback_milestone_cache: dict[UUID, tuple[UUID | None, str | None]] = {}
        summaries: list[MilestoneProofSummaryDTO] = []
        for proof in proofs:
            resolved_roadmap_id: UUID | None = roadmap_id
            milestone_title: str | None = None

            ctx = milestones_by_id.get(proof.milestone_id)
            if ctx is not None:
                resolved_roadmap_id = ctx.roadmap_id
                milestone_title = ctx.title
            elif self._ownership is not None:
                if proof.milestone_id not in fallback_milestone_cache:
                    ms = await self._ownership.get_milestone(proof.milestone_id)
                    if ms is not None and ms.user_id == user_id:
                        fallback_milestone_cache[proof.milestone_id] = (ms.roadmap_id, ms.title)
                    else:
                        fallback_milestone_cache[proof.milestone_id] = (roadmap_id, None)
                resolved_roadmap_id, milestone_title = fallback_milestone_cache[proof.milestone_id]

            verified_score = proof.score
            self_confidence_avg = (
                round(float(proof.confidence), 4) if proof.confidence is not None else None
            )
            calibration_gap: float | None = None
            is_illusion = False
            if self_confidence_avg is not None and verified_score is not None:
                calibration_gap = round((self_confidence_avg * 100.0) - float(verified_score), 2)
                is_illusion = (
                    self_confidence_avg >= _PROVE_ILLUSION_CONFIDENCE_THRESHOLD
                    and verified_score < _PROVE_ILLUSION_SCORE_THRESHOLD
                )

            summaries.append(
                MilestoneProofSummaryDTO(
                    id=proof.id,
                    roadmap_id=resolved_roadmap_id,
                    milestone_id=proof.milestone_id,
                    milestone_title=milestone_title,
                    status=proof.status,
                    verified_score=verified_score,
                    self_confidence_avg=self_confidence_avg,
                    calibration_gap=calibration_gap,
                    is_illusion_of_competence=is_illusion,
                    created_at=proof.created_at,
                    graded_at=proof.submitted_at,
                )
            )
        return summaries

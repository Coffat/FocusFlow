"""Weekly & Monthly SRL reviews (UC-21) as one template pipeline.

    collect deterministic metrics (cycle-specific)
      -> follow-up of last period's measurable commitments
      -> deterministic insights (trend, main bottleneck)
      -> measurable action items for next period
      -> [LLM phrases only; faithfulness + trend guards; deterministic fallback]
      -> persist review + learner memory + workflow audit (+ outbox for WEEKLY)

The DB transaction is closed before the LLM call and a fresh write scope is opened afterwards
(same contract as before). Monthly differs only in how metrics are collected and in its prompt.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager, nullcontext
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any
from uuid import UUID

import structlog
from pydantic import BaseModel

from src.account.public_api import LearnerMemoryQueryPort
from src.evaluation.application.dtos.intelligence import (
    GenerateMonthlyReviewRequestDTO,
    GenerateWeeklyReviewRequestDTO,
    WeeklyReviewLLMOutput,
    WeeklyReviewResponseDTO,
)
from src.evaluation.application.ports.intelligence_repository_port import (
    DuplicateWeeklyReviewConflictError,
    EvaluationIntelligenceRepositoryPort,
)
from src.evaluation.application.prompts import (
    MONTHLY_REVIEW_ADVISOR_PROMPT,
    WEEKLY_REVIEW_ADVISOR_PROMPT,
    EvaluationPromptSpec,
    build_evaluation_prompt_registry,
    build_weekly_review_prompt,
)
from src.evaluation.application.use_cases._eval_support import (
    AI_RECOVERABLE_ERRORS,
    classify_ai_failure_reason,
    close_read_transaction,
    record_eval_workflow,
)
from src.evaluation.domain.events import WeeklyReviewCompletedEvent
from src.evaluation.domain.exceptions import EvaluationResourceNotFoundError
from src.evaluation.domain.models.intelligence import WeeklyReview
from src.evaluation.domain.services import (
    QuantitativeFaithfulnessValidator,
    sanitize_technical_jargon,
)
from src.evaluation.domain.services.review_insights import (
    ReviewInsights,
    build_insights,
    contradicts_trend,
    evaluate_action_followup,
    followup_rate_pct,
    merge_llm_action_items,
    propose_action_items,
)
from src.execution.public_api import WeeklyExecutionMetricsDTO, WeeklyExecutionMetricsQueryPort
from src.planning.public_api import (
    WEEKLY_REVIEW_COMPLETED_EVENT_TYPE,
    MilestoneOwnershipQueryPort,
    PlanningExecutionBridgePort,
)
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.harness.execution_manager import AIExecutionManager, AIQuotaPort
from src.shared_kernel.application.harness.models import WorkflowStepStatus, WorkflowType
from src.shared_kernel.application.harness.prompt_registry import build_prompt_audit_metadata
from src.shared_kernel.application.harness.workflow_port import WorkflowRepositoryPort
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.config import get_settings

logger = structlog.get_logger(__name__)

_MIN_REFLECTION_ANSWER_CHARS = 10
_MASTERED_LEVELS = frozenset({"PROFICIENT", "MASTERED"})


@dataclass(frozen=True, slots=True)
class WeeklyReviewWriteScope:
    """Fresh write-phase dependencies opened strictly after external LLM execution."""

    uow: AsyncUnitOfWork
    repository: EvaluationIntelligenceRepositoryPort
    learner_memory_port: LearnerMemoryQueryPort | None = None
    workflow_repo: WorkflowRepositoryPort | None = None
    outbox_repo: OutboxRepositoryPort | None = None


WeeklyReviewWriteScopeFactory = Callable[[], AbstractAsyncContextManager[WeeklyReviewWriteScope]]


@dataclass(frozen=True, slots=True)
class _PeriodRequest:
    roadmap_id: UUID
    period_start: date
    period_end: date
    reflection: dict[str, Any]
    previous_action_marks: dict[str, bool]


@dataclass(frozen=True, slots=True)
class _RoadmapScope:
    milestone_ids: list[UUID] = field(default_factory=list)
    concept_keys: list[str] | None = None
    milestone_titles: dict[str, str] = field(default_factory=dict)
    focus_milestone: dict[str, Any] | None = None


def review_to_dto(review: WeeklyReview) -> WeeklyReviewResponseDTO:
    return WeeklyReviewResponseDTO(
        id=review.id,
        roadmap_id=review.roadmap_id,
        period_start=review.period_start,
        period_end=review.period_end,
        quantitative_summary=review.quantitative_summary,
        strengths_feedback=review.strengths_feedback,
        bottlenecks_feedback=review.bottlenecks_feedback,
        action_recommendations=review.action_recommendations,
        user_reflection_payload=review.user_reflection_payload,
        generated_at=review.generated_at,
        review_cycle=review.review_cycle,
        action_items=list(review.action_items),
        action_followup=list(review.action_followup),
    )


def extract_allowed_numbers(value: Any) -> list[float]:
    """Recursively collect numeric metrics from quantitative_summary for faithfulness checks."""
    nums: list[float] = []
    if isinstance(value, bool):
        return nums
    if isinstance(value, (int, float)):
        nums.append(float(value))
    elif isinstance(value, dict):
        for item in value.values():
            nums.extend(extract_allowed_numbers(item))
    elif isinstance(value, (list, tuple)):
        for item in value:
            nums.extend(extract_allowed_numbers(item))
    return nums


def _weekly_metrics(summary: dict[str, Any]) -> dict[str, Any]:
    """Keep measured values, including category counts, without forwarding free text."""
    metrics: dict[str, Any] = {}
    for key, value in summary.items():
        if type(value) in (int, float):
            metrics[key] = value
        elif isinstance(value, dict) and key in ("mastery_level_counts", "task_type_breakdown"):
            metrics[key] = {
                name: _weekly_metrics(item) if isinstance(item, dict) else item
                for name, item in value.items()
                if isinstance(item, dict) or type(item) in (int, float)
            }
    return metrics


def _concept_label(concept_id: str, milestone_titles: Mapping[str, str]) -> str | None:
    """Readable name for a concept without one: the milestone title, or the key as words."""
    if concept_id.startswith("milestone:"):
        return milestone_titles.get(concept_id.removeprefix("milestone:"))
    return concept_id.replace("-", " ").replace("_", " ").strip() or None


def _reflection_answers_count(reflection: dict[str, Any]) -> int:
    return sum(
        1
        for v in reflection.values()
        if isinstance(v, str) and len(v.strip()) >= _MIN_REFLECTION_ANSWER_CHARS
    )


def _execution_summary(exec_metrics: WeeklyExecutionMetricsDTO) -> dict[str, Any]:
    return {
        "completed_minutes": exec_metrics.completed_minutes,
        "planned_minutes": exec_metrics.planned_minutes,
        "remaining_minutes": max(0, exec_metrics.planned_minutes - exec_metrics.completed_minutes),
        "completed_sessions_count": exec_metrics.completed_sessions_count,
        "completed_tasks_count": exec_metrics.completed_tasks_count,
        "planned_tasks_count": exec_metrics.planned_tasks_count,
        "remaining_tasks_count": max(
            0, exec_metrics.planned_tasks_count - exec_metrics.completed_tasks_count
        ),
        "overdue_tasks_count": exec_metrics.overdue_tasks_count,
        "backlog_overdue_tasks_count": exec_metrics.backlog_overdue_tasks_count,
        "revision_tasks_completed_count": exec_metrics.revision_tasks_completed_count,
        "adherence_rate_pct": exec_metrics.adherence_rate_pct,
        "task_type_breakdown": dict(exec_metrics.task_type_breakdown),
        "previous_week_completed_minutes": exec_metrics.previous_week_completed_minutes,
        "week_over_week_delta_pct": exec_metrics.week_over_week_delta_pct,
    }


class _PeriodicReviewPipeline(ABC):
    cycle: str
    prompt_spec: EvaluationPromptSpec
    operation_type: str
    memory_prefix: str
    emits_completed_event: bool

    def __init__(
        self,
        repository: EvaluationIntelligenceRepositoryPort,
        ownership: MilestoneOwnershipQueryPort,
        uow: AsyncUnitOfWork,
        *,
        learner_memory_port: LearnerMemoryQueryPort | None = None,
        execution_metrics_port: WeeklyExecutionMetricsQueryPort | None = None,
        workflow_repo: WorkflowRepositoryPort | None = None,
        llm_provider: LLMProviderPort | None = None,
        quota_port: AIQuotaPort | None = None,
        write_scope_factory: WeeklyReviewWriteScopeFactory | None = None,
        outbox_repo: OutboxRepositoryPort | None = None,
        planning_bridge: PlanningExecutionBridgePort | None = None,
    ) -> None:
        self._repository = repository
        self._ownership = ownership
        self._uow = uow
        self._learner_memory_port = learner_memory_port
        self._execution_metrics_port = execution_metrics_port
        self._workflow_repo = workflow_repo
        self._llm_provider = llm_provider
        self._quota_port = quota_port
        self._write_scope_factory = write_scope_factory
        self._outbox_repo = outbox_repo
        self._planning_bridge = planning_bridge

    # ------------------------------------------------------------------ shared data helpers

    async def _roadmap_concept_scope(self, roadmap_id: UUID) -> _RoadmapScope:
        """Milestones and mastery keys of ONE roadmap; concept_keys None = unknown scope (legacy)."""
        if self._planning_bridge is None:
            return _RoadmapScope()
        contexts = await self._planning_bridge.get_milestones_context([roadmap_id])
        milestones = sorted(
            (m for m in contexts.values() if m.roadmap_id == roadmap_id),
            key=lambda m: m.sequence_order,
        )
        current = next((m for m in milestones if m.proof_status != "PROVEN"), None)
        return _RoadmapScope(
            milestone_ids=[m.milestone_id for m in milestones],
            concept_keys=sorted({k for m in milestones for k in m.concept_keys}),
            milestone_titles={str(m.milestone_id): m.title for m in milestones},
            focus_milestone=(
                {
                    "title": current.title,
                    "learning_outcomes": list(current.learning_outcomes)[:3],
                }
                if current is not None
                else None
            ),
        )

    async def _mastery_summary(
        self,
        user_id: UUID,
        concept_keys: list[str] | None,
        milestone_titles: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        masteries: list[Any] = []
        if self._learner_memory_port is not None and (concept_keys is None or concept_keys):
            masteries = list(
                await self._learner_memory_port.list_concept_masteries(user_id, concept_keys)
            )
        avg: float | None = None
        avg_pct: float | None = None
        lowest: str | None = None
        level_counts: dict[str, int] = {}
        if masteries:
            avg = round(sum(float(m.mastery_score) for m in masteries) / len(masteries), 4)
            avg_pct = round(avg * 100.0, 1)
            lowest_item = min(masteries, key=lambda m: float(m.mastery_score))
            lowest_name = str(getattr(lowest_item, "concept_name", "") or "").strip()
            lowest_id = str(getattr(lowest_item, "concept_id", "") or "").strip()
            # A concept the learner already masters is not a weak spot to send them back to.
            if str(getattr(lowest_item, "mastery_level", "")) not in _MASTERED_LEVELS:
                lowest = lowest_name or _concept_label(lowest_id, milestone_titles or {})
            for m in masteries:
                level = str(getattr(m, "mastery_level", "") or "UNKNOWN")
                level_counts[level] = level_counts.get(level, 0) + 1
        return {
            "mastery_count": len(masteries),
            "avg_mastery_score": avg,
            "avg_mastery_pct": avg_pct,
            "lowest_mastery_concept": lowest,
            "mastery_level_counts": level_counts,
        }

    async def _proof_summary(
        self,
        user_id: UUID,
        milestone_ids: list[UUID],
        scoped: bool,
        request: _PeriodRequest,
    ) -> dict[str, Any]:
        get_period = getattr(self._repository, "get_proof_metrics", None)
        if scoped and callable(get_period):
            metrics: dict[str, Any] = await get_period(
                user_id,
                milestone_ids=milestone_ids,
                period_start=request.period_start,
                period_end=request.period_end,
            )
        else:
            legacy = getattr(self._repository, "get_user_proof_metrics", None)
            metrics = dict(await legacy(user_id)) if callable(legacy) else {}
        count = int(metrics.get("proofs_count", 0) or 0)
        passed = int(metrics.get("proofs_passed_count", 0) or 0)
        return {
            "proofs_count": count,
            "proofs_passed_count": passed,
            "proofs_needs_review_count": max(0, count - passed)
            if "proofs_passed_count" in metrics
            else 0,
            "avg_proof_score": metrics.get("avg_proof_score"),
            "avg_proof_confidence": metrics.get("avg_proof_confidence"),
        }

    async def _execution_metrics(
        self, user_id: UUID, request: _PeriodRequest
    ) -> WeeklyExecutionMetricsDTO:
        if self._execution_metrics_port is None:
            return WeeklyExecutionMetricsDTO()
        return await self._execution_metrics_port.get_roadmap_period_metrics(
            user_id=user_id,
            roadmap_id=request.roadmap_id,
            period_start=request.period_start,
            period_end=request.period_end,
        )

    async def _previous_review(self, user_id: UUID, request: _PeriodRequest) -> WeeklyReview | None:
        get_previous = getattr(self._repository, "get_previous_review", None)
        if not callable(get_previous):
            return None  # repository without follow-up support: no previous commitments to score
        previous: WeeklyReview | None = await get_previous(
            user_id, roadmap_id=request.roadmap_id, cycle=self.cycle, before=request.period_start
        )
        return previous

    # ------------------------------------------------------------------ cycle-specific hooks

    @abstractmethod
    async def _collect(self, user_id: UUID, request: _PeriodRequest) -> tuple[dict[str, Any], bool]:
        """Return (quantitative_summary, has_sufficient_data)."""

    @staticmethod
    def _build_deterministic_fallback(
        quantitative_summary: dict[str, Any],
        *,
        has_sufficient_data: bool,
    ) -> tuple[str, str, str]:
        if not has_sufficient_data:
            return (
                "Hiện chưa có đủ dữ liệu phiên học hoặc nhiệm vụ trong kỳ để đánh giá định lượng.",
                "Thiếu dữ liệu thời lượng học, độ tuân thủ lịch hoặc kết quả kiểm tra để chỉ ra nút thắt cụ thể.",
                "Hãy hoàn thành ít nhất một phiên học hoặc nộp một bài kiểm tra kiến thức để hệ thống tổng hợp số liệu kỳ tới.",
            )
        completed_sessions = int(quantitative_summary.get("completed_sessions_count", 0) or 0)
        completed_minutes = int(quantitative_summary.get("completed_minutes", 0) or 0)
        planned_minutes = int(quantitative_summary.get("planned_minutes", 0) or 0)
        adherence = quantitative_summary.get("adherence_rate_pct")
        overdue = int(quantitative_summary.get("overdue_tasks_count", 0) or 0)

        strengths = (
            f"Bạn đã hoàn thành {completed_sessions} phiên học ({completed_minutes} phút"
            + (f" / {planned_minutes} phút kế hoạch" if planned_minutes > 0 else "")
            + ")."
        )
        delta = quantitative_summary.get("week_over_week_delta_pct")
        if isinstance(delta, (int, float)) and completed_minutes > 0 and delta != 0:
            strengths += (
                f" Thời lượng học {'tăng' if delta > 0 else 'giảm'} {abs(delta)}% so với kỳ trước."
            )
        if adherence is not None and overdue > 0:
            strengths += f" Tỷ lệ bám sát kế hoạch đạt {adherence}%."
        if quantitative_summary.get("proofs_passed_count"):
            strengths += (
                f" Bạn đạt {quantitative_summary['proofs_passed_count']} bài kiểm tra kiến thức."
            )
        if overdue > 0:
            bottlenecks = f"Hiện còn {overdue} nhiệm vụ quá hạn cần rà soát và sắp xếp lại."
        elif adherence is not None:
            bottlenecks = f"Tỷ lệ tuân thủ kế hoạch đạt {adherence}%."
        else:
            bottlenecks = "Cần theo dõi thêm tiến độ hoàn thành các nhiệm vụ tiếp theo."
        actions = (
            "Ưu tiên xử lý các nhiệm vụ tồn đọng và thực hiện 1 phiên kiểm tra kiến thức cho khái niệm có mức độ thành thạo thấp nhất."
            if overdue > 0
            else "Duy trì nhịp học hiện tại và thực hiện 1 phiên kiểm tra kiến thức để củng cố kiến thức trọng tâm."
        )
        return strengths, bottlenecks, actions

    # ------------------------------------------------------------------ template method

    async def _run(self, user_id: UUID, request: _PeriodRequest) -> WeeklyReviewResponseDTO:
        if request.period_end < request.period_start:
            raise ValueError("Ngày kết thúc kỳ đánh giá không được trước ngày bắt đầu.")
        if not await self._ownership.roadmap_belongs_to(request.roadmap_id, user_id):
            raise EvaluationResourceNotFoundError

        get_for_period = getattr(self._repository, "get_weekly_review_for_period", None)
        if callable(get_for_period):
            try:
                existing = await get_for_period(
                    request.roadmap_id, request.period_start, request.period_end, self.cycle
                )
            except TypeError:
                existing = await get_for_period(
                    request.roadmap_id, request.period_start, request.period_end
                )
            if existing is not None:
                await close_read_transaction(self._uow)
                return review_to_dto(existing)

        # Phase 1: deterministic facts (read-only, cross-context via query ports).
        summary, has_sufficient_data = await self._collect(user_id, request)
        previous = await self._previous_review(user_id, request)
        followup = (
            evaluate_action_followup(previous.action_items, summary, request.previous_action_marks)
            if previous is not None
            else []
        )
        summary["action_followup_rate_pct"] = followup_rate_pct(followup)
        summary["reflection_answers_count"] = _reflection_answers_count(request.reflection)
        insights = build_insights(summary)
        summary["insights"] = insights.as_dict()
        proposed_items = (
            propose_action_items(summary, insights, followup) if has_sufficient_data else []
        )
        # System-computed targets are deterministic facts: expose them in the summary so both the
        # LLM and the faithfulness validator may cite them (e.g. "học tối thiểu 150 phút").
        summary["next_period_targets"] = {
            str(item["metric_key"]): item["target_value"]
            for item in proposed_items
            if item.get("metric_key") is not None
        }

        await close_read_transaction(self._uow)

        default_strengths, default_bottlenecks, default_actions = (
            self._build_deterministic_fallback(summary, has_sufficient_data=has_sufficient_data)
        )
        if proposed_items:
            default_actions = " ".join(str(item["text"]) for item in proposed_items)
        final = [default_strengths, default_bottlenecks, default_actions]
        llm_action_texts: list[str] = []
        model_used = (
            "deterministic-insufficient-data"
            if not has_sufficient_data
            else "deterministic-fallback"
        )
        fallback_reason_code: str | None = (
            None if has_sufficient_data else "INSUFFICIENT_QUANTITATIVE_DATA"
        )
        # The prompt also shows last period's targets and actuals, so citing them is faithful.
        allowed_numbers = extract_allowed_numbers([summary, followup])
        raw_faithfulness = QuantitativeFaithfulnessValidator.compute_raw_faithfulness(
            tuple(final), allowed_numbers
        )
        tokens = {"prompt": 0, "completion": 0, "thinking": 0, "attempts": 0}

        template = build_evaluation_prompt_registry().latest(self.prompt_spec.prompt_id)
        audit = build_prompt_audit_metadata(template)

        # Phase 2: LLM phrasing (no DB connection held).
        if has_sufficient_data and self._llm_provider is not None:
            try:
                manager = AIExecutionManager(
                    provider=self._llm_provider,
                    quota=self._quota_port,
                    manage_quota=self._quota_port is not None,
                    max_retries=1,
                    timeout_seconds=float(get_settings().ai_weekly_review_timeout_seconds),
                    workflow_repo=None,
                )
                exec_res = await manager.execute(
                    user_id=user_id,
                    operation_type=self.operation_type,
                    system_prompt=template.system_template,
                    user_prompt=build_weekly_review_prompt(
                        quantitative_summary=summary,
                        reflection=request.reflection,
                        proposed_action_items=proposed_items,
                        action_followup=followup,
                        spec=self.prompt_spec,
                    ),
                    response_schema=WeeklyReviewLLMOutput,
                    thinking_level=self.prompt_spec.thinking_level,
                    workflow_type=WorkflowType.WEEKLY_REVIEW,
                    step_name=self.operation_type,
                    roadmap_id=request.roadmap_id,
                    prompt_template=template,
                )
                tokens = {
                    "prompt": int(exec_res.prompt_tokens or 0),
                    "completion": int(exec_res.completion_tokens or 0),
                    "thinking": int(exec_res.thinking_tokens or 0),
                    "attempts": int(exec_res.attempts or 1),
                }
                raw = (
                    exec_res.value.model_dump()
                    if isinstance(exec_res.value, BaseModel)
                    else exec_res.value
                )
                texts = (
                    [
                        str(raw.get(k) or "").strip()
                        for k in (
                            "strengths_feedback",
                            "bottlenecks_feedback",
                            "action_recommendations",
                        )
                    ]
                    if isinstance(raw, dict)
                    else []
                )
                if len(texts) == 3 and all(texts):
                    raw_faithfulness = QuantitativeFaithfulnessValidator.compute_raw_faithfulness(
                        tuple(texts), allowed_numbers
                    )
                    defaults = (default_strengths, default_bottlenecks, default_actions)
                    for idx, text in enumerate(texts):
                        # Numbers must be known and the story must match the measured trend.
                        final[idx] = sanitize_technical_jargon(
                            QuantitativeFaithfulnessValidator.keep_faithful_sentences(
                                text,
                                allowed_numbers,
                                defaults[idx],
                                is_acceptable=lambda s: not contradicts_trend(s, insights.trend),
                            )
                        )
                    raw_items = raw.get("action_items") if isinstance(raw, dict) else None
                    if isinstance(raw_items, list) and raw_items:
                        candidates = [
                            sanitize_technical_jargon(str(t)) for t in raw_items if str(t).strip()
                        ]
                        llm_action_texts = [
                            item
                            for item in candidates
                            if item
                            and not contradicts_trend(item, insights.trend)
                            and QuantitativeFaithfulnessValidator.validate_or_sanitize(
                                item, allowed_numbers, "__REJECT__"
                            )[0]
                            != "__REJECT__"
                        ]
                    else:
                        llm_action_texts = [
                            line
                            for line in final[2].replace(";", "\n").splitlines()
                            if line.strip()
                        ]
                    model_used = str(exec_res.model_id or "llm")
                else:
                    fallback_reason_code = "WEEKLY_REVIEW_INVALID_PAYLOAD"
            except AI_RECOVERABLE_ERRORS as exc:
                fallback_reason_code = classify_ai_failure_reason(exc, "WEEKLY_REVIEW")
                logger.warning(
                    "periodic_review_llm_fallback",
                    cycle=self.cycle,
                    roadmap_id=str(request.roadmap_id),
                    reason_code=fallback_reason_code,
                    error_type=type(exc).__name__,
                )
        elif has_sufficient_data and self._llm_provider is None:
            fallback_reason_code = "WEEKLY_REVIEW_NO_PROVIDER"

        final = [sanitize_technical_jargon(part) for part in final]
        action_items = [
            {
                **item,
                "text": sanitize_technical_jargon(str(item.get("text") or "")),
            }
            for item in merge_llm_action_items(proposed_items, llm_action_texts)
        ]

        # Phase 3: fresh write scope.
        scope_cm: AbstractAsyncContextManager[WeeklyReviewWriteScope] = (
            self._write_scope_factory()
            if self._write_scope_factory is not None
            else nullcontext(
                WeeklyReviewWriteScope(
                    uow=self._uow,
                    repository=self._repository,
                    learner_memory_port=self._learner_memory_port,
                    workflow_repo=self._workflow_repo,
                    outbox_repo=self._outbox_repo,
                )
            )
        )
        async with scope_cm as scope:
            uow_cm: AbstractAsyncContextManager[Any] = (
                scope.uow
                if hasattr(scope.uow, "__aenter__") and hasattr(scope.uow, "__aexit__")
                else nullcontext(scope.uow)
            )
            try:
                async with uow_cm:
                    create_kwargs: dict[str, Any] = {
                        "roadmap_id": request.roadmap_id,
                        "user_id": user_id,
                        "period_start": request.period_start,
                        "period_end": request.period_end,
                        "reflection": request.reflection,
                    }
                    if self.cycle != "WEEKLY":
                        create_kwargs["cycle"] = self.cycle
                    review = await scope.repository.create_weekly_review(**create_kwargs)
                    review.review_cycle = self.cycle
                    review.quantitative_summary = dict(summary)
                    (
                        review.strengths_feedback,
                        review.bottlenecks_feedback,
                        review.action_recommendations,
                    ) = final
                    review.action_items = action_items
                    review.action_followup = followup
                    await scope.repository.save_weekly_review(review, model_used=model_used)
                    await self._remember(scope, user_id, request, review, model_used, insights)
                    await record_eval_workflow(
                        scope.workflow_repo,
                        user_id=user_id,
                        workflow_type=WorkflowType.WEEKLY_REVIEW,
                        roadmap_id=request.roadmap_id,
                        step_name=self.operation_type,
                        input_summary={
                            "roadmap_id": str(request.roadmap_id),
                            "period_start": request.period_start.isoformat(),
                            "period_end": request.period_end.isoformat(),
                            "has_sufficient_data": has_sufficient_data,
                            "cycle": self.cycle,
                            **audit,
                        },
                        output_payload={
                            "review_id": str(review.id),
                            "quantitative_faithfulness": raw_faithfulness,
                            "model_used": model_used,
                            "prompt_tokens": tokens["prompt"],
                            "output_tokens": tokens["completion"],
                            "completion_tokens": tokens["completion"],
                            "thinking_tokens": tokens["thinking"],
                            "attempts": tokens["attempts"],
                            "fallback_reason_code": fallback_reason_code,
                            "action_items_count": len(action_items),
                            "action_followup_rate_pct": summary["action_followup_rate_pct"],
                        },
                        step_status=(
                            WorkflowStepStatus.COMPLETED
                            if fallback_reason_code in (None, "INSUFFICIENT_QUANTITATIVE_DATA")
                            else WorkflowStepStatus.FAILED
                        ),
                        error_detail=fallback_reason_code,
                    )
                    if self.emits_completed_event and scope.outbox_repo is not None:
                        await scope.outbox_repo.add_events(
                            [
                                WeeklyReviewCompletedEvent(
                                    aggregate_id=review.id,
                                    user_id=user_id,
                                    roadmap_id=request.roadmap_id,
                                    override_event_type=WEEKLY_REVIEW_COMPLETED_EVENT_TYPE,
                                )
                            ]
                        )
                    await scope.uow.commit()
            except DuplicateWeeklyReviewConflictError as dup_exc:
                if dup_exc.existing_review is not None:
                    return review_to_dto(dup_exc.existing_review)
                raise
        return review_to_dto(review)

    async def _remember(
        self,
        scope: WeeklyReviewWriteScope,
        user_id: UUID,
        request: _PeriodRequest,
        review: WeeklyReview,
        model_used: str,
        insights: ReviewInsights,
    ) -> None:
        if scope.learner_memory_port is None:
            return
        await scope.learner_memory_port.upsert_memory_and_mastery_feedback(
            user_id,
            memories=[
                {
                    "memory_key": f"{self.memory_prefix}:{request.roadmap_id}:{request.period_end.isoformat()}",
                    "category": "BEHAVIOR",
                    "epistemic_level": "OBSERVED",
                    "confidence": 0.85,
                    "value": {
                        "summary": review.strengths_feedback,
                        "bottleneck": review.bottlenecks_feedback,
                        "main_bottleneck": insights.bottleneck.value,
                        "trend": insights.trend.value,
                        "action_recommendations": [str(i["text"]) for i in review.action_items],
                        "action_followup_rate_pct": review.quantitative_summary.get(
                            "action_followup_rate_pct"
                        ),
                        "source_workflow": "WEEKLY_REVIEW"
                        if self.cycle == "WEEKLY"
                        else "MONTHLY_REVIEW",
                        "roadmap_id": str(request.roadmap_id),
                        "quantitative_summary": dict(review.quantitative_summary),
                        "model_used": model_used,
                    },
                    "evidence": [
                        {
                            "review_id": str(review.id),
                            "period_start": request.period_start.isoformat(),
                            "period_end": request.period_end.isoformat(),
                        }
                    ],
                }
            ],
        )


class GenerateWeeklyReviewUseCase(_PeriodicReviewPipeline):
    cycle = "WEEKLY"
    prompt_spec = WEEKLY_REVIEW_ADVISOR_PROMPT
    operation_type = "WEEKLY_REVIEW_SRL"
    memory_prefix = "weekly_review"
    emits_completed_event = True

    @staticmethod
    def _build_quantitative_summary(
        *,
        period_days: int,
        exec_metrics: WeeklyExecutionMetricsDTO,
        masteries: list[Any],
        proof_metrics: dict[str, Any],
    ) -> tuple[dict[str, Any], bool]:
        """Kept for callers/tests that build a summary from raw parts."""
        avg_score = (
            round(
                sum(float(getattr(m, "mastery_score", 0.0)) for m in masteries) / len(masteries),
                4,
            )
            if masteries
            else None
        )
        lowest_item = (
            min(masteries, key=lambda m: float(getattr(m, "mastery_score", 0.0)))
            if masteries
            else None
        )
        lowest_name = (
            str(getattr(lowest_item, "concept_name", "") or "").strip() if lowest_item else ""
        )
        lowest_id = str(getattr(lowest_item, "concept_id", "") or "").strip() if lowest_item else ""
        mastery = {
            "mastery_count": len(masteries),
            "avg_mastery_score": avg_score,
            "avg_mastery_pct": round(avg_score * 100.0, 1) if avg_score is not None else None,
            "lowest_mastery_concept": lowest_name or lowest_id or None,
        }
        proofs_count = int(proof_metrics.get("proofs_count", 0) or 0)
        summary = {
            "source": "deterministic_features",
            "period_days": period_days,
            **_execution_summary(exec_metrics),
            **mastery,
            "proofs_count": proofs_count,
            "avg_proof_score": proof_metrics.get("avg_proof_score"),
            "avg_proof_confidence": proof_metrics.get("avg_proof_confidence"),
        }
        sufficient = _has_sufficient_data(exec_metrics, len(masteries), proofs_count)
        summary["has_sufficient_data"] = sufficient
        return summary, sufficient

    async def _collect(self, user_id: UUID, request: _PeriodRequest) -> tuple[dict[str, Any], bool]:
        exec_metrics = await self._execution_metrics(user_id, request)
        scope = await self._roadmap_concept_scope(request.roadmap_id)
        milestone_ids, concept_keys = scope.milestone_ids, scope.concept_keys
        mastery = await self._mastery_summary(user_id, concept_keys, scope.milestone_titles)
        proofs = await self._proof_summary(
            user_id, milestone_ids, concept_keys is not None, request
        )
        summary: dict[str, Any] = {
            "source": "deterministic_features",
            "cycle": self.cycle,
            "period_days": (request.period_end - request.period_start).days + 1,
            "scope": "ROADMAP" if concept_keys is not None else "USER",
            **_execution_summary(exec_metrics),
            **mastery,
            **proofs,
            "focus_milestone": scope.focus_milestone,
        }
        sufficient = _has_sufficient_data(
            exec_metrics, int(mastery["mastery_count"]), int(proofs["proofs_count"])
        )
        summary["has_sufficient_data"] = sufficient
        return summary, sufficient

    async def execute(
        self, user_id: UUID, request: GenerateWeeklyReviewRequestDTO
    ) -> WeeklyReviewResponseDTO:
        return await self._run(
            user_id,
            _PeriodRequest(
                roadmap_id=request.roadmap_id,
                period_start=request.period_start,
                period_end=request.period_end,
                reflection=dict(request.reflection),
                previous_action_marks=dict(request.previous_action_marks),
            ),
        )


class GenerateMonthlyReviewUseCase(_PeriodicReviewPipeline):
    """Month-level SRL review: trend vs previous month, weekly commitment follow-through,
    Prove results and mastery-level movement. LLM phrases only."""

    cycle = "MONTHLY"
    prompt_spec = MONTHLY_REVIEW_ADVISOR_PROMPT
    operation_type = "MONTHLY_REVIEW_SRL"
    memory_prefix = "monthly_review"
    emits_completed_event = False

    async def _collect(self, user_id: UUID, request: _PeriodRequest) -> tuple[dict[str, Any], bool]:
        exec_metrics = await self._execution_metrics(user_id, request)
        scope = await self._roadmap_concept_scope(request.roadmap_id)
        milestone_ids, concept_keys = scope.milestone_ids, scope.concept_keys
        mastery = await self._mastery_summary(user_id, concept_keys, scope.milestone_titles)
        proofs = await self._proof_summary(
            user_id, milestone_ids, concept_keys is not None, request
        )

        weekly: list[WeeklyReview] = []
        list_range = getattr(self._repository, "list_reviews_in_range", None)
        if callable(list_range):
            weekly = list(
                await list_range(
                    user_id,
                    roadmap_id=request.roadmap_id,
                    cycle="WEEKLY",
                    start=request.period_start - timedelta(days=6),
                    end=request.period_end + timedelta(days=6),
                )
            )
        rates = [
            float(r.quantitative_summary["action_followup_rate_pct"])
            for r in weekly
            if isinstance(r.quantitative_summary.get("action_followup_rate_pct"), (int, float))
        ]
        proficient_now = sum(
            int(v)
            for k, v in mastery["mastery_level_counts"].items()
            if k in {"PROFICIENT", "MASTERED"}
        )
        first_counts = (
            weekly[0].quantitative_summary.get("mastery_level_counts") if weekly else None
        )
        proficient_start = (
            sum(int(v) for k, v in first_counts.items() if k in {"PROFICIENT", "MASTERED"})
            if isinstance(first_counts, dict)
            else None
        )
        summary: dict[str, Any] = {
            "source": "deterministic_features",
            "cycle": self.cycle,
            "period_days": (request.period_end - request.period_start).days + 1,
            "scope": "ROADMAP" if concept_keys is not None else "USER",
            **_execution_summary(exec_metrics),
            **mastery,
            **proofs,
            "focus_milestone": scope.focus_milestone,
            "weekly_reviews_count": len(weekly),
            "weekly_metrics": [
                _weekly_metrics(week.quantitative_summary)
                for week in sorted(weekly, key=lambda item: item.period_start)
            ],
            "weekly_followup_rate_pct": round(sum(rates) / len(rates), 1) if rates else None,
            "proficient_concepts_count": proficient_now,
            "proficient_concepts_delta": (
                proficient_now - proficient_start if proficient_start is not None else None
            ),
        }
        sufficient = _has_sufficient_data(
            exec_metrics, int(mastery["mastery_count"]), int(proofs["proofs_count"])
        )
        summary["has_sufficient_data"] = sufficient
        return summary, sufficient

    async def execute(
        self, user_id: UUID, request: GenerateMonthlyReviewRequestDTO
    ) -> WeeklyReviewResponseDTO:
        start, end = request.period()
        return await self._run(
            user_id,
            _PeriodRequest(
                roadmap_id=request.roadmap_id,
                period_start=start,
                period_end=end,
                reflection=dict(request.reflection),
                previous_action_marks=dict(request.previous_action_marks),
            ),
        )


def _has_sufficient_data(
    exec_metrics: WeeklyExecutionMetricsDTO, mastery_count: int, proofs_count: int
) -> bool:
    return any(
        (
            exec_metrics.completed_minutes > 0,
            exec_metrics.planned_minutes > 0,
            exec_metrics.completed_sessions_count > 0,
            exec_metrics.planned_tasks_count > 0,
            exec_metrics.overdue_tasks_count > 0,
            mastery_count > 0,
            proofs_count > 0,
        )
    )


__all__ = [
    "GenerateMonthlyReviewUseCase",
    "GenerateWeeklyReviewUseCase",
    "WeeklyReviewWriteScope",
    "WeeklyReviewWriteScopeFactory",
    "extract_allowed_numbers",
    "review_to_dto",
]

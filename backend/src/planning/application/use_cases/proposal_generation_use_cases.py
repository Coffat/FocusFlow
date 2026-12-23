import asyncio
import copy
import json
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from src.account.public_api import (
    AvailabilityQueryPort,
    AvailabilitySnapshotDTO,
    CalendarConnectionQueryPort,
    LearnerMemoryQueryPort,
    LearnerProfileQueryPort,
    QuotaFacadePort,
    UserQueryPort,
)
from src.execution.public_api import ExecutionScheduleSyncPort
from src.planning.application.dtos.planning_dtos import (
    SseJobTicketDTO,
    TaskProposalLLMOutput,
    weekly_commitment_minutes,
)
from src.planning.application.ports.knowledge_base_port import KnowledgeBasePort
from src.planning.application.ports.knowledge_source_repository_port import (
    KnowledgeSourceRepositoryPort,
)
from src.planning.application.ports.milestone_checkpoint_port import (
    MilestoneCheckpointStorePort,
    RedisMilestoneCheckpointStore,
)
from src.planning.application.ports.planning_repository_ports import (
    GoalRepositoryPort,
    MilestoneRepositoryPort,
    RoadmapRepositoryPort,
    ScheduleProposalRepositoryPort,
)
from src.planning.application.ports.schedule_block_repository_port import (
    ScheduleBlockRepositoryPort,
)
from src.planning.application.ports.sse_job_port import (
    IdempotencySlotClaim,
    SseJobPort,
    claim_idempotency_slot_with_wait,
    sanitize_sse_error_details,
)
from src.planning.application.services.effective_availability_service import (
    GetEffectiveAvailabilityUseCase,
)
from src.planning.application.services.existing_schedule_occupancy import (
    expand_existing_schedule_occupancy,
)
from src.planning.application.services.harness_support import (
    compact_context_snapshot,
    load_planning_harness_context_inputs,
)
from src.planning.application.services.knowledge_tool_dispatcher import (
    KnowledgeToolDispatcher,
    RoadmapPipelineStage,
)
from src.planning.application.services.learning_quality import (
    assess_schedule_feasibility,
    resolve_task_resources_from_tool_results,
)
from src.planning.application.services.learning_resource_discovery import (
    GroundedResourceDiscoveryPort,
)
from src.planning.application.services.milestone_scoped_decomposer import (
    JobBudgetClock,
    MilestoneScopedTaskDecomposer,
    MilestoneSubjobProgress,
    calculate_batched_multi_wave_pipeline_budget,
)
from src.planning.application.services.preliminary_feasibility_service import (
    resolve_effective_milestones_for_proposal,
    verify_or_refresh_preliminary_feasibility_for_gate,
)
from src.planning.application.services.roadmap_context_builder import (
    RoadmapContextBuilder,
)
from src.planning.application.services.roadmap_skills import (
    TASK_DECOMPOSER_SKILL,
    build_planning_prompt_registry,
    build_task_decomposer_prompt,
)
from src.planning.application.services.validation_gate import (
    DEFAULT_MAX_RETRIES,
    ProposalValidationGateOrchestrator,
)
from src.planning.domain.exceptions.planning_exceptions import (
    PlanInfeasibleError,
    ProposalValidationGateError,
    RoadmapNotFoundError,
)
from src.planning.domain.models.milestone import Milestone
from src.planning.domain.models.roadmap import Roadmap
from src.planning.domain.models.schedule import (
    ScheduleProposal,
    ScheduleProposalStatus,
)
from src.planning.domain.services.schedule_repair import (
    next_quarter_hour,
    weekly_commitment_warnings,
)
from src.planning.domain.services.spatio_temporal_engine import (
    SpatioTemporalRuleEngine,
    pace_adjusted_effort,
)
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
    ConstraintViolationDTO,
    classify_schedule_completeness,
    safe_parse_iso_date,
    safe_parse_iso_datetime,
)
from src.shared_kernel.application.embedding_port import EmbeddingProviderPort
from src.shared_kernel.application.harness.models import (
    WorkflowRun,
    WorkflowStatus,
    WorkflowStepExecution,
    WorkflowStepStatus,
    WorkflowType,
)
from src.shared_kernel.application.harness.untrusted_context import (
    UntrustedBlockKind,
    format_untrusted_block,
    sanitize_untrusted_text,
)
from src.shared_kernel.application.harness.workflow_port import WorkflowRepositoryPort
from src.shared_kernel.application.llm_port import (
    LLMProviderPort,
    resolve_observable_error_category,
)
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.base import generate_uuid7

logger = logging.getLogger(__name__)


def _resolve_approved_milestones_for_decomposition(
    roadmap: Roadmap,
    milestones: Sequence[Milestone],
) -> list[Milestone]:
    """Enforce preliminary feasibility & versioned FIT_CAPACITY approval before Task Decomposer."""
    return resolve_effective_milestones_for_proposal(
        roadmap,
        milestones,
        require_all_approved_without_prelim=True,
    )


SCHEDULE_PROPOSAL_RESPONSE_SCHEMA: dict[str, Any] = TaskProposalLLMOutput.model_json_schema()

__all__ = [
    "ExecuteScheduleProposalGenerationUseCase",
    "InitiateScheduleProposalGenerationUseCase",
    "SCHEDULE_PROPOSAL_RESPONSE_SCHEMA",
    "build_availability_config_from_snapshot",
    "normalize_proposal_task_ids_and_dependencies",
    "resolve_task_resources_from_tool_results",
]


def build_availability_config_from_snapshot(
    snapshot: AvailabilitySnapshotDTO | None,
) -> AvailabilityConfigurationDTO:
    """Convert cross-context AvailabilitySnapshotDTO into Planning's AvailabilityConfigurationDTO."""
    if snapshot is None:
        return AvailabilityConfigurationDTO(
            mode="MODE_A",
            daily_quota_minutes={
                "monday": 120,
                "tuesday": 120,
                "wednesday": 120,
                "thursday": 120,
                "friday": 120,
                "saturday": 180,
                "sunday": 180,
            },
            default_daily_quota_minutes=120,
        )

    slots: list[AvailabilitySlotDTO] = []
    for raw_slot in snapshot.availability_slots:
        slots.append(
            AvailabilitySlotDTO(
                day_of_week=str(raw_slot.get("day_of_week", "monday")),
                start_time=str(raw_slot.get("start_time", "19:30")),
                end_time=str(raw_slot.get("end_time", "21:30")),
                end_day_offset=int(raw_slot.get("end_day_offset", 0) or 0),
                is_active=bool(raw_slot.get("is_active", True)),
            )
        )

    default_cap = int(snapshot.daily_cap_minutes) if snapshot.daily_cap_minutes > 0 else 120
    quotas_map: dict[str | int, int] = (
        {str(k): int(v) for k, v in snapshot.daily_quota_minutes.items()}
        if snapshot.daily_quota_minutes
        else {}
    )
    return AvailabilityConfigurationDTO(
        mode=snapshot.mode,
        preferences=snapshot.preferences,
        daily_quota_minutes=quotas_map,
        default_daily_quota_minutes=default_cap,
        availability_slots=tuple(slots),
        disabled_weekdays=frozenset(snapshot.disabled_weekdays),
    )


def normalize_proposal_task_ids_and_dependencies(
    proposal_data: dict[str, Any],
) -> dict[str, Any]:
    """Ensure every task in proposal_data has a valid UUID string `task_id` and remap dependency IDs."""
    normalized = dict(proposal_data)
    raw_tasks = normalized.get("tasks", [])
    if not isinstance(raw_tasks, list):
        return normalized

    id_remap: dict[str, str] = {}
    cleaned_tasks: list[dict[str, Any]] = []

    for idx, raw_t in enumerate(raw_tasks):
        if not isinstance(raw_t, dict):
            continue
        t_copy = dict(raw_t)
        raw_tid = str(t_copy.get("task_id") or t_copy.get("id") or f"task_{idx}").strip()
        try:
            valid_uuid = str(UUID(raw_tid))
        except ValueError:
            valid_uuid = str(generate_uuid7())
        id_remap[raw_tid] = valid_uuid
        id_remap[f"task_{idx}"] = valid_uuid
        t_copy["task_id"] = valid_uuid
        cleaned_tasks.append(t_copy)

    raw_deps = normalized.get("dependencies", [])
    cleaned_deps: list[dict[str, Any]] = []
    if isinstance(raw_deps, list):
        for dep in raw_deps:
            if not isinstance(dep, dict):
                continue
            pred_raw = str(dep.get("predecessor_id", "")).strip()
            succ_raw = str(dep.get("successor_id", "")).strip()
            if not pred_raw or not succ_raw:
                continue
            cleaned_deps.append(
                {
                    "predecessor_id": id_remap.get(pred_raw, pred_raw),
                    "successor_id": id_remap.get(succ_raw, succ_raw),
                    "is_mandatory": bool(dep.get("is_mandatory", True)),
                }
            )

    # Also convert any inline `prerequisite_ids` / `depends_on` on tasks into explicit dependencies
    seen_edges = {(d["predecessor_id"], d["successor_id"]) for d in cleaned_deps}
    for t_copy in cleaned_tasks:
        succ_id = str(t_copy["task_id"])
        prereqs = t_copy.get("prerequisite_ids") or t_copy.get("depends_on") or []
        if isinstance(prereqs, list):
            remapped_prereqs: list[str] = []
            for p in prereqs:
                p_str = id_remap.get(str(p).strip(), str(p).strip())
                remapped_prereqs.append(p_str)
                if (p_str, succ_id) not in seen_edges:
                    seen_edges.add((p_str, succ_id))
                    cleaned_deps.append(
                        {
                            "predecessor_id": p_str,
                            "successor_id": succ_id,
                            "is_mandatory": True,
                        }
                    )
            t_copy["prerequisite_ids"] = remapped_prereqs

    normalized["tasks"] = cleaned_tasks
    normalized["dependencies"] = cleaned_deps
    raw_blocks = normalized.get("schedule_blocks")
    if isinstance(raw_blocks, list):
        normalized["schedule_blocks"] = [
            {**block, "task_id": id_remap.get(str(block.get("task_id")), str(block.get("task_id")))}
            for block in raw_blocks
            if isinstance(block, dict)
        ]
    raw_unscheduled = normalized.get("unscheduled_tasks")
    if isinstance(raw_unscheduled, list):
        normalized["unscheduled_tasks"] = [
            {
                **t_item,
                "task_id": id_remap.get(str(t_item.get("task_id")), str(t_item.get("task_id"))),
            }
            for t_item in raw_unscheduled
            if isinstance(t_item, dict)
        ]
    raw_diags = normalized.get("unscheduled_diagnostics")
    if isinstance(raw_diags, list):
        normalized["unscheduled_diagnostics"] = [
            {
                **d_item,
                "task_id": id_remap.get(str(d_item.get("task_id")), str(d_item.get("task_id"))),
            }
            for d_item in raw_diags
            if isinstance(d_item, dict)
        ]
    return normalized


def build_proposal_completed_sse_data(
    saved_proposal: ScheduleProposal,
    *,
    has_soft_overflow: bool | None = None,
    soft_overflow_warnings: list[dict[str, Any]] | None = None,
    judge_status: str | None = None,
    is_partial_schedule: bool | None = None,
    scheduled_tasks_count: int | None = None,
    unscheduled_tasks_count: int | None = None,
    attempts_used: int | None = None,
) -> dict[str, Any]:
    """Build canonical SSE `completed` event payload for live emission and post-commit recovery."""
    proposal_data = (
        saved_proposal.proposal_data if isinstance(saved_proposal.proposal_data, dict) else {}
    )
    raw_tasks = proposal_data.get("tasks", [])
    tasks_list = raw_tasks if isinstance(raw_tasks, list) else []
    total_minutes = sum(
        int(t.get("estimated_minutes", 0) or 0) for t in tasks_list if isinstance(t, dict)
    )
    resolved_warnings = (
        list(soft_overflow_warnings)
        if soft_overflow_warnings is not None
        else list(proposal_data.get("soft_overflow_warnings", []) or [])
    )
    resolved_has_overflow = (
        has_soft_overflow
        if has_soft_overflow is not None
        else bool(proposal_data.get("has_soft_overflow", len(resolved_warnings) > 0))
    )
    default_scheduled = sum(
        1
        for t in tasks_list
        if isinstance(t, dict) and safe_parse_iso_date(t.get("scheduled_date")) is not None
    )
    default_unscheduled = max(0, len(tasks_list) - default_scheduled)
    resolved_scheduled = (
        scheduled_tasks_count
        if scheduled_tasks_count is not None
        else int(proposal_data.get("scheduled_tasks_count", default_scheduled) or 0)
    )
    resolved_unscheduled = (
        unscheduled_tasks_count
        if unscheduled_tasks_count is not None
        else int(proposal_data.get("unscheduled_tasks_count", default_unscheduled) or 0)
    )
    resolved_is_partial = (
        is_partial_schedule
        if is_partial_schedule is not None
        else bool(proposal_data.get("is_partial_schedule", resolved_unscheduled > 0))
    )
    resolved_completeness = str(
        proposal_data.get("schedule_completeness_status")
        or ("PARTIAL" if resolved_is_partial else "FULL")
    )
    return {
        "stage": "COMPLETED",
        "progress": 100,
        "delta_text": "Hoàn tất tạo đề xuất lịch học chi tiết!",
        "deltaText": "Hoàn tất tạo đề xuất lịch học chi tiết!",
        "payload": {
            "proposal_id": str(saved_proposal.id),
            "roadmap_id": str(saved_proposal.roadmap_id),
            "status": saved_proposal.status.value,
            "total_tasks": len(tasks_list),
            "total_planned_minutes": total_minutes,
            "has_soft_overflow": resolved_has_overflow,
            "soft_overflow_warnings": resolved_warnings,
            "judge_status": (
                judge_status
                if judge_status is not None
                else str(proposal_data.get("judge_status") or "PASSED")
            ),
            "is_partial_schedule": resolved_is_partial,
            "scheduled_tasks_count": resolved_scheduled,
            "unscheduled_tasks_count": resolved_unscheduled,
            "unscheduled_tasks": list(proposal_data.get("unscheduled_tasks", []) or []),
            "feasibility": proposal_data.get("feasibility", {}),
            "feasibility_verdict": proposal_data.get("feasibility_verdict", "VERIFIED_FEASIBLE"),
            "schedule_completeness_status": resolved_completeness,
            "attempts_used": (
                attempts_used
                if attempts_used is not None
                else int(proposal_data.get("attempts_used", 1) or 1)
            ),
        },
    }


class ExecuteScheduleProposalGenerationUseCase:
    """Stage 2 Worker / Inline executor for Level-2 AI ScheduleProposal Generation (UC-08 / ADR-009)."""

    def __init__(
        self,
        *,
        goal_repo: GoalRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        milestone_repo: MilestoneRepositoryPort,
        proposal_repo: ScheduleProposalRepositoryPort,
        availability_query_port: AvailabilityQueryPort,
        learner_profile_port: LearnerProfileQueryPort,
        execution_sync_port: ExecutionScheduleSyncPort,
        quota_facade: QuotaFacadePort,
        llm_provider: LLMProviderPort,
        sse_job_store: SseJobPort,
        uow: AsyncUnitOfWork,
        enable_tier3_judge: bool = False,
        knowledge_base: KnowledgeBasePort | None = None,
        user_query_port: UserQueryPort | None = None,
        block_repo: ScheduleBlockRepositoryPort | None = None,
        learner_memory_port: LearnerMemoryQueryPort | None = None,
        knowledge_source_repo: KnowledgeSourceRepositoryPort | None = None,
        embedding_provider: EmbeddingProviderPort | None = None,
        workflow_repo: WorkflowRepositoryPort | None = None,
        calendar_connection_query_port: CalendarConnectionQueryPort | None = None,
        checkpoint_store: MilestoneCheckpointStorePort | None = None,
        quota_heartbeat_fn: Callable[[UUID, int], Awaitable[bool]] | None = None,
        heartbeat_min_interval_seconds: float = 20.0,
        grounded_resource_discovery: GroundedResourceDiscoveryPort | None = None,
        post_commit_sse_retry_delays: tuple[float, ...] = (0.05, 0.1),
    ) -> None:
        self._goal_repo = goal_repo
        self._roadmap_repo = roadmap_repo
        self._milestone_repo = milestone_repo
        self._proposal_repo = proposal_repo
        self._availability_port = availability_query_port
        self._learner_profile_port = learner_profile_port
        self._execution_sync_port = execution_sync_port
        self._quota_facade = quota_facade
        self._llm = llm_provider
        self._sse = sse_job_store
        self._uow = uow
        self._enable_tier3_judge = enable_tier3_judge
        self._kb = knowledge_base
        self._user_query_port = user_query_port
        self._block_repo = block_repo
        self._learner_memory_port = learner_memory_port
        self._knowledge_source_repo = knowledge_source_repo
        self._embedding_provider = embedding_provider
        self._workflow_repo = workflow_repo
        self._calendar_connection_port = calendar_connection_query_port
        self._quota_heartbeat_fn = quota_heartbeat_fn
        self._heartbeat_min_interval_seconds = max(0.0, float(heartbeat_min_interval_seconds))
        self._grounded_resource_discovery = grounded_resource_discovery
        self._post_commit_sse_retry_delays = tuple(
            max(0.0, float(delay)) for delay in post_commit_sse_retry_delays
        )
        self._owns_checkpoint_store = checkpoint_store is None
        self._checkpoint_store = (
            checkpoint_store
            if checkpoint_store is not None
            else RedisMilestoneCheckpointStore(redis_url=get_settings().redis_url)
        )

    async def execute(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        roadmap_id: UUID,
        reservation_id: UUID,
        max_retries: int = DEFAULT_MAX_RETRIES,
        now: datetime | None = None,
        decomposer_architecture_mode: Literal["monolithic", "milestone_scoped"] | None = None,
        budget_clock: JobBudgetClock | None = None,
    ) -> ScheduleProposal:
        initial_settings = get_settings()
        job_started_at = asyncio.get_running_loop().time()
        active_clock = (
            budget_clock
            if budget_clock is not None
            else JobBudgetClock(
                job_started_at=job_started_at,
                total_budget_seconds=float(
                    getattr(initial_settings, "ai_sse_pipeline_timeout_seconds", 55.0)
                ),
                finalize_reserve_seconds=float(
                    getattr(initial_settings, "ai_proposal_finalize_reserve_seconds", 6.0)
                ),
            )
        )
        effective_now = now or datetime.now(UTC)
        reservation_finalized = False
        last_completed_milestones = 0
        total_milestones_count = 0

        async def _release_once(reason: str) -> None:
            nonlocal reservation_finalized
            if reservation_finalized:
                return
            reservation_finalized = True
            async with self._uow:
                try:
                    await self._quota_facade.release_reservation(
                        reservation_id,
                        reason=reason,
                    )
                except Exception as rel_exc:
                    if getattr(rel_exc, "code", None) == "QUOTA_RESERVATION_NOT_FOUND" or (
                        type(rel_exc).__name__ == "QuotaReservationNotFoundError"
                    ):
                        return
                    raise
                await self._uow.commit()

        try:
            roadmap = await self._roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
            if roadmap is None:
                raise RoadmapNotFoundError()

            raw_milestones = await self._milestone_repo.list_by_roadmap_id(roadmap_id)
            milestones = resolve_effective_milestones_for_proposal(
                roadmap,
                raw_milestones,
                require_all_approved_without_prelim=True,
            )
            total_milestones_count = len(milestones)

            goal = await self._goal_repo.get_by_id(roadmap.goal_id)
            user_tz = "Asia/Ho_Chi_Minh"
            if self._user_query_port is not None:
                user_snapshot = await self._user_query_port.get_user_by_id(user_id)
                if user_snapshot is not None and user_snapshot.timezone:
                    user_tz = user_snapshot.timezone

            learner_profile = await self._learner_profile_port.get_learner_profile(user_id)
            prior_knowledge = goal.prior_knowledge_level if goal is not None else "BEGINNER"
            clarification_ctx = (goal.clarification_context or "") if goal is not None else ""

            active_roadmaps = await self._roadmap_repo.list_by_user_id(user_id, status="ACTIVE")
            other_roadmaps = [r for r in active_roadmaps if r.id != roadmap_id]
            other_roadmap_ids = [r.id for r in other_roadmaps]
            roadmap_target_dates = {r.id: r.target_date for r in other_roadmaps}
            existing_tasks = await self._execution_sync_port.get_tasks_for_roadmaps(
                other_roadmap_ids,
                roadmap_target_dates=roadmap_target_dates,
            )
            if self._block_repo is not None:
                existing_tasks = expand_existing_schedule_occupancy(
                    existing_tasks,
                    await self._block_repo.list_by_roadmap_ids(other_roadmap_ids),
                )

            effective_avail_uc = GetEffectiveAvailabilityUseCase(
                availability_query_port=self._availability_port,
                calendar_connection_query_port=self._calendar_connection_port,
                execution_sync_port=self._execution_sync_port,
            )
            effective_avail = await effective_avail_uc.execute(
                user_id=user_id,
                start_date=roadmap.start_date or effective_now.date(),
                target_date=roadmap.target_date,
                timezone=user_tz,
                existing_tasks=existing_tasks,
                exclude_roadmap_id=roadmap_id,
            )
            avail_config = effective_avail.availability_config
            existing_tasks = list(effective_avail.effective_existing_tasks)

            await verify_or_refresh_preliminary_feasibility_for_gate(
                user_id=user_id,
                roadmap=roadmap,
                milestones=raw_milestones,
                goal_repo=self._goal_repo,
                roadmap_repo=self._roadmap_repo,
                milestone_repo=self._milestone_repo,
                proposal_repo=self._proposal_repo,
                availability_query_port=self._availability_port,
                execution_sync_port=self._execution_sync_port,
                block_repo=self._block_repo,
                user_query_port=self._user_query_port,
                calendar_connection_query_port=self._calendar_connection_port,
                uow=self._uow,
                preloaded_avail=avail_config,
                preloaded_existing_tasks=existing_tasks,
                raise_on_stale_fit_capacity=True,
                now=effective_now,
            )
            milestones = resolve_effective_milestones_for_proposal(
                roadmap,
                raw_milestones,
                require_all_approved_without_prelim=True,
            )
            total_milestones_count = len(milestones)
            commitment_minutes = weekly_commitment_minutes(goal)
            avail_config = replace(
                avail_config,
                weekly_commitment_minutes=commitment_minutes,
                not_before=next_quarter_hour(effective_now.astimezone(ZoneInfo(user_tz))),
            )
            # The solver stretches each task by the learner's pace, so hand the AI a budget that
            # lands back on the approved milestone effort after stretching.
            milestones = [
                replace(
                    m,
                    estimated_effort_minutes=pace_adjusted_effort(
                        m.estimated_effort_minutes, float(learner_profile.estimation_bias_beta)
                    ),
                )
                for m in milestones
            ]

            await self._sse.append_event(
                job_id=job_id,
                event="stage",
                status="STREAMING",
                data={
                    "stage": "STREAMING",
                    "progress": 35,
                    "delta_text": "Đang tổng hợp hồ sơ năng lực SRL, lịch rảnh và phân bổ nhiệm vụ...",
                    "deltaText": "Đang tổng hợp hồ sơ năng lực SRL, lịch rảnh và phân bổ nhiệm vụ...",
                },
            )

            sanitized_title = format_untrusted_block(UntrustedBlockKind.GOAL_TITLE, roadmap.title)
            sanitized_desc = format_untrusted_block(
                UntrustedBlockKind.GOAL_RAW_DESCRIPTION, roadmap.description or ""
            )
            start_date_str = (roadmap.start_date or effective_now.date()).isoformat()

            decomposer_tpl = build_planning_prompt_registry().latest(TASK_DECOMPOSER_SKILL.skill_id)
            system_prompt = decomposer_tpl.system_template
            harness_inputs = await load_planning_harness_context_inputs(
                user_id=user_id,
                goal_id=roadmap.goal_id,
                query_text=f"{roadmap.title} {roadmap.description or ''}",
                roadmap_ids=(roadmap.id,),
                milestones=milestones,
                learner_memory_port=self._learner_memory_port,
                knowledge_source_repo=self._knowledge_source_repo,
                embedding_provider=self._embedding_provider,
            )
            if goal is not None:
                structured_ctx = RoadmapContextBuilder.build_task_decomposition_context(
                    goal=goal,
                    roadmap=roadmap,
                    milestones=milestones,
                    availability=avail_config,
                    learner_profile=learner_profile,
                    existing_tasks=existing_tasks,
                    reference_date=effective_now.date(),
                )
                header_markers = (
                    "GENERATE_PROPOSAL_TASKS\n"
                    f"Start Date: {start_date_str}\n"
                    f"Target Date: {roadmap.target_date.isoformat() if roadmap.target_date else 'N/A'}\n"
                    f"Availability Mode: {avail_config.mode}"
                )
            else:
                milestone_lines = [
                    (
                        f"- id={m.id} | seq={m.sequence_order} | "
                        f"title={format_untrusted_block(UntrustedBlockKind.MILESTONE_DATA, m.title)} | "
                        f"outcome_ids={','.join(f'M{m.sequence_order}-O{i}' for i in range(1, len(m.learning_outcomes) + 1))} | "
                        f"required_concepts={','.join(m.required_concepts)} | "
                        f"estimated_effort_minutes={m.estimated_effort_minutes}"
                    )
                    for m in milestones
                ]
                slot_lines = [
                    f"{slot.day_of_week}: {slot.start_time}-{slot.end_time}"
                    for slot in avail_config.availability_slots
                    if slot.is_active
                ]
                header_markers = (
                    "GENERATE_PROPOSAL_TASKS\n"
                    f"Start Date: {start_date_str}\n"
                    f"Target Date: {roadmap.target_date.isoformat() if roadmap.target_date else 'N/A'}\n"
                    f"Availability Mode: {avail_config.mode}\n"
                    "MILESTONE_IDS:\n"
                    + "\n".join(milestone_lines)
                    + "\nAVAILABILITY_SLOTS:\n"
                    + ("\n".join(slot_lines) if slot_lines else "monday: 19:30-21:30")
                )
                structured_ctx = (
                    f"Roadmap: {sanitized_title}\n"
                    f"Description: {sanitized_desc}\n"
                    f"Prior Knowledge Level: {sanitize_untrusted_text(prior_knowledge)}\n"
                    + (
                        "Clarification Context:\n"
                        + format_untrusted_block(
                            UntrustedBlockKind.CLARIFICATION_DATA, clarification_ctx
                        )
                        + "\n"
                        if clarification_ctx
                        else ""
                    )
                    + f"Availability Mode: {avail_config.mode}\n"
                    f"Learner Optimal Session Minutes: {learner_profile.opt_session_minutes}"
                )

            assembled = RoadmapContextBuilder.assemble_harness_context(
                workflow_stage="TASK_DECOMPOSITION",
                base_context_text=structured_ctx,
                learner_diagnostic={
                    "prior_knowledge_level": prior_knowledge,
                    "opt_session_minutes": learner_profile.opt_session_minutes,
                },
                workflow_constraints={
                    "start_date": start_date_str,
                    "target_date": roadmap.target_date.isoformat() if roadmap.target_date else None,
                    "availability_mode": avail_config.mode,
                },
                memory_items=harness_inputs.memory_items,
                concept_masteries=harness_inputs.concept_masteries,
                knowledge_chunks=harness_inputs.knowledge_chunks,
                include_planning_context=False,
            )
            harness_suffix = (
                f"\n\n{assembled.text}"
                if assembled.text
                and (
                    harness_inputs.memory_items
                    or harness_inputs.concept_masteries
                    or harness_inputs.knowledge_chunks
                )
                else ""
            )
            user_prompt = build_task_decomposer_prompt(
                f"{header_markers}\n\n{structured_ctx}{harness_suffix}"
            )

            await self._sse.append_event(
                job_id=job_id,
                event="chunk",
                status="STREAMING",
                data={
                    "stage": "VALIDATING_TIER_1_2_3",
                    "progress": 60,
                    "delta_text": "Đang chia nhỏ bài học và sắp xếp lịch học phù hợp...",
                    "deltaText": "Đang chia nhỏ bài học và sắp xếp lịch học phù hợp...",
                },
            )

            async def _on_retry(
                attempt: int,
                violations: Sequence[ConstraintViolationDTO],
            ) -> None:
                await self._sse.append_event(
                    job_id=job_id,
                    event="validation_retry",
                    status="STREAMING",
                    data={
                        "stage": "VALIDATING_TIER_1_2_3",
                        "progress": min(90, 60 + attempt * 12),
                        "retry_attempt": attempt,
                        "violations": [v.to_dict() for v in violations],
                        "delta_text": (
                            "Phát hiện một vài điểm chưa khớp với quỹ thời gian. "
                            "Đang tự động điều chỉnh lịch học..."
                        ),
                        "deltaText": (
                            "Phát hiện một vài điểm chưa khớp với quỹ thời gian. "
                            "Đang tự động điều chỉnh lịch học..."
                        ),
                    },
                )

            runtime_settings = get_settings()
            effective_max_concurrency = min(
                int(getattr(runtime_settings, "ai_decomposer_max_concurrency", 6)),
                int(getattr(runtime_settings, "ai_max_concurrent_llm_requests", 6)),
            )
            heartbeat_lock = asyncio.Lock()
            last_heartbeat_at: float | None = None

            async def _extend_quota_heartbeat(target_reservation_id: UUID) -> None:
                nonlocal last_heartbeat_at
                if reservation_finalized:
                    return
                async with heartbeat_lock:
                    if reservation_finalized:
                        return
                    now_mono = asyncio.get_running_loop().time()
                    if (
                        last_heartbeat_at is not None
                        and (now_mono - last_heartbeat_at) < self._heartbeat_min_interval_seconds
                    ):
                        return
                    try:
                        if self._quota_heartbeat_fn is not None:
                            await self._quota_heartbeat_fn(target_reservation_id, 120)
                        else:
                            extend_fn = getattr(self._quota_facade, "extend_reservation_ttl", None)
                            if not callable(extend_fn):
                                return
                            maybe_coro = extend_fn(target_reservation_id, ttl_seconds=120)
                            if asyncio.iscoroutine(maybe_coro):
                                await maybe_coro
                        last_heartbeat_at = now_mono
                    except Exception as hb_exc:
                        logger.warning(
                            "proposal_generation_quota_heartbeat_failed",
                            extra={
                                "job_id": str(job_id),
                                "reservation_id": str(target_reservation_id),
                                "error_type": type(hb_exc).__name__,
                            },
                        )

            async def _on_milestone_progress(progress: MilestoneSubjobProgress) -> None:
                nonlocal last_completed_milestones
                last_completed_milestones = max(
                    last_completed_milestones, int(progress.completed_count)
                )
                progress_percent = min(
                    82,
                    60 + round(22 * progress.completed_count / progress.total_count),
                )
                message = (
                    f"Đã hoàn tất cột mốc #{progress.milestone_sequence} "
                    f"({progress.completed_count}/{progress.total_count})."
                )
                await self._sse.append_event(
                    job_id=job_id,
                    event="chunk",
                    status="STREAMING",
                    data={
                        "stage": "DECOMPOSING_MILESTONES",
                        "progress": progress_percent,
                        "milestone_sequence": progress.milestone_sequence,
                        "completed_count": progress.completed_count,
                        "total_count": progress.total_count,
                        "from_checkpoint": progress.from_checkpoint,
                        "delta_text": message,
                        "deltaText": message,
                    },
                )
                if (
                    not reservation_finalized
                    and not progress.from_checkpoint
                    and progress.total_count > effective_max_concurrency
                ):
                    await _extend_quota_heartbeat(reservation_id)

            has_scripted_monolithic_queue = bool(
                getattr(self._llm, "_canned_responses", None)
                or getattr(self._llm, "_responses", None)
            )
            effective_arch_mode = decomposer_architecture_mode or (
                "monolithic"
                if has_scripted_monolithic_queue
                else runtime_settings.decomposer_architecture_mode
            )
            # Release any implicit read-only DB transaction opened during context loading
            # before entering the long-running LLM decomposition pipeline so no DB connection
            # is held IDLE IN TRANSACTION across LLM calls. (Any preliminary-feasibility
            # drift writes in verify_or_refresh_preliminary_feasibility_for_gate were
            # already committed inside their own AsyncUnitOfWork block.)
            if hasattr(self._uow, "rollback"):
                await self._uow.rollback()

            if effective_arch_mode == "milestone_scoped":
                raw_opt_session = getattr(learner_profile, "opt_session_minutes", 60)
                effective_pipeline_budget = calculate_batched_multi_wave_pipeline_budget(
                    milestones,
                    concurrency=min(
                        effective_max_concurrency,
                        int(runtime_settings.ai_pipeline_budget_concurrency),
                    ),
                    opt_session_minutes=int(raw_opt_session if raw_opt_session is not None else 60),
                    max_tasks_per_subjob=int(
                        getattr(runtime_settings, "ai_max_tasks_per_subjob", 10)
                    ),
                    max_minutes_per_subjob=int(
                        getattr(runtime_settings, "ai_max_milestone_minutes_per_subjob", 900)
                    ),
                    base_budget_seconds=float(
                        getattr(runtime_settings, "ai_sse_pipeline_timeout_seconds", 55.0)
                    ),
                    extra_seconds_per_wave=float(
                        getattr(runtime_settings, "ai_multi_wave_extra_seconds_per_wave", 42.0)
                    ),
                    max_budget_seconds=float(
                        getattr(
                            runtime_settings,
                            "ai_multi_wave_max_pipeline_timeout_seconds",
                            300.0,
                        )
                    ),
                )
                if budget_clock is None:
                    active_clock.extend_budget(effective_pipeline_budget)
                active_clock.setup_elapsed_seconds = active_clock.elapsed_seconds()
                scoped_decomposer = MilestoneScopedTaskDecomposer(
                    llm_provider=self._llm,
                    knowledge_base=self._kb,
                    knowledge_source_repo=self._knowledge_source_repo,
                    enable_tier3_judge=self._enable_tier3_judge,
                    workflow_repo=self._workflow_repo,
                    user_id=user_id,
                    goal_id=roadmap.goal_id,
                    roadmap_id=roadmap_id,
                    max_concurrency=effective_max_concurrency,
                    checkpoint_store=self._checkpoint_store,
                    quota=self._quota_facade,
                    reservation_id=reservation_id,
                    grounded_resource_discovery=self._grounded_resource_discovery,
                )
                gate_result = await scoped_decomposer.decompose_and_validate(
                    goal=goal,
                    roadmap=roadmap,
                    milestones=milestones,
                    availability=avail_config,
                    learner_profile=learner_profile,
                    existing_tasks=existing_tasks,
                    harness_inputs=harness_inputs,
                    start_date=roadmap.start_date or effective_now.date(),
                    max_milestone_retries=min(1, max(0, int(max_retries))),
                    on_retry_callback=_on_retry,
                    on_progress_callback=_on_milestone_progress,
                    reference_date=effective_now.date(),
                    pipeline_timeout_seconds=(
                        effective_pipeline_budget if budget_clock is None else None
                    ),
                    job_started_at=active_clock.job_started_at,
                    budget_clock=active_clock,
                )
            else:
                dispatcher: KnowledgeToolDispatcher | None = None
                if self._kb is not None:
                    dispatcher = KnowledgeToolDispatcher(
                        self._kb,
                        stage=RoadmapPipelineStage.TASK_DECOMPOSITION,
                        max_tool_calls=TASK_DECOMPOSER_SKILL.max_tool_calls,
                        timeout_seconds=float(get_settings().llm_tool_timeout_seconds),
                    )

                orchestrator = ProposalValidationGateOrchestrator(
                    llm_provider=self._llm,
                    enable_tier3_judge=self._enable_tier3_judge,
                    workflow_repo=self._workflow_repo,
                    user_id=user_id,
                    goal_id=roadmap.goal_id,
                    roadmap_id=roadmap_id,
                    quota=self._quota_facade,
                    reservation_id=reservation_id,
                )
                valid_mids: set[UUID | str] = {m.id for m in milestones}
                milestone_order_map = {str(m.id): m.sequence_order for m in milestones}
                milestone_summary_for_gate = json.dumps(
                    [
                        {
                            "milestone_id": str(m.id),
                            "sequence_order": m.sequence_order,
                            "title": m.title,
                            "learning_outcomes": list(m.learning_outcomes),
                            "completion_criteria": m.completion_criteria or "",
                            "estimated_effort_minutes": m.estimated_effort_minutes,
                            "required_concepts": list(m.required_concepts),
                        }
                        for m in sorted(milestones, key=lambda item: item.sequence_order)
                    ],
                    ensure_ascii=False,
                )
                gate_result = await orchestrator.generate_and_validate_proposal_with_retry(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_schema=SCHEDULE_PROPOSAL_RESPONSE_SCHEMA,
                    availability=avail_config,
                    valid_milestone_ids=valid_mids,
                    existing_tasks=existing_tasks,
                    current_roadmap_target_date=roadmap.target_date,
                    goal_title=goal.title if goal is not None else roadmap.title,
                    learner_level=prior_knowledge,
                    milestone_summary=milestone_summary_for_gate,
                    max_retries=max_retries,
                    on_retry_callback=_on_retry,
                    start_date=roadmap.start_date or effective_now.date(),
                    milestone_order_map=milestone_order_map,
                    tools=(
                        dispatcher.get_allowed_tool_declarations()
                        if dispatcher is not None
                        else None
                    ),
                    tool_executor=dispatcher.dispatch if dispatcher is not None else None,
                    max_tool_calls=TASK_DECOMPOSER_SKILL.max_tool_calls,
                    thinking_level=TASK_DECOMPOSER_SKILL.thinking_level,
                    deterministic_allocation=True,
                    preferred_session_minutes=learner_profile.opt_session_minutes,
                    estimation_bias_beta=float(learner_profile.estimation_bias_beta),
                    peak_productivity_slots=getattr(learner_profile, "peak_productivity_slots", ()),
                    milestones=milestones,
                    resource_resolver=lambda raw_prop: resolve_task_resources_from_tool_results(
                        raw_prop,
                        dispatcher.collected_resources if dispatcher is not None else (),
                        strict=dispatcher is not None,
                        goal_title=goal.title if goal is not None else roadmap.title,
                    ),
                    prompt_template=decomposer_tpl,
                    memory_items=harness_inputs.memory_items,
                    concept_masteries=harness_inputs.concept_masteries,
                )

            await self._sse.append_event(
                job_id=job_id,
                event="chunk",
                status="STREAMING",
                data={
                    "stage": "VALIDATING_TIER_1_2_3",
                    "progress": 85,
                    "delta_text": "Đã hoàn tất sắp xếp thời gian biểu học tập. Đang lưu đề xuất lịch học...",
                    "deltaText": "Đã hoàn tất sắp xếp thời gian biểu học tập. Đang lưu đề xuất lịch học...",
                },
            )

            normalized_data = normalize_proposal_task_ids_and_dependencies(
                gate_result.validated_proposal_data
            )
            normalized_data["availability_mode"] = avail_config.mode
            available_minutes = SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
                avail_config,
                start_date=roadmap.start_date or effective_now.date(),
                target_date=roadmap.target_date,
                existing_tasks=existing_tasks,
            )
            normalized_tasks = [
                task for task in normalized_data.get("tasks", []) if isinstance(task, dict)
            ]
            feasibility_assessment = assess_schedule_feasibility(
                normalized_tasks,
                available_minutes=available_minutes,
            )
            normalized_data["feasibility"] = feasibility_assessment.to_dict()
            scheduled_tasks_count = sum(
                1
                for t in normalized_tasks
                if safe_parse_iso_date(t.get("scheduled_date")) is not None
            )
            unscheduled_tasks_count = len(normalized_tasks) - scheduled_tasks_count
            raw_blocks = normalized_data.get("schedule_blocks")
            has_blocks = isinstance(raw_blocks, list) and any(
                isinstance(b, dict) for b in raw_blocks
            )
            all_scheduled_have_times = scheduled_tasks_count > 0 and all(
                safe_parse_iso_datetime(t.get("scheduled_start")) is not None
                and safe_parse_iso_datetime(t.get("scheduled_end")) is not None
                for t in normalized_tasks
                if safe_parse_iso_date(t.get("scheduled_date")) is not None
            )
            completeness_status = classify_schedule_completeness(
                total_tasks=len(normalized_tasks),
                scheduled_tasks_count=scheduled_tasks_count,
                unscheduled_tasks_count=unscheduled_tasks_count,
                available_minutes=available_minutes,
                schedulable_ratio=feasibility_assessment.schedulable_ratio,
                feasibility_verdict=gate_result.feasibility_verdict,
                has_schedule_blocks=has_blocks,
                all_scheduled_have_block_times=all_scheduled_have_times,
                allow_partial_schedule=True,
            )
            if completeness_status == "INFEASIBLE":
                raise PlanInfeasibleError(feasibility_assessment.schedulable_ratio)
            if completeness_status == "UNDETERMINED":
                raise ProposalValidationGateError(
                    message="Đề xuất lịch học chưa hoàn chỉnh nên chưa thể lưu. Vui lòng thử lại.",
                    code="AI_SCHEMA_VALIDATION_ERROR",
                )
            normalized_data["feasibility_verdict"] = gate_result.feasibility_verdict
            normalized_data["schedule_completeness_status"] = completeness_status
            normalized_data["availability_source_metadata"] = effective_avail.source_metadata
            schedule_warnings = [
                *effective_avail.warnings,
                *weekly_commitment_warnings(
                    normalized_data.get("schedule_blocks") or [], commitment_minutes
                ),
            ]
            if schedule_warnings:
                existing_adv = list(normalized_data.get("advisory_warnings", []) or [])
                for w in schedule_warnings:
                    if w not in existing_adv:
                        existing_adv.append(w)
                normalized_data["advisory_warnings"] = existing_adv
            normalized_data["attempts_used"] = gate_result.attempts_used
            normalized_data["retry_history"] = list(gate_result.retry_history)
            normalized_data["judge_skipped"] = gate_result.judge_skipped
            normalized_data["judge_status"] = gate_result.judge_status
            normalized_data["is_partial_schedule"] = completeness_status == "PARTIAL"
            normalized_data["scheduled_tasks_count"] = scheduled_tasks_count
            normalized_data["unscheduled_tasks_count"] = unscheduled_tasks_count
            if gate_result.pedagogical_score is not None:
                normalized_data["pedagogical_score"] = gate_result.pedagogical_score
            model_used = getattr(self._llm, "last_model_used", None)
            if model_used:
                normalized_data["model_used"] = model_used
            normalized_data["degraded_model_used"] = bool(
                getattr(self._llm, "last_degraded_model_used", False)
            )
            normalized_data["has_soft_overflow"] = gate_result.has_soft_overflow
            normalized_data["soft_overflow_warnings"] = [
                w.to_dict() for w in gate_result.soft_overflow_warnings
            ]
            normalized_data["source_job_id"] = str(job_id)

            proposal = ScheduleProposal(
                id=generate_uuid7(),
                roadmap_id=roadmap_id,
                user_id=user_id,
                proposal_data=normalized_data,
                original_proposal_data=copy.deepcopy(normalized_data),
                status=ScheduleProposalStatus.DRAFT,
                applied_at=None,
                created_at=effective_now,
                updated_at=effective_now,
            )

            active_clock.assert_can_persist()
            async with self._uow:
                await self._proposal_repo.discard_existing_drafts(roadmap_id, effective_now)
                saved_proposal = await self._proposal_repo.save(proposal)
                billable_completion_tokens = max(
                    int(gate_result.total_completion_tokens or 0),
                    int(gate_result.total_thinking_tokens or 0),
                )
                resolved_model_name = str(
                    model_used or getattr(self._llm, "model_identifier", "gemini-3.8-flash-medium")
                )
                await self._quota_facade.commit_reservation(
                    reservation_id,
                    prompt_tokens=gate_result.total_prompt_tokens,
                    completion_tokens=billable_completion_tokens,
                    model_name=resolved_model_name,
                )
                logger.info(
                    "task_decomposer_completed",
                    extra={
                        "roadmap_id": str(roadmap_id),
                        "proposal_id": str(saved_proposal.id),
                        "model_id": resolved_model_name,
                        "prompt_tokens": gate_result.total_prompt_tokens,
                        "output_tokens": billable_completion_tokens,
                        "completion_tokens": billable_completion_tokens,
                        "thinking_tokens": gate_result.total_thinking_tokens,
                        "attempts_used": gate_result.attempts_used,
                        **active_clock.to_telemetry_dict(),
                    },
                )
                if self._workflow_repo is not None:
                    wf_run_id = generate_uuid7()
                    await self._workflow_repo.add_run(
                        WorkflowRun(
                            id=wf_run_id,
                            user_id=user_id,
                            workflow_type=WorkflowType.SCHEDULE_GENERATION,
                            current_step="TASK_DECOMPOSER",
                            status=WorkflowStatus.COMPLETED,
                            context_snapshot=compact_context_snapshot(
                                goal_id=roadmap.goal_id,
                                roadmap_id=roadmap_id,
                                stage="TASK_DECOMPOSITION",
                                inputs=harness_inputs,
                                layer_tokens=assembled.layer_tokens,
                                prompt_template=decomposer_tpl,
                            ),
                            started_at=effective_now,
                            goal_id=roadmap.goal_id,
                            roadmap_id=roadmap_id,
                            completed_at=effective_now,
                        )
                    )
                    await self._workflow_repo.add_step(
                        WorkflowStepExecution(
                            id=generate_uuid7(),
                            workflow_run_id=wf_run_id,
                            step_name="TASK_DECOMPOSER",
                            step_order=1,
                            status=WorkflowStepStatus.COMPLETED,
                            input_summary={
                                "milestones_count": len(milestones),
                                "availability_mode": avail_config.mode,
                            },
                            output_payload={
                                "proposal_id": str(saved_proposal.id),
                                "attempts_used": gate_result.attempts_used,
                                "pedagogical_score": gate_result.pedagogical_score,
                                "model_id": resolved_model_name,
                                "prompt_tokens": gate_result.total_prompt_tokens,
                                "output_tokens": billable_completion_tokens,
                                "completion_tokens": billable_completion_tokens,
                                "thinking_tokens": gate_result.total_thinking_tokens,
                            },
                            retry_count=max(0, int(gate_result.attempts_used) - 1),
                            started_at=effective_now,
                            completed_at=effective_now,
                        )
                    )
                await self._uow.commit()
            reservation_finalized = True

            completed_sse_data = build_proposal_completed_sse_data(
                saved_proposal,
                has_soft_overflow=gate_result.has_soft_overflow,
                soft_overflow_warnings=[w.to_dict() for w in gate_result.soft_overflow_warnings],
                judge_status=gate_result.judge_status,
                is_partial_schedule=gate_result.is_partial_schedule,
                scheduled_tasks_count=gate_result.scheduled_tasks_count,
                unscheduled_tasks_count=gate_result.unscheduled_tasks_count,
                attempts_used=gate_result.attempts_used,
            )
            last_sse_exc: Exception | None = None
            retry_delays = self._post_commit_sse_retry_delays
            for attempt_idx in range(len(retry_delays) + 1):
                try:
                    await self._sse.append_event(
                        job_id=job_id,
                        event="completed",
                        status="COMPLETED",
                        data=completed_sse_data,
                    )
                    last_sse_exc = None
                    break
                except Exception as sse_exc:
                    last_sse_exc = sse_exc
                    if attempt_idx < len(retry_delays) and retry_delays[attempt_idx] > 0:
                        await asyncio.sleep(retry_delays[attempt_idx])
            if last_sse_exc is not None:
                logger.error(
                    "sse_completed_emit_failed_after_commit",
                    extra={
                        "job_id": str(job_id),
                        "roadmap_id": str(roadmap_id),
                        "proposal_id": str(saved_proposal.id),
                        "attempts": len(retry_delays) + 1,
                        "error_type": type(last_sse_exc).__name__,
                    },
                )
            return saved_proposal

        except asyncio.CancelledError:
            if not reservation_finalized:

                async def _cancel_cleanup() -> None:
                    await _release_once("CANCELLED")
                    await self._sse.append_event(
                        job_id=job_id,
                        event="failed",
                        status="FAILED",
                        data={
                            "stage": "FAILED",
                            "progress": 100,
                            "error": "Yêu cầu tạo đề xuất lịch học đã bị hủy.",
                            "error_code": "CANCELLED",
                        },
                    )

                try:
                    await asyncio.shield(_cancel_cleanup())
                except Exception as release_exc:
                    logging.getLogger(__name__).warning(
                        "proposal_generation_cancel_release_failed",
                        extra={
                            "job_id": str(job_id),
                            "roadmap_id": str(roadmap_id),
                            "error_type": type(release_exc).__name__,
                        },
                    )
            raise

        except Exception as exc:
            error_code, error_message, error_details = sanitize_sse_error_details(
                exc,
                default_code="SCHEDULE_PROPOSAL_GEN_FAILED",
                default_message="Không thể sinh đề xuất lịch học bằng AI. Vui lòng thử lại.",
            )
            logger.warning(
                "proposal_generation_failed",
                extra={
                    "job_id": str(job_id),
                    "roadmap_id": str(roadmap_id),
                    "error_code": error_code,
                    "error_category": resolve_observable_error_category(exc),
                    "error_type": type(exc).__name__,
                    **active_clock.to_telemetry_dict(),
                },
            )
            if not reservation_finalized:
                try:
                    await _release_once(error_code)
                except Exception as release_exc:
                    logging.getLogger(__name__).warning(
                        "proposal_generation_quota_release_failed",
                        extra={
                            "job_id": str(job_id),
                            "roadmap_id": str(roadmap_id),
                            "error_type": type(release_exc).__name__,
                        },
                    )

                violations = (
                    getattr(exc, "violations", [])
                    if isinstance(exc, ProposalValidationGateError)
                    else []
                )
                failed_data: dict[str, Any] = {
                    "stage": "FAILED",
                    "progress": 100,
                    "error": error_message,
                    "error_code": error_code,
                    "violations": violations,
                }
                merged_details = dict(error_details)
                if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
                    completed_attr = getattr(exc, "completed_milestones", None)
                    total_attr = getattr(exc, "total_milestones", None)
                    resumable_attr = getattr(exc, "resumable", None)
                    completed_count = (
                        int(completed_attr)
                        if completed_attr is not None
                        else last_completed_milestones
                    )
                    total_count = (
                        int(total_attr) if total_attr is not None else total_milestones_count
                    )
                    store_is_durable = self._checkpoint_store is not None and bool(
                        getattr(self._checkpoint_store, "is_durable", False)
                    )
                    is_resumable = (
                        (bool(resumable_attr) and store_is_durable)
                        if resumable_attr is not None
                        else (completed_count > 0 and store_is_durable)
                    )
                    failed_data["completed_milestones"] = completed_count
                    failed_data["total_milestones"] = total_count
                    failed_data["resumable"] = is_resumable
                    merged_details["completed_milestones"] = completed_count
                    merged_details["total_milestones"] = total_count
                    merged_details["resumable"] = is_resumable
                    failed_seq_attr = getattr(exc, "failed_milestone_sequence", None)
                    if failed_seq_attr is not None:
                        failed_data["failed_milestone_sequence"] = int(failed_seq_attr)
                        merged_details["failed_milestone_sequence"] = int(failed_seq_attr)
                    failed_data["recommended_action"] = "RETRY_WITH_NEW_IDEMPOTENCY_KEY"
                    merged_details["recommended_action"] = "RETRY_WITH_NEW_IDEMPOTENCY_KEY"

                for detail_key, detail_val in error_details.items():
                    failed_data.setdefault(detail_key, detail_val)
                if merged_details:
                    failed_data["details"] = merged_details

                await self._sse.append_event(
                    job_id=job_id,
                    event="failed",
                    status="FAILED",
                    data=failed_data,
                )
            raise
        finally:
            if self._owns_checkpoint_store:
                close_fn = getattr(self._checkpoint_store, "close", None)
                if callable(close_fn):
                    try:
                        maybe_coro = close_fn()
                        if asyncio.iscoroutine(maybe_coro):
                            await maybe_coro
                    except Exception:
                        logger.debug("checkpoint_store_close_ignored", exc_info=True)


class InitiateScheduleProposalGenerationUseCase:
    """Stage 1 Initiator for Level-2 AI ScheduleProposal Generation (`202 Accepted`, UC-08 / FR-PLAN-001)."""

    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        milestone_repo: MilestoneRepositoryPort,
        quota_facade: QuotaFacadePort,
        sse_job_store: SseJobPort,
        uow: AsyncUnitOfWork,
        executor: ExecuteScheduleProposalGenerationUseCase | None = None,
        goal_repo: GoalRepositoryPort | None = None,
        proposal_repo: ScheduleProposalRepositoryPort | None = None,
        availability_query_port: AvailabilityQueryPort | None = None,
        execution_sync_port: ExecutionScheduleSyncPort | None = None,
        user_query_port: UserQueryPort | None = None,
        block_repo: ScheduleBlockRepositoryPort | None = None,
        calendar_connection_query_port: CalendarConnectionQueryPort | None = None,
    ) -> None:
        self._roadmap_repo = roadmap_repo
        self._milestone_repo = milestone_repo
        self._quota_facade = quota_facade
        self._sse = sse_job_store
        self._uow = uow
        self._executor = executor
        self._goal_repo = goal_repo
        self._proposal_repo = proposal_repo
        self._availability_port = availability_query_port
        self._execution_sync_port = execution_sync_port
        self._user_query_port = user_query_port
        self._block_repo = block_repo
        self._calendar_connection_port = calendar_connection_query_port

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        idempotency_key: str | None = None,
        run_inline: bool = True,
    ) -> SseJobTicketDTO:
        roadmap = await self._roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
        if roadmap is None:
            raise RoadmapNotFoundError()

        operation = f"SCHEDULE_PROPOSAL_GEN:{roadmap_id}"
        cleaned_key = (
            idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
        )
        claim: IdempotencySlotClaim | None = None
        if cleaned_key is not None:
            claim, existing_job = await claim_idempotency_slot_with_wait(
                self._sse,
                user_id=user_id,
                operation=operation,
                idempotency_key=cleaned_key,
            )
            if existing_job is not None:
                return SseJobTicketDTO(
                    job_id=existing_job.job_id,
                    reservation_id=existing_job.reservation_id,
                    roadmap_id=existing_job.roadmap_id,
                    job_type=existing_job.job_type,
                    status=existing_job.status,
                    stream_url=f"/api/v1/roadmaps/jobs/{existing_job.job_id}/stream",
                    is_existing=True,
                )

        committed = False
        try:
            # Enforce FR-PLAN-001, live drift check & versioned FIT_CAPACITY scope guard BEFORE reserving AI quota
            milestones = await self._milestone_repo.list_by_roadmap_id(roadmap_id)
            await verify_or_refresh_preliminary_feasibility_for_gate(
                user_id=user_id,
                roadmap=roadmap,
                milestones=milestones,
                goal_repo=self._goal_repo,
                roadmap_repo=self._roadmap_repo,
                milestone_repo=self._milestone_repo,
                proposal_repo=self._proposal_repo,
                availability_query_port=self._availability_port,
                execution_sync_port=self._execution_sync_port,
                block_repo=self._block_repo,
                user_query_port=self._user_query_port,
                calendar_connection_query_port=self._calendar_connection_port,
                uow=self._uow,
                raise_on_stale_fit_capacity=True,
            )
            approved_milestones = resolve_effective_milestones_for_proposal(
                roadmap,
                milestones,
                require_all_approved_without_prelim=True,
            )

            runtime_settings = get_settings()
            max_concurrency = min(
                int(getattr(runtime_settings, "ai_decomposer_max_concurrency", 6)),
                int(getattr(runtime_settings, "ai_max_concurrent_llm_requests", 6)),
            )
            wave_budget = calculate_batched_multi_wave_pipeline_budget(
                approved_milestones,
                concurrency=min(
                    max_concurrency, int(runtime_settings.ai_pipeline_budget_concurrency)
                ),
                max_tasks_per_subjob=int(getattr(runtime_settings, "ai_max_tasks_per_subjob", 10)),
                max_minutes_per_subjob=int(
                    getattr(runtime_settings, "ai_max_milestone_minutes_per_subjob", 900)
                ),
                base_budget_seconds=float(
                    getattr(runtime_settings, "ai_sse_pipeline_timeout_seconds", 55.0)
                ),
                extra_seconds_per_wave=float(
                    getattr(runtime_settings, "ai_multi_wave_extra_seconds_per_wave", 42.0)
                ),
                max_budget_seconds=float(
                    getattr(
                        runtime_settings,
                        "ai_multi_wave_max_pipeline_timeout_seconds",
                        300.0,
                    )
                ),
            )
            initial_ttl = min(360, max(120, int(wave_budget) + 60))

            async with self._uow:
                try:
                    reservation_id = await self._quota_facade.reserve_quota(
                        user_id=user_id,
                        operation_type="SCHEDULE_PROPOSAL_GEN",
                        cost=1,
                        ttl_seconds=initial_ttl,
                    )
                except TypeError:
                    reservation_id = await self._quota_facade.reserve_quota(
                        user_id=user_id,
                        operation_type="SCHEDULE_PROPOSAL_GEN",
                        cost=1,
                    )
                job_id = generate_uuid7()
                job_record = await self._sse.create_job(
                    job_id=job_id,
                    user_id=user_id,
                    roadmap_id=roadmap_id,
                    reservation_id=reservation_id,
                    job_type="SCHEDULE_PROPOSAL_GEN",
                    operation=operation,
                    idempotency_key=cleaned_key,
                    register_idempotency=False,
                )
                await self._sse.append_event(
                    job_id=job_id,
                    event="stage",
                    status="RESERVED",
                    data={
                        "stage": "RESERVED",
                        "progress": 10,
                        "delta_text": "Đã sẵn sàng lượt dùng AI. Đang khởi tạo đề xuất lịch học chi tiết...",
                        "deltaText": "Đã sẵn sàng lượt dùng AI. Đang khởi tạo đề xuất lịch học chi tiết...",
                    },
                )
                await self._uow.commit()
                committed = True
            if cleaned_key is not None and claim is not None and claim.token is not None:
                await self._sse.finalize_idempotency_slot(
                    user_id=user_id,
                    operation=operation,
                    idempotency_key=cleaned_key,
                    token=claim.token,
                    job_id=job_id,
                )
        except BaseException:
            if (
                not committed
                and cleaned_key is not None
                and claim is not None
                and claim.token is not None
            ):
                try:
                    await self._sse.release_idempotency_slot(
                        user_id=user_id,
                        operation=operation,
                        idempotency_key=cleaned_key,
                        token=claim.token,
                    )
                except Exception:
                    pass
            raise

        if run_inline and self._executor is not None:
            try:
                await self._executor.execute(
                    job_id=job_id,
                    user_id=user_id,
                    roadmap_id=roadmap_id,
                    reservation_id=reservation_id,
                )
            except Exception as exec_exc:
                logging.getLogger(__name__).warning(
                    "proposal_generation_inline_failed",
                    extra={
                        "job_id": str(job_id),
                        "roadmap_id": str(roadmap_id),
                        "error_type": type(exec_exc).__name__,
                    },
                )

        updated_job = await self._sse.get_job_for_user(job_id=job_id, user_id=user_id)
        return SseJobTicketDTO(
            job_id=job_record.job_id,
            reservation_id=job_record.reservation_id,
            roadmap_id=job_record.roadmap_id,
            job_type=job_record.job_type,
            status=updated_job.status,
            stream_url=f"/api/v1/roadmaps/jobs/{job_record.job_id}/stream",
        )

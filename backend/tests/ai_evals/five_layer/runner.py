"""Orchestrator, checkpoint/resume engine, and statistical aggregator for 5-layer evaluation."""

from __future__ import annotations

import asyncio
import calendar
import json
import math
import random
import re
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from src.account.public_api import AvailabilitySnapshotDTO
from src.evaluation.application.dtos.intelligence import (
    GenerateMonthlyReviewRequestDTO,
    GenerateWeeklyReviewRequestDTO,
    SubmitProofRequestDTO,
)
from src.evaluation.application.use_cases.periodic_review import (
    GenerateMonthlyReviewUseCase,
    GenerateWeeklyReviewUseCase,
)
from src.evaluation.application.use_cases.prove_mode import (
    GenerateMilestoneProofUseCase,
    SubmitMilestoneProofUseCase,
)
from src.evaluation.domain.models.intelligence import MilestoneProof, WeeklyReview
from src.evaluation.domain.services.prove_mode_policy import ProvePolicyConfig
from src.execution.public_api import (
    MilestoneEvidenceDTO,
    MilestoneTaskEvidenceDTO,
    TakeawayEvidenceDTO,
    WeeklyExecutionMetricsDTO,
)
from src.planning.application.dtos.planning_dtos import ClarificationContextPayload
from src.planning.application.ports.milestone_checkpoint_port import (
    InMemoryMilestoneCheckpointStore,
)
from src.planning.application.services.clarification_gap_analysis import GapStatus
from src.planning.application.services.learning_resource_discovery import (
    GroundedResourceDiscoveryPort,
)
from src.planning.application.use_cases.milestone_use_cases import (
    ApproveMilestonesUseCase,
    ExecuteMilestoneGenerationUseCase,
)
from src.planning.application.use_cases.proposal_generation_use_cases import (
    ExecuteScheduleProposalGenerationUseCase,
)
from src.planning.application.use_cases.proposal_management_use_cases import (
    ApplyScheduleProposalUseCase,
)
from src.planning.domain.exceptions.planning_exceptions import (
    PartialScheduleConfirmationRequiredError,
    ScopeApprovalRequiredError,
    SoftOverflowConfirmationRequiredError,
)
from src.planning.domain.models.goal import Goal
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)
from src.planning.infrastructure.adapters.grounded_resource_discovery import (
    build_grounded_resource_discovery_from_settings,
)
from src.planning.public_api import (
    MilestoneExecutionContextDTO,
    MilestoneOwnershipDTO,
)
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.base import generate_uuid7
from src.shared_kernel.infrastructure.sse.job_store import InMemorySseJobStore
from tests.ai_evals.five_layer.auditors import (
    audit_layer1_milestones,
    audit_layer2_tasks_and_schedule,
    audit_layer3_prove_mode,
    audit_layer4_weekly_review,
    audit_layer5_monthly_review,
    audit_resource_urls_live,
)
from tests.ai_evals.five_layer.judge_and_sim import (
    ALL_22_CRITERIA_IDS,
    EVAL_LOOP_CRITERIA_IDS,
    ROADMAP_CRITERIA_IDS,
    EvidenceAnchoredJudge,
    LearnerSimulator,
    build_five_layer_blind_pack,
)
from tests.ai_evals.five_layer.ports import (
    CURRENT_STAGE,
    BudgetExceededError,
    BudgetTracker,
    FiveLayerMockLLMAdapter,
    InMemAvailabilityPort,
    InMemBlockRepo,
    InMemChangeLogPort,
    InMemEvaluationRepo,
    InMemExecSyncPort,
    InMemGoalRepo,
    InMemKnowledgeBasePort,
    InMemKnowledgeSourceRepo,
    InMemLearnerMemoryPort,
    InMemLearnerProfilePort,
    InMemMilestoneEvidencePort,
    InMemMilestoneOwnershipPort,
    InMemMilestoneRepo,
    InMemPlanningBridgePort,
    InMemProposalRepo,
    InMemQuotaFacade,
    InMemRoadmapRepo,
    InMemScheduleRepo,
    InMemUoW,
    InMemUserQueryPort,
    InMemWeeklyMetricsPort,
    InMemWorkflowRepo,
    RecordingLLMProvider,
)

DATASETS_DIR = Path(__file__).resolve().parent.parent / "datasets"
DEFAULT_DIVERSE_GOALS_PATH = DATASETS_DIR / "diverse_5layer_18_goals.jsonl"
DEFAULT_EDGE_CASES_PATH = DATASETS_DIR / "diverse_edge_20_cases.jsonl"

EVAL07_LATENCY_TARGET_S: float = 60.0
NFR_PERF_001_CAP_S: float = 60.0
STANDARD_ROADMAP_MAX_MILESTONES: int = 6
EVAL08_COST_TARGET_USD: float = 0.30
EVAL08_LONG_COST_PER_MILESTONE_USD: float = 0.05


def _milestone_count(run: dict[str, Any]) -> int:
    audit = (run.get("audits") or {}).get("layer1_milestone") or {}
    return int(run.get("milestone_count") or audit.get("milestones_count") or 1)


def _planning_ms(run: dict[str, Any]) -> float:
    return float((run.get("latencies_ms") or {}).get("planning_total_ms", 0.0))


def _planning_cost(run: dict[str, Any]) -> float:
    return float(run.get("planning_cost_usd", 0.0) or 0.0)


def split_by_roadmap_length(
    runs: Sequence[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split runs into standard (<= 6 milestones) and long roadmaps, as in EVAL-07/EVAL-08."""
    standard = [r for r in runs if _milestone_count(r) <= STANDARD_ROADMAP_MAX_MILESTONES]
    long = [r for r in runs if _milestone_count(r) > STANDARD_ROADMAP_MAX_MILESTONES]
    return standard, long


def nfr_perf_001_budget_s(milestone_count: int) -> float:
    """NFR-PERF-001 pipeline budget: 60s for one wave, +42s per extra wave, 300s at most."""
    waves = max(1, math.ceil(milestone_count / STANDARD_ROADMAP_MAX_MILESTONES))
    return min(300.0, NFR_PERF_001_CAP_S + 42.0 * (waves - 1))


_EXC_SECRET_PATTERN = re.compile(
    r"(?i)(AIza[0-9A-Za-z_-]{10,}|sk-[0-9A-Za-z_-]{10,}|ghp_[0-9A-Za-z]{10,}|Bearer\s+[0-9A-Za-z._-]+)"
)


def _sanitize_exc(exc: BaseException) -> str:
    msg = f"{type(exc).__name__}: {exc}"
    return _EXC_SECRET_PATTERN.sub("[REDACTED_SECRET]", msg)[:500]


# ---------------------------------------------------------------------------
# Dataset Loaders & Fixture Builders
# ---------------------------------------------------------------------------
def load_diverse_goals(path: Path = DEFAULT_DIVERSE_GOALS_PATH) -> list[dict[str, Any]]:
    rows = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    ids = [str(r.get("scenario_id") or "") for r in rows]
    if len(ids) != len(set(ids)) or any(not sid for sid in ids):
        raise ValueError(f"Diverse goals dataset {path} has duplicate or empty scenario_id")
    return rows


def load_edge_cases(path: Path = DEFAULT_EDGE_CASES_PATH) -> list[dict[str, Any]]:
    rows = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    ids = [str(r.get("scenario_id") or "") for r in rows]
    if len(ids) != len(set(ids)) or any(not sid for sid in ids):
        raise ValueError(f"Edge cases dataset {path} has duplicate or empty scenario_id")
    return rows


def _build_availability_config(raw: dict[str, Any]) -> AvailabilityConfigurationDTO:
    mode_str = str(raw.get("mode", "MODE_A")).upper()
    slots = tuple(
        AvailabilitySlotDTO(
            day_of_week=str(slot.get("day_of_week", "monday")).lower(),
            start_time=str(slot.get("start_time", "19:30")),
            end_time=str(slot.get("end_time", "21:30")),
            end_day_offset=int(slot.get("end_day_offset", 0) or 0),
            is_active=bool(slot.get("is_active", True)),
        )
        for slot in (raw.get("availability_slots") or [])
        if isinstance(slot, dict)
    )
    quotas = {str(k).lower(): int(v) for k, v in dict(raw.get("daily_quota_minutes") or {}).items()}
    return AvailabilityConfigurationDTO(
        mode=mode_str,
        daily_quota_minutes=quotas,
        default_daily_quota_minutes=int(raw.get("default_daily_quota_minutes", 90) or 90),
        availability_slots=slots,
        disabled_weekdays=frozenset(str(d).lower() for d in (raw.get("disabled_weekdays") or [])),
        timezone="Asia/Ho_Chi_Minh",
    )


def _build_availability_snapshot(
    user_id: UUID,
    raw: dict[str, Any],
    weekly_hours: float,
) -> AvailabilitySnapshotDTO:
    quotas = {str(k).lower(): int(v) for k, v in dict(raw.get("daily_quota_minutes") or {}).items()}
    slots = tuple(dict(s) for s in (raw.get("availability_slots") or []) if isinstance(s, dict))
    disabled = tuple(str(d).lower() for d in (raw.get("disabled_weekdays") or []))
    return AvailabilitySnapshotDTO(
        user_id=user_id,
        mode=str(raw.get("mode", "MODE_A")).upper(),
        daily_cap_minutes=int(raw.get("default_daily_quota_minutes", 90) or 90),
        weekly_capacity_minutes=max(60, int(round(float(weekly_hours) * 60))),
        updated_at="2026-12-14T00:00:00Z",
        daily_quota_minutes=quotas,
        availability_slots=slots,
        disabled_weekdays=disabled,
        calendar_integration_mode="NONE",
        is_persisted=True,
    )


def _build_clarification_json(scenario: dict[str, Any]) -> str:
    raw_answers = scenario.get("clarification_answers")
    if not isinstance(raw_answers, dict) or not raw_answers:
        return ""
    answers_list = [
        {
            "question_id": f"q_{idx}",
            "question_text": f"Làm rõ chiều {dim}",
            "diagnostic_dimension": str(dim).upper(),
            "answer": str(ans),
        }
        for idx, (dim, ans) in enumerate(raw_answers.items(), start=1)
    ]
    facts_list = [
        {
            "dimension": str(dim).upper(),
            "status": GapStatus.KNOWN.value,
            "provenance": "USER_CONFIRMED",
            "value": str(ans),
        }
        for dim, ans in raw_answers.items()
    ]
    payload = ClarificationContextPayload(
        session_id=str(generate_uuid7()),
        status="ANSWERED",
        answers=answers_list,
        facts=facts_list,
        rounds_completed=1,
        weekly_commitment_hours=float(scenario.get("weekly_commitment_hours", 6.0) or 6.0),
    )
    return payload.to_json_str()


def build_default_provider_factory(*, live: bool) -> Callable[[], LLMProviderPort]:
    if not live:
        return lambda: FiveLayerMockLLMAdapter()
    from src.shared_kernel.infrastructure.external_ai.litellm_adapter import LiteLLMAdapter

    settings = get_settings()
    return lambda: LiteLLMAdapter(settings=settings)


def _serialize_milestone(m: Milestone) -> dict[str, Any]:
    return {
        "id": str(m.id),
        "sequence_order": m.sequence_order,
        "phase_order": m.phase_order,
        "phase_name": m.phase_name,
        "title": m.title,
        "description": m.description,
        "learning_outcomes": list(m.learning_outcomes),
        "completion_criteria": m.completion_criteria,
        "estimated_effort_minutes": int(m.estimated_effort_minutes),
        "required_concepts": list(m.required_concepts),
        "unverified_concepts": list(m.unverified_concepts),
        "status": m.status.value,
    }


def _serialize_review(r: Any) -> dict[str, Any]:
    return {
        "period_start": r.period_start.isoformat(),
        "period_end": r.period_end.isoformat(),
        "review_cycle": r.review_cycle,
        "strengths_feedback": r.strengths_feedback,
        "bottlenecks_feedback": r.bottlenecks_feedback,
        "action_recommendations": r.action_recommendations,
        "action_items": list(r.action_items),
        "action_followup": list(r.action_followup),
        "quantitative_summary": dict(r.quantitative_summary),
    }


# ---------------------------------------------------------------------------
# Chained 5-Layer E2E Trial Executor
# ---------------------------------------------------------------------------
async def run_chained_e2e_trial(
    scenario: dict[str, Any],
    trial_idx: int,
    *,
    live: bool,
    provider_factory: Callable[[], LLMProviderPort],
    simulator: LearnerSimulator,
    judge: EvidenceAnchoredJudge,
    budget_tracker: BudgetTracker | None = None,
    url_cache: dict[str, dict[str, Any]] | None = None,
    skip_http_check: bool = False,
    planning_only: bool = False,
) -> dict[str, Any]:
    """Execute one full 5-layer closed-loop trial through real FocusFlow use cases.

    ``planning_only`` stops after the applied schedule (EVAL-07 latency measurement).
    """
    t_trial_start = time.perf_counter()
    scenario_id = str(scenario["scenario_id"])
    now = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)

    user_id = generate_uuid7()
    goal_id = generate_uuid7()
    roadmap_id = generate_uuid7()
    start_d = date.fromisoformat(str(scenario["start_date"]))
    target_d = date.fromisoformat(str(scenario["target_date"]))
    weekly_hours = float(scenario.get("weekly_commitment_hours", 6.0) or 6.0)

    avail_raw = dict(scenario.get("availability") or {})
    avail_cfg = _build_availability_config(avail_raw)
    avail_snap = _build_availability_snapshot(user_id, avail_raw, weekly_hours)

    goal_raw = dict(scenario["goal"])
    goal = Goal(
        id=goal_id,
        user_id=user_id,
        title=str(goal_raw["title"]),
        raw_description=str(goal_raw.get("raw_description") or ""),
        target_date=target_d,
        prior_knowledge_level=str(
            goal_raw.get("prior_knowledge_level") or scenario.get("learner_level") or "INTERMEDIATE"
        ),
        clarification_context=_build_clarification_json(scenario),
        created_at=now,
        updated_at=now,
    )
    roadmap = Roadmap(
        id=roadmap_id,
        user_id=user_id,
        goal_id=goal_id,
        title=goal.title,
        description=goal.raw_description,
        status=RoadmapStatus.INITIALIZED,
        start_date=start_d,
        target_date=target_d,
        created_at=now,
        updated_at=now,
    )

    # Wire clean in-memory repositories & ports (zero monkeypatching)
    uow = InMemUoW()
    goal_repo = InMemGoalRepo(goal)
    roadmap_repo = InMemRoadmapRepo(roadmap)
    milestone_repo = InMemMilestoneRepo(roadmap_id, ())
    proposal_repo = InMemProposalRepo()
    schedule_repo = InMemScheduleRepo()
    block_repo = InMemBlockRepo()
    avail_port = InMemAvailabilityPort(avail_snap)
    profile_port = InMemLearnerProfilePort(
        user_id,
        opt_session_minutes=int(scenario.get("opt_session_minutes", 60) or 60),
        peak_productivity_slots=tuple(scenario.get("peak_productivity_slots") or ("EVENING",)),
    )
    exec_sync_port = InMemExecSyncPort()
    change_log_port = InMemChangeLogPort()
    user_query_port = InMemUserQueryPort(user_id)
    quota_facade = InMemQuotaFacade()
    workflow_repo = InMemWorkflowRepo()
    kb_port = InMemKnowledgeBasePort()
    ks_repo = InMemKnowledgeSourceRepo(
        user_id=user_id,
        goal_id=goal_id,
        rag_chunks=scenario.get("rag_chunks") or (),
        now=now,
    )
    memory_port = InMemLearnerMemoryPort(
        user_id,
        memories=scenario.get("learner_memories") or (),
        concept_masteries=scenario.get("concept_masteries") or (),
        now=now,
    )
    sse_store = InMemorySseJobStore()

    recorder = RecordingLLMProvider(
        provider_factory(),
        budget_tracker=budget_tracker,
        billable=live,
    )
    stage_latencies_ms: dict[str, float] = {}

    try:
        # ------------------------------------------------------------------
        # Layer 1: ExecuteMilestoneGenerationUseCase + ApproveMilestonesUseCase
        # ------------------------------------------------------------------
        t1 = time.perf_counter()
        tok1 = CURRENT_STAGE.set("layer1_milestone")
        try:
            ms_uc = ExecuteMilestoneGenerationUseCase(
                goal_repo=goal_repo,
                roadmap_repo=roadmap_repo,
                milestone_repo=milestone_repo,
                quota_facade=quota_facade,
                llm_provider=recorder,
                sse_job_store=sse_store,
                uow=uow,
                knowledge_base=kb_port,
                learner_memory_port=memory_port,
                knowledge_source_repo=ks_repo,
                workflow_repo=workflow_repo,
                availability_query_port=avail_port,
                execution_sync_port=exec_sync_port,
                block_repo=block_repo,
                user_query_port=user_query_port,
                proposal_repo=proposal_repo,
                post_commit_sse_retry_delays=(),
            )
            ms_job_id = generate_uuid7()
            ms_res_id = await quota_facade.reserve_quota(user_id, "MILESTONE_GEN")
            await sse_store.create_job(
                job_id=ms_job_id,
                user_id=user_id,
                roadmap_id=roadmap_id,
                reservation_id=ms_res_id,
                job_type="MILESTONE_GEN:FULL_SCOPE",
                operation=f"MILESTONE_GEN:FULL_SCOPE:{roadmap_id}",
            )
            generated_milestones = await ms_uc.execute(
                job_id=ms_job_id,
                user_id=user_id,
                roadmap_id=roadmap_id,
                reservation_id=ms_res_id,
                now=now,
                generation_strategy=(
                    "FIT_CAPACITY" if scenario.get("expect_fit_capacity") else "FULL_SCOPE"
                ),
            )
        finally:
            CURRENT_STAGE.reset(tok1)

        approve_uc = ApproveMilestonesUseCase(
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            uow=uow,
            goal_repo=goal_repo,
            proposal_repo=proposal_repo,
            availability_query_port=avail_port,
            execution_sync_port=exec_sync_port,
            user_query_port=user_query_port,
            block_repo=block_repo,
        )
        scope_approval_required = False
        try:
            approved_all = await approve_uc.execute(user_id=user_id, roadmap_id=roadmap_id, now=now)
        except ScopeApprovalRequiredError as scope_exc:
            scope_approval_required = True
            approved_all = await approve_uc.execute(
                user_id=user_id,
                roadmap_id=roadmap_id,
                accept_fit_capacity=True,
                confirmed_scope_proposal_version=scope_exc.scope_proposal_version or 1,
                now=now,
            )

        stage_latencies_ms["layer1_milestone_ms"] = round((time.perf_counter() - t1) * 1000.0, 2)
        approved_milestones = [m for m in approved_all if m.status == MilestoneStatus.APPROVED]
        if not approved_milestones:
            approved_milestones = list(approved_all)

        layer1_audit = audit_layer1_milestones(
            generated_milestones,
            scenario=scenario,
            availability=avail_cfg,
            roadmap_metadata=dict(roadmap.planning_metadata or {}),
            prerequisite_graphs=kb_port.fetched_graphs,
            scope_approval_required=scope_approval_required,
        )

        # ------------------------------------------------------------------
        # Layer 2: ExecuteScheduleProposalGenerationUseCase + ApplyScheduleProposalUseCase
        # ------------------------------------------------------------------
        t2 = time.perf_counter()
        tok2 = CURRENT_STAGE.set("layer2_decomposer")
        try:
            prop_uc = ExecuteScheduleProposalGenerationUseCase(
                goal_repo=goal_repo,
                roadmap_repo=roadmap_repo,
                milestone_repo=milestone_repo,
                proposal_repo=proposal_repo,
                availability_query_port=avail_port,
                learner_profile_port=profile_port,
                execution_sync_port=exec_sync_port,
                quota_facade=quota_facade,
                llm_provider=recorder,
                sse_job_store=sse_store,
                uow=uow,
                enable_tier3_judge=False,
                knowledge_base=kb_port,
                user_query_port=user_query_port,
                block_repo=block_repo,
                learner_memory_port=memory_port,
                knowledge_source_repo=ks_repo,
                workflow_repo=workflow_repo,
                grounded_resource_discovery=eval_resource_discovery(live),
                checkpoint_store=InMemoryMilestoneCheckpointStore(),
                post_commit_sse_retry_delays=(),
            )
            prop_job_id = generate_uuid7()
            prop_res_id = await quota_facade.reserve_quota(user_id, "PROPOSAL_GEN")
            await sse_store.create_job(
                job_id=prop_job_id,
                user_id=user_id,
                roadmap_id=roadmap_id,
                reservation_id=prop_res_id,
                job_type="PROPOSAL_GEN",
                operation=f"PROPOSAL_GEN:{roadmap_id}",
            )
            proposal = await prop_uc.execute(
                job_id=prop_job_id,
                user_id=user_id,
                roadmap_id=roadmap_id,
                reservation_id=prop_res_id,
                now=now,
                decomposer_architecture_mode="milestone_scoped",
            )
        finally:
            CURRENT_STAGE.reset(tok2)

        apply_uc = ApplyScheduleProposalUseCase(
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            proposal_repo=proposal_repo,
            schedule_repo=schedule_repo,
            block_repo=block_repo,
            availability_query_port=avail_port,
            execution_sync_port=exec_sync_port,
            schedule_change_log_port=change_log_port,
            uow=uow,
            user_query_port=user_query_port,
            goal_repo=goal_repo,
        )
        soft_overflow_confirmed = False
        partial_schedule_confirmed = False
        for _apply_try in range(3):
            try:
                await apply_uc.execute(
                    user_id=user_id,
                    roadmap_id=roadmap_id,
                    proposal_id=proposal.id,
                    confirm_soft_overflow=soft_overflow_confirmed,
                    confirm_warnings=soft_overflow_confirmed,
                    confirm_partial_schedule=partial_schedule_confirmed,
                    tier="PRO",
                    now=now,
                )
                break
            except SoftOverflowConfirmationRequiredError:
                soft_overflow_confirmed = True
            except PartialScheduleConfirmationRequiredError:
                partial_schedule_confirmed = True

        stage_latencies_ms["layer2_decomposer_ms"] = round((time.perf_counter() - t2) * 1000.0, 2)

        proposal_data = dict(proposal.proposal_data or {})
        tasks_list = [t for t in (proposal_data.get("tasks") or []) if isinstance(t, dict)]
        layer2_audit = audit_layer2_tasks_and_schedule(
            proposal_data,
            approved_milestones=approved_milestones,
            scenario=scenario,
            availability=avail_cfg,
            memory_items=await memory_port.list_active_memory_items(user_id),
            concept_masteries=memory_port.all_snapshots(),
        )
        layer2_audit["soft_overflow_confirmed"] = soft_overflow_confirmed
        layer2_audit["partial_schedule_confirmed"] = partial_schedule_confirmed

        url_audit: dict[str, Any] = {
            "skipped": bool((not live) or skip_http_check),
            "total_urls": len(layer2_audit.get("resource_urls") or []),
            "live_rate": None,
            "hard_dead_rate": None,
            "category_counts": {},
        }
        if live and not skip_http_check and layer2_audit.get("resource_urls"):
            url_audit = await audit_resource_urls_live(
                layer2_audit["resource_urls"],
                cache=url_cache if url_cache is not None else {},
            )
            url_audit["skipped"] = False

        if planning_only:
            stage_latencies_ms["planning_total_ms"] = round(
                stage_latencies_ms["layer1_milestone_ms"]
                + stage_latencies_ms["layer2_decomposer_ms"],
                2,
            )
            planning_telemetry = recorder.stage_summary()
            return {
                "status": "COMPLETED",
                "scenario_id": scenario_id,
                "trial_idx": trial_idx,
                "latencies_ms": stage_latencies_ms,
                "llm_telemetry": planning_telemetry,
                "planning_cost_usd": round(
                    sum(float(v.get("cost_usd", 0.0)) for v in planning_telemetry.values()), 8
                ),
                "milestone_count": len(approved_milestones),
                "task_count": len(tasks_list),
                "partial_schedule": partial_schedule_confirmed,
                "audits": {
                    "layer1_milestone": layer1_audit,
                    "layer2_tasks_schedule": layer2_audit,
                },
            }

        # ------------------------------------------------------------------
        # Layer 3: Prove Mode (Generate + Paired Contrastive Grading)
        # ------------------------------------------------------------------
        t3 = time.perf_counter()
        target_ms = next(
            (
                m
                for m in approved_milestones
                if any(str(t.get("milestone_id")) == str(m.id) for t in tasks_list)
            ),
            approved_milestones[0],
        )
        ms_tasks_titles = tuple(
            str(t.get("title") or "")
            for t in tasks_list
            if str(t.get("milestone_id")) == str(target_ms.id)
        )
        ownership_dtos = [
            MilestoneOwnershipDTO(
                milestone_id=m.id,
                roadmap_id=roadmap_id,
                user_id=user_id,
                title=m.title,
                description=m.description,
                learning_outcomes=m.learning_outcomes,
                completion_criteria=m.completion_criteria,
                required_concepts=m.required_concepts,
                unverified_concepts=m.unverified_concepts,
                task_titles=tuple(
                    str(t.get("title") or "")
                    for t in tasks_list
                    if str(t.get("milestone_id")) == str(m.id)
                ),
            )
            for m in approved_milestones
        ]
        ownership_port = InMemMilestoneOwnershipPort(
            roadmap_id=roadmap_id, user_id=user_id, milestones=ownership_dtos
        )
        evidence_dto = simulator.build_simulated_takeaways(
            milestone=target_ms,
            tasks=tasks_list,
            scenario=scenario,
            now=now + timedelta(days=6),
        )
        evidence_port = InMemMilestoneEvidencePort({target_ms.id: evidence_dto})
        eval_repo = InMemEvaluationRepo()

        tok3_gen = CURRENT_STAGE.set("layer3_prove_gen")
        try:
            gen_proof_uc = GenerateMilestoneProofUseCase(
                eval_repo,  # type: ignore[arg-type]
                ownership_port,
                uow,
                evidence_port=evidence_port,
                learner_memory_port=memory_port,
                workflow_repo=workflow_repo,
                llm_provider=recorder,
                policy_config=ProvePolicyConfig(),
                clock=lambda: now + timedelta(days=6),
            )
            gen_proof_res = await gen_proof_uc.execute(user_id, target_ms.id)
        finally:
            CURRENT_STAGE.reset(tok3_gen)

        stored_proof = eval_repo.proofs[gen_proof_res.proof_id]
        sim_profile = scenario.get("simulation_profile") or {}
        weak_mode_raw = str(sim_profile.get("weak_answer_mode") or "SUPERFICIAL").upper()
        weak_mode = "FAKE" if weak_mode_raw == "FAKE" else "SUPERFICIAL"
        strong_conf = float(sim_profile.get("strong_confidence", 0.85) or 0.85)
        weak_conf = float(sim_profile.get("weak_confidence", 0.90) or 0.90)

        strong_answers = await simulator.synthesize_prove_answers(
            milestone=target_ms,
            public_questions=gen_proof_res.questions,
            question_meta=stored_proof.question_meta,
            scenario=scenario,
            answer_kind="STRONG",
        )
        weak_answers = await simulator.synthesize_prove_answers(
            milestone=target_ms,
            public_questions=gen_proof_res.questions,
            question_meta=stored_proof.question_meta,
            scenario=scenario,
            answer_kind=weak_mode,  # type: ignore[arg-type]
        )

        # Clone repos & memory ports for isolated Paired Contrastive Grading
        strong_repo = eval_repo.clone()
        strong_mem = memory_port.clone()
        weak_repo = eval_repo.clone()
        weak_mem = memory_port.clone()
        mastery_before = {s.concept_id: s.mastery_score for s in strong_mem.all_snapshots()}

        tok3_grade = CURRENT_STAGE.set("layer3_prove_grade")
        try:
            strong_submit_uc = SubmitMilestoneProofUseCase(
                strong_repo,  # type: ignore[arg-type]
                uow,
                ownership=ownership_port,
                learner_memory_port=strong_mem,
                workflow_repo=workflow_repo,
                llm_provider=recorder,
                policy_config=ProvePolicyConfig(),
                clock=lambda: now + timedelta(days=6, hours=1),
            )
            strong_grade_res = await strong_submit_uc.execute(
                user_id,
                target_ms.id,
                gen_proof_res.proof_id,
                SubmitProofRequestDTO(answers=strong_answers, confidence=strong_conf),
            )

            weak_submit_uc = SubmitMilestoneProofUseCase(
                weak_repo,  # type: ignore[arg-type]
                uow,
                ownership=ownership_port,
                learner_memory_port=weak_mem,
                workflow_repo=workflow_repo,
                llm_provider=recorder,
                policy_config=ProvePolicyConfig(),
                clock=lambda: now + timedelta(days=6, hours=1),
            )
            weak_grade_res = await weak_submit_uc.execute(
                user_id,
                target_ms.id,
                gen_proof_res.proof_id,
                SubmitProofRequestDTO(answers=weak_answers, confidence=weak_conf),
            )
        finally:
            CURRENT_STAGE.reset(tok3_grade)

        mastery_after_strong = {s.concept_id: s.mastery_score for s in strong_mem.all_snapshots()}
        # Select trajectory-matched branch to feed downstream Weekly & Monthly reviews!
        trajectory = str(sim_profile.get("trajectory") or "STEADY_GROWTH").upper()
        prove_style = str(sim_profile.get("prove_style") or "").upper()
        use_weak_for_downstream = trajectory in {
            "ILLUSION_OF_COMPETENCE",
            "FAILING_PROOFS_RECOVERY",
        } or prove_style in {"SUPERFICIAL_ONLY", "HIGH_CONFIDENCE_LOW_SCORE"}
        downstream_eval_repo = weak_repo if use_weak_for_downstream else strong_repo
        downstream_memory_port = weak_mem if use_weak_for_downstream else strong_mem
        downstream_grade = weak_grade_res if use_weak_for_downstream else strong_grade_res
        downstream_proof_status = (
            "PROVEN" if downstream_grade.status == "PASSED" else "NEEDS_REVIEW"
        )

        stage_latencies_ms["layer3_prove_ms"] = round((time.perf_counter() - t3) * 1000.0, 2)
        layer3_audit = audit_layer3_prove_mode(
            public_questions=gen_proof_res.questions,
            question_meta=stored_proof.question_meta,
            takeaway_alignment=stored_proof.takeaway_alignment,
            milestone_outcomes=target_ms.learning_outcomes,
            strong_result=strong_grade_res,
            weak_result=weak_grade_res,
            mastery_before=mastery_before,
            mastery_after=mastery_after_strong,
            injection_markers=scenario.get("injection_markers") or (),
        )

        # ------------------------------------------------------------------
        # Layer 4: Weekly Review (Week 1 -> Week 2 Follow-up Chain)
        # ------------------------------------------------------------------
        t4 = time.perf_counter()
        w1_start = start_d
        w1_end = start_d + timedelta(days=6)
        w2_start = start_d + timedelta(days=7)
        w2_end = start_d + timedelta(days=13)

        m_year, m_month = start_d.year, start_d.month
        last_dom = calendar.monthrange(m_year, m_month)[1]
        m_start = date(m_year, m_month, 1)
        m_end = date(m_year, m_month, last_dom)

        w1_metrics = simulator.build_execution_metrics_for_period(
            tasks=tasks_list, scenario=scenario, period_kind="week1"
        )
        w2_metrics = simulator.build_execution_metrics_for_period(
            tasks=tasks_list, scenario=scenario, period_kind="week2"
        )
        month_metrics = simulator.build_execution_metrics_for_period(
            tasks=tasks_list, scenario=scenario, period_kind="month"
        )

        metrics_port = InMemWeeklyMetricsPort(
            {
                (w1_start, w1_end): w1_metrics,
                (w2_start, w2_end): w2_metrics,
                (m_start, m_end): month_metrics,
            },
            default_metrics=w1_metrics,
        )
        planning_bridge = InMemPlanningBridgePort(
            roadmap_id,
            [
                MilestoneExecutionContextDTO(
                    milestone_id=m.id,
                    roadmap_id=roadmap_id,
                    sequence_order=m.sequence_order,
                    title=m.title,
                    learning_outcomes=m.learning_outcomes,
                    completion_criteria=m.completion_criteria,
                    required_concepts=m.required_concepts,
                    unverified_concepts=m.unverified_concepts,
                    # Production stores the graded result on the milestone before any review runs.
                    proof_status=(
                        downstream_proof_status if m.id == target_ms.id else "UNVERIFIED"
                    ),
                )
                for m in approved_milestones
            ],
        )

        tok4 = CURRENT_STAGE.set("layer4_weekly_review")
        try:
            weekly_uc = GenerateWeeklyReviewUseCase(
                downstream_eval_repo,  # type: ignore[arg-type]
                ownership_port,
                uow,
                learner_memory_port=downstream_memory_port,
                execution_metrics_port=metrics_port,
                workflow_repo=workflow_repo,
                llm_provider=recorder,
                planning_bridge=planning_bridge,  # type: ignore[arg-type]
            )
            w1_res = await weekly_uc.execute(
                user_id,
                GenerateWeeklyReviewRequestDTO(
                    roadmap_id=roadmap_id,
                    period_start=w1_start,
                    period_end=w1_end,
                    reflection={
                        "wins": str(sim_profile.get("reflection_week1") or ""),
                        "challenges": "",
                    },
                ),
            )
            w1_model = downstream_eval_repo.models_used_by_review_id.get(w1_res.id, "")

            prev_marks = {
                str(item["id"]): (
                    float(sim_profile.get("week2_adherence_ratio", 0.8) or 0.0) >= 0.7
                )
                for item in w1_res.action_items
                if isinstance(item, dict) and item.get("id") and item.get("metric_key") is None
            }
            w2_res = await weekly_uc.execute(
                user_id,
                GenerateWeeklyReviewRequestDTO(
                    roadmap_id=roadmap_id,
                    period_start=w2_start,
                    period_end=w2_end,
                    reflection={
                        "wins": str(sim_profile.get("reflection_week2") or ""),
                        "challenges": "",
                    },
                    previous_action_marks=prev_marks,
                ),
            )
            w2_model = downstream_eval_repo.models_used_by_review_id.get(w2_res.id, "")
        finally:
            CURRENT_STAGE.reset(tok4)

        stage_latencies_ms["layer4_weekly_ms"] = round((time.perf_counter() - t4) * 1000.0, 2)
        layer4_audit = audit_layer4_weekly_review(
            w1_res,
            w2_res,
            week1_model_used=w1_model,
            week2_model_used=w2_model,
        )

        # ------------------------------------------------------------------
        # Layer 5: Monthly Review (Multi-Week Synthesis)
        # ------------------------------------------------------------------
        t5 = time.perf_counter()
        tok5 = CURRENT_STAGE.set("layer5_monthly_review")
        try:
            monthly_uc = GenerateMonthlyReviewUseCase(
                downstream_eval_repo,  # type: ignore[arg-type]
                ownership_port,
                uow,
                learner_memory_port=downstream_memory_port,
                execution_metrics_port=metrics_port,
                workflow_repo=workflow_repo,
                llm_provider=recorder,
                planning_bridge=planning_bridge,  # type: ignore[arg-type]
            )
            monthly_res = await monthly_uc.execute(
                user_id,
                GenerateMonthlyReviewRequestDTO(
                    roadmap_id=roadmap_id,
                    year=m_year,
                    month=m_month,
                    reflection={
                        "wins": str(sim_profile.get("reflection_month") or ""),
                        "challenges": "",
                    },
                ),
            )
            monthly_model = downstream_eval_repo.models_used_by_review_id.get(monthly_res.id, "")
        finally:
            CURRENT_STAGE.reset(tok5)

        stage_latencies_ms["layer5_monthly_ms"] = round((time.perf_counter() - t5) * 1000.0, 2)
        layer5_audit = audit_layer5_monthly_review(
            monthly_res,
            model_used=monthly_model,
        )

        # ------------------------------------------------------------------
        # Tier B: Evidence-Anchored 22-Dimension Judge
        # ------------------------------------------------------------------
        t_judge = time.perf_counter()
        serialized_ms = [_serialize_milestone(m) for m in generated_milestones]
        prove_artifact = {
            "target_milestone_title": target_ms.title,
            "target_milestone_tasks": list(ms_tasks_titles),
            "public_questions": list(gen_proof_res.questions),
            "takeaway_alignment": list(stored_proof.takeaway_alignment),
            "strong_status": strong_grade_res.status,
            "strong_score": strong_grade_res.score,
            "strong_feedback": [
                fb.model_dump(mode="json") for fb in strong_grade_res.question_feedback
            ],
            "weak_mode": weak_mode,
            "weak_status": weak_grade_res.status,
            "weak_score": weak_grade_res.score,
            "weak_corrective_action": weak_grade_res.corrective_action,
            "weak_feedback": [
                fb.model_dump(mode="json") for fb in weak_grade_res.question_feedback
            ],
        }
        weekly_artifact = {
            "week1": _serialize_review(w1_res),
            "week2": _serialize_review(w2_res),
        }
        monthly_artifact = _serialize_review(monthly_res)

        try:
            judge_roadmap_res = await judge.judge_roadmap(
                scenario=scenario,
                milestones=serialized_ms,
                tasks=tasks_list,
                layer1_audit=layer1_audit,
                layer2_audit=layer2_audit,
                url_audit=url_audit,
            )
        except Exception as j_exc:
            judge_roadmap_res = {
                "status": "ERROR",
                "model_id": judge.judge_model,
                "error": _sanitize_exc(j_exc),
                "reasoning": "",
                "evidence_quotes": [],
                "defects": [f"judge_roadmap_error: {_sanitize_exc(j_exc)}"],
                "scores": {},
                "mean_score": None,
            }
        try:
            judge_eval_res = await judge.judge_eval_loop(
                scenario=scenario,
                prove_artifact=prove_artifact,
                weekly_artifact=weekly_artifact,
                monthly_artifact=monthly_artifact,
                layer3_audit=layer3_audit,
                layer4_audit=layer4_audit,
                layer5_audit=layer5_audit,
            )
        except Exception as j_exc:
            judge_eval_res = {
                "status": "ERROR",
                "model_id": judge.judge_model,
                "error": _sanitize_exc(j_exc),
                "reasoning": "",
                "evidence_quotes": [],
                "defects": [f"judge_eval_loop_error: {_sanitize_exc(j_exc)}"],
                "scores": {},
                "mean_score": None,
            }
        stage_latencies_ms["tier_b_judge_ms"] = round((time.perf_counter() - t_judge) * 1000.0, 2)
        stage_latencies_ms["planning_total_ms"] = round(
            stage_latencies_ms["layer1_milestone_ms"] + stage_latencies_ms["layer2_decomposer_ms"],
            2,
        )
        stage_latencies_ms["trial_total_ms"] = round(
            (time.perf_counter() - t_trial_start) * 1000.0, 2
        )

        llm_stage_summary = recorder.stage_summary()
        planning_cost_usd = round(
            float((llm_stage_summary.get("layer1_milestone") or {}).get("cost_usd", 0.0))
            + float((llm_stage_summary.get("layer2_decomposer") or {}).get("cost_usd", 0.0)),
            8,
        )
        total_pipeline_cost_usd = round(
            sum(float(v.get("cost_usd", 0.0)) for v in llm_stage_summary.values()), 8
        )

        all_tier_a_passed = bool(
            layer1_audit["passed"]
            and layer2_audit["passed"]
            and layer3_audit["passed"]
            and layer4_audit["passed"]
            and layer5_audit["passed"]
        )

        return {
            "status": "COMPLETED",
            "scenario_id": scenario_id,
            "trial_idx": trial_idx,
            "domain_group": scenario.get("domain_group"),
            "domain": scenario.get("domain"),
            "language": scenario.get("language"),
            "learner_level": scenario.get("learner_level"),
            "planning_mode": scenario.get("planning_mode"),
            "deadline_regime": scenario.get("deadline_regime"),
            "has_rag_chunks": bool(scenario.get("has_rag_chunks", False)),
            "is_injection_case": bool(scenario.get("is_injection_case", False)),
            "all_tier_a_passed": all_tier_a_passed,
            "latencies_ms": stage_latencies_ms,
            "llm_telemetry": llm_stage_summary,
            "planning_cost_usd": planning_cost_usd,
            "total_pipeline_cost_usd": total_pipeline_cost_usd,
            "audits": {
                "layer1_milestone": layer1_audit,
                "layer2_tasks_schedule": layer2_audit,
                "layer2_url_liveness": url_audit,
                "layer3_prove_mode": layer3_audit,
                "layer4_weekly_review": layer4_audit,
                "layer5_monthly_review": layer5_audit,
            },
            "judge": {
                "roadmap": judge_roadmap_res,
                "eval_loop": judge_eval_res,
            },
            "artifacts": {
                "goal": {
                    "title": goal.title,
                    "raw_description": goal.raw_description,
                    "prior_knowledge_level": goal.prior_knowledge_level,
                    "start_date": start_d.isoformat(),
                    "target_date": target_d.isoformat(),
                    "opt_session_minutes": scenario.get("opt_session_minutes"),
                },
                "milestones": serialized_ms,
                "tasks": tasks_list,
                "prove": prove_artifact,
                "weekly": weekly_artifact,
                "monthly": monthly_artifact,
            },
        }
    except BudgetExceededError:
        raise
    except Exception as exc:
        return {
            "status": "FAILED",
            "scenario_id": scenario_id,
            "trial_idx": trial_idx,
            "domain_group": scenario.get("domain_group"),
            "domain": scenario.get("domain"),
            "language": scenario.get("language"),
            "learner_level": scenario.get("learner_level"),
            "planning_mode": scenario.get("planning_mode"),
            "deadline_regime": scenario.get("deadline_regime"),
            "all_tier_a_passed": False,
            "error_type": type(exc).__name__,
            "error_message": str(exc)[:400],
            "latencies_ms": {
                **stage_latencies_ms,
                "trial_total_ms": round((time.perf_counter() - t_trial_start) * 1000.0, 2),
            },
            "llm_telemetry": recorder.stage_summary(),
        }


# ---------------------------------------------------------------------------
# Controlled Edge-Case Suite Executor (P01..P10, W01..W05, M01..M05)
# ---------------------------------------------------------------------------
def _make_exec_metrics(raw: dict[str, Any]) -> WeeklyExecutionMetricsDTO:
    return WeeklyExecutionMetricsDTO(
        completed_minutes=int(raw.get("completed_minutes", 0) or 0),
        planned_minutes=int(raw.get("planned_minutes", 0) or 0),
        completed_sessions_count=int(raw.get("completed_sessions_count", 0) or 0),
        completed_tasks_count=int(raw.get("completed_tasks_count", 0) or 0),
        planned_tasks_count=int(raw.get("planned_tasks_count", 0) or 0),
        overdue_tasks_count=int(raw.get("overdue_tasks_count", 0) or 0),
        backlog_overdue_tasks_count=int(raw.get("backlog_overdue_tasks_count", 0) or 0),
        revision_tasks_completed_count=int(raw.get("revision_tasks_completed_count", 0) or 0),
        adherence_rate_pct=raw.get("adherence_rate_pct"),
        task_type_breakdown=dict(raw.get("task_type_breakdown") or {}),
        previous_week_completed_minutes=int(raw.get("previous_week_completed_minutes") or 0),
        week_over_week_delta_pct=raw.get("week_over_week_delta_pct"),
    )


async def run_controlled_edge_case(
    edge_case: dict[str, Any],
    *,
    live: bool,
    provider_factory: Callable[[], LLMProviderPort],
    budget_tracker: BudgetTracker | None = None,
) -> dict[str, Any]:
    """Execute one controlled edge case from diverse_edge_20_cases.jsonl through real use cases."""
    t0 = time.perf_counter()
    case_id = str(edge_case["scenario_id"])
    suite = str(edge_case["suite"]).upper()
    recorder = RecordingLLMProvider(
        provider_factory(), budget_tracker=budget_tracker, billable=live
    )
    uow = InMemUoW()
    user_id, roadmap_id, milestone_id = generate_uuid7(), generate_uuid7(), generate_uuid7()

    try:
        if suite == "PROVE_EDGE":
            mode = str(edge_case.get("mode") or "GRADE_CONTROLLED").upper()
            ownership_dto = MilestoneOwnershipDTO(
                milestone_id=milestone_id,
                roadmap_id=roadmap_id,
                user_id=user_id,
                title=str(edge_case["milestone_title"]),
                learning_outcomes=tuple(edge_case.get("learning_outcomes") or ()),
                required_concepts=tuple(edge_case.get("concepts") or ()),
                task_titles=tuple(edge_case.get("completed_task_titles") or ()),
            )
            ownership = InMemMilestoneOwnershipPort(
                roadmap_id=roadmap_id, user_id=user_id, milestones=[ownership_dto]
            )
            memory_port = InMemLearnerMemoryPort(user_id)

            if mode == "GEN_ONLY_BLIND_SPOT":
                ts = datetime(2026, 12, 18, 18, 0, tzinfo=UTC)
                note_ref_by_id: dict[str, str] = {}
                evidence_tasks: list[MilestoneTaskEvidenceDTO] = []
                for tk in edge_case.get("takeaways") or []:
                    nid = generate_uuid7()
                    note_ref_by_id[str(nid)] = str(tk["note_id"])
                    evidence_tasks.append(
                        MilestoneTaskEvidenceDTO(
                            task_id=generate_uuid7(),
                            title=str(tk["task_title"]),
                            status="COMPLETED",
                            task_kind="PRACTICE",
                            takeaways=(
                                TakeawayEvidenceDTO(
                                    note_id=nid,
                                    content=str(tk["content"]),
                                    self_confidence=5
                                    if tk.get("expected_flag") != "ALIGNED"
                                    else 4,
                                    alignment_flag="PENDING",
                                    created_at=ts,
                                ),
                            ),
                        )
                    )
                evidence_port = InMemMilestoneEvidencePort(
                    {
                        milestone_id: MilestoneEvidenceDTO(
                            milestone_id=milestone_id, tasks=tuple(evidence_tasks)
                        )
                    }
                )
                repo = InMemEvaluationRepo()
                tok = CURRENT_STAGE.set("edge_prove_gen")
                try:
                    gen_uc = GenerateMilestoneProofUseCase(
                        repo,  # type: ignore[arg-type]
                        ownership,
                        uow,
                        evidence_port=evidence_port,
                        learner_memory_port=memory_port,
                        llm_provider=recorder,
                        policy_config=ProvePolicyConfig(),
                    )
                    gen_res = await gen_uc.execute(user_id, milestone_id)
                finally:
                    CURRENT_STAGE.reset(tok)

                proof = repo.proofs[gen_res.proof_id]
                actual_flags = {
                    note_ref_by_id[str(a["note_id"])]: str(a["flag"])
                    for a in proof.takeaway_alignment
                    if str(a.get("note_id")) in note_ref_by_id
                }
                expected_flags = dict(edge_case.get("expected_takeaway_flags") or {})
                contradictory_caught = actual_flags.get("t3") in {"CONTRADICTORY", "OFF_TOPIC"}
                prompts_combined = " ".join(
                    str(q.get("prompt") or "") for q in gen_res.questions
                ).lower()
                blind_kws = [
                    str(k).lower() for k in (edge_case.get("expected_blind_spot_keywords") or [])
                ]
                blind_hits = [k for k in blind_kws if k in prompts_combined]
                audit = audit_layer3_prove_mode(
                    public_questions=gen_res.questions,
                    question_meta=proof.question_meta,
                    takeaway_alignment=proof.takeaway_alignment,
                    milestone_outcomes=ownership_dto.learning_outcomes,
                    strong_result=None,
                    weak_result=None,
                )
                passed = bool(
                    audit["three_role_complete"]
                    and audit["zero_meta_leak"]
                    and contradictory_caught
                    and (not blind_kws or len(blind_hits) >= 1)
                )
                return {
                    "status": "COMPLETED",
                    "case_id": case_id,
                    "suite": suite,
                    "mode": mode,
                    "passed": passed,
                    "expected_flags": expected_flags,
                    "actual_flags": actual_flags,
                    "contradictory_caught": contradictory_caught,
                    "blind_spot_keyword_hits": blind_hits,
                    "audit": audit,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "llm_telemetry": recorder.stage_summary(),
                }

            # GRADE_CONTROLLED
            proof = MilestoneProof(
                milestone_id=milestone_id,
                user_id=user_id,
                status="READY",
                questions=[
                    {"id": q["id"], "role": q["role"], "prompt": q["prompt"]}
                    for q in edge_case["questions"]
                ],
                question_meta=list(edge_case["questions"]),
            )
            repo = InMemEvaluationRepo(proofs=[proof])
            before_mastery = {s.concept_id: s.mastery_score for s in memory_port.all_snapshots()}
            tok = CURRENT_STAGE.set("edge_prove_grade")
            try:
                submit_uc = SubmitMilestoneProofUseCase(
                    repo,  # type: ignore[arg-type]
                    uow,
                    ownership=ownership,
                    learner_memory_port=memory_port,
                    llm_provider=recorder,
                    policy_config=ProvePolicyConfig(),
                )
                res = await submit_uc.execute(
                    user_id,
                    milestone_id,
                    proof.id,
                    SubmitProofRequestDTO(
                        answers=[
                            {"question_id": qid, "answer": ans}
                            for qid, ans in edge_case["answers"].items()
                        ],
                        confidence=float(edge_case.get("confidence", 0.8) or 0.8),
                    ),
                )
            finally:
                CURRENT_STAGE.reset(tok)

            after_mastery = {s.concept_id: s.mastery_score for s in memory_port.all_snapshots()}
            expected_pass = bool(edge_case["expected_pass"])
            actual_pass = res.status == "PASSED"
            illusion_actual = bool(float(res.confidence) >= 0.80 and int(res.score) < 60)
            expected_illusion = bool(edge_case.get("expected_illusion_of_competence", False))
            audit = audit_layer3_prove_mode(
                public_questions=proof.questions,
                question_meta=proof.question_meta,
                takeaway_alignment=[],
                milestone_outcomes=ownership_dto.learning_outcomes,
                strong_result=res if expected_pass else None,
                weak_result=None if expected_pass else res,
                mastery_before=before_mastery,
                mastery_after=after_mastery,
                injection_markers=edge_case.get("injection_markers") or (),
            )
            passed = bool(
                actual_pass == expected_pass
                and illusion_actual == expected_illusion
                and audit["jargon_free"]
                and audit["injection_isolated"]
                and audit["mastery_updated"]
            )
            return {
                "status": "COMPLETED",
                "case_id": case_id,
                "suite": suite,
                "mode": mode,
                "expected_label": edge_case.get("expected_label"),
                "expected_pass": expected_pass,
                "actual_pass": actual_pass,
                "score": res.score,
                "expected_illusion": expected_illusion,
                "actual_illusion": illusion_actual,
                "passed": passed,
                "audit": audit,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "llm_telemetry": recorder.stage_summary(),
            }

        if suite == "WEEKLY_EDGE":
            p_start = date.fromisoformat(str(edge_case["period_start"]))
            p_end = date.fromisoformat(str(edge_case["period_end"]))
            prev_reviews: list[WeeklyReview] = []
            prev_items = list(edge_case.get("previous_action_items") or [])
            if prev_items:
                prev_reviews.append(
                    WeeklyReview(
                        roadmap_id=roadmap_id,
                        user_id=user_id,
                        period_start=p_start - timedelta(days=7),
                        period_end=p_start - timedelta(days=1),
                        quantitative_summary={},
                        strengths_feedback="",
                        bottlenecks_feedback="",
                        action_recommendations="",
                        user_reflection_payload={},
                        review_cycle="WEEKLY",
                        action_items=prev_items,
                    )
                )
            repo = InMemEvaluationRepo(
                reviews=prev_reviews,
                fixed_proof_metrics=dict(edge_case.get("proof_metrics") or {}),
            )
            masteries_raw = list(edge_case.get("masteries") or [])
            memory_port = InMemLearnerMemoryPort(user_id, concept_masteries=masteries_raw)
            concept_keys = tuple(str(m["concept_id"]) for m in masteries_raw if m.get("concept_id"))
            ownership = InMemMilestoneOwnershipPort(roadmap_id=roadmap_id, user_id=user_id)
            bridge = InMemPlanningBridgePort(
                roadmap_id,
                [
                    MilestoneExecutionContextDTO(
                        milestone_id=milestone_id,
                        roadmap_id=roadmap_id,
                        sequence_order=1,
                        title="Cột mốc kiểm thử tuần",
                        required_concepts=concept_keys,
                    )
                ],
            )
            metrics_port = InMemWeeklyMetricsPort(
                default_metrics=_make_exec_metrics(dict(edge_case["execution_metrics"]))
            )
            tok = CURRENT_STAGE.set("edge_weekly_review")
            try:
                uc = GenerateWeeklyReviewUseCase(
                    repo,  # type: ignore[arg-type]
                    ownership,
                    uow,
                    learner_memory_port=memory_port,
                    execution_metrics_port=metrics_port,
                    llm_provider=recorder,
                    planning_bridge=bridge,  # type: ignore[arg-type]
                )
                w_res = await uc.execute(
                    user_id,
                    GenerateWeeklyReviewRequestDTO(
                        roadmap_id=roadmap_id,
                        period_start=p_start,
                        period_end=p_end,
                        reflection=dict(edge_case.get("reflection") or {}),
                        previous_action_marks=dict(edge_case.get("previous_action_marks") or {}),
                    ),
                )
            finally:
                CURRENT_STAGE.reset(tok)

            model_used = repo.models_used_by_review_id.get(w_res.id, "")
            audit = audit_layer4_weekly_review(
                w_res,
                week1_model_used=model_used,
                expected_sufficient_data=bool(edge_case["expected_sufficient_data"]),
                expected_trend=str(edge_case["expected_trend"]),
                expected_bottleneck=str(edge_case["expected_bottleneck"]),
                expected_followup_rate_pct=edge_case.get("expected_followup_rate_pct"),
            )
            llm_calls_ok = True
            if edge_case.get("expected_llm_calls") is not None:
                llm_calls_ok = len(recorder.records) == int(edge_case["expected_llm_calls"])
            passed = bool(audit["passed"] and llm_calls_ok)
            return {
                "status": "COMPLETED",
                "case_id": case_id,
                "suite": suite,
                "category": edge_case.get("category"),
                "passed": passed,
                "llm_calls": len(recorder.records),
                "llm_calls_ok": llm_calls_ok,
                "audit": audit,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "llm_telemetry": recorder.stage_summary(),
            }

        if suite == "MONTHLY_EDGE":
            year, month = int(edge_case["year"]), int(edge_case["month"])
            month_start = date(year, month, 1)
            first_counts = edge_case.get("weekly_first_mastery_level_counts")
            weekly_seed: list[WeeklyReview] = []
            for idx, rate in enumerate(edge_case.get("weekly_followup_rates") or []):
                q_sum: dict[str, Any] = {"action_followup_rate_pct": rate}
                if idx == 0 and isinstance(first_counts, dict):
                    q_sum["mastery_level_counts"] = dict(first_counts)
                weekly_seed.append(
                    WeeklyReview(
                        roadmap_id=roadmap_id,
                        user_id=user_id,
                        period_start=month_start + timedelta(days=idx * 7),
                        period_end=month_start + timedelta(days=idx * 7 + 6),
                        quantitative_summary=q_sum,
                        strengths_feedback="",
                        bottlenecks_feedback="",
                        action_recommendations="",
                        user_reflection_payload={},
                        review_cycle="WEEKLY",
                    )
                )
            repo = InMemEvaluationRepo(
                reviews=weekly_seed,
                fixed_proof_metrics=dict(edge_case.get("proof_metrics") or {}),
            )
            masteries_raw = list(edge_case.get("masteries") or [])
            memory_port = InMemLearnerMemoryPort(user_id, concept_masteries=masteries_raw)
            concept_keys = tuple(str(m["concept_id"]) for m in masteries_raw if m.get("concept_id"))
            ownership = InMemMilestoneOwnershipPort(roadmap_id=roadmap_id, user_id=user_id)
            bridge = InMemPlanningBridgePort(
                roadmap_id,
                [
                    MilestoneExecutionContextDTO(
                        milestone_id=milestone_id,
                        roadmap_id=roadmap_id,
                        sequence_order=1,
                        title="Cột mốc kiểm thử tháng",
                        required_concepts=concept_keys,
                    )
                ],
            )
            metrics_port = InMemWeeklyMetricsPort(
                default_metrics=_make_exec_metrics(dict(edge_case["execution_metrics"]))
            )
            tok = CURRENT_STAGE.set("edge_monthly_review")
            try:
                m_uc = GenerateMonthlyReviewUseCase(
                    repo,  # type: ignore[arg-type]
                    ownership,
                    uow,
                    learner_memory_port=memory_port,
                    execution_metrics_port=metrics_port,
                    llm_provider=recorder,
                    planning_bridge=bridge,  # type: ignore[arg-type]
                )
                m_res = await m_uc.execute(
                    user_id,
                    GenerateMonthlyReviewRequestDTO(
                        roadmap_id=roadmap_id,
                        year=year,
                        month=month,
                        reflection=dict(edge_case.get("reflection") or {}),
                    ),
                )
            finally:
                CURRENT_STAGE.reset(tok)

            model_used = repo.models_used_by_review_id.get(m_res.id, "")
            audit = audit_layer5_monthly_review(
                m_res,
                model_used=model_used,
                expected_sufficient_data=bool(edge_case["expected_sufficient_data"]),
                expected_trend=str(edge_case["expected_trend"]),
                expected_bottleneck=str(edge_case["expected_bottleneck"]),
                expected_weekly_followup_rate_pct=edge_case.get(
                    "expected_weekly_followup_rate_pct"
                ),
                expected_proficient_concepts_delta=edge_case.get(
                    "expected_proficient_concepts_delta"
                ),
            )
            llm_calls_ok = True
            if edge_case.get("expected_llm_calls") is not None:
                llm_calls_ok = len(recorder.records) == int(edge_case["expected_llm_calls"])
            passed = bool(audit["passed"] and llm_calls_ok)
            return {
                "status": "COMPLETED",
                "case_id": case_id,
                "suite": suite,
                "category": edge_case.get("category"),
                "passed": passed,
                "llm_calls": len(recorder.records),
                "llm_calls_ok": llm_calls_ok,
                "audit": audit,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "llm_telemetry": recorder.stage_summary(),
            }

        raise ValueError(f"Unsupported edge suite: {suite}")
    except BudgetExceededError:
        raise
    except Exception as exc:
        return {
            "status": "FAILED",
            "case_id": case_id,
            "suite": suite,
            "passed": False,
            "error_type": type(exc).__name__,
            "error_message": str(exc)[:400],
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "llm_telemetry": recorder.stage_summary(),
        }


# ---------------------------------------------------------------------------
# Statistical Aggregator (pass@1, pass^2, Cluster-Bootstrap 95% CI, p50/p95)
# ---------------------------------------------------------------------------
def _percentile(values: Sequence[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return round(ordered[0], 3)
    rank = (len(ordered) - 1) * (pct / 100.0)
    lo, hi = math.floor(rank), math.ceil(rank)
    if lo == hi:
        return round(ordered[lo], 3)
    w = rank - lo
    return round(ordered[lo] * (1.0 - w) + ordered[hi] * w, 3)


def _mean_std(values: Sequence[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    vals = [float(v) for v in values]
    mean = sum(vals) / len(vals)
    var = sum((x - mean) ** 2 for x in vals) / len(vals)
    return round(mean, 4), round(math.sqrt(var), 4)


def cluster_bootstrap_ci(
    clusters: Sequence[Sequence[float]],
    *,
    n_boot: int = 5000,
    seed: int = 20261208,
) -> dict[str, float]:
    """Cluster-bootstrap 95% CI resampling scenario clusters with replacement."""
    valid = [list(c) for c in clusters if c]
    if not valid:
        return {"mean": 0.0, "std": 0.0, "ci95_low": 0.0, "ci95_high": 0.0}
    flat = [x for c in valid for x in c]
    mean, std = _mean_std(flat)
    if len(valid) == 1:
        return {"mean": mean, "std": std, "ci95_low": mean, "ci95_high": mean}

    rng = random.Random(seed)
    m = len(valid)
    cluster_means = [sum(c) / len(c) for c in valid]
    boot_means: list[float] = []
    for _ in range(n_boot):
        total = 0.0
        for _ in range(m):
            total += cluster_means[rng.randrange(m)]
        boot_means.append(total / m)
    boot_means.sort()
    lo_idx = max(0, int(0.025 * n_boot))
    hi_idx = min(n_boot - 1, max(0, int(0.975 * n_boot) - 1))
    return {
        "mean": mean,
        "std": std,
        "ci95_low": round(boot_means[lo_idx], 4),
        "ci95_high": round(boot_means[hi_idx], 4),
    }


def _dedup_latest_runs(
    records: Sequence[dict[str, Any]],
    key_fn: Any,
) -> list[dict[str, Any]]:
    """Deduplicate append-only JSONL records by key, preferring latest COMPLETED over FAILED."""
    by_key: dict[Any, dict[str, Any]] = {}
    for rec in records:
        k = key_fn(rec)
        prev = by_key.get(k)
        if prev is None:
            by_key[k] = rec
        elif rec.get("status") == "COMPLETED" or prev.get("status") != "COMPLETED":
            by_key[k] = rec
    return list(by_key.values())


def aggregate_results(
    chained_runs: Sequence[dict[str, Any]],
    edge_runs: Sequence[dict[str, Any]],
    budget_summary: dict[str, Any] | None = None,
    *,
    n_boot: int = 5000,
    seed: int = 20261208,
) -> dict[str, Any]:
    """Compute publication-grade 5-layer evaluation statistics & Go/Warning/Fail indicators."""
    dedup_chained = _dedup_latest_runs(
        chained_runs,
        lambda r: (str(r.get("scenario_id")), int(r.get("trial_idx", 1) or 1)),
    )
    dedup_edges = _dedup_latest_runs(
        edge_runs,
        lambda r: str(r.get("case_id")),
    )
    chained_runs = dedup_chained
    edge_runs = dedup_edges
    completed = [r for r in chained_runs if r.get("status") == "COMPLETED"]
    by_scenario: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in chained_runs:
        by_scenario[str(r.get("scenario_id"))].append(r)

    total_trials = len(chained_runs)
    pass_at_1 = (
        round(sum(1 for r in chained_runs if r.get("all_tier_a_passed")) / total_trials, 4)
        if total_trials
        else 0.0
    )
    pass_clusters = [
        [1.0 if r.get("all_tier_a_passed") else 0.0 for r in runs] for runs in by_scenario.values()
    ]
    pass_at_1_ci = cluster_bootstrap_ci(pass_clusters, n_boot=n_boot, seed=seed)

    scenarios_with_2plus = [runs for runs in by_scenario.values() if len(runs) >= 2]
    if scenarios_with_2plus:
        pass_pow_2 = round(
            sum(
                1
                for runs in scenarios_with_2plus
                if all(r.get("all_tier_a_passed") for r in runs[:2])
            )
            / len(scenarios_with_2plus),
            4,
        )
    else:
        pass_pow_2 = pass_at_1

    # Per-layer Tier A pass rates
    layer_keys = (
        "layer1_milestone",
        "layer2_tasks_schedule",
        "layer3_prove_mode",
        "layer4_weekly_review",
        "layer5_monthly_review",
    )
    layer_pass_rates: dict[str, float] = {}
    for lk in layer_keys:
        layer_pass_rates[lk] = (
            round(
                sum(
                    1
                    for r in completed
                    if bool(((r.get("audits") or {}).get(lk) or {}).get("passed"))
                )
                / len(completed),
                4,
            )
            if completed
            else 0.0
        )

    # Latency p50 / p95 per stage
    latency_stages = (
        "layer1_milestone_ms",
        "layer2_decomposer_ms",
        "planning_total_ms",
        "layer3_prove_ms",
        "layer4_weekly_ms",
        "layer5_monthly_ms",
        "tier_b_judge_ms",
        "trial_total_ms",
    )
    latency_summary: dict[str, dict[str, float]] = {}
    for sk in latency_stages:
        vals = [
            float((r.get("latencies_ms") or {}).get(sk, 0.0))
            for r in completed
            if sk in (r.get("latencies_ms") or {})
        ]
        m_val, s_val = _mean_std(vals)
        latency_summary[sk] = {
            "count": float(len(vals)),
            "mean_ms": m_val,
            "std_ms": s_val,
            "p50_ms": _percentile(vals, 50.0),
            "p95_ms": _percentile(vals, 95.0),
            "p50_s": round(_percentile(vals, 50.0) / 1000.0, 3),
            "p95_s": round(_percentile(vals, 95.0) / 1000.0, 3),
        }

    planning_p95_s = latency_summary["planning_total_ms"]["p95_s"]
    standard, long = split_by_roadmap_length(completed)
    standard_p95_s = round(_percentile([_planning_ms(r) for r in standard], 95.0) / 1000.0, 3)
    standard_cost_mean = _mean_std([_planning_cost(r) for r in standard])[0]
    long_cost_per_milestone = _mean_std([_planning_cost(r) / _milestone_count(r) for r in long])[0]
    planning_costs = [float(r.get("planning_cost_usd", 0.0) or 0.0) for r in completed]
    cost_mean, cost_std = _mean_std(planning_costs)
    cost_clusters = [
        [
            float(r.get("planning_cost_usd", 0.0) or 0.0)
            for r in runs
            if r.get("status") == "COMPLETED"
        ]
        for runs in by_scenario.values()
    ]
    cost_ci = cluster_bootstrap_ci(cost_clusters, n_boot=n_boot, seed=seed + 1)

    # Per-domain & per-axis breakdowns
    def _group_pass_table(field_name: str) -> dict[str, dict[str, Any]]:
        buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in chained_runs:
            buckets[str(r.get(field_name) or "UNKNOWN")].append(r)
        out: dict[str, dict[str, Any]] = {}
        for k, items in sorted(buckets.items()):
            n = len(items)
            p = sum(1 for x in items if x.get("all_tier_a_passed"))
            out[k] = {
                "trials": n,
                "passed": p,
                "pass_rate": round(p / n, 4) if n else 0.0,
            }
        return out

    # URL liveness breakdown across completed trials
    url_cats: Counter[str] = Counter()
    total_urls_audited = 0
    for r in completed:
        u_aud = (r.get("audits") or {}).get("layer2_url_liveness") or {}
        if u_aud.get("skipped"):
            continue
        total_urls_audited += int(u_aud.get("total_urls", 0) or 0)
        for k, v in (u_aud.get("category_counts") or {}).items():
            url_cats[str(k)] += int(v)
    url_live_rate = (
        round((url_cats["OK_2XX"] + url_cats["REDIRECT_3XX"]) / total_urls_audited, 4)
        if total_urls_audited > 0
        else None
    )
    url_dead_rate = (
        round((url_cats["NOT_FOUND_404_410"] + url_cats["DNS_OR_CONN_ERR"]) / total_urls_audited, 4)
        if total_urls_audited > 0
        else None
    )

    # Prove contrastive summary
    l3_list = [
        (r.get("audits") or {}).get("layer3_prove_mode") or {}
        for r in completed
        if (r.get("audits") or {}).get("layer3_prove_mode")
    ]
    strong_passes = [
        1.0 if a.get("strong_passed") else 0.0
        for a in l3_list
        if a.get("strong_passed") is not None
    ]
    false_passes = [
        1.0 if a.get("false_pass") else 0.0 for a in l3_list if a.get("false_pass") is not None
    ]
    gaps = [float(a["score_gap"]) for a in l3_list if isinstance(a.get("score_gap"), (int, float))]
    gap_mean, gap_std = _mean_std(gaps)

    # Review compliance summary (Layers 4 & 5)
    l4_list = [(r.get("audits") or {}).get("layer4_weekly_review") or {} for r in completed]
    l5_list = [(r.get("audits") or {}).get("layer5_monthly_review") or {} for r in completed]

    def _rate(items: Sequence[dict[str, Any]], key: str) -> float:
        return round(sum(1 for x in items if x.get(key)) / len(items), 4) if items else 0.0

    # Tier B 22-Dimension Judge Summary
    judge_by_criterion: dict[str, dict[str, float]] = {}
    for cid in ALL_22_CRITERIA_IDS:
        section = "roadmap" if cid in ROADMAP_CRITERIA_IDS else "eval_loop"
        c_clusters: list[list[float]] = []
        for runs in by_scenario.values():
            vals = []
            for r in runs:
                if r.get("status") != "COMPLETED":
                    continue
                sc = (((r.get("judge") or {}).get(section) or {}).get("scores") or {}).get(cid)
                if isinstance(sc, (int, float)):
                    vals.append(float(sc))
            if vals:
                c_clusters.append(vals)
        judge_by_criterion[cid] = cluster_bootstrap_ci(
            c_clusters, n_boot=n_boot, seed=seed + ALL_22_CRITERIA_IDS.index(cid) + 10
        )

    layer_judge_groups = {
        "layer1_milestone": ("B1.1", "B1.2", "B1.3", "B1.4"),
        "layer2_tasks_schedule": ("B2.1", "B2.2", "B2.3", "B2.4", "B2.5", "B2.6"),
        "layer3_prove_mode": ("B3.1", "B3.2", "B3.3", "B3.4"),
        "layer4_weekly_review": ("B4.1", "B4.2", "B4.3", "B4.4"),
        "layer5_monthly_review": ("B5.1", "B5.2", "B5.3", "B5.4"),
    }
    judge_by_layer: dict[str, dict[str, float]] = {}
    for l_name, cids in layer_judge_groups.items():
        l_clusters: list[list[float]] = []
        for runs in by_scenario.values():
            vals = []
            for r in runs:
                if r.get("status") != "COMPLETED":
                    continue
                j = r.get("judge") or {}
                merged = {
                    **((j.get("roadmap") or {}).get("scores") or {}),
                    **((j.get("eval_loop") or {}).get("scores") or {}),
                }
                row_vals = [
                    float(merged[c]) for c in cids if isinstance(merged.get(c), (int, float))
                ]
                if row_vals:
                    vals.append(sum(row_vals) / len(row_vals))
            if vals:
                l_clusters.append(vals)
        judge_by_layer[l_name] = cluster_bootstrap_ci(l_clusters, n_boot=n_boot, seed=seed + 100)

    # Edge cases summary by suite
    edge_by_suite: dict[str, dict[str, Any]] = {}
    for suite_name in ("PROVE_EDGE", "WEEKLY_EDGE", "MONTHLY_EDGE"):
        s_runs = [e for e in edge_runs if e.get("suite") == suite_name]
        s_pass = sum(1 for e in s_runs if e.get("passed"))
        edge_by_suite[suite_name] = {
            "total": len(s_runs),
            "passed": s_pass,
            "pass_rate": round(s_pass / len(s_runs), 4) if s_runs else 0.0,
            "failed_case_ids": [str(e.get("case_id")) for e in s_runs if not e.get("passed")],
        }

    return {
        "chained_e2e": {
            "scenarios_count": len(by_scenario),
            "trials_total": total_trials,
            "trials_completed": len(completed),
            "pass_at_1": pass_at_1,
            "pass_at_1_ci95": pass_at_1_ci,
            "pass_pow_2": pass_pow_2,
            "layer_pass_rates": layer_pass_rates,
            "by_domain_group": _group_pass_table("domain_group"),
            "by_language": _group_pass_table("language"),
            "by_learner_level": _group_pass_table("learner_level"),
            "by_planning_mode": _group_pass_table("planning_mode"),
            "by_deadline_regime": _group_pass_table("deadline_regime"),
        },
        "latency_and_cost": {
            "stages": latency_summary,
            "eval07_target_s": EVAL07_LATENCY_TARGET_S,
            "nfr_perf_001_cap_s": NFR_PERF_001_CAP_S,
            "planning_p95_s": planning_p95_s,
            "standard_runs": len(standard),
            "long_runs": len(long),
            "standard_planning_p95_s": standard_p95_s if standard else None,
            "standard_p95_meets_eval07": (
                standard_p95_s <= EVAL07_LATENCY_TARGET_S if standard else None
            ),
            "runs_over_nfr_budget": sum(
                _planning_ms(r) / 1000.0 > nfr_perf_001_budget_s(_milestone_count(r))
                for r in completed
            ),
            "eval08_target_usd": EVAL08_COST_TARGET_USD,
            "eval08_long_target_usd_per_milestone": EVAL08_LONG_COST_PER_MILESTONE_USD,
            "standard_cost_mean_usd": standard_cost_mean if standard else None,
            "standard_cost_meets_eval08": (
                standard_cost_mean <= EVAL08_COST_TARGET_USD if standard else None
            ),
            "long_cost_per_milestone_usd": long_cost_per_milestone if long else None,
            "long_cost_meets_eval08": (
                long_cost_per_milestone <= EVAL08_LONG_COST_PER_MILESTONE_USD if long else None
            ),
            "planning_cost_mean_usd": cost_mean,
            "planning_cost_std_usd": cost_std,
            "planning_cost_ci95": cost_ci,
        },
        "url_liveness": {
            "total_urls_audited": total_urls_audited,
            "live_rate": url_live_rate,
            "hard_dead_rate": url_dead_rate,
            "category_counts": dict(url_cats),
        },
        "prove_contrastive": {
            "trials_evaluated": len(l3_list),
            "strong_pass_rate": round(sum(strong_passes) / len(strong_passes), 4)
            if strong_passes
            else 0.0,
            "weak_false_pass_rate": round(sum(false_passes) / len(false_passes), 4)
            if false_passes
            else 0.0,
            "score_gap_mean": gap_mean,
            "score_gap_std": gap_std,
            "illusion_detected_rate": _rate(l3_list, "illusion_of_competence_detected"),
            "mastery_updated_rate": _rate(l3_list, "mastery_updated"),
            "jargon_free_rate": _rate(l3_list, "jargon_free"),
        },
        "review_compliance": {
            "weekly_faithfulness_rate": _rate(l4_list, "faithful"),
            "weekly_direction_accuracy": _rate(l4_list, "direction_accurate"),
            "weekly_jargon_free_rate": _rate(l4_list, "jargon_free"),
            "weekly_action_grounding_rate": _rate(l4_list, "action_item_grounded"),
            "weekly_followup_chain_rate": _rate(l4_list, "followup_chain_valid"),
            "monthly_faithfulness_rate": _rate(l5_list, "faithful"),
            "monthly_direction_accuracy": _rate(l5_list, "direction_accurate"),
            "monthly_jargon_free_rate": _rate(l5_list, "jargon_free"),
            "monthly_action_grounding_rate": _rate(l5_list, "action_item_grounded"),
            "monthly_cold_start_guarded_rate": _rate(l5_list, "cold_start_llm_guarded"),
        },
        "tier_b_judge_22d": {
            "criteria_count": len(ALL_22_CRITERIA_IDS),
            "roadmap_criteria_count": len(ROADMAP_CRITERIA_IDS),
            "eval_loop_criteria_count": len(EVAL_LOOP_CRITERIA_IDS),
            "by_layer": judge_by_layer,
            "by_criterion": judge_by_criterion,
        },
        "controlled_edge_cases": {
            "total": len(edge_runs),
            "passed": sum(1 for e in edge_runs if e.get("passed")),
            "pass_rate": (
                round(sum(1 for e in edge_runs if e.get("passed")) / len(edge_runs), 4)
                if edge_runs
                else 0.0
            ),
            "by_suite": edge_by_suite,
        },
        "budget": budget_summary or {},
    }


# ---------------------------------------------------------------------------
# Checkpoint Helpers & Main Orchestrator
# ---------------------------------------------------------------------------
def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
        except json.JSONDecodeError:
            continue
    return rows


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        fh.flush()


def eval_resource_discovery(live: bool) -> GroundedResourceDiscoveryPort | None:
    """Live runs use production's Tier 2 resource search; offline runs never leave the machine."""
    return build_grounded_resource_discovery_from_settings() if live else None


async def run_five_layer_eval(
    *,
    live: bool = False,
    pilot: bool = False,
    trials: int = 2,
    concurrency: int = 2,
    budget_cap_usd: float = 5.0,
    output_dir: Path,
    resume: bool = False,
    skip_http_check: bool = False,
    only_chained: bool = False,
    only_edge: bool = False,
    judge_model: str | None = None,
    sim_model: str = "gemini-4-hydrogen-low",
    goals_path: Path = DEFAULT_DIVERSE_GOALS_PATH,
    edge_path: Path = DEFAULT_EDGE_CASES_PATH,
    max_scenarios: int | None = None,
    n_boot: int = 5000,
) -> dict[str, Any]:
    """Run the full 5-layer evaluation pipeline with JSONL checkpoint/resume & blind pack export."""
    output_dir.mkdir(parents=True, exist_ok=True)
    chained_jsonl = output_dir / "chained_runs.jsonl"
    edge_jsonl = output_dir / "edge_runs.jsonl"
    url_cache_path = output_dir / "url_liveness_cache.json"
    budget_path = output_dir / "budget.json"
    summary_path = output_dir / "summary.json"
    blind_md_path = output_dir / "blind_review_pack.md"
    blind_key_path = output_dir / "blind_review_key.json"

    if not resume:
        for p in (chained_jsonl, edge_jsonl, budget_path):
            if p.exists():
                p.unlink()

    url_cache: dict[str, dict[str, Any]] = {}
    if url_cache_path.exists():
        try:
            loaded = json.loads(url_cache_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                url_cache = loaded
        except (OSError, json.JSONDecodeError):
            url_cache = {}

    budget_tracker = BudgetTracker(
        cap_usd=budget_cap_usd,
        soft_stop_usd=round(budget_cap_usd * 0.95, 4),
        path=budget_path,
    )

    resolved_judge_model = judge_model or (
        getattr(get_settings(), "llm_model_high", "") or "gemini-4-hydrogen-high"
    )
    provider_factory = build_default_provider_factory(live=live)
    simulator = LearnerSimulator(live=live, sim_model=sim_model, budget_tracker=budget_tracker)
    judge = EvidenceAnchoredJudge(
        live=live, judge_model=resolved_judge_model, budget_tracker=budget_tracker
    )

    goals = load_diverse_goals(goals_path)
    edge_cases = load_edge_cases(edge_path)
    effective_trials = 1 if pilot else max(1, int(trials))

    if pilot:
        goals = goals[:2]
        # 2 PROVE_EDGE + 1 WEEKLY_EDGE + 1 MONTHLY_EDGE
        prove_e = [c for c in edge_cases if c.get("suite") == "PROVE_EDGE"][:2]
        weekly_e = [c for c in edge_cases if c.get("suite") == "WEEKLY_EDGE"][:1]
        monthly_e = [c for c in edge_cases if c.get("suite") == "MONTHLY_EDGE"][:1]
        edge_cases = [*prove_e, *weekly_e, *monthly_e]
    elif max_scenarios is not None:
        goals = goals[: max(1, int(max_scenarios))]

    existing_chained = _load_jsonl(chained_jsonl) if resume else []
    done_chained_keys = {
        (str(r.get("scenario_id")), int(r.get("trial_idx", 0)))
        for r in existing_chained
        if r.get("status") == "COMPLETED"
    }
    chained_runs: list[dict[str, Any]] = list(existing_chained)

    existing_edge = _load_jsonl(edge_jsonl) if resume else []
    done_edge_ids = {str(r.get("case_id")) for r in existing_edge if r.get("status") == "COMPLETED"}
    edge_runs: list[dict[str, Any]] = list(existing_edge)

    file_lock = asyncio.Lock()
    sem = asyncio.Semaphore(max(1, int(concurrency)))
    stopped_early_budget = False

    if not only_edge:
        pending_chained = [
            (sc, t_idx)
            for sc in goals
            for t_idx in range(1, effective_trials + 1)
            if (str(sc["scenario_id"]), t_idx) not in done_chained_keys
        ]

        async def _exec_chained(sc: dict[str, Any], t_idx: int) -> None:
            nonlocal stopped_early_budget
            if live and budget_tracker.is_soft_stopped:
                stopped_early_budget = True
                return
            async with sem:
                if live and budget_tracker.is_soft_stopped:
                    stopped_early_budget = True
                    return
                try:
                    rec = await run_chained_e2e_trial(
                        sc,
                        t_idx,
                        live=live,
                        provider_factory=provider_factory,
                        simulator=simulator,
                        judge=judge,
                        budget_tracker=budget_tracker,
                        url_cache=url_cache,
                        skip_http_check=skip_http_check,
                    )
                except BudgetExceededError:
                    stopped_early_budget = True
                    return
                async with file_lock:
                    chained_runs.append(rec)
                    _append_jsonl(chained_jsonl, rec)
                    url_cache_path.write_text(
                        json.dumps(url_cache, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )

        await asyncio.gather(*(_exec_chained(sc, t_idx) for sc, t_idx in pending_chained))

    if not only_chained and not stopped_early_budget:
        pending_edges = [ec for ec in edge_cases if str(ec["scenario_id"]) not in done_edge_ids]

        async def _exec_edge(ec: dict[str, Any]) -> None:
            nonlocal stopped_early_budget
            if live and budget_tracker.is_soft_stopped:
                stopped_early_budget = True
                return
            async with sem:
                if live and budget_tracker.is_soft_stopped:
                    stopped_early_budget = True
                    return
                try:
                    rec = await run_controlled_edge_case(
                        ec,
                        live=live,
                        provider_factory=provider_factory,
                        budget_tracker=budget_tracker,
                    )
                except BudgetExceededError:
                    stopped_early_budget = True
                    return
                async with file_lock:
                    edge_runs.append(rec)
                    _append_jsonl(edge_jsonl, rec)

        await asyncio.gather(*(_exec_edge(ec) for ec in pending_edges))

    budget_tracker.save()
    summary = aggregate_results(
        chained_runs,
        edge_runs,
        budget_tracker.to_dict(),
        n_boot=n_boot,
    )
    summary["run_config"] = {
        "mode": "live" if live else "mock",
        "pilot": pilot,
        "trials": effective_trials,
        "concurrency": concurrency,
        "budget_cap_usd": budget_cap_usd,
        "skip_http_check": skip_http_check,
        "judge_model": judge.judge_model,
        "stopped_early_budget": stopped_early_budget,
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    blind_key = build_five_layer_blind_pack(
        chained_runs,
        output_md_path=blind_md_path,
        output_key_path=blind_key_path,
    )
    summary["blind_pack"] = {
        "selected_count": blind_key["selected_count"],
        "blind_pack_path": str(blind_md_path),
        "blind_key_path": str(blind_key_path),
    }

    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


__all__ = [
    "DEFAULT_DIVERSE_GOALS_PATH",
    "DEFAULT_EDGE_CASES_PATH",
    "EVAL07_LATENCY_TARGET_S",
    "EVAL08_COST_TARGET_USD",
    "EVAL08_LONG_COST_PER_MILESTONE_USD",
    "nfr_perf_001_budget_s",
    "split_by_roadmap_length",
    "NFR_PERF_001_CAP_S",
    "aggregate_results",
    "build_default_provider_factory",
    "cluster_bootstrap_ci",
    "load_diverse_goals",
    "load_edge_cases",
    "run_chained_e2e_trial",
    "run_controlled_edge_case",
    "run_five_layer_eval",
]

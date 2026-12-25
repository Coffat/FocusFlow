"""Milestone-Scoped Task Decomposer Prototype (PR-E Step 1)."""

from __future__ import annotations

import asyncio
import hashlib
import heapq
import inspect
import json
import logging
import math
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from itertools import zip_longest
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from src.planning.application.dtos.planning_dtos import TaskProposalLLMOutput
from src.planning.application.ports.knowledge_base_port import KnowledgeBasePort
from src.planning.application.ports.knowledge_source_repository_port import (
    KnowledgeSourceRepositoryPort,
)
from src.planning.application.ports.milestone_checkpoint_port import (
    CHECKPOINT_NAMESPACE_VERSION,
    InMemoryMilestoneCheckpointStore,
    MilestoneCheckpointStorePort,
    MilestoneDecompositionOutcome,
    deserialize_outcome,
)
from src.planning.application.services.learning_quality import (
    assess_schedule_feasibility,
    resolve_task_resources_from_tool_results,
    validate_task_coverage,
)
from src.planning.application.services.learning_resource_discovery import (
    KNOWN_CATALOG_DOMAINS,
    GroundedResourceDiscoveryPort,
    canonicalize_resource_url,
    discover_curated_official_resources,
    domains_compatible,
    infer_domain_context,
    knowledge_source_to_learning_resource,
    resolve_resource_domains,
    tokenize_meaningful_terms,
    verify_official_url_live,
)
from src.planning.application.services.pedagogy_linter import lint_task_pedagogy
from src.planning.application.services.roadmap_context_builder import (
    RoadmapContextBuilder,
)
from src.planning.application.services.roadmap_skills import (
    TASK_DECOMPOSER_SKILL,
    build_planning_prompt_registry,
    build_task_decomposer_prompt,
)
from src.planning.application.services.validation_gate.orchestrator import (
    ProposalValidationGateOrchestrator,
    ValidationGateResultDTO,
)
from src.planning.application.services.validation_gate.tier1_schema import (
    _safe_minutes,
    run_tier1_gate,
)
from src.planning.application.services.validation_gate.tier3_judge import (
    TIER3_JUDGE_TIMEOUT_SECONDS,
    Tier3JudgeOutcome,
    execute_tier3_pedagogical_judge,
)
from src.planning.domain.exceptions.planning_exceptions import (
    PlanInfeasibleError,
    ProposalValidationGateError,
)
from src.planning.domain.models.goal import Goal
from src.planning.domain.models.knowledge_concept import LearningResource
from src.planning.domain.models.knowledge_source import (
    KnowledgeIngestionStatus,
    KnowledgeSource,
)
from src.planning.domain.models.milestone import Milestone
from src.planning.domain.models.roadmap import Roadmap
from src.planning.domain.services.resource_relevance import (
    is_landing_page,
    is_on_topic,
    uncovered_topics,
)
from src.planning.domain.services.spatio_temporal_engine import (
    NonSplittableTaskClassifier,
    SpatioTemporalRuleEngine,
)
from src.planning.domain.services.task_duration_fitter import (
    fit_task_durations_to_window,
    round_durations_to_half_hours,
)
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    ConstraintViolationDTO,
    ScheduleAllocationResult,
    ScheduleCompletenessStatus,
    classify_schedule_completeness,
    safe_parse_iso_date,
    safe_parse_iso_datetime,
)
from src.shared_kernel.application.harness.execution_manager import (
    AIExecutionManager,
    HedgeBudget,
)
from src.shared_kernel.application.harness.models import (
    WorkflowRun,
    WorkflowStepExecution,
    WorkflowType,
)
from src.shared_kernel.application.harness.output_language import (
    is_vietnamese_content,
    localized_instruction,
)
from src.shared_kernel.application.harness.untrusted_context import (
    UntrustedBlockKind,
    format_untrusted_block,
    sanitize_untrusted_text,
)
from src.shared_kernel.application.harness.workflow_port import (
    BufferedWorkflowRepo,
    WorkflowRepositoryPort,
)
from src.shared_kernel.application.llm_port import (
    LLMProviderPort,
    PipelineBudgetExhaustedError,
    resolve_observable_error_category,
)
from src.shared_kernel.config import get_settings

logger = logging.getLogger(__name__)

_SCHEDULE_FIELDS = frozenset(
    {"scheduled_date", "scheduled_start", "scheduled_end", "start_time", "end_time"}
)
_DEFAULT_PREFETCH_URL_VERIFY_TIMEOUT_SECONDS = 3.0
_PREFETCH_MILESTONE_RESOURCE_CAP = 12
_EXTRA_TOPICS_PER_MILESTONE = 2
_EXTRA_TOPIC_RESERVE = 0.25
_GROUNDED_DISCOVERY_MAX_CONCURRENCY = 3


def _default_monotonic_now() -> float:
    return asyncio.get_running_loop().time()


@dataclass
class JobBudgetClock:
    """3-tier monotonic deadline clock tracking setup, prefetch, LLM, and merge/validate phases."""

    job_started_at: float
    total_budget_seconds: float
    finalize_reserve_seconds: float = 6.0
    now_fn: Callable[[], float] = field(default=_default_monotonic_now)
    job_deadline: float = field(init=False)
    setup_elapsed_seconds: float = 0.0
    prefetch_elapsed_seconds: float = 0.0
    llm_elapsed_seconds: float = 0.0
    merge_validate_elapsed_seconds: float = 0.0

    def __post_init__(self) -> None:
        self.total_budget_seconds = max(0.05, float(self.total_budget_seconds))
        self.finalize_reserve_seconds = max(0.0, float(self.finalize_reserve_seconds))
        self.job_deadline = self.job_started_at + self.total_budget_seconds

    def elapsed_seconds(self) -> float:
        return max(0.0, self.now_fn() - self.job_started_at)

    def remaining_seconds(self) -> float:
        return self.job_deadline - self.now_fn()

    def remaining_for_ai_seconds(self) -> float:
        return self.remaining_seconds() - self.finalize_reserve_seconds

    def compute_prefetch_budget(
        self,
        cap_seconds: float,
        min_wave_llm_seconds: float,
    ) -> float:
        available = (
            self.remaining_seconds()
            - max(0.0, float(min_wave_llm_seconds))
            - self.finalize_reserve_seconds
        )
        return min(max(0.0, float(cap_seconds)), max(0.0, available))

    def compute_attempt_timeout(self, attempt_cap_seconds: float) -> float:
        avail = self.remaining_for_ai_seconds()
        if avail <= 0:
            raise PipelineBudgetExhaustedError(
                "Milestone subjob cannot start without consuming the proposal finalization budget"
            )
        return min(float(attempt_cap_seconds), avail)

    def assert_can_persist(self) -> None:
        if self.remaining_seconds() <= 0:
            raise PipelineBudgetExhaustedError(
                "Proposal generation exceeded end-to-end job budget before persistence"
            )

    def extend_budget(self, new_total_budget_seconds: float) -> None:
        self.total_budget_seconds = max(0.05, float(new_total_budget_seconds))
        self.job_deadline = self.job_started_at + self.total_budget_seconds

    def to_telemetry_dict(self) -> dict[str, Any]:
        return {
            "setup_ms": int(round(self.setup_elapsed_seconds * 1000)),
            "prefetch_ms": int(round(self.prefetch_elapsed_seconds * 1000)),
            "llm_ms": int(round(self.llm_elapsed_seconds * 1000)),
            "merge_validate_ms": int(round(self.merge_validate_elapsed_seconds * 1000)),
            "total_budget_s": round(self.total_budget_seconds, 3),
            "remaining_s": round(self.remaining_seconds(), 3),
        }


class MilestoneDecompositionTimeoutError(TimeoutError):
    """TimeoutError enriched with milestone checkpoint progress metadata for seamless retry."""

    def __init__(
        self,
        message: str,
        *,
        completed_milestones: int,
        total_milestones: int,
        failed_milestone_sequence: int | None = None,
        resumable: bool | None = None,
        error_category: str = "UPSTREAM_REQUEST_TIMEOUT",
        prefetch_elapsed_ms: int | None = None,
        llm_timeout_granted_s: float | None = None,
    ) -> None:
        super().__init__(message)
        self.completed_milestones = max(0, int(completed_milestones))
        self.total_milestones = max(0, int(total_milestones))
        self.failed_milestone_sequence = failed_milestone_sequence
        self.resumable = bool(resumable) if resumable is not None else self.completed_milestones > 0
        self.error_category = error_category
        self.prefetch_elapsed_ms = prefetch_elapsed_ms
        self.llm_timeout_granted_s = llm_timeout_granted_s


@dataclass(frozen=True, slots=True)
class ReconciledGlobalProposal:
    """Merged global tasks, deterministic T1..TN IDs, and cross-milestone prerequisite DAG."""

    tasks: list[dict[str, Any]]
    dependencies: list[dict[str, Any]]
    namespace_map: dict[tuple[int, str], str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class MilestoneSubjobProgress:
    """Progress emitted after one logical milestone subjob completes successfully."""

    milestone_sequence: int
    completed_count: int
    total_count: int
    from_checkpoint: bool


@dataclass(frozen=True, slots=True)
class MilestoneOutcomeBatch:
    """Deterministic outcome/effort partition for a milestone decomposition subjob."""

    batch_index: int
    batch_total: int
    outcome_indices: tuple[int, ...]
    outcomes: tuple[str, ...]
    outcome_ids: tuple[str, ...]
    effort_minutes: int
    min_tasks: int
    max_tasks: int
    phase_label: str = ""


def _pick_subphase_label(sub_index: int, sub_total: int) -> str:
    """Return a Vietnamese pedagogical progression label for multi-batch outcome splits."""
    if sub_total <= 1:
        return "Trọng tâm & Thực hành"
    if sub_index <= 0:
        return "Nền tảng & Lý thuyết cốt lõi"
    if sub_index >= sub_total - 1:
        return "Tổng hợp, Ôn tập & Đồ án thực chiến"
    middle_labels = (
        "Thực hành có hướng dẫn & Ví dụ",
        "Ứng dụng chuyên sâu & Mở rộng",
    )
    return middle_labels[(sub_index - 1) % len(middle_labels)]


def _task_count_range(effort: int, preferred: int) -> tuple[int, int]:
    # A 20–25 minute focus interval is not a valid AI block. Aim for 30–45
    # minutes per task without inventing effort for a remainder under 30.
    if preferred <= 30:
        maximum = max(1, effort // 30)
        return min(maximum, math.ceil(effort / 45)), maximum
    minimum = max(2 if effort >= 60 else 1, math.ceil(effort / 120))
    return minimum, max(minimum, math.ceil(effort / max(90, preferred)))


def _fit_budget_to_session(budget: dict[str, Any], effort: int, preferred: int) -> None:
    """Let the model size tasks to one learner session without changing AI call batching."""
    session = max(45, preferred)
    bounds = budget["recommended_task_count_range"]
    bounds["max_tasks"] = max(bounds["max_tasks"], math.ceil(effort / session))
    budget["recommended_minutes_per_task"] = min(budget["recommended_minutes_per_task"], session)


def plan_milestone_outcome_batches(
    milestone: Milestone,
    *,
    opt_session_minutes: int = 60,
    max_tasks_per_subjob: int = 10,
    max_minutes_per_subjob: int = 900,
) -> list[MilestoneOutcomeBatch]:
    """Partition a large milestone into deterministic bounded outcome/effort batches.

    Normal-sized milestones (``max_m_tasks <= max_tasks_per_subjob`` AND
    ``milestone_effort <= max_minutes_per_subjob``) return a single batch
    (``batch_index=1, batch_total=1``) preserving 100% identical behavior.
    """
    milestone_effort = max(30, int(getattr(milestone, "estimated_effort_minutes", 60) or 60))
    effective_opt = min(
        120,
        max(30, int(opt_session_minutes if opt_session_minutes is not None else 60)),
    )
    effective_max_tasks = max(2, int(max_tasks_per_subjob))
    effective_max_minutes = max(30, int(max_minutes_per_subjob))
    seq = int(getattr(milestone, "sequence_order", 1) or 1)
    raw_outcomes = tuple(str(out) for out in (getattr(milestone, "learning_outcomes", ()) or ()))
    all_outcome_ids = tuple(f"M{seq}-O{i + 1}" for i in range(len(raw_outcomes)))

    min_m_tasks, max_m_tasks = _task_count_range(milestone_effort, effective_opt)

    if max_m_tasks <= effective_max_tasks and milestone_effort <= effective_max_minutes:
        return [
            MilestoneOutcomeBatch(
                batch_index=1,
                batch_total=1,
                outcome_indices=tuple(range(len(raw_outcomes))),
                outcomes=raw_outcomes,
                outcome_ids=all_outcome_ids,
                effort_minutes=milestone_effort,
                min_tasks=min_m_tasks,
                max_tasks=max_m_tasks,
            )
        ]

    raw_batch_count = max(
        math.ceil(max_m_tasks / effective_max_tasks),
        math.ceil(milestone_effort / effective_max_minutes),
    )
    max_feasible_batches = max(1, milestone_effort // 30)
    batch_count = (
        max(2, min(raw_batch_count, max_feasible_batches)) if max_feasible_batches >= 2 else 1
    )
    if batch_count <= 1:
        return [
            MilestoneOutcomeBatch(
                batch_index=1,
                batch_total=1,
                outcome_indices=tuple(range(len(raw_outcomes))),
                outcomes=raw_outcomes,
                outcome_ids=all_outcome_ids,
                effort_minutes=milestone_effort,
                min_tasks=min(effective_max_tasks, min_m_tasks),
                max_tasks=min(effective_max_tasks, max_m_tasks),
            )
        ]

    base_effort, extra_effort = divmod(milestone_effort, batch_count)
    batch_efforts = [base_effort + (1 if idx < extra_effort else 0) for idx in range(batch_count)]

    n_outcomes = len(raw_outcomes)
    batch_outcome_slices: list[tuple[int, ...]] = []
    batch_phase_labels: list[str] = []

    if n_outcomes == 0:
        for b_idx in range(batch_count):
            batch_outcome_slices.append(())
            batch_phase_labels.append(
                f"Phần {b_idx + 1}/{batch_count}: {_pick_subphase_label(b_idx, batch_count)}"
            )
    elif n_outcomes >= batch_count:
        base_o, rem_o = divmod(n_outcomes, batch_count)
        cursor = 0
        for b_idx in range(batch_count):
            size = base_o + (1 if b_idx < rem_o else 0)
            batch_outcome_slices.append(tuple(range(cursor, cursor + size)))
            batch_phase_labels.append(f"Phần {b_idx + 1}/{batch_count}")
            cursor += size
    else:
        assigned_out_indices = [(b_idx * n_outcomes) // batch_count for b_idx in range(batch_count)]
        counts_per_outcome: dict[int, int] = {}
        for out_idx in assigned_out_indices:
            counts_per_outcome[out_idx] = counts_per_outcome.get(out_idx, 0) + 1
        seen_per_outcome: dict[int, int] = {}
        for b_idx, out_idx in enumerate(assigned_out_indices):
            sub_idx = seen_per_outcome.get(out_idx, 0)
            seen_per_outcome[out_idx] = sub_idx + 1
            sub_total = counts_per_outcome[out_idx]
            batch_outcome_slices.append((out_idx,))
            if sub_total > 1:
                sub_label = _pick_subphase_label(sub_idx, sub_total)
                batch_phase_labels.append(
                    f"Phần {b_idx + 1}/{batch_count} "
                    f"({all_outcome_ids[out_idx]} — Bước {sub_idx + 1}/{sub_total}: {sub_label})"
                )
            else:
                batch_phase_labels.append(
                    f"Phần {b_idx + 1}/{batch_count} ({all_outcome_ids[out_idx]})"
                )

    batches: list[MilestoneOutcomeBatch] = []
    for b_idx in range(batch_count):
        b_effort = batch_efforts[b_idx]
        b_min_tasks, b_max_tasks = _task_count_range(b_effort, effective_opt)
        b_min_tasks = min(effective_max_tasks, b_min_tasks)
        b_max_tasks = min(effective_max_tasks, b_max_tasks)
        indices = batch_outcome_slices[b_idx]
        batches.append(
            MilestoneOutcomeBatch(
                batch_index=b_idx + 1,
                batch_total=batch_count,
                outcome_indices=indices,
                outcomes=tuple(raw_outcomes[i] for i in indices),
                outcome_ids=tuple(all_outcome_ids[i] for i in indices),
                effort_minutes=b_effort,
                min_tasks=b_min_tasks,
                max_tasks=b_max_tasks,
                phase_label=batch_phase_labels[b_idx],
            )
        )
    return batches


def calculate_dynamic_subjob_concurrency(milestone_count: int, *, ceiling: int) -> int:
    """Return a bounded worker count that runs up to `ceiling` milestones in 1 parallel wave."""
    if milestone_count <= 0:
        return 0
    return min(max(1, milestone_count), max(1, int(ceiling)))


def calculate_effective_subjob_waves(
    batches_by_milestone: Sequence[Sequence[MilestoneOutcomeBatch]],
    *,
    concurrency: int,
) -> tuple[int, int, int]:
    """Return ``(total_batches, max_batches_in_milestone, effective_waves)`` for pending milestones."""
    if not batches_by_milestone:
        return 0, 0, 1
    batch_counts = [max(1, len(batches)) for batches in batches_by_milestone]
    total_batches = sum(batch_counts)
    max_batches = max(batch_counts)
    effective_waves = max(
        1,
        math.ceil(total_batches / max(1, int(concurrency))),
        max_batches,
    )
    return total_batches, max_batches, effective_waves


def calculate_multi_wave_pipeline_budget(
    milestone_count: int,
    *,
    concurrency: int,
    base_budget_seconds: float = 60.0,
    extra_seconds_per_wave: float = 42.0,
    max_budget_seconds: float = 300.0,
    min_critical_path_waves: int = 1,
) -> float:
    """Scale total job timeout linearly by parallel waves while keeping 1 wave at base_budget_seconds."""
    base = max(0.05, float(base_budget_seconds))
    if milestone_count <= 0:
        return base
    waves = max(
        1,
        math.ceil(milestone_count / max(1, int(concurrency))),
        max(1, int(min_critical_path_waves)),
    )
    computed = base + (waves - 1) * max(0.0, float(extra_seconds_per_wave))
    ceiling = max(base, float(max_budget_seconds))
    return min(ceiling, computed)


def calculate_batched_multi_wave_pipeline_budget(
    milestones: Sequence[Milestone],
    *,
    concurrency: int,
    opt_session_minutes: int = 60,
    max_tasks_per_subjob: int = 10,
    max_minutes_per_subjob: int = 900,
    base_budget_seconds: float = 60.0,
    extra_seconds_per_wave: float = 42.0,
    max_budget_seconds: float = 300.0,
) -> float:
    """Scale total pipeline timeout accounting for sequential batches of large milestones."""
    if not milestones:
        return max(0.05, float(base_budget_seconds))
    batches_list = [
        plan_milestone_outcome_batches(
            m,
            opt_session_minutes=opt_session_minutes,
            max_tasks_per_subjob=max_tasks_per_subjob,
            max_minutes_per_subjob=max_minutes_per_subjob,
        )
        for m in milestones
    ]
    # Batches of one milestone run in parallel, but the ceiling still allows them to queue.
    total_batches, max_batches, _ = calculate_effective_subjob_waves(
        batches_list,
        concurrency=concurrency,
    )
    return calculate_multi_wave_pipeline_budget(
        total_batches,
        concurrency=concurrency,
        base_budget_seconds=base_budget_seconds,
        extra_seconds_per_wave=extra_seconds_per_wave,
        max_budget_seconds=max_budget_seconds,
        min_critical_path_waves=max_batches,
    )


def calculate_milestone_subjob_timeout(
    *,
    pipeline_remaining_seconds: float,
    attempt_cap_seconds: float,
    finalization_reserve_seconds: float,
) -> float:
    """Protect merge and global validation time from milestone LLM calls."""
    available = pipeline_remaining_seconds - finalization_reserve_seconds
    if available <= 0:
        raise PipelineBudgetExhaustedError(
            "Milestone subjob cannot start without consuming the proposal finalization budget"
        )
    return min(attempt_cap_seconds, available)


async def run_dynamic_subjob_pool[T, R](
    *,
    items: Sequence[T],
    worker_count: int,
    run_one: Callable[[T], Awaitable[R]],
    priority: Callable[[T], int] | None = None,
    budget_clock: JobBudgetClock | None = None,
) -> list[R | BaseException]:
    """Run every item once with work-stealing semantics and ordered results.

    When ``budget_clock`` is provided, stops dispatching new subjobs once
    ``budget_clock.remaining_for_ai_seconds() <= 0``, recording
    ``PipelineBudgetExhaustedError`` for remaining queued items while allowing
    already-running subjobs to finish and preserve their checkpoints.
    """
    if not items:
        return []

    queue: asyncio.Queue[tuple[int, T]] = asyncio.Queue()
    indices = list(range(len(items)))
    if priority is not None and len(items) > worker_count:
        # Start long sequential chains early. Keep original indices for ordered results.
        indices.sort(key=lambda index: priority(items[index]), reverse=True)
    for index in indices:
        queue.put_nowait((index, items[index]))

    results: dict[int, R | BaseException] = {}

    async def _worker() -> None:
        while True:
            try:
                index, item = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            try:
                if budget_clock is not None and budget_clock.remaining_for_ai_seconds() <= 0:
                    results[index] = PipelineBudgetExhaustedError(
                        "Milestone subjob cannot start without consuming the proposal finalization budget"
                    )
                    continue
                results[index] = await run_one(item)
            except asyncio.CancelledError:
                raise
            except BaseException as exc:
                results[index] = exc
            finally:
                queue.task_done()

    workers = [
        asyncio.create_task(_worker()) for _ in range(min(len(items), max(1, int(worker_count))))
    ]
    try:
        await asyncio.gather(*workers)
    finally:
        for worker in workers:
            if not worker.done():
                worker.cancel()

    return [results[index] for index in range(len(items))]


def compute_milestone_content_hash(
    milestone: Milestone,
    target_date: date | datetime | str | None = None,
) -> str:
    """Compute deterministic sha256 hash of milestone content.

    Incorporates milestone title, description, estimated_effort_minutes, target_date,
    outcomes (id, description, criteria), and concepts.
    """
    target_date_str = ""
    if isinstance(target_date, (date, datetime)):
        target_date_str = target_date.isoformat()
    elif target_date is not None:
        target_date_str = str(target_date).strip()
    elif getattr(milestone, "target_date", None) is not None:
        m_td = getattr(milestone, "target_date")
        target_date_str = (
            m_td.isoformat() if isinstance(m_td, (date, datetime)) else str(m_td).strip()
        )

    outcomes_canonical: list[dict[str, str]] = []
    for idx, out in enumerate(getattr(milestone, "learning_outcomes", ()) or ()):
        if isinstance(out, dict):
            outcomes_canonical.append(
                {
                    "id": str(out.get("id") or out.get("outcome_id") or f"out_{idx}").strip(),
                    "description": str(
                        out.get("description") or out.get("text") or out.get("title") or ""
                    ).strip(),
                    "criteria": str(
                        out.get("criteria") or out.get("completion_criteria") or ""
                    ).strip(),
                }
            )
        else:
            outcomes_canonical.append(
                {
                    "id": f"out_{idx}",
                    "description": str(out).strip(),
                    "criteria": "",
                }
            )

    req_concepts = sorted(
        str(c).strip()
        for c in (getattr(milestone, "required_concepts", ()) or ())
        if str(c).strip()
    )
    unver_concepts = sorted(
        str(c).strip()
        for c in (getattr(milestone, "unverified_concepts", ()) or ())
        if str(c).strip()
    )
    prereq_ids = sorted(
        str(pid).strip()
        for pid in (getattr(milestone, "prerequisite_milestone_ids", ()) or ())
        if str(pid).strip()
    )

    content_dict = {
        "title": (milestone.title or "").strip(),
        "description": (milestone.description or "").strip(),
        "estimated_effort_minutes": int(milestone.estimated_effort_minutes or 0),
        "target_date": target_date_str,
        "outcomes": outcomes_canonical,
        "completion_criteria": (milestone.completion_criteria or "").strip(),
        "required_concepts": req_concepts,
        "unverified_concepts": unver_concepts,
        "prerequisite_milestone_ids": prereq_ids,
    }
    canonical_json = json.dumps(
        content_dict, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def compute_decomposition_context_fingerprint(
    *,
    milestone: Milestone,
    all_milestones: Sequence[Milestone] = (),
    target_date: date | datetime | str | None = None,
    start_date: date | datetime | str | None = None,
    learner_profile: Any = None,
    prior_knowledge_level: str | None = None,
    clarification_context: str | None = None,
    availability: AvailabilityConfigurationDTO | Any = None,
    prefetched_resources: Sequence[LearningResource | Any] = (),
    knowledge_sources: Sequence[KnowledgeSource | Any] = (),
    knowledge_chunks: Sequence[Any] = (),
    memory_items: Sequence[Any] = (),
    concept_masteries: Sequence[Any] = (),
    prompt_checksum: str = "",
    schema_checksum: str = "",
    model_name: str = "",
) -> str:
    """Compute canonical 7-dimensional SHA-256 fingerprint (Checkpoint v2) for milestone decomposition.

    Dimensions captured:
    1. Milestone Core: milestone.id, title, description, estimated_effort_minutes, target_date,
       outcomes (id, description, criteria), KB concepts (required/unverified), prerequisite_milestone_ids.
    2. Learner Profile & Goal Clarification: prior_knowledge_level, opt_session_minutes,
       estimation_bias_beta, clarification_context.
    3. Availability & Capacity & Timeline: mode, default_daily_quota_minutes, disabled weekdays, start_date.
    4. RAG / Knowledge Evidence (v2): stable chunk IDs/text AND stable learner ``KnowledgeSource``
       document identifiers/versions (``id``, ``content_hash``, ``updated_at``, ``title``, ``source_uri``,
       ``ingestion_status``, ``chunk_count``). Volatile Tier 2 grounded search results
       (``prefetched_resources``) are intentionally excluded so checkpoint lookup runs BEFORE prefetch
       and search timeout->success transitions never invalidate completed milestones.
    5. Learner Memory Items & Concept Masteries: hash of memory IDs/values & mastery scores/statuses.
    6. Sibling Milestones Outline: hash of all sibling milestones (sequence_order, title, outcomes).
    7. Prompt Schema & Model: prompt_checksum, schema_checksum, and stage-resolved model_name.
    """
    del (
        prefetched_resources
    )  # Intentionally excluded in Checkpoint v2 (volatile Tier 2 search results)
    target_date_str = ""
    if isinstance(target_date, (date, datetime)):
        target_date_str = target_date.isoformat()
    elif target_date is not None:
        target_date_str = str(target_date).strip()
    elif getattr(milestone, "target_date", None) is not None:
        m_td = getattr(milestone, "target_date")
        target_date_str = (
            m_td.isoformat() if isinstance(m_td, (date, datetime)) else str(m_td).strip()
        )

    start_date_str = ""
    if isinstance(start_date, (date, datetime)):
        start_date_str = start_date.isoformat()
    elif start_date is not None:
        start_date_str = str(start_date).strip()

    outcomes_canonical: list[dict[str, str]] = []
    for idx, out in enumerate(getattr(milestone, "learning_outcomes", ()) or ()):
        if isinstance(out, dict):
            outcomes_canonical.append(
                {
                    "id": str(out.get("id") or out.get("outcome_id") or f"out_{idx}").strip(),
                    "description": str(
                        out.get("description") or out.get("text") or out.get("title") or ""
                    ).strip(),
                    "criteria": str(
                        out.get("criteria") or out.get("completion_criteria") or ""
                    ).strip(),
                }
            )
        else:
            outcomes_canonical.append(
                {
                    "id": f"out_{idx}",
                    "description": str(out).strip(),
                    "criteria": "",
                }
            )

    req_concepts = sorted(
        str(c).strip()
        for c in (getattr(milestone, "required_concepts", ()) or ())
        if str(c).strip()
    )
    unver_concepts = sorted(
        str(c).strip()
        for c in (getattr(milestone, "unverified_concepts", ()) or ())
        if str(c).strip()
    )
    prereq_ids = sorted(
        str(pid).strip()
        for pid in (getattr(milestone, "prerequisite_milestone_ids", ()) or ())
        if str(pid).strip()
    )

    milestone_core = {
        "id": str(milestone.id).strip(),
        "title": (milestone.title or "").strip(),
        "description": (milestone.description or "").strip(),
        "estimated_effort_minutes": int(milestone.estimated_effort_minutes or 0),
        "target_date": target_date_str,
        "outcomes": outcomes_canonical,
        "completion_criteria": (milestone.completion_criteria or "").strip(),
        "required_concepts": req_concepts,
        "unverified_concepts": unver_concepts,
        "prerequisite_milestone_ids": prereq_ids,
    }

    prior_level = (
        str(prior_knowledge_level).strip()
        if prior_knowledge_level is not None
        else str(
            getattr(learner_profile, "prior_knowledge_level", "BEGINNER") or "BEGINNER"
        ).strip()
    )
    opt_session = int(getattr(learner_profile, "opt_session_minutes", 45) or 45)
    bias_beta = float(getattr(learner_profile, "estimation_bias_beta", 1.0) or 1.0)

    clarification_ctx_str = str(clarification_context or "").strip()
    learner_profile_data = {
        "prior_knowledge_level": prior_level,
        "opt_session_minutes": opt_session,
        "estimation_bias_beta": round(bias_beta, 4),
        "clarification_context": clarification_ctx_str,
    }

    avail_mode = str(getattr(availability, "mode", "MODE_A") or "MODE_A").strip()
    default_daily_quota = int(getattr(availability, "default_daily_quota_minutes", 120) or 120)
    raw_disabled = getattr(availability, "disabled_weekdays", ()) or ()
    disabled_weekdays = sorted(str(w).strip().lower() for w in raw_disabled if str(w).strip())

    availability_data = {
        "mode": avail_mode,
        "default_daily_quota_minutes": default_daily_quota,
        "disabled_weekdays": disabled_weekdays,
        "start_date": start_date_str,
    }

    chunks_data: list[dict[str, str]] = []
    for c in knowledge_chunks or ():
        c_id = str(
            getattr(c, "id", None)
            or getattr(c, "chunk_id", None)
            or (c.get("id") if isinstance(c, dict) else "")
            or (c.get("chunk_id") if isinstance(c, dict) else "")
            or ""
        ).strip()
        c_text = str(
            getattr(c, "content", None)
            or getattr(c, "text", None)
            or (c.get("content") if isinstance(c, dict) else "")
            or (c.get("text") if isinstance(c, dict) else "")
            or ""
        ).strip()
        chunks_data.append({"id": c_id, "text": c_text})
    chunks_data.sort(key=lambda x: (x["id"], x["text"]))

    sources_data: list[dict[str, Any]] = []
    for src in knowledge_sources or ():
        s_id = str(
            getattr(src, "id", None)
            or getattr(src, "source_id", None)
            or (src.get("id") if isinstance(src, dict) else "")
            or (src.get("source_id") if isinstance(src, dict) else "")
            or ""
        ).strip()
        s_hash = str(
            getattr(src, "content_hash", None)
            or (src.get("content_hash") if isinstance(src, dict) else "")
            or ""
        ).strip()
        raw_updated = (
            getattr(src, "updated_at", None) if not isinstance(src, dict) else src.get("updated_at")
        )
        s_updated = (
            raw_updated.isoformat()
            if isinstance(raw_updated, (date, datetime))
            else str(raw_updated or "").strip()
        )
        s_title = str(
            getattr(src, "title", None) or (src.get("title") if isinstance(src, dict) else "") or ""
        ).strip()
        s_uri = str(
            getattr(src, "source_uri", None)
            or getattr(src, "url", None)
            or (src.get("source_uri") if isinstance(src, dict) else "")
            or (src.get("url") if isinstance(src, dict) else "")
            or ""
        ).strip()
        s_status = str(
            getattr(src, "ingestion_status", None)
            or (src.get("ingestion_status") if isinstance(src, dict) else "")
            or ""
        ).strip()
        raw_chunks_cnt = (
            getattr(src, "chunk_count", 0)
            if not isinstance(src, dict)
            else src.get("chunk_count", 0)
        )
        s_chunks_cnt = int(raw_chunks_cnt or 0)
        if s_id or s_hash or s_title or s_uri:
            sources_data.append(
                {
                    "id": s_id,
                    "content_hash": s_hash,
                    "updated_at": s_updated,
                    "title": s_title,
                    "source_uri": s_uri,
                    "ingestion_status": s_status,
                    "chunk_count": s_chunks_cnt,
                }
            )
    sources_data.sort(
        key=lambda x: (
            str(x["id"]),
            str(x["content_hash"]),
            str(x["updated_at"]),
            str(x["title"]),
            str(x["source_uri"]),
            str(x["ingestion_status"]),
            int(x["chunk_count"]),
        )
    )

    rag_evidence = {
        "chunks": chunks_data,
        "knowledge_sources": sources_data,
    }

    memories_data: list[dict[str, str]] = []
    for m in memory_items or ():
        m_id = str(
            getattr(m, "id", None)
            or getattr(m, "memory_id", None)
            or (m.get("id") if isinstance(m, dict) else "")
            or (m.get("memory_id") if isinstance(m, dict) else "")
            or ""
        ).strip()
        m_key = str(
            getattr(m, "memory_key", None)
            or (m.get("memory_key") if isinstance(m, dict) else "")
            or ""
        ).strip()
        m_val_raw = (
            getattr(m, "memory_value", None)
            if not isinstance(m, dict)
            else m.get("memory_value", m.get("value"))
        )
        m_val = (
            json.dumps(m_val_raw, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            if isinstance(m_val_raw, (dict, list))
            else str(m_val_raw or "").strip()
        )
        m_status = str(
            getattr(m, "status", None) or (m.get("status") if isinstance(m, dict) else "") or ""
        ).strip()
        if m_id or m_key or m_val:
            memories_data.append(
                {
                    "id": m_id,
                    "memory_key": m_key,
                    "memory_value": m_val,
                    "status": m_status,
                }
            )
    memories_data.sort(key=lambda x: (x["id"], x["memory_key"], x["memory_value"], x["status"]))

    masteries_data: list[dict[str, Any]] = []
    for cm in concept_masteries or ():
        cm_id = str(
            getattr(cm, "id", None)
            or getattr(cm, "mastery_id", None)
            or getattr(cm, "concept_id", None)
            or (cm.get("id") if isinstance(cm, dict) else "")
            or (cm.get("mastery_id") if isinstance(cm, dict) else "")
            or (cm.get("concept_id") if isinstance(cm, dict) else "")
            or ""
        ).strip()
        cm_concept = str(
            getattr(cm, "concept_id", None)
            or getattr(cm, "concept_key", None)
            or (cm.get("concept_id") if isinstance(cm, dict) else "")
            or (cm.get("concept_key") if isinstance(cm, dict) else "")
            or ""
        ).strip()
        raw_score = (
            getattr(cm, "mastery_score", None)
            if not isinstance(cm, dict)
            else cm.get("mastery_score")
        )
        cm_score = round(float(raw_score), 4) if raw_score is not None else None
        cm_status = str(
            getattr(cm, "status", None) or (cm.get("status") if isinstance(cm, dict) else "") or ""
        ).strip()
        if cm_id or cm_concept:
            masteries_data.append(
                {
                    "id": cm_id,
                    "concept_id": cm_concept,
                    "mastery_score": cm_score,
                    "status": cm_status,
                }
            )
    masteries_data.sort(
        key=lambda x: (
            str(x["id"]),
            str(x["concept_id"]),
            "" if x["mastery_score"] is None else f"{x['mastery_score']:.4f}",
            str(x["status"]),
        )
    )

    learner_memory_data = {
        "memories": memories_data,
        "masteries": masteries_data,
    }

    siblings_data: list[dict[str, Any]] = []
    for sib in sorted(all_milestones or (), key=lambda x: getattr(x, "sequence_order", 0)):
        if getattr(sib, "id", None) == getattr(milestone, "id", None):
            continue
        outcomes_list = [
            str(out.get("description") or out.get("title") or out).strip()
            if isinstance(out, dict)
            else str(out).strip()
            for out in (getattr(sib, "learning_outcomes", ()) or ())
        ]
        siblings_data.append(
            {
                "sequence_order": int(getattr(sib, "sequence_order", 0)),
                "title": str(getattr(sib, "title", "") or "").strip(),
                "learning_outcomes": outcomes_list,
            }
        )

    effective_schema_checksum = str(schema_checksum or "").strip()
    if not effective_schema_checksum:
        schema_dict = _scoped_response_schema()
        effective_schema_checksum = hashlib.sha256(
            json.dumps(schema_dict, sort_keys=True).encode("utf-8")
        ).hexdigest()

    prompt_schema_model = {
        "prompt_checksum": str(prompt_checksum or "").strip(),
        "schema_checksum": effective_schema_checksum,
        "model_name": str(model_name or "").strip(),
    }

    fingerprint_dict = {
        "1_milestone_core": milestone_core,
        "2_learner_profile": learner_profile_data,
        "3_availability_capacity": availability_data,
        "4_rag_knowledge_evidence": rag_evidence,
        "5_learner_memory_and_masteries": learner_memory_data,
        "6_sibling_milestones_outline": siblings_data,
        "7_prompt_schema_model": prompt_schema_model,
    }
    canonical_json = json.dumps(
        fingerprint_dict,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def compute_milestone_checkpoint_key(
    *,
    roadmap_id: UUID | str | None = None,
    milestone: Milestone,
    prompt_checksum: str = "",
    model_name: str = "",
    target_date: date | datetime | str | None = None,
    start_date: date | datetime | str | None = None,
    all_milestones: Sequence[Milestone] = (),
    learner_profile: Any = None,
    prior_knowledge_level: str | None = None,
    clarification_context: str | None = None,
    availability: AvailabilityConfigurationDTO | Any = None,
    prefetched_resources: Sequence[LearningResource | Any] = (),
    knowledge_sources: Sequence[KnowledgeSource | Any] = (),
    knowledge_chunks: Sequence[Any] = (),
    memory_items: Sequence[Any] = (),
    concept_masteries: Sequence[Any] = (),
    schema_checksum: str = "",
    context_fingerprint: str | None = None,
    batch_spec: dict[str, Any] | None = None,
) -> str:
    """Construct deterministic v2 namespaced SHA-256 checkpoint key for milestone decomposition.

    Returns ``v2:<sha256>`` so legacy v1 keys never collide with v2 keys.
    When ``batch_spec`` is provided with ``batch_total > 1``, incorporates the canonical
    batch partition so each batch of a large milestone checkpoints independently while
    single-batch milestones keep 100% identical v2 keys.
    """
    r_id_str = str(roadmap_id or getattr(milestone, "roadmap_id", "") or "").strip()
    m_id_str = str(milestone.id).strip()
    effective_fingerprint = (
        context_fingerprint
        if context_fingerprint is not None
        else compute_decomposition_context_fingerprint(
            milestone=milestone,
            all_milestones=all_milestones,
            target_date=target_date,
            start_date=start_date,
            learner_profile=learner_profile,
            prior_knowledge_level=prior_knowledge_level,
            clarification_context=clarification_context,
            availability=availability,
            prefetched_resources=prefetched_resources,
            knowledge_sources=knowledge_sources,
            knowledge_chunks=knowledge_chunks,
            memory_items=memory_items,
            concept_masteries=concept_masteries,
            prompt_checksum=prompt_checksum,
            schema_checksum=schema_checksum,
            model_name=model_name,
        )
    )
    raw_key = f"{CHECKPOINT_NAMESPACE_VERSION}:{r_id_str}:{m_id_str}:{effective_fingerprint}"
    if batch_spec is not None and int(batch_spec.get("batch_total", 1) or 1) > 1:
        canonical_batch = json.dumps(
            {
                "batch_index": int(batch_spec.get("batch_index", 1) or 1),
                "batch_total": int(batch_spec.get("batch_total", 1) or 1),
                "outcome_ids": [str(oid).strip() for oid in (batch_spec.get("outcome_ids") or ())],
                "effort_minutes": int(batch_spec.get("effort_minutes", 0) or 0),
            },
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        raw_key = f"{raw_key}:batch:{canonical_batch}"
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    return f"{CHECKPOINT_NAMESPACE_VERSION}:{digest}"


def topological_sort_milestones(milestones: Sequence[Milestone]) -> list[Milestone]:
    """Sort milestones topologically by `prerequisite_milestone_ids`, breaking ties by `sequence_order`."""
    if not milestones:
        return []

    by_id: dict[UUID, Milestone] = {m.id: m for m in milestones}
    in_degree: dict[UUID, int] = {m.id: 0 for m in milestones}
    dependents: dict[UUID, list[UUID]] = {m.id: [] for m in milestones}

    for m in milestones:
        seen_preds: set[UUID] = set()
        for raw_pid in getattr(m, "prerequisite_milestone_ids", ()) or ():
            pid = raw_pid if isinstance(raw_pid, UUID) else UUID(str(raw_pid))
            if pid in by_id and pid != m.id and pid not in seen_preds:
                seen_preds.add(pid)
                dependents[pid].append(m.id)
                in_degree[m.id] += 1

    heap: list[tuple[int, str, UUID]] = []
    for m in milestones:
        if in_degree[m.id] == 0:
            heapq.heappush(heap, (m.sequence_order, str(m.id), m.id))

    ordered: list[Milestone] = []
    while heap:
        _, _, mid = heapq.heappop(heap)
        ordered.append(by_id[mid])
        for succ_id in dependents[mid]:
            in_degree[succ_id] -= 1
            if in_degree[succ_id] == 0:
                succ = by_id[succ_id]
                heapq.heappush(heap, (succ.sequence_order, str(succ.id), succ.id))

    if len(ordered) != len(milestones):
        raise ProposalValidationGateError(
            message="Thứ tự phụ thuộc giữa các cột mốc đang bị lặp vòng. Vui lòng điều chỉnh lại.",
            code="DEPENDENCY_CYCLE_DETECTED",
            violations=[
                {
                    "task_index": None,
                    "field": "prerequisite_milestone_ids",
                    "rule_code": "DEPENDENCY_CYCLE_DETECTED",
                    "expected_bound": "Acyclic milestone prerequisite graph",
                    "actual_value": "Cycle detected",
                    "suggested_fix": "Loại bỏ phụ thuộc vòng giữa các cột mốc.",
                }
            ],
        )
    return ordered


def _select_milestone_sinks(
    tasks: Sequence[dict[str, Any]],
    internal_edges: Sequence[tuple[str, str]],
) -> list[dict[str, Any]]:
    """Select out-degree-0 sink tasks within a milestone, prioritizing PROJECT then REVIEW when unlinked."""
    out_degree: dict[str, int] = {str(t["task_id"]): 0 for t in tasks}
    for pred_id, _ in internal_edges:
        if pred_id in out_degree:
            out_degree[pred_id] += 1
    sinks = [t for t in tasks if out_degree.get(str(t["task_id"]), 0) == 0]
    if not sinks:
        sinks = [tasks[-1]]
    if internal_edges:
        return sinks
    project_sinks = [t for t in sinks if str(t.get("task_type", "")).upper() == "PROJECT"]
    if project_sinks:
        return project_sinks
    review_sinks = [t for t in sinks if str(t.get("task_type", "")).upper() == "REVIEW"]
    if review_sinks:
        return review_sinks
    return sinks


def _select_milestone_sources(
    tasks: Sequence[dict[str, Any]],
    internal_edges: Sequence[tuple[str, str]],
) -> list[dict[str, Any]]:
    """Select in-degree-0 source tasks within a milestone, prioritizing THEORY when unlinked."""
    in_degree: dict[str, int] = {str(t["task_id"]): 0 for t in tasks}
    for _, succ_id in internal_edges:
        if succ_id in in_degree:
            in_degree[succ_id] += 1
    sources = [t for t in tasks if in_degree.get(str(t["task_id"]), 0) == 0]
    if not sources:
        sources = [tasks[0]]
    if internal_edges:
        return sources
    theory_sources = [t for t in sources if str(t.get("task_type", "")).upper() == "THEORY"]
    if theory_sources:
        return theory_sources
    return sources


def reconcile_milestone_proposals(
    sorted_milestones: Sequence[Milestone],
    outcomes_by_milestone_id: dict[UUID, MilestoneDecompositionOutcome],
) -> ReconciledGlobalProposal:
    """Remap per-milestone local IDs to deterministic T1..TN and connect explicit prerequisites."""
    all_tasks: list[dict[str, Any]] = []
    all_deps: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str]] = set()
    namespace_map: dict[tuple[int, str], str] = {}
    seen_titles: set[str] = set()

    tasks_by_mid: dict[UUID, list[dict[str, Any]]] = {}
    internal_edges_by_mid: dict[UUID, list[tuple[str, str]]] = {}

    global_idx = 1
    for milestone in sorted_milestones:
        outcome = outcomes_by_milestone_id[milestone.id]
        local_to_global: dict[str, str] = {}
        milestone_tasks: list[dict[str, Any]] = []

        for local_idx, raw_task in enumerate(outcome.tasks):
            t_copy = {k: v for k, v in raw_task.items() if k not in _SCHEDULE_FIELDS}
            raw_tid = str(t_copy.get("task_id") or t_copy.get("id") or f"task_{local_idx}").strip()
            global_tid = f"T{global_idx}"
            global_idx += 1

            local_to_global[raw_tid] = global_tid
            local_to_global.setdefault(f"task_{local_idx}", global_tid)
            namespace_map[(milestone.sequence_order, raw_tid)] = global_tid

            t_copy["task_id"] = global_tid
            t_copy["milestone_id"] = str(milestone.id)
            # Milestones are generated in parallel and cannot see each other's titles.
            base_title = str(t_copy.get("title") or "").strip()
            title, suffix = base_title, 1
            label = (
                "Cột mốc"
                if is_vietnamese_content(
                    base_title, milestone.title, getattr(milestone, "description", "") or ""
                )
                else "Milestone"
            )
            while title and _normalize_task_title_key(title) in seen_titles:
                part = f".{suffix}" if suffix > 1 else ""
                title = f"{base_title} ({label} {milestone.sequence_order}{part})"
                suffix += 1
            if title != base_title:
                t_copy["title"] = title
            seen_titles.add(_normalize_task_title_key(title))
            milestone_tasks.append(t_copy)

        internal_edges: list[tuple[str, str]] = []
        for dep in outcome.dependencies:
            pred_raw = str(dep.get("predecessor_id", "")).strip()
            succ_raw = str(dep.get("successor_id", "")).strip()
            pred_global = local_to_global.get(pred_raw)
            succ_global = local_to_global.get(succ_raw)
            if pred_global is None or succ_global is None or pred_global == succ_global:
                continue
            edge = (pred_global, succ_global)
            internal_edges.append(edge)
            if edge not in seen_edges:
                seen_edges.add(edge)
                all_deps.append(
                    {
                        "predecessor_id": pred_global,
                        "successor_id": succ_global,
                        "is_mandatory": bool(dep.get("is_mandatory", True)),
                    }
                )

        for t_copy in milestone_tasks:
            succ_global = str(t_copy["task_id"])
            raw_prereqs = t_copy.get("prerequisite_ids") or t_copy.get("depends_on") or []
            if isinstance(raw_prereqs, list):
                remapped_prereqs: list[str] = []
                for p in raw_prereqs:
                    pred_global = local_to_global.get(str(p).strip())
                    if pred_global is None or pred_global == succ_global:
                        continue
                    remapped_prereqs.append(pred_global)
                    edge = (pred_global, succ_global)
                    internal_edges.append(edge)
                    if edge not in seen_edges:
                        seen_edges.add(edge)
                        all_deps.append(
                            {
                                "predecessor_id": pred_global,
                                "successor_id": succ_global,
                                "is_mandatory": True,
                            }
                        )
                t_copy["prerequisite_ids"] = remapped_prereqs

        tasks_by_mid[milestone.id] = milestone_tasks
        internal_edges_by_mid[milestone.id] = internal_edges
        all_tasks.extend(milestone_tasks)

    # Cross-milestone DAG edges: ONLY from explicit Milestone.prerequisite_milestone_ids.
    milestone_by_id = {m.id: m for m in sorted_milestones}
    for m_succ in sorted_milestones:
        succ_tasks = tasks_by_mid.get(m_succ.id, [])
        if not succ_tasks:
            continue
        succ_sources = _select_milestone_sources(
            succ_tasks, internal_edges_by_mid.get(m_succ.id, [])
        )
        for raw_pid in getattr(m_succ, "prerequisite_milestone_ids", ()) or ():
            pred_id = raw_pid if isinstance(raw_pid, UUID) else UUID(str(raw_pid))
            if pred_id == m_succ.id or pred_id not in milestone_by_id:
                continue
            pred_tasks = tasks_by_mid.get(pred_id, [])
            if not pred_tasks:
                continue
            pred_sinks = _select_milestone_sinks(pred_tasks, internal_edges_by_mid.get(pred_id, []))
            for sink_task in pred_sinks:
                for source_task in succ_sources:
                    edge = (str(sink_task["task_id"]), str(source_task["task_id"]))
                    if edge[0] != edge[1] and edge not in seen_edges:
                        seen_edges.add(edge)
                        all_deps.append(
                            {
                                "predecessor_id": edge[0],
                                "successor_id": edge[1],
                                "is_mandatory": True,
                            }
                        )

    return ReconciledGlobalProposal(
        tasks=all_tasks,
        dependencies=all_deps,
        namespace_map=namespace_map,
    )


def _normalize_task_title_key(title: str) -> str:
    return " ".join(str(title or "").lower().split())


def _deduplicate_violations(
    violations: Sequence[ConstraintViolationDTO],
) -> list[ConstraintViolationDTO]:
    seen: set[tuple[int | None, str, str, str]] = set()
    unique: list[ConstraintViolationDTO] = []
    for v in violations:
        sig = (v.task_index, v.field, v.rule_code, v.expected_bound)
        if sig in seen:
            continue
        seen.add(sig)
        unique.append(v)
    return unique


def _validate_batch_coverage(
    batch_tasks: Sequence[dict[str, Any]],
    *,
    milestone: Milestone,
    batch: MilestoneOutcomeBatch,
) -> list[ConstraintViolationDTO]:
    """Validate batch-scoped outcome coverage, effort bounds, and intra-batch uniqueness."""
    violations: list[ConstraintViolationDTO] = []
    target_mid_str = str(milestone.id)
    matching_tasks: list[tuple[int, dict[str, Any]]] = []
    normalized_titles: dict[str, int] = {}

    for idx, task in enumerate(batch_tasks):
        if str(task.get("milestone_id")) == target_mid_str:
            matching_tasks.append((idx, task))
        norm_title = _normalize_task_title_key(str(task.get("title", "")))
        if norm_title:
            normalized_titles[norm_title] = normalized_titles.get(norm_title, 0) + 1
        for field_name in ("learning_objective", "completion_criteria"):
            if not str(task.get(field_name, "")).strip():
                violations.append(
                    ConstraintViolationDTO(
                        task_index=idx,
                        field=field_name,
                        rule_code=f"MISSING_TASK_{field_name.upper()}",
                        expected_bound="Non-empty measurable text",
                        actual_value="Invalid or missing",
                        suggested_fix=(
                            f"Khắc phục MISSING_TASK_{field_name.upper()}: Non-empty measurable text."
                        ),
                    )
                )

    if not matching_tasks:
        violations.append(
            ConstraintViolationDTO(
                task_index=None,
                field="milestone_id",
                rule_code="MILESTONE_WITHOUT_TASKS",
                expected_bound=target_mid_str,
                actual_value="0 tasks",
                suggested_fix=f"Khắc phục MILESTONE_WITHOUT_TASKS: {target_mid_str}.",
            )
        )
        return violations

    if batch.outcome_ids:
        covered_outcomes = {
            str(oid).strip()
            for _, task in matching_tasks
            for oid in (task.get("covered_outcome_ids") or ())
            if str(oid).strip()
        }
        missing_outcomes = sorted(set(batch.outcome_ids) - covered_outcomes)
        if missing_outcomes:
            expected_str = ",".join(missing_outcomes)
            violations.append(
                ConstraintViolationDTO(
                    task_index=None,
                    field="covered_outcome_ids",
                    rule_code="MILESTONE_OUTCOMES_NOT_COVERED",
                    expected_bound=expected_str,
                    actual_value="Invalid or missing",
                    suggested_fix=f"Khắc phục MILESTONE_OUTCOMES_NOT_COVERED: {expected_str}.",
                )
            )

    batch_task_effort = sum(
        max(0, int(task.get("estimated_minutes", 0) or 0)) for _, task in matching_tasks
    )
    if batch.effort_minutes > 0 and (
        batch_task_effort < batch.effort_minutes * 0.25
        or batch_task_effort > batch.effort_minutes * 2.0
    ):
        expected_effort = f"25%..200% of batch effort ({batch.effort_minutes} minutes)"
        violations.append(
            ConstraintViolationDTO(
                task_index=None,
                field="estimated_minutes",
                rule_code="MILESTONE_TASK_EFFORT_MISMATCH",
                expected_bound=expected_effort,
                actual_value=f"{batch_task_effort} minutes",
                suggested_fix=f"Khắc phục MILESTONE_TASK_EFFORT_MISMATCH: {expected_effort}.",
            )
        )

    for norm_title, count in normalized_titles.items():
        if count > 1:
            violations.append(
                ConstraintViolationDTO(
                    task_index=None,
                    field="title",
                    rule_code="DUPLICATE_TASK",
                    expected_bound=norm_title,
                    actual_value=f"Duplicated {count} times in batch #{batch.batch_index}",
                    suggested_fix=f"Khắc phục DUPLICATE_TASK: {norm_title}.",
                )
            )

    return violations


@dataclass(frozen=True, slots=True)
class _MergedBatchState:
    merged_tasks: list[dict[str, Any]]
    merged_deps: list[dict[str, Any]]
    canonical_batch_tasks: list[dict[str, Any]]
    canonical_batch_deps: list[dict[str, Any]]


@dataclass(frozen=True, slots=True)
class _BatchResult:
    tasks: Sequence[dict[str, Any]]
    dependencies: Sequence[dict[str, Any]]
    advisories: Sequence[str]
    prompt_tokens: int = 0
    completion_tokens: int = 0
    thinking_tokens: int = 0
    attempts_used: int = 0
    retry_history: Sequence[dict[str, Any]] = ()
    from_checkpoint: bool = False


def _merge_batch_results(
    results: Sequence[_BatchResult],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Merge independently generated batches in outcome order and chain them.

    Batches cannot reference each other's tasks because they run in parallel, so each batch's
    sink tasks become prerequisites of the next batch's source tasks.
    """
    tasks: list[dict[str, Any]] = []
    deps: list[dict[str, Any]] = []
    previous_sinks: list[dict[str, Any]] = []
    for batch_index, result in enumerate(results, start=1):
        state = _merge_batch_into_milestone(
            prior_tasks=tasks,
            prior_deps=deps,
            batch_tasks=result.tasks,
            batch_deps=result.dependencies,
            batch_index=batch_index,
        )
        tasks, deps = state.merged_tasks, state.merged_deps
        if not state.canonical_batch_tasks:
            continue
        batch_ids = {str(t["task_id"]) for t in state.canonical_batch_tasks}
        inner_edges = [
            (str(d["predecessor_id"]), str(d["successor_id"]))
            for d in state.canonical_batch_deps
            if str(d["predecessor_id"]) in batch_ids and str(d["successor_id"]) in batch_ids
        ]
        existing_edges = {(str(d["predecessor_id"]), str(d["successor_id"])) for d in deps}
        for source in _select_milestone_sources(state.canonical_batch_tasks, inner_edges):
            for sink in previous_sinks:
                edge = (str(sink["task_id"]), str(source["task_id"]))
                if edge not in existing_edges:
                    deps.append(
                        {
                            "predecessor_id": edge[0],
                            "successor_id": edge[1],
                            "is_mandatory": True,
                        }
                    )
        previous_sinks = _select_milestone_sinks(state.canonical_batch_tasks, inner_edges)
    return tasks, deps


def _merge_batch_into_milestone(
    *,
    prior_tasks: Sequence[dict[str, Any]],
    prior_deps: Sequence[dict[str, Any]],
    batch_tasks: Sequence[dict[str, Any]],
    batch_deps: Sequence[dict[str, Any]],
    batch_index: int,
) -> _MergedBatchState:
    """Merge one batch's tasks and dependencies onto prior batches of the same milestone.

    Preserves sequential task order, guarantees unique ``task_id`` and ``title`` across
    batches, and resolves both intra-batch and cross-batch prerequisites cleanly.
    """
    merged_tasks: list[dict[str, Any]] = [dict(t) for t in prior_tasks]
    merged_deps: list[dict[str, Any]] = [dict(d) for d in prior_deps]
    seen_dep_edges: set[tuple[str, str]] = {
        (str(d.get("predecessor_id", "")).strip(), str(d.get("successor_id", "")).strip())
        for d in merged_deps
        if str(d.get("predecessor_id", "")).strip() and str(d.get("successor_id", "")).strip()
    }

    prior_ids: set[str] = set()
    used_ids: set[str] = set()
    seen_title_to_idx: dict[str, int] = {}
    prior_title_to_tid: dict[str, str] = {}

    for idx, t in enumerate(merged_tasks):
        tid = str(t.get("task_id") or t.get("id") or f"T{idx + 1}").strip()
        t["task_id"] = tid
        prior_ids.add(tid)
        used_ids.add(tid)
        norm_title = _normalize_task_title_key(str(t.get("title", "")))
        if norm_title and norm_title not in seen_title_to_idx:
            seen_title_to_idx[norm_title] = idx
            prior_title_to_tid[norm_title] = tid

    next_tid_num = len(merged_tasks) + 1

    def _allocate_task_id(raw_tid: str) -> str:
        nonlocal next_tid_num
        if raw_tid and raw_tid not in used_ids:
            used_ids.add(raw_tid)
            return raw_tid
        while f"T{next_tid_num}" in used_ids:
            next_tid_num += 1
        allocated = f"T{next_tid_num}"
        next_tid_num += 1
        used_ids.add(allocated)
        return allocated

    batch_local_to_merged: dict[str, str] = {}
    canonical_batch_tasks: list[dict[str, Any]] = []
    canonical_batch_deps: list[dict[str, Any]] = []

    for local_idx, raw_task in enumerate(batch_tasks):
        t_copy = dict(raw_task)
        raw_tid = str(
            t_copy.get("task_id") or t_copy.get("id") or f"b{batch_index}_t{local_idx + 1}"
        ).strip()
        raw_title = str(t_copy.get("title") or "").strip()
        norm_title = _normalize_task_title_key(raw_title)

        if norm_title and norm_title in seen_title_to_idx:
            existing_idx = seen_title_to_idx[norm_title]
            existing_task = merged_tasks[existing_idx]
            existing_outcomes = {
                str(o).strip()
                for o in (existing_task.get("covered_outcome_ids") or ())
                if str(o).strip()
            }
            new_outcomes = {
                str(o).strip() for o in (t_copy.get("covered_outcome_ids") or ()) if str(o).strip()
            }
            if not new_outcomes or new_outcomes.issubset(existing_outcomes):
                existing_concepts = list(existing_task.get("concept_ids") or ())
                existing_concepts_lc = {str(c).strip().lower() for c in existing_concepts}
                for concept in t_copy.get("concept_ids") or ():
                    c_str = str(concept).strip()
                    if c_str and c_str.lower() not in existing_concepts_lc:
                        existing_concepts.append(c_str)
                        existing_concepts_lc.add(c_str.lower())
                if existing_concepts:
                    existing_task["concept_ids"] = existing_concepts
                batch_local_to_merged[raw_tid] = str(existing_task["task_id"])
                continue

            label = "Phần" if is_vietnamese_content(raw_title) else "Part"
            disambiguated_title = f"{raw_title} ({label} {batch_index})"
            disambiguated_norm = _normalize_task_title_key(disambiguated_title)
            suffix_counter = 2
            while disambiguated_norm in seen_title_to_idx:
                disambiguated_title = f"{raw_title} ({label} {batch_index}.{suffix_counter})"
                disambiguated_norm = _normalize_task_title_key(disambiguated_title)
                suffix_counter += 1
            t_copy["title"] = disambiguated_title
            norm_title = disambiguated_norm

        assigned_tid = _allocate_task_id(raw_tid)
        t_copy["task_id"] = assigned_tid
        batch_local_to_merged[raw_tid] = assigned_tid
        batch_local_to_merged.setdefault(f"task_{local_idx}", assigned_tid)
        if norm_title:
            seen_title_to_idx[norm_title] = len(merged_tasks)
        merged_tasks.append(t_copy)
        canonical_batch_tasks.append(t_copy)

    def _resolve_pred_ref(raw_ref: str) -> str | None:
        clean = str(raw_ref or "").strip()
        if not clean:
            return None
        if clean in batch_local_to_merged:
            return batch_local_to_merged[clean]
        if clean in prior_ids:
            return clean
        norm_ref = _normalize_task_title_key(clean)
        if norm_ref and norm_ref in prior_title_to_tid:
            return prior_title_to_tid[norm_ref]
        return None

    def _resolve_succ_ref(raw_ref: str) -> str | None:
        clean = str(raw_ref or "").strip()
        if not clean:
            return None
        if clean in batch_local_to_merged:
            return batch_local_to_merged[clean]
        if clean in prior_ids:
            return clean
        return None

    def _record_edge(pred_id: str | None, succ_id: str | None, *, is_mandatory: bool) -> None:
        if not pred_id or not succ_id or pred_id == succ_id:
            return
        if pred_id not in used_ids or succ_id not in used_ids:
            return
        if succ_id in prior_ids and pred_id not in prior_ids:
            return  # A later batch must never block an earlier one (would create a cycle).
        edge = (pred_id, succ_id)
        if edge in seen_dep_edges:
            return
        seen_dep_edges.add(edge)
        dep_obj = {
            "predecessor_id": pred_id,
            "successor_id": succ_id,
            "is_mandatory": bool(is_mandatory),
        }
        merged_deps.append(dep_obj)
        canonical_batch_deps.append(dep_obj)

    for dep in batch_deps:
        if not isinstance(dep, dict):
            continue
        pred_id = _resolve_pred_ref(str(dep.get("predecessor_id", "")))
        succ_id = _resolve_succ_ref(str(dep.get("successor_id", "")))
        _record_edge(pred_id, succ_id, is_mandatory=bool(dep.get("is_mandatory", True)))

    for t_copy in canonical_batch_tasks:
        succ_id = str(t_copy["task_id"])
        raw_prereq_sources: list[Any] = []
        has_prereq_field = False
        for key in ("prerequisite_ids", "prerequisite_task_ids", "depends_on"):
            raw_val = t_copy.get(key)
            if isinstance(raw_val, list):
                has_prereq_field = True
                raw_prereq_sources.extend(raw_val)
        if has_prereq_field:
            resolved_prereqs: list[str] = []
            for p_ref in raw_prereq_sources:
                pred_id = _resolve_pred_ref(str(p_ref))
                if pred_id is None or pred_id == succ_id:
                    continue
                if pred_id not in resolved_prereqs:
                    resolved_prereqs.append(pred_id)
                _record_edge(pred_id, succ_id, is_mandatory=True)
            t_copy["prerequisite_ids"] = resolved_prereqs
            if "prerequisite_task_ids" in t_copy:
                t_copy["prerequisite_task_ids"] = list(resolved_prereqs)

    return _MergedBatchState(
        merged_tasks=merged_tasks,
        merged_deps=merged_deps,
        canonical_batch_tasks=canonical_batch_tasks,
        canonical_batch_deps=canonical_batch_deps,
    )


def _timed_practice_window(milestones: Sequence[Milestone], usual_window: int) -> int | None:
    """Only adjust the 90-minute default when ordinary sessions cannot hold a timed test."""
    if not 30 < usual_window < 90:
        return None
    for m in milestones:
        text = " ".join(
            (m.title, m.description or "", m.completion_criteria or "", *m.learning_outcomes)
        )
        if NonSplittableTaskClassifier.is_non_splittable({"title": text}):
            return usual_window
    return None


def _scoped_response_schema() -> dict[str, Any]:
    """The caller already knows the approved parent of every task in this request."""
    schema = TaskProposalLLMOutput.model_json_schema()
    item = schema["$defs"]["TaskItemLLMOutput"]
    del item["properties"]["milestone_id"]
    item["required"].remove("milestone_id")
    return schema


def _bind_scoped_tasks(payload: dict[str, Any], milestone_id: UUID) -> dict[str, Any]:
    tasks = payload.get("tasks")
    if not isinstance(tasks, list):
        return payload
    # Preserve any explicit IDs so mismatches still reach the existing validators.
    return {
        **payload,
        "tasks": [
            {"milestone_id": str(milestone_id), **task} if isinstance(task, dict) else task
            for task in tasks
        ],
    }


class MilestoneScopedTaskDecomposer:
    """Milestone-scoped parallel Task Decomposer with server prefetch & global DAG reconciliation."""

    def __init__(
        self,
        *,
        llm_provider: LLMProviderPort,
        knowledge_base: KnowledgeBasePort | None = None,
        knowledge_source_repo: KnowledgeSourceRepositoryPort | None = None,
        enable_tier3_judge: bool = False,
        tier3_timeout_seconds: float | None = None,
        workflow_repo: WorkflowRepositoryPort | None = None,
        user_id: UUID | None = None,
        goal_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        max_concurrency: int = 6,
        checkpoint_store: MilestoneCheckpointStorePort | None = None,
        quota: Any = None,
        reservation_id: UUID | None = None,
        url_verify_timeout_seconds: float = _DEFAULT_PREFETCH_URL_VERIFY_TIMEOUT_SECONDS,
        grounded_resource_discovery: GroundedResourceDiscoveryPort | None = None,
        grounded_min_tier1_count: int | None = None,
    ) -> None:
        self._llm = llm_provider
        self._kb = knowledge_base
        self._knowledge_source_repo = knowledge_source_repo
        self._enable_tier3_judge = enable_tier3_judge
        self._tier3_timeout_seconds = tier3_timeout_seconds
        self._workflow_repo = workflow_repo
        self._user_id = user_id
        self._goal_id = goal_id
        self._roadmap_id = roadmap_id
        self._max_concurrency = max(1, int(max_concurrency))
        self._checkpoint_store = (
            checkpoint_store if checkpoint_store is not None else InMemoryMilestoneCheckpointStore()
        )
        self._quota = quota
        self._reservation_id = reservation_id
        self._url_verify_timeout_seconds = max(0.05, float(url_verify_timeout_seconds))
        self._grounded_resource_discovery = grounded_resource_discovery
        self._grounded_min_tier1_count = (
            max(1, int(grounded_min_tier1_count)) if grounded_min_tier1_count is not None else None
        )
        self._wf_lock = asyncio.Lock()

    async def _prefetch_resources_for_milestones(
        self,
        milestones: Sequence[Milestone],
        *,
        indexed_sources: Sequence[KnowledgeSource] = (),
        goal_title: str = "",
        budget_seconds: float | None = None,
        skipped_checkpoint_hits: int = 0,
        clock_now_fn: Callable[[], float] | None = None,
    ) -> dict[UUID, list[LearningResource]]:
        settings = get_settings()
        now_fn = clock_now_fn or _default_monotonic_now
        t_prefetch_start = now_fn()
        effective_budget_s = (
            max(0.0, float(budget_seconds))
            if budget_seconds is not None
            else max(0.0, float(getattr(settings, "ai_prefetch_budget_seconds", 5.0)))
        )
        prefetch_deadline = t_prefetch_start + effective_budget_s

        def _remaining_prefetch() -> float:
            return max(0.0, prefetch_deadline - now_fn())

        results_by_mid: dict[UUID, list[LearningResource]] = {m.id: [] for m in milestones}
        results_by_seq: dict[int, list[dict[str, Any]]] = {m.sequence_order: [] for m in milestones}

        if not milestones:
            logger.info(
                "milestone_prefetch_completed",
                extra={
                    "prefetch_budget_s": round(effective_budget_s, 3),
                    "prefetch_elapsed_ms": 0,
                    "pending_milestones": 0,
                    "skipped_checkpoint_hits": skipped_checkpoint_hits,
                    "cache_hits": 0,
                    "cache_misses": 0,
                    "tier1_ms": 0,
                    "tier2_dispatched": 0,
                    "tier2_skipped_budget": 0,
                    "tier2_ms": 0,
                    "url_probes": 0,
                    "budget_exhausted": False,
                },
            )
            return {}

        learner_resources: list[LearningResource] = []
        for src in indexed_sources:
            lr = knowledge_source_to_learning_resource(src)
            if lr is not None:
                learner_resources.append(lr)

        if self._kb is None and not learner_resources and self._grounded_resource_discovery is None:
            elapsed_ms = int(round(max(0.0, now_fn() - t_prefetch_start) * 1000.0))
            logger.info(
                "milestone_prefetch_completed",
                extra={
                    "prefetch_budget_s": round(effective_budget_s, 3),
                    "prefetch_elapsed_ms": elapsed_ms,
                    "pending_milestones": len(milestones),
                    "skipped_checkpoint_hits": skipped_checkpoint_hits,
                    "cache_hits": 0,
                    "cache_misses": 0,
                    "tier1_ms": elapsed_ms,
                    "tier2_dispatched": 0,
                    "tier2_skipped_budget": 0,
                    "tier2_ms": 0,
                    "url_probes": 0,
                    "budget_exhausted": False,
                },
            )
            return results_by_mid

        min_tier1_count = (
            self._grounded_min_tier1_count
            if self._grounded_min_tier1_count is not None
            else max(1, int(getattr(settings, "ai_grounded_resource_min_tier1_count", 3)))
        )
        max_calls_per_job = max(
            1,
            int(getattr(settings, "ai_grounded_resource_max_calls_per_job", 3)),
        )
        tier2_max_concurrency = max(
            1,
            int(
                getattr(
                    settings,
                    "ai_grounded_resource_max_concurrency",
                    _GROUNDED_DISCOVERY_MAX_CONCURRENCY,
                )
            ),
        )
        per_query_timeout_cap = max(
            0.05,
            float(
                getattr(
                    settings,
                    "ai_grounded_resource_per_query_timeout_seconds",
                    getattr(settings, "ai_grounded_resource_timeout_seconds", 3.5),
                )
            ),
        )
        min_remaining_to_dispatch = max(
            0.0,
            float(getattr(settings, "ai_grounded_min_remaining_to_dispatch_seconds", 2.0)),
        )

        kb = self._kb
        grounded_port = self._grounded_resource_discovery
        sem = asyncio.Semaphore(self._max_concurrency)

        def _merge_unique(
            *groups: Sequence[LearningResource],
            cap: int = _PREFETCH_MILESTONE_RESOURCE_CAP,
        ) -> list[LearningResource]:
            deduped: list[LearningResource] = []
            seen_ids: set[str] = set()
            seen_urls: set[str] = set()
            for group in groups:
                for item in group:
                    if not item.resource_id or item.resource_id in seen_ids:
                        continue
                    canon_url = canonicalize_resource_url(item.url) if item.url else ""
                    if canon_url and canon_url in seen_urls:
                        continue
                    seen_ids.add(item.resource_id)
                    if canon_url:
                        seen_urls.add(canon_url)
                    deduped.append(item)
                    if len(deduped) >= cap:
                        return deduped
            return deduped

        def _record_milestone_resources(
            milestone: Milestone,
            merged: list[LearningResource],
        ) -> None:
            results_by_mid[milestone.id] = merged
            results_by_seq[milestone.sequence_order] = [item.to_dict() for item in merged]

        # ------------------------------------------------------------------
        # Phase 2A: Fast Local / Tier 1 (Learner KnowledgeSources + KB + Curated Catalog)
        # ------------------------------------------------------------------
        t_tier1_start = now_fn()
        url_probes = 0
        budget_exhausted = False

        ranked_learner_by_mid: dict[UUID, list[LearningResource]] = {}
        query_by_mid: dict[UUID, str] = {}
        unverified_by_mid: dict[UUID, tuple[str, ...]] = {}
        target_domains_by_mid: dict[UUID, set[str]] = {}
        inferred_domain_by_mid: dict[UUID, str | None] = {}
        for milestone in milestones:
            unverified = tuple(getattr(milestone, "unverified_concepts", ()) or ())
            unverified_by_mid[milestone.id] = unverified
            query_by_mid[milestone.id] = " ".join(
                part
                for part in (milestone.title, *milestone.learning_outcomes)
                if isinstance(part, str) and part.strip()
            ).strip()[:200]

            m_domain_text = " ".join(
                [
                    milestone.title or "",
                    *(str(o) for o in (milestone.learning_outcomes or ())),
                    *milestone.required_concepts,
                    *unverified,
                ]
            )
            m_domains = infer_domain_context(m_domain_text)
            g_domains = infer_domain_context(goal_title) if goal_title else set()
            combined_domains = m_domains or g_domains
            target_domains_by_mid[milestone.id] = m_domains | g_domains
            inferred_domain_by_mid[milestone.id] = (
                next(iter(combined_domains)) if len(combined_domains) == 1 else None
            )

            m_terms = set(
                tokenize_meaningful_terms(
                    " ".join(
                        [
                            milestone.title or "",
                            *(str(o) for o in (milestone.learning_outcomes or ())),
                            *milestone.required_concepts,
                            *unverified,
                        ]
                    )
                )
            )
            ranked_learner = sorted(
                learner_resources,
                key=lambda lr: (
                    -len(m_terms & set(tokenize_meaningful_terms(f"{lr.title} {lr.description}"))),
                    lr.title,
                ),
            )
            ranked_learner_by_mid[milestone.id] = ranked_learner
            if ranked_learner:
                _record_milestone_resources(
                    milestone,
                    _merge_unique(ranked_learner, cap=_PREFETCH_MILESTONE_RESOURCE_CAP),
                )

        # Priority 2A: Internal Knowledge Base
        kb_by_mid: dict[UUID, list[LearningResource]] = {m.id: [] for m in milestones}
        kb_supports_domain = False
        if kb is not None:
            try:
                kb_params = inspect.signature(kb.get_learning_resources_and_guidance).parameters
                kb_supports_domain = "domain" in kb_params or any(
                    p.kind == inspect.Parameter.VAR_KEYWORD for p in kb_params.values()
                )
            except (TypeError, ValueError):
                kb_supports_domain = False

        def _filter_relevant_kb_hits(
            raw_items: Sequence[LearningResource],
            *,
            milestone: Milestone,
        ) -> list[LearningResource]:
            if not raw_items:
                return []
            target_domains = target_domains_by_mid.get(milestone.id, set())
            m_cids = {c.strip().lower() for c in milestone.required_concepts if c and c.strip()}
            m_terms = set(
                tokenize_meaningful_terms(
                    " ".join(
                        [
                            goal_title,
                            milestone.title or "",
                            *(str(o) for o in (milestone.learning_outcomes or ())),
                            *milestone.required_concepts,
                            *unverified_by_mid[milestone.id],
                        ]
                    )
                )
            )
            kept: list[LearningResource] = []
            for item in raw_items:
                r_cid = (item.concept_id or "").strip().lower()
                if r_cid and r_cid in m_cids:
                    kept.append(item)
                    continue
                r_dom = (item.domain or "").strip().lower()
                if r_dom == "learner-material" or (item.resource_id or "").startswith("src-"):
                    kept.append(item)
                    continue
                is_grounded = (item.resource_id or "").startswith("grounded_")
                r_domains = resolve_resource_domains(
                    domain=r_dom,
                    title=item.title,
                    concept_id=r_cid,
                    url=item.url,
                )
                if r_domains:
                    if is_grounded and r_dom not in KNOWN_CATALOG_DOMAINS:
                        if target_domains and not domains_compatible(target_domains, r_domains):
                            continue
                    elif not domains_compatible(target_domains, r_domains):
                        continue
                    title_meta_terms = set(
                        tokenize_meaningful_terms(f"{item.title} {r_dom} {r_cid}")
                    )
                    if not (m_terms & title_meta_terms) and not (target_domains & r_domains):
                        continue
                kept.append(item)
            return kept

        async def _fetch_kb_for_milestone(milestone: Milestone) -> None:
            if kb is None:
                return
            kb_query = " ".join(
                part
                for part in (goal_title, milestone.title, *milestone.learning_outcomes)
                if isinstance(part, str) and part.strip()
            ).strip()[:260]
            inferred_domain = inferred_domain_by_mid[milestone.id]
            kb_kwargs: dict[str, Any] = {
                "query": kb_query or None,
                "concept_ids": list(milestone.required_concepts),
                "limit": 8,
            }
            if kb_supports_domain and inferred_domain is not None:
                kb_kwargs["domain"] = inferred_domain
            async with sem:
                try:
                    raw = await kb.get_learning_resources_and_guidance(**kb_kwargs)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.warning(
                        "milestone_resource_prefetch_failed",
                        extra={
                            "milestone_id": str(milestone.id),
                            "error_type": type(exc).__name__,
                        },
                    )
                    raw = []
            filtered_kb = _filter_relevant_kb_hits(raw, milestone=milestone)
            kb_by_mid[milestone.id] = filtered_kb
            _record_milestone_resources(
                milestone,
                _merge_unique(
                    ranked_learner_by_mid[milestone.id],
                    filtered_kb,
                    cap=_PREFETCH_MILESTONE_RESOURCE_CAP,
                ),
            )

        if kb is not None:
            await asyncio.gather(*(_fetch_kb_for_milestone(m) for m in milestones))

        # Priority 2B: Expanded Tier 1 Curated Official Catalog (bounded by remaining prefetch budget)
        curated_candidates_by_mid: dict[UUID, list[LearningResource]] = {}
        unique_probe_urls: dict[str, list[tuple[Milestone, LearningResource]]] = {}
        for milestone in milestones:
            raw_kb = kb_by_mid[milestone.id]
            unverified = unverified_by_mid[milestone.id]
            should_query_curated = (kb is not None and (not raw_kb or bool(unverified))) or (
                grounded_port is not None and (len(raw_kb) < min_tier1_count or bool(unverified))
            )
            if not should_query_curated:
                continue
            curated_query = query_by_mid[milestone.id]
            if not curated_query and goal_title:
                curated_query = goal_title[:200]
            candidates = discover_curated_official_resources(
                query=curated_query,
                concept_ids=list(milestone.required_concepts),
                unverified_concepts=unverified,
                target_domains=target_domains_by_mid[milestone.id],
                limit=8,
            )
            if (
                not candidates
                and grounded_port is None
                and goal_title
                and curated_query != goal_title[:200]
            ):
                candidates = discover_curated_official_resources(
                    query=goal_title[:200],
                    concept_ids=list(milestone.required_concepts),
                    unverified_concepts=unverified,
                    target_domains=target_domains_by_mid[milestone.id],
                    limit=8,
                )
            if candidates:
                curated_candidates_by_mid[milestone.id] = candidates
                for cand in candidates:
                    unique_probe_urls.setdefault(cand.url, []).append((milestone, cand))

        if unique_probe_urls:
            rem_for_probes = _remaining_prefetch()
            if rem_for_probes <= 0.0:
                budget_exhausted = True
            else:
                probe_timeout_each = min(self._url_verify_timeout_seconds, rem_for_probes)

                async def _probe_url(url: str) -> tuple[str, bool]:
                    try:
                        is_live = await asyncio.wait_for(
                            verify_official_url_live(url),
                            timeout=probe_timeout_each,
                        )
                        return url, bool(is_live)
                    except asyncio.CancelledError:
                        raise
                    except TimeoutError:
                        logger.warning(
                            "milestone_resource_url_verify_timeout",
                            extra={
                                "url": url,
                                "timeout_seconds": probe_timeout_each,
                            },
                        )
                        return url, False
                    except Exception as exc:
                        logger.warning(
                            "milestone_resource_url_verify_failed",
                            extra={
                                "url": url,
                                "error_type": type(exc).__name__,
                            },
                        )
                        return url, False

                probe_tasks: set[asyncio.Task[tuple[str, bool]]] = {
                    asyncio.create_task(_probe_url(url)) for url in unique_probe_urls
                }
                url_probes += len(probe_tasks)
                verified_urls: set[str] = set()
                try:
                    pending_probes = set(probe_tasks)
                    while pending_probes:
                        rem_wait = _remaining_prefetch()
                        if rem_wait <= 0.0:
                            budget_exhausted = True
                            break
                        done_probes, pending_probes = await asyncio.wait(
                            pending_probes,
                            timeout=rem_wait,
                            return_when=asyncio.FIRST_COMPLETED,
                        )
                        if not done_probes:
                            budget_exhausted = True
                            break
                        for task in done_probes:
                            try:
                                probed_url, is_live = task.result()
                            except asyncio.CancelledError:
                                continue
                            except Exception:
                                continue
                            if is_live:
                                verified_urls.add(probed_url)
                                for m_owner, cand_item in unique_probe_urls.get(probed_url, ()):
                                    _record_milestone_resources(
                                        m_owner,
                                        _merge_unique(
                                            results_by_mid[m_owner.id],
                                            [cand_item],
                                            cap=_PREFETCH_MILESTONE_RESOURCE_CAP,
                                        ),
                                    )
                    if pending_probes:
                        for task in pending_probes:
                            task.cancel()
                        await asyncio.gather(*pending_probes, return_exceptions=True)
                except asyncio.CancelledError:
                    for task in probe_tasks:
                        if not task.done():
                            task.cancel()
                    await asyncio.gather(*probe_tasks, return_exceptions=True)
                    raise

                # Preserve deterministic curated candidate ordering for each milestone
                milestone_by_id = {m.id: m for m in milestones}
                for milestone_id, candidates in curated_candidates_by_mid.items():
                    ordered_verified = [c for c in candidates if c.url in verified_urls]
                    milestone_obj = milestone_by_id.get(milestone_id)
                    if ordered_verified and milestone_obj is not None:
                        _record_milestone_resources(
                            milestone_obj,
                            _merge_unique(
                                ranked_learner_by_mid[milestone_id],
                                kb_by_mid[milestone_id],
                                ordered_verified,
                                cap=_PREFETCH_MILESTONE_RESOURCE_CAP,
                            ),
                        )

        tier1_ms = int(round(max(0.0, now_fn() - t_tier1_start) * 1000.0))

        # ------------------------------------------------------------------
        # Phase 2B: Tier 2 Grounded Search (Deficit-Priority, Capped, Budgeted, Incremental)
        # ------------------------------------------------------------------
        t_tier2_start = now_fn()
        tier2_dispatched = 0
        tier2_skipped_budget = 0
        cache_hits = 0
        cache_misses = 0

        def _is_specific(milestone: Milestone, item: LearningResource) -> bool:
            concept_id = (item.concept_id or "").strip().lower()
            if concept_id and concept_id in {
                c.strip().lower() for c in milestone.required_concepts
            }:
                return not is_landing_page(item.url)
            return item.url.startswith("http") and is_on_topic(
                item.title,
                item.url,
                milestone_title=milestone.title or "",
                concepts=[*milestone.required_concepts, *unverified_by_mid[milestone.id]],
            )

        def _specific_count(milestone: Milestone) -> int:
            """Public pages about the topic: front pages and the learner's own files do not count."""
            return sum(1 for item in results_by_mid[milestone.id] if _is_specific(milestone, item))

        deficit_milestones = [m for m in milestones if _specific_count(m) < min_tier1_count]

        if deficit_milestones and grounded_port is not None:
            deficit_milestones.sort(
                key=lambda m: (
                    _specific_count(m),
                    # The learner starts here, so the first milestones must not go without.
                    int(getattr(m, "sequence_order", 0) or 0),
                )
            )
            selected_candidates = deficit_milestones[:max_calls_per_job]

            discover_params: dict[str, inspect.Parameter]
            try:
                discover_params = dict(
                    inspect.signature(grounded_port.discover_for_milestone).parameters
                )
            except (TypeError, ValueError):
                discover_params = {}
            supports_timeout_kw = "timeout_seconds" in discover_params
            supports_telemetry_kw = "telemetry_callback" in discover_params

            # The name of a milestone rarely covers all it teaches, so spare calls look up the rest.
            topics_by_mid = {
                m.id: uncovered_topics(
                    m.learning_outcomes,
                    milestone_title=m.title or "",
                    concepts=[*m.required_concepts, *unverified_by_mid[m.id]],
                    limit=_EXTRA_TOPICS_PER_MILESTONE,
                )
                for m in selected_candidates
            }
            searches: list[tuple[Milestone, str | None]] = [(m, None) for m in selected_candidates]
            for nth in range(_EXTRA_TOPICS_PER_MILESTONE):
                searches.extend(
                    (m, topics_by_mid[m.id][nth])
                    for m in selected_candidates
                    if len(topics_by_mid[m.id]) > nth
                )
            searches = searches[:max_calls_per_job]
            catalog_by_mid = {m.id: list(results_by_mid[m.id]) for m in selected_candidates}
            found_by_mid: dict[UUID, list[list[LearningResource]]] = {
                m.id: [] for m in selected_candidates
            }

            async def _run_tier2_for_milestone(
                milestone: Milestone,
                topic: str | None,
                query_timeout: float,
            ) -> tuple[Milestone, list[LearningResource]]:
                nonlocal cache_hits, cache_misses, url_probes
                saw_telemetry = False
                milestone_cache_hit = False

                def _on_tier2_telemetry(meta: dict[str, Any]) -> None:
                    nonlocal saw_telemetry, milestone_cache_hit, url_probes
                    saw_telemetry = True
                    if meta.get("cache_hit"):
                        milestone_cache_hit = True
                    url_probes += int(meta.get("url_probe_count") or 0)

                unverified = unverified_by_mid[milestone.id]
                concepts = [
                    *(str(c).strip() for c in milestone.required_concepts if str(c).strip()),
                    *(str(u).strip() for u in unverified if str(u).strip()),
                ]
                call_kwargs: dict[str, Any] = {
                    "goal_title": goal_title,
                    "milestone_title": milestone.title or "",
                    "concepts": concepts,
                    "limit": _PREFETCH_MILESTONE_RESOURCE_CAP,
                }
                if topic is not None:
                    call_kwargs |= {
                        "goal_title": milestone.title or goal_title,
                        "milestone_title": topic,
                        "concepts": [],
                    }
                if supports_timeout_kw:
                    call_kwargs["timeout_seconds"] = query_timeout
                if supports_telemetry_kw:
                    call_kwargs["telemetry_callback"] = _on_tier2_telemetry

                try:
                    if supports_timeout_kw:
                        grounded = await grounded_port.discover_for_milestone(**call_kwargs)
                    else:
                        grounded = await asyncio.wait_for(
                            grounded_port.discover_for_milestone(**call_kwargs),
                            timeout=query_timeout,
                        )
                    return milestone, list(grounded)
                except asyncio.CancelledError:
                    raise
                except TimeoutError:
                    logger.warning(
                        "milestone_grounded_resource_timeout",
                        extra={
                            "milestone_id": str(milestone.id),
                            "timeout_seconds": round(query_timeout, 3),
                        },
                    )
                    return milestone, []
                except Exception as exc:
                    logger.warning(
                        "milestone_grounded_resource_failed",
                        extra={
                            "milestone_id": str(milestone.id),
                            "error_type": type(exc).__name__,
                        },
                    )
                    return milestone, []
                finally:
                    if saw_telemetry:
                        if milestone_cache_hit:
                            cache_hits += 1
                        else:
                            cache_misses += 1

            pending_queue = list(searches)
            in_flight: dict[asyncio.Task[tuple[Milestone, list[LearningResource]]], Milestone] = {}
            try:
                while pending_queue or in_flight:
                    while pending_queue and len(in_flight) < tier2_max_concurrency:
                        rem_before_dispatch = _remaining_prefetch()
                        if rem_before_dispatch < min_remaining_to_dispatch:
                            budget_exhausted = True
                            tier2_skipped_budget += len(pending_queue)
                            pending_queue.clear()
                            break
                        next_milestone, next_topic = pending_queue.pop(0)
                        if next_topic is not None:
                            # A bonus lookup must not keep the learner waiting for the whole budget.
                            rem_before_dispatch -= effective_budget_s * _EXTRA_TOPIC_RESERVE
                            if rem_before_dispatch < min_remaining_to_dispatch:
                                pending_queue.clear()
                                break
                        query_timeout = min(per_query_timeout_cap, rem_before_dispatch)
                        tier2_task = asyncio.create_task(
                            _run_tier2_for_milestone(next_milestone, next_topic, query_timeout)
                        )
                        in_flight[tier2_task] = next_milestone
                        tier2_dispatched += 1

                    if not in_flight:
                        break

                    rem_wait = _remaining_prefetch()
                    if rem_wait <= 0.0:
                        budget_exhausted = True
                        tier2_skipped_budget += len(pending_queue)
                        pending_queue.clear()
                        break

                    done_tasks, _ = await asyncio.wait(
                        in_flight.keys(),
                        timeout=rem_wait,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if not done_tasks:
                        budget_exhausted = True
                        tier2_skipped_budget += len(pending_queue)
                        pending_queue.clear()
                        break

                    for done_task in done_tasks:
                        owner_m = in_flight.pop(done_task)
                        try:
                            _, grounded_items = done_task.result()
                        except asyncio.CancelledError:
                            continue
                        except Exception:
                            grounded_items = []
                        if grounded_items:
                            current = catalog_by_mid[owner_m.id]
                            found_by_mid[owner_m.id].append(grounded_items)
                            # Only the head of this list reaches the prompt: generic entries last.
                            leading = [
                                r
                                for r in current
                                if not r.url.startswith("http") or _is_specific(owner_m, r)
                            ]
                            known = {canonicalize_resource_url(r.url) for r in current}
                            fresh = [
                                r
                                for rank in zip_longest(*found_by_mid[owner_m.id])
                                for r in rank
                                if r is not None and canonicalize_resource_url(r.url) not in known
                            ]
                            _record_milestone_resources(
                                owner_m,
                                _merge_unique(
                                    leading,
                                    fresh[
                                        : max(0, _PREFETCH_MILESTONE_RESOURCE_CAP - len(current))
                                    ],
                                    current,
                                    cap=_PREFETCH_MILESTONE_RESOURCE_CAP,
                                ),
                            )
            finally:
                if in_flight:
                    remaining_tasks = list(in_flight.keys())
                    for pending_t in remaining_tasks:
                        if not pending_t.done():
                            pending_t.cancel()
                    await asyncio.gather(*remaining_tasks, return_exceptions=True)
                    in_flight.clear()

        # Once search has found enough pages on the topic, front pages and catalog entries about
        # another subject only take up a slot. The learner's own material always stays.
        for milestone in milestones if grounded_port is not None else ():
            own_ids = {item.resource_id for item in ranked_learner_by_mid[milestone.id]}
            catalog_ids = {item.resource_id for item in kb_by_mid[milestone.id]}
            kept = [
                item
                for item in results_by_mid[milestone.id]
                if item.resource_id in own_ids
                or not item.url.startswith("http")
                or _is_specific(milestone, item)
                or (item.resource_id not in catalog_ids and not is_landing_page(item.url))
            ]
            if sum(1 for item in kept if item.url.startswith("http")) >= min_tier1_count:
                _record_milestone_resources(milestone, kept)

        tier2_ms = int(round(max(0.0, now_fn() - t_tier2_start) * 1000.0))
        prefetch_elapsed_ms = int(round(max(0.0, now_fn() - t_prefetch_start) * 1000.0))
        logger.info(
            "milestone_prefetch_completed",
            extra={
                "prefetch_budget_s": round(effective_budget_s, 3),
                "prefetch_elapsed_ms": prefetch_elapsed_ms,
                "pending_milestones": len(milestones),
                "skipped_checkpoint_hits": skipped_checkpoint_hits,
                "cache_hits": cache_hits,
                "cache_misses": cache_misses,
                "tier1_ms": tier1_ms,
                "tier2_dispatched": tier2_dispatched,
                "tier2_skipped_budget": tier2_skipped_budget,
                "tier2_ms": tier2_ms,
                "url_probes": url_probes,
                "budget_exhausted": budget_exhausted,
            },
        )
        return results_by_mid

    @staticmethod
    def _build_milestone_prompt(
        *,
        milestone: Milestone,
        all_milestones: Sequence[Milestone],
        goal: Goal | None,
        roadmap: Roadmap,
        availability: AvailabilityConfigurationDTO,
        learner_profile: Any,
        existing_tasks: Sequence[object],
        prefetched_resources: Sequence[LearningResource],
        harness_suffix: str,
        start_date: date,
        reference_date: date,
        batch: MilestoneOutcomeBatch | None = None,
        sibling_batches: Sequence[MilestoneOutcomeBatch] = (),
        previous_batch_tasks: Sequence[dict[str, Any]] = (),
        practice_window: int | None = None,
        prompt_resource_cap: int | None = None,
    ) -> str:
        target_date_str = roadmap.target_date.isoformat() if roadmap.target_date else "N/A"
        header_markers = (
            "GENERATE_PROPOSAL_TASKS\n"
            f"Start Date: {start_date.isoformat()}\n"
            f"Target Date: {target_date_str}\n"
            f"Availability Mode: {availability.mode}\n"
            f"MILESTONE_IDS: [{milestone.id}]"
        )

        sibling_outline = [
            {
                "sequence_order": sib.sequence_order,
                "title": sanitize_untrusted_text(sib.title),
                "learning_outcomes": [
                    sanitize_untrusted_text(out) for out in sib.learning_outcomes
                ],
            }
            for sib in sorted(all_milestones, key=lambda item: item.sequence_order)
            if sib.id != milestone.id
        ]
        sibling_block = (
            "[SIBLING_MILESTONES_OUTLINE]\n"
            "Chỉ phân rã milestone mục tiêu; tránh lặp lại chủ đề của các cột mốc anh em:\n"
            + json.dumps(sibling_outline, ensure_ascii=False)
        )

        milestone_effort = max(30, int(getattr(milestone, "estimated_effort_minutes", 60) or 60))
        raw_opt = getattr(learner_profile, "opt_session_minutes", 60)
        opt_session_minutes = min(120, max(30, int(raw_opt if raw_opt is not None else 60)))
        is_multi_batch = batch is not None and batch.batch_total > 1
        if is_multi_batch and batch is not None:
            rec_per_task = min(
                120,
                max(30, int(round(batch.effort_minutes / max(1, batch.max_tasks) / 15.0)) * 15),
            )
            scoped_budget: dict[str, Any] = {
                "milestone_sequence_order": milestone.sequence_order,
                "batch_index": batch.batch_index,
                "batch_total": batch.batch_total,
                "batch_effort_minutes": batch.effort_minutes,
                "total_milestone_effort_minutes": milestone_effort,
                "target_outcome_ids": list(batch.outcome_ids),
                "recommended_minutes_per_task": rec_per_task,
                "hard_task_duration_bounds_minutes": {"min": 30, "max": 120},
                "recommended_task_count_range": {
                    "min_tasks": batch.min_tasks,
                    "max_tasks": batch.max_tasks,
                },
                "fits_milestone_effort": True,
            }
        else:
            min_m_tasks, max_m_tasks = _task_count_range(milestone_effort, opt_session_minutes)
            rec_per_task = min(
                120,
                max(30, int(round(milestone_effort / max(1, max_m_tasks) / 15.0)) * 15),
            )
            scoped_budget = {
                "milestone_sequence_order": milestone.sequence_order,
                "total_milestone_effort_minutes": milestone_effort,
                "recommended_minutes_per_task": rec_per_task,
                "hard_task_duration_bounds_minutes": {"min": 30, "max": 120},
                "recommended_task_count_range": {
                    "min_tasks": min_m_tasks,
                    "max_tasks": max_m_tasks,
                },
                "fits_milestone_effort": True,
            }

        if batch is None or batch.batch_total == 1:
            _fit_budget_to_session(scoped_budget, milestone_effort, opt_session_minutes)

        if practice_window is not None:
            effort = batch.effort_minutes if batch is not None else milestone_effort
            count = min(max(1, effort // 30), math.ceil(effort / practice_window))
            bounds = scoped_budget["recommended_task_count_range"]
            bounds["max_tasks"] = max(bounds["max_tasks"], count)
            scoped_budget["recommended_minutes_per_task"] = min(
                rec_per_task, effort, practice_window
            )
            header_markers += (
                f"\nKhung học thường ngày dài {practice_window} phút. Ưu tiên nhiệm vụ vừa khung. "
                "Đặt bài thi bấm giờ trong một phiên liên tục, giữ đủ thời lượng thi. "
                "Tách phần chữa bài và phản hồi thành nhiệm vụ riêng. Giữ đủ tổng thời lượng cột mốc."
            )

        if goal is not None:
            base_ctx = RoadmapContextBuilder.build_task_decomposition_context(
                goal=goal,
                roadmap=roadmap,
                milestones=[milestone],
                availability=availability,
                learner_profile=learner_profile,
                existing_tasks=existing_tasks,
                include_precomputed_budget=False,
                reference_date=reference_date,
            )
            structured_ctx = (
                f"{base_ctx}\n"
                f"precomputed_schedule_budget: {json.dumps(scoped_budget, ensure_ascii=False)}"
            )
        else:
            sanitized_title = format_untrusted_block(UntrustedBlockKind.GOAL_TITLE, roadmap.title)
            sanitized_desc = format_untrusted_block(
                UntrustedBlockKind.GOAL_RAW_DESCRIPTION,
                roadmap.description or "",
            )
            milestone_json = [
                {
                    "milestone_id": str(milestone.id),
                    "sequence_order": milestone.sequence_order,
                    "title": sanitize_untrusted_text(milestone.title),
                    "description": sanitize_untrusted_text(milestone.description or ""),
                    "learning_outcomes": [
                        sanitize_untrusted_text(out) for out in milestone.learning_outcomes
                    ],
                    "completion_criteria": sanitize_untrusted_text(
                        milestone.completion_criteria or ""
                    ),
                    "estimated_effort_minutes": milestone.estimated_effort_minutes,
                    "required_concepts": [
                        sanitize_untrusted_text(c) for c in milestone.required_concepts
                    ],
                    "unverified_concepts": [
                        sanitize_untrusted_text(c) for c in milestone.unverified_concepts
                    ],
                    "prerequisite_milestone_ids": [
                        str(pid)
                        for pid in (getattr(milestone, "prerequisite_milestone_ids", ()) or ())
                    ],
                }
            ]
            structured_ctx = (
                f"Roadmap: {sanitized_title}\n"
                f"Description: {sanitized_desc}\n"
                f"Availability Mode: {availability.mode}\n"
                f"Learner Optimal Session Minutes: {getattr(learner_profile, 'opt_session_minutes', 45)}\n"
                f"approved_milestones: {json.dumps(milestone_json, ensure_ascii=False)}"
            )
            if is_multi_batch or opt_session_minutes <= 30 or practice_window is not None:
                structured_ctx = (
                    f"{structured_ctx}\n"
                    f"precomputed_schedule_budget: {json.dumps(scoped_budget, ensure_ascii=False)}"
                )

        batch_blocks: list[str] = []
        if is_multi_batch and batch is not None:
            batch_scope_payload: dict[str, Any] = {
                "milestone_sequence_order": milestone.sequence_order,
                "batch_index": batch.batch_index,
                "batch_total": batch.batch_total,
                "batch_effort_minutes": batch.effort_minutes,
                "min_tasks": batch.min_tasks,
                "max_tasks": batch.max_tasks,
                "target_outcomes": [
                    {
                        "outcome_id": oid,
                        "outcome": sanitize_untrusted_text(out),
                    }
                    for oid, out in zip(batch.outcome_ids, batch.outcomes, strict=True)
                ],
            }
            if batch.phase_label:
                batch_scope_payload["phase_focus"] = batch.phase_label
            batch_blocks.append(
                "[MILESTONE_OUTCOME_BATCH_SCOPE]\n"
                f"Đây là đợt phân rã {batch.batch_index}/{batch.batch_total} của cột mốc "
                f"#{milestone.sequence_order}. Chỉ sinh các nhiệm vụ bao phủ target_outcomes "
                "dưới đây trong đúng phạm vi batch_effort_minutes:\n"
                + json.dumps(batch_scope_payload, ensure_ascii=False)
            )
            other_batches = [b for b in sibling_batches if b.batch_index != batch.batch_index]
            if other_batches:
                batch_blocks.append(
                    "[SIBLING_BATCH_SCOPES]\n"
                    "Các đợt khác của cùng cột mốc được sinh độc lập và sẽ tự động nối theo thứ tự "
                    "batch_index. KHÔNG tạo nhiệm vụ thuộc phạm vi của chúng và KHÔNG tham chiếu "
                    "task_id của chúng:\n"
                    + json.dumps(
                        [
                            {
                                "batch_index": b.batch_index,
                                "phase_focus": b.phase_label,
                                "outcomes": [sanitize_untrusted_text(out) for out in b.outcomes],
                            }
                            for b in other_batches
                        ],
                        ensure_ascii=False,
                    )
                )
            if batch.batch_index > 1 and previous_batch_tasks:
                prev_tasks_payload = [
                    {
                        "task_id": str(t.get("task_id") or "").strip(),
                        "title": sanitize_untrusted_text(str(t.get("title") or "").strip()),
                        "covered_outcome_ids": [
                            str(oid).strip()
                            for oid in (t.get("covered_outcome_ids") or ())
                            if str(oid).strip()
                        ],
                    }
                    for t in previous_batch_tasks
                    if isinstance(t, dict)
                ]
                next_task_idx = len(prev_tasks_payload) + 1
                batch_blocks.append(
                    "[PREVIOUS_BATCH_TASKS]\n"
                    "Các nhiệm vụ đã hoàn tất ở các đợt trước của cùng cột mốc này "
                    f"(KHÔNG trùng lặp chủ đề; đánh mã task_id mới từ T{next_task_idx} "
                    "và có thể tham chiếu task_id bên dưới làm predecessor_id hợp lệ trong dependencies):\n"
                    + json.dumps(prev_tasks_payload, ensure_ascii=False)
                )

        effective_resource_cap = max(
            1,
            int(
                prompt_resource_cap
                if prompt_resource_cap is not None
                else getattr(get_settings(), "ai_decomposer_prompt_resource_cap", 3)
            ),
        )
        compacted_resources = list(prefetched_resources[:effective_resource_cap])
        prefetched_payload = [
            {
                "resource_id": res.resource_id,
                "title": sanitize_untrusted_text(res.title),
                "type": res.type,
                "site": urlsplit(res.url).hostname or "tài liệu của người học",
                "about": sanitize_untrusted_text(res.description)[:120],
            }
            for res in compacted_resources
        ]
        resources_block = "[PREFETCHED_LEARNING_RESOURCES]\n" + json.dumps(
            prefetched_payload, ensure_ascii=False
        )

        sections = [header_markers, sibling_block, structured_ctx, *batch_blocks, resources_block]
        body = "\n\n".join(sections) + harness_suffix
        return build_task_decomposer_prompt(body)

    async def decompose_and_validate(
        self,
        *,
        goal: Goal | None,
        roadmap: Roadmap,
        milestones: Sequence[Milestone],
        availability: AvailabilityConfigurationDTO,
        learner_profile: Any,
        existing_tasks: Sequence[object] = (),
        harness_inputs: Any | None = None,
        start_date: date | None = None,
        max_milestone_retries: int = 1,
        on_retry_callback: Callable[[int, Sequence[ConstraintViolationDTO]], Any] | None = None,
        on_progress_callback: Callable[[MilestoneSubjobProgress], Any] | None = None,
        daily_workload_cap_minutes: int | None = None,
        buffer_minutes_per_week: int = 0,
        allow_partial_schedule: bool = True,
        reference_date: date | None = None,
        checkpoint_store: MilestoneCheckpointStorePort | None = None,
        pipeline_timeout_seconds: float | None = None,
        job_started_at: float | None = None,
        budget_clock: JobBudgetClock | None = None,
    ) -> ValidationGateResultDTO:
        if not milestones:
            raise ProposalValidationGateError(
                message="Không có cột mốc hợp lệ để phân rã nhiệm vụ.",
                code="AI_SCHEMA_VALIDATION_ERROR",
            )

        sorted_milestones = topological_sort_milestones(milestones)
        effective_ref_date = reference_date or datetime.now(UTC).date()
        effective_start_date = start_date or roadmap.start_date or effective_ref_date

        settings = get_settings()
        min_retry_remaining = float(settings.ai_min_retry_remaining_seconds)
        finalization_reserve = float(settings.ai_proposal_finalize_reserve_seconds)
        max_tasks_per_subjob = max(2, int(getattr(settings, "ai_max_tasks_per_subjob", 10)))
        max_minutes_per_subjob = max(
            30, int(getattr(settings, "ai_max_milestone_minutes_per_subjob", 900))
        )
        prompt_resource_cap = max(1, int(getattr(settings, "ai_decomposer_prompt_resource_cap", 3)))
        raw_opt_for_batch = getattr(learner_profile, "opt_session_minutes", 60)
        batch_opt_session_minutes = min(
            120, max(30, int(raw_opt_for_batch if raw_opt_for_batch is not None else 60))
        )
        batches_by_mid: dict[UUID, list[MilestoneOutcomeBatch]] = {
            m.id: plan_milestone_outcome_batches(
                m,
                opt_session_minutes=batch_opt_session_minutes,
                max_tasks_per_subjob=max_tasks_per_subjob,
                max_minutes_per_subjob=max_minutes_per_subjob,
            )
            for m in sorted_milestones
        }
        subjob_concurrency = calculate_dynamic_subjob_concurrency(
            sum(len(batches_by_mid[m.id]) for m in sorted_milestones),
            ceiling=self._max_concurrency,
        )
        # The time ceiling keeps the NFR-PERF-001 wave formula even with more parallel slots.
        budget_concurrency = min(
            subjob_concurrency, max(1, int(settings.ai_pipeline_budget_concurrency))
        )
        base_budget_seconds = float(settings.ai_sse_pipeline_timeout_seconds)
        extra_seconds_per_wave = float(
            getattr(settings, "ai_multi_wave_extra_seconds_per_wave", 42.0)
        )
        max_multi_wave_budget_seconds = float(
            getattr(settings, "ai_multi_wave_max_pipeline_timeout_seconds", 300.0)
        )
        if pipeline_timeout_seconds is not None:
            effective_pipeline_timeout = max(0.05, float(pipeline_timeout_seconds))
        else:
            total_all_batches, max_all_batches, _ = calculate_effective_subjob_waves(
                [batches_by_mid[m.id] for m in sorted_milestones],
                concurrency=budget_concurrency,
            )
            effective_pipeline_timeout = calculate_multi_wave_pipeline_budget(
                total_all_batches,
                concurrency=budget_concurrency,
                base_budget_seconds=base_budget_seconds,
                extra_seconds_per_wave=extra_seconds_per_wave,
                max_budget_seconds=max_multi_wave_budget_seconds,
                min_critical_path_waves=max_all_batches,
            )
        if budget_clock is not None:
            active_clock = budget_clock
            if pipeline_timeout_seconds is not None:
                active_clock.extend_budget(effective_pipeline_timeout)
        else:
            now_mono = asyncio.get_running_loop().time()
            started = job_started_at if job_started_at is not None else now_mono
            active_clock = JobBudgetClock(
                job_started_at=started,
                total_budget_seconds=effective_pipeline_timeout,
                finalize_reserve_seconds=finalization_reserve,
            )
            active_clock.setup_elapsed_seconds = max(0.0, now_mono - started)

        registry = build_planning_prompt_registry()
        decomposer_tpl = registry.latest(TASK_DECOMPOSER_SKILL.skill_id)
        system_prompt = localized_instruction(
            decomposer_tpl.system_template,
            goal.title if goal else roadmap.title,
            (goal.raw_description if goal else roadmap.description) or "",
        )
        response_schema: dict[str, Any] = _scoped_response_schema()

        prior_knowledge = goal.prior_knowledge_level if goal is not None else "BEGINNER"
        opt_session_minutes = int(getattr(learner_profile, "opt_session_minutes", 45) or 45)
        harness_suffix = ""
        mem_items: Sequence[Any] = ()
        concept_masteries: Sequence[Any] = ()
        knowledge_chunks: Sequence[Any] = ()
        if harness_inputs is not None:
            mem_items = getattr(harness_inputs, "memory_items", ()) or ()
            concept_masteries = getattr(harness_inputs, "concept_masteries", ()) or ()
            knowledge_chunks = getattr(harness_inputs, "knowledge_chunks", ()) or ()
            if mem_items or concept_masteries or knowledge_chunks:
                assembled = RoadmapContextBuilder.assemble_harness_context(
                    workflow_stage="TASK_DECOMPOSITION",
                    base_context_text="",
                    learner_diagnostic={
                        "prior_knowledge_level": prior_knowledge,
                        "opt_session_minutes": opt_session_minutes,
                    },
                    workflow_constraints={
                        "start_date": effective_start_date.isoformat(),
                        "target_date": roadmap.target_date.isoformat()
                        if roadmap.target_date
                        else None,
                        "availability_mode": availability.mode,
                    },
                    memory_items=mem_items,
                    concept_masteries=concept_masteries,
                    knowledge_chunks=knowledge_chunks,
                    include_planning_context=False,
                )
                if assembled.text:
                    harness_suffix = f"\n\n{assembled.text}"

        indexed_sources: list[KnowledgeSource] = [
            src
            for src in (getattr(harness_inputs, "knowledge_sources", ()) or ())
            if getattr(src, "ingestion_status", None) == KnowledgeIngestionStatus.INDEXED
        ]
        eff_goal_id = self._goal_id or (goal.id if goal is not None else roadmap.goal_id)
        if (
            not indexed_sources
            and self._knowledge_source_repo is not None
            and eff_goal_id is not None
            and self._user_id is not None
        ):
            try:
                loaded_sources = await self._knowledge_source_repo.list_sources_for_goal(
                    eff_goal_id,
                    self._user_id,
                )
                indexed_sources = [
                    src
                    for src in loaded_sources
                    if getattr(src, "ingestion_status", None) == KnowledgeIngestionStatus.INDEXED
                ]
            except Exception as exc:
                logger.warning(
                    "milestone_decomposer_knowledge_sources_load_failed",
                    extra={"goal_id": str(eff_goal_id), "error_type": type(exc).__name__},
                )

        goal_title_for_prefetch = (goal.title if goal is not None else roadmap.title) or ""
        llm_semaphore = asyncio.Semaphore(subjob_concurrency)
        max_attempts_per_milestone = 1 + max(0, min(1, int(max_milestone_retries)))
        effective_cp_store = (
            checkpoint_store if checkpoint_store is not None else self._checkpoint_store
        )
        granted_timeout_by_milestone_id: dict[UUID, float] = {}
        hedge_after_seconds = float(getattr(settings, "ai_decomposer_hedge_after_seconds", 18.0))
        hedge_budget = HedgeBudget(int(getattr(settings, "ai_decomposer_max_hedges_per_job", 4)))

        resolve_stage_model_fn = getattr(self._llm, "resolve_model_for_thinking_level", None)
        if callable(resolve_stage_model_fn):
            try:
                resolved_stage_model = str(
                    resolve_stage_model_fn(TASK_DECOMPOSER_SKILL.thinking_level)
                )
            except Exception:
                resolved_stage_model = str(
                    getattr(self._llm, "model_identifier", "gemini-3.8-flash")
                )
        else:
            resolved_stage_model = str(getattr(self._llm, "model_identifier", "gemini-3.8-flash"))

        usual_window_minutes = SpatioTemporalRuleEngine.usual_longest_window_minutes(
            availability,
            start_date=effective_start_date,
            target_date=roadmap.target_date,
            existing_tasks=existing_tasks,
            daily_workload_cap_minutes=daily_workload_cap_minutes,
        )
        clarification_ctx = (goal.clarification_context or None) if goal is not None else None
        prompt_checksum = decomposer_tpl.checksum if decomposer_tpl is not None else ""
        practice_window = _timed_practice_window(sorted_milestones, usual_window_minutes)
        if practice_window is not None:
            prompt_checksum += f":timed-practice-v1:{usual_window_minutes}"
        schema_checksum = hashlib.sha256(
            json.dumps(response_schema, sort_keys=True).encode("utf-8")
        ).hexdigest()

        # Checkpoint v2 lookup runs BEFORE prefetch so already-completed milestones skip
        # both prefetch and LLM execution completely.
        fingerprints_by_mid: dict[UUID, str] = {}
        cp_keys_by_mid: dict[UUID, str] = {}
        checkpoint_hits_by_mid: dict[UUID, MilestoneDecompositionOutcome] = {}
        for milestone in sorted_milestones:
            m_fingerprint = compute_decomposition_context_fingerprint(
                milestone=milestone,
                all_milestones=sorted_milestones,
                target_date=roadmap.target_date,
                start_date=effective_start_date,
                learner_profile=learner_profile,
                prior_knowledge_level=prior_knowledge,
                clarification_context=clarification_ctx,
                availability=availability,
                knowledge_sources=indexed_sources,
                knowledge_chunks=knowledge_chunks,
                memory_items=mem_items,
                concept_masteries=concept_masteries,
                prompt_checksum=prompt_checksum,
                schema_checksum=schema_checksum,
                model_name=resolved_stage_model,
            )
            fingerprints_by_mid[milestone.id] = m_fingerprint
            cp_key = compute_milestone_checkpoint_key(
                roadmap_id=self._roadmap_id or roadmap.id,
                milestone=milestone,
                context_fingerprint=m_fingerprint,
            )
            cp_keys_by_mid[milestone.id] = cp_key
            if effective_cp_store is not None:
                cached_payload = await effective_cp_store.get_checkpoint(cp_key)
                if cached_payload is not None:
                    logger.info(
                        "milestone_decomposition_checkpoint_hit",
                        extra={
                            "milestone_id": str(milestone.id),
                            "sequence_order": milestone.sequence_order,
                            "checkpoint_key": cp_key,
                        },
                    )
                    outcome = deserialize_outcome(cached_payload, milestone=milestone)
                    checkpoint_hits_by_mid[milestone.id] = outcome
                    if (
                        self._quota is not None
                        and getattr(self._quota, "record_attempt_usage", None) is not None
                    ):
                        try:
                            await self._quota.record_attempt_usage(
                                user_id=self._user_id
                                or getattr(milestone, "roadmap_id", None)
                                or uuid4(),
                                action_type="MILESTONE_BREAKDOWN",
                                requested_model=resolved_stage_model,
                                prompt_tokens=0,
                                completion_tokens=0,
                                thinking_tokens=0,
                                status="SUCCESS",
                                usage_completeness="COMPLETE",
                                usage_source="CACHE",
                                attempt_no=1,
                                idempotency_key=f"checkpoint:{cp_key}",
                                reservation_id=self._reservation_id,
                            )
                        except Exception:
                            pass

        pending_milestones = [m for m in sorted_milestones if m.id not in checkpoint_hits_by_mid]
        if budget_clock is None and pipeline_timeout_seconds is None and pending_milestones:
            total_pending_batches, max_pending_batches, _ = calculate_effective_subjob_waves(
                [batches_by_mid[m.id] for m in pending_milestones],
                concurrency=budget_concurrency,
            )
            pending_budget = calculate_multi_wave_pipeline_budget(
                total_pending_batches,
                concurrency=budget_concurrency,
                base_budget_seconds=base_budget_seconds,
                extra_seconds_per_wave=extra_seconds_per_wave,
                max_budget_seconds=max_multi_wave_budget_seconds,
                min_critical_path_waves=max_pending_batches,
            )
            active_clock.extend_budget(pending_budget)

        if pending_milestones:
            prefetch_budget_s = active_clock.compute_prefetch_budget(
                float(getattr(settings, "ai_prefetch_budget_seconds", 5.0)),
                float(getattr(settings, "ai_min_wave_llm_budget_seconds", 20.0)),
            )
            t_prefetch_start = active_clock.now_fn()
            prefetched_map = await self._prefetch_resources_for_milestones(
                pending_milestones,
                indexed_sources=indexed_sources,
                goal_title=goal_title_for_prefetch,
                budget_seconds=prefetch_budget_s,
                skipped_checkpoint_hits=len(checkpoint_hits_by_mid),
                clock_now_fn=active_clock.now_fn,
            )
            active_clock.prefetch_elapsed_seconds = max(
                0.0, active_clock.now_fn() - t_prefetch_start
            )
        else:
            prefetched_map = {}
            active_clock.prefetch_elapsed_seconds = 0.0
            logger.info(
                "milestone_prefetch_completed",
                extra={
                    "prefetch_budget_s": 0.0,
                    "prefetch_elapsed_ms": 0,
                    "pending_milestones": 0,
                    "skipped_checkpoint_hits": len(checkpoint_hits_by_mid),
                    "cache_hits": 0,
                    "cache_misses": 0,
                    "tier1_ms": 0,
                    "tier2_dispatched": 0,
                    "tier2_skipped_budget": 0,
                    "tier2_ms": 0,
                    "url_probes": 0,
                    "budget_exhausted": False,
                },
            )

        any_batch_checkpoint_saved = False

        async def _flush_buffered_workflow(buffered_wf: BufferedWorkflowRepo) -> None:
            if self._workflow_repo is None:
                return
            if not buffered_wf.runs and not buffered_wf.steps:
                return
            async with self._wf_lock:
                for r in buffered_wf.runs:
                    await self._workflow_repo.add_run(r)
                for s in buffered_wf.steps:
                    await self._workflow_repo.add_step(s)
                buffered_wf.runs.clear()
                buffered_wf.steps.clear()

        async def _run_single_milestone(
            milestone: Milestone,
        ) -> tuple[MilestoneDecompositionOutcome, BufferedWorkflowRepo]:
            nonlocal any_batch_checkpoint_saved
            model_name = resolved_stage_model
            cp_key = cp_keys_by_mid[milestone.id]
            prefetched_resources = prefetched_map.get(milestone.id, [])
            prompt_resources_injected = min(len(prefetched_resources), prompt_resource_cap)
            milestone_batches = batches_by_mid[milestone.id]
            buffered_wf = BufferedWorkflowRepo()

            if len(milestone_batches) == 1:
                single_batch = milestone_batches[0]
                base_prompt = self._build_milestone_prompt(
                    practice_window=practice_window,
                    milestone=milestone,
                    all_milestones=sorted_milestones,
                    goal=goal,
                    roadmap=roadmap,
                    availability=availability,
                    learner_profile=learner_profile,
                    existing_tasks=existing_tasks,
                    prefetched_resources=prefetched_resources,
                    harness_suffix=harness_suffix,
                    start_date=effective_start_date,
                    reference_date=effective_ref_date,
                    batch=single_batch,
                    prompt_resource_cap=prompt_resource_cap,
                )
                current_prompt = base_prompt
                m_prompt_tokens = 0
                m_completion_tokens = 0
                m_thinking_tokens = 0
                m_retry_history: list[dict[str, Any]] = []
                last_local_violations: list[ConstraintViolationDTO] = []

                async with llm_semaphore:
                    for attempt in range(1, max_attempts_per_milestone + 1):
                        attempt_cap = float(settings.ai_task_decomposer_timeout_seconds)
                        decomposer_timeout = active_clock.compute_attempt_timeout(attempt_cap)
                        granted_timeout_by_milestone_id[milestone.id] = decomposer_timeout
                        prompt_bytes = len(system_prompt.encode("utf-8")) + len(
                            current_prompt.encode("utf-8")
                        )
                        logger.info(
                            "milestone_subjob_llm_dispatch",
                            extra={
                                "milestone_id": str(milestone.id),
                                "sequence_order": milestone.sequence_order,
                                "attempt": attempt,
                                "timeout_granted_s": round(decomposer_timeout, 3),
                                "prompt_bytes": prompt_bytes,
                                "estimated_prompt_tokens": max(1, prompt_bytes // 4),
                                "prompt_resources_injected": prompt_resources_injected,
                                "prefetched_resources_total": len(prefetched_resources),
                                "batch_index": single_batch.batch_index,
                                "batch_total": single_batch.batch_total,
                                **active_clock.to_telemetry_dict(),
                            },
                        )
                        exec_mgr = AIExecutionManager(
                            provider=self._llm,
                            quota=self._quota,
                            manage_quota=False,
                            max_retries=int(
                                decomposer_timeout >= settings.ai_min_retry_remaining_seconds
                            ),
                            timeout_seconds=decomposer_timeout,
                            tool_call_timeout_seconds=float(settings.ai_tool_call_timeout_seconds),
                            hedge_after_seconds=hedge_after_seconds,
                            hedge_budget=hedge_budget,
                            workflow_repo=buffered_wf if self._workflow_repo is not None else None,
                        )
                        t_subjob_start = active_clock.now_fn()
                        try:
                            exec_res = await exec_mgr.execute(
                                user_id=self._user_id or uuid4(),
                                operation_type="TASK_DECOMPOSITION",
                                system_prompt=system_prompt,
                                user_prompt=current_prompt,
                                response_schema=response_schema,
                                model_name=model_name,
                                tools=None,
                                tool_executor=None,
                                max_tool_calls=0,
                                thinking_level=TASK_DECOMPOSER_SKILL.thinking_level,
                                workflow_type=WorkflowType.SCHEDULE_GENERATION,
                                step_name=f"TASK_DECOMPOSER_M{milestone.sequence_order}",
                                step_order=attempt,
                                goal_id=self._goal_id,
                                roadmap_id=self._roadmap_id,
                                context_snapshot={"checkpoint_key": cp_key},
                                prompt_template=decomposer_tpl,
                                existing_reservation_id=self._reservation_id,
                                commit_on_success=False,
                                release_on_failure=False,
                            )
                        except Exception as subjob_exc:
                            subjob_elapsed_ms = int(
                                round(max(0.0, active_clock.now_fn() - t_subjob_start) * 1000)
                            )
                            logger.warning(
                                "milestone_subjob_llm_finished",
                                extra={
                                    "milestone_id": str(milestone.id),
                                    "sequence_order": milestone.sequence_order,
                                    "attempt": attempt,
                                    "batch_index": single_batch.batch_index,
                                    "batch_total": single_batch.batch_total,
                                    "timeout_granted_s": round(decomposer_timeout, 3),
                                    "attempt_elapsed_ms": subjob_elapsed_ms,
                                    "error_category": resolve_observable_error_category(subjob_exc),
                                    **active_clock.to_telemetry_dict(),
                                },
                            )
                            raise
                        subjob_elapsed_ms = int(
                            round(max(0.0, active_clock.now_fn() - t_subjob_start) * 1000)
                        )
                        logger.info(
                            "milestone_subjob_llm_finished",
                            extra={
                                "milestone_id": str(milestone.id),
                                "sequence_order": milestone.sequence_order,
                                "attempt": attempt,
                                "batch_index": single_batch.batch_index,
                                "batch_total": single_batch.batch_total,
                                "timeout_granted_s": round(decomposer_timeout, 3),
                                "attempt_elapsed_ms": subjob_elapsed_ms,
                                "error_category": None,
                                **active_clock.to_telemetry_dict(),
                            },
                        )
                        m_prompt_tokens += int(exec_res.prompt_tokens or 0)
                        m_completion_tokens += int(exec_res.completion_tokens or 0)
                        m_thinking_tokens += int(exec_res.thinking_tokens or 0)

                        raw_proposal = _bind_scoped_tasks(
                            exec_res.value if isinstance(exec_res.value, dict) else {}, milestone.id
                        )
                        resolved_proposal = resolve_task_resources_from_tool_results(
                            raw_proposal,
                            prefetched_resources,
                            strict=True,
                            fallback_on_empty=bool(prefetched_resources),
                            goal_title=goal.title if goal is not None else roadmap.title,
                            milestone_title=milestone.title or "",
                        )
                        raw_tasks = resolved_proposal.get("tasks")
                        m_tasks = (
                            [t for t in raw_tasks if isinstance(t, dict)]
                            if isinstance(raw_tasks, list)
                            else []
                        )
                        raw_deps = resolved_proposal.get("dependencies")
                        m_deps = (
                            [d for d in raw_deps if isinstance(d, dict)]
                            if isinstance(raw_deps, list)
                            else []
                        )

                        stripped_tasks = [
                            {k: v for k, v in t.items() if k not in _SCHEDULE_FIELDS}
                            for t in m_tasks
                        ]
                        stripped_proposal = {"tasks": stripped_tasks, "dependencies": m_deps}

                        local_coverage = validate_task_coverage(stripped_tasks, [milestone])
                        local_tier1 = run_tier1_gate(
                            stripped_proposal,
                            valid_milestone_ids={milestone.id},
                            is_ai_generated=True,
                            allow_unscheduled_tasks=True,
                        )
                        local_pedagogy = lint_task_pedagogy(
                            stripped_tasks,
                            [milestone],
                            memory_items=mem_items,
                            concept_masteries=concept_masteries,
                        )
                        local_violations = [
                            *local_coverage,
                            *local_tier1,
                            *local_pedagogy.hard_violations,
                        ]
                        if not local_violations:
                            outcome = MilestoneDecompositionOutcome(
                                milestone=milestone,
                                tasks=tuple(stripped_tasks),
                                dependencies=tuple(m_deps),
                                prompt_tokens=m_prompt_tokens,
                                completion_tokens=m_completion_tokens,
                                thinking_tokens=m_thinking_tokens,
                                attempts_used=attempt,
                                retry_history=tuple(m_retry_history),
                                from_checkpoint=False,
                                advisory_warnings=local_pedagogy.advisory_warnings,
                                resource_snapshot=tuple(
                                    item.to_dict() for item in prefetched_resources
                                ),
                            )
                            if effective_cp_store is not None:
                                await effective_cp_store.set_checkpoint(cp_key, outcome)

                            await _flush_buffered_workflow(buffered_wf)
                            return (outcome, buffered_wf)

                        last_local_violations = local_violations
                        m_retry_history.append(
                            {
                                "milestone_id": str(milestone.id),
                                "sequence_order": milestone.sequence_order,
                                "attempt": attempt,
                                "violations": [v.to_dict() for v in local_violations],
                            }
                        )
                        remaining_for_retry = active_clock.remaining_for_ai_seconds()
                        if (
                            attempt < max_attempts_per_milestone
                            and remaining_for_retry >= min_retry_remaining
                        ):
                            if on_retry_callback is not None:
                                maybe_coro = on_retry_callback(attempt, local_violations)
                                if asyncio.iscoroutine(maybe_coro):
                                    await maybe_coro
                            current_prompt = (
                                ProposalValidationGateOrchestrator.build_self_correction_prompt(
                                    base_prompt,
                                    local_violations,
                                    attempt_number=attempt,
                                )
                            )
                            continue
                        break

                raise ProposalValidationGateError(
                    message=(
                        f"Chưa thể chia nhỏ bài học phù hợp cho cột mốc {milestone.sequence_order} "
                        f"('{milestone.title}'). Vui lòng thử lại hoặc điều chỉnh mô tả cột mốc."
                    ),
                    code="AI_SCHEMA_VALIDATION_ERROR",
                    violations=[v.to_dict() for v in last_local_violations],
                )

            # ------------------------------------------------------------------
            # Large milestones (>10 tasks or >900m): independent batches run in parallel,
            # bounded by llm_semaphore, then merge deterministically in outcome order.
            # ------------------------------------------------------------------
            m_fingerprint = fingerprints_by_mid[milestone.id]

            async def _run_batch(
                batch: MilestoneOutcomeBatch,
                *,
                repair_violations: Sequence[ConstraintViolationDTO] = (),
                prior_tasks: Sequence[dict[str, Any]] = (),
            ) -> _BatchResult:
                nonlocal any_batch_checkpoint_saved
                batch_wf = BufferedWorkflowRepo()
                batch_spec = {
                    "batch_index": batch.batch_index,
                    "batch_total": batch.batch_total,
                    "outcome_ids": list(batch.outcome_ids),
                    "effort_minutes": batch.effort_minutes,
                }
                batch_cp_key = compute_milestone_checkpoint_key(
                    roadmap_id=self._roadmap_id or roadmap.id,
                    milestone=milestone,
                    context_fingerprint=m_fingerprint,
                    batch_spec=batch_spec,
                )

                if effective_cp_store is not None and not repair_violations:
                    cached_batch_payload = await effective_cp_store.get_checkpoint(batch_cp_key)
                    if cached_batch_payload is not None:
                        logger.info(
                            "milestone_batch_checkpoint_hit",
                            extra={
                                "milestone_id": str(milestone.id),
                                "sequence_order": milestone.sequence_order,
                                "batch_index": batch.batch_index,
                                "batch_total": batch.batch_total,
                                "checkpoint_key": batch_cp_key,
                            },
                        )
                        cached_batch = deserialize_outcome(
                            cached_batch_payload, milestone=milestone
                        )
                        any_batch_checkpoint_saved = True
                        if (
                            self._quota is not None
                            and getattr(self._quota, "record_attempt_usage", None) is not None
                        ):
                            try:
                                await self._quota.record_attempt_usage(
                                    user_id=self._user_id
                                    or getattr(milestone, "roadmap_id", None)
                                    or uuid4(),
                                    action_type="MILESTONE_BREAKDOWN",
                                    requested_model=resolved_stage_model,
                                    prompt_tokens=0,
                                    completion_tokens=0,
                                    thinking_tokens=0,
                                    status="SUCCESS",
                                    usage_completeness="COMPLETE",
                                    usage_source="CACHE",
                                    attempt_no=1,
                                    idempotency_key=f"checkpoint:{batch_cp_key}",
                                    reservation_id=self._reservation_id,
                                )
                            except Exception:
                                pass
                        return _BatchResult(
                            tasks=cached_batch.tasks,
                            dependencies=cached_batch.dependencies,
                            advisories=cached_batch.advisory_warnings,
                            from_checkpoint=True,
                        )

                base_batch_prompt = self._build_milestone_prompt(
                    practice_window=practice_window,
                    milestone=milestone,
                    all_milestones=sorted_milestones,
                    goal=goal,
                    roadmap=roadmap,
                    availability=availability,
                    learner_profile=learner_profile,
                    existing_tasks=existing_tasks,
                    prefetched_resources=prefetched_resources,
                    harness_suffix=harness_suffix,
                    start_date=effective_start_date,
                    reference_date=effective_ref_date,
                    batch=batch,
                    sibling_batches=milestone_batches,
                    previous_batch_tasks=prior_tasks,
                    prompt_resource_cap=prompt_resource_cap,
                )
                current_batch_prompt = base_batch_prompt
                if repair_violations:
                    current_batch_prompt = (
                        ProposalValidationGateOrchestrator.build_self_correction_prompt(
                            base_batch_prompt, list(repair_violations), attempt_number=1
                        )
                    )
                batch_prompt_tokens = 0
                batch_completion_tokens = 0
                batch_thinking_tokens = 0
                batch_retry_history: list[dict[str, Any]] = []
                last_batch_violations: list[ConstraintViolationDTO] = []
                max_batch_attempts = 1 if repair_violations else max_attempts_per_milestone

                for attempt in range(1, max_batch_attempts + 1):
                    async with llm_semaphore:
                        attempt_cap = float(settings.ai_task_decomposer_timeout_seconds)
                        decomposer_timeout = active_clock.compute_attempt_timeout(attempt_cap)
                        granted_timeout_by_milestone_id[milestone.id] = decomposer_timeout
                        prompt_bytes = len(system_prompt.encode("utf-8")) + len(
                            current_batch_prompt.encode("utf-8")
                        )
                        logger.info(
                            "milestone_subjob_llm_dispatch",
                            extra={
                                "milestone_id": str(milestone.id),
                                "sequence_order": milestone.sequence_order,
                                "attempt": attempt,
                                "timeout_granted_s": round(decomposer_timeout, 3),
                                "prompt_bytes": prompt_bytes,
                                "estimated_prompt_tokens": max(1, prompt_bytes // 4),
                                "prompt_resources_injected": prompt_resources_injected,
                                "prefetched_resources_total": len(prefetched_resources),
                                "batch_index": batch.batch_index,
                                "batch_total": batch.batch_total,
                                **active_clock.to_telemetry_dict(),
                            },
                        )
                        exec_mgr = AIExecutionManager(
                            provider=self._llm,
                            quota=self._quota,
                            manage_quota=False,
                            max_retries=int(
                                decomposer_timeout >= settings.ai_min_retry_remaining_seconds
                            ),
                            timeout_seconds=decomposer_timeout,
                            tool_call_timeout_seconds=float(settings.ai_tool_call_timeout_seconds),
                            hedge_after_seconds=hedge_after_seconds,
                            hedge_budget=hedge_budget,
                            workflow_repo=batch_wf if self._workflow_repo is not None else None,
                        )
                        t_subjob_start = active_clock.now_fn()
                        try:
                            exec_res = await exec_mgr.execute(
                                user_id=self._user_id or uuid4(),
                                operation_type="TASK_DECOMPOSITION",
                                system_prompt=system_prompt,
                                user_prompt=current_batch_prompt,
                                response_schema=response_schema,
                                model_name=model_name,
                                tools=None,
                                tool_executor=None,
                                max_tool_calls=0,
                                thinking_level=TASK_DECOMPOSER_SKILL.thinking_level,
                                workflow_type=WorkflowType.SCHEDULE_GENERATION,
                                step_name=(
                                    f"TASK_DECOMPOSER_M{milestone.sequence_order}"
                                    f"_B{batch.batch_index}of{batch.batch_total}"
                                ),
                                step_order=attempt,
                                goal_id=self._goal_id,
                                roadmap_id=self._roadmap_id,
                                context_snapshot={
                                    "checkpoint_key": batch_cp_key,
                                    "batch_index": batch.batch_index,
                                    "batch_total": batch.batch_total,
                                },
                                prompt_template=decomposer_tpl,
                                existing_reservation_id=self._reservation_id,
                                commit_on_success=False,
                                release_on_failure=False,
                            )
                        except Exception as subjob_exc:
                            subjob_elapsed_ms = int(
                                round(max(0.0, active_clock.now_fn() - t_subjob_start) * 1000)
                            )
                            logger.warning(
                                "milestone_subjob_llm_finished",
                                extra={
                                    "milestone_id": str(milestone.id),
                                    "sequence_order": milestone.sequence_order,
                                    "attempt": attempt,
                                    "batch_index": batch.batch_index,
                                    "batch_total": batch.batch_total,
                                    "timeout_granted_s": round(decomposer_timeout, 3),
                                    "attempt_elapsed_ms": subjob_elapsed_ms,
                                    "error_category": resolve_observable_error_category(subjob_exc),
                                    **active_clock.to_telemetry_dict(),
                                },
                            )
                            raise
                        subjob_elapsed_ms = int(
                            round(max(0.0, active_clock.now_fn() - t_subjob_start) * 1000)
                        )
                        logger.info(
                            "milestone_subjob_llm_finished",
                            extra={
                                "milestone_id": str(milestone.id),
                                "sequence_order": milestone.sequence_order,
                                "attempt": attempt,
                                "batch_index": batch.batch_index,
                                "batch_total": batch.batch_total,
                                "timeout_granted_s": round(decomposer_timeout, 3),
                                "attempt_elapsed_ms": subjob_elapsed_ms,
                                "error_category": None,
                                **active_clock.to_telemetry_dict(),
                            },
                        )

                    batch_prompt_tokens += int(exec_res.prompt_tokens or 0)
                    batch_completion_tokens += int(exec_res.completion_tokens or 0)
                    batch_thinking_tokens += int(exec_res.thinking_tokens or 0)

                    raw_proposal = _bind_scoped_tasks(
                        exec_res.value if isinstance(exec_res.value, dict) else {}, milestone.id
                    )
                    resolved_proposal = resolve_task_resources_from_tool_results(
                        raw_proposal,
                        prefetched_resources,
                        strict=True,
                        fallback_on_empty=bool(prefetched_resources),
                        goal_title=goal.title if goal is not None else roadmap.title,
                        milestone_title=milestone.title or "",
                    )
                    raw_tasks = resolved_proposal.get("tasks")
                    b_tasks = (
                        [t for t in raw_tasks if isinstance(t, dict)]
                        if isinstance(raw_tasks, list)
                        else []
                    )
                    raw_deps = resolved_proposal.get("dependencies")
                    b_deps = (
                        [d for d in raw_deps if isinstance(d, dict)]
                        if isinstance(raw_deps, list)
                        else []
                    )
                    stripped_tasks = [
                        {k: v for k, v in t.items() if k not in _SCHEDULE_FIELDS} for t in b_tasks
                    ]
                    stripped_proposal = {"tasks": stripped_tasks, "dependencies": b_deps}

                    batch_tier1 = run_tier1_gate(
                        stripped_proposal,
                        valid_milestone_ids={milestone.id},
                        is_ai_generated=True,
                        allow_unscheduled_tasks=True,
                    )
                    batch_coverage = _validate_batch_coverage(
                        stripped_tasks,
                        milestone=milestone,
                        batch=batch,
                    )
                    batch_pedagogy = lint_task_pedagogy(
                        stripped_tasks,
                        [],
                        memory_items=(),
                        concept_masteries=(),
                    )
                    batch_violations: list[ConstraintViolationDTO] = [
                        *batch_coverage,
                        *batch_tier1,
                        *batch_pedagogy.hard_violations,
                    ]
                    batch_violations = _deduplicate_violations(batch_violations)

                    if not batch_violations:
                        batch_outcome = MilestoneDecompositionOutcome(
                            milestone=milestone,
                            tasks=tuple(stripped_tasks),
                            dependencies=tuple(b_deps),
                            prompt_tokens=batch_prompt_tokens,
                            completion_tokens=batch_completion_tokens,
                            thinking_tokens=batch_thinking_tokens,
                            attempts_used=attempt,
                            retry_history=tuple(batch_retry_history),
                            from_checkpoint=False,
                            advisory_warnings=batch_pedagogy.advisory_warnings,
                            resource_snapshot=tuple(
                                item.to_dict() for item in prefetched_resources
                            ),
                        )
                        if effective_cp_store is not None:
                            await effective_cp_store.set_checkpoint(batch_cp_key, batch_outcome)
                            any_batch_checkpoint_saved = True
                        await _flush_buffered_workflow(batch_wf)
                        return _BatchResult(
                            tasks=batch_outcome.tasks,
                            dependencies=batch_outcome.dependencies,
                            advisories=batch_outcome.advisory_warnings,
                            prompt_tokens=batch_prompt_tokens,
                            completion_tokens=batch_completion_tokens,
                            thinking_tokens=batch_thinking_tokens,
                            attempts_used=attempt,
                            retry_history=batch_retry_history,
                        )

                    last_batch_violations = batch_violations
                    batch_retry_history.append(
                        {
                            "milestone_id": str(milestone.id),
                            "sequence_order": milestone.sequence_order,
                            "batch_index": batch.batch_index,
                            "batch_total": batch.batch_total,
                            "attempt": attempt,
                            "violations": [v.to_dict() for v in batch_violations],
                        }
                    )
                    remaining_for_retry = active_clock.remaining_for_ai_seconds()
                    if attempt < max_batch_attempts and remaining_for_retry >= min_retry_remaining:
                        if on_retry_callback is not None:
                            maybe_coro = on_retry_callback(attempt, batch_violations)
                            if asyncio.iscoroutine(maybe_coro):
                                await maybe_coro
                        current_batch_prompt = (
                            ProposalValidationGateOrchestrator.build_self_correction_prompt(
                                base_batch_prompt,
                                batch_violations,
                                attempt_number=attempt,
                            )
                        )
                        continue
                    break

                raise ProposalValidationGateError(
                    message=(
                        f"Chưa thể chia nhỏ bài học phù hợp cho cột mốc {milestone.sequence_order} "
                        f"('{milestone.title}'). Vui lòng thử lại hoặc thu gọn phạm vi cột mốc."
                    ),
                    code="AI_SCHEMA_VALIDATION_ERROR",
                    violations=[v.to_dict() for v in last_batch_violations],
                )

            # Let every batch finish so successful siblings keep their checkpoints for resume.
            settled = await asyncio.gather(
                *(_run_batch(batch) for batch in milestone_batches), return_exceptions=True
            )
            batch_results: list[_BatchResult] = []
            for settled_result in settled:
                if isinstance(settled_result, BaseException):
                    raise settled_result
                batch_results.append(settled_result)

            def _validate_merged(
                tasks: list[dict[str, Any]], deps: list[dict[str, Any]]
            ) -> tuple[list[ConstraintViolationDTO], Any]:
                pedagogy = lint_task_pedagogy(
                    tasks,
                    [milestone],
                    memory_items=mem_items,
                    concept_masteries=concept_masteries,
                )
                return (
                    _deduplicate_violations(
                        [
                            *validate_task_coverage(tasks, [milestone]),
                            *run_tier1_gate(
                                {"tasks": tasks, "dependencies": deps},
                                valid_milestone_ids={milestone.id},
                                is_ai_generated=True,
                                allow_unscheduled_tasks=True,
                            ),
                            *pedagogy.hard_violations,
                        ]
                    ),
                    pedagogy,
                )

            accumulated_tasks, accumulated_deps = _merge_batch_results(batch_results)
            merged_violations, merged_pedagogy = _validate_merged(
                accumulated_tasks, accumulated_deps
            )
            discarded_results: list[_BatchResult] = []
            if (
                merged_violations
                and max_attempts_per_milestone > 1
                and active_clock.remaining_for_ai_seconds() >= min_retry_remaining
            ):
                # Whole-milestone rules only become visible after merging: repair the last batch
                # once, this time with the preceding batches' tasks in its context.
                if on_retry_callback is not None:
                    maybe_coro = on_retry_callback(1, merged_violations)
                    if asyncio.iscoroutine(maybe_coro):
                        await maybe_coro
                prior_tasks, _ = _merge_batch_results(batch_results[:-1])
                repaired = await _run_batch(
                    milestone_batches[-1],
                    repair_violations=merged_violations,
                    prior_tasks=prior_tasks,
                )
                discarded_results.append(batch_results[-1])
                batch_results[-1] = repaired
                accumulated_tasks, accumulated_deps = _merge_batch_results(batch_results)
                merged_violations, merged_pedagogy = _validate_merged(
                    accumulated_tasks, accumulated_deps
                )

            billed_results = [*batch_results, *discarded_results]
            m_prompt_tokens = sum(r.prompt_tokens for r in billed_results)
            m_completion_tokens = sum(r.completion_tokens for r in billed_results)
            m_thinking_tokens = sum(r.thinking_tokens for r in billed_results)
            m_attempts_used = max(r.attempts_used for r in billed_results) + len(discarded_results)
            m_retry_history = [entry for r in billed_results for entry in r.retry_history]
            m_advisories = [advisory for r in batch_results for advisory in r.advisories]
            any_batch_from_llm = any(not r.from_checkpoint for r in billed_results)
            if merged_violations:
                raise ProposalValidationGateError(
                    message=(
                        f"Nội dung bài học cho cột mốc {milestone.sequence_order} "
                        f"('{milestone.title}') chưa đáp ứng các ràng buộc hợp lệ. Vui lòng thử lại."
                    ),
                    code="AI_SCHEMA_VALIDATION_ERROR",
                    violations=[v.to_dict() for v in merged_violations],
                )

            merged_advisories = tuple(
                dict.fromkeys([*m_advisories, *merged_pedagogy.advisory_warnings])
            )
            merged_outcome = MilestoneDecompositionOutcome(
                milestone=milestone,
                tasks=tuple(accumulated_tasks),
                dependencies=tuple(accumulated_deps),
                prompt_tokens=m_prompt_tokens,
                completion_tokens=m_completion_tokens,
                thinking_tokens=m_thinking_tokens,
                attempts_used=max(1, m_attempts_used) if any_batch_from_llm else 0,
                retry_history=tuple(m_retry_history),
                from_checkpoint=not any_batch_from_llm,
                advisory_warnings=merged_advisories,
                resource_snapshot=tuple(item.to_dict() for item in prefetched_resources),
            )
            if effective_cp_store is not None:
                await effective_cp_store.set_checkpoint(cp_key, merged_outcome)
            await _flush_buffered_workflow(buffered_wf)
            return (merged_outcome, buffered_wf)

        completed_count = 0
        progress_lock = asyncio.Lock()
        milestone_results: list[tuple[MilestoneDecompositionOutcome, BufferedWorkflowRepo]] = []

        for milestone in sorted_milestones:
            cached_outcome = checkpoint_hits_by_mid.get(milestone.id)
            if cached_outcome is None:
                continue
            milestone_results.append((cached_outcome, BufferedWorkflowRepo()))
            completed_count += 1
            if on_progress_callback is not None:
                progress = MilestoneSubjobProgress(
                    milestone_sequence=milestone.sequence_order,
                    completed_count=completed_count,
                    total_count=len(sorted_milestones),
                    from_checkpoint=True,
                )
                maybe_coro = on_progress_callback(progress)
                if asyncio.iscoroutine(maybe_coro):
                    await maybe_coro

        async def _run_and_report(
            milestone: Milestone,
        ) -> tuple[MilestoneDecompositionOutcome, BufferedWorkflowRepo]:
            nonlocal completed_count
            result = await _run_single_milestone(milestone)
            async with progress_lock:
                completed_count += 1
                if on_progress_callback is not None:
                    progress = MilestoneSubjobProgress(
                        milestone_sequence=milestone.sequence_order,
                        completed_count=completed_count,
                        total_count=len(sorted_milestones),
                        from_checkpoint=result[0].from_checkpoint,
                    )
                    maybe_coro = on_progress_callback(progress)
                    if asyncio.iscoroutine(maybe_coro):
                        await maybe_coro
            return result

        t_llm_start = active_clock.now_fn()
        raw_milestone_results = await run_dynamic_subjob_pool(
            items=pending_milestones,
            worker_count=min(len(pending_milestones), subjob_concurrency)
            if pending_milestones
            else 0,
            run_one=_run_and_report,
            priority=lambda m: len(batches_by_mid[m.id]),
            budget_clock=active_clock,
        )
        active_clock.llm_elapsed_seconds = max(0.0, active_clock.now_fn() - t_llm_start)

        first_failure: BaseException | None = None
        first_failed_milestone: Milestone | None = None
        for milestone, res in zip(pending_milestones, raw_milestone_results, strict=True):
            if isinstance(res, asyncio.CancelledError):
                raise res
            if isinstance(res, BaseException):
                if first_failure is None:
                    first_failed_milestone = milestone
                    first_failure = res
            else:
                milestone_results.append(res)

        if first_failure is not None:
            if isinstance(first_failure, TimeoutError):
                completed_milestones = len(milestone_results)
                total_milestones = len(sorted_milestones)
                resumable = (
                    (completed_milestones > 0 or any_batch_checkpoint_saved)
                    and effective_cp_store is not None
                    and bool(getattr(effective_cp_store, "is_durable", False))
                )
                failed_seq = (
                    first_failed_milestone.sequence_order
                    if first_failed_milestone is not None
                    else None
                )
                resolved_err_cat = resolve_observable_error_category(first_failure)
                prefetch_ms = int(round(active_clock.prefetch_elapsed_seconds * 1000))
                granted_s = (
                    granted_timeout_by_milestone_id.get(first_failed_milestone.id)
                    if first_failed_milestone is not None
                    else None
                )
                msg = str(first_failure).strip() or (
                    f"Milestone-scoped decomposition timed out for milestone #{failed_seq}"
                )
                logger.warning(
                    "milestone_decomposition_budget_summary",
                    extra={
                        **active_clock.to_telemetry_dict(),
                        "timeout_granted_s": round(granted_s, 3) if granted_s is not None else None,
                        "error_category": resolved_err_cat,
                        "completed_milestones": completed_milestones,
                        "total_milestones": total_milestones,
                        "failed_milestone_sequence": failed_seq,
                    },
                )
                raise MilestoneDecompositionTimeoutError(
                    msg,
                    completed_milestones=completed_milestones,
                    total_milestones=total_milestones,
                    failed_milestone_sequence=failed_seq,
                    resumable=resumable,
                    error_category=resolved_err_cat,
                    prefetch_elapsed_ms=prefetch_ms,
                    llm_timeout_granted_s=granted_s,
                ) from first_failure
            logger.warning(
                "milestone_decomposition_budget_summary",
                extra={
                    **active_clock.to_telemetry_dict(),
                    "timeout_granted_s": (
                        round(granted_timeout_by_milestone_id[first_failed_milestone.id], 3)
                        if first_failed_milestone is not None
                        and first_failed_milestone.id in granted_timeout_by_milestone_id
                        else None
                    ),
                    "error_category": resolve_observable_error_category(first_failure),
                    "completed_milestones": len(milestone_results),
                    "total_milestones": len(sorted_milestones),
                    "failed_milestone_sequence": (
                        first_failed_milestone.sequence_order
                        if first_failed_milestone is not None
                        else None
                    ),
                },
            )
            raise first_failure

        t_merge_start = active_clock.now_fn()
        if self._workflow_repo is not None:
            persisted_m_runs: set[UUID] = set()
            for _, buffered_wf in milestone_results:
                for run in buffered_wf.runs:
                    if run.id not in persisted_m_runs:
                        await self._workflow_repo.add_run(run)
                        persisted_m_runs.add(run.id)
                for step in buffered_wf.steps:
                    await self._workflow_repo.add_step(step)

        outcomes_by_mid: dict[UUID, MilestoneDecompositionOutcome] = {}
        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_thinking_tokens = 0
        all_retry_history: list[dict[str, Any]] = []
        all_pedagogy_advisories: list[str] = []
        max_attempts_used = 1

        for outcome, _ in milestone_results:
            outcomes_by_mid[outcome.milestone.id] = outcome
            total_prompt_tokens += outcome.prompt_tokens
            total_completion_tokens += outcome.completion_tokens
            total_thinking_tokens += outcome.thinking_tokens
            all_retry_history.extend(outcome.retry_history)
            all_pedagogy_advisories.extend(outcome.advisory_warnings)
            max_attempts_used = max(max_attempts_used, outcome.attempts_used)

        reconciled = reconcile_milestone_proposals(sorted_milestones, outcomes_by_mid)
        reconciled = replace(
            reconciled,
            tasks=fit_task_durations_to_window(
                reconciled.tasks,
                usual_window_minutes=usual_window_minutes,
            ),
        )
        global_coverage_violations = validate_task_coverage(reconciled.tasks, sorted_milestones)
        if global_coverage_violations:
            raise ProposalValidationGateError(
                message="Nội dung bài học sau khi tổng hợp chưa bao phủ đầy đủ các cột mốc. Vui lòng thử lại.",
                code="AI_SCHEMA_VALIDATION_ERROR",
                violations=[v.to_dict() for v in global_coverage_violations],
            )

        # Global-level pedagogy lint runs without a global retry loop; surface findings
        # as advisory_warnings so cross-milestone duplicates or balance drift never kill a
        # locally-validated job.
        global_pedagogy = lint_task_pedagogy(
            reconciled.tasks,
            sorted_milestones,
            memory_items=mem_items,
            concept_masteries=concept_masteries,
        )
        for violation in global_pedagogy.hard_violations:
            all_pedagogy_advisories.append(
                f"Lưu ý về trình tự và cân bằng bài học: {violation.suggested_fix}"
            )
        all_pedagogy_advisories.extend(global_pedagogy.advisory_warnings)
        all_pedagogy_advisories = list(dict.fromkeys(all_pedagogy_advisories))

        milestone_order_map = {str(m.id): m.sequence_order for m in sorted_milestones}
        soft_pacing_v2_enabled = bool(
            getattr(settings, "spatio_temporal_v2_soft_pacing_enabled", True)
        )
        soft_end_buffer_ratio = float(
            getattr(settings, "spatio_temporal_soft_end_buffer_ratio", 0.12)
        )
        soft_max_consecutive_days = int(
            getattr(settings, "spatio_temporal_soft_max_consecutive_days", 5)
        )

        def _schedule(tasks: list[dict[str, Any]]) -> ScheduleAllocationResult:
            return SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
                tasks,
                availability,
                start_date=effective_start_date,
                target_date=roadmap.target_date,
                dependencies=reconciled.dependencies,
                existing_tasks=existing_tasks,
                milestone_order_map=milestone_order_map,
                preferred_session_minutes=opt_session_minutes,
                estimation_bias_beta=float(
                    getattr(learner_profile, "estimation_bias_beta", 1.0) or 1.0
                ),
                peak_productivity_slots=getattr(learner_profile, "peak_productivity_slots", ()),
                daily_workload_cap_minutes=daily_workload_cap_minutes,
                buffer_minutes_per_week=buffer_minutes_per_week,
                soft_pacing_v2_enabled=soft_pacing_v2_enabled,
                end_buffer_ratio=soft_end_buffer_ratio,
                max_consecutive_study_days=soft_max_consecutive_days,
            )

        alloc_res = _schedule(reconciled.tasks)
        if alloc_res.unscheduled_diagnostics:
            # Lengths that do not fill the learner's day push the last tasks past the deadline.
            retry = _schedule(
                round_durations_to_half_hours(
                    reconciled.tasks,
                    fixed_task_ids={
                        str(task.get("task_id"))
                        for task in reconciled.tasks
                        if NonSplittableTaskClassifier.is_non_splittable(task)
                    },
                )
            )
            if len(retry.unscheduled_diagnostics) < len(alloc_res.unscheduled_diagnostics):
                alloc_res = retry

        merged_proposal: dict[str, Any] = {
            "tasks": alloc_res.tasks,
            "dependencies": reconciled.dependencies,
            "schedule_blocks": alloc_res.schedule_blocks,
            "feasibility_verdict": alloc_res.feasibility_verdict,
            "unscheduled_diagnostics": [d.to_dict() for d in alloc_res.unscheduled_diagnostics],
        }

        has_unscheduled = any(
            isinstance(t, dict) and safe_parse_iso_date(t.get("scheduled_date")) is None
            for t in alloc_res.tasks
        )
        allow_unscheduled_in_gate = False
        attempt_avail_mins: int | None = None
        attempt_completeness: ScheduleCompletenessStatus | None = None
        if has_unscheduled:
            avail_mins = SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
                availability,
                start_date=effective_start_date,
                target_date=roadmap.target_date,
                existing_tasks=existing_tasks,
                daily_workload_cap_minutes=daily_workload_cap_minutes,
            )
            attempt_avail_mins = avail_mins
            req_mins = sum(
                _safe_minutes(t.get("estimated_minutes"))
                for t in alloc_res.tasks
                if isinstance(t, dict)
            )
            merged_proposal["_capacity_overflow"] = {
                "available_minutes": avail_mins,
                "required_minutes": req_mins,
                "target_date": roadmap.target_date.isoformat() if roadmap.target_date else "N/A",
            }
            dict_tasks = [t for t in alloc_res.tasks if isinstance(t, dict)]
            scheduled_count = sum(
                1 for t in dict_tasks if safe_parse_iso_date(t.get("scheduled_date")) is not None
            )
            unscheduled_count = len(dict_tasks) - scheduled_count
            feasibility_assessment = assess_schedule_feasibility(
                dict_tasks,
                available_minutes=avail_mins,
            )
            has_blocks = isinstance(alloc_res.schedule_blocks, list) and any(
                isinstance(b, dict) for b in alloc_res.schedule_blocks
            )
            all_scheduled_have_times = scheduled_count > 0 and all(
                safe_parse_iso_datetime(t.get("scheduled_start")) is not None
                and safe_parse_iso_datetime(t.get("scheduled_end")) is not None
                for t in dict_tasks
                if safe_parse_iso_date(t.get("scheduled_date")) is not None
            )
            attempt_completeness = classify_schedule_completeness(
                total_tasks=len(dict_tasks),
                scheduled_tasks_count=scheduled_count,
                unscheduled_tasks_count=unscheduled_count,
                available_minutes=avail_mins,
                schedulable_ratio=feasibility_assessment.schedulable_ratio,
                feasibility_verdict=alloc_res.feasibility_verdict,
                has_schedule_blocks=has_blocks,
                all_scheduled_have_block_times=all_scheduled_have_times,
                allow_partial_schedule=allow_partial_schedule,
            )
            if attempt_completeness == "INFEASIBLE":
                if allow_partial_schedule:
                    raise PlanInfeasibleError(feasibility_assessment.schedulable_ratio)
                raise ProposalValidationGateError(
                    message=(
                        "Đề xuất lịch học không khả thi với quỹ thời gian rảnh hiện tại "
                        f"(tỉ lệ xếp lịch {feasibility_assessment.schedulable_ratio:.0%})."
                    ),
                    code="AI_SCHEMA_VALIDATION_ERROR",
                )
            if attempt_completeness == "UNDETERMINED":
                raise ProposalValidationGateError(
                    message="Đề xuất lịch học chưa hoàn chỉnh nên chưa thể lưu. Vui lòng thử lại.",
                    code="AI_SCHEMA_VALIDATION_ERROR",
                )
            if attempt_completeness == "PARTIAL":
                allow_unscheduled_in_gate = True

        orchestrator = ProposalValidationGateOrchestrator(
            llm_provider=self._llm,
            enable_tier3_judge=self._enable_tier3_judge,
            tier3_timeout_seconds=self._tier3_timeout_seconds,
            workflow_repo=self._workflow_repo,
            user_id=self._user_id,
            goal_id=self._goal_id,
            roadmap_id=self._roadmap_id,
        )
        valid_mids: set[UUID | str] = {m.id for m in sorted_milestones}
        tier1_violations = orchestrator.run_tier1_gate(
            merged_proposal,
            valid_milestone_ids=valid_mids,
            is_ai_generated=True,
            allow_unscheduled_tasks=allow_unscheduled_in_gate,
        )
        tier2_violations, soft_warnings = orchestrator.run_tier2_gate(
            merged_proposal,
            availability=availability,
            existing_tasks=existing_tasks,
            current_roadmap_target_date=roadmap.target_date,
            allow_unscheduled_tasks=allow_unscheduled_in_gate,
        )
        deterministic_violations = [*tier1_violations, *tier2_violations]
        if deterministic_violations:
            raise ProposalValidationGateError(
                message=(
                    "Đề xuất lịch học sau khi tổng hợp chưa đáp ứng các ràng buộc về "
                    "thời gian rảnh hoặc thứ tự bài học. Vui lòng thử lại."
                ),
                code="AI_SCHEMA_VALIDATION_ERROR",
                violations=[v.to_dict() for v in deterministic_violations],
            )

        def _guard_before_return() -> None:
            active_clock.merge_validate_elapsed_seconds = max(
                0.0, active_clock.now_fn() - t_merge_start
            )
            try:
                active_clock.assert_can_persist()
            except TimeoutError as budget_exc:
                completed_milestones = len(milestone_results)
                total_milestones = len(sorted_milestones)
                resumable = (
                    completed_milestones > 0
                    and effective_cp_store is not None
                    and bool(getattr(effective_cp_store, "is_durable", False))
                )
                err_cat = resolve_observable_error_category(budget_exc)
                prefetch_ms = int(round(active_clock.prefetch_elapsed_seconds * 1000))
                logger.warning(
                    "milestone_decomposition_budget_summary",
                    extra={
                        **active_clock.to_telemetry_dict(),
                        "timeout_granted_s": None,
                        "error_category": err_cat,
                        "completed_milestones": completed_milestones,
                        "total_milestones": total_milestones,
                        "failed_milestone_sequence": None,
                    },
                )
                raise MilestoneDecompositionTimeoutError(
                    str(budget_exc),
                    completed_milestones=completed_milestones,
                    total_milestones=total_milestones,
                    failed_milestone_sequence=None,
                    resumable=resumable,
                    error_category=err_cat,
                    prefetch_elapsed_ms=prefetch_ms,
                    llm_timeout_granted_s=None,
                ) from budget_exc
            logger.info(
                "milestone_decomposition_budget_summary",
                extra={
                    **active_clock.to_telemetry_dict(),
                    "timeout_granted_s": (
                        round(max(granted_timeout_by_milestone_id.values()), 3)
                        if granted_timeout_by_milestone_id
                        else None
                    ),
                    "error_category": None,
                    "completed_milestones": len(milestone_results),
                    "total_milestones": len(sorted_milestones),
                },
            )

        if not self._enable_tier3_judge:
            _guard_before_return()
            return orchestrator._build_valid_gate_result(
                merged_proposal,
                soft_warnings=soft_warnings,
                judge_skipped=True,
                score=None,
                advisories=list(all_pedagogy_advisories),
                judge_status="SKIPPED",
                prompt_tokens=total_prompt_tokens,
                completion_tokens=total_completion_tokens,
                thinking_tokens=total_thinking_tokens,
                attempts_used=max_attempts_used,
                retry_history=tuple(all_retry_history),
                available_minutes=attempt_avail_mins,
                schedule_completeness_status=attempt_completeness,
                allow_partial_schedule=allow_partial_schedule,
            )

        remaining_budget = max(0.0, active_clock.remaining_seconds())
        min_judge_remaining = float(getattr(settings, "ai_min_judge_remaining_seconds", 3.0))
        goal_title = goal.title if goal is not None else roadmap.title
        milestone_summary = json.dumps(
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
                for m in sorted_milestones
            ],
            ensure_ascii=False,
        )
        judge_step_records: list[tuple[WorkflowRun, WorkflowStepExecution]] = []

        async def _run_judge_coro() -> Tier3JudgeOutcome:
            dynamic_judge_cap = min(
                float(
                    self._tier3_timeout_seconds
                    if self._tier3_timeout_seconds is not None
                    else getattr(
                        settings,
                        "tier3_judge_timeout_seconds",
                        TIER3_JUDGE_TIMEOUT_SECONDS,
                    )
                ),
                remaining_budget,
            )
            return await execute_tier3_pedagogical_judge(
                self._llm,
                merged_proposal,
                enable_tier3_judge=self._enable_tier3_judge,
                tier3_timeout_seconds=dynamic_judge_cap,
                min_judge_remaining_seconds=min_judge_remaining,
                goal_title=goal_title,
                learner_level=prior_knowledge,
                milestone_summary=milestone_summary,
                milestones_metadata=sorted_milestones,
                remaining_budget_seconds=remaining_budget,
                workflow_repo=None,
                step_records_out=judge_step_records,
                user_id=self._user_id,
                goal_id=self._goal_id,
                roadmap_id=self._roadmap_id,
                quota=self._quota,
            )

        judge_outcome = await _run_judge_coro()

        if self._workflow_repo is not None:
            persisted_runs: set[UUID] = set()
            for run, step in judge_step_records:
                if run.id not in persisted_runs:
                    await self._workflow_repo.add_run(run)
                    persisted_runs.add(run.id)
                await self._workflow_repo.add_step(step)

        total_prompt_tokens += judge_outcome.prompt_tokens
        total_completion_tokens += judge_outcome.completion_tokens
        total_thinking_tokens += judge_outcome.thinking_tokens

        _guard_before_return()
        return orchestrator._build_valid_gate_result(
            merged_proposal,
            soft_warnings=soft_warnings,
            judge_skipped=judge_outcome.judge_skipped,
            score=judge_outcome.pedagogical_score,
            advisories=[*all_pedagogy_advisories, *judge_outcome.advisory_warnings],
            judge_status=judge_outcome.judge_status,
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            thinking_tokens=total_thinking_tokens,
            attempts_used=max_attempts_used,
            retry_history=tuple(all_retry_history),
            available_minutes=attempt_avail_mins,
            schedule_completeness_status=attempt_completeness,
            allow_partial_schedule=allow_partial_schedule,
        )

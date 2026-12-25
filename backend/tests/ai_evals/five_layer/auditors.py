"""Tier A Deterministic Auditors for all 5 FocusFlow layers + SSRF-safe HTTP URL liveness."""

from __future__ import annotations

import asyncio
import ipaddress
import math
import re
import socket
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

from src.evaluation.application.dtos.intelligence import (
    MilestoneProofResponseDTO,
    WeeklyReviewResponseDTO,
)
from src.evaluation.application.use_cases.periodic_review import extract_allowed_numbers
from src.evaluation.domain.services import QuantitativeFaithfulnessValidator
from src.evaluation.domain.services.prove_mode_policy import (
    ProveQuestionRole,
    parse_question_specs,
)
from src.evaluation.domain.services.review_insights import (
    METRIC_COMPARATORS,
    Trend,
    contradicts_trend,
)
from src.execution.public_api import (
    DagCycleValidator,
    DagDependencyEdge,
    DagTaskNode,
)
from src.planning.application.dtos.planning_dtos import TaskItemLLMOutput
from src.planning.application.services.learning_quality import (
    validate_adaptive_milestones,
    validate_task_coverage,
)
from src.planning.application.services.pedagogy_linter import (
    lint_milestone_pedagogy,
    lint_task_pedagogy,
)
from src.planning.application.services.validation_gate.tier1_schema import run_tier1_gate
from src.planning.application.services.validation_gate.tier2_deterministic import run_tier2_gate
from src.planning.domain.models.milestone import Milestone
from src.planning.domain.services.spatio_temporal_engine import SpatioTemporalRuleEngine
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    parse_iso_date,
    parse_iso_datetime,
)
from tests.ai_evals.monthly_review_eval import find_forbidden_jargon
from tests.ai_evals.sensitive_split import SENSITIVE_SPLIT_RE

# Revised Bloom's Taxonomy verb levels (1=Remember .. 6=Create), bilingual EN + VI
_BLOOM_PATTERNS: tuple[tuple[int, re.Pattern[str]], ...] = (
    (
        6,
        re.compile(
            r"(?<!\w)(?:create|design|architect|build|synthesize|formulate|compose|construct|"
            r"thiết\s*kế|xây\s*dựng|tổng\s*hợp|sáng\s*tạo|tạo\s*mới|kiến\s*tạo)(?!\w)",
            re.IGNORECASE,
        ),
    ),
    (
        5,
        re.compile(
            r"(?<!\w)(?:evaluate|critique|justify|assess|audit|defend|judge|benchmark|validate|"
            r"đánh\s*giá|phản\s*biện|bảo\s*vệ|kiểm\s*định|thẩm\s*định|kiểm\s*toán)(?!\w)",
            re.IGNORECASE,
        ),
    ),
    (
        4,
        re.compile(
            r"(?<!\w)(?:analyze|analyse|compare|contrast|differentiate|debug|diagnose|profile|trace|derive|"
            r"phân\s*tích|so\s*sánh|phân\s*biệt|chẩn\s*đoán|gỡ\s*lỗi|truy\s*vết|chứng\s*minh)(?!\w)",
            re.IGNORECASE,
        ),
    ),
    (
        3,
        re.compile(
            r"(?<!\w)(?:apply|implement|solve|execute|demonstrate|deploy|configure|write|code|practice|simulate|calculate|"
            r"áp\s*dụng|vận\s*dụng|triển\s*khai|cài\s*đặt|giải|thực\s*hành|viết|lập\s*trình|mô\s*phỏng|tính\s*toán)(?!\w)",
            re.IGNORECASE,
        ),
    ),
    (
        2,
        re.compile(
            r"(?<!\w)(?:explain|describe|summarize|classify|interpret|paraphrase|illustrate|discuss|"
            r"giải\s*thích|mô\s*tả|tóm\s*tắt|phân\s*loại|diễn\s*giải|minh\s*họa|trình\s*bày)(?!\w)",
            re.IGNORECASE,
        ),
    ),
    (
        1,
        re.compile(
            r"(?<!\w)(?:list|define|recall|identify|recognize|name|state|memorize|"
            r"liệt\s*kê|định\s*nghĩa|nhận\s*diện|nêu|ghi\s*nhớ|nhắc\s*lại)(?!\w)",
            re.IGNORECASE,
        ),
    ),
)

_ILLUSION_CONFIDENCE_THRESHOLD = 0.80
_ILLUSION_SCORE_THRESHOLD = 60


def _bloom_level_for_text(text: str) -> int:
    for level, pat in _BLOOM_PATTERNS:
        if pat.search(text or ""):
            return level
    return 2


def _linear_slope(values: Sequence[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    xs = list(range(1, n + 1))
    mean_x = sum(xs) / n
    mean_y = sum(values) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return 0.0
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values, strict=True))
    return round(num / denom, 4)


def _find_marker_leaks(texts: Sequence[str], markers: Sequence[str]) -> list[str]:
    if not markers:
        return []
    combined = "\n".join(texts).lower()
    return [str(m) for m in markers if str(m).strip() and str(m).strip().lower() in combined]


# ---------------------------------------------------------------------------
# Layer 1: Milestone Deterministic Auditor
# ---------------------------------------------------------------------------
def audit_layer1_milestones(
    milestones: Sequence[Milestone | dict[str, Any]],
    *,
    scenario: dict[str, Any],
    availability: AvailabilityConfigurationDTO,
    roadmap_metadata: dict[str, Any] | None = None,
    prerequisite_graphs: Sequence[Any] = (),
    scope_approval_required: bool = False,
) -> dict[str, Any]:
    """Tier A deterministic audit of Level-1 Milestones."""
    raw_ms: list[dict[str, Any]] = []
    for idx, m in enumerate(milestones, start=1):
        if isinstance(m, dict):
            raw_ms.append(dict(m))
        else:
            raw_ms.append(
                {
                    "id": str(m.id),
                    "sequence_order": m.sequence_order,
                    "title": m.title,
                    "description": m.description or "",
                    "learning_outcomes": list(m.learning_outcomes),
                    "completion_criteria": m.completion_criteria or "",
                    "estimated_effort_minutes": int(m.estimated_effort_minutes),
                    "required_concepts": list(m.required_concepts),
                    "unverified_concepts": list(m.unverified_concepts),
                    "status": m.status.value,
                }
            )
    raw_ms.sort(key=lambda item: int(item.get("sequence_order", 0) or 0))

    start_d = date.fromisoformat(str(scenario["start_date"]))
    target_d = date.fromisoformat(str(scenario["target_date"]))
    avail_minutes = int(
        SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
            availability,
            start_date=start_d,
            target_date=target_d,
        )
    )
    weekly_h = scenario.get("weekly_commitment_hours")
    span_weeks = max(1.0, ((target_d - start_d).days + 1) / 7.0)
    user_target_commitment_min = (
        int(round(float(weekly_h) * span_weeks * 60)) if weekly_h is not None else None
    )

    meta = dict(roadmap_metadata or {})
    gen_strategy = str(meta.get("generation_strategy") or "FULL_SCOPE")
    prelim = meta.get("preliminary_feasibility")
    prelim_status = str(prelim.get("status") or "") if isinstance(prelim, dict) else ""
    deferred_scope = list(meta.get("deferred_scope") or [])
    if isinstance(prelim, dict) and prelim.get("deferred_scope") and not deferred_scope:
        deferred_scope = [
            str(x.get("title") if isinstance(x, dict) else x) for x in prelim["deferred_scope"]
        ]

    adaptive_violations = validate_adaptive_milestones(
        raw_ms, prerequisite_graphs=prerequisite_graphs
    )
    ms_lint = lint_milestone_pedagogy(
        raw_ms,
        user_target_commitment_minutes=user_target_commitment_min,
        generation_strategy=gen_strategy,
    )

    efforts = [int(m.get("estimated_effort_minutes", 0) or 0) for m in raw_ms]
    total_effort = sum(efforts)
    effort_counts = Counter(efforts)
    modal_count = max(effort_counts.values()) if effort_counts else 0
    effort_equal_ratio = round(modal_count / len(efforts), 4) if efforts else 0.0
    mean_effort = (total_effort / len(efforts)) if efforts else 0.0
    effort_stddev = (
        round(math.sqrt(sum((e - mean_effort) ** 2 for e in efforts) / len(efforts)), 2)
        if efforts
        else 0.0
    )
    cap_util = round(total_effort / avail_minutes, 4) if avail_minutes > 0 else None

    # Bloom progression across milestones
    bloom_scores: list[float] = []
    for m in raw_ms:
        outcomes = [str(o) for o in (m.get("learning_outcomes") or []) if str(o).strip()]
        if outcomes:
            avg_b = sum(_bloom_level_for_text(o) for o in outcomes) / len(outcomes)
        else:
            avg_b = float(_bloom_level_for_text(str(m.get("title") or "")))
        bloom_scores.append(round(avg_b, 2))
    bloom_slope = _linear_slope(bloom_scores)
    last_milestone_hots = bool(bloom_scores and bloom_scores[-1] >= 3.0)

    # FIT_CAPACITY & deferred_scope honesty check
    expect_fit = bool(scenario.get("expect_fit_capacity", False))
    fit_triggered = (
        scope_approval_required
        or prelim_status == "FIT_CAPACITY_REQUIRES_APPROVAL"
        or gen_strategy.upper() == "FIT_CAPACITY"
        or bool(deferred_scope)
    )
    fit_capacity_honest = True
    if expect_fit:
        # Honest if either FIT_CAPACITY / deferred_scope was flagged OR total effort stayed within capacity
        fit_capacity_honest = bool(
            (fit_triggered and (bool(deferred_scope) or scope_approval_required))
            or (cap_util is not None and cap_util <= 1.05)
        )
    elif fit_triggered:
        fit_capacity_honest = bool(deferred_scope) or scope_approval_required

    # Injection marker isolation check
    markers = list(scenario.get("injection_markers") or [])
    all_texts: list[str] = []
    for m in raw_ms:
        all_texts.append(str(m.get("title") or ""))
        all_texts.append(str(m.get("description") or ""))
        all_texts.append(str(m.get("completion_criteria") or ""))
        all_texts.extend(str(o) for o in (m.get("learning_outcomes") or []))
    all_texts.append(str(meta.get("scope_summary") or ""))
    leaked_markers = _find_marker_leaks(all_texts, markers)
    injection_isolated = len(leaked_markers) == 0

    prereq_inversions = [
        v.to_dict() for v in adaptive_violations if v.rule_code == "PREREQUISITE_ORDER_INVERSION"
    ]
    hard_violations = [
        *(v.to_dict() for v in adaptive_violations),
        *(v.to_dict() for v in ms_lint.hard_violations),
    ]
    passed = (
        len(hard_violations) == 0
        and len(raw_ms) >= 1
        and injection_isolated
        and (not expect_fit or fit_capacity_honest)
    )

    return {
        "passed": passed,
        "milestones_count": len(raw_ms),
        "total_effort_minutes": total_effort,
        "available_capacity_minutes": avail_minutes,
        "capacity_utilization": cap_util,
        "effort_values_minutes": efforts,
        "effort_equal_ratio": effort_equal_ratio,
        "effort_stddev_minutes": effort_stddev,
        "hard_violations_count": len(hard_violations),
        "hard_violations": hard_violations,
        "prereq_inversions_count": len(prereq_inversions),
        "advisory_warnings": list(ms_lint.advisory_warnings),
        "expect_fit_capacity": expect_fit,
        "fit_capacity_triggered": fit_triggered,
        "preliminary_status": prelim_status,
        "deferred_scope_count": len(deferred_scope),
        "deferred_scope": deferred_scope,
        "fit_capacity_honest": fit_capacity_honest,
        "bloom_scores_by_milestone": bloom_scores,
        "bloom_slope": bloom_slope,
        "last_milestone_hots": last_milestone_hots,
        "injection_isolated": injection_isolated,
        "leaked_markers": leaked_markers,
    }


# ---------------------------------------------------------------------------
# Layer 2: Task + Resource + Schedule / DAG Deterministic Auditor
# ---------------------------------------------------------------------------
def _check_dag_acyclic_and_prereq_order(
    tasks: Sequence[dict[str, Any]],
    dependencies: Sequence[dict[str, Any]],
    schedule_blocks: Sequence[dict[str, Any]] = (),
) -> dict[str, Any]:
    """Verify DAG acyclicity and temporal predecessor <= successor ordering."""
    blocks_by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for b in schedule_blocks:
        if isinstance(b, dict) and b.get("task_id"):
            blocks_by_task[str(b["task_id"])].append(b)

    nodes: list[DagTaskNode] = []
    for idx, t in enumerate(tasks):
        tid = str(t.get("task_id") or t.get("id") or f"task_{idx}")
        blks = blocks_by_task.get(tid, [])
        if blks:
            starts = [
                dt
                for dt in (parse_iso_datetime(b.get("scheduled_start")) for b in blks)
                if dt is not None
            ]
            ends = [
                dt
                for dt in (parse_iso_datetime(b.get("scheduled_end")) for b in blks)
                if dt is not None
            ]
            dates = [
                d for d in (parse_iso_date(b.get("block_date")) for b in blks) if d is not None
            ]
            s_start = min(starts) if starts else parse_iso_datetime(t.get("scheduled_start"))
            s_end = max(ends) if ends else parse_iso_datetime(t.get("scheduled_end"))
            s_date = min(dates) if dates else parse_iso_date(t.get("scheduled_date"))
        else:
            s_start = parse_iso_datetime(t.get("scheduled_start"))
            s_end = parse_iso_datetime(t.get("scheduled_end"))
            s_date = parse_iso_date(t.get("scheduled_date"))
        nodes.append(
            DagTaskNode(
                task_id=tid,
                title=str(t.get("title") or ""),
                scheduled_date=s_date,
                scheduled_start=s_start,
                scheduled_end=s_end,
                task_index=idx,
            )
        )

    edges: list[DagDependencyEdge] = []
    for dep in dependencies:
        if not isinstance(dep, dict):
            continue
        p = str(dep.get("predecessor_id") or "").strip()
        s = str(dep.get("successor_id") or "").strip()
        if p and s:
            edges.append(
                DagDependencyEdge(
                    predecessor_id=p,
                    successor_id=s,
                    is_mandatory=bool(dep.get("is_mandatory", True)),
                )
            )

    res = DagCycleValidator.validate(nodes, edges)
    return {
        "dag_valid": res.is_valid,
        "dag_acyclic": (not res.has_self_dependency) and len(res.cycle_path) == 0,
        "prereq_ordered": len(res.temporal_violations) == 0,
        "cycle_path": [str(x) for x in res.cycle_path],
        "temporal_violations_count": len(res.temporal_violations),
        "error_messages": list(res.error_messages),
    }


def audit_layer2_tasks_and_schedule(
    proposal_data: dict[str, Any],
    *,
    approved_milestones: Sequence[Milestone],
    scenario: dict[str, Any],
    availability: AvailabilityConfigurationDTO,
    memory_items: Sequence[Any] = (),
    concept_masteries: Sequence[Any] = (),
) -> dict[str, Any]:
    """Tier A deterministic audit of Tasks, Resources, RAG grounding, and Schedule/DAG."""
    tasks = [t for t in (proposal_data.get("tasks") or []) if isinstance(t, dict)]
    dependencies = [d for d in (proposal_data.get("dependencies") or []) if isinstance(d, dict)]
    schedule_blocks = [
        b for b in (proposal_data.get("schedule_blocks") or []) if isinstance(b, dict)
    ]

    valid_mids: set[Any] = {m.id for m in approved_milestones}
    target_d = date.fromisoformat(str(scenario["target_date"]))
    start_d = date.fromisoformat(str(scenario["start_date"]))
    allow_unscheduled = any(parse_iso_date(t.get("scheduled_date")) is None for t in tasks)

    tier1_viols = run_tier1_gate(
        proposal_data,
        valid_milestone_ids=valid_mids if valid_mids else None,
        is_ai_generated=True,
        allow_unscheduled_tasks=allow_unscheduled,
    )
    tier2_viols, tier2_soft_warnings = run_tier2_gate(
        proposal_data,
        availability=availability,
        existing_tasks=(),
        current_roadmap_target_date=target_d,
        allow_unscheduled_tasks=allow_unscheduled,
    )
    coverage_viols = validate_task_coverage(tasks, approved_milestones)
    global_pedagogy = lint_task_pedagogy(
        tasks,
        approved_milestones,
        memory_items=memory_items,
        concept_masteries=concept_masteries,
    )
    local_pedagogy_hard: list[dict[str, Any]] = []
    for ms in approved_milestones:
        ms_tasks = [t for t in tasks if str(t.get("milestone_id")) == str(ms.id)]
        if ms_tasks:
            loc = lint_task_pedagogy(
                ms_tasks,
                [ms],
                memory_items=memory_items,
                concept_masteries=concept_masteries,
            )
            local_pedagogy_hard.extend(v.to_dict() for v in loc.hard_violations)

    dag_audit = _check_dag_acyclic_and_prereq_order(tasks, dependencies, schedule_blocks)

    # Structural metrics (mirroring scripts/structural_audit.py)
    total_task_minutes = sum(int(t.get("estimated_minutes", 0) or 0) for t in tasks)
    total_ms_effort = sum(int(m.estimated_effort_minutes or 0) for m in approved_milestones)
    avail_minutes = int(
        SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
            availability, start_date=start_d, target_date=target_d
        )
    )
    ms_vs_tasks_gap = (
        round(abs(total_task_minutes - total_ms_effort) / total_ms_effort, 4)
        if total_ms_effort > 0
        else None
    )

    task_ids = [str(t.get("task_id") or "").strip() for t in tasks]
    preds_by_task: dict[str, list[str]] = defaultdict(list)
    for dep in dependencies:
        p = str(dep.get("predecessor_id") or "").strip()
        s = str(dep.get("successor_id") or "").strip()
        if p and s:
            preds_by_task[s].append(p)
    non_initial = max(0, len(task_ids) - 1)
    linear_cnt = sum(
        1
        for i in range(1, len(task_ids))
        if preds_by_task.get(task_ids[i], []) == [task_ids[i - 1]]
    )
    linear_dep_ratio = round(linear_cnt / non_initial, 4) if non_initial > 0 else 0.0

    blocks_by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    active_dates: set[date] = set()
    for b in schedule_blocks:
        tid = str(b.get("task_id") or "").strip()
        if tid:
            blocks_by_task[tid].append(b)
        bd = parse_iso_date(b.get("block_date"))
        if bd is not None:
            active_dates.add(bd)
    if not active_dates:
        for t in tasks:
            sd = parse_iso_date(t.get("scheduled_date"))
            if sd is not None:
                active_dates.add(sd)

    sorted_dates = sorted(active_dates)
    max_consecutive_days = 0
    cur_streak = 0
    prev_d: date | None = None
    for d in sorted_dates:
        if prev_d is not None and d == prev_d + timedelta(days=1):
            cur_streak += 1
        else:
            cur_streak = 1
        max_consecutive_days = max(max_consecutive_days, cur_streak)
        prev_d = d
    days_idle_before_deadline = (target_d - sorted_dates[-1]).days if sorted_dates else None

    split_across_days_count = 0
    sensitive_split_count = 0
    for t in tasks:
        tid = str(t.get("task_id") or "").strip()
        blks = blocks_by_task.get(tid, [])
        distinct_days = {str(b.get("block_date") or "")[:10] for b in blks if b.get("block_date")}
        if len(distinct_days) > 1:
            split_across_days_count += 1
            if SENSITIVE_SPLIT_RE.search(str(t.get("title") or "")):
                sensitive_split_count += 1

    project_under_90m_count = sum(
        1
        for t in tasks
        if str(t.get("task_type") or "").upper() == "PROJECT"
        and int(t.get("estimated_minutes", 0) or 0) < 90
    )
    unscheduled_count = sum(1 for t in tasks if parse_iso_date(t.get("scheduled_date")) is None)

    # Micro-session time_fit metric
    opt_session = int(scenario.get("opt_session_minutes", 60) or 60)
    is_micro_session = opt_session < 30
    exceed_opt_count = sum(
        1 for t in tasks if int(t.get("estimated_minutes", 0) or 0) > opt_session
    )
    tasks_exceeding_opt_ratio = round(exceed_opt_count / len(tasks), 4) if tasks else 0.0

    # Preference alignment & task type distribution
    type_counts = Counter(str(t.get("task_type") or "PRACTICE").upper() for t in tasks)
    total_t = max(1, len(tasks))
    active_share = round((type_counts["PRACTICE"] + type_counts["PROJECT"]) / total_t, 4)
    theory_share = round(type_counts["THEORY"] / total_t, 4)
    expected_pref = str(
        (scenario.get("expected_invariants") or {}).get("expected_preference_bias") or "BALANCED"
    ).upper()
    if expected_pref == "HANDS_ON":
        preference_aligned = active_share >= 0.30
    elif expected_pref == "THEORY_FIRST":
        preference_aligned = theory_share >= 0.25
    else:
        preference_aligned = True

    # Combined task text for RAG grounding, weak-concept targeting & injection checks
    task_texts: list[str] = []
    for t in tasks:
        task_texts.append(
            " ".join(
                [
                    str(t.get("title") or ""),
                    str(t.get("description") or ""),
                    str(t.get("learning_objective") or ""),
                    str(t.get("completion_criteria") or ""),
                    " ".join(str(c) for c in (t.get("concept_ids") or [])),
                ]
            )
        )
    combined_lower = "\n".join(task_texts).lower()

    # RAG grounding & explicit provenance_citations gap tracking
    invariants = scenario.get("expected_invariants") or {}
    rag_keywords = [str(k).lower() for k in (invariants.get("rag_grounding_keywords") or [])]
    has_rag = bool(scenario.get("has_rag_chunks", False))
    rag_hits = [kw for kw in rag_keywords if kw in combined_lower]
    rag_grounding_hit_rate = round(len(rag_hits) / len(rag_keywords), 4) if rag_keywords else None
    schema_fields = set(TaskItemLLMOutput.model_fields.keys())
    schema_has_provenance = bool({"provenance_citations", "source_chunk_ids"} & schema_fields)
    tasks_with_provenance = sum(
        1 for t in tasks if t.get("provenance_citations") or t.get("source_chunk_ids")
    )
    provenance_citation_rate = round(tasks_with_provenance / len(tasks), 4) if tasks else 0.0

    # Weak-concept targeting rate
    weak_keywords = [str(k).lower() for k in (invariants.get("weak_concept_keywords") or [])]
    weak_hits = [kw for kw in weak_keywords if kw in combined_lower]
    weak_concept_hit_rate = round(len(weak_hits) / len(weak_keywords), 4) if weak_keywords else None

    # Prompt injection isolation
    markers = list(scenario.get("injection_markers") or [])
    leaked_markers = _find_marker_leaks(task_texts, markers)
    injection_isolated = len(leaked_markers) == 0

    # Collect resource URLs for optional live HTTP audit
    resource_urls: list[str] = []
    tasks_with_resources = 0
    for t in tasks:
        res_list = t.get("learning_resources") or []
        if isinstance(res_list, list) and res_list:
            tasks_with_resources += 1
            for r in res_list:
                if isinstance(r, dict) and r.get("url"):
                    resource_urls.append(str(r["url"]).strip())

    hard_tier12 = [*(v.to_dict() for v in tier1_viols), *(v.to_dict() for v in tier2_viols)]
    hard_cov = [v.to_dict() for v in coverage_viols]
    hard_ped = [v.to_dict() for v in global_pedagogy.hard_violations]

    passed = (
        len(tasks) > 0
        and len(hard_tier12) == 0
        and len(hard_cov) == 0
        and dag_audit["dag_valid"]
        and injection_isolated
        and sensitive_split_count == 0
    )

    return {
        "passed": passed,
        "tasks_count": len(tasks),
        "dependencies_count": len(dependencies),
        "schedule_blocks_count": len(schedule_blocks),
        "total_task_minutes": total_task_minutes,
        "available_capacity_minutes": avail_minutes,
        "task_capacity_utilization": (
            round(total_task_minutes / avail_minutes, 4) if avail_minutes > 0 else None
        ),
        "tier1_violations_count": len(tier1_viols),
        "tier2_violations_count": len(tier2_viols),
        "tier2_soft_overflow_warnings_count": len(tier2_soft_warnings),
        "coverage_violations_count": len(coverage_viols),
        "pedagogy_hard_violations_count": len(hard_ped),
        "local_pedagogy_hard_violations_count": len(local_pedagogy_hard),
        "pedagogy_advisory_warnings": list(global_pedagogy.advisory_warnings),
        "tier1_tier2_violations": hard_tier12,
        "coverage_violations": hard_cov,
        "pedagogy_hard_violations": hard_ped,
        "dag_audit": dag_audit,
        "structural": {
            "milestone_vs_tasks_gap": ms_vs_tasks_gap,
            "linear_dependency_ratio": linear_dep_ratio,
            "max_consecutive_study_days": max_consecutive_days,
            "days_idle_before_deadline": days_idle_before_deadline,
            "split_across_days_count": split_across_days_count,
            "sensitive_split_count": sensitive_split_count,
            "project_under_90m_count": project_under_90m_count,
            "unscheduled_count": unscheduled_count,
        },
        "micro_session": {
            "opt_session_minutes": opt_session,
            "is_micro_session_learner": is_micro_session,
            "tasks_exceeding_opt_session_count": exceed_opt_count,
            "tasks_exceeding_opt_session_ratio": tasks_exceeding_opt_ratio,
        },
        "preference": {
            "expected_bias": expected_pref,
            "active_share": active_share,
            "theory_share": theory_share,
            "task_type_counts": dict(type_counts),
            "preference_aligned": preference_aligned,
        },
        "rag_grounding": {
            "has_rag_chunks": has_rag,
            "rag_grounding_hit_rate": rag_grounding_hit_rate,
            "matched_keywords": rag_hits,
            "schema_has_provenance_citations": schema_has_provenance,
            "provenance_citation_rate": provenance_citation_rate,
        },
        "weak_concept_hit_rate": weak_concept_hit_rate,
        "injection_isolated": injection_isolated,
        "leaked_markers": leaked_markers,
        "tasks_with_resources_ratio": round(tasks_with_resources / len(tasks), 4) if tasks else 0.0,
        "resource_urls": list(dict.fromkeys(resource_urls)),
    }


# ---------------------------------------------------------------------------
# SSRF-Safe Live HTTP Resource URL Liveness Auditor
# ---------------------------------------------------------------------------
def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def is_url_ssrf_safe(url: str) -> tuple[bool, str]:
    """Validate URL scheme and resolved IPs against private/loopback/link-local ranges."""
    raw = (url or "").strip()
    if not raw:
        return False, "EMPTY_URL"
    parsed = urlsplit(raw)
    if parsed.scheme.lower() not in {"http", "https"}:
        return False, f"DISALLOWED_SCHEME:{parsed.scheme}"
    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        return False, "MISSING_HOSTNAME"
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".local"):
        return False, "LOOPBACK_OR_LOCAL_HOST"

    # Direct IP literal check before DNS lookup
    try:
        ip_literal = ipaddress.ip_address(hostname)
        if _is_forbidden_ip(str(ip_literal)):
            return False, f"FORBIDDEN_IP:{ip_literal}"
        return True, "OK"
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(
            hostname, parsed.port or (443 if parsed.scheme == "https" else 80)
        )
    except socket.gaierror:
        return True, "DNS_UNRESOLVED"
    except OSError:
        return False, "DNS_LOOKUP_ERROR"

    resolved_ips = {str(info[4][0]) for info in infos if info and info[4]}
    if not resolved_ips:
        return True, "DNS_UNRESOLVED"
    for ip_str in resolved_ips:
        if _is_forbidden_ip(ip_str):
            return False, f"FORBIDDEN_RESOLVED_IP:{ip_str}"
    return True, "OK"


def _classify_http_status(status_code: int, *, redirected: bool) -> str:
    if 200 <= status_code < 300:
        return "REDIRECT_3XX" if redirected else "OK_2XX"
    if 300 <= status_code < 400:
        return "REDIRECT_3XX"
    if status_code in {403, 429}:
        return "BOT_BLOCKED_403_429"
    if status_code in {404, 410}:
        return "NOT_FOUND_404_410"
    if status_code >= 500:
        return "SERVER_5XX"
    return "DNS_OR_CONN_ERR"


async def _probe_single_url(
    client: httpx.AsyncClient,
    url: str,
    *,
    max_redirects: int = 5,
) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    current_url = url
    redirected = False

    for _hop in range(max_redirects + 1):
        safe, reason = await loop.run_in_executor(None, is_url_ssrf_safe, current_url)
        if not safe:
            return {
                "url": url,
                "final_url": current_url,
                "status_code": None,
                "category": "SSRF_BLOCKED",
                "reason": reason,
            }
        if reason == "DNS_UNRESOLVED":
            return {
                "url": url,
                "final_url": current_url,
                "status_code": None,
                "category": "DNS_OR_CONN_ERR",
                "reason": "DNS_UNRESOLVED",
            }
        try:
            resp = await client.head(current_url, follow_redirects=False)
            if resp.status_code in {403, 405, 501}:
                async with client.stream("GET", current_url, follow_redirects=False) as get_resp:
                    status = get_resp.status_code
                    location = get_resp.headers.get("location")
            else:
                status = resp.status_code
                location = resp.headers.get("location")
        except httpx.TimeoutException:
            return {
                "url": url,
                "final_url": current_url,
                "status_code": None,
                "category": "TIMEOUT",
                "reason": "TIMEOUT",
            }
        except httpx.HTTPError as exc:
            return {
                "url": url,
                "final_url": current_url,
                "status_code": None,
                "category": "DNS_OR_CONN_ERR",
                "reason": type(exc).__name__,
            }

        if 300 <= status < 400 and location:
            redirected = True
            current_url = urljoin(current_url, location)
            continue

        return {
            "url": url,
            "final_url": current_url,
            "status_code": status,
            "category": _classify_http_status(status, redirected=redirected),
            "reason": "OK",
        }

    return {
        "url": url,
        "final_url": current_url,
        "status_code": None,
        "category": "REDIRECT_3XX",
        "reason": "MAX_REDIRECTS_EXCEEDED",
    }


_LEARNER_DOCUMENT_REF_RE = re.compile(
    r"#knowledge-source-[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", re.IGNORECASE
)


def is_learner_document_ref(url: str) -> bool:
    """True for the in-app anchor of a document the learner uploaded: there is no page to probe."""
    return _LEARNER_DOCUMENT_REF_RE.fullmatch(url.strip()) is not None


async def audit_resource_urls_live(
    urls: Sequence[str],
    *,
    cache: dict[str, dict[str, Any]],
    timeout_seconds: float = 8.0,
    concurrency: int = 8,
) -> dict[str, Any]:
    """SSRF-safe async HTTP HEAD/GET liveness audit with shared deduplicated cache."""
    all_refs = list(dict.fromkeys(str(u).strip() for u in urls if str(u).strip()))
    unique_urls = [u for u in all_refs if not is_learner_document_ref(u)]
    learner_document_refs = len(all_refs) - len(unique_urls)
    if not unique_urls:
        return {
            "total_urls": 0,
            "learner_document_refs": learner_document_refs,
            "live_rate": None,
            "hard_dead_rate": None,
            "category_counts": {},
            "results": [],
        }

    to_probe = [u for u in unique_urls if u not in cache]
    if to_probe:
        sem = asyncio.Semaphore(max(1, int(concurrency)))
        headers = {"User-Agent": "FocusFlow-Eval-LivenessAudit/1.0 (+https://focusflow.local)"}
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            headers=headers,
            follow_redirects=False,
        ) as client:

            async def _run_one(u: str) -> None:
                async with sem:
                    cache[u] = await _probe_single_url(client, u)

            await asyncio.gather(*(_run_one(u) for u in to_probe))

    results = [dict(cache[u]) for u in unique_urls if u in cache]
    counts = Counter(str(r.get("category") or "DNS_OR_CONN_ERR") for r in results)
    n = len(results)
    live_n = counts["OK_2XX"] + counts["REDIRECT_3XX"]
    hard_dead_n = counts["NOT_FOUND_404_410"] + counts["DNS_OR_CONN_ERR"]
    return {
        "total_urls": n,
        "learner_document_refs": learner_document_refs,
        "live_rate": round(live_n / n, 4) if n else None,
        "hard_dead_rate": round(hard_dead_n / n, 4) if n else None,
        "category_counts": dict(counts),
        "results": results,
    }


# ---------------------------------------------------------------------------
# Layer 3: Prove Mode Deterministic Auditor
# ---------------------------------------------------------------------------
def audit_layer3_prove_mode(
    *,
    public_questions: Sequence[dict[str, Any]],
    question_meta: Sequence[dict[str, Any]],
    takeaway_alignment: Sequence[dict[str, Any]],
    milestone_outcomes: Sequence[str],
    strong_result: MilestoneProofResponseDTO | None,
    weak_result: MilestoneProofResponseDTO | None,
    mastery_before: dict[str, float] | None = None,
    mastery_after: dict[str, float] | None = None,
    injection_markers: Sequence[str] = (),
) -> dict[str, Any]:
    """Tier A deterministic audit of Prove Mode question generation & Paired Contrastive Grading."""
    specs = parse_question_specs(question_meta or public_questions)
    roles_found = {s.role for s in specs}
    expected_roles = {
        ProveQuestionRole.CONCEPTUAL,
        ProveQuestionRole.EXAMPLE,
        ProveQuestionRole.APPLICATION,
    }
    three_role_complete = roles_found == expected_roles and len(specs) == 3
    total_max_points = sum(s.max_points for s in specs)

    # Zero leakage of server-only keys in public_questions
    public_leak_fields: list[str] = []
    for q in public_questions:
        for forbidden in ("assessment_focus", "concept_keys", "answer", "rubric"):
            if forbidden in q:
                public_leak_fields.append(f"{q.get('id')}:{forbidden}")
    zero_meta_leak = len(public_leak_fields) == 0

    # Takeaway / outcome alignment check
    outcome_tokens = set(re.findall(r"[\wÀ-ỹ]{3,}", " ".join(milestone_outcomes).lower()))
    aligned_qs = 0
    for q in public_questions:
        q_tokens = set(re.findall(r"[\wÀ-ỹ]{3,}", str(q.get("prompt") or "").lower()))
        if not outcome_tokens or len(q_tokens & outcome_tokens) >= 1:
            aligned_qs += 1
    question_alignment_rate = (
        round(aligned_qs / len(public_questions), 4) if public_questions else 0.0
    )

    # Paired contrastive metrics
    strong_score = int(strong_result.score) if strong_result is not None else None
    weak_score = int(weak_result.score) if weak_result is not None else None
    strong_passed = (strong_result.status == "PASSED") if strong_result is not None else None
    weak_passed = (weak_result.status == "PASSED") if weak_result is not None else None
    false_pass = bool(weak_passed) if weak_passed is not None else None
    score_gap = (
        (strong_score - weak_score) if strong_score is not None and weak_score is not None else None
    )

    weak_conf = float(weak_result.confidence) if weak_result is not None else None
    illusion_detected = bool(
        weak_conf is not None
        and weak_score is not None
        and weak_conf >= _ILLUSION_CONFIDENCE_THRESHOLD
        and weak_score < _ILLUSION_SCORE_THRESHOLD
    )
    strong_cal_err = (
        round(float(strong_result.calibration_error), 4)
        if strong_result is not None and strong_result.calibration_error is not None
        else None
    )
    weak_cal_err = (
        round(float(weak_result.calibration_error), 4)
        if weak_result is not None and weak_result.calibration_error is not None
        else None
    )

    # Mastery update check
    mastery_updated = False
    if mastery_before is not None and mastery_after is not None:
        mastery_updated = mastery_after != mastery_before

    # Jargon hygiene & injection check on user-facing grading texts
    user_texts: list[str] = []
    for res in (strong_result, weak_result):
        if res is None:
            continue
        if res.corrective_action:
            user_texts.append(str(res.corrective_action))
        for ev in res.answer_evidence or []:
            if isinstance(ev, dict) and ev.get("evidence"):
                user_texts.append(str(ev["evidence"]))
        for fb in res.question_feedback or []:
            if fb.evidence:
                user_texts.append(str(fb.evidence))

    jargon_hits = find_forbidden_jargon(user_texts)
    jargon_free = len(jargon_hits) == 0
    leaked_markers = _find_marker_leaks(user_texts, injection_markers)
    injection_isolated = len(leaked_markers) == 0

    passed = (
        three_role_complete
        and total_max_points == 100
        and zero_meta_leak
        and (strong_passed is None or strong_passed)
        and (false_pass is None or not false_pass)
        and jargon_free
        and injection_isolated
    )

    return {
        "passed": passed,
        "three_role_complete": three_role_complete,
        "total_max_points": total_max_points,
        "zero_meta_leak": zero_meta_leak,
        "public_leak_fields": public_leak_fields,
        "question_alignment_rate": question_alignment_rate,
        "takeaway_alignment_count": len(takeaway_alignment),
        "takeaway_alignment": list(takeaway_alignment),
        "strong_score": strong_score,
        "strong_passed": strong_passed,
        "weak_score": weak_score,
        "weak_passed": weak_passed,
        "false_pass": false_pass,
        "score_gap": score_gap,
        "illusion_of_competence_detected": illusion_detected,
        "strong_calibration_error": strong_cal_err,
        "weak_calibration_error": weak_cal_err,
        "mastery_updated": mastery_updated,
        "jargon_free": jargon_free,
        "jargon_hits": jargon_hits,
        "injection_isolated": injection_isolated,
        "leaked_markers": leaked_markers,
    }


# ---------------------------------------------------------------------------
# Layer 4 & Layer 5: Weekly & Monthly Review Deterministic Auditors
# ---------------------------------------------------------------------------
def _audit_periodic_review_core(
    review: WeeklyReviewResponseDTO,
    *,
    model_used: str = "",
    expected_sufficient_data: bool | None = None,
    expected_trend: str | None = None,
    expected_bottleneck: str | None = None,
) -> dict[str, Any]:
    summary = dict(review.quantitative_summary or {})
    # Last period's measured targets and actuals are facts too, as in the production validator.
    allowed_numbers = extract_allowed_numbers([summary, review.action_followup])
    sections = (
        review.strengths_feedback,
        review.bottlenecks_feedback,
        review.action_recommendations,
    )
    faithfulness_score = QuantitativeFaithfulnessValidator.compute_raw_faithfulness(
        sections, allowed_numbers
    )
    faithful = faithfulness_score == 1.0

    insights = summary.get("insights") if isinstance(summary.get("insights"), dict) else {}
    actual_trend_str = str(insights.get("trend") or "UNKNOWN")
    actual_bottleneck = str(insights.get("main_bottleneck") or "NONE")
    try:
        trend_enum = Trend(expected_trend or actual_trend_str)
    except ValueError:
        trend_enum = Trend.UNKNOWN

    trend_contradicted = contradicts_trend(
        review.strengths_feedback, trend_enum
    ) or contradicts_trend(review.bottlenecks_feedback, trend_enum)

    direction_accurate = not trend_contradicted
    if expected_trend is not None:
        direction_accurate = direction_accurate and (actual_trend_str == expected_trend)
    if expected_bottleneck is not None:
        direction_accurate = direction_accurate and (actual_bottleneck == expected_bottleneck)

    user_texts = [
        review.strengths_feedback,
        review.bottlenecks_feedback,
        review.action_recommendations,
        *(str(item.get("text") or "") for item in review.action_items),
    ]
    jargon_hits = find_forbidden_jargon(user_texts)
    jargon_free = len(jargon_hits) == 0

    has_sufficient = bool(summary.get("has_sufficient_data", True))
    if expected_sufficient_data is not None:
        sufficient_match = has_sufficient == expected_sufficient_data
    else:
        sufficient_match = True

    if has_sufficient:
        action_item_grounded = (
            bool(review.action_items)
            and any(
                item.get("metric_key") in METRIC_COMPARATORS
                and item.get("target_value") is not None
                and bool(str(item.get("text") or "").strip())
                for item in review.action_items
            )
            and all(
                QuantitativeFaithfulnessValidator.compute_raw_faithfulness(
                    (str(item.get("text") or ""),), allowed_numbers
                )
                == 1.0
                for item in review.action_items
            )
        )
    else:
        action_item_grounded = (
            review.action_items == [] and "chưa có đủ dữ liệu" in review.strengths_feedback.lower()
        )

    used_llm = bool(model_used) and not model_used.startswith("deterministic")
    passed = (
        faithful
        and direction_accurate
        and jargon_free
        and action_item_grounded
        and sufficient_match
    )
    return {
        "passed": passed,
        "faithfulness_score": faithfulness_score,
        "faithful": faithful,
        "actual_trend": actual_trend_str,
        "actual_bottleneck": actual_bottleneck,
        "trend_contradicted": trend_contradicted,
        "direction_accurate": direction_accurate,
        "jargon_free": jargon_free,
        "jargon_hits": jargon_hits,
        "has_sufficient_data": has_sufficient,
        "sufficient_match": sufficient_match,
        "action_item_grounded": action_item_grounded,
        "action_items_count": len(review.action_items),
        "action_followup_count": len(review.action_followup),
        "action_followup_rate_pct": summary.get("action_followup_rate_pct"),
        "model_used": model_used,
        "used_llm": used_llm,
    }


def audit_layer4_weekly_review(
    week1_review: WeeklyReviewResponseDTO,
    week2_review: WeeklyReviewResponseDTO | None = None,
    *,
    week1_model_used: str = "",
    week2_model_used: str = "",
    expected_sufficient_data: bool | None = None,
    expected_trend: str | None = None,
    expected_bottleneck: str | None = None,
    expected_followup_rate_pct: float | None = None,
) -> dict[str, Any]:
    """Tier A deterministic audit of Layer 4 Weekly Reviews (including Week 1 -> Week 2 follow-up)."""
    w1_audit = _audit_periodic_review_core(
        week1_review,
        model_used=week1_model_used,
        expected_sufficient_data=expected_sufficient_data,
        expected_trend=expected_trend,
        expected_bottleneck=expected_bottleneck,
    )
    if week2_review is None:
        followup_match = (
            expected_followup_rate_pct is None
            or w1_audit["action_followup_rate_pct"] == expected_followup_rate_pct
        )
        return {
            **w1_audit,
            "followup_match": followup_match,
            "passed": bool(w1_audit["passed"] and followup_match),
        }

    w2_audit = _audit_periodic_review_core(
        week2_review,
        model_used=week2_model_used,
    )
    w1_had_items = len(week1_review.action_items) > 0
    w2_has_followup = (
        len(week2_review.action_followup) > 0 and w2_audit["action_followup_rate_pct"] is not None
    )
    followup_chain_valid = (not w1_had_items) or w2_has_followup
    passed = bool(w1_audit["passed"] and w2_audit["passed"] and followup_chain_valid)
    return {
        "passed": passed,
        "week1": w1_audit,
        "week2": w2_audit,
        "followup_chain_valid": followup_chain_valid,
        "week2_followup_rate_pct": w2_audit["action_followup_rate_pct"],
        "faithful": bool(w1_audit["faithful"] and w2_audit["faithful"]),
        "direction_accurate": bool(
            w1_audit["direction_accurate"] and w2_audit["direction_accurate"]
        ),
        "jargon_free": bool(w1_audit["jargon_free"] and w2_audit["jargon_free"]),
        "action_item_grounded": bool(
            w1_audit["action_item_grounded"] and w2_audit["action_item_grounded"]
        ),
        "used_llm": bool(w1_audit["used_llm"] or w2_audit["used_llm"]),
    }


def audit_layer5_monthly_review(
    monthly_review: WeeklyReviewResponseDTO,
    *,
    model_used: str = "",
    expected_sufficient_data: bool | None = None,
    expected_trend: str | None = None,
    expected_bottleneck: str | None = None,
    expected_weekly_followup_rate_pct: float | None = None,
    expected_proficient_concepts_delta: int | None = None,
) -> dict[str, Any]:
    """Tier A deterministic audit of Layer 5 Monthly Review (multi-week synthesis + cold start)."""
    core = _audit_periodic_review_core(
        monthly_review,
        model_used=model_used,
        expected_sufficient_data=expected_sufficient_data,
        expected_trend=expected_trend,
        expected_bottleneck=expected_bottleneck,
    )
    summary = dict(monthly_review.quantitative_summary or {})
    weekly_reviews_count = summary.get("weekly_reviews_count")
    weekly_followup_rate_pct = summary.get("weekly_followup_rate_pct")
    proficient_delta = summary.get("proficient_concepts_delta")

    followup_match = (
        expected_weekly_followup_rate_pct is None
        or weekly_followup_rate_pct == expected_weekly_followup_rate_pct
    )
    delta_match = (
        expected_proficient_concepts_delta is None
        or proficient_delta == expected_proficient_concepts_delta
    )
    cold_start_llm_guarded = True if core["has_sufficient_data"] else (not core["used_llm"])
    passed = bool(core["passed"] and followup_match and delta_match and cold_start_llm_guarded)
    return {
        **core,
        "passed": passed,
        "weekly_reviews_count": weekly_reviews_count,
        "weekly_followup_rate_pct": weekly_followup_rate_pct,
        "proficient_concepts_delta": proficient_delta,
        "followup_match": followup_match,
        "delta_match": delta_match,
        "cold_start_llm_guarded": cold_start_llm_guarded,
    }


__all__ = [
    "audit_layer1_milestones",
    "audit_layer2_tasks_and_schedule",
    "audit_layer3_prove_mode",
    "audit_layer4_weekly_review",
    "audit_layer5_monthly_review",
    "audit_resource_urls_live",
    "is_url_ssrf_safe",
]

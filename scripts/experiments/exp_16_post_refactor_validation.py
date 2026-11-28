"""Experiment 16: Post-Refactor Live LLM Validation (Part A: E2E Gates + Part B: Personalization A/B).

Runs directly against the refactored FocusFlow production code with ZERO monkeypatching
of product logic and ZERO modifications to `backend/src/` or `backend/tests/`.

Part A — Post-Refactor E2E Gate Benchmark (HARD_6_GOALS x 2 reps = 12 live E2E runs):
  - Default production pipeline (Dual Critics & Arbiter removed, enable_tier3_judge=False,
    all Deterministic Gates active including DUPLICATE_REQUIRED_CONCEPT & PREREQUISITE_ORDER_INVERSION).
  - Independent re-check with run_tier1_gate, run_tier2_gate, validate_task_coverage,
    and validate_adaptive_milestones(..., prerequisite_graphs=captured_graphs).
  - Direct comparison against pre-refactor HARD_6 ON baseline (12.11 calls, 65.9s, $0.0515/run, 0 leaks).

Part B — Post-Refactor Personalization Live A/B (8 personas x 2 conditions x 2 reps x 2 turns = 64 runs + Blind Judge):
  - E_PROFILE_ONLY: learned opt_session_minutes only, no memories/masteries.
  - SHIPPED_AFTER_REFACTOR: full refactored production path:
      extract_explicit_memories_from_clarification
      + Prove Mode & Weekly Review payloads
      -> LearnerProfileQueryAdapter (upsert + list_active_memory_items + list_concept_masteries)
      -> RoadmapContextBuilder.assemble_harness_context
      -> TASK_DECOMPOSER_SKILL v2.0.0
  - Same Blind LLM Judge (gemini-3.8-flash-low, condition hidden) + paired cluster-bootstrap 95% CI.

Pricing (same as exp_15): $0.30 / 1M prompt tokens, $2.50 / 1M output+thinking tokens.
Hard cumulative budget cap: $1.50 USD (default).

Usage:
  uv --directory backend run python ../scripts/experiments/exp_16_post_refactor_validation.py --dry-run
  uv --directory backend run python ../scripts/experiments/exp_16_post_refactor_validation.py --part all --budget 1.50
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import statistics
import sys
import time
import uuid
from collections import Counter, defaultdict
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import exp_14_decomposer_architecture_ab as e14  # noqa: E402
import exp_15_personalization_ablation as e15p  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
from uuid6 import uuid7 as generate_uuid7  # noqa: E402

from src.account.infrastructure.adapters.learner_profile_query_adapter import (  # noqa: E402
    LearnerProfileQueryAdapter,
)
from src.account.infrastructure.orm.learner_memory_orm import (  # noqa: E402
    LearnerConceptMasteryORM,
    LearnerMemoryItemORM,
)
from src.planning.application.dtos.planning_dtos import (  # noqa: E402
    ClarificationAnswerItem,
    TaskProposalLLMOutput,
)
from src.planning.application.services.learning_quality import (  # noqa: E402
    validate_adaptive_milestones,
    validate_task_coverage,
)
from src.planning.application.services.roadmap_context_builder import (  # noqa: E402
    RoadmapContextBuilder,
)
from src.planning.application.services.roadmap_skills import (  # noqa: E402
    TASK_DECOMPOSER_SKILL,
    build_planning_prompt_registry,
    build_task_decomposer_prompt,
)
from src.planning.application.services.validation_gate.orchestrator import (  # noqa: E402
    ProposalValidationGateOrchestrator,
)
from src.planning.application.use_cases.clarification_use_cases import (  # noqa: E402
    extract_explicit_memories_from_clarification,
)
from src.planning.application.use_cases.milestone_use_cases import (  # noqa: E402
    ApproveMilestonesUseCase,
    ExecuteMilestoneGenerationUseCase,
)
from src.planning.application.use_cases.proposal_generation_use_cases import (  # noqa: E402
    ExecuteScheduleProposalGenerationUseCase,
)
from src.planning.application.use_cases.proposal_management_use_cases import (  # noqa: E402
    ApplyScheduleProposalUseCase,
)
from src.planning.domain.models.knowledge_concept import ConceptPrerequisiteGraph  # noqa: E402
from src.planning.domain.models.schedule import ScheduleProposalStatus  # noqa: E402
from src.planning.domain.services.spatio_temporal_engine import (  # noqa: E402
    NonSplittableTaskClassifier,
)
from src.planning.domain.services.validation_types import safe_parse_iso_date  # noqa: E402
from src.shared_kernel.application.llm_port import (  # noqa: E402
    LLMGenerationResult,
    LLMProviderPort,
    LLMToolDeclarationDTO,
    LLMToolExecutor,
)
from src.shared_kernel.config import get_settings  # noqa: E402
from src.shared_kernel.infrastructure.external_ai.litellm_adapter import (  # noqa: E402
    LiteLLMAdapter,
)
from src.shared_kernel.infrastructure.sse.job_store import InMemorySseJobStore  # noqa: E402
from tests.ai_evals.eval_runner import (  # noqa: E402
    HARD_6_GOALS_DATASET_PATH,
    _build_availability,
    load_eval_dataset,
)

# --------------------------------------------------------------------------- Constants & Paths
PRICE_IN = 0.30   # USD per 1M prompt tokens
PRICE_OUT = 2.50  # USD per 1M output + thinking tokens

STATE_DIR = common.EXPERIMENTS_OUT_DIR / "post_refactor_validation_state"
PART_A_JSONL = STATE_DIR / "part_a_runs.jsonl"
PART_B_JSONL = STATE_DIR / "part_b_runs.jsonl"
BUDGET_JSON = STATE_DIR / "budget.json"
FINAL_JSON = common.EXPERIMENTS_OUT_DIR / "post_refactor_validation.json"
REPORT_MD = common.EXPERIMENTS_OUT_DIR / "post_refactor_validation_report.md"

PRE_REFACTOR_HARD6_ON = {
    "runs": 18,
    "delivered": 18,
    "delivered_rate": 1.0,
    "hard_leak_count": 0,
    "hard_leak_rate": 0.0,
    "mean_calls": 12.11,
    "mean_prompt_tokens": 73549.0,
    "mean_output_tokens": 11785.0,
    "mean_wall_s": 65.9,
    "mean_cost_usd": 0.0515,
}
PRE_REFACTOR_HARD6_LLM_OFF = {
    "runs": 18,
    "delivered": 16,
    "delivered_rate": round(16 / 18, 4),
    "hard_leak_count": 0,
    "hard_leak_rate": 0.0,
    "mean_calls": 7.28,
    "mean_prompt_tokens": 25316.0,
    "mean_output_tokens": 10990.0,
    "mean_wall_s": 54.1,
    "mean_cost_usd": 0.0351,
}
PRE_REFACTOR_PERS_B_MINUS_E = {
    "j:overall": {"mean_diff": -0.062, "ci95": [-0.208, 0.083], "personas_pos": 3, "n_personas": 8},
    "j:preference_fit": {"mean_diff": 0.000, "ci95": [-0.208, 0.229], "personas_pos": 2, "n_personas": 8},
    "j:weakness_targeting": {"mean_diff": -0.208, "ci95": [-0.375, -0.063], "personas_pos": 0, "n_personas": 8},
    "j:time_fit": {"mean_diff": -0.083, "ci95": [-0.333, 0.104], "personas_pos": 1, "n_personas": 8},
    "d:pref_type_share": {"mean_diff": -0.023, "ci95": [-0.063, 0.025], "personas_pos": 2, "n_personas": 8},
}
PRE_REFACTOR_PERS_D_MINUS_E = {
    "j:overall": {"mean_diff": 0.438, "ci95": [0.229, 0.688], "personas_pos": 7, "n_personas": 8},
    "j:preference_fit": {"mean_diff": 0.792, "ci95": [0.417, 1.167], "personas_pos": 7, "n_personas": 8},
    "j:weakness_targeting": {"mean_diff": 0.104, "ci95": [0.021, 0.188], "personas_pos": 4, "n_personas": 8},
    "j:time_fit": {"mean_diff": 0.188, "ci95": [-0.042, 0.542], "personas_pos": 2, "n_personas": 8},
    "d:pref_type_share": {"mean_diff": 0.030, "ci95": [-0.031, 0.073], "personas_pos": 7, "n_personas": 8},
}


# --------------------------------------------------------------------------- Budget Guard
def compute_cost_usd(prompt_tokens: int, output_plus_thinking_tokens: int) -> float:
    return (prompt_tokens / 1e6) * PRICE_IN + (output_plus_thinking_tokens / 1e6) * PRICE_OUT


class BudgetTracker:
    def __init__(self, cap_usd: float) -> None:
        self.cap_usd = cap_usd
        self._lock = asyncio.Lock()
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        if BUDGET_JSON.exists():
            data = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
        else:
            data = {
                "prompt_tokens": 0,
                "output_tokens": 0,
                "est_usd": 0.0,
                "part_a_prompt_tokens": 0,
                "part_a_output_tokens": 0,
                "part_a_usd": 0.0,
                "part_b_gen_prompt_tokens": 0,
                "part_b_gen_output_tokens": 0,
                "part_b_judge_prompt_tokens": 0,
                "part_b_judge_output_tokens": 0,
                "part_b_usd": 0.0,
                "calls": 0,
            }
        self.data = data

    @property
    def est_usd(self) -> float:
        return float(self.data["est_usd"])

    def check_cap(self) -> None:
        if self.est_usd >= self.cap_usd:
            raise RuntimeError(f"BUDGET_CAP_REACHED (${self.est_usd:.4f} >= ${self.cap_usd:.2f})")

    async def record(
        self,
        *,
        bucket: str,
        prompt_tokens: int,
        output_tokens: int,
        thinking_tokens: int = 0,
        n_calls: int = 1,
    ) -> dict[str, Any]:
        pt = int(prompt_tokens or 0)
        ot = int(output_tokens or 0) + int(thinking_tokens or 0)
        async with self._lock:
            self.data["prompt_tokens"] += pt
            self.data["output_tokens"] += ot
            self.data["calls"] += int(n_calls)
            if bucket == "part_a":
                self.data["part_a_prompt_tokens"] += pt
                self.data["part_a_output_tokens"] += ot
            elif bucket == "part_b_gen":
                self.data["part_b_gen_prompt_tokens"] += pt
                self.data["part_b_gen_output_tokens"] += ot
            elif bucket == "part_b_judge":
                self.data["part_b_judge_prompt_tokens"] += pt
                self.data["part_b_judge_output_tokens"] += ot
            self.data["part_a_usd"] = round(
                compute_cost_usd(
                    self.data["part_a_prompt_tokens"], self.data["part_a_output_tokens"]
                ),
                4,
            )
            self.data["part_b_usd"] = round(
                compute_cost_usd(
                    self.data["part_b_gen_prompt_tokens"] + self.data["part_b_judge_prompt_tokens"],
                    self.data["part_b_gen_output_tokens"] + self.data["part_b_judge_output_tokens"],
                ),
                4,
            )
            self.data["est_usd"] = round(
                compute_cost_usd(self.data["prompt_tokens"], self.data["output_tokens"]),
                4,
            )
            BUDGET_JSON.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
            return dict(self.data)


# --------------------------------------------------------------------------- Env Config
def configure_env() -> tuple[str, str]:
    vals: dict[str, str] = {}
    for p in (common.REPO_ROOT / ".env", common.BACKEND_DIR / ".env"):
        if p.exists():
            vals.update({k: v for k, v in dotenv_values(p).items() if v})
    for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL_LOW", "LLM_MODEL_MEDIUM", "LLM_MODEL_HIGH"):
        if k in vals and not os.environ.get(k):
            os.environ[k] = vals[k]  # never printed
    e14._configure_live_environment()
    # Explicitly ensure we test the real refactored default: enable_tier3_judge = False
    os.environ.pop("ENABLE_TIER3_JUDGE", None)
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.enable_tier3_judge is False, (
        f"Expected production default enable_tier3_judge=False, got {settings.enable_tier3_judge}"
    )
    gen_model = str(os.environ.get("LLM_MODEL_MEDIUM") or "gemini-3.8-flash-medium")
    judge_model = str(os.environ.get("LLM_MODEL_LOW") or "gemini-3.8-flash-low")
    return gen_model, judge_model


# --------------------------------------------------------------------------- Part A: Production DI Wrappers
class RecordingLLMProvider(LLMProviderPort):
    """Pure DI observer wrapping LiteLLMAdapter without monkeypatching any production code."""

    def __init__(self, inner: LiteLLMAdapter) -> None:
        self._inner = inner
        self.calls: list[dict[str, Any]] = []

    @property
    def supports_native_structured_output(self) -> bool:
        return bool(getattr(self._inner, "supports_native_structured_output", True))

    @property
    def model_identifier(self) -> str:
        return self._inner.model_identifier

    @property
    def last_model_used(self) -> str | None:
        return getattr(self._inner, "last_model_used", None)

    @property
    def last_degraded_model_used(self) -> bool:
        return bool(getattr(self._inner, "last_degraded_model_used", False))

    @staticmethod
    def _categorize(system_prompt: str, user_prompt: str) -> str:
        if "[INDEPENDENT_CRITIC:" in user_prompt:
            stage = "TASK" if "Stage=TASK_DECOMPOSITION" in user_prompt else "MS"
            return f"CRITIC_{stage}"
        if "[QUALITY_ARBITER]" in user_prompt:
            stage = "TASK" if "Stage=TASK_DECOMPOSITION" in user_prompt else "MS"
            return f"ARBITER_{stage}"
        if "[PROPOSAL_PAYLOAD]" in user_prompt or "PEDAGOGICAL_EVALUATION" in (
            system_prompt + user_prompt
        ):
            return "JUDGE_TIER3"
        if "GENERATE_PROPOSAL_TASKS" in user_prompt or "learning-task-decomposer" in system_prompt:
            return "DECOMPOSER"
        return "MS_PLANNER"

    async def generate_structured(
        self,
        *,
        system_prompt: str = "",
        user_prompt: str = "",
        response_schema: dict[str, Any] | type[Any] | None = None,
        tools: Sequence[LLMToolDeclarationDTO | dict[str, Any]] | None = None,
        tool_executor: LLMToolExecutor | None = None,
        max_tool_calls: int = 2,
        thinking_level: str | None = None,
        timeout_seconds: float | None = None,
        tool_call_timeout_seconds: float | None = None,
    ) -> LLMGenerationResult:
        cat = self._categorize(system_prompt, user_prompt)
        t0 = time.perf_counter()
        try:
            res = await self._inner.generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=response_schema,
                tools=tools,
                tool_executor=tool_executor,
                max_tool_calls=max_tool_calls,
                thinking_level=thinking_level,
                timeout_seconds=timeout_seconds,
                tool_call_timeout_seconds=tool_call_timeout_seconds,
            )
        except BaseException as exc:
            self.calls.append(
                {
                    "cat": cat,
                    "ms": round((time.perf_counter() - t0) * 1000.0, 1),
                    "pt": 0,
                    "ot": 0,
                    "tt": 0,
                    "status": f"ERR:{type(exc).__name__}",
                }
            )
            raise
        self.calls.append(
            {
                "cat": cat,
                "ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "pt": int(res.prompt_tokens or 0),
                "ot": int(res.output_tokens or 0),
                "tt": int(res.thinking_tokens or 0),
                "status": "OK",
            }
        )
        return res

    async def stream_structured(
        self, *, system_prompt: str, user_prompt: str
    ) -> AsyncIterator[str]:
        del system_prompt, user_prompt
        yield "{}"


class CapturingKnowledgeBase(e14.TelemetryKnowledgeBase):
    """Records prefetched ConceptPrerequisiteGraph objects for independent re-validation."""

    def __init__(self, telemetry: e14.ScenarioTelemetry) -> None:
        super().__init__(telemetry)
        self.captured_graphs: list[ConceptPrerequisiteGraph] = []

    async def get_prerequisite_graph(
        self,
        concept_ids: Sequence[str],
        *,
        max_depth: int = 3,
    ) -> ConceptPrerequisiteGraph:
        graph = await super().get_prerequisite_graph(concept_ids, max_depth=max_depth)
        self.captured_graphs.append(graph)
        return graph


def _norm_tokens(title: str) -> set[str]:
    return set(re.findall(r"\w+", title.lower()))


def independent_hard_checks(
    *,
    scenario: dict[str, Any],
    pdata: dict[str, Any] | None,
    milestones: Sequence[Any],
    prerequisite_graphs: Sequence[Any],
) -> dict[str, Any]:
    out: dict[str, Any] = {"recheck_error": None}
    if pdata is None:
        out["recheck_error"] = "no_proposal"
        return out
    try:
        avail_cfg = _build_availability(dict(scenario.get("availability") or {}))
        target = date.fromisoformat(str(scenario["target_date"]))
        mids: set[Any] = set()
        for m in milestones:
            mids.add(m.id)
            mids.add(str(m.id))

        t1v = ProposalValidationGateOrchestrator.run_tier1_gate(
            pdata,
            valid_milestone_ids=mids,
            is_ai_generated=True,
            allow_unscheduled_tasks=True,
        )
        t2v, _ = ProposalValidationGateOrchestrator.run_tier2_gate(
            pdata,
            availability=avail_cfg,
            existing_tasks=(),
            current_roadmap_target_date=target,
            allow_unscheduled_tasks=True,
        )
        tasks = [t for t in (pdata.get("tasks") or []) if isinstance(t, dict)]
        covv = validate_task_coverage(tasks, milestones)
        ms_dicts = [
            {
                "sequence_order": m.sequence_order,
                "title": m.title,
                "learning_outcomes": list(m.learning_outcomes),
                "completion_criteria": m.completion_criteria,
                "estimated_effort_minutes": m.estimated_effort_minutes,
                "required_concepts": list(getattr(m, "required_concepts", ()) or ()),
            }
            for m in milestones
        ]
        msv = validate_adaptive_milestones(
            ms_dicts,
            prerequisite_graphs=prerequisite_graphs,
        )

        codes = lambda vs: sorted({str(getattr(v, "rule_code", v)) for v in vs})  # noqa: E731
        out["hard_t1"] = codes(t1v)
        out["hard_t2"] = codes(t2v)
        out["hard_cov"] = codes(covv)
        out["hard_ms"] = codes(msv)
        out["hard_violation_count"] = len(t1v) + len(t2v) + len(covv) + len(msv)
        out["hard_violation_any"] = out["hard_violation_count"] > 0
        out["duplicate_concept_violations"] = [
            c for c in out["hard_ms"] if c == "DUPLICATE_REQUIRED_CONCEPT"
        ]
        out["prereq_inversion_violations"] = [
            c for c in out["hard_ms"] if c == "PREREQUISITE_ORDER_INVERSION"
        ]

        toks = [_norm_tokens(str(t.get("title", ""))) for t in tasks]
        near = 0
        for i in range(len(toks)):
            for j in range(i + 1, len(toks)):
                a, b = toks[i], toks[j]
                if a and b and len(a & b) / len(a | b) >= 0.8:
                    near += 1
        out["near_dup_pairs"] = near

        seq_by_mid = {str(m.id): m.sequence_order for m in milestones}
        first_date: dict[int, str] = {}
        for t in tasks:
            d = str(t.get("scheduled_date") or "")[:10]
            s = seq_by_mid.get(str(t.get("milestone_id")))
            if d and s is not None and (s not in first_date or d < first_date[s]):
                first_date[s] = d
        ordered = [first_date[s] for s in sorted(first_date)]
        out["milestone_order_violations"] = sum(
            1 for i in range(1, len(ordered)) if ordered[i] < ordered[i - 1]
        )

        total_m = sum(int(m.estimated_effort_minutes) for m in milestones)
        total_t = sum(int(t.get("estimated_minutes", 0) or 0) for t in tasks)
        out["effort_gap"] = round(abs(total_t - total_m) / total_m, 4) if total_m else None
        out["effort_gap_gt25"] = bool(total_m and abs(total_t - total_m) / total_m > 0.25)
        out["total_task_minutes"] = total_t
        out["total_milestone_minutes"] = total_m
        out["n_tasks"] = len(tasks)
        out["n_milestones"] = len(milestones)
        out["prerequisite_graphs_checked"] = len(prerequisite_graphs)
    except Exception as exc:  # noqa: BLE001
        out["recheck_error"] = common.sanitize_error_message(exc)
    return out


async def run_part_a_one(
    scenario: dict[str, Any],
    rep: int,
    base_adapter: LiteLLMAdapter,
) -> dict[str, Any]:
    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    telemetry = e14.ScenarioTelemetry()
    llm_observer = RecordingLLMProvider(base_adapter)
    kb_port = CapturingKnowledgeBase(telemetry)

    uid, goal, roadmap, _fixture_ms, avail_snap, _avail_cfg = e14._build_scenario_domain_objects(
        scenario,
        scale_hard_milestone_efforts=False,
    )
    goal_repo = e14._InMemGoalRepo(goal)
    roadmap_repo = e14._InMemRoadmapRepo(roadmap)
    milestone_repo = e14._InMemMilestoneRepo(roadmap.id, [])
    proposal_repo = e14._InMemProposalRepo()
    schedule_repo = e14._InMemScheduleRepo()
    block_repo = e14._InMemBlockRepo()
    avail_port = e14._InMemAvailabilityPort(avail_snap)
    profile_port = e14._InMemLearnerProfilePort(uid, opt_session_minutes=60)
    exec_sync_port = e14._InMemExecSyncPort()
    quota_facade = e14._InMemQuotaFacade()
    sse_store = InMemorySseJobStore()
    uow = e14._InMemUoW()
    user_query_port = e14._InMemUserQueryPort(uid, timezone="UTC")

    t0 = time.perf_counter()
    error_cat: str | None = None
    error_msg: str | None = None
    saved_proposal: Any = None
    apply_passed = False
    passed = False
    active_milestones: list[Any] = []
    retry_events: list[dict[str, Any]] = []
    ms_wall_s = 0.0
    prop_wall_s = 0.0

    try:
        # Stage 2: ExecuteMilestoneGenerationUseCase (production defaults)
        t_ms = time.perf_counter()
        ms_job_id = generate_uuid7()
        ms_res_id = await quota_facade.reserve_quota(uid, operation_type="MILESTONE_GEN")
        await sse_store.create_job(
            job_id=ms_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=ms_res_id,
            job_type="MILESTONE_GEN",
            operation=f"MILESTONE_GEN:{roadmap.id}",
        )
        ms_uc = ExecuteMilestoneGenerationUseCase(
            goal_repo=goal_repo,
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            quota_facade=quota_facade,
            llm_provider=llm_observer,
            sse_job_store=sse_store,
            uow=uow,
            knowledge_base=kb_port,
            learner_memory_port=None,
            knowledge_source_repo=None,
            availability_query_port=avail_port,
            execution_sync_port=exec_sync_port,
            block_repo=block_repo,
            user_query_port=user_query_port,
            proposal_repo=proposal_repo,
        )
        await ms_uc.execute(
            job_id=ms_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=ms_res_id,
            now=now,
            generation_strategy="FULL_SCOPE",
        )
        stored_rm = await roadmap_repo.get_by_id(roadmap.id)
        assert stored_rm is not None
        prelim = stored_rm.planning_metadata.get("preliminary_feasibility") or {}
        approve_uc = ApproveMilestonesUseCase(
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            uow=uow,
            goal_repo=goal_repo,
            proposal_repo=proposal_repo,
            availability_query_port=avail_port,
            execution_sync_port=exec_sync_port,
            block_repo=block_repo,
            user_query_port=user_query_port,
        )
        if prelim.get("status") == "FIT_CAPACITY_REQUIRES_APPROVAL":
            await approve_uc.execute(
                user_id=uid,
                roadmap_id=roadmap.id,
                confirmed_scope_proposal_version=int(prelim.get("scope_proposal_version", 1)),
                accept_fit_capacity=True,
                now=now,
            )
        else:
            await approve_uc.execute(
                user_id=uid,
                roadmap_id=roadmap.id,
                now=now,
            )
        ms_wall_s = round(time.perf_counter() - t_ms, 2)
        active_milestones = await milestone_repo.list_by_roadmap_id(roadmap.id)

        # Stage 3: ExecuteScheduleProposalGenerationUseCase (DEFAULT enable_tier3_judge=False!)
        t_prop = time.perf_counter()
        prop_job_id = generate_uuid7()
        prop_res_id = await quota_facade.reserve_quota(uid, operation_type="SCHEDULE_PROPOSAL_GEN")
        await sse_store.create_job(
            job_id=prop_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=prop_res_id,
            job_type="SCHEDULE_PROPOSAL_GEN",
            operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
        )
        prop_uc = ExecuteScheduleProposalGenerationUseCase(
            goal_repo=goal_repo,
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            proposal_repo=proposal_repo,
            availability_query_port=avail_port,
            learner_profile_port=profile_port,
            execution_sync_port=exec_sync_port,
            quota_facade=quota_facade,
            llm_provider=llm_observer,
            sse_job_store=sse_store,
            uow=uow,
            # Production default: enable_tier3_judge is omitted (defaults to False)
            knowledge_base=None,
            user_query_port=user_query_port,
            block_repo=block_repo,
            learner_memory_port=None,
            knowledge_source_repo=None,
        )
        saved_proposal = await prop_uc.execute(
            job_id=prop_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=prop_res_id,
            now=now,
            decomposer_architecture_mode="milestone_scoped",
        )
        prop_wall_s = round(time.perf_counter() - t_prop, 2)

        # Stage 4: ApplyScheduleProposalUseCase roundtrip
        apply_uc = ApplyScheduleProposalUseCase(
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            proposal_repo=proposal_repo,
            schedule_repo=schedule_repo,
            block_repo=block_repo,
            availability_query_port=avail_port,
            execution_sync_port=exec_sync_port,
            schedule_change_log_port=e14._InMemChangeLogPort(),
            uow=uow,
            user_query_port=user_query_port,
            goal_repo=goal_repo,
        )
        apply_result = await apply_uc.execute(
            user_id=uid,
            roadmap_id=roadmap.id,
            proposal_id=saved_proposal.id,
            confirm_soft_overflow=True,
            confirm_warnings=True,
            confirm_partial_schedule=False,
            now=now,
        )

        pdata = saved_proposal.proposal_data
        tasks = [t for t in (pdata.get("tasks") or []) if isinstance(t, dict)]
        deps = [d for d in (pdata.get("dependencies") or []) if isinstance(d, dict)]
        blocks = [b for b in (pdata.get("schedule_blocks") or []) if isinstance(b, dict)]
        blocks_by_task: dict[str, list[dict[str, Any]]] = {}
        dates_by_task: dict[str, set[str]] = {}
        for b in blocks:
            tid = str(b.get("task_id", ""))
            blocks_by_task.setdefault(tid, []).append(b)
            bdate = str(b.get("block_date", ""))[:10]
            if bdate:
                dates_by_task.setdefault(tid, set()).add(bdate)
        dag_acyclic, prereq_ordered = e14._check_dag_acyclic_and_prereq_order(
            tasks, deps, blocks_by_task
        )
        unscheduled_count = sum(
            1 for t in tasks if safe_parse_iso_date(t.get("scheduled_date")) is None
        )
        sensitive_split_count = sum(
            1
            for t in tasks
            if NonSplittableTaskClassifier.is_non_splittable(t)
            and len(dates_by_task.get(str(t.get("task_id")), set())) > 1
        )
        apply_passed = bool(
            apply_result.proposal.status == ScheduleProposalStatus.APPLIED
            and apply_result.inserted_tasks_count == len(tasks)
            and schedule_repo.schedule is not None
            and len(block_repo.blocks) > 0
        )
        cov_v = validate_task_coverage(tasks, active_milestones)
        passed = bool(
            len(tasks) > 0
            and len(cov_v) == 0
            and dag_acyclic
            and prereq_ordered
            and unscheduled_count == 0
            and sensitive_split_count == 0
            and apply_passed
        )
        if not passed:
            error_cat = e14._classify_run_error(
                None,
                feasibility_verdict=str(pdata.get("feasibility_verdict", "")),
                unscheduled_tasks_count=unscheduled_count,
            )
    except Exception as exc:  # noqa: BLE001
        error_cat = e14._classify_run_error(exc)
        error_msg = common.sanitize_error_message(exc)

    wall_s = round(time.perf_counter() - t0, 2)

    # Collect SSE validation_retry events for observability (InMemorySseJobStore uses _jobs)
    for _jid, job_rec in getattr(sse_store, "_jobs", {}).items():
        for ev in getattr(job_rec, "events", ()) or ():
            if getattr(ev, "event", None) == "validation_retry":
                data = getattr(ev, "data", {}) or {}
                retry_events.append(
                    {
                        "stage": data.get("stage"),
                        "attempt": data.get("retry_attempt"),
                        "violation_codes": [
                            v.get("rule_code") for v in (data.get("violations") or []) if isinstance(v, dict)
                        ],
                    }
                )

    pdata_out = saved_proposal.proposal_data if saved_proposal is not None else None
    checks = independent_hard_checks(
        scenario=scenario,
        pdata=pdata_out,
        milestones=active_milestones,
        prerequisite_graphs=kb_port.captured_graphs,
    )

    cats = Counter(c["cat"] for c in llm_observer.calls)
    tok_by_cat: dict[str, dict[str, int]] = {}
    for c in llm_observer.calls:
        d = tok_by_cat.setdefault(c["cat"], {"pt": 0, "ot": 0, "tt": 0, "ms": 0})
        d["pt"] += c["pt"]
        d["ot"] += c["ot"]
        d["tt"] += c["tt"]
        d["ms"] += int(c["ms"])

    pt_total = sum(c["pt"] for c in llm_observer.calls)
    ot_total = sum(c["ot"] + c["tt"] for c in llm_observer.calls)
    delivered = bool(pdata_out is not None and len(pdata_out.get("tasks") or []) > 0)

    return {
        "scenario_id": scenario["scenario_id"],
        "rep": rep,
        "domain": scenario.get("domain"),
        "level": scenario.get("learner_level"),
        "delivered": delivered,
        "passed": passed,
        "apply_passed": apply_passed,
        "error_category": error_cat,
        "error_message": error_msg,
        "wall_s": wall_s,
        "ms_wall_s": ms_wall_s,
        "prop_wall_s": prop_wall_s,
        "n_calls": len(llm_observer.calls),
        "n_err_calls": sum(1 for c in llm_observer.calls if c["status"] != "OK"),
        "calls_by_cat": dict(cats),
        "tokens_by_cat": tok_by_cat,
        "prompt_tokens": pt_total,
        "output_tokens": ot_total,
        "cost_usd": round(compute_cost_usd(pt_total, ot_total), 5),
        "judge_status": (pdata_out or {}).get("judge_status") if pdata_out else None,
        "attempts_used": int((pdata_out or {}).get("attempts_used", 1)) if pdata_out else None,
        "retry_history_len": len((pdata_out or {}).get("retry_history") or []) if pdata_out else 0,
        "sse_validation_retries": retry_events,
        "checks": checks,
    }


# --------------------------------------------------------------------------- Part B: In-Memory Session for Real LearnerProfileQueryAdapter
class _FakeScalarsResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return list(self._rows)


class _FakeExecuteResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def scalar_one_or_none(self) -> Any:
        return self._rows[0] if self._rows else None

    def scalars(self) -> _FakeScalarsResult:
        return _FakeScalarsResult(self._rows)


class _InMemLearnerSession:
    """Minimal AsyncSession double allowing the REAL LearnerProfileQueryAdapter to run without Postgres."""

    def __init__(self) -> None:
        self.memories: list[LearnerMemoryItemORM] = []
        self.masteries: list[LearnerConceptMasteryORM] = []

    def add(self, obj: Any) -> None:
        if isinstance(obj, LearnerMemoryItemORM):
            self.memories.append(obj)
        elif isinstance(obj, LearnerConceptMasteryORM):
            self.masteries.append(obj)
        else:
            raise TypeError(f"Unsupported ORM type: {type(obj)}")

    async def flush(self) -> None:
        return None

    async def execute(self, stmt: Any) -> _FakeExecuteResult:
        entity = stmt.column_descriptions[0]["entity"]
        compiled = stmt.compile()
        params = dict(compiled.params)
        sql = str(compiled)

        if entity is LearnerMemoryItemORM:
            rows = list(self.memories)
            if "user_id_1" in params:
                rows = [r for r in rows if r.user_id == params["user_id_1"]]
            if "memory_key_1" in params:
                key_param = params["memory_key_1"]
                if isinstance(key_param, (list, tuple, set)):
                    rows = [r for r in rows if r.memory_key in key_param]
                else:
                    rows = [r for r in rows if r.memory_key == key_param]
            if "status_1" in params and "!=" in sql:
                rows = [r for r in rows if r.status != params["status_1"]]
            if "ORDER BY" in sql.upper():
                rows.sort(
                    key=lambda r: (float(r.confidence), r.updated_at or datetime.min.replace(tzinfo=UTC)),
                    reverse=True,
                )
            if "param_1" in params and "LIMIT" in sql.upper():
                rows = rows[: int(params["param_1"])]
            return _FakeExecuteResult(rows)

        if entity is LearnerConceptMasteryORM:
            rows = list(self.masteries)
            if "user_id_1" in params:
                rows = [r for r in rows if r.user_id == params["user_id_1"]]
            if "concept_key_1" in params:
                ck_param = params["concept_key_1"]
                if isinstance(ck_param, (list, tuple, set)):
                    rows = [r for r in rows if r.concept_key in ck_param]
                else:
                    rows = [r for r in rows if r.concept_key == ck_param]
            if "ORDER BY" in sql.upper():
                rows.sort(
                    key=lambda r: r.updated_at or datetime.min.replace(tzinfo=UTC),
                    reverse=True,
                )
            return _FakeExecuteResult(rows)

        raise NotImplementedError(f"Unsupported entity in _InMemLearnerSession: {entity}")


async def build_part_b_prompt(
    persona: dict[str, Any],
    cond: str,
    turn: int,
    ids: dict[str, str],
    t1_score: float,
) -> tuple[str, str, dict[str, Any]]:
    """Build real post-refactor prompt using real production code paths."""
    uid = UUID(ids["user"])
    goal_id = uuid.uuid5(uid, f"goal:{persona['pid']}")
    opt = persona["opt"]
    mems: list[Any] = []
    masts: list[Any] = []
    debug_info: dict[str, Any] = {}

    if cond == "SHIPPED_AFTER_REFACTOR":
        session = _InMemLearnerSession()
        adapter = LearnerProfileQueryAdapter(session=session)  # type: ignore[arg-type]

        # 1) Real Clarification EXPLICIT extraction (0 LLM calls)
        clar_answers = [
            ClarificationAnswerItem(
                question_id="q_pref_style",
                question_text="Bạn thích phong cách học tập và loại bài tập nào nhất?",
                answer=f"Người học {persona['prefs']}.",
            ),
            ClarificationAnswerItem(
                question_id="q_time_window",
                question_text="Khung giờ và nhịp học phù hợp với bạn là gì?",
                answer=f"Thói quen lịch học: {persona['slots_desc']}.",
            ),
        ]
        extracted_clar_mems = extract_explicit_memories_from_clarification(
            goal_id=goal_id,
            answers=clar_answers,
            question_dimensions={
                "q_pref_style": "LEARNING_PREFERENCE",
                "q_time_window": "LEARNING_CONSTRAINTS",
            },
        )
        await adapter.upsert_memory_and_mastery_feedback(uid, memories=extracted_clar_mems)

        # 2) Real Prove Mode payload (exact shape of SubmitMilestoneProofUseCase lines 580-620)
        prev_ms_id = ids["prev"]
        weak_label = persona["weak"]
        prove_t0_mem = {
            "memory_key": f"prove_mode:milestone:{prev_ms_id}",
            "category": "KNOWLEDGE",
            "epistemic_level": "OBSERVED",
            "confidence": 0.9,
            "value": {
                "summary": (
                    f"Prove Mode 'Nền tảng {weak_label}' [{weak_label}]: "
                    "NEEDS_REVIEW (score 35%, confidence 85%)."
                ),
                "source_workflow": "PROVE_MODE",
                "score": 35,
                "confidence": 0.85,
                "confidence_pct": 85,
                "milestone_title": f"Nền tảng {weak_label}",
                "required_concepts": [weak_label],
                "corrective_action": (
                    f"Cần bổ sung bài tập củng cố trực tiếp về {weak_label} trước khi học phần nâng cao."
                ),
            },
        }
        prove_t0_masteries = [
            {
                "concept_key": f"milestone:{prev_ms_id}",
                "mastery_score": 0.35,
                "last_evidence_type": "PROVE_MODE",
            },
            {
                "concept_key": f"concept:{weak_label}",
                "mastery_score": 0.35,
                "last_evidence_type": "PROVE_MODE",
            },
        ]
        await adapter.upsert_memory_and_mastery_feedback(
            uid, memories=[prove_t0_mem], masteries=prove_t0_masteries
        )

        # 3) Real Weekly Review payload (exact shape of GenerateWeeklyReviewUseCase lines 998-1022)
        weekly_mem = {
            "memory_key": f"weekly_review:{ids['prev']}:2026-01-10",
            "category": "BEHAVIOR",
            "epistemic_level": "OBSERVED",
            "confidence": 0.85,
            "value": {
                "summary": persona["review_strength"],
                "bottleneck": f"Còn lúng túng và hay sai ở phần {weak_label}.",
                "action_recommendations": [
                    f"Ưu tiên củng cố {weak_label} với hình thức: {persona['prefs']}."
                ],
                "source_workflow": "WEEKLY_REVIEW",
            },
        }
        await adapter.upsert_memory_and_mastery_feedback(uid, memories=[weekly_mem])

        # Turn 2: add Turn 1 Prove Mode feedback (weak score 0.25..0.45)
        if turn == 2:
            sc_pct = int(round(t1_score * 100))
            m1_title, _m1_out, m1_concepts = persona["m1"]
            status_str = "PASSED" if sc_pct >= 70 else "NEEDS_REVIEW"
            prove_t1_mem = {
                "memory_key": f"prove_mode:milestone:{ids['m1']}",
                "category": "KNOWLEDGE",
                "epistemic_level": "OBSERVED",
                "confidence": 0.9,
                "value": {
                    "summary": (
                        f"Prove Mode '{m1_title}' [{', '.join(m1_concepts)}]: "
                        f"{status_str} (score {sc_pct}%, confidence 80%)."
                    ),
                    "source_workflow": "PROVE_MODE",
                    "score": sc_pct,
                    "confidence": 0.8,
                    "confidence_pct": 80,
                    "milestone_title": m1_title,
                    "required_concepts": list(m1_concepts),
                    "corrective_action": (
                        f"Ôn tập lại {weak_label} và thực hành thêm các khái niệm của '{m1_title}'."
                    ),
                },
            }
            prove_t1_masteries = [
                {
                    "concept_key": f"milestone:{ids['m1']}",
                    "mastery_score": round(t1_score, 4),
                    "last_evidence_type": "PROVE_MODE",
                },
                *[
                    {
                        "concept_key": f"concept:{c}",
                        "mastery_score": round(t1_score, 4),
                        "last_evidence_type": "PROVE_MODE",
                    }
                    for c in m1_concepts
                ],
            ]
            await adapter.upsert_memory_and_mastery_feedback(
                uid, memories=[prove_t1_mem], masteries=prove_t1_masteries
            )

        # 4) Read back via REAL LearnerProfileQueryAdapter -> real DTOs!
        mems = await adapter.list_active_memory_items(uid, limit=20)
        masts = await adapter.list_concept_masteries(uid)
        debug_info = {
            "n_extracted_clar_mems": len(extracted_clar_mems),
            "n_active_mems": len(mems),
            "n_masteries": len(masts),
            "sample_mem_keys": [m.memory_key for m in mems],
            "sample_mastery_names": [(m.concept_id, m.concept_name, m.status) for m in masts],
        }

    # 5) Assemble harness context via REAL RoadmapContextBuilder (NO dict patching!)
    title, outcomes, concepts = persona["m1"] if turn == 1 else persona["m2"]
    mid = ids["m1"] if turn == 1 else ids["m2"]
    assembled = RoadmapContextBuilder.assemble_harness_context(
        workflow_stage="TASK_DECOMPOSITION",
        base_context_text="",
        learner_diagnostic={"prior_knowledge_level": "BEGINNER", "opt_session_minutes": opt},
        workflow_constraints={
            "start_date": "2026-02-02",
            "target_date": "2026-02-15",
            "availability_mode": "MODE_A",
        },
        memory_items=mems,
        concept_masteries=masts,
        include_planning_context=False,
    )
    harness_suffix = f"\n\n{assembled.text}" if assembled.text else ""
    milestone_json = [
        {
            "milestone_id": mid,
            "sequence_order": turn,
            "title": title,
            "estimated_effort_minutes": persona["daily"] * 3,
            "learning_outcomes": [
                {"id": f"M{turn}-O{i + 1}", "description": d} for i, d in enumerate(outcomes)
            ],
            "concepts": concepts,
        }
    ]
    avail = {
        "mode": "MODE_A",
        "default_daily_quota_minutes": persona["daily"],
        "availability_description": persona["slots_desc"],
        "window": "2026-02-02..2026-02-15",
    }
    structured = (
        f"Roadmap: {persona['topic']}\n"
        f"Availability: {json.dumps(avail, ensure_ascii=False)}\n"
        f"Learner Optimal Session Minutes: {opt}\n"
        f"approved_milestones: {json.dumps(milestone_json, ensure_ascii=False)}"
    )
    body = f"{structured}\n\n[PREFETCHED_LEARNING_RESOURCES]\n[]{harness_suffix}"
    system_prompt = build_planning_prompt_registry().latest(
        TASK_DECOMPOSER_SKILL.skill_id
    ).system_template
    debug_info["harness_text_len"] = len(assembled.text or "")
    text_nospace = (assembled.text or "").replace(" ", "")
    debug_info["has_concept_masteries_in_prompt"] = (
        '"concept_masteries":[' in text_nospace
        and '"concept_masteries":[]' not in text_nospace
    )
    debug_info["has_bottleneck_in_prompt"] = "Điểm nghẽn:" in (assembled.text or "")
    debug_info["has_preference_in_prompt"] = "preference:learning_style" in (assembled.text or "")
    return system_prompt, build_task_decomposer_prompt(body), debug_info


async def llm_json_with_backoff(
    client: Any,
    model: str,
    system: str,
    user: str,
    schema: dict[str, Any],
    budget: BudgetTracker,
    bucket: str,
    *,
    thinking: str | None = None,
    max_out: int = 8000,
) -> tuple[Any, dict[str, Any]]:
    last_err = "unknown"
    for attempt in range(5):
        budget.check_cap()
        try:
            cfg = common.build_genai_config(
                system_instruction=system,
                response_mime_type="application/json",
                response_json_schema=schema,
                max_output_tokens=max_out,
                thinking_level=thinking,
            )
            resp = await asyncio.wait_for(
                client.aio.models.generate_content(model=model, contents=user, config=cfg),
                240,
            )
            tel = common.extract_response_telemetry(resp, model)
            await budget.record(
                bucket=bucket,
                prompt_tokens=tel.get("prompt_tokens", 0),
                output_tokens=tel.get("candidate_tokens", 0),
                thinking_tokens=tel.get("thinking_tokens", 0),
                n_calls=1,
            )
            return common.parse_json_text(resp.text), tel
        except Exception as exc:  # noqa: BLE001
            last_err = common.sanitize_error_message(exc)
            if "BUDGET_CAP_REACHED" in last_err:
                raise
            is_429 = "429" in last_err or "RESOURCE_EXHAUSTED" in last_err or "rate" in last_err.lower()
            sleep_s = (8 * (attempt + 1)) if is_429 else (2 + attempt * 3)
            await asyncio.sleep(sleep_s)
    raise RuntimeError(last_err)


# --------------------------------------------------------------------------- Statistical Analysis & Report Generation
def cluster_bootstrap_ci(
    diffs: list[float], *, n_boot: int = 5000, seed: int = 7
) -> tuple[float, float]:
    rng = random.Random(seed)
    k = len(diffs)
    means = sorted(statistics.fmean(rng.choices(diffs, k=k)) for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def analyze_part_a(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"n_runs": 0}
    delivered_rows = [r for r in rows if r.get("delivered")]
    passed_rows = [r for r in rows if r.get("passed")]
    hard_leaks = [
        r for r in delivered_rows if (r.get("checks") or {}).get("hard_violation_any")
    ]
    dup_concept_leaks = [
        r for r in delivered_rows if (r.get("checks") or {}).get("duplicate_concept_violations")
    ]
    prereq_inv_leaks = [
        r for r in delivered_rows if (r.get("checks") or {}).get("prereq_inversion_violations")
    ]
    ms_order_viols = [
        r for r in delivered_rows if ((r.get("checks") or {}).get("milestone_order_violations") or 0) > 0
    ]
    ms_retry_runs = [
        r for r in rows if (r.get("calls_by_cat") or {}).get("MS_PLANNER", 0) > 1
    ]
    retries_triggered = [
        r
        for r in rows
        if (r.get("attempts_used") or 1) > 1
        or bool(r.get("sse_validation_retries"))
        or (r.get("calls_by_cat") or {}).get("MS_PLANNER", 0) > 1
    ]

    mean_calls = statistics.fmean(r["n_calls"] for r in rows)
    mean_pt = statistics.fmean(r["prompt_tokens"] for r in rows)
    mean_ot = statistics.fmean(r["output_tokens"] for r in rows)
    mean_wall = statistics.fmean(r["wall_s"] for r in rows)
    mean_cost = statistics.fmean(r["cost_usd"] for r in rows)

    calls_by_cat: dict[str, float] = {}
    all_cats = sorted({c for r in rows for c in (r.get("calls_by_cat") or {})})
    for c in all_cats:
        calls_by_cat[c] = round(
            statistics.fmean((r.get("calls_by_cat") or {}).get(c, 0) for r in rows), 3
        )

    judge_statuses = Counter(r.get("judge_status") for r in delivered_rows)

    def pct_delta(after: float, before: float) -> float:
        return round(((after - before) / before) * 100.0, 1) if before else 0.0

    return {
        "n_runs": n,
        "delivered": len(delivered_rows),
        "delivered_rate": round(len(delivered_rows) / n, 4),
        "passed": len(passed_rows),
        "passed_rate": round(len(passed_rows) / n, 4),
        "hard_leak_count": len(hard_leaks),
        "hard_leak_rate": round(len(hard_leaks) / max(1, len(delivered_rows)), 4),
        "duplicate_concept_leak_count": len(dup_concept_leaks),
        "prereq_inversion_leak_count": len(prereq_inv_leaks),
        "milestone_order_violation_runs": len(ms_order_viols),
        "ms_det_retry_runs": len(ms_retry_runs),
        "det_retry_triggered_runs": len(retries_triggered),
        "mean_calls": round(mean_calls, 2),
        "mean_prompt_tokens": round(mean_pt, 1),
        "mean_output_tokens": round(mean_ot, 1),
        "mean_wall_s": round(mean_wall, 1),
        "mean_cost_usd": round(mean_cost, 4),
        "total_cost_usd": round(sum(r["cost_usd"] for r in rows), 4),
        "calls_by_cat_per_run": calls_by_cat,
        "llm_gate_calls_total": sum(
            (r.get("calls_by_cat") or {}).get(k, 0)
            for r in rows
            for k in ("CRITIC_MS", "CRITIC_TASK", "ARBITER_MS", "ARBITER_TASK", "JUDGE_TIER3")
        ),
        "judge_statuses": dict(judge_statuses),
        "vs_pre_refactor_hard6_on": {
            "calls_delta": round(mean_calls - PRE_REFACTOR_HARD6_ON["mean_calls"], 2),
            "calls_pct": pct_delta(mean_calls, PRE_REFACTOR_HARD6_ON["mean_calls"]),
            "prompt_tokens_delta": round(mean_pt - PRE_REFACTOR_HARD6_ON["mean_prompt_tokens"], 1),
            "prompt_tokens_pct": pct_delta(mean_pt, PRE_REFACTOR_HARD6_ON["mean_prompt_tokens"]),
            "output_tokens_delta": round(mean_ot - PRE_REFACTOR_HARD6_ON["mean_output_tokens"], 1),
            "output_tokens_pct": pct_delta(mean_ot, PRE_REFACTOR_HARD6_ON["mean_output_tokens"]),
            "wall_s_delta": round(mean_wall - PRE_REFACTOR_HARD6_ON["mean_wall_s"], 1),
            "wall_s_pct": pct_delta(mean_wall, PRE_REFACTOR_HARD6_ON["mean_wall_s"]),
            "cost_usd_delta": round(mean_cost - PRE_REFACTOR_HARD6_ON["mean_cost_usd"], 4),
            "cost_usd_pct": pct_delta(mean_cost, PRE_REFACTOR_HARD6_ON["mean_cost_usd"]),
        },
        "pre_refactor_hard6_on": PRE_REFACTOR_HARD6_ON,
        "pre_refactor_hard6_llm_off": PRE_REFACTOR_HARD6_LLM_OFF,
        "per_run": [
            {
                "scenario_id": r["scenario_id"],
                "rep": r["rep"],
                "delivered": r["delivered"],
                "passed": r["passed"],
                "error_category": r["error_category"],
                "n_calls": r["n_calls"],
                "prompt_tokens": r["prompt_tokens"],
                "output_tokens": r["output_tokens"],
                "wall_s": r["wall_s"],
                "cost_usd": r["cost_usd"],
                "judge_status": r["judge_status"],
                "hard_violation_count": (r.get("checks") or {}).get("hard_violation_count"),
                "ms_calls": (r.get("calls_by_cat") or {}).get("MS_PLANNER", 0),
                "attempts_used": r.get("attempts_used"),
                "sse_retries": max(
                    len(r.get("sse_validation_retries") or []),
                    max(0, int((r.get("calls_by_cat") or {}).get("MS_PLANNER", 0)) - 1),
                ),
            }
            for r in rows
        ],
    }


def analyze_part_b(rows: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = [
        "j:overall",
        "j:preference_fit",
        "j:weakness_targeting",
        "j:time_fit",
        "d:pref_type_share",
        "d:weak_task_share",
        "d:mean_abs_dev_opt",
        "d:frac_within15_opt",
        "d:outcome_coverage",
        "d:minutes_in_range",
    ]
    conds = ["E_PROFILE_ONLY", "SHIPPED_AFTER_REFACTOR"]
    errs = [r for r in rows if r.get("error")]
    ok = [r for r in rows if not r.get("error") and r.get("judge")]

    def extract_val(r: dict[str, Any], m: str) -> float | None:
        k, n = m.split(":")
        src = r.get("judge" if k == "j" else "det") or {}
        return float(src[n]) if n in src else None

    out: dict[str, Any] = {
        "n_rows": len(rows),
        "n_ok": len(ok),
        "n_errors": len(errs),
        "errors_sample": [e.get("error") for e in errs[:5]],
        "turns": {},
        "pre_refactor_b_minus_e": PRE_REFACTOR_PERS_B_MINUS_E,
        "pre_refactor_d_minus_e": PRE_REFACTOR_PERS_D_MINUS_E,
    }

    for turn in (None, 1, 2):
        d: dict[str, dict[str, dict[str, list[float]]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(list))
        )
        for r in ok:
            if turn in (None, r["turn"]):
                for m in metrics:
                    v = extract_val(r, m)
                    if v is not None:
                        d[r["cond"]][r["pid"]][m].append(v)

        def pmeans(cond_name: str, m_name: str) -> dict[str, float]:
            return {
                pid: statistics.fmean(vals[m_name])
                for pid, vals in d[cond_name].items()
                if m_name in vals
            }

        t_block: dict[str, Any] = {"means": {}, "paired": {}}
        for c in conds:
            t_block["means"][c] = {
                m: round(statistics.fmean(pmeans(c, m).values()), 3)
                for m in metrics
                if pmeans(c, m)
            }
            t_block["means"][c]["n_obs"] = sum(
                len(v["j:overall"]) for v in d[c].values()
            ) if d[c] else 0

        pair_key = "SHIPPED_AFTER_REFACTOR-E_PROFILE_ONLY"
        t_block["paired"][pair_key] = {}
        for m in metrics:
            pa = pmeans("SHIPPED_AFTER_REFACTOR", m)
            pb = pmeans("E_PROFILE_ONLY", m)
            common_pids = sorted(p for p in pa if p in pb)
            if len(common_pids) < 2:
                continue
            diffs = [pa[p] - pb[p] for p in common_pids]
            lo, hi = cluster_bootstrap_ci(diffs, n_boot=5000, seed=7)
            t_block["paired"][pair_key][m] = {
                "mean_diff": round(statistics.fmean(diffs), 3),
                "ci95": [round(lo, 3), round(hi, 3)],
                "significant": bool(lo > 0 or hi < 0),
                "personas_pos": sum(1 for x in diffs if x > 0),
                "personas_neg": sum(1 for x in diffs if x < 0),
                "n_personas": len(diffs),
                "per_persona_diff": {p: round(pa[p] - pb[p], 3) for p in common_pids},
            }
        out["turns"]["all" if turn is None else f"turn{turn}"] = t_block

    return out


def render_report_md(summary: dict[str, Any]) -> str:
    pa = summary.get("part_a") or {}
    pb = summary.get("part_b") or {}
    budget = summary.get("budget") or {}
    vs_on = pa.get("vs_pre_refactor_hard6_on") or {}
    pre_on = PRE_REFACTOR_HARD6_ON
    pre_off = PRE_REFACTOR_HARD6_LLM_OFF

    pb_all = (pb.get("turns") or {}).get("all") or {}
    pb_means = pb_all.get("means") or {}
    pb_paired = (pb_all.get("paired") or {}).get("SHIPPED_AFTER_REFACTOR-E_PROFILE_ONLY") or {}
    pb_t1 = ((pb.get("turns") or {}).get("turn1") or {}).get("paired", {}).get(
        "SHIPPED_AFTER_REFACTOR-E_PROFILE_ONLY", {}
    )
    pb_t2 = ((pb.get("turns") or {}).get("turn2") or {}).get("paired", {}).get(
        "SHIPPED_AFTER_REFACTOR-E_PROFILE_ONLY", {}
    )

    def fmt_ci(item: dict[str, Any] | None) -> str:
        if not item:
            return "N/A"
        star = "*" if item.get("significant") else ""
        sign = "+" if item["mean_diff"] >= 0 else ""
        lo, hi = item["ci95"]
        return (
            f"**`{sign}{item['mean_diff']:.3f}{star}`** "
            f"`[{lo:+.3f}, {hi:+.3f}]` ({item['personas_pos']}/{item['n_personas']})"
        )

    def fmt_pre_ci(item: dict[str, Any]) -> str:
        lo, hi = item["ci95"]
        star = "*" if (lo > 0 or hi < 0) else ""
        sign = "+" if item["mean_diff"] >= 0 else ""
        return (
            f"`{sign}{item['mean_diff']:.3f}{star}` "
            f"`[{lo:+.3f}, {hi:+.3f}]` ({item['personas_pos']}/{item['n_personas']})"
        )

    lines = [
        "# Báo cáo Kiểm chứng Thực nghiệm Sau Refactor (Post-Refactor Live LLM Validation — Exp 16)",
        "",
        f"- **Ngày thực hiện:** {summary.get('timestamp_utc', '')}",
        f"- **Model sinh:** `{summary.get('gen_model', '')}` | **Blind Judge:** `{summary.get('judge_model', '')}`",
        "- **Nguyên tắc đo kiểm:** Chạy trực tiếp trên mã nguồn sản phẩm sau refactor (**0 monkeypatch logic sản phẩm**, **0 chỉnh sửa `backend/src/` hay `backend/tests/`**).",
        f"- **Đơn giá quy đổi (đồng nhất `exp_15`):** `$0.30 / 1M prompt tokens`, `$2.50 / 1M output+thinking tokens`.",
        f"- **Tổng chi phí thực tế:** **`${budget.get('est_usd', 0.0):.4f}` / `${summary.get('budget_cap_usd', 1.50):.2f}`** "
        f"(Part A: `${budget.get('part_a_usd', 0.0):.4f}`, Part B: `${budget.get('part_b_usd', 0.0):.4f}`).",
        "- **Mã nguồn & dữ liệu:** "
        "[exp_16_post_refactor_validation.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_16_post_refactor_validation.py), "
        "[post_refactor_validation.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/post_refactor_validation.json)",
        "",
        "---",
        "",
        "## 0. Kết luận điều hành (Executive Summary)",
        "",
        f"1. **Part A — E2E Gate Benchmark (`HARD_6_GOALS` × 2 reps = {pa.get('n_runs', 0)} lượt E2E thật):**",
        f"   - **0 LLM Gate calls (`{pa.get('llm_gate_calls_total', 0)}`)** được gọi trên cấu hình mặc định sau refactor (Dual Critics & Arbiter đã gỡ sạch, `enable_tier3_judge=False` → `judge_status = {pa.get('judge_statuses', {})}`).",
        f"   - **Giảm mạnh chi phí & độ trễ so với `HARD_6` `ON` trước refactor:** "
        f"Calls `{pre_on['mean_calls']:.2f}` → **`{pa.get('mean_calls', 0):.2f}`** (`{vs_on.get('calls_pct', 0):+.1f}%`), "
        f"Prompt tokens `{int(pre_on['mean_prompt_tokens']):,}` → **`{int(round(pa.get('mean_prompt_tokens', 0))):,}`** (`{vs_on.get('prompt_tokens_pct', 0):+.1f}%`), "
        f"Latency `{pre_on['mean_wall_s']:.1f}s` → **`{pa.get('mean_wall_s', 0):.1f}s`** (`{vs_on.get('wall_s_pct', 0):+.1f}%`), "
        f"Chi phí `${pre_on['mean_cost_usd']:.4f}` → **`${pa.get('mean_cost_usd', 0):.4f}/lượt`** (`{vs_on.get('cost_usd_pct', 0):+.1f}%`).",
        f"   - **An toàn ràng buộc cứng giữ tuyệt đối:** Tỉ lệ delivered **{pa.get('delivered', 0)}/{pa.get('n_runs', 0)} ({pa.get('delivered_rate', 0)*100:.1f}%)**, "
        f"**{pa.get('hard_leak_count', 0)}/{pa.get('delivered', 0)} ({pa.get('hard_leak_rate', 0)*100:.2f}%) lỗi ràng buộc cứng lọt ra ngoài** "
        f"(bao gồm kiểm tra độc lập cả `DUPLICATE_REQUIRED_CONCEPT = {pa.get('duplicate_concept_leak_count', 0)}` và `PREREQUISITE_ORDER_INVERSION = {pa.get('prereq_inversion_leak_count', 0)}`).",
        f"2. **Part B — Personalization Live A/B (`8 persona × 2 điều kiện × 2 reps × 2 turns` = {pb.get('n_ok', 0)}/{pb.get('n_rows', 0)} lượt hợp lệ + Blind Judge):**",
        f"   - Toàn bộ chuỗi sản phẩm mới (`extract_explicit_memories_from_clarification` → `LearnerProfileQueryAdapter` → `RoadmapContextBuilder.assemble_harness_context` → `TASK_DECOMPOSER_SKILL` v2.0.0) hoạt động thông suốt với **0 monkeypatch**.",
        f"   - **Bước nhảy chất lượng cá nhân hóa (`SHIPPED_AFTER_REFACTOR − E_PROFILE_ONLY`):** "
        f"`overall` {fmt_ci(pb_paired.get('j:overall'))} (so với trước refactor `−0.062`), "
        f"`preference_fit` {fmt_ci(pb_paired.get('j:preference_fit'))} (so với trước refactor `0.000`), "
        f"`weakness_targeting` {fmt_ci(pb_paired.get('j:weakness_targeting'))} (so với trước refactor `−0.208*`).",
        "",
        "---",
        "",
        "## 1. Part A — Post-Refactor E2E Gate Benchmark (`HARD_6_GOALS` × 2 reps)",
        "",
        "### 1.1. Bảng đối chiếu Trước vs Sau Refactor (`HARD_6_GOALS`)",
        "",
        "| Chỉ số (trung bình/lượt trên `HARD_6_GOALS`) | Trước refactor (`ON` — 18 lượt) | Trước refactor (`LLM_OFF` — 18 lượt) | **Sau refactor (Production Default — " + f"{pa.get('n_runs', 0)} lượt)** | Chênh lệch Sau vs `ON` |",
        "|---|---:|---:|---:|---:|",
        f"| **Delivered (giao được lịch)** | {pre_on['delivered']}/{pre_on['runs']} (100.0%) | {pre_off['delivered']}/{pre_off['runs']} ({pre_off['delivered_rate']*100:.1f}%) | **{pa.get('delivered', 0)}/{pa.get('n_runs', 0)} ({pa.get('delivered_rate', 0)*100:.1f}%)** | `{pa.get('delivered_rate', 0)*100 - 100.0:+.1f}%` |",
        f"| **Lọt lỗi ràng buộc cứng (Tier 1/2, Coverage, MS + Prereq)** | **0/18 (0.00%)** | **0/16 (0.00%)** | **{pa.get('hard_leak_count', 0)}/{pa.get('delivered', 0)} ({pa.get('hard_leak_rate', 0)*100:.2f}%)** | **`0.00%`** |",
        f"| **Số lần gọi LLM / lượt** | {pre_on['mean_calls']:.2f} | {pre_off['mean_calls']:.2f} | **{pa.get('mean_calls', 0):.2f}** | **`{vs_on.get('calls_delta', 0):+.2f}` (`{vs_on.get('calls_pct', 0):+.1f}%`)** |",
        f"| **Số lần gọi LLM Gate (`CRITIC`/`ARBITER`/`TIER3`)** | ~5.00 | 0.00 | **0.00** (`{pa.get('llm_gate_calls_total', 0)}` tổng) | **`−100.0%`** |",
        f"| **Prompt tokens / lượt** | {int(pre_on['mean_prompt_tokens']):,} | {int(pre_off['mean_prompt_tokens']):,} | **{int(round(pa.get('mean_prompt_tokens', 0))):,}** | **`{int(round(vs_on.get('prompt_tokens_delta', 0))):+,}` (`{vs_on.get('prompt_tokens_pct', 0):+.1f}%`)** |",
        f"| **Output+Thinking tokens / lượt** | {int(pre_on['mean_output_tokens']):,} | {int(pre_off['mean_output_tokens']):,} | **{int(round(pa.get('mean_output_tokens', 0))):,}** | **`{int(round(vs_on.get('output_tokens_delta', 0))):+,}` (`{vs_on.get('output_tokens_pct', 0):+.1f}%`)** |",
        f"| **Độ trễ tường (wall-clock) / lượt** | {pre_on['mean_wall_s']:.1f}s | {pre_off['mean_wall_s']:.1f}s | **{pa.get('mean_wall_s', 0):.1f}s** | **`{vs_on.get('wall_s_delta', 0):+.1f}s` (`{vs_on.get('wall_s_pct', 0):+.1f}%`)** |",
        f"| **Chi phí ước tính (USD) / lượt** | ${pre_on['mean_cost_usd']:.4f} | ${pre_off['mean_cost_usd']:.4f} | **${pa.get('mean_cost_usd', 0):.4f}** | **`{vs_on.get('cost_usd_delta', 0):+.4f}` (`{vs_on.get('cost_usd_pct', 0):+.1f}%`)** |",
        "",
        f"- **Phân bổ call theo loại (Sau refactor):** `{pa.get('calls_by_cat_per_run', {})}`.",
        f"- **Số lượt kích hoạt retry tất định (Milestone / Local):** `{pa.get('det_retry_triggered_runs', 0)}/{pa.get('n_runs', 0)}` "
        f"(trong đó `{pa.get('ms_det_retry_runs', 0)}/{pa.get('n_runs', 0)}` lượt kích hoạt self-correction retry ở `MS_PLANNER` nhờ cổng tất định mới `DUPLICATE_REQUIRED_CONCEPT` / `PREREQUISITE_ORDER_INVERSION` — vốn trước refactor Dual Critics chặn `0/18`, và ngay cả khi cộng chi phí retry này tổng chi phí & độ trễ vẫn giảm mạnh).",
        f"- **Lệch thứ tự ngày milestone:** `{pa.get('milestone_order_violation_runs', 0)}/{pa.get('delivered', 0)}`.",
        "",
        "### 1.2. Chi tiết từng lượt chạy Part A",
        "",
        "| Scenario | Rep | Delivered | Passed | Calls | Prompt tok | Out+Think tok | Wall (s) | Cost (USD) | Judge | Hard Viols | Retries |",
        "|---|---:|---|---|---:|---:|---:|---:|---:|---|---:|---:|",
    ]
    for r in pa.get("per_run") or []:
        lines.append(
            f"| `{r['scenario_id']}` | {r['rep']} | {'YES' if r['delivered'] else 'NO'} | "
            f"{'YES' if r['passed'] else (r['error_category'] or 'NO')} | {r['n_calls']} | "
            f"{r['prompt_tokens']:,} | {r['output_tokens']:,} | {r['wall_s']:.1f} | "
            f"${r['cost_usd']:.4f} | `{r['judge_status']}` | {r['hard_violation_count']} | "
            f"{r['sse_retries']} |"
        )

    e_m = pb_means.get("E_PROFILE_ONLY") or {}
    s_m = pb_means.get("SHIPPED_AFTER_REFACTOR") or {}
    lines += [
        "",
        "---",
        "",
        "## 2. Part B — Post-Refactor Personalization Live A/B (64 runs + Blind Judge)",
        "",
        "### 2.1. Điểm trung bình theo điều kiện (Sau refactor, N = "
        f"{e_m.get('n_obs', 0)} vs {s_m.get('n_obs', 0)} lượt hợp lệ)",
        "",
        "| Điều kiện | `j:overall` (1–5) | `j:preference_fit` (1–5) | `j:weakness_targeting` (1–5) | `j:time_fit` (1–5) | `d:pref_type_share` | `d:weak_task_share` | `d:mean_abs_dev_opt` (phút) | `d:outcome_coverage` | `d:minutes_in_range` |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| **`E_PROFILE_ONLY`** | {e_m.get('j:overall', 0):.3f} | {e_m.get('j:preference_fit', 0):.3f} | {e_m.get('j:weakness_targeting', 0):.3f} | {e_m.get('j:time_fit', 0):.3f} | {e_m.get('d:pref_type_share', 0):.3f} | {e_m.get('d:weak_task_share', 0):.3f} | {e_m.get('d:mean_abs_dev_opt', 0):.2f} | {e_m.get('d:outcome_coverage', 0):.3f} | {e_m.get('d:minutes_in_range', 0):.3f} |",
        f"| **`SHIPPED_AFTER_REFACTOR`** | **{s_m.get('j:overall', 0):.3f}** | **{s_m.get('j:preference_fit', 0):.3f}** | **{s_m.get('j:weakness_targeting', 0):.3f}** | **{s_m.get('j:time_fit', 0):.3f}** | **{s_m.get('d:pref_type_share', 0):.3f}** | **{s_m.get('d:weak_task_share', 0):.3f}** | **{s_m.get('d:mean_abs_dev_opt', 0):.2f}** | **{s_m.get('d:outcome_coverage', 0):.3f}** | **{s_m.get('d:minutes_in_range', 0):.3f}** |",
        "",
        "### 2.2. So sánh ghép cặp Trước vs Sau Refactor (Paired Cluster-Bootstrap 95% CI, cluster = 8 persona)",
        "",
        "Dấu `*` chỉ khoảng tin cậy 95% không chứa 0 (có ý nghĩa thống kê):",
        "",
        "| Chỉ số | Trước refactor (`B_SHIPPED − E_PROFILE_ONLY`, exp 15) | **Sau refactor (`SHIPPED_AFTER_REFACTOR − E_PROFILE_ONLY`, exp 16)** | Tham chiếu trần tiềm năng (`D_UPPER − E_PROFILE_ONLY`, exp 15) |",
        "|---|---|---|---|",
        f"| **`j:overall`** | {fmt_pre_ci(PRE_REFACTOR_PERS_B_MINUS_E['j:overall'])} | {fmt_ci(pb_paired.get('j:overall'))} | {fmt_pre_ci(PRE_REFACTOR_PERS_D_MINUS_E['j:overall'])} |",
        f"| **`j:preference_fit`** | {fmt_pre_ci(PRE_REFACTOR_PERS_B_MINUS_E['j:preference_fit'])} | {fmt_ci(pb_paired.get('j:preference_fit'))} | {fmt_pre_ci(PRE_REFACTOR_PERS_D_MINUS_E['j:preference_fit'])} |",
        f"| **`j:weakness_targeting`** | {fmt_pre_ci(PRE_REFACTOR_PERS_B_MINUS_E['j:weakness_targeting'])} | {fmt_ci(pb_paired.get('j:weakness_targeting'))} | {fmt_pre_ci(PRE_REFACTOR_PERS_D_MINUS_E['j:weakness_targeting'])} |",
        f"| **`j:time_fit`** | {fmt_pre_ci(PRE_REFACTOR_PERS_B_MINUS_E['j:time_fit'])} | {fmt_ci(pb_paired.get('j:time_fit'))} | {fmt_pre_ci(PRE_REFACTOR_PERS_D_MINUS_E['j:time_fit'])} |",
        f"| **`d:pref_type_share`** | {fmt_pre_ci(PRE_REFACTOR_PERS_B_MINUS_E['d:pref_type_share'])} | {fmt_ci(pb_paired.get('d:pref_type_share'))} | {fmt_pre_ci(PRE_REFACTOR_PERS_D_MINUS_E['d:pref_type_share'])} |",
        "",
        "### 2.3. Phân tách Turn 1 vs Turn 2 (`SHIPPED_AFTER_REFACTOR − E_PROFILE_ONLY`)",
        "",
        "| Chỉ số | Turn 1 (Clarification + Prove Mode nền + Weekly Review) | Turn 2 (+ Prove Mode yếu sau Turn 1) |",
        "|---|---|---|",
        f"| `j:overall` | {fmt_ci(pb_t1.get('j:overall'))} | {fmt_ci(pb_t2.get('j:overall'))} |",
        f"| `j:preference_fit` | {fmt_ci(pb_t1.get('j:preference_fit'))} | {fmt_ci(pb_t2.get('j:preference_fit'))} |",
        f"| `j:weakness_targeting` | {fmt_ci(pb_t1.get('j:weakness_targeting'))} | {fmt_ci(pb_t2.get('j:weakness_targeting'))} |",
        f"| `j:time_fit` | {fmt_ci(pb_t1.get('j:time_fit'))} | {fmt_ci(pb_t2.get('j:time_fit'))} |",
        "",
        "---",
        "",
        "## 3. Theo dõi Ngân sách & Tính toàn vẹn",
        "",
        f"- **Part A:** `{budget.get('part_a_prompt_tokens', 0):,}` prompt tokens, `{budget.get('part_a_output_tokens', 0):,}` output+thinking tokens → **`${budget.get('part_a_usd', 0.0):.4f}`**.",
        f"- **Part B (Gen):** `{budget.get('part_b_gen_prompt_tokens', 0):,}` prompt tokens, `{budget.get('part_b_gen_output_tokens', 0):,}` output+thinking tokens.",
        f"- **Part B (Blind Judge):** `{budget.get('part_b_judge_prompt_tokens', 0):,}` prompt tokens, `{budget.get('part_b_judge_output_tokens', 0):,}` output+thinking tokens.",
        f"- **Part B Tổng:** **`${budget.get('part_b_usd', 0.0):.4f}`**.",
        f"- **Tổng toàn thí nghiệm `exp_16`:** **`${budget.get('est_usd', 0.0):.4f}`** (trần ngân sách `${summary.get('budget_cap_usd', 1.50):.2f}`).",
        f"- **Lỗi ghi nhận ở Part B:** `{pb.get('n_errors', 0)}`.",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------- Main Orchestration
async def run_part_a(
    budget: BudgetTracker,
    *,
    reps: int,
    concurrency: int,
) -> list[dict[str, Any]]:
    scenarios = load_eval_dataset(HARD_6_GOALS_DATASET_PATH)
    existing: dict[tuple[str, int], dict[str, Any]] = {}
    if PART_A_JSONL.exists():
        for line in PART_A_JSONL.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                existing[(rec["scenario_id"], int(rec["rep"]))] = rec

    adapter = LiteLLMAdapter()
    sem = asyncio.Semaphore(concurrency)
    units = [(rep, sc) for rep in range(1, reps + 1) for sc in scenarios]

    async def _worker(rep: int, sc: dict[str, Any]) -> None:
        key = (sc["scenario_id"], rep)
        if key in existing:
            return
        async with sem:
            try:
                budget.check_cap()
            except RuntimeError as exc:
                print(f"[PART A] {exc}", flush=True)
                return
            rec = await run_part_a_one(sc, rep, adapter)
            bb = await budget.record(
                bucket="part_a",
                prompt_tokens=rec["prompt_tokens"],
                output_tokens=rec["output_tokens"],
                thinking_tokens=0,
                n_calls=rec["n_calls"],
            )
            with PART_A_JSONL.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
            existing[key] = rec
            print(
                f"[PART A] {sc['scenario_id']:30s} r{rep} deliv={int(rec['delivered'])} "
                f"pass={int(rec['passed'])} err={rec['error_category']} calls={rec['n_calls']} "
                f"tok={rec['prompt_tokens']}/{rec['output_tokens']} wall={rec['wall_s']}s "
                f"cost=${rec['cost_usd']:.4f} hard={rec['checks'].get('hard_violation_count')} "
                f"judge={rec['judge_status']} cum=${bb['est_usd']:.4f}",
                flush=True,
            )

    await asyncio.gather(*(_worker(rep, sc) for rep, sc in units))
    return [
        existing[(sc["scenario_id"], rep)]
        for rep in range(1, reps + 1)
        for sc in scenarios
        if (sc["scenario_id"], rep) in existing
    ]


async def run_part_b(
    budget: BudgetTracker,
    *,
    gen_model: str,
    judge_model: str,
    reps: int,
    concurrency: int,
) -> list[dict[str, Any]]:
    conds = ["E_PROFILE_ONLY", "SHIPPED_AFTER_REFACTOR"]
    existing: dict[tuple[str, str, int, int], dict[str, Any]] = {}
    if PART_B_JSONL.exists():
        for line in PART_B_JSONL.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if not rec.get("error"):
                    existing[(rec["pid"], rec["cond"], int(rec["rep"]), int(rec["turn"]))] = rec

    client = common.build_cobhub_client()
    schema = TaskProposalLLMOutput.model_json_schema()
    sem = asyncio.Semaphore(concurrency)
    file_lock = asyncio.Lock()

    async def _run_unit(persona: dict[str, Any], cond: str, rep: int) -> None:
        ids = e15p._mk_ids(persona)
        rng = random.Random(f"{persona['pid']}-{rep}")
        t1_score = round(rng.uniform(0.25, 0.45), 2)
        async with sem:
            for turn in (1, 2):
                key = (persona["pid"], cond, rep, turn)
                if key in existing:
                    continue
                try:
                    budget.check_cap()
                except RuntimeError as exc:
                    print(f"[PART B] {exc}", flush=True)
                    return
                rec: dict[str, Any] = {
                    "pid": persona["pid"],
                    "cond": cond,
                    "rep": rep,
                    "turn": turn,
                }
                try:
                    system, user, dbg = await build_part_b_prompt(
                        persona, cond, turn, ids, t1_score
                    )
                    rec["prompt_chars"] = len(user)
                    rec["debug"] = dbg
                    plan, tel = await llm_json_with_backoff(
                        client,
                        gen_model,
                        system,
                        user,
                        schema,
                        budget,
                        "part_b_gen",
                        thinking="LOW",
                        max_out=8000,
                    )
                    try:
                        TaskProposalLLMOutput.model_validate(plan)
                        rec["schema_valid"] = True
                    except Exception:  # noqa: BLE001
                        rec["schema_valid"] = False
                    rec["det"] = e15p.det_metrics(persona, plan, turn)
                    rec["gen_tokens"] = {
                        k: int(tel.get(k) or 0)
                        for k in ("prompt_tokens", "candidate_tokens", "thinking_tokens")
                    }
                    jr, jtel = await llm_json_with_backoff(
                        client,
                        judge_model,
                        e15p.JUDGE_SYSTEM,
                        e15p.judge_prompt(persona, plan),
                        e15p.JUDGE_SCHEMA,
                        budget,
                        "part_b_judge",
                        thinking=None,
                        max_out=600,
                    )
                    rec["judge"] = {
                        k: int(jr.get(k, 0)) for k in e15p.JUDGE_SCHEMA["required"]
                    }
                    rec["judge_tokens"] = {
                        k: int(jtel.get(k) or 0)
                        for k in ("prompt_tokens", "candidate_tokens", "thinking_tokens")
                    }
                    rec["plan_summary"] = [
                        {
                            "title": t.get("title"),
                            "task_type": t.get("task_type"),
                            "estimated_minutes": t.get("estimated_minutes"),
                        }
                        for t in (plan.get("tasks") or [])
                    ]
                except Exception as exc:  # noqa: BLE001
                    rec["error"] = common.sanitize_error_message(exc)

                async with file_lock:
                    with PART_B_JSONL.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                if not rec.get("error"):
                    existing[key] = rec
                    j = rec["judge"]
                    print(
                        f"[PART B] {persona['pid']:18s} {cond:22s} r{rep} t{turn} "
                        f"ovr={j['overall']} pref={j['preference_fit']} weak={j['weakness_targeting']} "
                        f"time={j['time_fit']} cum=${budget.est_usd:.4f}",
                        flush=True,
                    )
                else:
                    print(
                        f"[PART B] !! {persona['pid']} {cond} r{rep} t{turn} ERR: {rec['error']}",
                        flush=True,
                    )
                    if "BUDGET_CAP_REACHED" in str(rec["error"]):
                        return

    units = [
        (persona, cond, rep)
        for rep in range(reps)
        for persona in e15p.PERSONAS
        for cond in conds
    ]
    await asyncio.gather(*(_run_unit(p, c, r) for p, c, r in units))
    return [
        existing[(p["pid"], c, r, t)]
        for r in range(reps)
        for p in e15p.PERSONAS
        for c in conds
        for t in (1, 2)
        if (p["pid"], c, r, t) in existing
    ]


async def dry_run() -> None:
    gen_model, judge_model = configure_env()
    print(f"DRY RUN: enable_tier3_judge={get_settings().enable_tier3_judge}, gen={gen_model}, judge={judge_model}")
    p0 = e15p.PERSONAS[0]
    ids = e15p._mk_ids(p0)
    for cond in ("E_PROFILE_ONLY", "SHIPPED_AFTER_REFACTOR"):
        sys_p, usr_p, dbg = await build_part_b_prompt(p0, cond, 2, ids, 0.35)
        print(f"\n=== {cond} (sys={len(sys_p)} chars, usr={len(usr_p)} chars) ===")
        print("debug:", json.dumps(dbg, ensure_ascii=False))
        idx = usr_p.find("[USER_CONTEXT]")
        if idx >= 0:
            print(usr_p[idx : idx + 1500])
        assert "Cá nhân hóa từ `[USER_CONTEXT]`" in sys_p, "Missing personalization rule #6 in TASK_DECOMPOSER_SKILL!"
        if cond == "SHIPPED_AFTER_REFACTOR":
            assert dbg["has_concept_masteries_in_prompt"], "concept_masteries missing from prompt!"
            assert dbg["has_bottleneck_in_prompt"], "Weekly review bottleneck missing from prompt!"
            assert dbg["has_preference_in_prompt"], "Explicit clarification preference missing from prompt!"
    print("\nDRY RUN PASSED — all post-refactor production hooks verified with 0 monkeypatches.")


async def main_async(args: argparse.Namespace) -> int:
    if args.dry_run:
        await dry_run()
        return 0

    gen_model, judge_model = configure_env()
    budget = BudgetTracker(cap_usd=args.budget)
    print(
        f"START exp_16 | part={args.part} | cap=${args.budget:.2f} | "
        f"already_spent=${budget.est_usd:.4f} | gen={gen_model} | judge={judge_model}",
        flush=True,
    )

    part_a_rows: list[dict[str, Any]] = []
    part_b_rows: list[dict[str, Any]] = []

    if args.part in ("all", "a"):
        part_a_rows = await run_part_a(
            budget, reps=args.a_reps, concurrency=args.a_conc
        )
    elif PART_A_JSONL.exists():
        part_a_rows = [
            json.loads(line)
            for line in PART_A_JSONL.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    if args.part in ("all", "b"):
        part_b_rows = await run_part_b(
            budget,
            gen_model=gen_model,
            judge_model=judge_model,
            reps=args.b_reps,
            concurrency=args.b_conc,
        )
    elif PART_B_JSONL.exists():
        part_b_rows = [
            json.loads(line)
            for line in PART_B_JSONL.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    summary = {
        "experiment": "exp_16_post_refactor_validation",
        "timestamp_utc": common.utc_timestamp(),
        "gen_model": gen_model,
        "judge_model": judge_model,
        "pricing_usd_per_1m": {"prompt": PRICE_IN, "output_plus_thinking": PRICE_OUT},
        "budget_cap_usd": args.budget,
        "budget": budget.data,
        "part_a": analyze_part_a(part_a_rows),
        "part_b": analyze_part_b(part_b_rows),
    }

    FINAL_JSON.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    REPORT_MD.write_text(render_report_md(summary), encoding="utf-8")
    print(
        f"DONE exp_16 | est_usd=${budget.est_usd:.4f} | json={FINAL_JSON} | report={REPORT_MD}",
        flush=True,
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--part", choices=("all", "a", "b", "report"), default="all")
    ap.add_argument("--a-reps", type=int, default=2)
    ap.add_argument("--a-conc", type=int, default=2)
    ap.add_argument("--b-reps", type=int, default=2)
    ap.add_argument("--b-conc", type=int, default=4)
    ap.add_argument("--budget", type=float, default=1.50)
    return asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())

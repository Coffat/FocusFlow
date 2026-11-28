"""Experiment 18: Long Roadmap Live Stress Test & Durable Checkpoint Resume Verification.

Live LLM verification directly against FocusFlow production code after shipping the
Adaptive Multi-Wave Pipeline:
  - Dynamic concurrency ceiling = 6 (`ai_decomposer_max_concurrency=6`, `ai_max_concurrent_llm_requests=6`)
  - Dynamic multi-wave budget (`calculate_multi_wave_pipeline_budget`: 55s + 42s*(waves-1), capped 300s)
  - Dynamic Quota TTL + heartbeat (`extend_reservation_ttl`)
  - Durable Checkpoint & Resume (`RedisMilestoneCheckpointStore` / `InMemoryMilestoneCheckpointStore`)

Zero modifications to `backend/src/`, `backend/tests/`, `frontend/`, or `.env`.
Never prints or leaks API keys.

3 Live Tests:
  Test 1: Re-run the exact 4 scenarios that timed out at 49.01s in exp_17
          (U03_PG_INTERNALS_MVCC_B, U04_CPP20_LOW_LATENCY_A,
           U07_VN_CONSTITUTIONAL_LAW_A, U08_MACROECONOMICS_POLICY_B) E2E.
  Test 2: Super-long roadmap stress test — 12 milestones (2 waves, 97s budget)
          and 16 milestones (3 waves, 139s budget) directly through
          `MilestoneScopedTaskDecomposer.decompose_and_validate(...)` with
          production defaults and quota heartbeat callback tracking.
  Test 3: Durable Checkpoint Resume on the 12-milestone roadmap:
          Run 1 simulates mid-flight gateway timeout from milestone #7 onward
          after milestones #1..#6 succeed and persist checkpoints -> expects
          `MilestoneDecompositionTimeoutError(completed_milestones=6, total_milestones=12)`.
          Run 2 immediately resumes with a fresh store client pointed at the
          same durable store (and no fault injection) -> verifies 6/12
          `from_checkpoint=True`, 0 LLM calls and 0 tokens for #1..#6, LLM calls
          only for #7..#12, and 0 hard violations on Tier 1 + Tier 2 + Coverage
          + Pedagogy Linter.

Pricing (identical to exp_15/exp_16/exp_17):
  $0.30 / 1M prompt tokens, $2.50 / 1M output+thinking tokens.
Budget safety:
  Hard ceiling $3.00 USD, safe stop at $2.90 USD.

Usage:
  uv --directory backend run python ../scripts/experiments/exp_18_long_roadmap_stress.py --dry-run
  uv --directory backend run python ../scripts/experiments/exp_18_long_roadmap_stress.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import sys
import time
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
import exp_16_post_refactor_validation as e16  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
from uuid6 import uuid7 as generate_uuid7  # noqa: E402

from src.account.infrastructure.adapters.learner_profile_query_adapter import (  # noqa: E402
    LearnerProfileQueryAdapter,
)
from src.account.public_api import LearnerProfileDTO  # noqa: E402
from src.planning.application.dtos.planning_dtos import (  # noqa: E402
    ClarificationAnswerItem,
)
from src.planning.application.ports.milestone_checkpoint_port import (  # noqa: E402
    InMemoryMilestoneCheckpointStore,
    MilestoneCheckpointStorePort,
    RedisMilestoneCheckpointStore,
)
from src.planning.application.services.learning_quality import (  # noqa: E402
    validate_adaptive_milestones,
    validate_task_coverage,
)
from src.planning.application.services.milestone_scoped_decomposer import (  # noqa: E402
    MilestoneDecompositionTimeoutError,
    MilestoneScopedTaskDecomposer,
    MilestoneSubjobProgress,
    calculate_dynamic_subjob_concurrency,
    calculate_multi_wave_pipeline_budget,
)
from src.planning.application.services.pedagogy_linter import (  # noqa: E402
    lint_milestone_pedagogy,
    lint_task_pedagogy,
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
from src.planning.domain.models.goal import Goal, GoalStatus  # noqa: E402
from src.planning.domain.models.milestone import Milestone, MilestoneStatus  # noqa: E402
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus  # noqa: E402
from src.planning.domain.models.schedule import ScheduleProposalStatus  # noqa: E402
from src.planning.domain.services.spatio_temporal_engine import (  # noqa: E402
    NonSplittableTaskClassifier,
    SpatioTemporalRuleEngine,
)
from src.planning.domain.services.validation_types import (  # noqa: E402
    AvailabilityConfigurationDTO,
    safe_parse_iso_date,
)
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
from tests.ai_evals.eval_runner import _build_availability  # noqa: E402

# --------------------------------------------------------------------------- Constants & Paths
PRICE_IN = 0.30   # USD per 1M prompt tokens
PRICE_OUT = 2.50  # USD per 1M output + thinking tokens
HARD_BUDGET_CEILING_USD = 3.00
DEFAULT_SAFE_STOP_USD = 2.90

OUT_DIR = common.EXPERIMENTS_OUT_DIR / "exp_18_long_roadmap"
RESULTS_JSON = OUT_DIR / "results.json"
BUDGET_JSON = OUT_DIR / "budget.json"
EXP17_GOALS_JSONL = common.EXPERIMENTS_OUT_DIR / "exp_17_unseen" / "unseen_18_goals.jsonl"
EXP17_PART_A_JSONL = common.EXPERIMENTS_OUT_DIR / "exp_17_unseen" / "part_a_runs.jsonl"

TEST1_SCENARIO_IDS = (
    "U03_PG_INTERNALS_MVCC_B",
    "U04_CPP20_LOW_LATENCY_A",
    "U07_VN_CONSTITUTIONAL_LAW_A",
    "U08_MACROECONOMICS_POLICY_B",
)

REDIS_LOCAL_URL = "redis://localhost:6379/0"
REDIS_TEST3_KEY_PREFIX = "ff:exp18:resume_test:"

_MILESTONE_SEQ_RE = re.compile(r'"milestone_sequence_order"\s*:\s*(\d+)')
_MILESTONE_ID_RE = re.compile(r"MILESTONE_IDS:\s*\[([^\]]+)\]")


# --------------------------------------------------------------------------- Budget & Env
def compute_cost_usd(prompt_tokens: int, output_plus_thinking_tokens: int) -> float:
    return (prompt_tokens / 1e6) * PRICE_IN + (output_plus_thinking_tokens / 1e6) * PRICE_OUT


class BudgetTracker:
    def __init__(self, cap_usd: float = DEFAULT_SAFE_STOP_USD, *, resume: bool = False) -> None:
        self.cap_usd = min(float(cap_usd), HARD_BUDGET_CEILING_USD)
        self._lock = asyncio.Lock()
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        if resume and BUDGET_JSON.exists():
            self.data = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
            self.data["safe_stop_usd"] = self.cap_usd
            self.data.setdefault("buckets", {})
            self.data["buckets"].setdefault(
                "prior_rerun_discarded",
                {
                    "prompt_tokens": 0,
                    "output_tokens": 0,
                    "thinking_tokens": 0,
                    "calls": 0,
                    "est_usd": 0.0,
                },
            )
            # Move previous test2/test3 spend into prior_rerun_discarded so total spend remains 100% honest
            for old_b in ("test2_super_long", "test3_checkpoint_resume"):
                if old_b in self.data["buckets"]:
                    ob = self.data["buckets"][old_b]
                    pb = self.data["buckets"]["prior_rerun_discarded"]
                    pb["prompt_tokens"] += int(ob.get("prompt_tokens", 0))
                    pb["output_tokens"] += int(ob.get("output_tokens", 0))
                    pb["thinking_tokens"] += int(ob.get("thinking_tokens", 0))
                    pb["calls"] += int(ob.get("calls", 0))
                    pb["est_usd"] = round(
                        compute_cost_usd(
                            pb["prompt_tokens"], pb["output_tokens"] + pb["thinking_tokens"]
                        ),
                        5,
                    )
                    self.data["buckets"][old_b] = {
                        "prompt_tokens": 0,
                        "output_tokens": 0,
                        "thinking_tokens": 0,
                        "calls": 0,
                        "est_usd": 0.0,
                    }
        else:
            self.data = {
                "pricing_usd_per_1m": {"prompt": PRICE_IN, "output_plus_thinking": PRICE_OUT},
                "hard_ceiling_usd": HARD_BUDGET_CEILING_USD,
                "safe_stop_usd": self.cap_usd,
                "prompt_tokens": 0,
                "output_tokens": 0,
                "thinking_tokens": 0,
                "output_plus_thinking_tokens": 0,
                "calls": 0,
                "est_usd": 0.0,
                "buckets": {
                    "test1_exp17_retest": {
                        "prompt_tokens": 0,
                        "output_tokens": 0,
                        "thinking_tokens": 0,
                        "calls": 0,
                        "est_usd": 0.0,
                    },
                    "test2_super_long": {
                        "prompt_tokens": 0,
                        "output_tokens": 0,
                        "thinking_tokens": 0,
                        "calls": 0,
                        "est_usd": 0.0,
                    },
                    "test3_checkpoint_resume": {
                        "prompt_tokens": 0,
                        "output_tokens": 0,
                        "thinking_tokens": 0,
                        "calls": 0,
                        "est_usd": 0.0,
                    },
                },
            }
        self._flush()

    def _flush(self) -> None:
        BUDGET_JSON.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")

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
        ot = int(output_tokens or 0)
        tt = int(thinking_tokens or 0)
        async with self._lock:
            self.data["prompt_tokens"] += pt
            self.data["output_tokens"] += ot
            self.data["thinking_tokens"] += tt
            self.data["output_plus_thinking_tokens"] += ot + tt
            self.data["calls"] += int(n_calls)
            b = self.data["buckets"][bucket]
            b["prompt_tokens"] += pt
            b["output_tokens"] += ot
            b["thinking_tokens"] += tt
            b["calls"] += int(n_calls)
            b["est_usd"] = round(compute_cost_usd(b["prompt_tokens"], b["output_tokens"] + b["thinking_tokens"]), 5)
            self.data["est_usd"] = round(
                compute_cost_usd(self.data["prompt_tokens"], self.data["output_plus_thinking_tokens"]),
                5,
            )
            self._flush()
            return dict(self.data)


def configure_production_live_env() -> dict[str, Any]:
    """Load credentials from .env without printing secrets, using exact production multi-wave defaults."""
    vals: dict[str, str] = {}
    for p in (common.BACKEND_DIR / ".env", common.REPO_ROOT / ".env"):
        if p.exists():
            vals.update({k: v for k, v in dotenv_values(p).items() if v})
    for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL_LOW", "LLM_MODEL_MEDIUM", "LLM_MODEL_HIGH"):
        if k in vals and not os.environ.get(k):
            os.environ[k] = vals[k]  # never printed

    # Configure CobHub/Gemini live adapter via existing helper, then enforce EXACT production
    # Adaptive Multi-Wave Pipeline settings (concurrency=6, base=55s, +42s/wave, max=300s).
    e14._configure_live_environment()
    os.environ["AI_DECOMPOSER_MAX_CONCURRENCY"] = "6"
    os.environ["AI_MAX_CONCURRENT_LLM_REQUESTS"] = "6"
    os.environ["AI_SSE_PIPELINE_TIMEOUT_SECONDS"] = "55.0"
    os.environ["AI_MULTI_WAVE_EXTRA_SECONDS_PER_WAVE"] = "42.0"
    os.environ["AI_MULTI_WAVE_MAX_PIPELINE_TIMEOUT_SECONDS"] = "300.0"
    os.environ["AI_TASK_DECOMPOSER_TIMEOUT_SECONDS"] = "36.0"
    os.environ["AI_PROPOSAL_FINALIZE_RESERVE_SECONDS"] = "6.0"
    os.environ["AI_MIN_RETRY_REMAINING_SECONDS"] = "12.0"
    os.environ.pop("ENABLE_TIER3_JUDGE", None)
    get_settings.cache_clear()

    s = get_settings()
    assert s.ai_decomposer_max_concurrency == 6, f"Expected 6, got {s.ai_decomposer_max_concurrency}"
    assert s.ai_max_concurrent_llm_requests == 6, f"Expected 6, got {s.ai_max_concurrent_llm_requests}"
    assert float(s.ai_sse_pipeline_timeout_seconds) == 55.0
    assert float(s.ai_multi_wave_extra_seconds_per_wave) == 42.0
    assert float(s.ai_multi_wave_max_pipeline_timeout_seconds) == 300.0
    assert s.enable_tier3_judge is False
    return {
        "llm_model": str(os.environ.get("LLM_MODEL_MEDIUM") or s.llm_model),
        "ai_decomposer_max_concurrency": s.ai_decomposer_max_concurrency,
        "ai_max_concurrent_llm_requests": s.ai_max_concurrent_llm_requests,
        "ai_sse_pipeline_timeout_seconds": float(s.ai_sse_pipeline_timeout_seconds),
        "ai_multi_wave_extra_seconds_per_wave": float(s.ai_multi_wave_extra_seconds_per_wave),
        "ai_multi_wave_max_pipeline_timeout_seconds": float(
            s.ai_multi_wave_max_pipeline_timeout_seconds
        ),
        "ai_task_decomposer_timeout_seconds": float(s.ai_task_decomposer_timeout_seconds),
        "ai_proposal_finalize_reserve_seconds": float(s.ai_proposal_finalize_reserve_seconds),
        "enable_tier3_judge": bool(s.enable_tier3_judge),
    }


# --------------------------------------------------------------------------- Instrumented Adapters
class TrackingQuotaFacade(e14._InMemQuotaFacade):
    """Extends in-memory quota facade to track dynamic initial TTL & heartbeat TTL extensions."""

    def __init__(self) -> None:
        super().__init__()
        self.reserved_ttls: list[dict[str, Any]] = []
        self.heartbeat_extensions: list[dict[str, Any]] = []
        self.usage_records: list[dict[str, Any]] = []

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "ROADMAP_GENERATION",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID:
        rid = await super().reserve_quota(
            user_id=user_id,
            operation_type=operation_type,
            cost=cost,
            ttl_seconds=ttl_seconds,
        )
        self.reserved_ttls.append(
            {
                "reservation_id": str(rid),
                "operation_type": operation_type,
                "ttl_seconds": int(ttl_seconds),
                "at_monotonic": round(time.perf_counter(), 3),
            }
        )
        return rid

    async def extend_reservation_ttl(
        self,
        reservation_id: UUID,
        *,
        ttl_seconds: int = 120,
    ) -> bool:
        self.heartbeat_extensions.append(
            {
                "reservation_id": str(reservation_id),
                "ttl_seconds": int(ttl_seconds),
                "at_monotonic": round(time.perf_counter(), 3),
            }
        )
        return True

    async def record_attempt_usage(self, **kwargs: Any) -> None:
        self.usage_records.append(
            {
                "action_type": kwargs.get("action_type"),
                "usage_source": kwargs.get("usage_source"),
                "prompt_tokens": int(kwargs.get("prompt_tokens") or 0),
                "completion_tokens": int(kwargs.get("completion_tokens") or 0),
                "thinking_tokens": int(kwargs.get("thinking_tokens") or 0),
                "status": kwargs.get("status"),
                "idempotency_key": kwargs.get("idempotency_key"),
            }
        )


def _extract_milestone_seq(user_prompt: str) -> int | None:
    m = _MILESTONE_SEQ_RE.search(user_prompt)
    return int(m.group(1)) if m else None


def _extract_milestone_id(user_prompt: str) -> str | None:
    m = _MILESTONE_ID_RE.search(user_prompt)
    return m.group(1).strip() if m else None


class Exp18RecordingLLMProvider(LLMProviderPort):
    """DI observer wrapping LiteLLMAdapter with per-milestone call & token attribution."""

    def __init__(
        self,
        inner: LiteLLMAdapter,
        *,
        budget: BudgetTracker | None = None,
        bucket: str = "test1_exp17_retest",
    ) -> None:
        self._inner = inner
        self._budget = budget
        self._bucket = bucket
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

    def resolve_model_for_thinking_level(self, thinking_level: str | None = None) -> str:
        fn = getattr(self._inner, "resolve_model_for_thinking_level", None)
        if callable(fn):
            return str(fn(thinking_level))
        return self.model_identifier

    @staticmethod
    def _categorize(system_prompt: str, user_prompt: str) -> str:
        if "GENERATE_PROPOSAL_TASKS" in user_prompt or "learning-task-decomposer" in system_prompt:
            return "DECOMPOSER"
        if "[PROPOSAL_PAYLOAD]" in user_prompt:
            return "JUDGE_TIER3"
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
        if self._budget is not None:
            self._budget.check_cap()

        cat = self._categorize(system_prompt, user_prompt)
        m_seq = _extract_milestone_seq(user_prompt)
        m_id = _extract_milestone_id(user_prompt)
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
                    "milestone_seq": m_seq,
                    "milestone_id": m_id,
                    "ms": round((time.perf_counter() - t0) * 1000.0, 1),
                    "pt": 0,
                    "ot": 0,
                    "tt": 0,
                    "status": f"ERR:{type(exc).__name__}",
                }
            )
            raise

        pt = int(res.prompt_tokens or 0)
        ot = int(res.output_tokens or 0)
        tt = int(res.thinking_tokens or 0)
        self.calls.append(
            {
                "cat": cat,
                "milestone_seq": m_seq,
                "milestone_id": m_id,
                "ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "pt": pt,
                "ot": ot,
                "tt": tt,
                "status": "OK",
            }
        )
        if self._budget is not None:
            await self._budget.record(
                bucket=self._bucket,
                prompt_tokens=pt,
                output_tokens=ot,
                thinking_tokens=tt,
                n_calls=1,
            )
        return res

    async def stream_structured(
        self, *, system_prompt: str, user_prompt: str
    ) -> AsyncIterator[str]:
        del system_prompt, user_prompt
        yield "{}"


class MidflightTimeoutLLMProvider(LLMProviderPort):
    """Wraps an LLMProviderPort so milestones >= `fail_from_sequence` raise TimeoutError.

    Milestones 1..(fail_from_sequence - 1) execute real LLM calls and save durable checkpoints.
    Milestones >= fail_from_sequence simulate a mid-flight gateway timeout immediately.
    """

    def __init__(
        self,
        inner: Exp18RecordingLLMProvider,
        *,
        fail_from_sequence: int = 7,
    ) -> None:
        self._inner = inner
        self._fail_from_sequence = int(fail_from_sequence)
        self.simulated_timeout_sequences: list[int] = []

    @property
    def supports_native_structured_output(self) -> bool:
        return self._inner.supports_native_structured_output

    @property
    def model_identifier(self) -> str:
        return self._inner.model_identifier

    @property
    def last_model_used(self) -> str | None:
        return self._inner.last_model_used

    @property
    def last_degraded_model_used(self) -> bool:
        return self._inner.last_degraded_model_used

    def resolve_model_for_thinking_level(self, thinking_level: str | None = None) -> str:
        return self._inner.resolve_model_for_thinking_level(thinking_level)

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
        m_seq = _extract_milestone_seq(user_prompt)
        if m_seq is not None and m_seq >= self._fail_from_sequence:
            self.simulated_timeout_sequences.append(m_seq)
            raise TimeoutError("simulated_midflight_gateway_timeout")
        return await self._inner.generate_structured(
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

    async def stream_structured(
        self, *, system_prompt: str, user_prompt: str
    ) -> AsyncIterator[str]:
        async for chunk in self._inner.stream_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        ):
            yield chunk


# --------------------------------------------------------------------------- Independent Hard Audit
def audit_proposal_deterministic(
    *,
    pdata: dict[str, Any] | None,
    milestones: Sequence[Milestone],
    availability: AvailabilityConfigurationDTO,
    target_date: date,
    memory_items: Sequence[Any] = (),
    prerequisite_graphs: Sequence[Any] = (),
) -> dict[str, Any]:
    """Run independent Tier 1 + Tier 2 + Coverage + DAG + Pedagogy Linter audit."""
    if pdata is None:
        return {"recheck_error": "no_proposal", "hard_violation_count": -1, "hard_violation_any": True}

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
    t2v, soft_warnings = ProposalValidationGateOrchestrator.run_tier2_gate(
        pdata,
        availability=availability,
        existing_tasks=(),
        current_roadmap_target_date=target_date,
        allow_unscheduled_tasks=True,
    )
    tasks = [t for t in (pdata.get("tasks") or []) if isinstance(t, dict)]
    deps = [d for d in (pdata.get("dependencies") or []) if isinstance(d, dict)]
    blocks = [b for b in (pdata.get("schedule_blocks") or []) if isinstance(b, dict)]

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
    msv = validate_adaptive_milestones(ms_dicts, prerequisite_graphs=prerequisite_graphs)
    ms_ped = lint_milestone_pedagogy(ms_dicts)

    # Local per-milestone pedagogy lint (fail-closed production scope)
    tasks_by_mid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in tasks:
        tasks_by_mid[str(t.get("milestone_id", ""))].append(t)
    local_ped_hard: list[str] = []
    local_ped_adv: list[str] = []
    for m in milestones:
        ml = lint_task_pedagogy(
            tasks_by_mid.get(str(m.id), []),
            [m],
            memory_items=memory_items,
            concept_masteries=(),
        )
        local_ped_hard.extend(v.rule_code for v in ml.hard_violations)
        local_ped_adv.extend(ml.advisory_warnings)

    global_ped = lint_task_pedagogy(
        tasks,
        milestones,
        memory_items=memory_items,
        concept_masteries=(),
    )
    global_ped_hard = [v.rule_code for v in global_ped.hard_violations]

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
    total_task_minutes = sum(int(t.get("estimated_minutes") or 0) for t in tasks)
    tasks_per_milestone = {
        m.sequence_order: len(tasks_by_mid.get(str(m.id), []))
        for m in sorted(milestones, key=lambda x: x.sequence_order)
    }

    codes = lambda vs: sorted({str(getattr(v, "rule_code", v)) for v in vs})  # noqa: E731
    hard_t1 = codes(t1v)
    hard_t2 = codes(t2v)
    hard_cov = codes(covv)
    hard_ms = codes(msv)
    hard_ms_ped = [v.rule_code for v in ms_ped.hard_violations]

    hard_violation_count = (
        len(t1v) + len(t2v) + len(covv) + len(msv) + len(hard_ms_ped) + len(local_ped_hard)
    )
    if not dag_acyclic:
        hard_violation_count += 1
    if not prereq_ordered:
        hard_violation_count += 1
    if sensitive_split_count > 0:
        hard_violation_count += sensitive_split_count

    return {
        "recheck_error": None,
        "task_count": len(tasks),
        "dependency_count": len(deps),
        "schedule_block_count": len(blocks),
        "total_task_minutes": total_task_minutes,
        "tasks_per_milestone": tasks_per_milestone,
        "unscheduled_count": unscheduled_count,
        "feasibility_verdict": pdata.get("feasibility_verdict"),
        "dag_acyclic": dag_acyclic,
        "prereq_ordered": prereq_ordered,
        "sensitive_split_count": sensitive_split_count,
        "hard_t1": hard_t1,
        "hard_t2": hard_t2,
        "hard_cov": hard_cov,
        "hard_ms": hard_ms,
        "hard_ms_pedagogy": hard_ms_ped,
        "hard_local_task_pedagogy": sorted(set(local_ped_hard)),
        "global_task_pedagogy_hard": sorted(set(global_ped_hard)),
        "global_task_pedagogy_advisories": list(global_ped.advisory_warnings),
        "local_pedagogy_advisories": list(dict.fromkeys(local_ped_adv)),
        "soft_warnings_count": len(soft_warnings),
        "hard_violation_count": hard_violation_count,
        "hard_violation_any": hard_violation_count > 0,
    }


# --------------------------------------------------------------------------- Super-Long Fixtures (Test 2 & Test 3)
def _build_super_long_roadmap_12m() -> dict[str, Any]:
    """12-milestone (2 waves) 6-month roadmap: Full-Stack Distributed Systems Engineer."""
    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    start_date = date(2026, 11, 2)
    target_date = date(2027, 5, 3)  # 26 weeks (~6 months)
    uid = generate_uuid7()
    gid = generate_uuid7()
    rid = generate_uuid7()

    avail_dict = {
        "mode": "MODE_A",
        "daily_quota_minutes": {
            "monday": 90,
            "tuesday": 90,
            "wednesday": 90,
            "thursday": 90,
            "friday": 90,
            "saturday": 150,
            "sunday": 0,
        },
        "default_daily_quota_minutes": 90,
        "availability_slots": [],
        "disabled_weekdays": ["sunday"],
    }
    availability = _build_availability(avail_dict)

    goal = Goal(
        id=gid,
        user_id=uid,
        title="Full-Stack Distributed Systems Engineer — Go, PostgreSQL, Kafka, Kubernetes & Observability",
        raw_description=(
            "Xây dựng năng lực kỹ sư hệ thống phân tán toàn diện trong 6 tháng: Go concurrency & network I/O, "
            "PostgreSQL internals & distributed data modeling, gRPC/Protobuf microservices, Apache Kafka event streaming "
            "& Outbox/Saga, Redis caching & distributed locks, Kubernetes production orchestration, OpenTelemetry "
            "observability, chaos testing & vận hành hệ thống chịu lỗi mức production."
        ),
        target_date=target_date,
        prior_knowledge_level="INTERMEDIATE",
        status=GoalStatus.ACTIVE,
        clarification_context=(
            "PRIOR_KNOWLEDGE: Đã làm backend REST API 2 năm với Python/Node.js và SQL cơ bản; mới bắt đầu Go, Kafka và Kubernetes.\n"
            "TARGET_OUTCOME: Tự thiết kế, triển khai và stress-test hệ thống order/ledger phân tán chạy Go + PostgreSQL + Kafka + K8s có dashboard OpenTelemetry.\n"
            "LEARNING_PREFERENCE: 65% thực hành coding & vận hành lab trên Docker/Kind, 35% đọc kiến trúc hệ thống phân tán (DDIA, RFC).\n"
            "TIME_COMMITMENT: 10 giờ/tuần (90 phút T2-T6, 150 phút T7, nghỉ Chủ Nhật) trong 6 tháng."
        ),
        created_at=now,
        updated_at=now,
    )
    roadmap = Roadmap(
        id=rid,
        user_id=uid,
        goal_id=gid,
        title=goal.title,
        description=goal.raw_description,
        status=RoadmapStatus.INITIALIZED,
        start_date=start_date,
        target_date=target_date,
        created_at=now,
        updated_at=now,
    )

    specs = [
        (
            1,
            "Nền tảng Go Concurrency, Memory Model & Context Cancellation",
            "Làm chủ goroutine scheduler (GMP), buffered/unbuffered channels, select, sync primitives và propagation context timeout.",
            360,
            (
                "Triển khai worker pool Go hỗ trợ graceful shutdown bằng context.WithTimeout không rò rỉ goroutine",
                "Phát hiện và sửa triệt để data race trên shared state bằng go test -race và sync.Mutex/atomic",
            ),
            "Hoàn thành repo worker-pool đạt 0 data race dưới `go test -race -count=50` và benchmark throughput ổn định.",
            ("go_goroutines_gmp", "go_channels_select", "go_context_cancellation"),
        ),
        (
            2,
            "Thiết kế Network Services bằng Go: HTTP/2, gRPC & Protobuf Contracts",
            "Thiết kế hợp đồng API hai chiều bằng Protobuf v3, gRPC unary/streaming, interceptor timeout/retry và deadline propagation.",
            360,
            (
                "Định nghĩa schema Protobuf tương thích ngược và sinh mã gRPC server/client bằng buf",
                "Cài đặt gRPC interceptor xử lý deadline propagation, structured error codes và exponential backoff retry",
            ),
            "Chạy thành công 2 dịch vụ Go giao tiếp qua gRPC với integration test kiểm tra timeout, cancellation và lỗi chuẩn gRPC status.",
            ("protobuf_schema_evolution", "grpc_streaming_interceptors", "deadline_propagation"),
        ),
        (
            3,
            "PostgreSQL Storage Internals, Indexing & MVCC Isolation",
            "Nắm vững kiến trúc Heap Page, B-Tree/GIN/BRIN index, MVCC snapshot isolation, lock contention và đọc EXPLAIN ANALYZE.",
            420,
            (
                "Phân tích kế hoạch thực thi bằng EXPLAIN (ANALYZE, BUFFERS) để loại bỏ Sequential Scan và giảm latency truy vấn dưới 20ms",
                "Tái hiện và xử lý các dị thường đồng thời (Lost Update, Serialization Failure) bằng SELECT FOR UPDATE và Serializable",
            ),
            "Xuất báo cáo tối ưu 5 truy vấn phức tạp trên tập dữ liệu 1 triệu bản ghi kèm kết quả EXPLAIN trước/sau.",
            ("postgres_mvcc_isolation", "postgres_btree_indexing", "postgres_explain_analyze"),
        ),
        (
            4,
            "Distributed Data Modeling, Connection Pooling & Sharding Patterns",
            "Áp dụng PgBouncer transaction pooling, partitioning theo thời gian/hash, Read Replica routing và chuẩn hóa schema chịu tải ghi cao.",
            360,
            (
                "Cấu hình PgBouncer ở chế độ transaction pooling và đo giới hạn kết nối đồng thời bằng pgbench",
                "Thiết kế bảng partitioned theo dải thời gian và chiến lược định tuyến đọc/ghi tách biệt replica",
            ),
            "Hệ thống thử nghiệm chịu tải 500 kết nối đồng thời qua PgBouncer không chạm max_connections của PostgreSQL.",
            ("pgbouncer_connection_pooling", "postgres_table_partitioning", "read_replica_routing"),
        ),
        (
            5,
            "Caching Phân tán với Redis: Eviction, Stampede & Distributed Locks",
            "Thiết kế tầng cache Redis chịu lỗi: Cache-Aside vs Write-Through, chống Cache Stampede (singleflight), Rate Limiting và fencing tokens.",
            360,
            (
                "Cài đặt lớp cache-aside kết hợp singleflight ngăn cache stampede khi khóa nóng hết hạn đồng loạt",
                "Triển khai thuật toán Sliding Window Rate Limiter bằng Redis Lua script đảm bảo tính nguyên tử",
            ),
            "Pass bài kiểm tải 2,000 req/s với cache hit ratio >= 90% và Lua rate limiter vượt qua kiểm thử cạnh tranh đồng thời.",
            ("redis_cache_patterns", "redis_lua_rate_limiting", "distributed_fencing_tokens"),
        ),
        (
            6,
            "Apache Kafka Core: KRaft, Partitioning & Consumer Group Rebalancing",
            "Nắm cơ chế Append-only Log, phân vùng khóa (partition key), ISR replication, acks=all và Cooperative Sticky Rebalancing.",
            420,
            (
                "Dựng cụm Kafka 3-broker chế độ KRaft với replication factor 3 và min.insync.replicas=2 trên Docker",
                "Đo lường độ trễ và độ ổn định thứ tự thông điệp khi 1 consumer rời/nhập nhóm dưới tải liên tục",
            ),
            "Chạy kịch bản dừng đột ngột 1 broker mà không mất dữ liệu (0 message loss) và consumer lag hồi phục dưới 10 giây.",
            ("kafka_kraft_architecture", "kafka_partition_ordering", "kafka_consumer_rebalancing"),
        ),
        (
            7,
            "Event-Driven Reliability: Transactional Outbox, Idempotency & Saga",
            "Đảm bảo tính nhất quán dữ liệu liên dịch vụ bằng Transactional Outbox, Idempotent Consumer, Dead-Letter Topic và Orchestrated Saga.",
            420,
            (
                "Cài đặt Transactional Outbox kết hợp bảng processed_events bảo đảm xử lý ít nhất một lần không trùng lặp nghiệp vụ",
                "Thiết kế luồng Saga đa bước (Đặt hàng -> Giữ kho -> Thanh toán) có hành động bù trừ khi thanh toán thất bại",
            ),
            "Integration test chứng minh giao dịch không bị trạng thái nửa vời khi bơm trùng message 5 lần và mô phỏng lỗi thanh toán.",
            ("transactional_outbox_pattern", "idempotent_event_consumer", "distributed_saga_compensation"),
        ),
        (
            8,
            "Containerization Chuẩn Production & Bảo mật Image",
            "Tối ưu multi-stage Dockerfile cho Go (distroless/scratch), quản lý tín hiệu PID 1, non-root user, SBOM và quét lỗ hổng CVE.",
            360,
            (
                "Xây dựng multi-stage Dockerfile cho dịch vụ Go chạy trên image distroless kích thước dưới 25MB với user non-root",
                "Cấu hình healthcheck, xử lý SIGTERM hoàn tất in-flight request và quét lỗ hổng bằng Trivy trong pipeline",
            ),
            "Image đầu ra đạt kích thước <25MB, 0 lỗ hổng CRITICAL/HIGH từ Trivy và dừng sạch không rớt request khi nhận SIGTERM.",
            ("docker_multistage_distroless", "container_signal_handling", "container_security_scanning"),
        ),
        (
            9,
            "Kubernetes Production Orchestration: Workloads, Probes & Autoscaling",
            "Triển khai dịch vụ lên cụm Kind/K8s với Deployment, StatefulSet, Liveness/Readiness Probes, PodDisruptionBudget, HPA và NetworkPolicy.",
            420,
            (
                "Viết manifest Kubernetes đầy đủ resource requests/limits, readiness/liveness probes và rolling update zero-downtime",
                "Cấu hình HorizontalPodAutoscaler (HPA) và PodDisruptionBudget rồi kiểm chứng co giãn pod dưới tải k6",
            ),
            "Thực hiện rolling upgrade phiên bản mới dưới tải k6 liên tục đạt tỷ lệ lỗi 0% và HPA tự scale lên khi CPU > 70%.",
            ("kubernetes_deployments_probes", "kubernetes_hpa_pdb", "kubernetes_network_policy"),
        ),
        (
            10,
            "Observability Ba Trụ Cột: OpenTelemetry Traces, Prometheus Metrics & Logs",
            "Gắn chuẩn OpenTelemetry SDK cho Go/gRPC/Kafka/Postgres: Distributed Tracing (Tempo/Jaeger), RED/USE Metrics (Prometheus) và Structured Logs.",
            420,
            (
                "Truyền W3C TraceContext xuyên suốt từ HTTP Gateway -> gRPC -> Kafka -> Worker và hiển thị trace liền mạch",
                "Xây dựng dashboard Grafana theo dõi bộ chỉ số RED (Rate, Errors, Duration p95/p99) và thiết lập rule cảnh báo SLO",
            ),
            "Truy vết thành công một giao dịch đầu-cuối qua 3 dịch vụ trên Grafana Tempo và kích hoạt cảnh báo giả lập burn-rate SLO.",
            ("opentelemetry_distributed_tracing", "prometheus_red_metrics", "slo_error_budget_alerting"),
        ),
        (
            11,
            "Resilience Patterns, Load Testing & Chaos Engineering",
            "Cài đặt Circuit Breaker, Bulkhead, Load Shedding, viết kịch bản kiểm tải bằng k6 và diễn tập sự cố mạng/latency bằng Toxiproxy.",
            360,
            (
                "Cài đặt Circuit Breaker và Bulkhead cô lập lỗi từ dịch vụ phụ thuộc chậm mà không làm sập toàn hệ thống",
                "Chạy kịch bản chaos bơm độ trễ 800ms và mất gói 10% bằng Toxiproxy kết hợp kiểm tải k6 để xác định điểm gãy",
            ),
            "Báo cáo kiểm thử tải và chaos ghi rõ p95/p99 latency, ngưỡng chịu tải cực đại và bằng chứng circuit breaker mở/đóng đúng.",
            ("circuit_breaker_bulkhead", "k6_load_testing", "chaos_fault_injection"),
        ),
        (
            12,
            "Capstone Hệ thống Order-Ledger Phân tán & Diễn tập GameDay",
            "Tích hợp toàn bộ stack Go + PostgreSQL + Redis + Kafka + Kubernetes + OpenTelemetry thành hệ thống Order-Ledger hoàn chỉnh và diễn tập sự cố.",
            420,
            (
                "Triển khai đồng bộ hệ thống Order-Ledger đa dịch vụ lên cụm Kubernetes cục bộ với CI/CD tự động chạy test",
                "Thực hiện buổi GameDay xử lý 2 kịch bản sự cố thật (kill Kafka broker và chậm DB) dựa trên runbook và dashboard observability",
            ),
            "Bàn giao kho mã nguồn hoàn chỉnh, kiến trúc ADR, tài liệu runbook sự cố và báo cáo hậu kiểm GameDay đạt SLO >= 99.5%.",
            ("distributed_system_capstone", "production_runbook_gameday", "architecture_postmortem"),
        ),
    ]

    milestones: list[Milestone] = []
    prev_id: UUID | None = None
    for seq, title, desc, effort, outcomes, criteria, concepts in specs:
        mid = generate_uuid7()
        m = Milestone(
            id=mid,
            roadmap_id=rid,
            sequence_order=seq,
            title=title,
            description=desc,
            learning_outcomes=outcomes,
            completion_criteria=criteria,
            estimated_effort_minutes=effort,
            required_concepts=concepts,
            prerequisite_milestone_ids=(prev_id,) if prev_id is not None else (),
            status=MilestoneStatus.APPROVED,
            created_at=now,
            updated_at=now,
        )
        milestones.append(m)
        prev_id = mid

    learner_profile = LearnerProfileDTO(
        user_id=uid,
        opt_session_minutes=60,
        estimation_bias_beta=1.0,
        peak_productivity_slots=("EVENING",),
    )

    avail_minutes = SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
        availability, start_date=start_date, target_date=target_date
    )
    return {
        "case_id": "L12_DISTRIBUTED_SYSTEMS",
        "label": "12 Milestones (2 waves) — Full-Stack Distributed Systems Engineer",
        "uid": uid,
        "goal": goal,
        "roadmap": roadmap,
        "milestones": milestones,
        "availability": availability,
        "learner_profile": learner_profile,
        "start_date": start_date,
        "target_date": target_date,
        "reference_date": start_date,
        "available_capacity_minutes": avail_minutes,
        "total_milestone_effort_minutes": sum(m.estimated_effort_minutes for m in milestones),
    }


def _build_super_long_roadmap_16m() -> dict[str, Any]:
    """16-milestone (3 waves) 9-month roadmap: AI Systems & Production ML Engineering."""
    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    start_date = date(2026, 11, 2)
    target_date = date(2027, 8, 2)  # 39 weeks (~9 months)
    uid = generate_uuid7()
    gid = generate_uuid7()
    rid = generate_uuid7()

    avail_dict = {
        "mode": "MODE_B",
        "daily_quota_minutes": {},
        "default_daily_quota_minutes": 120,
        "availability_slots": [
            {"day_of_week": "monday", "start_time": "19:30", "end_time": "21:30", "end_day_offset": 0, "is_active": True},
            {"day_of_week": "tuesday", "start_time": "19:30", "end_time": "21:30", "end_day_offset": 0, "is_active": True},
            {"day_of_week": "thursday", "start_time": "19:30", "end_time": "21:30", "end_day_offset": 0, "is_active": True},
            {"day_of_week": "friday", "start_time": "19:30", "end_time": "21:30", "end_day_offset": 0, "is_active": True},
            {"day_of_week": "saturday", "start_time": "09:00", "end_time": "12:00", "end_day_offset": 0, "is_active": True},
            {"day_of_week": "sunday", "start_time": "09:00", "end_time": "11:00", "end_day_offset": 0, "is_active": True},
        ],
        "disabled_weekdays": ["wednesday"],
    }
    availability = _build_availability(avail_dict)

    goal = Goal(
        id=gid,
        user_id=uid,
        title="Chinh phục AI Systems & Production ML Engineering từ Toán nền tảng tới LLM Serving",
        raw_description=(
            "Lộ trình 9 tháng chuyên sâu từ toán học cho học máy (đại số tuyến tính, xác suất, tối ưu hóa), "
            "ML cổ điển & feature engineering, PyTorch & kiến trúc Deep Learning/Transformer, distributed training "
            "(DDP/FSDP/LoRA), hệ thống RAG & đánh giá tự động (Eval Harness), đến lượng tử hóa, vLLM serving tối ưu "
            "TTFT/TPS, bảo mật AI và MLOps vận hành thực tế."
        ),
        target_date=target_date,
        prior_knowledge_level="INTERMEDIATE",
        status=GoalStatus.ACTIVE,
        clarification_context=(
            "PRIOR_KNOWLEDGE: Thành thạo Python 3 năm và kỹ thuật phần mềm backend; có nền toán đại học nhưng đã lâu chưa ôn và chưa vận hành mô hình ML/LLM production.\n"
            "TARGET_OUTCOME: Tự huấn luyện/fine-tune mô hình Transformer nhỏ và triển khai dịch vụ LLM Serving + RAG Eval đạt p95 latency ổn định có giám sát drift.\n"
            "LEARNING_PREFERENCE: 65% thực hành coding PyTorch/Eval/Serving labs, 35% nắm chắc bản chất toán học và kiến trúc hệ thống.\n"
            "TIME_COMMITMENT: 13 giờ/tuần theo khung tối T2/T3/T5/T6 và sáng T7/CN trong 9 tháng."
        ),
        created_at=now,
        updated_at=now,
    )
    roadmap = Roadmap(
        id=rid,
        user_id=uid,
        goal_id=gid,
        title=goal.title,
        description=goal.raw_description,
        status=RoadmapStatus.INITIALIZED,
        start_date=start_date,
        target_date=target_date,
        created_at=now,
        updated_at=now,
    )

    specs = [
        (
            1,
            "Đại số Tuyến tính Ứng dụng & Giải tích Ma trận cho ML",
            "Hệ thống hóa không gian vector, phân rã SVD/Eigen, tích tensor, đạo hàm ma trận (Jacobian/Hessian) và tính toán vector hóa bằng NumPy.",
            360,
            (
                "Cài đặt thuật toán PCA từ đầu bằng phân rã SVD trên NumPy và đối chiếu sai số với scikit-learn",
                "Viết bài kiểm tra gradient số (finite-difference) xác minh đạo hàm giải tích của hàm mất mát ma trận",
            ),
            "Hoàn thành notebook thực hành NumPy vượt qua kiểm tra sai số gradient < 1e-6 và nén ảnh bằng SVD.",
            ("linear_algebra_svd", "matrix_calculus_jacobian", "numpy_vectorization"),
        ),
        (
            2,
            "Xác suất Thống kê, Ước lượng MLE/MAP & Lý thuyết Thông tin",
            "Ôn phân phối chuẩn/đa thức, định lý Bayes, Maximum Likelihood vs MAP, Cross-Entropy, KL-Divergence và kiểm định giả thuyết.",
            360,
            (
                "Chứng minh và mô phỏng mối liên hệ giữa MLE với Cross-Entropy loss và MAP với L2 regularization bằng Python",
                "Tính toán khoảng tin cậy bootstrap và kiểm định A/B test cho chỉ số mô hình phân loại",
            ),
            "Bộ mô phỏng thống kê chứng minh sự hội tụ MLE/MAP và hàm tính bootstrap 95% CI dùng lại cho đánh giá mô hình.",
            ("probability_mle_map", "kl_divergence_cross_entropy", "bootstrap_hypothesis_testing"),
        ),
        (
            3,
            "Tối ưu hóa Lồi & Không Lồi: Gradient Descent, Momentum & AdamW",
            "Nắm điều kiện lồi, tốc độ hội tụ, SGD, Momentum, Adam/AdamW, learning rate warmup/cosine schedule và gradient clipping.",
            360,
            (
                "Tự cài đặt bộ tối ưu SGD+Momentum và AdamW thuần Python/PyTorch rồi so sánh đường cong hội tụ trên bề mặt non-convex",
                "Thiết kế lịch trình Cosine Annealing có linear warmup và phân tích tác động của weight decay tách rời",
            ),
            "Biểu đồ so sánh 4 optimizer kèm phân tích định lượng tốc độ hội tụ và độ nhạy learning rate.",
            ("sgd_momentum_adamw", "lr_warmup_cosine_schedule", "gradient_clipping"),
        ),
        (
            4,
            "Machine Learning Cổ điển, Feature Engineering & Chống Data Leakage",
            "Xây dựng pipeline ML chuẩn với scikit-learn/LightGBM: xử lý dữ liệu bảng, cross-validation phân tầng/thời gian, calibration và SHAP.",
            420,
            (
                "Xây dựng scikit-learn Pipeline tách biệt hoàn toàn tiền xử lý theo fold để loại bỏ 100% data leakage",
                "Huấn luyện và tinh chỉnh LightGBM kết hợp giải thích đặc trưng bằng SHAP trên bài toán dữ liệu bảng mất cân bằng",
            ),
            "Pipeline tái lập được (fixed seed) đạt PR-AUC vượt baseline >= 10% và pass kiểm thử kiểm tra rò rỉ dữ liệu.",
            ("tabular_feature_engineering", "leakage_free_cv", "lightgbm_shap_explainability"),
        ),
        (
            5,
            "PyTorch Core: Autograd, Custom Modules, DataLoader & Mixed Precision",
            "Làm chủ đồ thị tính toán động Autograd, viết Dataset/DataLoader tối ưu I/O, torch.compile và AMP (FP16/BF16).",
            360,
            (
                "Cài đặt lớp tùy biến autograd.Function với forward/backward tường minh và kiểm tra bằng torch.autograd.gradcheck",
                "Tối ưu hóa DataLoader (pin_memory, num_workers) và bật BF16 mixed precision đo tốc độ huấn luyện",
            ),
            "Vòng lặp huấn luyện PyTorch đạt tăng tốc >= 1.5x với AMP mà không suy giảm độ chính xác trên tập validation.",
            ("pytorch_autograd_internals", "pytorch_dataloader_tuning", "mixed_precision_bf16"),
        ),
        (
            6,
            "Kiến trúc Deep Learning Nền tảng: MLP, CNN, Residual & Normalization",
            "Phân tích vấn đề vanishing/exploding gradient, skip connections (ResNet), BatchNorm vs LayerNorm/RMSNorm và kỹ thuật Regularization.",
            360,
            (
                "Cài đặt kiến trúc ResNet nhỏ từ đầu bằng PyTorch với khởi tạo Kaiming và so sánh BatchNorm vs LayerNorm",
                "Chẩn đoán trạng thái underfitting/overfitting qua phân phối activation và chuẩn norm gradient từng tầng",
            ),
            "Mô hình ResNet tự viết đạt độ chính xác mục tiêu trên CIFAR-10 và có script log thống kê gradient từng layer.",
            ("residual_connections_resnet", "layernorm_rmsnorm", "gradient_flow_diagnostics"),
        ),
        (
            7,
            "Kiến trúc Transformer Từ Đầu: Multi-Head Attention, RoPE & KV Cache",
            "Cài đặt đầy đủ Decoder-only Transformer: Scaled Dot-Product Attention, Causal Mask, Rotary Positional Embedding (RoPE), SwiGLU và KV Cache.",
            420,
            (
                "Tự cài đặt Decoder-only Transformer hỗ trợ RoPE và Grouped-Query Attention (GQA) với unit test khớp hình dạng tensor",
                "Bổ sung cơ chế KV Cache cho quá trình sinh chuỗi tự hồi quy và đo mức giảm thời gian sinh token",
            ),
            "Mô hình mini-GPT tự viết huấn luyện giảm loss ổn định và KV Cache giảm thời gian sinh 256 token >= 3x.",
            ("transformer_self_attention", "rotary_position_embedding", "kv_cache_inference"),
        ),
        (
            8,
            "Tokenization, Data Pipelines & Chuẩn hóa Dữ liệu Pretraining/SFT",
            "Xây dựng BPE tokenizer, lọc trùng dữ liệu bằng MinHash/LSH, đóng gói chuỗi (sequence packing) và quản lý dataset phiên bản hóa.",
            360,
            (
                "Cài đặt bộ khử trùng văn bản near-duplicate bằng MinHash LSH trên tập tài liệu lớn",
                "Xây dựng pipeline định dạng dữ liệu SFT chat template kết hợp sequence packing giảm padding waste",
            ),
            "Pipeline xử lý dữ liệu loại bỏ >= 95% mẫu trùng lặp nhân tạo và giảm tỷ lệ token padding xuống dưới 5%.",
            ("bpe_tokenization", "minhash_deduplication", "sft_sequence_packing"),
        ),
        (
            9,
            "Parameter-Efficient Fine-Tuning: LoRA, QLoRA & Instruction Tuning",
            "Hiểu toán học phân rã hạng thấp (LoRA), lượng tử hóa NF4 trong QLoRA, chọn target modules và chống catastrophic forgetting.",
            420,
            (
                "Thực hiện fine-tuning LoRA/QLoRA một mô hình mã nguồn mở 1B-3B trên tập nhiệm vụ chuyên biệt bằng PEFT",
                "Đo lường hiện tượng quên kiến thức cũ trên tập benchmark nền và điều chỉnh rank/alpha/dropout phù hợp",
            ),
            "Adapter LoRA cải thiện >= 15% điểm tác vụ mục tiêu trong khi giữ suy giảm benchmark nền dưới 2%.",
            ("lora_low_rank_adaptation", "qlora_nf4_quantization", "catastrophic_forgetting_eval"),
        ),
        (
            10,
            "Alignment & Preference Optimization: DPO, Reward Modeling & RLHF",
            "Nắm quy trình căn chỉnh hành vi LLM: Bradley-Terry reward model, Direct Preference Optimization (DPO), GRPO và phân tích reward hacking.",
            360,
            (
                "Cài đặt hàm mất mát DPO và huấn luyện thử nghiệm căn chỉnh cặp dữ liệu chosen/rejected trên mô hình đã SFT",
                "Đánh giá tỷ lệ thắng (win-rate) theo rubric khách quan giữa checkpoint SFT và checkpoint sau DPO",
            ),
            "Báo cáo đối chiếu SFT vs DPO cho thấy tăng margin log-prob giữa phản hồi tốt/xấu mà không gây suy thoái độ dài.",
            ("direct_preference_optimization", "bradley_terry_reward_model", "alignment_winrate_eval"),
        ),
        (
            11,
            "Distributed Training & GPU Profiling: DDP, FSDP & FlashAttention",
            "Phân tích bộ nhớ GPU (weights, gradients, optimizer states, activations), gradient checkpointing, ZeRO/FSDP và profiling bằng PyTorch Profiler.",
            420,
            (
                "Lập bảng phân tích ngân sách VRAM chi tiết và giảm >= 40% bộ nhớ đỉnh bằng activation checkpointing + BF16",
                "Dùng PyTorch Profiler xác định nút cổ chai CPU data loading vs GPU compute và tối ưu hóa MFU",
            ),
            "Trace PyTorch Profiler chứng minh loại bỏ thời gian chờ CPU và tính toán chính xác bộ nhớ tiêu thụ cho cấu hình DDP/FSDP.",
            ("gpu_memory_budgeting", "fsdp_zero_sharding", "pytorch_profiler_mfu"),
        ),
        (
            12,
            "Hệ thống RAG Production: Hybrid Retrieval, Reranking & Grounding",
            "Thiết kế kiến trúc RAG chịu lỗi: chunking theo ngữ nghĩa, kết hợp BM25 + dense vector (RRF), cross-encoder reranker và kiểm tra trích dẫn.",
            420,
            (
                "Xây dựng bộ truy hồi lai (Hybrid BM25 + Vector + Reciprocal Rank Fusion) kèm cross-encoder reranker",
                "Đo Recall@5, MRR và Faithfulness của câu trả lời RAG trên tập 50 câu hỏi có đáp án chuẩn",
            ),
            "Hệ thống Hybrid RAG vượt Dense-only tối thiểu +10% Recall@5 và đạt tỷ lệ trích dẫn đúng nguồn >= 90%.",
            ("hybrid_retrieval_rrf", "cross_encoder_reranking", "rag_grounding_faithfulness"),
        ),
        (
            13,
            "AI Evaluation Harness: Golden Sets, Deterministic Gates & LLM-as-a-Judge",
            "Thiết kế bộ đánh giá tự động chống hồi quy: phân tầng golden dataset, cổng kiểm định tất định, Blind LLM Judge đảo nhãn chống thiên lệch vị trí.",
            360,
            (
                "Xây dựng Eval Harness chạy offline CI với kiểm định schema/ràng buộc cứng và Blind Judge đảo vị trí A/B",
                "Tính toán khoảng tin cậy paired bootstrap 95% CI cho sự thay đổi giữa hai phiên bản prompt/model",
            ),
            "Harness tự động sinh báo cáo định lượng đầy đủ CI 95%, phát hiện position bias và chạy xanh trong CI dưới 60 giây.",
            ("golden_eval_harness", "blind_llm_judge_debiased", "paired_bootstrap_ci"),
        ),
        (
            14,
            "Tối ưu Suy luận & LLM Serving: Quantization, PagedAttention & vLLM",
            "Hiểu bản chất compute-bound (prefill) vs memory-bandwidth-bound (decode), lượng tử hóa AWQ/GPTQ/FP8, continuous batching và vLLM.",
            420,
            (
                "So sánh hiệu năng suy luận (TTFT, TPOT, throughput tokens/s) giữa FP16 và INT4/AWQ dưới nhiều mức concurrency",
                "Cấu hình máy chủ suy luận hỗ trợ continuous batching, prefix caching và kiểm thử tải thực tế",
            ),
            "Báo cáo benchmark ghi rõ đường cong latency-throughput tại concurrency 1/8/32 và giảm >= 35% chi phí VRAM nhờ quantization.",
            ("llm_quantization_awq_fp8", "paged_attention_vllm", "ttft_tpot_benchmarking"),
        ),
        (
            15,
            "AI Security, Guardrails & Production MLOps Monitoring",
            "Phòng chống prompt injection, rò rỉ PII, SSRF khi nạp tài liệu, giám sát data/embedding drift, quản lý ngân sách token và circuit breaker.",
            360,
            (
                "Cài đặt lớp guardrail đầu vào/đầu ra chặn prompt injection, rò rỉ PII và ép ngân sách token theo hạn ngạch",
                "Xây dựng bộ theo dõi drift phân phối truy vấn, tỷ lệ lỗi schema và cơ chế fallback sang mô hình dự phòng",
            ),
            "Bộ kiểm thử bảo mật chặn 100% 15 mẫu prompt injection/PII và kích hoạt fallback tự động khi mô hình chính quá tải.",
            ("llm_prompt_injection_defense", "mlops_drift_monitoring", "ai_quota_fallback_circuit"),
        ),
        (
            16,
            "Capstone Production AI Platform: Serving + RAG + Eval CI/CD End-to-End",
            "Tích hợp mô hình đã fine-tune, Hybrid RAG, Guardrails, LLM Serving và Eval Harness tự động thành nền tảng AI hoàn chỉnh sẵn sàng vận hành.",
            420,
            (
                "Đóng gói hoàn chỉnh nền tảng AI phục vụ truy vấn thực tế với gateway kiểm soát quota, tracing và tự động chạy Eval trước khi phát hành",
                "Thực hiện kiểm thử tải đầu-cuối, báo cáo chi phí trên mỗi 1,000 yêu cầu và hoàn thiện tài liệu kiến trúc vận hành",
            ),
            "Bàn giao hệ thống hoạt động ổn định, vượt qua toàn bộ cổng Eval CI/CD, báo cáo TTFT/p95 latency và bài toán tối ưu chi phí.",
            ("end_to_end_ai_platform", "ai_cost_latency_optimization", "mlops_release_gate"),
        ),
    ]

    milestones: list[Milestone] = []
    prev_id: UUID | None = None
    for seq, title, desc, effort, outcomes, criteria, concepts in specs:
        mid = generate_uuid7()
        m = Milestone(
            id=mid,
            roadmap_id=rid,
            sequence_order=seq,
            title=title,
            description=desc,
            learning_outcomes=outcomes,
            completion_criteria=criteria,
            estimated_effort_minutes=effort,
            required_concepts=concepts,
            prerequisite_milestone_ids=(prev_id,) if prev_id is not None else (),
            status=MilestoneStatus.APPROVED,
            created_at=now,
            updated_at=now,
        )
        milestones.append(m)
        prev_id = mid

    learner_profile = LearnerProfileDTO(
        user_id=uid,
        opt_session_minutes=60,
        estimation_bias_beta=1.0,
        peak_productivity_slots=("EVENING",),
    )

    avail_minutes = SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
        availability, start_date=start_date, target_date=target_date
    )
    return {
        "case_id": "L16_AI_SYSTEMS_ML_ENG",
        "label": "16 Milestones (3 waves) — AI Systems & Production ML Engineering",
        "uid": uid,
        "goal": goal,
        "roadmap": roadmap,
        "milestones": milestones,
        "availability": availability,
        "learner_profile": learner_profile,
        "start_date": start_date,
        "target_date": target_date,
        "reference_date": start_date,
        "available_capacity_minutes": avail_minutes,
        "total_milestone_effort_minutes": sum(m.estimated_effort_minutes for m in milestones),
    }


# --------------------------------------------------------------------------- Test 1: Re-run 4 exp_17 Timeout Scenarios
def load_exp17_timeout_scenarios_and_baselines() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    goals_by_id: dict[str, dict[str, Any]] = {}
    for line in EXP17_GOALS_JSONL.read_text(encoding="utf-8").splitlines():
        if line.strip():
            obj = json.loads(line)
            goals_by_id[obj["scenario_id"]] = obj

    scenarios = [goals_by_id[sid] for sid in TEST1_SCENARIO_IDS]

    baselines: dict[str, dict[str, Any]] = {}
    for line in EXP17_PART_A_JSONL.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        sid = r.get("scenario_id")
        if sid in TEST1_SCENARIO_IDS and not r.get("delivered"):
            wall_s = float(r.get("wall_s") or 0.0)
            ms_wall_s = float(r.get("ms_wall_s") or 0.0)
            decomposer_wall_s = round(max(0.0, wall_s - ms_wall_s), 2)
            # Extract failed milestone sequence from error message
            err_msg = str(r.get("error_message") or "")
            m_match = re.search(r"milestone #(\d+)", err_msg)
            failed_ms_seq = int(m_match.group(1)) if m_match else None
            baselines[sid] = {
                "exp17_rep": r.get("rep"),
                "exp17_arm": r.get("arm"),
                "exp17_error_category": r.get("error_category"),
                "exp17_failed_milestone_seq": failed_ms_seq,
                "exp17_error_message": err_msg,
                "exp17_ms_wall_s": ms_wall_s,
                "exp17_decomposer_wall_s": decomposer_wall_s,
                "exp17_wall_s": wall_s,
                "exp17_n_calls": r.get("n_calls"),
                "exp17_prompt_tokens": r.get("prompt_tokens"),
                "exp17_output_tokens": r.get("output_tokens"),
                "exp17_cost_usd": r.get("cost_usd"),
            }
    return scenarios, baselines


async def run_test1_single(
    scenario: dict[str, Any],
    baseline: dict[str, Any],
    base_adapter: LiteLLMAdapter,
    budget: BudgetTracker,
) -> dict[str, Any]:
    budget.check_cap()
    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    telemetry = e14.ScenarioTelemetry()
    llm_observer = Exp18RecordingLLMProvider(base_adapter, budget=budget, bucket="test1_exp17_retest")
    kb_port = e16.CapturingKnowledgeBase(telemetry)

    uid, goal, roadmap, _fixture_ms, avail_snap, avail_cfg = e14._build_scenario_domain_objects(
        scenario,
        scale_hard_milestone_efforts=False,
    )

    mem_session = e16._InMemLearnerSession()
    mem_adapter = LearnerProfileQueryAdapter(session=mem_session)  # type: ignore[arg-type]
    raw_clar = scenario.get("clarification_answers") or {}
    if isinstance(raw_clar, dict) and raw_clar:
        clar_items = [
            ClarificationAnswerItem(
                question_id=f"q_{idx}",
                question_text=f"Làm rõ chiều {dim}",
                answer=str(ans),
            )
            for idx, (dim, ans) in enumerate(raw_clar.items(), start=1)
        ]
        dim_map = {f"q_{idx}": str(dim).upper() for idx, dim in enumerate(raw_clar.keys(), start=1)}
        extracted = extract_explicit_memories_from_clarification(
            goal_id=goal.id,
            answers=clar_items,
            question_dimensions=dim_map,
        )
        if extracted:
            await mem_adapter.upsert_memory_and_mastery_feedback(uid, memories=extracted)
    scenario_mems = await mem_adapter.list_active_memory_items(uid, limit=20)

    goal_repo = e14._InMemGoalRepo(goal)
    roadmap_repo = e14._InMemRoadmapRepo(roadmap)
    milestone_repo = e14._InMemMilestoneRepo(roadmap.id, [])
    proposal_repo = e14._InMemProposalRepo()
    schedule_repo = e14._InMemScheduleRepo()
    block_repo = e14._InMemBlockRepo()
    avail_port = e14._InMemAvailabilityPort(avail_snap)
    profile_port = e14._InMemLearnerProfilePort(
        uid, opt_session_minutes=int(scenario.get("opt_session_minutes", 60))
    )
    exec_sync_port = e14._InMemExecSyncPort()
    quota_facade = TrackingQuotaFacade()
    sse_store = InMemorySseJobStore()
    uow = e14._InMemUoW()
    user_query_port = e14._InMemUserQueryPort(uid, timezone="UTC")
    cp_store = InMemoryMilestoneCheckpointStore(durable=False)

    t0 = time.perf_counter()
    ms_wall_s = 0.0
    decomposer_wall_s = 0.0
    error_cat: str | None = None
    error_msg: str | None = None
    saved_proposal: Any = None
    apply_passed = False
    active_milestones: list[Milestone] = []
    computed_budget_s: float | None = None
    waves: int | None = None
    heartbeat_calls: list[dict[str, Any]] = []

    async def _heartbeat_fn(res_id: UUID, ttl: int) -> bool:
        heartbeat_calls.append({"reservation_id": str(res_id), "ttl_seconds": int(ttl)})
        return await quota_facade.extend_reservation_ttl(res_id, ttl_seconds=ttl)

    try:
        # Stage 1: Milestone Planner + Effort Allocator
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
            learner_memory_port=mem_adapter,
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

        settings = get_settings()
        eff_conc = min(settings.ai_decomposer_max_concurrency, settings.ai_max_concurrent_llm_requests)
        waves = max(1, math.ceil(len(active_milestones) / eff_conc))
        computed_budget_s = calculate_multi_wave_pipeline_budget(
            len(active_milestones),
            concurrency=eff_conc,
            base_budget_seconds=float(settings.ai_sse_pipeline_timeout_seconds),
            extra_seconds_per_wave=float(settings.ai_multi_wave_extra_seconds_per_wave),
            max_budget_seconds=float(settings.ai_multi_wave_max_pipeline_timeout_seconds),
        )
        initial_ttl = min(360, max(120, int(computed_budget_s) + 60))

        # Stage 2: ExecuteScheduleProposalGenerationUseCase (Adaptive Multi-Wave Pipeline!)
        t_prop = time.perf_counter()
        prop_job_id = generate_uuid7()
        prop_res_id = await quota_facade.reserve_quota(
            uid,
            operation_type="SCHEDULE_PROPOSAL_GEN",
            ttl_seconds=initial_ttl,
        )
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
            knowledge_base=None,
            user_query_port=user_query_port,
            block_repo=block_repo,
            learner_memory_port=mem_adapter,
            knowledge_source_repo=None,
            checkpoint_store=cp_store,
            quota_heartbeat_fn=_heartbeat_fn,
        )
        saved_proposal = await prop_uc.execute(
            job_id=prop_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=prop_res_id,
            now=now,
            decomposer_architecture_mode="milestone_scoped",
        )
        decomposer_wall_s = round(time.perf_counter() - t_prop, 2)

        # Stage 3: ApplyScheduleProposalUseCase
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
        apply_passed = bool(
            apply_result.proposal.status == ScheduleProposalStatus.APPLIED
            and apply_result.inserted_tasks_count == len(tasks)
            and schedule_repo.schedule is not None
            and len(block_repo.blocks) > 0
        )
    except Exception as exc:  # noqa: BLE001
        if decomposer_wall_s == 0.0 and ms_wall_s > 0.0:
            decomposer_wall_s = round(time.perf_counter() - t0 - ms_wall_s, 2)
        error_cat = e14._classify_run_error(exc)
        error_msg = common.sanitize_error_message(exc)

    wall_s = round(time.perf_counter() - t0, 2)
    pdata_out = saved_proposal.proposal_data if saved_proposal is not None else None
    delivered = bool(pdata_out is not None and len(pdata_out.get("tasks") or []) > 0)

    audit = audit_proposal_deterministic(
        pdata=pdata_out,
        milestones=active_milestones,
        availability=avail_cfg,
        target_date=date.fromisoformat(str(scenario["target_date"])),
        memory_items=scenario_mems,
        prerequisite_graphs=kb_port.captured_graphs,
    )

    pt_total = sum(c["pt"] for c in llm_observer.calls)
    ot_total = sum(c["ot"] for c in llm_observer.calls)
    tt_total = sum(c["tt"] for c in llm_observer.calls)
    cost_usd = round(compute_cost_usd(pt_total, ot_total + tt_total), 5)
    calls_by_cat = dict(Counter(c["cat"] for c in llm_observer.calls))

    return {
        "scenario_id": scenario["scenario_id"],
        "group": scenario["group"],
        "planning_mode": scenario["planning_mode"],
        "delivered": delivered,
        "apply_passed": apply_passed,
        "error_category": error_cat,
        "error_message": error_msg,
        "milestone_count": len(active_milestones),
        "waves": waves,
        "computed_budget_s": computed_budget_s,
        "ms_wall_s": ms_wall_s,
        "decomposer_wall_s": decomposer_wall_s,
        "wall_s": wall_s,
        "calls": len(llm_observer.calls),
        "calls_by_cat": calls_by_cat,
        "prompt_tokens": pt_total,
        "output_tokens": ot_total,
        "thinking_tokens": tt_total,
        "output_plus_thinking_tokens": ot_total + tt_total,
        "cost_usd": cost_usd,
        "quota_heartbeat_calls": len(heartbeat_calls),
        "audit": audit,
        "exp17_baseline": baseline,
    }


# --------------------------------------------------------------------------- Test 2: Super-Long 12 & 16 Milestones
async def run_test2_super_long_case(
    fixture: dict[str, Any],
    base_adapter: LiteLLMAdapter,
    budget: BudgetTracker,
) -> dict[str, Any]:
    budget.check_cap()
    settings = get_settings()
    milestones: list[Milestone] = fixture["milestones"]
    n_ms = len(milestones)
    eff_conc = calculate_dynamic_subjob_concurrency(
        n_ms, ceiling=settings.ai_decomposer_max_concurrency
    )
    waves = max(1, math.ceil(n_ms / eff_conc))
    computed_budget_s = calculate_multi_wave_pipeline_budget(
        n_ms,
        concurrency=eff_conc,
        base_budget_seconds=float(settings.ai_sse_pipeline_timeout_seconds),
        extra_seconds_per_wave=float(settings.ai_multi_wave_extra_seconds_per_wave),
        max_budget_seconds=float(settings.ai_multi_wave_max_pipeline_timeout_seconds),
    )
    initial_ttl_s = min(360, max(120, int(computed_budget_s) + 60))

    llm_observer = Exp18RecordingLLMProvider(base_adapter, budget=budget, bucket="test2_super_long")
    quota_facade = TrackingQuotaFacade()
    reservation_id = await quota_facade.reserve_quota(
        fixture["uid"],
        operation_type="SCHEDULE_PROPOSAL_GEN",
        ttl_seconds=initial_ttl_s,
    )
    cp_store = InMemoryMilestoneCheckpointStore(durable=False)

    # Mirror EXACT production heartbeat logic from ExecuteScheduleProposalGenerationUseCase
    heartbeat_min_interval_s = 20.0
    heartbeat_lock = asyncio.Lock()
    last_heartbeat_at: float | None = None
    progress_events: list[dict[str, Any]] = []
    retry_events: list[dict[str, Any]] = []
    t_start = time.perf_counter()

    async def _on_progress(progress: MilestoneSubjobProgress) -> None:
        nonlocal last_heartbeat_at
        elapsed = round(time.perf_counter() - t_start, 2)
        hb_triggered = False
        if not progress.from_checkpoint and progress.total_count > eff_conc:
            async with heartbeat_lock:
                now_mono = asyncio.get_running_loop().time()
                if (
                    last_heartbeat_at is None
                    or (now_mono - last_heartbeat_at) >= heartbeat_min_interval_s
                ):
                    await quota_facade.extend_reservation_ttl(reservation_id, ttl_seconds=120)
                    last_heartbeat_at = now_mono
                    hb_triggered = True
        progress_events.append(
            {
                "milestone_sequence": progress.milestone_sequence,
                "completed_count": progress.completed_count,
                "total_count": progress.total_count,
                "from_checkpoint": progress.from_checkpoint,
                "elapsed_s": elapsed,
                "heartbeat_triggered": hb_triggered,
            }
        )

    async def _on_retry(attempt: int, violations: Sequence[Any]) -> None:
        retry_events.append(
            {
                "attempt": attempt,
                "violation_codes": [getattr(v, "rule_code", str(v)) for v in violations],
            }
        )

    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=llm_observer,
        knowledge_base=None,
        knowledge_source_repo=None,
        enable_tier3_judge=False,
        user_id=fixture["uid"],
        goal_id=fixture["goal"].id,
        roadmap_id=fixture["roadmap"].id,
        max_concurrency=settings.ai_decomposer_max_concurrency,
        checkpoint_store=cp_store,
        quota=quota_facade,
        reservation_id=reservation_id,
    )

    delivered = False
    error_cat: str | None = None
    error_msg: str | None = None
    gate_result: Any = None
    pdata: dict[str, Any] | None = None

    try:
        gate_result = await decomposer.decompose_and_validate(
            goal=fixture["goal"],
            roadmap=fixture["roadmap"],
            milestones=milestones,
            availability=fixture["availability"],
            learner_profile=fixture["learner_profile"],
            existing_tasks=(),
            harness_inputs=None,
            start_date=fixture["start_date"],
            max_milestone_retries=1,
            on_retry_callback=_on_retry,
            on_progress_callback=_on_progress,
            allow_partial_schedule=True,
            reference_date=fixture["reference_date"],
            pipeline_timeout_seconds=None,  # Uses production calculate_multi_wave_pipeline_budget!
        )
        pdata = gate_result.validated_proposal_data
        delivered = bool(gate_result.is_valid and pdata and len(pdata.get("tasks") or []) > 0)
    except Exception as exc:  # noqa: BLE001
        error_cat = e14._classify_run_error(exc)
        error_msg = common.sanitize_error_message(exc)

    decomposer_wall_s = round(time.perf_counter() - t_start, 2)
    audit = audit_proposal_deterministic(
        pdata=pdata,
        milestones=milestones,
        availability=fixture["availability"],
        target_date=fixture["target_date"],
    )

    pt_total = sum(c["pt"] for c in llm_observer.calls)
    ot_total = sum(c["ot"] for c in llm_observer.calls)
    tt_total = sum(c["tt"] for c in llm_observer.calls)
    cost_usd = round(compute_cost_usd(pt_total, ot_total + tt_total), 5)

    return {
        "case_id": fixture["case_id"],
        "label": fixture["label"],
        "planning_mode": fixture["availability"].mode,
        "start_date": fixture["start_date"].isoformat(),
        "target_date": fixture["target_date"].isoformat(),
        "available_capacity_minutes": fixture["available_capacity_minutes"],
        "total_milestone_effort_minutes": fixture["total_milestone_effort_minutes"],
        "milestone_count": n_ms,
        "concurrency": eff_conc,
        "waves": waves,
        "computed_budget_s": computed_budget_s,
        "initial_quota_ttl_s": initial_ttl_s,
        "delivered": delivered,
        "error_category": error_cat,
        "error_message": error_msg,
        "decomposer_wall_s": decomposer_wall_s,
        "budget_headroom_s": round(computed_budget_s - decomposer_wall_s, 2),
        "calls": len(llm_observer.calls),
        "retry_events_count": len(retry_events),
        "retry_events": retry_events,
        "prompt_tokens": pt_total,
        "output_tokens": ot_total,
        "thinking_tokens": tt_total,
        "output_plus_thinking_tokens": ot_total + tt_total,
        "cost_usd": cost_usd,
        "on_progress_callbacks_count": len(progress_events),
        "quota_heartbeat_extensions_count": len(quota_facade.heartbeat_extensions),
        "heartbeat_min_interval_s": heartbeat_min_interval_s,
        "progress_events": progress_events,
        "audit": audit,
    }


# --------------------------------------------------------------------------- Test 3: Durable Checkpoint Resume (12 Milestones)
async def _probe_redis_checkpoint_store() -> tuple[str, bool]:
    """Check if local Redis is reachable and usable for RedisMilestoneCheckpointStore."""
    store = RedisMilestoneCheckpointStore(
        redis_url=REDIS_LOCAL_URL,
        key_prefix="ff:exp18:probe:",
        ttl_seconds=60,
    )
    try:
        await store.set_checkpoint("probe", {"ok": True})
        got = await store.get_checkpoint("probe")
        durable = bool(store.is_durable and got == {"ok": True})
        await store.clear()
        await store.close()
        if durable:
            return "RedisMilestoneCheckpointStore", True
    except Exception:
        try:
            await store.close()
        except Exception:
            pass
    return "InMemoryMilestoneCheckpointStore", False


async def run_test3_checkpoint_resume(
    base_adapter: LiteLLMAdapter,
    budget: BudgetTracker,
) -> dict[str, Any]:
    budget.check_cap()
    settings = get_settings()
    fixture = _build_super_long_roadmap_12m()
    milestones: list[Milestone] = fixture["milestones"]
    n_ms = len(milestones)
    eff_conc = calculate_dynamic_subjob_concurrency(
        n_ms, ceiling=settings.ai_decomposer_max_concurrency
    )
    computed_budget_s = calculate_multi_wave_pipeline_budget(
        n_ms,
        concurrency=eff_conc,
        base_budget_seconds=float(settings.ai_sse_pipeline_timeout_seconds),
        extra_seconds_per_wave=float(settings.ai_multi_wave_extra_seconds_per_wave),
        max_budget_seconds=float(settings.ai_multi_wave_max_pipeline_timeout_seconds),
    )

    store_kind, use_redis = await _probe_redis_checkpoint_store()
    if use_redis:
        store_run1: MilestoneCheckpointStorePort = RedisMilestoneCheckpointStore(
            redis_url=REDIS_LOCAL_URL,
            key_prefix=REDIS_TEST3_KEY_PREFIX,
            ttl_seconds=3600,
        )
        await store_run1.clear()  # type: ignore[attr-defined]
    else:
        store_run1 = InMemoryMilestoneCheckpointStore(durable=True)

    # ---------- RUN 1: Fault injection from milestone #7 onward ----------
    llm_run1_recorder = Exp18RecordingLLMProvider(
        base_adapter, budget=budget, bucket="test3_checkpoint_resume"
    )
    llm_run1_faulty = MidflightTimeoutLLMProvider(llm_run1_recorder, fail_from_sequence=7)
    quota_run1 = TrackingQuotaFacade()
    res_id_1 = await quota_run1.reserve_quota(
        fixture["uid"], operation_type="SCHEDULE_PROPOSAL_GEN", ttl_seconds=157
    )
    run1_progress: list[dict[str, Any]] = []
    t_run1 = time.perf_counter()

    async def _on_prog_1(p: MilestoneSubjobProgress) -> None:
        run1_progress.append(
            {
                "milestone_sequence": p.milestone_sequence,
                "completed_count": p.completed_count,
                "total_count": p.total_count,
                "from_checkpoint": p.from_checkpoint,
                "elapsed_s": round(time.perf_counter() - t_run1, 2),
            }
        )

    decomposer_1 = MilestoneScopedTaskDecomposer(
        llm_provider=llm_run1_faulty,
        knowledge_base=None,
        knowledge_source_repo=None,
        enable_tier3_judge=False,
        user_id=fixture["uid"],
        goal_id=fixture["goal"].id,
        roadmap_id=fixture["roadmap"].id,
        max_concurrency=settings.ai_decomposer_max_concurrency,
        checkpoint_store=store_run1,
        quota=quota_run1,
        reservation_id=res_id_1,
    )

    run1_exc_info: dict[str, Any] = {}
    try:
        await decomposer_1.decompose_and_validate(
            goal=fixture["goal"],
            roadmap=fixture["roadmap"],
            milestones=milestones,
            availability=fixture["availability"],
            learner_profile=fixture["learner_profile"],
            existing_tasks=(),
            harness_inputs=None,
            start_date=fixture["start_date"],
            max_milestone_retries=1,
            on_progress_callback=_on_prog_1,
            allow_partial_schedule=True,
            reference_date=fixture["reference_date"],
            pipeline_timeout_seconds=None,
        )
        run1_exc_info = {"unexpected_success": True}
    except MilestoneDecompositionTimeoutError as exc:
        run1_exc_info = {
            "exception_type": type(exc).__name__,
            "message": str(exc),
            "completed_milestones": exc.completed_milestones,
            "total_milestones": exc.total_milestones,
            "failed_milestone_sequence": exc.failed_milestone_sequence,
            "resumable": exc.resumable,
        }
    except Exception as exc:  # noqa: BLE001
        run1_exc_info = {
            "exception_type": type(exc).__name__,
            "message": common.sanitize_error_message(exc),
        }

    run1_wall_s = round(time.perf_counter() - t_run1, 2)
    run1_pt = sum(c["pt"] for c in llm_run1_recorder.calls)
    run1_ot = sum(c["ot"] for c in llm_run1_recorder.calls)
    run1_tt = sum(c["tt"] for c in llm_run1_recorder.calls)
    run1_cost = round(compute_cost_usd(run1_pt, run1_ot + run1_tt), 5)

    # Count persisted checkpoints in Redis (or memory store) after Run 1
    persisted_keys_after_run1 = 0
    if use_redis:
        import redis.asyncio as aioredis

        rclient = aioredis.from_url(REDIS_LOCAL_URL, decode_responses=True)
        try:
            keys = await rclient.keys(f"{REDIS_TEST3_KEY_PREFIX}*")
            persisted_keys_after_run1 = len(keys)
        finally:
            await rclient.aclose()
        await store_run1.close()  # type: ignore[attr-defined]
    else:
        persisted_keys_after_run1 = len(store_run1)  # type: ignore[arg-type]

    # ---------- RUN 2: Resume immediately with FRESH Redis client (empty memory fallback!) ----------
    budget.check_cap()
    if use_redis:
        store_run2: MilestoneCheckpointStorePort = RedisMilestoneCheckpointStore(
            redis_url=REDIS_LOCAL_URL,
            key_prefix=REDIS_TEST3_KEY_PREFIX,
            ttl_seconds=3600,
        )
    else:
        store_run2 = store_run1

    llm_run2_recorder = Exp18RecordingLLMProvider(
        base_adapter, budget=budget, bucket="test3_checkpoint_resume"
    )
    quota_run2 = TrackingQuotaFacade()
    res_id_2 = await quota_run2.reserve_quota(
        fixture["uid"], operation_type="SCHEDULE_PROPOSAL_GEN", ttl_seconds=157
    )
    run2_progress: list[dict[str, Any]] = []
    t_run2 = time.perf_counter()

    async def _on_prog_2(p: MilestoneSubjobProgress) -> None:
        run2_progress.append(
            {
                "milestone_sequence": p.milestone_sequence,
                "completed_count": p.completed_count,
                "total_count": p.total_count,
                "from_checkpoint": p.from_checkpoint,
                "elapsed_s": round(time.perf_counter() - t_run2, 2),
            }
        )

    decomposer_2 = MilestoneScopedTaskDecomposer(
        llm_provider=llm_run2_recorder,
        knowledge_base=None,
        knowledge_source_repo=None,
        enable_tier3_judge=False,
        user_id=fixture["uid"],
        goal_id=fixture["goal"].id,
        roadmap_id=fixture["roadmap"].id,
        max_concurrency=settings.ai_decomposer_max_concurrency,
        checkpoint_store=store_run2,
        quota=quota_run2,
        reservation_id=res_id_2,
    )

    run2_delivered = False
    run2_error: str | None = None
    pdata_2: dict[str, Any] | None = None
    gate_result_2: Any = None
    try:
        gate_result_2 = await decomposer_2.decompose_and_validate(
            goal=fixture["goal"],
            roadmap=fixture["roadmap"],
            milestones=milestones,
            availability=fixture["availability"],
            learner_profile=fixture["learner_profile"],
            existing_tasks=(),
            harness_inputs=None,
            start_date=fixture["start_date"],
            max_milestone_retries=1,
            on_progress_callback=_on_prog_2,
            allow_partial_schedule=True,
            reference_date=fixture["reference_date"],
            pipeline_timeout_seconds=None,
        )
        pdata_2 = gate_result_2.validated_proposal_data
        run2_delivered = bool(
            gate_result_2.is_valid and pdata_2 and len(pdata_2.get("tasks") or []) > 0
        )
    except Exception as exc:  # noqa: BLE001
        run2_error = f"{type(exc).__name__}: {common.sanitize_error_message(exc)}"

    run2_wall_s = round(time.perf_counter() - t_run2, 2)
    audit_2 = audit_proposal_deterministic(
        pdata=pdata_2,
        milestones=milestones,
        availability=fixture["availability"],
        target_date=fixture["target_date"],
    )

    # Clean up temporary Redis test keys after verification
    persisted_keys_after_run2 = 0
    if use_redis:
        import redis.asyncio as aioredis

        rclient = aioredis.from_url(REDIS_LOCAL_URL, decode_responses=True)
        try:
            keys = await rclient.keys(f"{REDIS_TEST3_KEY_PREFIX}*")
            persisted_keys_after_run2 = len(keys)
        finally:
            await rclient.aclose()
        await store_run2.clear()  # type: ignore[attr-defined]
        await store_run2.close()  # type: ignore[attr-defined]
    else:
        persisted_keys_after_run2 = len(store_run2)  # type: ignore[arg-type]

    # Exact per-milestone call/token accounting for Run 2
    from_cp_seqs = sorted(p["milestone_sequence"] for p in run2_progress if p["from_checkpoint"])
    fresh_ai_seqs = sorted(p["milestone_sequence"] for p in run2_progress if not p["from_checkpoint"])
    run2_calls_m1_m6 = [c for c in llm_run2_recorder.calls if (c["milestone_seq"] or 0) <= 6]
    run2_calls_m7_m12 = [c for c in llm_run2_recorder.calls if (c["milestone_seq"] or 0) >= 7]
    run2_pt = sum(c["pt"] for c in llm_run2_recorder.calls)
    run2_ot = sum(c["ot"] for c in llm_run2_recorder.calls)
    run2_tt = sum(c["tt"] for c in llm_run2_recorder.calls)
    run2_cost = round(compute_cost_usd(run2_pt, run2_ot + run2_tt), 5)

    cache_usage_records = [
        u for u in quota_run2.usage_records if u.get("usage_source") == "CACHE"
    ]

    return {
        "case_id": fixture["case_id"],
        "milestone_count": n_ms,
        "computed_budget_s": computed_budget_s,
        "checkpoint_store_type": store_kind,
        "redis_url_used": REDIS_LOCAL_URL if use_redis else None,
        "store_is_durable": use_redis or bool(store_run1.is_durable),
        "fresh_store_client_on_resume": use_redis,
        "run1_interrupted": {
            "wall_s": run1_wall_s,
            "exception": run1_exc_info,
            "simulated_timeout_sequences": sorted(llm_run1_faulty.simulated_timeout_sequences),
            "completed_progress_sequences": sorted(p["milestone_sequence"] for p in run1_progress),
            "persisted_checkpoint_keys": persisted_keys_after_run1,
            "llm_calls": len(llm_run1_recorder.calls),
            "llm_call_sequences": sorted(c["milestone_seq"] for c in llm_run1_recorder.calls if c["milestone_seq"]),
            "prompt_tokens": run1_pt,
            "output_tokens": run1_ot,
            "thinking_tokens": run1_tt,
            "output_plus_thinking_tokens": run1_ot + run1_tt,
            "cost_usd": run1_cost,
        },
        "run2_resumed": {
            "delivered": run2_delivered,
            "error": run2_error,
            "wall_s": run2_wall_s,
            "from_checkpoint_count": len(from_cp_seqs),
            "from_checkpoint_sequences": from_cp_seqs,
            "fresh_ai_count": len(fresh_ai_seqs),
            "fresh_ai_sequences": fresh_ai_seqs,
            "llm_calls_total": len(llm_run2_recorder.calls),
            "llm_calls_m1_to_m6": len(run2_calls_m1_m6),
            "prompt_tokens_m1_to_m6": sum(c["pt"] for c in run2_calls_m1_m6),
            "output_tokens_m1_to_m6": sum(c["ot"] + c["tt"] for c in run2_calls_m1_m6),
            "llm_calls_m7_to_m12": len(run2_calls_m7_m12),
            "llm_call_sequences": sorted(c["milestone_seq"] for c in llm_run2_recorder.calls if c["milestone_seq"]),
            "prompt_tokens_total": run2_pt,
            "output_tokens_total": run2_ot,
            "thinking_tokens_total": run2_tt,
            "output_plus_thinking_tokens_total": run2_ot + run2_tt,
            "cost_usd": run2_cost,
            "quota_cache_usage_records_count": len(cache_usage_records),
            "persisted_checkpoint_keys_after_run2": persisted_keys_after_run2,
            "progress_events": run2_progress,
            "audit": audit_2,
        },
        "combined_run1_plus_run2": {
            "total_llm_calls": len(llm_run1_recorder.calls) + len(llm_run2_recorder.calls),
            "total_prompt_tokens": run1_pt + run2_pt,
            "total_output_plus_thinking_tokens": run1_ot + run1_tt + run2_ot + run2_tt,
            "total_cost_usd": round(run1_cost + run2_cost, 5),
        },
    }


# --------------------------------------------------------------------------- Main Orchestrator
async def run_all(args: argparse.Namespace) -> None:
    env_info = configure_production_live_env()
    scenarios_t1, baselines_t1 = load_exp17_timeout_scenarios_and_baselines()
    fix_12m = _build_super_long_roadmap_12m()
    fix_16m = _build_super_long_roadmap_16m()
    store_kind, use_redis = await _probe_redis_checkpoint_store()

    print("=== EXP 18 CONFIG & DRY-CHECK ===", flush=True)
    print(f"Model: {env_info['llm_model']} | Concurrency: {env_info['ai_decomposer_max_concurrency']}", flush=True)
    print(
        f"Budget formula: base={env_info['ai_sse_pipeline_timeout_seconds']}s, "
        f"+{env_info['ai_multi_wave_extra_seconds_per_wave']}s/wave, "
        f"max={env_info['ai_multi_wave_max_pipeline_timeout_seconds']}s",
        flush=True,
    )
    for m_cnt in (6, 7, 12, 16):
        b = calculate_multi_wave_pipeline_budget(m_cnt, concurrency=6)
        w = math.ceil(m_cnt / 6)
        print(f"  {m_cnt:2d} milestones -> {w} wave(s) -> budget={b:.1f}s (init TTL={min(360, max(120, int(b)+60))}s)", flush=True)
    print(
        f"Test 1 scenarios: {[s['scenario_id'] for s in scenarios_t1]} "
        f"(exp17 baselines loaded: {len(baselines_t1)}/4)",
        flush=True,
    )
    print(
        f"Test 2 fixtures: 12m effort={fix_12m['total_milestone_effort_minutes']}m / cap={fix_12m['available_capacity_minutes']}m; "
        f"16m effort={fix_16m['total_milestone_effort_minutes']}m / cap={fix_16m['available_capacity_minutes']}m",
        flush=True,
    )
    print(f"Test 3 checkpoint store: {store_kind} (redis_live={use_redis})", flush=True)

    # Validate milestone fixtures with deterministic milestone validator & pedagogy linter
    for fx in (fix_12m, fix_16m):
        ms_dicts = [
            {
                "sequence_order": m.sequence_order,
                "title": m.title,
                "learning_outcomes": list(m.learning_outcomes),
                "completion_criteria": m.completion_criteria,
                "estimated_effort_minutes": m.estimated_effort_minutes,
                "required_concepts": list(m.required_concepts),
            }
            for m in fx["milestones"]
        ]
        ms_v = validate_adaptive_milestones(ms_dicts)
        ms_p = lint_milestone_pedagogy(ms_dicts)
        assert not ms_v, f"{fx['case_id']} milestone validation failed: {[v.rule_code for v in ms_v]}"
        assert not ms_p.hard_violations, (
            f"{fx['case_id']} milestone pedagogy lint failed: "
            f"{[v.rule_code for v in ms_p.hard_violations]}"
        )
    print("Fixture validation: 12m & 16m milestones passed adaptive & pedagogy lint (0 violations).", flush=True)

    if args.dry_run:
        print("DRY-RUN OK. Exiting without LLM calls.", flush=True)
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    budget = BudgetTracker(cap_usd=args.budget, resume=args.resume_from_test2)
    base_adapter = LiteLLMAdapter()
    started_at = datetime.now(UTC).isoformat()

    if args.resume_from_test2 and RESULTS_JSON.exists():
        results = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
        results["test2_super_long"] = []
        results["test3_checkpoint_resume"] = None
        results["completed_at_utc"] = None
    else:
        results = {
            "experiment": "exp_18_long_roadmap_stress",
            "started_at_utc": started_at,
            "completed_at_utc": None,
            "production_config": env_info,
            "test1_exp17_retest": [],
            "test2_super_long": [],
            "test3_checkpoint_resume": None,
            "budget_summary": None,
        }

    def _save_results() -> None:
        results["budget_summary"] = dict(budget.data)
        RESULTS_JSON.write_text(
            json.dumps(results, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    # ---------------- TEST 1 ----------------
    if not args.resume_from_test2:
        print("\n================ TEST 1: Re-run 4 exp_17 Timeout Scenarios ================", flush=True)
        for sc in scenarios_t1:
            sid = sc["scenario_id"]
            print(f"-> Running {sid} (exp_17 timed out at {baselines_t1[sid]['exp17_decomposer_wall_s']}s)...", flush=True)
            r1 = await run_test1_single(sc, baselines_t1[sid], base_adapter, budget)
            results["test1_exp17_retest"].append(r1)
            _save_results()
            print(
                f"   DONE {sid}: delivered={r1['delivered']} apply={r1['apply_passed']} "
                f"ms={r1['milestone_count']} (waves={r1['waves']}, budget={r1['computed_budget_s']}s) "
                f"decomp={r1['decomposer_wall_s']}s wall={r1['wall_s']}s "
                f"hard_v={r1['audit']['hard_violation_count']} calls={r1['calls']} "
                f"cost=${r1['cost_usd']:.5f} (cum=${budget.est_usd:.4f})",
                flush=True,
            )
    else:
        print("\n================ TEST 1: Reusing completed 4/4 results from results.json ================", flush=True)

    # ---------------- TEST 2 ----------------
    print("\n================ TEST 2: Super-Long Stress (12 & 16 Milestones) ================", flush=True)
    for fx in (fix_12m, fix_16m):
        print(f"-> Running {fx['case_id']} ({len(fx['milestones'])} milestones)...", flush=True)
        r2 = await run_test2_super_long_case(fx, base_adapter, budget)
        results["test2_super_long"].append(r2)
        _save_results()
        print(
            f"   DONE {fx['case_id']}: delivered={r2['delivered']} tasks={r2['audit'].get('task_count')} "
            f"budget={r2['computed_budget_s']}s decomp={r2['decomposer_wall_s']}s "
            f"hard_v={r2['audit']['hard_violation_count']} calls={r2['calls']} "
            f"on_progress={r2['on_progress_callbacks_count']} heartbeats={r2['quota_heartbeat_extensions_count']} "
            f"cost=${r2['cost_usd']:.5f} (cum=${budget.est_usd:.4f})",
            flush=True,
        )

    # ---------------- TEST 3 ----------------
    print("\n================ TEST 3: Durable Checkpoint Resume (12 Milestones) ================", flush=True)
    r3 = await run_test3_checkpoint_resume(base_adapter, budget)
    results["test3_checkpoint_resume"] = r3
    results["completed_at_utc"] = datetime.now(UTC).isoformat()
    _save_results()
    print(
        f"   RUN 1: store={r3['checkpoint_store_type']} (durable={r3['store_is_durable']}) "
        f"exc={r3['run1_interrupted']['exception'].get('exception_type')} "
        f"completed={r3['run1_interrupted']['exception'].get('completed_milestones')}/"
        f"{r3['run1_interrupted']['exception'].get('total_milestones')} "
        f"resumable={r3['run1_interrupted']['exception'].get('resumable')} "
        f"redis_keys={r3['run1_interrupted']['persisted_checkpoint_keys']} "
        f"wall={r3['run1_interrupted']['wall_s']}s cost=${r3['run1_interrupted']['cost_usd']:.5f}",
        flush=True,
    )
    print(
        f"   RUN 2: delivered={r3['run2_resumed']['delivered']} "
        f"from_cp={r3['run2_resumed']['from_checkpoint_count']}/12 "
        f"calls_m1_6={r3['run2_resumed']['llm_calls_m1_to_m6']} "
        f"pt_m1_6={r3['run2_resumed']['prompt_tokens_m1_to_m6']} "
        f"calls_m7_12={r3['run2_resumed']['llm_calls_m7_to_m12']} "
        f"wall={r3['run2_resumed']['wall_s']}s "
        f"hard_v={r3['run2_resumed']['audit']['hard_violation_count']} "
        f"cost=${r3['run2_resumed']['cost_usd']:.5f}",
        flush=True,
    )
    print(f"\n=== ALL TESTS COMPLETE | Total USD: ${budget.est_usd:.5f} / ${args.budget:.2f} ===", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="FocusFlow Exp 18: Long Roadmap Live Stress Test")
    parser.add_argument("--dry-run", action="store_true", help="Validate fixtures and config without LLM calls")
    parser.add_argument("--resume-from-test2", action="store_true", help="Keep Test 1 results and re-run Test 2 & Test 3")
    parser.add_argument("--budget", type=float, default=DEFAULT_SAFE_STOP_USD, help="Safe stop USD cap (<=3.00)")
    args = parser.parse_args()
    asyncio.run(run_all(args))


if __name__ == "__main__":
    main()

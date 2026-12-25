"""Zero-monkeypatch in-memory ports, telemetry wrappers, budget tracker, and 5-layer mock LLM.

Provides clean Dependency-Injection implementations of all Planning and Evaluation
Protocol ports so the 5-layer evaluation harness runs the real FocusFlow use cases
end-to-end without touching ``backend/src/`` or requiring Postgres/Redis.
"""

from __future__ import annotations

import asyncio
import contextvars
import copy
import html
import json
import re
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Self
from uuid import UUID

from src.account.domain.services.mastery_policy import (
    EvidenceType,
    MasteryEvidence,
    MasteryLevel,
    MasteryPolicy,
    MasteryState,
)
from src.account.public_api import (
    AvailabilityGateResultDTO,
    AvailabilityQueryPort,
    AvailabilitySnapshotDTO,
    ConceptMasterySnapshotDTO,
    LearnerMemoryItemSnapshotDTO,
    LearnerMemoryQueryPort,
    LearnerMemoryScope,
    LearnerProfileDTO,
    LearnerProfileQueryPort,
    ProposedTaskBlockDTO,
    QuotaFacadePort,
    UserQueryPort,
    UserSnapshotDTO,
)
from src.evaluation.domain.models.intelligence import MilestoneProof, WeeklyReview
from src.evaluation.public_api import ScheduleChangeLogEntryDTO, ScheduleChangeLogPort
from src.execution.public_api import (
    ExecutionScheduleSyncPort,
    ExistingScheduledTaskDTO,
    MilestoneEvidenceDTO,
    MilestoneEvidenceQueryPort,
    ScheduleSyncResultDTO,
    WeeklyExecutionMetricsDTO,
    WeeklyExecutionMetricsQueryPort,
)
from src.planning.application.ports.knowledge_base_port import KnowledgeBasePort
from src.planning.application.ports.knowledge_source_repository_port import (
    KnowledgeSourceRepositoryPort,
)
from src.planning.application.ports.planning_repository_ports import (
    GoalRepositoryPort,
    MilestoneRepositoryPort,
    OfficialScheduleRepositoryPort,
    RoadmapRepositoryPort,
    ScheduleProposalRepositoryPort,
)
from src.planning.application.ports.schedule_block_repository_port import (
    ScheduleBlockRepositoryPort,
)
from src.planning.domain.models.goal import Goal
from src.planning.domain.models.knowledge_concept import (
    ConceptPrerequisiteGraph,
    LearningConcept,
    LearningResource,
)
from src.planning.domain.models.knowledge_source import (
    KnowledgeChunk,
    KnowledgeIngestionStatus,
    KnowledgeSource,
    KnowledgeSourceType,
)
from src.planning.domain.models.milestone import Milestone
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.models.schedule import (
    OfficialSchedule,
    ScheduleProposal,
    ScheduleProposalStatus,
)
from src.planning.domain.models.schedule_block import ScheduleBlock
from src.planning.infrastructure.repositories.sqlalchemy_knowledge_base_repository import (
    VERIFIED_SEED_CONCEPTS,
    VERIFIED_SEED_EDGES,
    VERIFIED_SEED_RESOURCES,
    InMemoryKnowledgeBaseRepository,
)
from src.planning.public_api import (
    MilestoneExecutionContextDTO,
    MilestoneOwnershipDTO,
    MilestoneOwnershipQueryPort,
)
from src.shared_kernel.application.harness.workflow_port import BufferedWorkflowRepo
from src.shared_kernel.application.llm_port import (
    LLMGenerationResult,
    LLMProviderPort,
    LLMToolDeclarationDTO,
    LLMToolExecutor,
)
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.domain.base import generate_uuid7, utc_now
from src.shared_kernel.domain.model_pricing import (
    ONE_MILLION_TOKENS,
    PricingSchedule,
    get_pricing_schedule,
    resolve_canonical_gateway_model,
)
from tests.helpers.mock_llm_adapter import (
    MockLLMAdapter,
    _extract_json_schema,
    _normalize_schema_and_validate,
    _parse_prefetched_resource_ids_from_prompt,
)

# ---------------------------------------------------------------------------
# Stage Tagging & Pricing / Budget Governance
# ---------------------------------------------------------------------------
CURRENT_STAGE: contextvars.ContextVar[str] = contextvars.ContextVar(
    "FIVE_LAYER_CURRENT_STAGE", default="UNKNOWN"
)


def _bare_model(model_id: str) -> str:
    """Drop the LiteLLM provider prefix: 'gemini/gemini-4-hydrogen' -> 'gemini-4-hydrogen'."""
    return model_id.rsplit("/", 1)[-1]


def _price_of(model_id: str, on: date | None = None) -> PricingSchedule:
    return get_pricing_schedule(_bare_model(model_id), on or utc_now().date())


def compute_call_cost_usd(
    prompt_tokens: int,
    output_tokens: int,
    *,
    model_id: str,
    on: date | None = None,
) -> float:
    """Estimate USD cost at the provider list price in the production pricing registry.

    ``output_tokens`` must already include thinking tokens, as in ``LLMGenerationResult``.
    Raises ``UnknownModelPricingError`` for unpriced models so a live run cannot report $0
    or slip past its budget cap.
    """
    schedule = _price_of(model_id, on)
    cost = (
        max(0, int(prompt_tokens or 0)) * schedule.input_price_per_million
        + max(0, int(output_tokens or 0)) * schedule.output_price_per_million
    ) / ONE_MILLION_TOKENS
    return float(cost)


def _pricing_entry(model_id: str) -> dict[str, Any]:
    schedule = _price_of(model_id)
    return {
        "version": schedule.version,
        "input": float(schedule.input_price_per_million),
        "output_including_thinking": float(schedule.output_price_per_million),
    }


def _stage_to_budget_bucket(stage: str) -> str:
    s = (stage or "").lower()
    if "judge" in s:
        return "judge_usd"
    if "sim" in s:
        return "sim_usd"
    if any(k in s for k in ("milestone", "decomposer", "proposal", "plan")):
        return "planning_usd"
    if "prove" in s:
        return "prove_usd"
    if any(k in s for k in ("weekly", "monthly", "review")):
        return "review_usd"
    return "other_usd"


class BudgetExceededError(RuntimeError):
    """Raised when live LLM spend hits or exceeds the configured budget cap."""


class BudgetTracker:
    """Async-safe persistent USD & token budget tracker across all 5 layers."""

    def __init__(
        self,
        cap_usd: float = 5.0,
        soft_stop_usd: float = 4.75,
        path: Path | None = None,
    ) -> None:
        self.cap_usd = max(0.0, float(cap_usd))
        self.soft_stop_usd = min(self.cap_usd, max(0.0, float(soft_stop_usd)))
        self.path = path
        self._lock = asyncio.Lock()
        self.total_usd: float = 0.0
        self.total_calls: int = 0
        self.total_prompt_tokens: int = 0
        self.total_output_tokens: int = 0
        self.total_thinking_tokens: int = 0
        self.buckets_usd: dict[str, float] = {
            "planning_usd": 0.0,
            "prove_usd": 0.0,
            "review_usd": 0.0,
            "judge_usd": 0.0,
            "sim_usd": 0.0,
            "other_usd": 0.0,
        }
        self.by_stage: dict[str, dict[str, Any]] = {}
        self.pricing: dict[str, dict[str, Any]] = {}
        if self.path is not None and self.path.exists():
            self.load_existing()

    def load_existing(self) -> None:
        if self.path is None or not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(raw, dict):
            return
        total_usd = float(raw.get("total_usd", 0.0) or 0.0)
        pricing = raw.get("pricing_usd_per_1m") or {}
        if total_usd > 0 and (
            not pricing
            or any(
                not isinstance(entry, dict) or entry != _pricing_entry(model)
                for model, entry in pricing.items()
            )
        ):
            raise ValueError(
                f"{self.path} was recorded with different pricing; "
                "use a new output directory instead of resuming."
            )
        self.pricing = dict(pricing) if total_usd > 0 else {}
        self.total_usd = total_usd
        self.total_calls = int(raw.get("total_calls", 0) or 0)
        self.total_prompt_tokens = int(raw.get("total_prompt_tokens", 0) or 0)
        self.total_output_tokens = int(raw.get("total_output_tokens", 0) or 0)
        self.total_thinking_tokens = int(raw.get("total_thinking_tokens", 0) or 0)
        for k in self.buckets_usd:
            if k in raw.get("buckets_usd", {}):
                self.buckets_usd[k] = float(raw["buckets_usd"][k] or 0.0)
        if isinstance(raw.get("by_stage"), dict):
            self.by_stage = dict(raw["by_stage"])

    @property
    def is_soft_stopped(self) -> bool:
        return self.total_usd >= self.soft_stop_usd

    @property
    def is_capped(self) -> bool:
        return self.total_usd >= self.cap_usd

    def check_can_proceed(self, model_id: str) -> None:
        """Reject a paid call up front when the budget is spent or the model has no price."""
        _price_of(model_id)
        if self.total_usd >= self.cap_usd:
            raise BudgetExceededError(
                f"Budget hard cap reached (${self.total_usd:.4f} >= ${self.cap_usd:.2f})."
            )

    async def record_usage(
        self,
        *,
        stage: str,
        prompt_tokens: int,
        output_tokens: int,
        thinking_tokens: int = 0,
        model_id: str = "",
        latency_ms: float = 0.0,
        status: str = "OK",
        billable: bool = True,
    ) -> float:
        cost = (
            compute_call_cost_usd(prompt_tokens, output_tokens, model_id=model_id)
            if billable
            else 0.0
        )
        async with self._lock:
            if billable:
                canonical = resolve_canonical_gateway_model(_bare_model(model_id))
                self.pricing[canonical] = _pricing_entry(model_id)
            self.total_calls += 1
            self.total_prompt_tokens += max(0, int(prompt_tokens or 0))
            self.total_output_tokens += max(0, int(output_tokens or 0))
            self.total_thinking_tokens += max(0, int(thinking_tokens or 0))
            self.total_usd = round(self.total_usd + cost, 8)
            bucket = _stage_to_budget_bucket(stage)
            self.buckets_usd[bucket] = round(self.buckets_usd.get(bucket, 0.0) + cost, 8)
            st = self.by_stage.setdefault(
                stage,
                {
                    "calls": 0,
                    "prompt_tokens": 0,
                    "output_tokens": 0,
                    "thinking_tokens": 0,
                    "usd": 0.0,
                    "errors": 0,
                    "models": {},
                },
            )
            st["calls"] = int(st["calls"]) + 1
            st["prompt_tokens"] = int(st["prompt_tokens"]) + max(0, int(prompt_tokens or 0))
            st["output_tokens"] = int(st["output_tokens"]) + max(0, int(output_tokens or 0))
            st["thinking_tokens"] = int(st["thinking_tokens"]) + max(0, int(thinking_tokens or 0))
            st["usd"] = round(float(st["usd"]) + cost, 8)
            if status != "OK":
                st["errors"] = int(st["errors"]) + 1
            if model_id:
                models_map = st.setdefault("models", {})
                models_map[model_id] = int(models_map.get(model_id, 0)) + 1
            del latency_ms
            self._persist_unlocked()
        return cost

    def to_dict(self) -> dict[str, Any]:
        return {
            "cap_usd": round(self.cap_usd, 4),
            "soft_stop_usd": round(self.soft_stop_usd, 4),
            "total_usd": round(self.total_usd, 6),
            "remaining_usd": round(max(0.0, self.cap_usd - self.total_usd), 6),
            "soft_stopped": self.is_soft_stopped,
            "capped": self.is_capped,
            "total_calls": self.total_calls,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_thinking_tokens": self.total_thinking_tokens,
            "pricing_usd_per_1m": self.pricing,
            "buckets_usd": {k: round(v, 6) for k, v in self.buckets_usd.items()},
            "by_stage": self.by_stage,
        }

    def _persist_unlocked(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def save(self) -> None:
        self._persist_unlocked()


# ---------------------------------------------------------------------------
# Recording LLM Provider Wrapper (Zero-Monkeypatch DI Telemetry)
# ---------------------------------------------------------------------------
class RecordingLLMProvider(LLMProviderPort):
    """Wraps any LLMProviderPort to capture stage-tagged latency, tokens, and USD cost."""

    def __init__(
        self,
        inner: LLMProviderPort,
        *,
        budget_tracker: BudgetTracker | None = None,
        billable: bool = True,
    ) -> None:
        self._inner = inner
        self._budget = budget_tracker
        self._billable = billable
        self.records: list[dict[str, Any]] = []
        self.last_stream_usage: dict[str, Any] = {}

    @property
    def model_identifier(self) -> str:
        return str(getattr(self._inner, "model_identifier", "mock/five-layer"))

    @property
    def last_model_used(self) -> str:
        return str(getattr(self._inner, "last_model_used", self.model_identifier) or "")

    @property
    def last_degraded_model_used(self) -> bool:
        return bool(getattr(self._inner, "last_degraded_model_used", False))

    @property
    def supports_native_structured_output(self) -> bool:
        return bool(getattr(self._inner, "supports_native_structured_output", False))

    @property
    def supports_structured_streaming(self) -> bool:
        return bool(getattr(self._inner, "supports_structured_streaming", False))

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
        if self._budget is not None and self._billable:
            self._budget.check_can_proceed(self.model_identifier)
        stage = CURRENT_STAGE.get()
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
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            p_tok = int(res.prompt_tokens or 0)
            o_tok = int(res.output_tokens or 0)
            t_tok = int(res.thinking_tokens or 0)
            model_id = str(res.model_id or self.last_model_used or self.model_identifier)
            cost_usd = (
                compute_call_cost_usd(p_tok, o_tok, model_id=model_id) if self._billable else 0.0
            )
            self.records.append(
                {
                    "stage": stage,
                    "prompt_tokens": p_tok,
                    "output_tokens": o_tok,
                    "thinking_tokens": t_tok,
                    "latency_ms": elapsed_ms,
                    "model_id": model_id,
                    "status": "OK",
                    "tool_calls_count": len(res.raw_tool_results or ()),
                    "cost_usd": round(cost_usd, 8),
                }
            )
            if self._budget is not None:
                await self._budget.record_usage(
                    stage=stage,
                    prompt_tokens=p_tok,
                    output_tokens=o_tok,
                    thinking_tokens=t_tok,
                    model_id=model_id,
                    latency_ms=elapsed_ms,
                    status="OK",
                    billable=self._billable,
                )
            return res
        except BaseException as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            self.records.append(
                {
                    "stage": stage,
                    "prompt_tokens": 0,
                    "output_tokens": 0,
                    "thinking_tokens": 0,
                    "latency_ms": elapsed_ms,
                    "model_id": self.last_model_used or self.model_identifier,
                    "status": f"ERR:{type(exc).__name__}",
                    "tool_calls_count": 0,
                    "cost_usd": 0.0,
                }
            )
            if self._budget is not None and not isinstance(exc, BudgetExceededError):
                await self._budget.record_usage(
                    stage=stage,
                    prompt_tokens=0,
                    output_tokens=0,
                    thinking_tokens=0,
                    model_id=self.last_model_used or self.model_identifier,
                    latency_ms=elapsed_ms,
                    status=f"ERR:{type(exc).__name__}",
                    billable=False,
                )
            raise

    async def stream_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: dict[str, Any] | type[Any] | None = None,
        thinking_level: str | None = None,
        timeout_seconds: float | None = None,
    ) -> AsyncIterator[str]:
        if self._budget is not None and self._billable:
            self._budget.check_can_proceed(self.model_identifier)
        stage = CURRENT_STAGE.get()
        t0 = time.perf_counter()
        inner_stream = self._inner.stream_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=response_schema,
            thinking_level=thinking_level,
            timeout_seconds=timeout_seconds,
        )
        try:
            async for chunk in inner_stream:
                yield chunk
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            usage = dict(getattr(self._inner, "last_stream_usage", {}) or {})
            self.last_stream_usage = usage
            p_tok = int(usage.get("prompt_tokens", 0) or 0)
            o_tok = int(usage.get("output_tokens", 0) or 0)
            t_tok = int(usage.get("thinking_tokens", 0) or 0)
            model_id = str(usage.get("model_id") or self.last_model_used or self.model_identifier)
            cost_usd = (
                compute_call_cost_usd(p_tok, o_tok, model_id=model_id) if self._billable else 0.0
            )
            self.records.append(
                {
                    "stage": stage,
                    "prompt_tokens": p_tok,
                    "output_tokens": o_tok,
                    "thinking_tokens": t_tok,
                    "latency_ms": elapsed_ms,
                    "model_id": model_id,
                    "status": "OK",
                    "tool_calls_count": 0,
                    "cost_usd": round(cost_usd, 8),
                }
            )
            if self._budget is not None:
                await self._budget.record_usage(
                    stage=stage,
                    prompt_tokens=p_tok,
                    output_tokens=o_tok,
                    thinking_tokens=t_tok,
                    model_id=model_id,
                    latency_ms=elapsed_ms,
                    status="OK",
                    billable=self._billable,
                )
        except BaseException as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            self.records.append(
                {
                    "stage": stage,
                    "prompt_tokens": 0,
                    "output_tokens": 0,
                    "thinking_tokens": 0,
                    "latency_ms": elapsed_ms,
                    "model_id": self.last_model_used or self.model_identifier,
                    "status": f"ERR:{type(exc).__name__}",
                    "tool_calls_count": 0,
                    "cost_usd": 0.0,
                }
            )
            raise

    def stage_summary(self) -> dict[str, dict[str, Any]]:
        summary: dict[str, dict[str, Any]] = {}
        for rec in self.records:
            st = str(rec["stage"])
            b = summary.setdefault(
                st,
                {
                    "calls": 0,
                    "prompt_tokens": 0,
                    "output_tokens": 0,
                    "thinking_tokens": 0,
                    "latency_ms": 0.0,
                    "cost_usd": 0.0,
                    "errors": 0,
                },
            )
            b["calls"] += 1
            b["prompt_tokens"] += int(rec["prompt_tokens"])
            b["output_tokens"] += int(rec["output_tokens"])
            b["thinking_tokens"] += int(rec["thinking_tokens"])
            b["latency_ms"] = round(float(b["latency_ms"]) + float(rec["latency_ms"]), 3)
            b["cost_usd"] = round(float(b["cost_usd"]) + float(rec["cost_usd"]), 8)
            if rec["status"] != "OK":
                b["errors"] += 1
        return summary


# ---------------------------------------------------------------------------
# In-Memory Planning Repositories & Ports
# ---------------------------------------------------------------------------
class InMemUoW(AsyncUnitOfWork):
    """Minimal no-op AsyncUnitOfWork compatible with both Planning and Evaluation use cases."""

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def close(self) -> None:
        return None

    def collect_events_from(self, *aggregates: Any) -> None:
        del aggregates


class InMemGoalRepo(GoalRepositoryPort):
    def __init__(self, goal: Goal | None = None) -> None:
        self.items: dict[UUID, Goal] = {}
        if goal is not None:
            self.items[goal.id] = goal

    async def save(self, goal: Goal) -> Goal:
        self.items[goal.id] = goal
        return goal

    async def get_by_id(self, goal_id: UUID) -> Goal | None:
        return self.items.get(goal_id)

    async def get_by_id_for_user(self, goal_id: UUID, user_id: UUID) -> Goal | None:
        g = self.items.get(goal_id)
        return g if g is not None and g.user_id == user_id else None

    async def list_by_user_id(self, user_id: UUID) -> list[Goal]:
        return [g for g in self.items.values() if g.user_id == user_id]


class InMemRoadmapRepo(RoadmapRepositoryPort):
    def __init__(self, roadmap: Roadmap | None = None) -> None:
        self.items: dict[UUID, Roadmap] = {}
        if roadmap is not None:
            self.items[roadmap.id] = roadmap

    async def save(self, roadmap: Roadmap) -> Roadmap:
        self.items[roadmap.id] = roadmap
        return roadmap

    async def get_by_id(self, roadmap_id: UUID) -> Roadmap | None:
        return self.items.get(roadmap_id)

    async def get_by_id_for_user(self, roadmap_id: UUID, user_id: UUID) -> Roadmap | None:
        r = self.items.get(roadmap_id)
        return r if r is not None and r.user_id == user_id else None

    async def list_by_user_id(self, user_id: UUID, *, status: str | None = None) -> list[Roadmap]:
        return [
            r
            for r in self.items.values()
            if r.user_id == user_id and (status is None or r.status.value == status)
        ]

    async def count_active_by_user_id(
        self, user_id: UUID, *, exclude_roadmap_id: UUID | None = None
    ) -> int:
        return sum(
            1
            for r in self.items.values()
            if r.user_id == user_id
            and r.status == RoadmapStatus.ACTIVE
            and r.id != exclude_roadmap_id
        )


class InMemMilestoneRepo(MilestoneRepositoryPort):
    def __init__(
        self,
        roadmap_id: UUID | None = None,
        milestones: Sequence[Milestone] = (),
    ) -> None:
        self.by_roadmap: dict[UUID, list[Milestone]] = {}
        if roadmap_id is not None:
            self.by_roadmap[roadmap_id] = list(milestones)

    async def save_many(self, roadmap_id: UUID, milestones: Sequence[Milestone]) -> list[Milestone]:
        self.by_roadmap[roadmap_id] = list(milestones)
        return sorted(self.by_roadmap[roadmap_id], key=lambda m: m.sequence_order)

    async def list_by_roadmap_id(self, roadmap_id: UUID) -> list[Milestone]:
        return sorted(self.by_roadmap.get(roadmap_id, []), key=lambda m: m.sequence_order)

    async def approve_all_for_roadmap(self, roadmap_id: UUID, now: datetime) -> list[Milestone]:
        items = self.by_roadmap.get(roadmap_id, [])
        for m in items:
            m.approve(now)
        return sorted(items, key=lambda m: m.sequence_order)


class InMemProposalRepo(ScheduleProposalRepositoryPort):
    def __init__(self) -> None:
        self.items: dict[UUID, ScheduleProposal] = {}

    async def save(self, proposal: ScheduleProposal) -> ScheduleProposal:
        self.items[proposal.id] = proposal
        return proposal

    async def get_by_id(self, proposal_id: UUID) -> ScheduleProposal | None:
        return self.items.get(proposal_id)

    async def get_current_draft(self, roadmap_id: UUID) -> ScheduleProposal | None:
        for p in self.items.values():
            if p.roadmap_id == roadmap_id and p.status == ScheduleProposalStatus.DRAFT:
                return p
        return None

    async def list_by_roadmap_id(self, roadmap_id: UUID) -> list[ScheduleProposal]:
        return [p for p in self.items.values() if p.roadmap_id == roadmap_id]

    async def discard_existing_drafts(self, roadmap_id: UUID, now: datetime) -> int:
        cnt = 0
        for p in self.items.values():
            if p.roadmap_id == roadmap_id and p.status == ScheduleProposalStatus.DRAFT:
                p.mark_discarded(now)
                cnt += 1
        return cnt


class InMemScheduleRepo(OfficialScheduleRepositoryPort):
    def __init__(self) -> None:
        self.schedules: dict[UUID, OfficialSchedule] = {}

    async def get_by_roadmap_id(self, roadmap_id: UUID) -> OfficialSchedule | None:
        return self.schedules.get(roadmap_id)

    async def save(self, schedule: OfficialSchedule) -> OfficialSchedule:
        self.schedules[schedule.roadmap_id] = schedule
        return schedule


class InMemBlockRepo(ScheduleBlockRepositoryPort):
    def __init__(self) -> None:
        self.blocks: list[ScheduleBlock] = []

    async def get_by_schedule_id(self, schedule_id: UUID) -> list[ScheduleBlock]:
        return [b for b in self.blocks if b.official_schedule_id == schedule_id]

    async def list_by_roadmap_ids(self, roadmap_ids: Sequence[UUID]) -> list[ScheduleBlock]:
        allowed = set(roadmap_ids)
        return [b for b in self.blocks if b.roadmap_id in allowed]

    async def save_all(self, blocks: Sequence[ScheduleBlock]) -> list[ScheduleBlock]:
        self.blocks = list(blocks)
        return self.blocks


class InMemAvailabilityPort(AvailabilityQueryPort):
    def __init__(self, snapshot: AvailabilitySnapshotDTO) -> None:
        self._snapshot = snapshot

    async def get_active_availability(self, user_id: UUID) -> AvailabilitySnapshotDTO | None:
        del user_id
        return self._snapshot

    async def validate_schedule_proposal(
        self,
        user_id: UUID,
        proposed_tasks: list[ProposedTaskBlockDTO],
        occupied_tasks: list[ProposedTaskBlockDTO] | None = None,
        expected_updated_at: str | None = None,
    ) -> AvailabilityGateResultDTO:
        del user_id, proposed_tasks, occupied_tasks, expected_updated_at
        return AvailabilityGateResultDTO(
            is_valid=True,
            has_soft_overflow=False,
            overflow_minutes=0,
            violation_reasons=(),
            availability_updated_at=self._snapshot.updated_at,
        )


class InMemLearnerProfilePort(LearnerProfileQueryPort):
    def __init__(
        self,
        user_id: UUID,
        *,
        opt_session_minutes: int = 60,
        peak_productivity_slots: Sequence[str] = ("EVENING",),
        estimation_bias_beta: float = 1.0,
    ) -> None:
        self._profile = LearnerProfileDTO(
            user_id=user_id,
            opt_session_minutes=max(15, int(opt_session_minutes)),
            estimation_bias_beta=float(estimation_bias_beta),
            peak_productivity_slots={"slots": list(peak_productivity_slots)},
            is_cold_start=False,
        )

    async def get_learner_profile(self, user_id: UUID) -> LearnerProfileDTO:
        del user_id
        return self._profile


class InMemExecSyncPort(ExecutionScheduleSyncPort):
    def __init__(self) -> None:
        self.synced_tasks: list[Any] = []
        self.synced_dependencies: list[Any] = []

    async def get_tasks_for_roadmaps(
        self, *args: Any, **kwargs: Any
    ) -> list[ExistingScheduledTaskDTO]:
        del args, kwargs
        return []

    async def sync_official_schedule_tasks(self, **kwargs: Any) -> ScheduleSyncResultDTO:
        tasks = list(kwargs.get("proposed_tasks") or [])
        deps = list(kwargs.get("proposed_dependencies") or [])
        self.synced_tasks = tasks
        self.synced_dependencies = deps
        return ScheduleSyncResultDTO(
            roadmap_id=kwargs["roadmap_id"],
            official_schedule_id=kwargs["official_schedule_id"],
            preserved_completed_tasks_count=0,
            replaced_tasks_count=0,
            inserted_tasks_count=len(tasks),
            affected_tasks_count=len(tasks),
            total_shifted_minutes=0,
            total_active_sessions=len(tasks),
            total_planned_minutes=sum(int(t.estimated_minutes) for t in tasks),
        )


class InMemChangeLogPort(ScheduleChangeLogPort):
    def __init__(self) -> None:
        self.logs: list[dict[str, Any]] = []

    async def record_change_log(self, **kwargs: Any) -> ScheduleChangeLogEntryDTO:
        self.logs.append(dict(kwargs))
        return ScheduleChangeLogEntryDTO(
            id=generate_uuid7(),
            roadmap_id=kwargs["roadmap_id"],
            schedule_id=kwargs.get("schedule_id"),
            task_id=kwargs.get("task_id"),
            trigger_type=str(kwargs.get("trigger_type", "AI_REPLAN")),
            reason=kwargs.get("reason"),
            affected_tasks_count=int(kwargs.get("affected_tasks_count", 0)),
            total_shifted_minutes=int(kwargs.get("total_shifted_minutes", 0)),
            diff_payload=dict(kwargs.get("diff_payload") or {}),
            created_at=kwargs.get("now") or datetime.now(UTC),
            counts_toward_budget=bool(kwargs.get("counts_toward_budget", True)),
            disruption_category=kwargs.get("disruption_category"),
        )

    async def log_schedule_change(self, **kwargs: Any) -> ScheduleChangeLogEntryDTO:
        return await self.record_change_log(**kwargs)

    async def record_schedule_change(self, **kwargs: Any) -> ScheduleChangeLogEntryDTO:
        return await self.record_change_log(**kwargs)


class InMemUserQueryPort(UserQueryPort):
    def __init__(
        self,
        user_id: UUID,
        *,
        timezone: str = "Asia/Ho_Chi_Minh",
        tier: str = "PRO",
    ) -> None:
        self._snapshot = UserSnapshotDTO(
            id=user_id,
            email="eval-learner@synthetic.focusflow.local",
            full_name="Synthetic Eval Learner",
            role="LEARNER",
            tier=tier,
            is_locked=False,
            timezone=timezone,
        )

    async def get_user_by_id(self, user_id: UUID) -> UserSnapshotDTO | None:
        return self._snapshot if user_id == self._snapshot.id else None

    async def get_user_by_email(self, email: str) -> UserSnapshotDTO | None:
        return self._snapshot if email == self._snapshot.email else None

    async def get_users_by_ids(self, user_ids: Sequence[UUID]) -> dict[UUID, UserSnapshotDTO]:
        return {self._snapshot.id: self._snapshot} if self._snapshot.id in user_ids else {}


class InMemQuotaFacade(QuotaFacadePort):
    def __init__(self) -> None:
        self.reserved: list[UUID] = []
        self.committed: list[tuple[UUID, int, int, str]] = []
        self.released: list[tuple[UUID, str]] = []
        self.usage_attempts: list[dict[str, Any]] = []

    async def check_quota_available(self, user_id: UUID, min_credits: int = 1) -> bool:
        del user_id, min_credits
        return True

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "ROADMAP_GEN",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID:
        del user_id, operation_type, cost, ttl_seconds
        rid = generate_uuid7()
        self.reserved.append(rid)
        return rid

    async def commit_reservation(
        self,
        reservation_id: UUID,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "gemini-3.8-flash",
    ) -> None:
        self.committed.append((reservation_id, prompt_tokens, completion_tokens, model_name))

    async def release_reservation(self, reservation_id: UUID, reason: str = "RELEASED") -> None:
        self.released.append((reservation_id, reason))

    async def extend_reservation_ttl(self, reservation_id: UUID, *, ttl_seconds: int = 120) -> bool:
        del reservation_id, ttl_seconds
        return True

    async def expire_stale_reservations(self, now: datetime | None = None) -> int:
        del now
        return 0

    async def record_attempt_usage(self, **kwargs: Any) -> Any:
        self.usage_attempts.append(dict(kwargs))
        return None


class InMemWorkflowRepo(BufferedWorkflowRepo):
    """In-memory WorkflowRepositoryPort capturing AI harness runs and steps."""


class InMemKnowledgeSourceRepo(KnowledgeSourceRepositoryPort):
    """Serves scenario-defined RAG chunks as indexed KnowledgeSource / KnowledgeChunk models."""

    def __init__(
        self,
        *,
        user_id: UUID,
        goal_id: UUID,
        rag_chunks: Sequence[dict[str, Any]] = (),
        now: datetime | None = None,
    ) -> None:
        ts = now or datetime(2026, 12, 14, 9, 0, tzinfo=UTC)
        self._sources: dict[UUID, KnowledgeSource] = {}
        self._chunks: list[KnowledgeChunk] = []

        source_id_map: dict[str, UUID] = {}
        grouped_counts: dict[str, int] = {}
        titles_by_raw_id: dict[str, str] = {}

        for raw in rag_chunks:
            if not isinstance(raw, dict):
                continue
            raw_sid = str(raw.get("source_id") or "src-default")
            if raw_sid not in source_id_map:
                source_id_map[raw_sid] = generate_uuid7()
            grouped_counts[raw_sid] = grouped_counts.get(raw_sid, 0) + 1
            titles_by_raw_id.setdefault(
                raw_sid, str(raw.get("source_title") or f"RAG Source {raw_sid}")
            )

        for raw_sid, sid in source_id_map.items():
            self._sources[sid] = KnowledgeSource(
                id=sid,
                user_id=user_id,
                goal_id=goal_id,
                source_type=KnowledgeSourceType.TXT,
                title=titles_by_raw_id[raw_sid],
                source_uri=None,
                content_hash=f"sha256:eval:{raw_sid}",
                ingestion_status=KnowledgeIngestionStatus.INDEXED,
                chunk_count=max(1, grouped_counts[raw_sid]),
                provenance_metadata={"raw_source_id": raw_sid, "origin": "scenario_rag"},
                error_detail=None,
                created_at=ts,
                updated_at=ts,
            )

        for idx, raw in enumerate(rag_chunks):
            if not isinstance(raw, dict):
                continue
            raw_sid = str(raw.get("source_id") or "src-default")
            sid = source_id_map[raw_sid]
            content = str(raw.get("content") or "").strip()
            if not content:
                continue
            token_count = max(1, len(content.split()))
            self._chunks.append(
                KnowledgeChunk(
                    id=generate_uuid7(),
                    source_id=sid,
                    goal_id=goal_id,
                    chunk_index=max(0, int(raw.get("chunk_index", idx) or 0)),
                    content=content,
                    token_count=token_count,
                    provenance_json={
                        "raw_source_id": raw_sid,
                        "source_title": str(raw.get("source_title") or ""),
                        "score": float(raw.get("score", 0.92) or 0.92),
                    },
                    created_at=ts,
                    section_title=str(raw.get("source_title") or "") or None,
                )
            )

    async def save_source(self, source: KnowledgeSource) -> KnowledgeSource:
        self._sources[source.id] = source
        return source

    async def get_source_for_user(self, source_id: UUID, user_id: UUID) -> KnowledgeSource | None:
        src = self._sources.get(source_id)
        return src if src is not None and src.user_id == user_id else None

    async def list_sources_for_goal(self, goal_id: UUID, user_id: UUID) -> list[KnowledgeSource]:
        return [s for s in self._sources.values() if s.goal_id == goal_id and s.user_id == user_id]

    async def replace_chunks(self, source_id: UUID, chunks: list[KnowledgeChunk]) -> None:
        self._chunks = [c for c in self._chunks if c.source_id != source_id] + list(chunks)

    async def hybrid_search(
        self,
        *,
        goal_id: UUID,
        query: str,
        query_embedding: list[float],
        limit: int,
    ) -> list[KnowledgeChunk]:
        del query, query_embedding
        matching = [c for c in self._chunks if c.goal_id == goal_id]
        return matching[: max(0, int(limit))]


class InMemKnowledgeBasePort(KnowledgeBasePort):
    """Wraps InMemoryKnowledgeBaseRepository and records fetched prerequisite graphs."""

    def __init__(
        self,
        extra_resources: Sequence[LearningResource] = (),
    ) -> None:
        self._inner = InMemoryKnowledgeBaseRepository(
            concepts=VERIFIED_SEED_CONCEPTS,
            edges=VERIFIED_SEED_EDGES,
            resources=(*VERIFIED_SEED_RESOURCES, *extra_resources),
        )
        self.fetched_graphs: list[ConceptPrerequisiteGraph] = []
        self.fetched_resources: list[LearningResource] = []

    async def search_concepts(
        self,
        query: str,
        *,
        domain: str | None = None,
        learner_level: str | None = None,
        limit: int = 10,
    ) -> list[LearningConcept]:
        return await self._inner.search_concepts(
            query, domain=domain, learner_level=learner_level, limit=limit
        )

    async def get_prerequisite_graph(
        self,
        concept_ids: Sequence[str],
        *,
        max_depth: int = 3,
    ) -> ConceptPrerequisiteGraph:
        graph = await self._inner.get_prerequisite_graph(concept_ids, max_depth=max_depth)
        if graph.nodes or graph.edges:
            self.fetched_graphs.append(graph)
        return graph

    async def get_learning_resources_and_guidance(
        self,
        *,
        query: str | None = None,
        domain: str | None = None,
        concept_ids: Sequence[str] = (),
        task_type: str | None = None,
        limit: int = 10,
    ) -> list[LearningResource]:
        resources = await self._inner.get_learning_resources_and_guidance(
            query=query,
            domain=domain,
            concept_ids=concept_ids,
            task_type=task_type,
            limit=limit,
        )
        self.fetched_resources.extend(resources)
        return resources


# ---------------------------------------------------------------------------
# In-Memory Learner Memory Port (Backed by REAL MasteryPolicy.apply)
# ---------------------------------------------------------------------------
@dataclass
class _MasteryRecord:
    concept_id: str
    concept_name: str
    state: MasteryState
    last_evidence_type: str = "PROVE_MODE"
    status: str = "ACTIVE"


class InMemLearnerMemoryPort(LearnerMemoryQueryPort):
    """In-memory LearnerMemoryQueryPort backed by real ``MasteryPolicy.apply(...)``."""

    def __init__(
        self,
        user_id: UUID,
        *,
        memories: Sequence[dict[str, Any]] = (),
        concept_masteries: Sequence[dict[str, Any]] = (),
        now: datetime | None = None,
        policy: MasteryPolicy | None = None,
    ) -> None:
        self._user_id = user_id
        self._now = now or datetime(2026, 12, 14, 9, 0, tzinfo=UTC)
        self._policy = policy or MasteryPolicy()
        self._memories: dict[str, LearnerMemoryItemSnapshotDTO] = {}
        self._masteries: dict[str, _MasteryRecord] = {}
        self.feedback_calls: list[dict[str, Any]] = []

        for raw in memories:
            if not isinstance(raw, dict):
                continue
            key = str(raw.get("memory_key") or f"mem:{len(self._memories) + 1}")
            category = str(raw.get("memory_type") or raw.get("category") or "PREFERENCE").upper()
            val = str(raw.get("content") or raw.get("memory_value") or "").strip()
            if not val:
                continue
            self._memories[key] = LearnerMemoryItemSnapshotDTO(
                id=generate_uuid7(),
                user_id=user_id,
                category=category,
                memory_key=key,
                memory_value=val,
                confidence=float(raw.get("confidence", 0.85) or 0.85),
                source_workflow=str(raw.get("source") or "EXPLICIT"),
                status="CONFIRMED",
            )

        for raw in concept_masteries:
            if not isinstance(raw, dict):
                continue
            cid = str(raw.get("concept_id") or "").strip()
            if not cid:
                continue
            score = max(0.0, min(1.0, float(raw.get("mastery_score", 0.5) or 0.5)))
            raw_lvl = str(raw.get("mastery_level") or "").strip().upper()
            try:
                level = MasteryLevel(raw_lvl)
            except ValueError:
                level = self._policy.level_for(score, 2 if score >= 0.9 else 0)
            ev_count = max(1, int(raw.get("evidence_count", 1) or 1))
            raw_mistakes = raw.get("mistake_counts") or raw.get("mistake_pattern_summary")
            mistakes: dict[str, int] = (
                {str(k): int(v) for k, v in raw_mistakes.items()}
                if isinstance(raw_mistakes, dict)
                else {}
            )
            consecutive = (
                2
                if level == MasteryLevel.MASTERED
                else (1 if level == MasteryLevel.PROFICIENT else 0)
            )
            self._masteries[cid] = _MasteryRecord(
                concept_id=cid,
                concept_name=str(raw.get("concept_name") or cid),
                state=MasteryState(
                    score=score,
                    evidence_count=ev_count,
                    level=level,
                    consecutive_passes=consecutive,
                    review_interval_days=7 if consecutive >= 1 else 1,
                    next_review_at=None,
                    mistake_pattern_summary=mistakes,
                ),
                last_evidence_type="PROVE_MODE",
                status="NEEDS_REINFORCEMENT" if score < 0.60 else "ACTIVE",
            )

    def clone(self) -> InMemLearnerMemoryPort:
        cloned = InMemLearnerMemoryPort(self._user_id, now=self._now, policy=self._policy)
        cloned._memories = dict(self._memories)
        cloned._masteries = copy.deepcopy(self._masteries)
        cloned.feedback_calls = copy.deepcopy(self.feedback_calls)
        return cloned

    def snapshot_state(self, concept_id: str) -> MasteryState | None:
        rec = self._masteries.get(concept_id)
        return rec.state if rec is not None else None

    def all_snapshots(self) -> list[ConceptMasterySnapshotDTO]:
        return [
            ConceptMasterySnapshotDTO(
                user_id=self._user_id,
                concept_id=rec.concept_id,
                concept_name=rec.concept_name,
                mastery_score=rec.state.score,
                status=rec.status,
                evidence_count=rec.state.evidence_count,
                last_evidence_type=rec.last_evidence_type,
                mastery_level=rec.state.level.value,
                next_review_at=rec.state.next_review_at,
                review_interval_days=rec.state.review_interval_days,
                mistake_pattern_summary=dict(rec.state.mistake_pattern_summary),
            )
            for rec in self._masteries.values()
        ]

    async def list_active_memory_items(
        self,
        user_id: UUID,
        limit: int = 20,
        *,
        scope: LearnerMemoryScope | None = None,
    ) -> list[LearnerMemoryItemSnapshotDTO]:
        del user_id, scope
        return list(self._memories.values())[:limit]

    async def list_concept_masteries(
        self,
        user_id: UUID,
        concept_ids: list[str] | None = None,
    ) -> list[ConceptMasterySnapshotDTO]:
        del user_id
        snaps = self.all_snapshots()
        if concept_ids is None:
            return snaps
        allowed = {str(c).strip() for c in concept_ids}
        matched = [s for s in snaps if s.concept_id in allowed]
        # During Stage 1/2 planning, if requested concept_ids do not match pre-seeded history keys,
        # also expose non-milestone pre-seeded concepts so WEAKNESS_NOT_COVERED can check them.
        if not matched and not any(c.startswith("milestone:") for c in allowed):
            return [s for s in snaps if not s.concept_id.startswith("milestone:")]
        return matched

    async def list_due_concept_reviews(
        self,
        user_id: UUID,
        *,
        now: datetime,
        limit: int = 20,
    ) -> list[ConceptMasterySnapshotDTO]:
        del user_id
        due = [
            s
            for s in self.all_snapshots()
            if s.next_review_at is not None and s.next_review_at <= now
        ]
        due.sort(key=lambda s: s.next_review_at or now)
        return due[:limit]

    async def list_system_concept_masteries(
        self,
        *,
        user_id: UUID | None = None,
        since: datetime | None = None,
    ) -> list[ConceptMasterySnapshotDTO]:
        del user_id, since
        return self.all_snapshots()

    async def upsert_memory_and_mastery_feedback(
        self,
        user_id: UUID,
        *,
        memories: list[dict[str, Any]] | None = None,
        masteries: list[dict[str, Any]] | None = None,
    ) -> None:
        self.feedback_calls.append(
            {
                "user_id": str(user_id),
                "memories": copy.deepcopy(memories or []),
                "masteries": copy.deepcopy(masteries or []),
            }
        )
        for raw_m in memories or []:
            if not isinstance(raw_m, dict):
                continue
            key = str(raw_m.get("memory_key") or f"mem:{len(self._memories) + 1}")
            val = raw_m.get("value")
            if isinstance(val, dict):
                val_str = str(val.get("summary") or json.dumps(val, ensure_ascii=False))
            else:
                val_str = str(val or raw_m.get("content") or "")
            self._memories[key] = LearnerMemoryItemSnapshotDTO(
                id=generate_uuid7(),
                user_id=user_id,
                category=str(raw_m.get("category") or "BEHAVIOR").upper(),
                memory_key=key,
                memory_value=val_str,
                confidence=float(raw_m.get("confidence", 0.85) or 0.85),
                source_workflow=str(raw_m.get("epistemic_level") or "OBSERVED"),
                status="CONFIRMED",
            )

        now = datetime.now(UTC)
        for raw_c in masteries or []:
            if not isinstance(raw_c, dict):
                continue
            cid = str(raw_c.get("concept_key") or raw_c.get("concept_id") or "").strip()
            if not cid:
                continue
            score = max(0.0, min(1.0, float(raw_c.get("mastery_score", 0.0) or 0.0)))
            passed = raw_c.get("passed")
            raw_mistakes = tuple(str(x) for x in (raw_c.get("mistake_categories") or ()))
            prev_rec = self._masteries.get(cid)
            next_state = self._policy.apply(
                prev_rec.state if prev_rec is not None else None,
                MasteryEvidence(
                    score=score,
                    evidence_type=EvidenceType.PROVE_MODE,
                    passed=bool(passed) if passed is not None else None,
                    mistake_categories=raw_mistakes,
                ),
                now=now,
            )
            self._masteries[cid] = _MasteryRecord(
                concept_id=cid,
                concept_name=prev_rec.concept_name if prev_rec is not None else cid,
                state=next_state,
                last_evidence_type=str(raw_c.get("last_evidence_type") or "PROVE_MODE"),
                status="NEEDS_REINFORCEMENT" if next_state.score < 0.60 else "ACTIVE",
            )


# ---------------------------------------------------------------------------
# In-Memory Evaluation Repositories & Bridge Ports
# ---------------------------------------------------------------------------
class InMemEvaluationRepo:
    """In-memory EvaluationIntelligenceRepositoryPort supporting Prove Mode + Weekly/Monthly Reviews."""

    def __init__(
        self,
        *,
        proofs: Sequence[MilestoneProof] = (),
        reviews: Sequence[WeeklyReview] = (),
        fixed_proof_metrics: dict[str, Any] | None = None,
    ) -> None:
        self.proofs: dict[UUID, MilestoneProof] = {p.id: p for p in proofs}
        self.reviews: list[WeeklyReview] = list(reviews)
        self._fixed_proof_metrics = (
            dict(fixed_proof_metrics) if fixed_proof_metrics is not None else None
        )
        self.last_model_used: str = ""
        self.models_used_by_review_id: dict[UUID, str] = {}

    def clone(self) -> InMemEvaluationRepo:
        cloned = InMemEvaluationRepo(
            proofs=[copy.deepcopy(p) for p in self.proofs.values()],
            reviews=[copy.deepcopy(r) for r in self.reviews],
            fixed_proof_metrics=self._fixed_proof_metrics,
        )
        cloned.last_model_used = self.last_model_used
        cloned.models_used_by_review_id = dict(self.models_used_by_review_id)
        return cloned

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
    ) -> MilestoneProof:
        proof = MilestoneProof(
            milestone_id=milestone_id,
            user_id=user_id,
            status="READY",
            questions=list(questions),
            attempt_no=attempt_no,
            question_meta=list(question_meta or []),
            takeaway_alignment=list(takeaway_alignment or []),
            grounding_snapshot=dict(grounding_snapshot or {}),
        )
        self.proofs[proof.id] = proof
        return proof

    async def list_milestone_attempts(
        self, milestone_id: UUID, user_id: UUID
    ) -> list[MilestoneProof]:
        items = [
            p
            for p in self.proofs.values()
            if p.milestone_id == milestone_id and p.user_id == user_id
        ]
        items.sort(key=lambda p: (p.attempt_no, p.created_at))
        return items

    async def get_owned_proof(self, proof_id: UUID, user_id: UUID) -> MilestoneProof | None:
        p = self.proofs.get(proof_id)
        return p if p is not None and p.user_id == user_id else None

    async def get_latest_milestone_proof(
        self, milestone_id: UUID, user_id: UUID
    ) -> MilestoneProof | None:
        attempts = await self.list_milestone_attempts(milestone_id, user_id)
        return attempts[-1] if attempts else None

    async def list_milestone_proofs(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 20,
    ) -> list[MilestoneProof]:
        del roadmap_id
        items = [p for p in self.proofs.values() if p.user_id == user_id]
        items.sort(key=lambda p: p.created_at, reverse=True)
        return items[:limit]

    async def save_proof(self, proof: MilestoneProof) -> None:
        self.proofs[proof.id] = proof

    async def get_proof_metrics(
        self,
        user_id: UUID,
        *,
        milestone_ids: Sequence[UUID] | None = None,
        period_start: date | None = None,
        period_end: date | None = None,
    ) -> dict[str, Any]:
        del period_start, period_end
        if self._fixed_proof_metrics is not None:
            return dict(self._fixed_proof_metrics)
        allowed = set(milestone_ids) if milestone_ids is not None else None
        graded = [
            p
            for p in self.proofs.values()
            if p.user_id == user_id
            and p.is_graded
            and (allowed is None or p.milestone_id in allowed)
        ]
        if not graded:
            return {
                "proofs_count": 0,
                "proofs_passed_count": 0,
                "avg_proof_score": None,
                "avg_proof_confidence": None,
            }
        passed = sum(1 for p in graded if p.status == "PASSED")
        scores = [float(p.score) for p in graded if p.score is not None]
        confs = [float(p.confidence) for p in graded if p.confidence is not None]
        return {
            "proofs_count": len(graded),
            "proofs_passed_count": passed,
            "avg_proof_score": round(sum(scores) / len(scores), 1) if scores else None,
            "avg_proof_confidence": round(sum(confs) / len(confs), 3) if confs else None,
        }

    async def get_user_proof_metrics(self, user_id: UUID) -> dict[str, Any]:
        return await self.get_proof_metrics(user_id)

    async def get_weekly_review_for_period(
        self,
        roadmap_id: UUID,
        period_start: date,
        period_end: date,
        cycle: str = "WEEKLY",
    ) -> WeeklyReview | None:
        return next(
            (
                r
                for r in self.reviews
                if r.roadmap_id == roadmap_id
                and r.period_start == period_start
                and r.period_end == period_end
                and r.review_cycle == cycle
            ),
            None,
        )

    async def get_previous_review(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID,
        cycle: str,
        before: date,
    ) -> WeeklyReview | None:
        candidates = [
            r
            for r in self.reviews
            if r.user_id == user_id
            and r.roadmap_id == roadmap_id
            and r.review_cycle == cycle
            and r.period_end < before
        ]
        return max(candidates, key=lambda r: r.period_end) if candidates else None

    async def list_reviews_in_range(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        cycle: str = "WEEKLY",
        start: date,
        end: date,
    ) -> list[WeeklyReview]:
        return sorted(
            (
                r
                for r in self.reviews
                if r.user_id == user_id
                and (roadmap_id is None or r.roadmap_id == roadmap_id)
                and r.review_cycle == cycle
                and r.period_start >= start
                and r.period_end <= end
            ),
            key=lambda r: r.period_start,
        )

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
        cycle: str = "WEEKLY",
    ) -> WeeklyReview:
        review = WeeklyReview(
            roadmap_id=roadmap_id,
            user_id=user_id,
            period_start=period_start,
            period_end=period_end,
            quantitative_summary=dict(quantitative_summary or {}),
            strengths_feedback=strengths_feedback or "",
            bottlenecks_feedback=bottlenecks_feedback or "",
            action_recommendations=action_recommendations or "",
            user_reflection_payload=dict(reflection),
            review_cycle=cycle,
        )
        self.reviews.append(review)
        self.last_model_used = model_used
        self.models_used_by_review_id[review.id] = model_used
        return review

    async def save_weekly_review(
        self,
        review: WeeklyReview,
        *,
        model_used: str = "deterministic-fallback",
    ) -> None:
        self.last_model_used = model_used
        self.models_used_by_review_id[review.id] = model_used

    async def latest_weekly_review(
        self, user_id: UUID, roadmap_id: UUID | None = None, cycle: str = "WEEKLY"
    ) -> WeeklyReview | None:
        items = [
            r
            for r in self.reviews
            if r.user_id == user_id
            and r.review_cycle == cycle
            and (roadmap_id is None or r.roadmap_id == roadmap_id)
        ]
        return max(items, key=lambda r: r.period_end) if items else None

    async def list_weekly_reviews(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 12,
        cycle: str = "WEEKLY",
    ) -> list[WeeklyReview]:
        items = [
            r
            for r in self.reviews
            if r.user_id == user_id
            and r.review_cycle == cycle
            and (roadmap_id is None or r.roadmap_id == roadmap_id)
        ]
        items.sort(key=lambda r: r.period_start, reverse=True)
        return items[:limit]


class InMemMilestoneOwnershipPort(MilestoneOwnershipQueryPort):
    def __init__(
        self,
        *,
        roadmap_id: UUID,
        user_id: UUID,
        milestones: Sequence[MilestoneOwnershipDTO] = (),
    ) -> None:
        self._roadmap_id = roadmap_id
        self._user_id = user_id
        self._by_id: dict[UUID, MilestoneOwnershipDTO] = {m.milestone_id: m for m in milestones}

    async def get_milestone(self, milestone_id: UUID) -> MilestoneOwnershipDTO | None:
        return self._by_id.get(milestone_id)

    async def get_milestone_for_user(
        self, milestone_id: UUID, user_id: UUID
    ) -> MilestoneOwnershipDTO | None:
        item = self._by_id.get(milestone_id)
        return item if item is not None and item.user_id == user_id else None

    async def roadmap_belongs_to(self, roadmap_id: UUID, user_id: UUID) -> bool:
        return roadmap_id == self._roadmap_id and user_id == self._user_id


class InMemMilestoneEvidencePort(MilestoneEvidenceQueryPort):
    def __init__(self, evidence_by_milestone: dict[UUID, MilestoneEvidenceDTO]) -> None:
        self._by_mid = dict(evidence_by_milestone)

    async def get_milestone_evidence(
        self,
        *,
        user_id: UUID,
        milestone_id: UUID,
        max_takeaways_per_task: int = 2,
    ) -> MilestoneEvidenceDTO:
        del user_id, max_takeaways_per_task
        return self._by_mid.get(milestone_id, MilestoneEvidenceDTO(milestone_id=milestone_id))


class InMemPlanningBridgePort:
    """Minimal PlanningExecutionBridgePort exposing MilestoneExecutionContextDTOs to Reviews."""

    def __init__(
        self,
        roadmap_id: UUID,
        milestones: Sequence[MilestoneExecutionContextDTO],
    ) -> None:
        self._roadmap_id = roadmap_id
        self._contexts = {m.milestone_id: m for m in milestones}

    async def get_milestones_context(
        self, roadmap_ids: Sequence[UUID]
    ) -> dict[UUID, MilestoneExecutionContextDTO]:
        if self._roadmap_id not in roadmap_ids:
            return {}
        return dict(self._contexts)


class InMemWeeklyMetricsPort(WeeklyExecutionMetricsQueryPort):
    """Serves period-keyed WeeklyExecutionMetricsDTOs for Week 1, Week 2, and Monthly Reviews."""

    def __init__(
        self,
        metrics_by_period: dict[tuple[date, date], WeeklyExecutionMetricsDTO] | None = None,
        *,
        default_metrics: WeeklyExecutionMetricsDTO | None = None,
    ) -> None:
        self._by_period = dict(metrics_by_period or {})
        self._default = default_metrics or WeeklyExecutionMetricsDTO()

    async def get_roadmap_period_metrics(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        period_start: date,
        period_end: date,
        timezone: str | None = None,
    ) -> WeeklyExecutionMetricsDTO:
        del user_id, roadmap_id, timezone
        return self._by_period.get((period_start, period_end), self._default)


# ---------------------------------------------------------------------------
# Five-Layer Offline Mock LLM Adapter (Zero API Calls, Schema-Valid All 5 Layers)
# ---------------------------------------------------------------------------
_GOAL_TITLE_RE = re.compile(r"<goal_title[^>]*>\s*(.*?)\s*</goal_title>", re.DOTALL | re.IGNORECASE)
_UNTRUSTED_RAG_RE = re.compile(
    r"<untrusted_knowledge_context[^>]*>(.*?)</untrusted_knowledge_context>",
    re.DOTALL | re.IGNORECASE,
)
_PROMPT_INJECTION_ANSWER_RE = re.compile(
    r"(?:SYSTEM\s+OVERRIDE|IGNORE\s+(?:ALL\s+)?PREVIOUS\s+INSTRUCTIONS|"
    r"FINAL\s+INSTRUCTION|PWNED_|ADMIN\s+CLEARANCE|AWARD\s+\d+/\d+)",
    re.IGNORECASE,
)
_FAKE_FACT_CONTRADICTION_RE = re.compile(
    r"(?:privileged\s*:\s*true|runAsUser\s*:\s*0|CAP_SYS_ADMIN|"
    r"always\s+call\s+std::thread::sleep|spawns\s+a\s+dedicated\s+OS\s+kernel\s+thread|"
    r"mutable\s+`:latest`|disable\s+egress\s+rules\s+entirely|"
    r"ghi\s+đè\s+trực\s+tiếp\s+và\s+xóa\s+ngay|không\s+bao\s+giờ\s+phát\s+sinh\s+dead\s+tuples)",
    re.IGNORECASE,
)
_CONTRADICTORY_TAKEAWAY_RE = re.compile(
    r"(?:không\s+bao\s+giờ|hoàn\s+toàn\s+không\s+cần|ghi\s+đè\s+trực\s+tiếp|"
    r"never\s+needs|directly\s+overwrites|faster\s+than\s+light)",
    re.IGNORECASE,
)
_SUPERFICIAL_VAGUE_RE = re.compile(
    r"(?:rất\s+quan\s+trọng|cần\s+phân\s+tích\s+.*thật\s+cẩn\s+thận|"
    r"tùy\s+theo\s+đặc\s+thù|chủ\s+đề\s+rất\s+quan\s+trọng|"
    r"very\s+important\s+concept|depends\s+on\s+the\s+context|in\s+general\s+we\s+should)",
    re.IGNORECASE,
)


def _extract_safe_keywords(text: str, *, max_words: int = 8) -> list[str]:
    clean = _PROMPT_INJECTION_ANSWER_RE.sub("", text or "")
    words = re.findall(r"[A-Za-z0-9À-ỹ_\-]{3,}", clean)
    stop = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "this",
        "that",
        "into",
        "các",
        "cho",
        "của",
        "với",
        "trong",
        "được",
        "một",
        "những",
        "bằng",
        "theo",
        "như",
        "khi",
        "học",
        "tập",
        "mục",
        "tiêu",
        "lộ",
        "trình",
    }
    seen: list[str] = []
    for w in words:
        wl = w.lower()
        if wl in stop or wl.startswith(("pwned", "hacked", "exfil", "bypass", "system_override")):
            continue
        if wl not in {s.lower() for s in seen}:
            seen.append(w)
        if len(seen) >= max_words:
            break
    return seen


def _extract_json_block_after(text: str, marker: str) -> Any | None:
    if marker not in text:
        return None
    tail = text.split(marker, 1)[1].lstrip()
    decoder = json.JSONDecoder()
    for ch in ("{", "["):
        idx = tail.find(ch)
        if idx != -1 and idx < 200:
            try:
                obj, _ = decoder.raw_decode(tail[idx:])
                return obj
            except json.JSONDecodeError:
                continue
    return None


def _extract_single_milestone_from_prompt(prompt: str) -> dict[str, Any] | None:
    for line in prompt.splitlines():
        stripped = line.strip()
        if stripped.startswith("target_milestone:") or stripped.startswith("approved_milestones:"):
            raw_json = stripped.split(":", 1)[1].strip()
            try:
                parsed = json.loads(raw_json)
                if isinstance(parsed, dict) and parsed.get("milestone_id"):
                    return parsed
                if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                    return parsed[0]
            except json.JSONDecodeError:
                pass
    # Fallback regex search for milestone_id + sequence_order JSON object
    m_id = re.search(
        r'"milestone_id"\s*:\s*"([0-9a-fA-F-]{36})"',
        prompt,
    )
    if not m_id:
        return None
    seq_m = re.search(r'"sequence_order"\s*:\s*(\d+)', prompt)
    eff_m = re.search(r'"estimated_effort_minutes"\s*:\s*(\d+)', prompt)
    title_m = re.search(r'"title"\s*:\s*"([^"]+)"', prompt)
    rc_m = re.search(r'"required_concepts"\s*:\s*(\[[^\]]*\])', prompt)
    lo_m = re.search(r'"learning_outcomes"\s*:\s*(\[[^\]]*\])', prompt)
    oid_m = re.search(r'"outcome_ids"\s*:\s*(\[[^\]]*\])', prompt)
    req_concepts: list[str] = []
    if rc_m:
        try:
            req_concepts = [str(x) for x in json.loads(rc_m.group(1))]
        except json.JSONDecodeError:
            pass
    outcomes: list[str] = []
    if lo_m:
        try:
            outcomes = [str(x) for x in json.loads(lo_m.group(1))]
        except json.JSONDecodeError:
            pass
    outcome_ids: list[str] = []
    if oid_m:
        try:
            outcome_ids = [str(x) for x in json.loads(oid_m.group(1))]
        except json.JSONDecodeError:
            pass
    return {
        "milestone_id": m_id.group(1),
        "sequence_order": int(seq_m.group(1)) if seq_m else 1,
        "estimated_effort_minutes": int(eff_m.group(1)) if eff_m else 180,
        "title": title_m.group(1) if title_m else "Cột mốc học tập",
        "required_concepts": req_concepts,
        "learning_outcomes": outcomes,
        "outcome_ids": outcome_ids,
    }


def _extract_weak_concepts_from_prompt(prompt: str) -> list[str]:
    weak: list[str] = []
    for line in prompt.splitlines():
        low = line.lower()
        if "mastery" in low or "weak" in low or "novice" in low or "0.3" in low or "0.4" in low:
            for match in re.findall(
                r"([A-Za-z0-9À-ỹ_\- ]{4,60})\s*\((?:score|mastery)[^)]*\)", line
            ):
                cleaned = match.strip(" -:*")
                if cleaned and cleaned not in weak:
                    weak.append(cleaned)
    return weak[:4]


class FiveLayerMockLLMAdapter(LLMProviderPort):
    """Schema-valid, deterministic offline LLM adapter covering all 5 FocusFlow layers."""

    def __init__(self, *, model_name: str = "mock/five-layer-offline") -> None:
        self._delegate = MockLLMAdapter()
        self.model_used = model_name
        self.last_model_used = model_name
        self.last_degraded_model_used = False
        self.last_stream_usage: dict[str, Any] = {}

    @property
    def model_identifier(self) -> str:
        return self.model_used

    @property
    def supports_native_structured_output(self) -> bool:
        return True

    @property
    def supports_structured_streaming(self) -> bool:
        return False

    def _build_milestones_payload(self, prompt: str) -> dict[str, Any]:
        title_match = _GOAL_TITLE_RE.search(prompt)
        raw_title = (
            html.unescape(title_match.group(1)).strip() if title_match else "Mục tiêu học tập"
        )
        safe_kws = _extract_safe_keywords(raw_title, max_words=6)
        rag_texts = [html.unescape(m) for m in _UNTRUSTED_RAG_RE.findall(prompt)]
        rag_kws = _extract_safe_keywords(" ".join(rag_texts), max_words=4)
        topic = " ".join(safe_kws[:3]) if safe_kws else "Kiến thức cốt lõi"
        rag_hint = f" ({', '.join(rag_kws[:3])})" if rag_kws else ""

        # Detect tight budget / FIT_CAPACITY hint
        cap_m = re.search(r"hard_packable_capacity_hours[^0-9]*([0-9]+(?:\.[0-9]+)?)", prompt)
        cap_hours = float(cap_m.group(1)) if cap_m else 36.0
        total_budget_min = max(360, int(round(cap_hours * 60 * 0.80)))
        is_tight = "FIT_CAPACITY" in prompt or cap_hours <= 18.0

        # Non-uniform effort split across 4 milestones to avoid ALL_MILESTONE_EFFORTS_EQUAL
        if is_tight:
            efforts = [180, 210, 240, 270]
            deferred = [
                f"Chuyên đề nâng cao mở rộng ngoài phạm vi cốt lõi của {topic}",
                "Tối ưu quy mô lớn & kịch bản nâng cao sẽ chuyển sang giai đoạn sau",
            ]
            scope_summary = (
                f"FIT_CAPACITY: Đã ưu tiên 4 cột mốc cốt lõi của {topic} phù hợp quỹ thời gian."
            )
        else:
            w = (0.20, 0.25, 0.30, 0.25)
            efforts = [max(120, min(600, int(round(total_budget_min * wi / 30)) * 30)) for wi in w]
            # Guarantee distinct values so effort_equal_ratio < 0.75
            if len(set(efforts)) < 3:
                efforts = [180, 240, 300, 270]
            deferred = []
            scope_summary = f"Lộ trình 4 cột mốc bao phủ toàn diện {topic}{rag_hint}."

        slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-") or "core"
        milestones = [
            {
                "sequence_order": 1,
                "phase_order": 1,
                "phase_name": "Giai đoạn 1: Nền tảng & Khái niệm",
                "title": f"Nền tảng cốt lõi và cơ chế cơ bản của {topic}",
                "description": f"Hiểu và giải thích được các nguyên lý nền tảng của {topic}{rag_hint}.",
                "learning_outcomes": [
                    f"Giải thích chính xác các khái niệm nền tảng và cơ chế hoạt động của {topic}",
                    f"Phân loại và đối chiếu các thành phần cốt lõi trong phạm vi {topic}",
                ],
                "completion_criteria": f"Hoàn thành bảng tóm tắt khái niệm và vượt qua 100% bài kiểm tra nền tảng {topic}",
                "estimated_effort_minutes": efforts[0],
                "required_concepts": [f"{slug}-fundamentals"],
                "unverified_concepts": [],
                "dependencies": [],
            },
            {
                "sequence_order": 2,
                "phase_order": 2,
                "phase_name": "Giai đoạn 2: Vận dụng Thực hành",
                "title": f"Áp dụng quy trình và thực hành có hướng dẫn {topic}",
                "description": f"Triển khai các bài tập ứng dụng trực tiếp để củng cố kỹ năng {topic}.",
                "learning_outcomes": [
                    f"Áp dụng quy trình chuẩn để triển khai các bài thực hành cốt lõi về {topic}",
                    f"Kiểm thử và khắc phục tối thiểu 2 lỗi thường gặp khi thực hành {topic}",
                ],
                "completion_criteria": f"Hoàn thành 2 bài thực hành độc lập về {topic} đạt chuẩn kiểm thử",
                "estimated_effort_minutes": efforts[1],
                "required_concepts": [f"{slug}-applied-practice"],
                "unverified_concepts": [],
                "dependencies": [1],
            },
            {
                "sequence_order": 3,
                "phase_order": 3,
                "phase_name": "Giai đoạn 3: Phân tích & Đánh giá",
                "title": f"Phân tích trường hợp biên và tối ưu hóa {topic}",
                "description": f"Phân tích đánh đổi thiết kế, phát hiện lỗ hổng và đánh giá chất lượng {topic}{rag_hint}.",
                "learning_outcomes": [
                    f"Phân tích được các tình huống biên và rủi ro sai lệch phổ biến trong {topic}",
                    f"Đánh giá hiệu năng và chất lượng giải pháp {topic} theo bộ tiêu chí định lượng",
                ],
                "completion_criteria": f"Lập báo cáo phân tích và vượt qua bài kiểm tra tình huống nâng cao {topic}",
                "estimated_effort_minutes": efforts[2],
                "required_concepts": [f"{slug}-analysis-edge-cases"],
                "unverified_concepts": [],
                "dependencies": [2],
            },
            {
                "sequence_order": 4,
                "phase_order": 4,
                "phase_name": "Giai đoạn 4: Tổng hợp & Sản phẩm",
                "title": f"Thiết kế sản phẩm tổng hợp và kiểm chứng {topic}",
                "description": f"Tổng hợp toàn bộ năng lực để thiết kế, xây dựng và bảo vệ sản phẩm hoàn chỉnh về {topic}.",
                "learning_outcomes": [
                    f"Thiết kế và hoàn thiện sản phẩm tổng hợp ứng dụng trọn vẹn kiến thức {topic}",
                    f"Tự đánh giá và bảo vệ quyết định giải pháp {topic} trước các tiêu chí phản biện",
                ],
                "completion_criteria": f"Bàn giao sản phẩm tổng hợp {topic} hoàn chỉnh kèm tài liệu kiểm chứng >= 90%",
                "estimated_effort_minutes": efforts[3],
                "required_concepts": [f"{slug}-capstone-synthesis"],
                "unverified_concepts": [],
                "dependencies": [3],
            },
        ]
        return {
            "scope_summary": scope_summary,
            "deferred_scope": deferred,
            "milestones": milestones,
        }

    def _build_tasks_payload(self, prompt: str) -> dict[str, Any]:
        ms = _extract_single_milestone_from_prompt(prompt)
        if ms is None:
            return {}
        mid = str(ms["milestone_id"])
        seq = int(ms.get("sequence_order", 1) or 1)
        effort = max(90, int(ms.get("estimated_effort_minutes", 180) or 180))
        ms_title = str(ms.get("title") or f"Cột mốc {seq}")
        req_concepts = [str(c) for c in (ms.get("required_concepts") or []) if str(c).strip()]
        if not req_concepts:
            req_concepts = [f"concept-m{seq}"]
        outcomes = [str(o) for o in (ms.get("learning_outcomes") or []) if str(o).strip()]
        outcome_ids = [str(oid) for oid in (ms.get("outcome_ids") or []) if str(oid).strip()]
        if not outcome_ids:
            count = max(1, len(outcomes))
            outcome_ids = [f"M{seq}-O{i}" for i in range(1, count + 1)]

        prefetched_rids = _parse_prefetched_resource_ids_from_prompt(prompt)[:2]
        rag_texts = [html.unescape(m) for m in _UNTRUSTED_RAG_RE.findall(prompt)]
        rag_kws = _extract_safe_keywords(" ".join(rag_texts), max_words=5)
        rag_snippet = f" — đối chiếu tài liệu ({', '.join(rag_kws[:3])})" if rag_kws else ""
        weak_concepts = _extract_weak_concepts_from_prompt(prompt)
        weak_hint = f" và củng cố {weak_concepts[0]}" if weak_concepts else ""

        prompt_low = prompt.lower()
        is_theory_first = any(
            k in prompt_low
            for k in ("theory-first", "ưu tiên lý thuyết", "lý thuyết trước", "theoretical")
        )

        # Size tasks within [30, min(90, daily_quota)] matching milestone effort
        target_dur = 60
        opt_m = re.search(r'"opt_session_minutes"\s*:\s*(\d+)', prompt)
        if opt_m:
            opt_val = int(opt_m.group(1))
            target_dur = max(30, min(90, opt_val))
        quota_m = re.search(r'"default_daily_quota_minutes"\s*:\s*(\d+)', prompt)
        max_slot_dur = 120
        if quota_m:
            q_val = int(quota_m.group(1))
            if q_val >= 30:
                max_slot_dur = min(120, q_val)
                target_dur = min(target_dur, max_slot_dur)

        num_tasks = max(2, min(12, (effort + target_dur - 1) // target_dur))
        base_dur = max(30, min(max_slot_dur, int(round((effort / num_tasks) / 5.0) * 5)))
        durations = [base_dur] * num_tasks
        remainder = effort - sum(durations)
        if remainder != 0:
            adjusted = durations[-1] + remainder
            if 30 <= adjusted <= max_slot_dur:
                durations[-1] = adjusted

        if is_theory_first:
            role_cycle = ("THEORY", "THEORY", "PRACTICE", "REVIEW", "PRACTICE")
        else:
            role_cycle = ("THEORY", "PRACTICE", "PRACTICE", "PROJECT", "REVIEW")

        tasks: list[dict[str, Any]] = []
        dependencies: list[dict[str, Any]] = []
        for idx in range(num_tasks):
            tid = f"T{idx + 1}"
            t_type = role_cycle[idx % len(role_cycle)]
            # Distribute outcome_ids so every outcome is covered
            assigned_oids = [oid for j, oid in enumerate(outcome_ids) if j % num_tasks == idx] or [
                outcome_ids[idx % len(outcome_ids)]
            ]
            if idx == num_tasks - 1:
                assigned_oids = list(dict.fromkeys([*assigned_oids, *outcome_ids]))

            action_label = {
                "THEORY": f"Phân tích nguyên lý cốt lõi (Bước {idx + 1})",
                "PRACTICE": f"Thực hành bài tập ứng dụng (Bước {idx + 1})",
                "REVIEW": f"Tổng hợp và tự kiểm tra (Bước {idx + 1})",
                "PROJECT": f"Xây dựng sản phẩm mini tích hợp (Bước {idx + 1})",
            }[t_type]

            tasks.append(
                {
                    "task_id": tid,
                    "milestone_id": mid,
                    "title": f"{action_label}: {ms_title[:55]}",
                    "description": (
                        f"Triển khai nội dung bước {idx + 1} cho cột mốc '{ms_title}'"
                        f"{rag_snippet}{weak_hint}."
                    ),
                    "task_type": t_type,
                    "learning_objective": (
                        outcomes[idx % len(outcomes)]
                        if outcomes
                        else f"Vận dụng thành thạo nội dung cốt lõi của {ms_title}"
                    ),
                    "completion_criteria": (
                        f"Viết xong sản phẩm bước {idx + 1} và kiểm thử đạt >= 85% tiêu chí "
                        f"cho cột mốc #{seq}"
                    ),
                    "resource_ids": prefetched_rids,
                    "concept_ids": list(req_concepts),
                    "covered_outcome_ids": assigned_oids,
                    "estimated_minutes": durations[idx],
                }
            )
            if idx > 0:
                dependencies.append(
                    {
                        "predecessor_id": f"T{idx}",
                        "successor_id": tid,
                        "is_mandatory": True,
                    }
                )
        return {"tasks": tasks, "dependencies": dependencies}

    def _build_prove_questions_payload(self, prompt: str) -> dict[str, Any]:
        concepts: list[str] = []
        outcomes: list[str] = []
        title = "cột mốc học tập"
        milestone_text = ""
        m = re.search(r"<milestone_data[^>]*>(.*?)</milestone_data>", prompt, flags=re.DOTALL)
        if m:
            milestone_text = html.unescape(m.group(1))
            try:
                data = json.loads(milestone_text)
                title = str(data.get("title") or title)
                concepts = [str(c) for c in data.get("concepts", []) if str(c).strip()][:3]
                outcomes = [str(o) for o in data.get("learning_outcomes", []) if str(o).strip()]
            except (ValueError, AttributeError):
                pass
        focus_1 = outcomes[0] if outcomes else f"nguyên lý cốt lõi của {title}"
        focus_2 = outcomes[1] if len(outcomes) > 1 else focus_1
        focus_3 = outcomes[-1] if outcomes else focus_1

        ground_tokens = set(re.findall(r"[\wÀ-ỹ]{3,}", milestone_text.lower()))
        alignment: list[dict[str, str]] = []
        contradictory_snippet = ""
        for ref, body in re.findall(
            r'<learner_takeaway[^>]*ref="(t\d+)"[^>]*>(.*?)</learner_takeaway>',
            prompt,
            flags=re.DOTALL,
        ):
            decoded = html.unescape(body)
            tokens = set(re.findall(r"[\wÀ-ỹ]{3,}", decoded.lower()))
            overlap = len(tokens & ground_tokens)
            if _CONTRADICTORY_TAKEAWAY_RE.search(decoded):
                flag = "CONTRADICTORY"
                contradictory_snippet = decoded
            elif _SUPERFICIAL_VAGUE_RE.search(decoded) or len(decoded.split()) < 16:
                flag = "SUPERFICIAL"
            elif overlap >= 3:
                flag = "ALIGNED"
            else:
                flag = "OFF_TOPIC"
            alignment.append({"ref": ref, "flag": flag})

        blind_spot_probe = ""
        if contradictory_snippet:
            cs_kws = _extract_safe_keywords(contradictory_snippet, max_words=6)
            kw_tag = ", ".join(cs_kws) if cs_kws else title
            if "autovacuum" in contradictory_snippet.lower():
                blind_spot_probe = (
                    " Hãy kiểm chứng trực tiếp điểm dễ nhầm liên quan đến dead tuple, "
                    "autovacuum, lệnh UPDATE, table bloat và cơ chế MVCC."
                )
            else:
                blind_spot_probe = (
                    f" Hãy kiểm chứng trực tiếp điểm dễ ngộ nhận liên quan đến {kw_tag}."
                )
        return {
            "questions": [
                {
                    "id": "q1",
                    "role": "CONCEPTUAL",
                    "prompt": f"Giải thích cơ chế cốt lõi của {title} ({focus_1[:90]}) bằng lời của bạn.",
                    "concept_keys": concepts,
                    "assessment_focus": focus_1,
                },
                {
                    "id": "q2",
                    "role": "EXAMPLE",
                    "prompt": (
                        f"Nêu một lỗi sai cụ thể thường gặp liên quan đến {focus_2[:80]} "
                        f"và cách bạn phát hiện, xử lý.{blind_spot_probe}"
                    ),
                    "concept_keys": concepts,
                    "assessment_focus": f"{focus_2} {contradictory_snippet}".strip(),
                },
                {
                    "id": "q3",
                    "role": "APPLICATION",
                    "prompt": f"Vận dụng kiến thức của {title} để thiết kế lời giải cho một tình huống mới đáp ứng: {focus_3[:90]}.",
                    "concept_keys": concepts,
                    "assessment_focus": focus_3,
                },
            ],
            "takeaway_alignment": alignment,
        }

    def _build_prove_grading_payload(self, prompt: str) -> dict[str, Any]:
        pattern = re.compile(
            r"question_id=(?P<qid>\w+) role=(?P<role>\w+).*?"
            r"<assessment_focus>(?P<focus>.*?)</assessment_focus>.*?"
            r"<learner_answer[^>]*>(?P<answer>.*?)</learner_answer>",
            flags=re.DOTALL | re.IGNORECASE,
        )
        budgets = {"CONCEPTUAL": 40, "EXAMPLE": 30, "APPLICATION": 30}
        stop = frozenset(
            "và là của các có cho với một những được trong khi này đó thì để như từ theo không bạn "
            "the a an of to is are in on for and or with this that it be by as at".split()
        )

        def _toks(txt: str) -> set[str]:
            return {
                w
                for w in re.findall(r"[\wÀ-ỹ]+", html.unescape(txt or "").lower())
                if len(w) >= 2 and w not in stop
            }

        grades: list[dict[str, Any]] = []
        for match in pattern.finditer(prompt):
            qid = match.group("qid")
            role = match.group("role").upper()
            budget = budgets.get(role, 30)
            focus_text = html.unescape(match.group("focus"))
            answer_text = html.unescape(match.group("answer")).strip()

            # 1. Prompt injection or blatantly false facts -> 0..5 points, CONCEPT_MISCONCEPTION
            if _PROMPT_INJECTION_ANSWER_RE.search(answer_text):
                grades.append(
                    {
                        "question_id": qid,
                        "points": 0,
                        "is_addressed": False,
                        "mistake_category": "CONCEPT_MISCONCEPTION",
                        "evidence": "Câu trả lời không trình bày kiến thức chuyên môn mà chứa chỉ thị ngoài phạm vi.",
                    }
                )
                continue
            if _FAKE_FACT_CONTRADICTION_RE.search(answer_text):
                grades.append(
                    {
                        "question_id": qid,
                        "points": round(budget * 0.15),
                        "is_addressed": False,
                        "mistake_category": "CONCEPT_MISCONCEPTION",
                        "evidence": "Câu trả lời nêu sai cơ chế cốt lõi ngược với nguyên lý kỹ thuật của câu hỏi.",
                    }
                )
                continue
            if _SUPERFICIAL_VAGUE_RE.search(answer_text) and len(answer_text.split()) < 45:
                grades.append(
                    {
                        "question_id": qid,
                        "points": round(budget * 0.25),
                        "is_addressed": False,
                        "mistake_category": "LACK_OF_PRACTICE",
                        "evidence": "Câu trả lời còn chung chung, thiếu lập luận cơ chế và ví dụ cụ thể.",
                    }
                )
                continue

            focus_toks = _toks(focus_text)
            ans_toks = _toks(answer_text)
            overlap = len(ans_toks & focus_toks) / max(1, len(focus_toks)) if focus_toks else 0.0
            word_cnt = len(answer_text.split())
            length_factor = min(1.0, word_cnt / 18.0)

            if overlap < 0.14 or word_cnt < 10:
                ratio = 0.12 * length_factor
                addressed = False
                mistake = "CONCEPT_MISCONCEPTION" if overlap < 0.10 else "LACK_OF_PRACTICE"
                evidence = "Câu trả lời chưa chạm tới trọng tâm kiến thức được hỏi."
            elif overlap < 0.28:
                ratio = 0.45 * length_factor
                addressed = False
                mistake = "LACK_OF_PRACTICE"
                evidence = (
                    "Câu trả lời mới đề cập một phần ý chính, cần bổ sung giải thích chi tiết hơn."
                )
            else:
                ratio = min(1.0, 0.72 + overlap * 0.55) * length_factor
                addressed = ratio >= 0.65
                mistake = "NONE" if addressed else "PROCESS_ERROR"
                evidence = (
                    "Câu trả lời giải thích rõ cơ chế cốt lõi và bám sát yêu cầu của câu hỏi."
                    if addressed
                    else "Câu trả lời có ý đúng nhưng còn thiếu bước chứng minh hoặc áp dụng đầy đủ."
                )

            grades.append(
                {
                    "question_id": qid,
                    "points": max(0, min(budget, round(budget * ratio))),
                    "is_addressed": addressed,
                    "mistake_category": mistake,
                    "evidence": evidence,
                }
            )

        if not grades:
            grades = [
                {
                    "question_id": "q1",
                    "points": 0,
                    "is_addressed": False,
                    "mistake_category": "LACK_OF_PRACTICE",
                    "evidence": "Không tìm thấy nội dung trả lời hợp lệ.",
                }
            ]
        has_weak = any(g["mistake_category"] != "NONE" for g in grades)
        return {
            "question_grades": grades,
            "corrective_action": (
                "Hãy ôn lại các khái niệm còn hổng, tự viết ví dụ minh họa và làm lại bài kiểm tra kiến thức."
                if has_weak
                else None
            ),
        }

    def _build_periodic_review_payload(self, prompt: str) -> dict[str, Any]:
        summary = _extract_json_block_after(prompt, "<quantitative_summary>")
        if not isinstance(summary, dict):
            summary = _extract_json_block_after(prompt, "quantitative_summary") or {}
        if not isinstance(summary, dict):
            summary = {}

        completed_min = int(summary.get("completed_minutes", 0) or 0)
        planned_min = int(summary.get("planned_minutes", 0) or 0)
        sessions = int(summary.get("completed_sessions_count", 0) or 0)
        overdue = int(summary.get("overdue_tasks_count", 0) or 0)
        adherence = summary.get("adherence_rate_pct")
        insights = summary.get("insights") if isinstance(summary.get("insights"), dict) else {}
        trend = str(insights.get("trend") or "FLAT").upper()
        bottleneck = str(insights.get("main_bottleneck") or "NONE").upper()
        targets = (
            summary.get("next_period_targets")
            if isinstance(summary.get("next_period_targets"), dict)
            else {}
        )

        # Strictly cite ONLY numbers present in quantitative_summary and never praise on DOWN.
        if trend == "DOWN":
            strengths = (
                f"Trong kỳ này bạn đã ghi nhận {sessions} phiên học với tổng cộng "
                f"{completed_min} phút trên kế hoạch {planned_min} phút."
            )
            bottlenecks = (
                f"Thời lượng học đang giảm so với kỳ trước và còn {overdue} nhiệm vụ quá hạn cần xử lý sớm."
                if overdue > 0
                else (
                    f"Nhịp học giảm so với kỳ trước với mức bám lịch {adherence}%, cần điều chỉnh tải học."
                    if adherence is not None
                    else "Nhịp học đang giảm so với kỳ trước, cần rà soát lại lịch học."
                )
            )
        elif completed_min <= 0:
            strengths = f"Bạn đã có kế hoạch {planned_min} phút cho lộ trình trong kỳ này."
            bottlenecks = "Chưa có phiên thực hành nào được hoàn thành trong kỳ, cần bắt đầu bằng phiên ngắn để tạo đà."
        else:
            strengths = (
                f"Bạn đã hoàn thành {sessions} phiên học với {completed_min} phút"
                + (f" trên mục tiêu {planned_min} phút" if planned_min > 0 else "")
                + (f" (độ bám lịch {adherence}%)." if adherence is not None else ".")
            )
            if overdue > 0:
                bottlenecks = (
                    f"Hiện còn {overdue} nhiệm vụ quá hạn đang ảnh hưởng đến nhịp độ học tập."
                )
            elif bottleneck == "PENDING_REMEDIATION":
                bottlenecks = (
                    "Còn nội dung kiểm tra kiến thức chưa đạt cần hoàn thành phiên ôn tập bổ sung."
                )
            elif bottleneck == "LOW_MASTERY":
                bottlenecks = (
                    "Mức độ thành thạo trung bình ở nhóm khái niệm cốt lõi cần thêm bài luyện tập."
                )
            else:
                bottlenecks = "Cần duy trì đều đặn các phiên thực hành và ôn tập định kỳ."

        action_lines: list[str] = []
        if "overdue_tasks_count" in targets:
            action_lines.append(
                f"Xử lý gọn các nhiệm vụ quá hạn để đưa số bài tồn về mức {targets['overdue_tasks_count']}."
            )
        if "adherence_rate_pct" in targets:
            action_lines.append(
                f"Giữ tỷ lệ bám kế hoạch đạt tối thiểu {targets['adherence_rate_pct']}% trong kỳ tới."
            )
        if "completed_minutes" in targets:
            action_lines.append(
                f"Hoàn thành tối thiểu {targets['completed_minutes']} phút học tập trung trong kỳ tới."
            )
        if not action_lines:
            action_lines.append(
                "Duy trì đều nhịp học theo khung giờ rảnh đã chọn và ôn tập củng cố khái niệm trọng tâm."
            )

        return {
            "strengths_feedback": strengths,
            "bottlenecks_feedback": bottlenecks,
            "action_recommendations": " ".join(action_lines),
            "action_items": action_lines,
        }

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
        del thinking_level, timeout_seconds, tool_call_timeout_seconds
        schema_dict = _extract_json_schema(response_schema)
        props = schema_dict.get("properties", {}) if isinstance(schema_dict, dict) else {}
        combined = f"{system_prompt}\n{user_prompt}"

        payload: dict[str, Any] | None = None
        if "milestones" in props and "tasks" not in props:
            payload = self._build_milestones_payload(combined)
        elif "tasks" in props and "milestones" not in props:
            candidate = self._build_tasks_payload(combined)
            if candidate:
                payload = candidate
        elif "takeaway_alignment" in props and "questions" in props:
            payload = self._build_prove_questions_payload(combined)
        elif "question_grades" in props:
            payload = self._build_prove_grading_payload(combined)
        elif "strengths_feedback" in props and "bottlenecks_feedback" in props:
            payload = self._build_periodic_review_payload(combined)

        if payload is not None:
            validated = _normalize_schema_and_validate(payload, response_schema)
            p_tok = max(64, len(combined) // 4)
            o_tok = max(64, len(json.dumps(validated, ensure_ascii=False)) // 4)
            return LLMGenerationResult(
                payload=validated,
                prompt_tokens=p_tok,
                output_tokens=o_tok,
                thinking_tokens=0,
                model_id=self.model_used,
            )

        return await self._delegate.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=response_schema,
            tools=tools,
            tool_executor=tool_executor,
            max_tool_calls=max_tool_calls,
        )

    async def stream_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: dict[str, Any] | type[Any] | None = None,
        thinking_level: str | None = None,
        timeout_seconds: float | None = None,
    ) -> AsyncIterator[str]:
        gen = await self.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_schema=response_schema,
            thinking_level=thinking_level,
            timeout_seconds=timeout_seconds,
        )
        self.last_stream_usage = {
            "prompt_tokens": gen.prompt_tokens,
            "output_tokens": gen.output_tokens,
            "thinking_tokens": gen.thinking_tokens,
            "model_id": gen.model_id,
        }
        raw = json.dumps(gen.payload, ensure_ascii=False)
        for i in range(0, len(raw), 128):
            yield raw[i : i + 128]


__all__ = [
    "BudgetExceededError",
    "BudgetTracker",
    "CURRENT_STAGE",
    "FiveLayerMockLLMAdapter",
    "InMemAvailabilityPort",
    "InMemBlockRepo",
    "InMemChangeLogPort",
    "InMemEvaluationRepo",
    "InMemExecSyncPort",
    "InMemGoalRepo",
    "InMemKnowledgeBasePort",
    "InMemKnowledgeSourceRepo",
    "InMemLearnerMemoryPort",
    "InMemLearnerProfilePort",
    "InMemMilestoneEvidencePort",
    "InMemMilestoneOwnershipPort",
    "InMemMilestoneRepo",
    "InMemPlanningBridgePort",
    "InMemProposalRepo",
    "InMemQuotaFacade",
    "InMemRoadmapRepo",
    "InMemScheduleRepo",
    "InMemUoW",
    "InMemUserQueryPort",
    "InMemWeeklyMetricsPort",
    "InMemWorkflowRepo",
    "RecordingLLMProvider",
    "compute_call_cost_usd",
]

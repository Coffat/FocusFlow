"""Golden evaluation of Monthly SRL Review quality (UC-21).

Runs every scenario of ``golden_monthly_review_v1.jsonl`` through the REAL
``GenerateMonthlyReviewUseCase`` with in-memory fakes for persistence/ports and a pluggable LLM
provider:

* offline (CI, default): ``MockLLMAdapter`` — guards the deterministic metrics, faithfulness gate,
  trend anti-hallucination gate, jargon sanitization, and measurable action items;
* live (manual, ``--live``): the configured real provider — measures the advisor prompt end-to-end.

Usage::

    python -m tests.ai_evals.monthly_review_eval            # offline
    python -m tests.ai_evals.monthly_review_eval --live     # real LLM (spends quota)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from src.account.public_api import ConceptMasterySnapshotDTO
from src.evaluation.application.dtos.intelligence import GenerateMonthlyReviewRequestDTO
from src.evaluation.application.use_cases.periodic_review import (
    GenerateMonthlyReviewUseCase,
    extract_allowed_numbers,
)
from src.evaluation.domain.models.intelligence import WeeklyReview
from src.evaluation.domain.services import QuantitativeFaithfulnessValidator
from src.evaluation.domain.services.review_insights import (
    METRIC_COMPARATORS,
    Trend,
    contradicts_trend,
)
from src.execution.public_api import WeeklyExecutionMetricsDTO
from src.planning.public_api import MilestoneExecutionContextDTO
from src.shared_kernel.application.llm_port import LLMProviderPort
from tests.helpers.mock_llm_adapter import MockLLMAdapter

DATASET = Path(__file__).parent / "datasets" / "golden_monthly_review_v1.jsonl"
REQUIRED_CATEGORIES = ("UP", "DOWN", "NO_PRACTICE", "COLD_START", "FAILING_PROOFS")

_FORBIDDEN_JARGON_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("NO_PRACTICE", re.compile(r"(?<![A-Za-z0-9_])NO_PRACTICE(?![A-Za-z0-9_])")),
    ("OVERDUE", re.compile(r"(?<![A-Za-z0-9_])OVERDUE(?![A-Za-z0-9_])")),
    ("LOW_ADHERENCE", re.compile(r"(?<![A-Za-z0-9_])LOW_ADHERENCE(?![A-Za-z0-9_])")),
    ("PENDING_REMEDIATION", re.compile(r"(?<![A-Za-z0-9_])PENDING_REMEDIATION(?![A-Za-z0-9_])")),
    ("LOW_MASTERY", re.compile(r"(?<![A-Za-z0-9_])LOW_MASTERY(?![A-Za-z0-9_])")),
    ("NOVICE", re.compile(r"(?<![A-Za-z0-9_])NOVICE(?![A-Za-z0-9_])")),
    ("DEVELOPING", re.compile(r"(?<![A-Za-z0-9_])DEVELOPING(?![A-Za-z0-9_])")),
    ("PROFICIENT", re.compile(r"(?<![A-Za-z0-9_])PROFICIENT(?![A-Za-z0-9_])")),
    ("MASTERED", re.compile(r"(?<![A-Za-z0-9_])MASTERED(?![A-Za-z0-9_])")),
    ("AUTO_MET", re.compile(r"(?<![A-Za-z0-9_])AUTO_MET(?![A-Za-z0-9_])")),
    ("AUTO_MISSED", re.compile(r"(?<![A-Za-z0-9_])AUTO_MISSED(?![A-Za-z0-9_])")),
    ("NEEDS_REVIEW", re.compile(r"(?<![A-Za-z0-9_])NEEDS_REVIEW(?![A-Za-z0-9_])")),
    ("Prove Mode", re.compile(r"\bProve\s+Mode\b", re.IGNORECASE)),
    ("Domino Shift", re.compile(r"\bDomino\s+Shift\b", re.IGNORECASE)),
    ("UC-20", re.compile(r"\bUC-20\b", re.IGNORECASE)),
    ("UC-21", re.compile(r"\bUC-21\b", re.IGNORECASE)),
    ("SRL", re.compile(r"\b(?:H-)?SRL\b", re.IGNORECASE)),
    ("4-decimal float", re.compile(r"(?<![A-Za-z0-9_.-])\d+\.\d{4}(?![A-Za-z0-9_])")),
)


def load_scenarios() -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in DATASET.read_text().splitlines() if line.strip()]
    ids = [r["scenario_id"] for r in rows]
    if len(ids) != len(set(ids)) or any(r["version"] != 1 for r in rows):
        raise ValueError("Monthly review golden dataset must have unique version-1 scenario ids")
    categories = {r["category"] for r in rows}
    if not set(REQUIRED_CATEGORIES).issubset(categories):
        missing = sorted(set(REQUIRED_CATEGORIES) - categories)
        raise ValueError(f"Monthly review golden dataset missing required categories: {missing}")
    return rows


def find_forbidden_jargon(texts: list[str]) -> list[str]:
    """Return names of any forbidden raw enum, internal jargon, or 4-decimal float tokens found."""
    hits: list[str] = []
    combined = "\n".join(texts)
    for label, pattern in _FORBIDDEN_JARGON_PATTERNS:
        if pattern.search(combined):
            hits.append(label)
    return hits


@dataclass(frozen=True)
class ScenarioResult:
    scenario_id: str
    category: str
    faithful: bool
    direction_accurate: bool
    jargon_free: bool
    action_item_grounded: bool
    jargon_hits: tuple[str, ...] = ()


class _Repo:
    def __init__(self, reviews: list[WeeklyReview], proof_metrics: dict[str, Any]) -> None:
        self.reviews: list[WeeklyReview] = list(reviews)
        self._proof_metrics = dict(proof_metrics)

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

    async def get_proof_metrics(self, user_id: UUID, **kw: Any) -> dict[str, Any]:
        del user_id, kw
        return dict(self._proof_metrics)

    async def get_previous_review(
        self, user_id: UUID, *, roadmap_id: UUID, cycle: str, before: date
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

    async def list_reviews_in_range(self, user_id: UUID, **kw: Any) -> list[WeeklyReview]:
        return sorted(
            (
                r
                for r in self.reviews
                if r.user_id == user_id
                and r.review_cycle == kw["cycle"]
                and r.period_start >= kw["start"]
                and r.period_end <= kw["end"]
            ),
            key=lambda r: r.period_start,
        )

    async def create_weekly_review(self, **kw: Any) -> WeeklyReview:
        review = WeeklyReview(
            roadmap_id=kw["roadmap_id"],
            user_id=kw["user_id"],
            period_start=kw["period_start"],
            period_end=kw["period_end"],
            quantitative_summary={},
            strengths_feedback="",
            bottlenecks_feedback="",
            action_recommendations="",
            user_reflection_payload=kw["reflection"],
            review_cycle=kw.get("cycle", "WEEKLY"),
        )
        self.reviews.append(review)
        return review

    async def save_weekly_review(self, review: WeeklyReview, *, model_used: str = "") -> None:
        del review, model_used


class _Ownership:
    def __init__(self, roadmap_id: UUID, user_id: UUID) -> None:
        self._roadmap_id = roadmap_id
        self._user_id = user_id

    async def roadmap_belongs_to(self, roadmap_id: UUID, user_id: UUID) -> bool:
        return roadmap_id == self._roadmap_id and user_id == self._user_id


class _UoW:
    async def commit(self) -> None:
        return None

    async def close(self) -> None:
        return None


class _ExecutionMetricsPort:
    def __init__(self, metrics: WeeklyExecutionMetricsDTO) -> None:
        self._metrics = metrics

    async def get_roadmap_period_metrics(self, **kw: Any) -> WeeklyExecutionMetricsDTO:
        del kw
        return self._metrics


class _PlanningBridge:
    def __init__(self, roadmap_id: UUID, milestone_id: UUID, concept_keys: tuple[str, ...]) -> None:
        self._roadmap_id = roadmap_id
        self._milestone_id = milestone_id
        self._concept_keys = concept_keys

    async def get_milestones_context(
        self, roadmap_ids: list[UUID]
    ) -> dict[UUID, MilestoneExecutionContextDTO]:
        if self._roadmap_id not in roadmap_ids:
            return {}
        return {
            self._milestone_id: MilestoneExecutionContextDTO(
                milestone_id=self._milestone_id,
                roadmap_id=self._roadmap_id,
                sequence_order=1,
                title="Cột mốc trọng tâm",
                required_concepts=self._concept_keys,
            )
        }


class _MemoryPort:
    def __init__(self, masteries: list[ConceptMasterySnapshotDTO]) -> None:
        self._masteries = masteries

    async def list_concept_masteries(
        self, user_id: UUID, concept_ids: list[str] | None = None
    ) -> list[ConceptMasterySnapshotDTO]:
        del user_id
        if concept_ids is None:
            return list(self._masteries)
        allowed = set(concept_ids)
        return [m for m in self._masteries if m.concept_id in allowed]

    async def upsert_memory_and_mastery_feedback(self, user_id: UUID, **kw: Any) -> None:
        del user_id, kw


async def run_scenario(scenario: dict[str, Any], provider: LLMProviderPort) -> ScenarioResult:
    user_id, roadmap_id, milestone_id = uuid4(), uuid4(), uuid4()
    year, month = int(scenario["year"]), int(scenario["month"])
    month_start = date(year, month, 1)

    weekly_reviews = [
        WeeklyReview(
            roadmap_id=roadmap_id,
            user_id=user_id,
            period_start=month_start + timedelta(days=idx * 7),
            period_end=month_start + timedelta(days=idx * 7 + 6),
            quantitative_summary={"action_followup_rate_pct": rate},
            strengths_feedback="",
            bottlenecks_feedback="",
            action_recommendations="",
            user_reflection_payload={},
            review_cycle="WEEKLY",
        )
        for idx, rate in enumerate(scenario.get("weekly_followup_rates", []))
    ]
    masteries = [
        ConceptMasterySnapshotDTO(
            user_id=user_id,
            concept_id=str(m["concept_id"]),
            concept_name=str(m.get("concept_name", "")),
            mastery_score=float(m["mastery_score"]),
            mastery_level=str(m.get("mastery_level", "DEVELOPING")),
            status="ACTIVE",
            evidence_count=2,
        )
        for m in scenario.get("masteries", [])
    ]
    concept_keys = tuple(m.concept_id for m in masteries)
    exec_raw = dict(scenario["execution_metrics"])
    exec_dto = WeeklyExecutionMetricsDTO(
        completed_minutes=int(exec_raw.get("completed_minutes", 0)),
        planned_minutes=int(exec_raw.get("planned_minutes", 0)),
        completed_sessions_count=int(exec_raw.get("completed_sessions_count", 0)),
        completed_tasks_count=int(exec_raw.get("completed_tasks_count", 0)),
        planned_tasks_count=int(exec_raw.get("planned_tasks_count", 0)),
        overdue_tasks_count=int(exec_raw.get("overdue_tasks_count", 0)),
        backlog_overdue_tasks_count=int(exec_raw.get("backlog_overdue_tasks_count", 0)),
        revision_tasks_completed_count=int(exec_raw.get("revision_tasks_completed_count", 0)),
        adherence_rate_pct=exec_raw.get("adherence_rate_pct"),
        task_type_breakdown=dict(exec_raw.get("task_type_breakdown", {})),
        previous_week_completed_minutes=exec_raw.get("previous_week_completed_minutes"),
        week_over_week_delta_pct=exec_raw.get("week_over_week_delta_pct"),
    )

    repo = _Repo(weekly_reviews, scenario.get("proof_metrics", {}))
    use_case = GenerateMonthlyReviewUseCase(
        repo,  # type: ignore[arg-type]
        _Ownership(roadmap_id, user_id),  # type: ignore[arg-type]
        _UoW(),  # type: ignore[arg-type]
        learner_memory_port=_MemoryPort(masteries),  # type: ignore[arg-type]
        execution_metrics_port=_ExecutionMetricsPort(exec_dto),  # type: ignore[arg-type]
        llm_provider=provider,
        planning_bridge=_PlanningBridge(roadmap_id, milestone_id, concept_keys),  # type: ignore[arg-type]
    )
    res = await use_case.execute(
        user_id,
        GenerateMonthlyReviewRequestDTO(
            roadmap_id=roadmap_id,
            year=year,
            month=month,
            reflection=dict(scenario.get("reflection", {})),
        ),
    )

    summary = res.quantitative_summary
    allowed_numbers = extract_allowed_numbers(summary)
    sections = (
        res.strengths_feedback,
        res.bottlenecks_feedback,
        res.action_recommendations,
    )
    faithful = (
        QuantitativeFaithfulnessValidator.compute_raw_faithfulness(sections, allowed_numbers) == 1.0
    )

    insights = summary.get("insights", {})
    expected_trend = Trend(scenario["expected_trend"])
    direction_accurate = (
        insights.get("trend") == expected_trend.value
        and insights.get("main_bottleneck") == scenario["expected_bottleneck"]
        and summary.get("weekly_followup_rate_pct")
        == scenario.get("expected_weekly_followup_rate_pct")
        and not contradicts_trend(res.strengths_feedback, expected_trend)
        and not contradicts_trend(res.bottlenecks_feedback, expected_trend)
    )

    user_texts = [
        res.strengths_feedback,
        res.bottlenecks_feedback,
        res.action_recommendations,
        *(str(item.get("text") or "") for item in res.action_items),
    ]
    jargon_hits = tuple(find_forbidden_jargon(user_texts))
    jargon_free = len(jargon_hits) == 0

    if bool(scenario["expected_sufficient_data"]):
        action_item_grounded = (
            bool(res.action_items)
            and any(
                item.get("metric_key") in METRIC_COMPARATORS
                and item.get("target_value") is not None
                and bool(str(item.get("text") or "").strip())
                for item in res.action_items
            )
            and all(
                QuantitativeFaithfulnessValidator.compute_raw_faithfulness(
                    (str(item.get("text") or ""),), allowed_numbers
                )
                == 1.0
                for item in res.action_items
            )
        )
    else:
        action_item_grounded = (
            summary.get("has_sufficient_data") is False
            and res.action_items == []
            and "chưa có đủ dữ liệu" in res.strengths_feedback.lower()
        )

    return ScenarioResult(
        scenario_id=str(scenario["scenario_id"]),
        category=str(scenario["category"]),
        faithful=faithful,
        direction_accurate=direction_accurate,
        jargon_free=jargon_free,
        action_item_grounded=action_item_grounded,
        jargon_hits=jargon_hits,
    )


def summarize(results: list[ScenarioResult]) -> dict[str, Any]:
    total = max(1, len(results))
    failed = [
        asdict(r)
        for r in results
        if not (r.faithful and r.direction_accurate and r.jargon_free and r.action_item_grounded)
    ]
    return {
        "dataset": DATASET.name,
        "scenarios": len(results),
        "faithfulness_rate": round(sum(r.faithful for r in results) / total, 4),
        "direction_accuracy": round(sum(r.direction_accurate for r in results) / total, 4),
        "jargon_free_rate": round(sum(r.jargon_free for r in results) / total, 4),
        "action_item_grounding_rate": round(
            sum(r.action_item_grounded for r in results) / total, 4
        ),
        "failed_scenarios": failed,
    }


async def evaluate(provider: LLMProviderPort) -> dict[str, Any]:
    results = [await run_scenario(s, provider) for s in load_scenarios()]
    return summarize(results)


def _build_provider(live: bool) -> LLMProviderPort:
    if not live:
        return MockLLMAdapter()
    from src.shared_kernel.infrastructure.external_ai.litellm_adapter import LiteLLMAdapter

    return LiteLLMAdapter()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use the configured real LLM provider")
    args = parser.parse_args()
    report = asyncio.run(evaluate(_build_provider(args.live)))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

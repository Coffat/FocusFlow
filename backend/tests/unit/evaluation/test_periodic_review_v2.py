"""Weekly v2 / Monthly review: closed SRL loop and outcome guards (UC-21)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import date
from typing import Any
from uuid import UUID, uuid4

import pytest

from src.evaluation.application.dtos.intelligence import (
    GenerateMonthlyReviewRequestDTO,
    GenerateWeeklyReviewRequestDTO,
)
from src.evaluation.application.use_cases.periodic_review import (
    GenerateMonthlyReviewUseCase,
    GenerateWeeklyReviewUseCase,
)
from src.evaluation.domain.models.intelligence import WeeklyReview
from src.execution.public_api import WeeklyExecutionMetricsDTO
from src.shared_kernel.application.llm_port import LLMGenerationResult


class _Repo:
    def __init__(self) -> None:
        self.reviews: list[WeeklyReview] = []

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
                if r.review_cycle == kw["cycle"]
                and r.period_start >= kw["start"]
                and r.period_end <= kw["end"]
            ),
            key=lambda r: r.period_start,
        )


class _Ownership:
    async def roadmap_belongs_to(self, rid: UUID, uid: UUID) -> bool:
        return True


class _UoW:
    async def commit(self) -> None:
        return None

    async def close(self) -> None:
        return None


class _Metrics:
    def __init__(self, by_start: dict[date, WeeklyExecutionMetricsDTO]) -> None:
        self.by_start = by_start

    async def get_roadmap_period_metrics(self, **kw: Any) -> WeeklyExecutionMetricsDTO:
        return self.by_start[kw["period_start"]]


class _PraisingLLM:
    """Always claims improvement — must be rejected when the measured trend is DOWN."""

    async def generate_structured(self, **kw: Any) -> LLMGenerationResult:
        del kw
        return LLMGenerationResult(
            payload={
                "strengths_feedback": "Tuần này bạn tiến bộ rõ rệt, thời lượng tăng mạnh!",
                "bottlenecks_feedback": "Không có điểm nghẽn đáng kể.",
                "action_recommendations": "Giữ vững phong độ.",
                "action_items": ["Viết takeaway sau mỗi buổi học"],
            },
            prompt_tokens=1,
            output_tokens=1,
            model_id="praise",
        )

    async def stream_structured(self, **kw: Any) -> AsyncIterator[str]:
        del kw
        yield "{}"


W1, W2 = date(2026, 11, 2), date(2026, 11, 9)


def _weekly(metrics: _Metrics, repo: _Repo, llm: Any = None) -> GenerateWeeklyReviewUseCase:
    return GenerateWeeklyReviewUseCase(
        repo,  # type: ignore[arg-type]
        _Ownership(),  # type: ignore[arg-type]
        _UoW(),  # type: ignore[arg-type]
        execution_metrics_port=metrics,  # type: ignore[arg-type]
        llm_provider=llm,
    )


@pytest.mark.asyncio
async def test_week_two_scores_week_one_commitments_and_rejects_contradicting_praise() -> None:
    user_id, roadmap_id = uuid4(), uuid4()
    repo = _Repo()
    metrics = _Metrics(
        {
            W1: WeeklyExecutionMetricsDTO(
                completed_minutes=120,
                planned_minutes=300,
                completed_sessions_count=3,
                planned_tasks_count=5,
                completed_tasks_count=3,
                overdue_tasks_count=2,
                adherence_rate_pct=60.0,
            ),
            W2: WeeklyExecutionMetricsDTO(
                completed_minutes=60,
                planned_minutes=300,
                completed_sessions_count=1,
                planned_tasks_count=5,
                completed_tasks_count=4,
                overdue_tasks_count=0,
                adherence_rate_pct=80.0,
                previous_week_completed_minutes=120,
                week_over_week_delta_pct=-50.0,
            ),
        }
    )
    week1 = await _weekly(metrics, repo).execute(
        user_id,
        GenerateWeeklyReviewRequestDTO(
            roadmap_id=roadmap_id, period_start=W1, period_end=date(2026, 11, 8)
        ),
    )
    assert week1.action_items[0]["metric_key"] == "overdue_tasks_count"
    assert all(i["metric_key"] for i in week1.action_items)  # measurable, no LLM

    week2 = await _weekly(metrics, repo, _PraisingLLM()).execute(
        user_id,
        GenerateWeeklyReviewRequestDTO(
            roadmap_id=roadmap_id,
            period_start=W2,
            period_end=date(2026, 11, 15),
            reflection={"q1": "Tuần này bận thi giữa kỳ nên học ít hơn hẳn."},
        ),
    )
    statuses = {f["metric_key"]: f["status"] for f in week2.action_followup}
    assert statuses["overdue_tasks_count"] == "AUTO_MET"  # 2 -> 0 overdue
    assert statuses["completed_minutes"] == "AUTO_MISSED"  # dropped instead of growing
    assert week2.quantitative_summary["action_followup_rate_pct"] == 50.0
    assert week2.quantitative_summary["insights"]["trend"] == "DOWN"
    assert week2.quantitative_summary["reflection_answers_count"] == 1
    # The model praised an increase while minutes halved -> replaced by the deterministic text.
    assert "tiến bộ" not in week2.strengths_feedback
    assert "Bạn đã hoàn thành 1 phiên học" in week2.strengths_feedback
    # Personalised LLM suggestion is kept, after the measurable commitments.
    assert week2.action_items[-1]["text"] == "Viết takeaway sau mỗi buổi học"


@pytest.mark.asyncio
async def test_monthly_review_aggregates_weekly_follow_through() -> None:
    user_id, roadmap_id = uuid4(), uuid4()
    repo = _Repo()
    for start, rate in ((date(2026, 11, 2), 50.0), (date(2026, 11, 9), 100.0)):
        repo.reviews.append(
            WeeklyReview(
                roadmap_id=roadmap_id,
                user_id=user_id,
                period_start=start,
                period_end=date.fromordinal(start.toordinal() + 6),
                quantitative_summary={"action_followup_rate_pct": rate},
                strengths_feedback="",
                bottlenecks_feedback="",
                action_recommendations="",
                user_reflection_payload={},
            )
        )
    month = GenerateMonthlyReviewRequestDTO(roadmap_id=roadmap_id, year=2026, month=11)
    assert month.period() == (date(2026, 11, 1), date(2026, 11, 30))
    uc = GenerateMonthlyReviewUseCase(
        repo,  # type: ignore[arg-type]
        _Ownership(),  # type: ignore[arg-type]
        _UoW(),  # type: ignore[arg-type]
        execution_metrics_port=_Metrics(  # type: ignore[arg-type]
            {
                date(2026, 11, 1): WeeklyExecutionMetricsDTO(
                    completed_minutes=600, planned_minutes=800
                )
            }
        ),
    )
    res = await uc.execute(user_id, month)
    assert res.review_cycle == "MONTHLY"
    assert res.quantitative_summary["weekly_reviews_count"] == 2
    assert res.quantitative_summary["weekly_followup_rate_pct"] == 75.0
    assert res.period_start == date(2026, 11, 1) and res.period_end == date(2026, 11, 30)
    assert res.action_items  # measurable next-month commitments
    assert repo.reviews[-1].review_cycle == "MONTHLY"

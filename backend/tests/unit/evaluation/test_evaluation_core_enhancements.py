"""Unit tests for Evaluation Core Backend enhancements (Tasks 1-5)."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from src.evaluation.application.dtos.intelligence import (
    GenerateWeeklyReviewRequestDTO,
    MilestoneProofSummaryDTO,
    WeeklyReviewResponseDTO,
)
from src.evaluation.application.use_cases.analytics import (
    GetAnalyticsSummaryUseCase,
    GetEvidenceTimelineUseCase,
    GetWeeklyAnalyticsUseCase,
)
from src.evaluation.application.use_cases.intelligence import (
    EvaluationResourceNotFoundError,
    GenerateWeeklyReviewUseCase,
    GetLatestWeeklyReviewUseCase,
    ListMilestoneProofsUseCase,
    ListWeeklyReviewsUseCase,
    WeeklyReviewWriteScope,
)
from src.evaluation.domain.models.intelligence import MilestoneProof, WeeklyReview
from src.evaluation.presentation.deps import (
    get_analytics_summary_use_case,
    get_current_evaluation_learner_id,
    get_evidence_timeline_use_case,
    get_latest_weekly_review_use_case,
    get_list_milestone_proofs_use_case,
    get_list_weekly_reviews_use_case,
    get_weekly_analytics_use_case,
)
from src.evaluation.presentation.schemas.analytics_schemas import (
    AnalyticsWeeklyResponse,
)
from src.execution.public_api import (
    AnalyticsDailyMetricDTO,
    AnalyticsSummaryQueryDTO,
    AnalyticsWeeklyQueryDTO,
    EvidenceSessionItemDTO,
    EvidenceTimelineDTO,
    ExecutionDashboardQueryPort,
    WeeklyCheckinSummaryDTO,
    WeeklyExecutionMetricsDTO,
)
from src.main import app
from src.planning.public_api import (
    WEEKLY_REVIEW_COMPLETED_EVENT_TYPE,
    MilestoneExecutionContextDTO,
    MilestoneOwnershipDTO,
    MilestoneOwnershipQueryPort,
    PlanningExecutionBridgePort,
    RoadmapExecutionContextDTO,
)
from src.shared_kernel.domain.events import DomainEvent


class _FakeOwnership:
    def __init__(
        self,
        owned_roadmaps: set[tuple[UUID, UUID]],
        milestones: dict[UUID, MilestoneOwnershipDTO] | None = None,
    ) -> None:
        self._owned = owned_roadmaps
        self._milestones = milestones or {}

    async def get_milestone(self, milestone_id: UUID) -> MilestoneOwnershipDTO | None:
        return self._milestones.get(milestone_id)

    async def roadmap_belongs_to(self, roadmap_id: UUID, user_id: UUID) -> bool:
        return (roadmap_id, user_id) in self._owned


class _FakeOutboxRepo:
    def __init__(self, events_log: list[str] | None = None) -> None:
        self.recorded_events: list[DomainEvent] = []
        self._log = events_log if events_log is not None else []

    async def add_events(self, events: Sequence[DomainEvent]) -> None:
        self._log.append("outbox:add_events")
        self.recorded_events.extend(events)

    async def is_event_processed(self, event_id: UUID, consumer_name: str) -> bool:
        del event_id, consumer_name
        return False

    async def mark_event_processed(self, event_id: UUID, consumer_name: str) -> None:
        del event_id, consumer_name


class _FakeEvalRepo:
    def __init__(
        self,
        *,
        reviews: list[WeeklyReview] | None = None,
        proofs: list[MilestoneProof] | None = None,
        events_log: list[str] | None = None,
    ) -> None:
        self.reviews: list[WeeklyReview] = list(reviews or [])
        self.proofs: list[MilestoneProof] = list(proofs or [])
        self._log = events_log if events_log is not None else []
        self.last_list_proofs_args: dict[str, Any] = {}
        self.last_list_reviews_args: dict[str, Any] = {}
        self.last_latest_review_args: dict[str, Any] = {}

    async def create_proof(
        self, *, milestone_id: UUID, user_id: UUID, questions: list[dict[str, Any]]
    ) -> MilestoneProof:
        p = MilestoneProof(
            milestone_id=milestone_id, user_id=user_id, status="READY", questions=questions
        )
        self.proofs.append(p)
        return p

    async def get_owned_proof(self, proof_id: UUID, user_id: UUID) -> MilestoneProof | None:
        return next((p for p in self.proofs if p.id == proof_id and p.user_id == user_id), None)

    async def get_latest_milestone_proof(
        self, milestone_id: UUID, user_id: UUID
    ) -> MilestoneProof | None:
        matches = [
            p for p in self.proofs if p.milestone_id == milestone_id and p.user_id == user_id
        ]
        return matches[0] if matches else None

    async def list_milestone_proofs(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 20,
    ) -> list[MilestoneProof]:
        self.last_list_proofs_args = {
            "user_id": user_id,
            "roadmap_id": roadmap_id,
            "limit": limit,
        }
        return [p for p in self.proofs if p.user_id == user_id][:limit]

    async def save_proof(self, proof: MilestoneProof) -> None:
        del proof

    async def get_user_proof_metrics(self, user_id: UUID) -> dict[str, Any]:
        del user_id
        return {"proofs_count": 1, "avg_proof_score": 80.0, "avg_proof_confidence": 0.8}

    async def get_weekly_review_for_period(
        self, roadmap_id: UUID, period_start: date, period_end: date
    ) -> WeeklyReview | None:
        return next(
            (
                r
                for r in self.reviews
                if r.roadmap_id == roadmap_id
                and r.period_start == period_start
                and r.period_end == period_end
            ),
            None,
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
    ) -> WeeklyReview:
        del model_used
        self._log.append("repo:create_weekly_review")
        rev = WeeklyReview(
            roadmap_id=roadmap_id,
            user_id=user_id,
            period_start=period_start,
            period_end=period_end,
            quantitative_summary=quantitative_summary or {},
            strengths_feedback=strengths_feedback or "",
            bottlenecks_feedback=bottlenecks_feedback or "",
            action_recommendations=action_recommendations or "",
            user_reflection_payload=reflection,
        )
        self.reviews.append(rev)
        return rev

    async def save_weekly_review(
        self, review: WeeklyReview, *, model_used: str = "deterministic-fallback"
    ) -> None:
        del review, model_used
        self._log.append("repo:save_weekly_review")

    async def latest_weekly_review(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        cycle: str = "WEEKLY",
    ) -> WeeklyReview | None:
        self.last_latest_review_args = {"user_id": user_id, "roadmap_id": roadmap_id}
        items = [
            r
            for r in self.reviews
            if r.user_id == user_id
            and r.review_cycle == cycle
            and (roadmap_id is None or r.roadmap_id == roadmap_id)
        ]
        items.sort(key=lambda r: r.generated_at, reverse=True)
        return items[0] if items else None

    async def list_weekly_reviews(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 12,
    ) -> list[WeeklyReview]:
        self.last_list_reviews_args = {
            "user_id": user_id,
            "roadmap_id": roadmap_id,
            "limit": limit,
        }
        items = [
            r
            for r in self.reviews
            if r.user_id == user_id and (roadmap_id is None or r.roadmap_id == roadmap_id)
        ]
        items.sort(key=lambda r: r.generated_at, reverse=True)
        return items[:limit]


class _FakeUoW:
    def __init__(self, events_log: list[str] | None = None) -> None:
        self._log = events_log if events_log is not None else []
        self.committed = False

    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(self, *args: object) -> None:
        del args

    def collect_events_from(self, aggregate: Any) -> None:
        del aggregate

    async def commit(self) -> None:
        self.committed = True
        self._log.append("uow:commit")

    async def rollback(self) -> None:
        self._log.append("uow:rollback")

    async def close(self) -> None:
        self._log.append("uow:close")


# ---------------------------------------------------------------------------
# Task 1: Analytics summary & weekly roadmap_id filter + checkin_summary
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task1_analytics_summary_and_weekly_filter_by_roadmap_and_enforce_idor() -> None:
    user_id = uuid4()
    owned_roadmap = uuid4()
    other_roadmap = uuid4()

    exec_port = AsyncMock(spec=ExecutionDashboardQueryPort)
    exec_port.get_analytics_summary.return_value = AnalyticsSummaryQueryDTO(
        total_focused_hours=12.5,
        weekly_study_hours=4.0,
        task_completion_rate=80.0,
        plan_adherence_rate=85.0,
        weekly_recovered_learning_sessions=2,
        completed_tasks_count=8,
        total_tasks_count=10,
        active_streak_days=5,
        average_focus_score=84.0,
        daily_metrics=(),
    )
    exec_port.get_weekly_analytics.return_value = AnalyticsWeeklyQueryDTO(
        week_start=date(2026, 11, 23),
        week_end=date(2026, 11, 29),
        total_focused_hours=4.0,
        completed_sessions_count=3,
        completed_tasks_count=4,
        total_scheduled_tasks_count=5,
        task_completion_rate=80.0,
        plan_adherence_rate=85.0,
        weekly_recovered_learning_sessions=1,
        daily_breakdown=(
            AnalyticsDailyMetricDTO(
                date=date(2026, 11, 23),
                day_label="T2",
                minutes_studied=60,
                pomodoros_completed=2,
                sessions_count=1,
            ),
        ),
        checkin_summary=WeeklyCheckinSummaryDTO(
            checkin_count=3,
            avg_focus_level=4.33,
            avg_perceived_difficulty=3.0,
            time_sufficiency_counts={"JUST_RIGHT": 2, "TOO_SHORT": 1},
        ),
    )
    ownership = _FakeOwnership({(owned_roadmap, user_id)})

    summary_uc = GetAnalyticsSummaryUseCase(
        execution_dashboard_port=exec_port,
        ownership_port=ownership,
    )
    weekly_uc = GetWeeklyAnalyticsUseCase(
        execution_dashboard_port=exec_port,
        ownership_port=ownership,
    )

    summary = await summary_uc.execute(user_id, roadmap_id=owned_roadmap)
    assert summary.total_focused_hours == 12.5
    assert exec_port.get_analytics_summary.await_args is not None
    assert exec_port.get_analytics_summary.await_args.kwargs["roadmap_id"] == owned_roadmap

    weekly = await weekly_uc.execute(
        user_id,
        week_start=date(2026, 11, 23),
        roadmap_id=owned_roadmap,
    )
    assert weekly.checkin_summary.checkin_count == 3
    assert weekly.checkin_summary.avg_focus_level == 4.33
    assert weekly.checkin_summary.time_sufficiency_counts == {"JUST_RIGHT": 2, "TOO_SHORT": 1}
    assert exec_port.get_weekly_analytics.await_args is not None
    assert exec_port.get_weekly_analytics.await_args.kwargs["roadmap_id"] == owned_roadmap

    with pytest.raises(EvaluationResourceNotFoundError):
        await summary_uc.execute(user_id, roadmap_id=other_roadmap)

    with pytest.raises(EvaluationResourceNotFoundError):
        await weekly_uc.execute(user_id, roadmap_id=other_roadmap)


def test_task1_analytics_routes_return_checkin_summary_and_404_on_idor() -> None:
    user_id = uuid4()
    owned_roadmap = uuid4()
    foreign_roadmap = uuid4()

    exec_port = AsyncMock(spec=ExecutionDashboardQueryPort)
    exec_port.get_analytics_summary.return_value = AnalyticsSummaryQueryDTO(
        total_focused_hours=10.0,
        weekly_study_hours=3.5,
        task_completion_rate=75.0,
        plan_adherence_rate=90.0,
        weekly_recovered_learning_sessions=1,
        completed_tasks_count=3,
        total_tasks_count=4,
        active_streak_days=4,
        average_focus_score=88.0,
        daily_metrics=(),
    )
    exec_port.get_weekly_analytics.return_value = AnalyticsWeeklyQueryDTO(
        week_start=date(2026, 11, 23),
        week_end=date(2026, 11, 29),
        total_focused_hours=3.5,
        completed_sessions_count=2,
        completed_tasks_count=3,
        total_scheduled_tasks_count=4,
        task_completion_rate=75.0,
        plan_adherence_rate=90.0,
        weekly_recovered_learning_sessions=1,
        daily_breakdown=(),
        checkin_summary=WeeklyCheckinSummaryDTO(
            checkin_count=2,
            avg_focus_level=4.5,
            avg_perceived_difficulty=2.5,
            time_sufficiency_counts={"JUST_RIGHT": 2},
        ),
    )
    ownership = _FakeOwnership({(owned_roadmap, user_id)})

    app.dependency_overrides[get_current_evaluation_learner_id] = lambda: user_id
    app.dependency_overrides[get_analytics_summary_use_case] = lambda: GetAnalyticsSummaryUseCase(
        execution_dashboard_port=exec_port, ownership_port=ownership
    )
    app.dependency_overrides[get_weekly_analytics_use_case] = lambda: GetWeeklyAnalyticsUseCase(
        execution_dashboard_port=exec_port, ownership_port=ownership
    )
    try:
        client = TestClient(app)
        resp_sum = client.get(f"/api/v1/analytics/summary?roadmap_id={owned_roadmap}")
        assert resp_sum.status_code == 200
        assert resp_sum.json()["total_focused_hours"] == 10.0

        resp_sum_404 = client.get(f"/api/v1/analytics/summary?roadmap_id={foreign_roadmap}")
        assert resp_sum_404.status_code == 404

        resp_wk = client.get(
            f"/api/v1/analytics/weekly?week_start=2026-11-23&roadmap_id={owned_roadmap}"
        )
        assert resp_wk.status_code == 200
        body = resp_wk.json()
        assert body["checkin_summary"] == {
            "checkin_count": 2,
            "avg_focus_level": 4.5,
            "avg_perceived_difficulty": 2.5,
            "time_sufficiency_counts": {"JUST_RIGHT": 2},
        }

        resp_wk_404 = client.get(f"/api/v1/analytics/weekly?roadmap_id={foreign_roadmap}")
        assert resp_wk_404.status_code == 404
    finally:
        app.dependency_overrides.pop(get_current_evaluation_learner_id, None)
        app.dependency_overrides.pop(get_analytics_summary_use_case, None)
        app.dependency_overrides.pop(get_weekly_analytics_use_case, None)

    # Backward-compatible default on AnalyticsWeeklyResponse when checkin_summary is omitted
    default_resp = AnalyticsWeeklyResponse(
        week_start=date(2026, 11, 23),
        week_end=date(2026, 11, 29),
        total_focused_hours=0.0,
        completed_sessions_count=0,
        completed_tasks_count=0,
        total_scheduled_tasks_count=0,
        task_completion_rate=0.0,
        plan_adherence_rate=0.0,
        weekly_recovered_learning_sessions=0,
    )
    assert default_resp.checkin_summary.checkin_count == 0
    assert default_resp.checkin_summary.time_sufficiency_counts == {}


# ---------------------------------------------------------------------------
# Task 2: GET /api/v1/analytics/evidence-timeline
# ---------------------------------------------------------------------------


def test_task2_evidence_timeline_endpoint_pagination_filter_and_idor() -> None:
    user_id = uuid4()
    roadmap_id = uuid4()
    foreign_roadmap = uuid4()
    session_id = uuid4()

    exec_port = AsyncMock(spec=ExecutionDashboardQueryPort)
    exec_port.get_evidence_timeline.return_value = EvidenceTimelineDTO(
        items=(
            EvidenceSessionItemDTO(
                session_id=session_id,
                roadmap_id=roadmap_id,
                roadmap_title="Python Async Mastery",
                started_at=datetime(2026, 11, 25, 10, 0, tzinfo=UTC),
                ended_at=datetime(2026, 11, 25, 10, 45, tzinfo=UTC),
                planned_minutes=45,
                actual_minutes=45,
                status="COMPLETED",
                session_mode="POMODORO",
                takeaway_content="Hiểu rõ cách event loop schedule coroutine.",
                takeaway_self_confidence=4,
                checkin_time_sufficiency="JUST_RIGHT",
                checkin_perceived_difficulty=3,
                checkin_focus_level=5,
                task_titles=("Đọc tài liệu asyncio", "Viết demo gather"),
            ),
        ),
        total=7,
    )
    ownership = _FakeOwnership({(roadmap_id, user_id)})

    app.dependency_overrides[get_current_evaluation_learner_id] = lambda: user_id
    app.dependency_overrides[get_evidence_timeline_use_case] = lambda: GetEvidenceTimelineUseCase(
        execution_dashboard_port=exec_port, ownership_port=ownership
    )
    try:
        client = TestClient(app)
        resp = client.get(
            f"/api/v1/analytics/evidence-timeline?roadmap_id={roadmap_id}&limit=10&offset=5"
        )
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["total"] == 7
        assert len(payload["items"]) == 1
        item = payload["items"][0]
        assert item["session_id"] == str(session_id)
        assert item["roadmap_title"] == "Python Async Mastery"
        assert item["takeaway_content"] == "Hiểu rõ cách event loop schedule coroutine."
        assert item["checkin_focus_level"] == 5
        assert item["task_titles"] == ["Đọc tài liệu asyncio", "Viết demo gather"]
        assert exec_port.get_evidence_timeline.await_args is not None
        assert exec_port.get_evidence_timeline.await_args.kwargs == {
            "roadmap_id": roadmap_id,
            "limit": 10,
            "offset": 5,
        }

        resp_404 = client.get(f"/api/v1/analytics/evidence-timeline?roadmap_id={foreign_roadmap}")
        assert resp_404.status_code == 404

        resp_bad_limit = client.get("/api/v1/analytics/evidence-timeline?limit=500")
        assert resp_bad_limit.status_code == 422
    finally:
        app.dependency_overrides.pop(get_current_evaluation_learner_id, None)
        app.dependency_overrides.pop(get_evidence_timeline_use_case, None)


# ---------------------------------------------------------------------------
# Task 3: GET /api/v1/evaluation/weekly-reviews + roadmap_id on /latest
# ---------------------------------------------------------------------------


def test_task3_weekly_reviews_history_and_latest_filter() -> None:
    user_id = uuid4()
    roadmap_a = uuid4()
    roadmap_b = uuid4()
    foreign_roadmap = uuid4()

    rev_a_old = WeeklyReview(
        roadmap_id=roadmap_a,
        user_id=user_id,
        period_start=date(2026, 11, 2),
        period_end=date(2026, 11, 8),
        quantitative_summary={"completed_minutes": 120},
        strengths_feedback="Tuần 1 ổn định",
        bottlenecks_feedback="Thiếu bài thực hành",
        action_recommendations="Tăng 1 phiên practice",
        user_reflection_payload={"note": "Ổn"},
        generated_at=datetime(2026, 11, 8, 20, 0, tzinfo=UTC),
    )
    rev_a_new = WeeklyReview(
        roadmap_id=roadmap_a,
        user_id=user_id,
        period_start=date(2026, 11, 9),
        period_end=date(2026, 11, 15),
        quantitative_summary={"completed_minutes": 180},
        strengths_feedback="Tuần 2 tiến bộ rõ",
        bottlenecks_feedback="Còn 1 task quá hạn",
        action_recommendations="Ưu tiên xử lý task quá hạn",
        user_reflection_payload={"note": "Tốt hơn tuần trước"},
        generated_at=datetime(2026, 11, 15, 20, 0, tzinfo=UTC),
    )
    rev_b = WeeklyReview(
        roadmap_id=roadmap_b,
        user_id=user_id,
        period_start=date(2026, 11, 16),
        period_end=date(2026, 11, 22),
        quantitative_summary={"completed_minutes": 90},
        strengths_feedback="Khởi động lộ trình B tốt",
        bottlenecks_feedback="Chưa đều ngày học",
        action_recommendations="Giữ lịch cố định buổi tối",
        user_reflection_payload={"note": "Bận cuối tuần"},
        generated_at=datetime(2026, 11, 22, 20, 0, tzinfo=UTC),
    )

    repo = _FakeEvalRepo(reviews=[rev_a_old, rev_a_new, rev_b])
    ownership = _FakeOwnership({(roadmap_a, user_id), (roadmap_b, user_id)})

    app.dependency_overrides[get_current_evaluation_learner_id] = lambda: user_id
    app.dependency_overrides[get_list_weekly_reviews_use_case] = lambda: ListWeeklyReviewsUseCase(
        repo, ownership=ownership
    )
    app.dependency_overrides[get_latest_weekly_review_use_case] = lambda: (
        GetLatestWeeklyReviewUseCase(repo, ownership=ownership)
    )
    try:
        client = TestClient(app)

        # All history ordered newest first
        resp_all = client.get("/api/v1/evaluation/weekly-reviews?limit=12")
        assert resp_all.status_code == 200
        data_all = resp_all.json()
        assert len(data_all) == 3
        assert [row["id"] for row in data_all] == [
            str(rev_b.id),
            str(rev_a_new.id),
            str(rev_a_old.id),
        ]

        # Filter by roadmap_a
        resp_a = client.get(f"/api/v1/evaluation/weekly-reviews?roadmap_id={roadmap_a}&limit=5")
        assert resp_a.status_code == 200
        data_a = resp_a.json()
        assert len(data_a) == 2
        assert all(row["roadmap_id"] == str(roadmap_a) for row in data_a)
        first = WeeklyReviewResponseDTO.model_validate(data_a[0])
        assert first.quantitative_summary == {"completed_minutes": 180}
        assert first.user_reflection_payload == {"note": "Tốt hơn tuần trước"}
        assert first.strengths_feedback == "Tuần 2 tiến bộ rõ"
        assert first.bottlenecks_feedback == "Còn 1 task quá hạn"
        assert first.action_recommendations == "Ưu tiên xử lý task quá hạn"

        # /latest filtered by roadmap_a returns rev_a_new (not rev_b!)
        resp_latest_a = client.get(
            f"/api/v1/evaluation/weekly-reviews/latest?roadmap_id={roadmap_a}"
        )
        assert resp_latest_a.status_code == 200
        assert resp_latest_a.json()["id"] == str(rev_a_new.id)

        # /latest without filter returns rev_b
        resp_latest_all = client.get("/api/v1/evaluation/weekly-reviews/latest")
        assert resp_latest_all.status_code == 200
        assert resp_latest_all.json()["id"] == str(rev_b.id)

        # IDOR protection -> 404
        assert (
            client.get(
                f"/api/v1/evaluation/weekly-reviews?roadmap_id={foreign_roadmap}"
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/evaluation/weekly-reviews/latest?roadmap_id={foreign_roadmap}"
            ).status_code
            == 404
        )
        assert client.get("/api/v1/evaluation/weekly-reviews?limit=99").status_code == 422
    finally:
        app.dependency_overrides.pop(get_current_evaluation_learner_id, None)
        app.dependency_overrides.pop(get_list_weekly_reviews_use_case, None)
        app.dependency_overrides.pop(get_latest_weekly_review_use_case, None)


# ---------------------------------------------------------------------------
# Task 4: Transactional Outbox event "WeeklyReviewCompleted"
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task4_generate_weekly_review_emits_outbox_event_atomically_before_commit() -> None:
    events_log: list[str] = []
    user_id = uuid4()
    roadmap_id = uuid4()

    read_repo = _FakeEvalRepo(events_log=events_log)
    write_repo = _FakeEvalRepo(events_log=events_log)
    read_uow = _FakeUoW(events_log=events_log)
    write_uow = _FakeUoW(events_log=events_log)
    outbox_repo = _FakeOutboxRepo(events_log=events_log)
    ownership = _FakeOwnership({(roadmap_id, user_id)})

    class _ExecMetrics:
        async def get_roadmap_period_metrics(self, **kwargs: Any) -> WeeklyExecutionMetricsDTO:
            del kwargs
            return WeeklyExecutionMetricsDTO(
                completed_minutes=120,
                planned_minutes=150,
                completed_sessions_count=2,
            )

    @asynccontextmanager
    async def _write_scope_factory() -> Any:
        yield WeeklyReviewWriteScope(
            uow=write_uow,  # type: ignore[arg-type]
            repository=write_repo,
            outbox_repo=outbox_repo,
        )

    uc = GenerateWeeklyReviewUseCase(
        repository=read_repo,
        ownership=ownership,
        uow=read_uow,  # type: ignore[arg-type]
        execution_metrics_port=_ExecMetrics(),
        write_scope_factory=_write_scope_factory,
    )

    res = await uc.execute(
        user_id,
        GenerateWeeklyReviewRequestDTO(
            roadmap_id=roadmap_id,
            period_start=date(2026, 11, 23),
            period_end=date(2026, 11, 29),
            reflection={"note": "Tốt"},
        ),
    )

    assert write_uow.committed is True
    assert len(outbox_repo.recorded_events) == 1
    ev = outbox_repo.recorded_events[0]
    assert ev.event_type == WEEKLY_REVIEW_COMPLETED_EVENT_TYPE == "WeeklyReviewCompleted"
    assert ev.aggregate_id == res.id
    assert ev.to_payload() == {
        "user_id": str(user_id),
        "roadmap_id": str(roadmap_id),
    }
    # Atomic guarantee: written in same transaction strictly before commit
    assert events_log.index("repo:save_weekly_review") < events_log.index("outbox:add_events")
    assert events_log.index("outbox:add_events") < events_log.index("uow:commit")


@pytest.mark.asyncio
async def test_task4_generate_weekly_review_does_not_emit_duplicate_outbox_for_existing_period() -> (
    None
):
    user_id = uuid4()
    roadmap_id = uuid4()
    existing = WeeklyReview(
        roadmap_id=roadmap_id,
        user_id=user_id,
        period_start=date(2026, 11, 23),
        period_end=date(2026, 11, 29),
        quantitative_summary={"completed_minutes": 60},
        strengths_feedback="Đã có sẵn",
        bottlenecks_feedback="Không",
        action_recommendations="Tiếp tục",
        user_reflection_payload={},
    )
    repo = _FakeEvalRepo(reviews=[existing])
    uow = _FakeUoW()
    outbox_repo = _FakeOutboxRepo()
    ownership = _FakeOwnership({(roadmap_id, user_id)})

    uc = GenerateWeeklyReviewUseCase(
        repository=repo,
        ownership=ownership,
        uow=uow,  # type: ignore[arg-type]
        outbox_repo=outbox_repo,
    )
    res = await uc.execute(
        user_id,
        GenerateWeeklyReviewRequestDTO(
            roadmap_id=roadmap_id,
            period_start=date(2026, 11, 23),
            period_end=date(2026, 11, 29),
            reflection={},
        ),
    )
    assert res.id == existing.id
    assert outbox_repo.recorded_events == []


# ---------------------------------------------------------------------------
# Task 5: GET /api/v1/evaluation/proofs (Prove Mode History & Calibration Gap)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task5_list_milestone_proofs_calibration_gap_illusion_and_fallback() -> None:
    user_id = uuid4()
    roadmap_id = uuid4()
    ms_illusion = uuid4()
    ms_passed = uuid4()
    ms_ungraded = uuid4()

    created_t = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
    graded_t = datetime(2026, 11, 20, 9, 20, tzinfo=UTC)

    proof_illusion = MilestoneProof(
        milestone_id=ms_illusion,
        user_id=user_id,
        status="NEEDS_REVIEW",
        questions=[],
        score=45,
        confidence=0.9,
        created_at=created_t,
        submitted_at=graded_t,
    )
    proof_passed = MilestoneProof(
        milestone_id=ms_passed,
        user_id=user_id,
        status="PASSED",
        questions=[],
        score=85,
        confidence=0.8,
        created_at=created_t,
        submitted_at=graded_t,
    )
    proof_ungraded = MilestoneProof(
        milestone_id=ms_ungraded,
        user_id=user_id,
        status="READY",
        questions=[],
        score=None,
        confidence=None,
        created_at=created_t,
        submitted_at=None,
    )

    repo = _FakeEvalRepo(proofs=[proof_illusion, proof_passed, proof_ungraded])
    planning_bridge = AsyncMock(spec=PlanningExecutionBridgePort)
    planning_bridge.get_user_roadmaps_context.return_value = [
        RoadmapExecutionContextDTO(
            roadmap_id=roadmap_id,
            user_id=user_id,
            title="System Design",
            status="ACTIVE",
            target_date=None,
            official_schedule_id=None,
            weekly_reschedule_budget=3,
            weekly_reschedule_used=0,
            budget_week_start=None,
        )
    ]
    planning_bridge.get_milestones_context.return_value = {
        ms_illusion: MilestoneExecutionContextDTO(
            milestone_id=ms_illusion,
            roadmap_id=roadmap_id,
            sequence_order=1,
            title="Distributed Locks",
        ),
        ms_passed: MilestoneExecutionContextDTO(
            milestone_id=ms_passed,
            roadmap_id=roadmap_id,
            sequence_order=2,
            title="Caching Strategies",
        ),
    }
    ownership = _FakeOwnership(
        {(roadmap_id, user_id)},
        milestones={
            ms_ungraded: MilestoneOwnershipDTO(
                milestone_id=ms_ungraded,
                roadmap_id=roadmap_id,
                user_id=user_id,
                title="Message Queues Fallback",
            )
        },
    )

    uc = ListMilestoneProofsUseCase(
        repo,
        planning_bridge=planning_bridge,
        ownership=ownership,
    )
    results = await uc.execute(user_id, roadmap_id=roadmap_id, limit=20)
    assert len(results) == 3

    # 1) Illusion of competence: confidence 0.9 (>= 0.8) & score 45 (< 60) -> gap +45.0
    p1 = results[0]
    assert isinstance(p1, MilestoneProofSummaryDTO)
    assert p1.roadmap_id == roadmap_id
    assert p1.milestone_title == "Distributed Locks"
    assert p1.verified_score == 45
    assert p1.self_confidence_avg == 0.9
    assert p1.calibration_gap == 45.0
    assert p1.is_illusion_of_competence is True
    assert p1.graded_at == graded_t

    # 2) Well-calibrated pass: confidence 0.8 & score 85 -> gap -5.0, not illusion
    p2 = results[1]
    assert p2.milestone_title == "Caching Strategies"
    assert p2.calibration_gap == -5.0
    assert p2.is_illusion_of_competence is False

    # 3) Ungraded proof resolved via ownership fallback -> None scores/gap, graded_at=None
    p3 = results[2]
    assert p3.milestone_title == "Message Queues Fallback"
    assert p3.verified_score is None
    assert p3.self_confidence_avg is None
    assert p3.calibration_gap is None
    assert p3.is_illusion_of_competence is False
    assert p3.graded_at is None


def test_task5_proofs_route_returns_list_and_enforces_idor() -> None:
    user_id = uuid4()
    roadmap_id = uuid4()
    foreign_roadmap = uuid4()
    milestone_id = uuid4()

    proof = MilestoneProof(
        milestone_id=milestone_id,
        user_id=user_id,
        status="PASSED",
        questions=[],
        score=88,
        confidence=0.85,
        created_at=datetime(2026, 11, 21, 10, 0, tzinfo=UTC),
        submitted_at=datetime(2026, 11, 21, 10, 15, tzinfo=UTC),
    )
    repo = _FakeEvalRepo(proofs=[proof])
    ownership: MilestoneOwnershipQueryPort = _FakeOwnership(
        {(roadmap_id, user_id)},
        milestones={
            milestone_id: MilestoneOwnershipDTO(
                milestone_id=milestone_id,
                roadmap_id=roadmap_id,
                user_id=user_id,
                title="Event Loop Internals",
            )
        },
    )

    app.dependency_overrides[get_current_evaluation_learner_id] = lambda: user_id
    app.dependency_overrides[get_list_milestone_proofs_use_case] = lambda: (
        ListMilestoneProofsUseCase(repo, ownership=ownership)
    )
    try:
        client = TestClient(app)
        resp = client.get(f"/api/v1/evaluation/proofs?roadmap_id={roadmap_id}&limit=10")
        assert resp.status_code == 200
        rows = resp.json()
        assert len(rows) == 1
        assert rows[0]["milestone_title"] == "Event Loop Internals"
        assert rows[0]["roadmap_id"] == str(roadmap_id)
        assert rows[0]["verified_score"] == 88
        assert rows[0]["self_confidence_avg"] == 0.85
        assert rows[0]["calibration_gap"] == -3.0
        assert rows[0]["is_illusion_of_competence"] is False
        assert rows[0]["graded_at"] is not None

        resp_404 = client.get(f"/api/v1/evaluation/proofs?roadmap_id={foreign_roadmap}")
        assert resp_404.status_code == 404

        resp_422 = client.get("/api/v1/evaluation/proofs?limit=0")
        assert resp_422.status_code == 422
    finally:
        app.dependency_overrides.pop(get_current_evaluation_learner_id, None)
        app.dependency_overrides.pop(get_list_milestone_proofs_use_case, None)

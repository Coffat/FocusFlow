from datetime import date
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from uuid6 import uuid7

from src.evaluation.application.dtos.dashboard_dtos import DashboardSummaryResponseDTO
from src.evaluation.application.ports.intelligence_repository_port import (
    EvaluationIntelligenceRepositoryPort,
)
from src.evaluation.application.use_cases.dashboard_summary import (
    GetDashboardSummaryUseCase,
)
from src.evaluation.domain.models.intelligence import WeeklyReview
from src.execution.public_api import (
    ExecutionDashboardQueryPort,
    ExecutionDayStudyDTO,
    ExecutionKpiStatsDTO,
    ExecutionTodayTaskDTO,
)
from src.main import app
from src.planning.public_api import (
    PlanningActiveRoadmapDTO,
    PlanningDashboardQueryPort,
    PlanningDashboardScheduleBlockDTO,
)


@pytest.mark.asyncio
async def test_get_dashboard_summary_use_case_returns_valid_data() -> None:
    # Arrange
    user_id = uuid7()
    ielts_id = uuid7()
    go_id = uuid7()

    planning_port = AsyncMock(spec=PlanningDashboardQueryPort)
    planning_port.get_active_roadmaps_for_user.return_value = [
        PlanningActiveRoadmapDTO(
            id=ielts_id,
            code="RD-IELTS-75",
            title="IELTS Academic 7.5 - Target Band Mastery",
            commitment_hours_per_week=12.0,
            deadline="2026-12-20",
            completed_tasks=28,
            total_tasks=40,
            progress_pct=70.0,
            next_task_code="TSK-WRT-02",
            next_task_title="Task 2 Academic Essay: Causes and Solutions",
        ),
        PlanningActiveRoadmapDTO(
            id=go_id,
            code="RD-GO-HEX",
            title="Go Hexagonal Architecture & High-Throughput Microservices",
            commitment_hours_per_week=10.0,
            deadline="2027-01-15",
            completed_tasks=14,
            total_tasks=35,
            progress_pct=40.0,
            next_task_code="TSK-GOLANG-08",
            next_task_title="Implement Domain Events and Outbox Worker in Go",
        ),
    ]
    planning_port.get_monthly_target_hours.return_value = 50.0
    planning_port.get_week_schedule_blocks.return_value = [
        PlanningDashboardScheduleBlockDTO(
            id=uuid7(),
            day_of_week=1,
            day_label="Thứ Hai",
            start_time="08:30",
            end_time="10:00",
            title="IELTS Reading Passage 3 Analysis",
            category="Language",
            status="COMPLETED",
            pomodoro_count=3,
            duration_minutes=90,
            roadmap_code="RD-IELTS-75",
        ),
        PlanningDashboardScheduleBlockDTO(
            id=uuid7(),
            day_of_week=2,
            day_label="Thứ Ba",
            start_time="14:00",
            end_time="15:30",
            title="Go Interfaces & Mocking Patterns",
            category="Engineering",
            status="COMPLETED",
            pomodoro_count=3,
            duration_minutes=90,
            roadmap_code="RD-GO-HEX",
        ),
    ]

    execution_port = AsyncMock(spec=ExecutionDashboardQueryPort)
    execution_port.get_today_queue.return_value = [
        ExecutionTodayTaskDTO(
            id=uuid7(),
            task_code="TSK-WRT-02",
            title="Task 2 Academic Essay: Causes and Solutions",
            roadmap_title="IELTS Academic 7.5 - Target Band Mastery",
            scheduled_time="08:30 - 10:00",
            pomodoro_estimate=3,
            duration_minutes=90,
            status="READY",
        ),
        ExecutionTodayTaskDTO(
            id=uuid7(),
            task_code="TSK-GOLANG-08",
            title="Implement Domain Events and Outbox Worker in Go",
            roadmap_title="Go Hexagonal Architecture & High-Throughput Microservices",
            scheduled_time="14:00 - 15:30",
            pomodoro_estimate=3,
            duration_minutes=90,
            status="SCHEDULED",
        ),
    ]
    execution_port.get_7day_study_distribution.return_value = [
        ExecutionDayStudyDTO(
            day_date=date.today(), day_label="Mon", study_hours=2.5, is_today=False
        ),
        ExecutionDayStudyDTO(
            day_date=date.today(), day_label="Tue", study_hours=3.0, is_today=False
        ),
        ExecutionDayStudyDTO(
            day_date=date.today(), day_label="Wed", study_hours=3.5, is_today=True
        ),
        ExecutionDayStudyDTO(
            day_date=date.today(), day_label="Thu", study_hours=2.0, is_today=False
        ),
        ExecutionDayStudyDTO(
            day_date=date.today(), day_label="Fri", study_hours=3.0, is_today=False
        ),
        ExecutionDayStudyDTO(
            day_date=date.today(), day_label="Sat", study_hours=4.5, is_today=False
        ),
        ExecutionDayStudyDTO(
            day_date=date.today(), day_label="Sun", study_hours=4.0, is_today=False
        ),
    ]
    execution_port.get_execution_kpis.return_value = ExecutionKpiStatsDTO(
        monthly_study_seconds=153000,  # 42.5 hours
        deep_work_seconds=129600,  # 36.0 hours
        completed_pomodoro_count=85,
        streak_days=12,
        personal_best_streak=18,
        streak_history_last_7_days=[True] * 7,
        adherence_rate_pct=91.2,
        adherence_delta_pct=4.5,
        overdue_tasks_count=0,
    )

    intelligence_repo = AsyncMock(spec=EvaluationIntelligenceRepositoryPort)
    intelligence_repo.latest_weekly_review.return_value = WeeklyReview(
        roadmap_id=ielts_id,
        user_id=user_id,
        period_start=date.today(),
        period_end=date.today(),
        quantitative_summary={"efficiency_growth_pct": 14.8, "peak_hours": "08:30 - 10:30"},
        strengths_feedback="Khả năng tập trung đạt đỉnh trong khung 08:30 - 10:30 sáng.",
        bottlenecks_feedback="",
        action_recommendations="",
        user_reflection_payload={},
    )

    use_case = GetDashboardSummaryUseCase(
        planning_port=planning_port,
        execution_port=execution_port,
        intelligence_repo=intelligence_repo,
    )

    # Act
    summary = await use_case.execute(user_id)

    # Assert
    assert isinstance(summary, DashboardSummaryResponseDTO)

    # KPIs check
    assert summary.kpi.monthly_hours == 42.5
    assert summary.kpi.target_hours == 50.0
    assert summary.kpi.monthly_progress_pct == 85.0
    assert summary.kpi.streak_days == 12
    assert summary.kpi.personal_best_streak == 18
    assert summary.kpi.adherence_rate_pct == 91.2
    assert len(summary.kpi.streak_history_last_7_days) == 7

    # Study distribution check
    assert len(summary.study_distribution) == 7
    days = [d.day_label for d in summary.study_distribution]
    assert days == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    assert any(d.is_today for d in summary.study_distribution)

    # Active roadmaps check
    assert len(summary.active_roadmaps) == 2
    codes = [r.code for r in summary.active_roadmaps]
    assert "RD-IELTS-75" in codes
    assert "RD-GO-HEX" in codes
    ielts = next(r for r in summary.active_roadmaps if r.code == "RD-IELTS-75")
    assert "IELTS Academic 7.5" in ielts.title
    assert ielts.progress_pct == 70.0
    assert ielts.completed_tasks == 28

    # Today queue check
    assert len(summary.today_queue) == 2
    assert any(q.status == "READY" for q in summary.today_queue)

    # AI Insight & Adaptation status check
    assert "FocusFlow AI" in summary.ai_insight.model_version
    assert summary.ai_insight.efficiency_growth_pct == 14.8
    assert summary.adaptation_status.is_balanced is True
    assert summary.adaptation_status.domino_shift_ready is False

    # Visual schedule blocks check
    assert len(summary.schedule_blocks) == 2
    assert all(b.pomodoro_count > 0 for b in summary.schedule_blocks)
    assert all(b.duration_minutes > 0 for b in summary.schedule_blocks)


def test_dashboard_summary_endpoint_unauthorized() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/evaluation/dashboard-summary")
    assert response.status_code == 401
    assert response.json()["detail"] == "Vui lòng đăng nhập để tiếp tục."


@pytest.mark.asyncio
async def test_dashboard_summary_populates_weekly_and_monthly_reviews_and_real_insight() -> None:
    from datetime import UTC, datetime

    from src.planning.public_api import PlanningExecutionBridgePort, RoadmapExecutionContextDTO

    user_id = uuid7()
    active_rm_id = uuid7()
    completed_rm_id = uuid7()

    planning_port = AsyncMock(spec=PlanningDashboardQueryPort)
    planning_port.get_active_roadmaps_for_user.return_value = [
        PlanningActiveRoadmapDTO(
            id=active_rm_id,
            code="RD-PY-01",
            title="Python Distributed Systems",
            commitment_hours_per_week=10.0,
            deadline="2026-12-31",
            completed_tasks=5,
            total_tasks=10,
            progress_pct=50.0,
            next_task_code="TSK-06",
            next_task_title="Redis Streams",
        )
    ]
    planning_port.get_monthly_target_hours.return_value = 40.0
    planning_port.get_week_schedule_blocks.return_value = []

    planning_bridge = AsyncMock(spec=PlanningExecutionBridgePort)
    planning_bridge.get_roadmaps_context_by_ids.return_value = {
        completed_rm_id: RoadmapExecutionContextDTO(
            roadmap_id=completed_rm_id,
            user_id=user_id,
            title="PostgreSQL 16 Mastery",
            status="COMPLETED",
            target_date=date(2026, 11, 30),
            official_schedule_id=None,
            weekly_reschedule_budget=3,
            weekly_reschedule_used=0,
            budget_week_start=None,
        )
    }

    execution_port = AsyncMock(spec=ExecutionDashboardQueryPort)
    execution_port.get_today_queue.return_value = []
    execution_port.get_7day_study_distribution.return_value = []
    execution_port.get_execution_kpis.return_value = ExecutionKpiStatsDTO(
        monthly_study_seconds=36000,
        deep_work_seconds=28800,
        completed_pomodoro_count=20,
        streak_days=4,
        personal_best_streak=7,
        streak_history_last_7_days=[False, False, False, True, True, True, True],
        adherence_rate_pct=82.5,
        adherence_delta_pct=2.5,
        overdue_tasks_count=0,
    )

    weekly_rev = WeeklyReview(
        roadmap_id=active_rm_id,
        user_id=user_id,
        period_start=date(2026, 12, 7),
        period_end=date(2026, 12, 13),
        quantitative_summary={
            "adherence_rate_pct": 85.0,
            "completed_minutes": 270,
            "completed_tasks_count": 4,
            "completed_sessions_count": 5,
            "week_over_week_delta_pct": 12.5,
            "insights": {"trend": "UP", "main_bottleneck": "NONE"},
        },
        strengths_feedback="Duy trì nhịp học ổn định 4.5 giờ tuần qua.",
        bottlenecks_feedback="Không có điểm nghẽn đáng kể.",
        action_recommendations="Tiếp tục giữ nhịp.",
        user_reflection_payload={},
        generated_at=datetime(2026, 12, 13, 15, 0, tzinfo=UTC),
        review_cycle="WEEKLY",
        action_items=[{"id": "a_keep", "text": "Giữ nhịp 270 phút"}],
        model_used="gemini-4-hydrogen-medium",
    )
    monthly_rev = WeeklyReview(
        roadmap_id=completed_rm_id,
        user_id=user_id,
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        quantitative_summary={
            "adherence_rate_pct": 91.0,
            "completed_minutes": 1080,
            "completed_tasks_count": 16,
            "completed_sessions_count": 20,
            "week_over_week_delta_pct": 18.0,
            "insights": {"trend": "UP", "main_bottleneck": "LOW_ADHERENCE"},
        },
        strengths_feedback="Hoàn thành 18 giờ học trong tháng 11.",
        bottlenecks_feedback="Tuần 3 hơi chùng nhịp.",
        action_recommendations="Giữ lịch đều.",
        user_reflection_payload={},
        generated_at=datetime(2026, 11, 30, 15, 0, tzinfo=UTC),
        review_cycle="MONTHLY",
        action_items=[{"id": "m1", "text": "Ôn tập định kỳ"}, {"id": "m2", "text": "Làm prove"}],
        model_used="gemini-2.5-pro",
    )

    intelligence_repo = AsyncMock(spec=EvaluationIntelligenceRepositoryPort)

    async def _latest(
        uid: object, roadmap_id: object = None, cycle: str = "WEEKLY"
    ) -> WeeklyReview | None:
        del uid, roadmap_id
        return weekly_rev if cycle == "WEEKLY" else monthly_rev

    intelligence_repo.latest_weekly_review.side_effect = _latest

    use_case = GetDashboardSummaryUseCase(
        planning_port=planning_port,
        execution_port=execution_port,
        intelligence_repo=intelligence_repo,
        planning_bridge=planning_bridge,
    )
    summary = await use_case.execute(user_id)

    # AI insight uses real week_over_week_delta_pct, real model_used, and never fabricates peak_hours
    assert summary.ai_insight.model_version == "gemini-4-hydrogen-medium"
    assert summary.ai_insight.efficiency_growth_pct == 12.5
    assert summary.ai_insight.peak_hours == "--:--"
    assert summary.ai_insight.message == weekly_rev.strengths_feedback

    # Weekly review summary
    assert summary.latest_weekly_review is not None
    assert summary.latest_weekly_review.id == str(weekly_rev.id)
    assert summary.latest_weekly_review.roadmap_title == "Python Distributed Systems"
    assert summary.latest_weekly_review.review_cycle == "WEEKLY"
    assert summary.latest_weekly_review.period_start == "2026-12-07"
    assert summary.latest_weekly_review.period_end == "2026-12-13"
    assert summary.latest_weekly_review.total_study_hours == 4.5
    assert summary.latest_weekly_review.adherence_rate_pct == 85.0
    assert summary.latest_weekly_review.completed_tasks_count == 4
    assert summary.latest_weekly_review.completed_sessions_count == 5
    assert summary.latest_weekly_review.trend == "UP"
    assert summary.latest_weekly_review.main_bottleneck == "NONE"
    assert summary.latest_weekly_review.action_items_count == 1

    # Monthly review summary resolved title via planning_bridge for completed roadmap
    assert summary.latest_monthly_review is not None
    assert summary.latest_monthly_review.id == str(monthly_rev.id)
    assert summary.latest_monthly_review.roadmap_title == "PostgreSQL 16 Mastery"
    assert summary.latest_monthly_review.review_cycle == "MONTHLY"
    assert summary.latest_monthly_review.total_study_hours == 18.0
    assert summary.latest_monthly_review.action_items_count == 2


@pytest.mark.asyncio
async def test_dashboard_summary_falls_back_to_monthly_review_for_ai_insight() -> None:
    user_id = uuid7()
    roadmap_id = uuid7()

    planning_port = AsyncMock(spec=PlanningDashboardQueryPort)
    planning_port.get_active_roadmaps_for_user.return_value = []
    planning_port.get_monthly_target_hours.return_value = 20.0
    planning_port.get_week_schedule_blocks.return_value = []

    execution_port = AsyncMock(spec=ExecutionDashboardQueryPort)
    execution_port.get_today_queue.return_value = []
    execution_port.get_7day_study_distribution.return_value = []
    execution_port.get_execution_kpis.return_value = ExecutionKpiStatsDTO(
        monthly_study_seconds=0,
        deep_work_seconds=0,
        completed_pomodoro_count=0,
        streak_days=0,
        personal_best_streak=0,
        streak_history_last_7_days=[False] * 7,
        adherence_rate_pct=0.0,
        adherence_delta_pct=0.0,
        overdue_tasks_count=0,
    )

    monthly_rev = WeeklyReview(
        roadmap_id=roadmap_id,
        user_id=user_id,
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        quantitative_summary={"completed_minutes": 600, "week_over_week_delta_pct": -8.4},
        strengths_feedback="Tổng kết tháng 11 đạt 10 giờ học.",
        bottlenecks_feedback="Cần tăng số buổi giữa tuần.",
        action_recommendations="Duy trì 3 buổi/tuần.",
        user_reflection_payload={},
        review_cycle="MONTHLY",
    )

    intelligence_repo = AsyncMock(spec=EvaluationIntelligenceRepositoryPort)

    async def _latest(
        uid: object, roadmap_id: object = None, cycle: str = "WEEKLY"
    ) -> WeeklyReview | None:
        del uid, roadmap_id
        return monthly_rev if cycle == "MONTHLY" else None

    intelligence_repo.latest_weekly_review.side_effect = _latest

    use_case = GetDashboardSummaryUseCase(
        planning_port=planning_port,
        execution_port=execution_port,
        intelligence_repo=intelligence_repo,
    )
    summary = await use_case.execute(user_id)

    assert summary.latest_weekly_review is None
    assert summary.latest_monthly_review is not None
    assert summary.ai_insight.message == "Tổng kết tháng 11 đạt 10 giờ học."
    assert summary.ai_insight.efficiency_growth_pct == -8.4
    assert summary.ai_insight.peak_hours == "--:--"
    assert summary.ai_insight.model_version == "FocusFlow AI"

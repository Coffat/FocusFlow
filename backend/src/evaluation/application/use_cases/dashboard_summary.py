from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.account.public_api import UserQueryPort
from src.evaluation.application.dtos.dashboard_dtos import (
    DashboardActiveRoadmapDTO,
    DashboardAdaptationStatusDTO,
    DashboardAiInsightDTO,
    DashboardKpiDTO,
    DashboardPeriodicReviewSummaryDTO,
    DashboardScheduleBlockDTO,
    DashboardSummaryResponseDTO,
    DashboardTodayQueueItemDTO,
    DayStudyDistributionDTO,
)
from src.evaluation.application.ports.intelligence_repository_port import (
    EvaluationIntelligenceRepositoryPort,
)
from src.evaluation.domain.models.intelligence import WeeklyReview
from src.execution.public_api import ExecutionDashboardQueryPort
from src.planning.public_api import PlanningDashboardQueryPort, PlanningExecutionBridgePort


def _resolve_zoneinfo(user_timezone: str | None) -> ZoneInfo:
    raw = (user_timezone or "").strip()
    if not raw:
        return ZoneInfo("UTC")
    try:
        return ZoneInfo(raw)
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _optional_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool) or value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _build_periodic_review_summary(
    review: WeeklyReview,
    roadmap_titles: dict[UUID, str],
) -> DashboardPeriodicReviewSummaryDTO:
    qs = review.quantitative_summary or {}
    completed_minutes = _optional_float(qs.get("completed_minutes"))
    if completed_minutes is not None:
        total_study_hours = round(completed_minutes / 60.0, 1)
    else:
        total_study_hours = round(_optional_float(qs.get("total_study_hours")) or 0.0, 1)

    adherence = _optional_float(qs.get("adherence_rate_pct"))
    insights_raw = qs.get("insights")
    insights_dict = insights_raw if isinstance(insights_raw, dict) else {}
    raw_trend = insights_dict.get("trend") or qs.get("trend")
    trend = str(raw_trend).strip() if isinstance(raw_trend, str) and raw_trend.strip() else None
    raw_bottleneck = insights_dict.get("main_bottleneck") or qs.get("main_bottleneck")
    main_bottleneck = (
        str(raw_bottleneck).strip()
        if isinstance(raw_bottleneck, str) and raw_bottleneck.strip()
        else None
    )
    cycle: Literal["WEEKLY", "MONTHLY"] = (
        "MONTHLY" if review.review_cycle == "MONTHLY" else "WEEKLY"
    )
    return DashboardPeriodicReviewSummaryDTO(
        id=str(review.id),
        roadmap_id=str(review.roadmap_id),
        roadmap_title=roadmap_titles.get(review.roadmap_id, "Lộ trình học tập"),
        review_cycle=cycle,
        period_start=review.period_start.isoformat(),
        period_end=review.period_end.isoformat(),
        generated_at=review.generated_at.isoformat(),
        adherence_rate_pct=round(adherence, 1) if adherence is not None else 0.0,
        total_study_hours=total_study_hours,
        completed_tasks_count=_safe_int(qs.get("completed_tasks_count"), 0),
        completed_sessions_count=_safe_int(qs.get("completed_sessions_count"), 0),
        trend=trend,
        main_bottleneck=main_bottleneck,
        strengths_summary=review.strengths_feedback or "",
        bottlenecks_summary=review.bottlenecks_feedback or "",
        action_items_count=len(review.action_items),
    )


class GetDashboardSummaryUseCase:
    """Use case cung cấp dữ liệu tổng quan bảng điều khiển (User Dashboard) từ dữ liệu thực tế."""

    def __init__(
        self,
        planning_port: PlanningDashboardQueryPort,
        execution_port: ExecutionDashboardQueryPort,
        intelligence_repo: EvaluationIntelligenceRepositoryPort,
        user_query_port: UserQueryPort | None = None,
        planning_bridge: PlanningExecutionBridgePort | None = None,
    ) -> None:
        self._planning_port = planning_port
        self._execution_port = execution_port
        self._intelligence_repo = intelligence_repo
        self._user_query_port = user_query_port
        self._planning_bridge = planning_bridge

    async def execute(
        self,
        user_id: UUID,
        *,
        now: datetime | None = None,
        user_timezone: str | None = None,
    ) -> DashboardSummaryResponseDTO:
        effective_tz_name = (user_timezone or "").strip()
        if not effective_tz_name and self._user_query_port is not None:
            user_snap = await self._user_query_port.get_user_by_id(user_id)
            if user_snap is not None and user_snap.timezone:
                effective_tz_name = user_snap.timezone
        if not effective_tz_name:
            effective_tz_name = "UTC"
        user_tz = _resolve_zoneinfo(effective_tz_name)
        effective_now = now or datetime.now(UTC)
        if effective_now.tzinfo is None:
            effective_now = effective_now.replace(tzinfo=UTC)

        today = effective_now.astimezone(user_tz).date()
        start_of_week = today - timedelta(days=today.weekday())
        end_of_week = start_of_week + timedelta(days=6)

        # 1. Fetch data from Planning & Execution ports concurrently or sequentially
        active_roadmaps_raw = await self._planning_port.get_active_roadmaps_for_user(user_id)
        target_hours = await self._planning_port.get_monthly_target_hours(user_id)
        schedule_blocks_raw = await self._planning_port.get_week_schedule_blocks(
            user_id,
            start_of_week,
            end_of_week,
            user_timezone=effective_tz_name,
        )

        today_queue_raw = await self._execution_port.get_today_queue(
            user_id,
            today,
            user_timezone=effective_tz_name,
            now=effective_now,
        )
        study_distribution_raw = await self._execution_port.get_7day_study_distribution(
            user_id,
            today,
            user_timezone=effective_tz_name,
            now=effective_now,
        )
        kpi_stats = await self._execution_port.get_execution_kpis(
            user_id,
            today,
            user_timezone=effective_tz_name,
            now=effective_now,
        )

        latest_weekly_review = await self._intelligence_repo.latest_weekly_review(
            user_id, cycle="WEEKLY"
        )
        if latest_weekly_review is not None and latest_weekly_review.review_cycle != "WEEKLY":
            latest_weekly_review = None

        latest_monthly_review = await self._intelligence_repo.latest_weekly_review(
            user_id, cycle="MONTHLY"
        )
        if latest_monthly_review is not None and latest_monthly_review.review_cycle != "MONTHLY":
            latest_monthly_review = None

        roadmap_titles: dict[UUID, str] = {r.id: r.title for r in active_roadmaps_raw}
        missing_roadmap_ids = list(
            dict.fromkeys(
                review.roadmap_id
                for review in (latest_weekly_review, latest_monthly_review)
                if review is not None and review.roadmap_id not in roadmap_titles
            )
        )
        if missing_roadmap_ids and self._planning_bridge is not None:
            extra_contexts = await self._planning_bridge.get_roadmaps_context_by_ids(
                missing_roadmap_ids
            )
            for rid, ctx in extra_contexts.items():
                if ctx.user_id == user_id:
                    roadmap_titles[rid] = ctx.title

        # 2. Build Core KPIs
        monthly_hours = round(kpi_stats.monthly_study_seconds / 3600.0, 1)
        deep_work_hours = round(kpi_stats.deep_work_seconds / 3600.0, 1)
        monthly_progress_pct = (
            round((monthly_hours / target_hours) * 100.0, 1) if target_hours > 0.0 else 0.0
        )

        kpi = DashboardKpiDTO(
            monthly_hours=monthly_hours,
            target_hours=target_hours,
            monthly_progress_pct=monthly_progress_pct,
            streak_days=kpi_stats.streak_days,
            personal_best_streak=kpi_stats.personal_best_streak,
            streak_history_last_7_days=kpi_stats.streak_history_last_7_days,
            adherence_rate_pct=kpi_stats.adherence_rate_pct,
            adherence_delta_pct=kpi_stats.adherence_delta_pct,
            completed_pomodoro_count=kpi_stats.completed_pomodoro_count,
            deep_work_hours=deep_work_hours,
        )

        # 3. Build 7-Day Study Distribution
        study_distribution = [
            DayStudyDistributionDTO(
                day_label=d.day_label,
                hours=d.study_hours,
                is_today=d.is_today,
            )
            for d in study_distribution_raw
        ]

        # 4. Build Active Roadmaps
        active_roadmaps = [
            DashboardActiveRoadmapDTO(
                id=r.id,
                code=r.code,
                title=r.title,
                commitment_hours_per_week=r.commitment_hours_per_week,
                deadline=r.deadline or "",
                completed_tasks=r.completed_tasks,
                total_tasks=r.total_tasks,
                progress_pct=r.progress_pct,
                next_task_code=r.next_task_code or "",
                next_task_title=r.next_task_title or "",
            )
            for r in active_roadmaps_raw
        ]

        # 5. Build Today Queue Items
        today_queue = [
            DashboardTodayQueueItemDTO(
                id=q.id,
                task_code=q.task_code,
                title=q.title,
                roadmap_title=q.roadmap_title,
                scheduled_time=q.scheduled_time,
                pomodoro_estimate=q.pomodoro_estimate,
                duration_minutes=q.duration_minutes,
                status=q.status,
            )
            for q in today_queue_raw
        ]

        # 6. Build AI Insight (prefer latest weekly review, fall back to latest monthly review)
        primary_review = latest_weekly_review or latest_monthly_review
        if primary_review is not None:
            qs = primary_review.quantitative_summary or {}
            message = (
                primary_review.strengths_feedback or "Tiến độ học tập đang được duy trì ổn định."
            )
            growth_val = _optional_float(qs.get("efficiency_growth_pct"))
            if growth_val is None:
                growth_val = _optional_float(qs.get("week_over_week_delta_pct"))
            efficiency_growth_pct = round(growth_val, 1) if growth_val is not None else 0.0

            raw_peak = qs.get("peak_hours")
            peak_hours = (
                str(raw_peak).strip() if isinstance(raw_peak, str) and raw_peak.strip() else "--:--"
            )
            raw_model = primary_review.model_used or qs.get("model_used")
            model_version = (
                str(raw_model).strip()
                if isinstance(raw_model, str) and raw_model.strip()
                else "FocusFlow AI"
            )
            ai_insight = DashboardAiInsightDTO(
                model_version=model_version,
                message=message,
                peak_hours=peak_hours,
                efficiency_growth_pct=efficiency_growth_pct,
            )
        else:
            ai_insight = DashboardAiInsightDTO(
                model_version="FocusFlow AI",
                message=(
                    "Chưa đủ dữ liệu học tập (yêu cầu hoàn thành tối thiểu "
                    "buổi học đầu tiên để kích hoạt AI Insight)"
                ),
                peak_hours="--:--",
                efficiency_growth_pct=0.0,
            )

        # 7. Build Adaptation Status
        if kpi_stats.overdue_tasks_count > 0:
            adaptation_status = DashboardAdaptationStatusDTO(
                is_balanced=False,
                message=(
                    f"Có {kpi_stats.overdue_tasks_count} nhiệm vụ trễ hạn, "
                    "cần điều chỉnh lịch học tự động."
                ),
                domino_shift_ready=True,
            )
        else:
            adaptation_status = DashboardAdaptationStatusDTO(
                is_balanced=True,
                message="Lộ trình đang cân bằng tối ưu. Không có khối học bị xung đột hoặc trễ hạn.",
                domino_shift_ready=False,
            )

        # 8. Build Visual Schedule Blocks
        schedule_blocks = [
            DashboardScheduleBlockDTO(
                id=b.id,
                day_of_week=b.day_of_week,
                day_label=b.day_label,
                start_time=b.start_time,
                end_time=b.end_time,
                title=b.title,
                category=b.category,
                status=b.status,
                pomodoro_count=b.pomodoro_count,
                duration_minutes=b.duration_minutes,
                roadmap_code=b.roadmap_code,
                description=b.description,
                learning_resources=[dict(item) for item in b.learning_resources],
            )
            for b in schedule_blocks_raw
        ]

        latest_weekly_summary = (
            _build_periodic_review_summary(latest_weekly_review, roadmap_titles)
            if latest_weekly_review is not None
            else None
        )
        latest_monthly_summary = (
            _build_periodic_review_summary(latest_monthly_review, roadmap_titles)
            if latest_monthly_review is not None
            else None
        )

        return DashboardSummaryResponseDTO(
            kpi=kpi,
            study_distribution=study_distribution,
            active_roadmaps=active_roadmaps,
            today_queue=today_queue,
            ai_insight=ai_insight,
            adaptation_status=adaptation_status,
            schedule_blocks=schedule_blocks,
            latest_weekly_review=latest_weekly_summary,
            latest_monthly_review=latest_monthly_summary,
        )

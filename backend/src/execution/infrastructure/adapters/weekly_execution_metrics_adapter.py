from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.public_api import create_user_query_port
from src.execution.infrastructure.orm.session_orm import StudySessionORM
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.execution.public_api import (
    WeeklyExecutionMetricsDTO,
    WeeklyExecutionMetricsQueryPort,
    register_weekly_execution_metrics_factory,
)
from src.planning.public_api import get_latest_applied_proposal_data

_TASK_TYPES: tuple[str, ...] = ("THEORY", "PRACTICE", "REVIEW", "PROJECT")


def _is_full_calendar_month(period_start: date, period_end: date) -> bool:
    if period_start.day != 1:
        return False
    next_day = period_end + timedelta(days=1)
    return (
        next_day.day == 1
        and period_start.year == period_end.year
        and period_start.month == period_end.month
    )


def _previous_period_start(period_start: date, period_end: date) -> date:
    if _is_full_calendar_month(period_start, period_end):
        prev_month_last = period_start - timedelta(days=1)
        return prev_month_last.replace(day=1)
    period_days = (period_end - period_start).days + 1
    return period_start - timedelta(days=period_days)


class WeeklyExecutionMetricsAdapter(WeeklyExecutionMetricsQueryPort):
    """Deterministic SQLAlchemy adapter reading weekly execution metrics for Evaluation."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _load_task_type_lookup(
        self,
        roadmap_id: UUID,
    ) -> tuple[dict[str, str], dict[str, str]]:
        proposals = await get_latest_applied_proposal_data(
            self._session,
            roadmap_id,
            limit=3,
        )
        by_id: dict[str, str] = {}
        by_title: dict[str, str] = {}
        for proposal_data in proposals:
            raw_tasks = proposal_data.get("tasks")
            if not isinstance(raw_tasks, list):
                continue
            for item in raw_tasks:
                if not isinstance(item, dict):
                    continue
                t_type = str(item.get("task_type") or "").strip().upper()
                if t_type not in _TASK_TYPES:
                    continue
                tid = item.get("task_id")
                if tid is not None:
                    by_id.setdefault(str(tid), t_type)
                title = str(item.get("title") or "").strip().lower()
                if title:
                    by_title.setdefault(title, t_type)
        return by_id, by_title

    async def _resolve_zone(self, user_id: UUID, timezone: str | None) -> ZoneInfo:
        name = timezone
        if not name:
            snapshot = await create_user_query_port(self._session).get_user_by_id(user_id)
            name = snapshot.timezone if snapshot is not None else None
        try:
            return ZoneInfo(name or "Asia/Ho_Chi_Minh")
        except (ZoneInfoNotFoundError, ValueError):
            return ZoneInfo("UTC")

    async def get_roadmap_period_metrics(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        period_start: date,
        period_end: date,
        timezone: str | None = None,
        now: datetime | None = None,
    ) -> WeeklyExecutionMetricsDTO:
        tz = await self._resolve_zone(user_id, timezone)
        effective_now = now or datetime.now(UTC)
        if effective_now.tzinfo is None:
            effective_now = effective_now.replace(tzinfo=UTC)
        local_today = effective_now.astimezone(tz).date()

        start_dt = datetime.combine(period_start, time.min, tzinfo=tz).astimezone(UTC)
        end_dt = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=tz).astimezone(
            UTC
        )

        sess_stmt = select(
            func.count(StudySessionORM.id),
            func.coalesce(func.sum(StudySessionORM.actual_minutes), 0),
        ).where(
            StudySessionORM.user_id == user_id,
            StudySessionORM.roadmap_id == roadmap_id,
            StudySessionORM.started_at >= start_dt,
            StudySessionORM.started_at < end_dt,
            StudySessionORM.status.in_(("COMPLETED", "PARTIAL_COMPLETED")),
        )
        sess_row = (await self._session.execute(sess_stmt)).one()
        completed_sessions_count = int(sess_row[0] or 0)
        completed_minutes = int(sess_row[1] or 0)

        prev_start_date = _previous_period_start(period_start, period_end)
        prev_start_dt = datetime.combine(prev_start_date, time.min, tzinfo=tz).astimezone(UTC)
        prev_sess_stmt = select(
            func.coalesce(func.sum(StudySessionORM.actual_minutes), 0),
        ).where(
            StudySessionORM.user_id == user_id,
            StudySessionORM.roadmap_id == roadmap_id,
            StudySessionORM.started_at >= prev_start_dt,
            StudySessionORM.started_at < start_dt,
            StudySessionORM.status.in_(("COMPLETED", "PARTIAL_COMPLETED")),
        )
        previous_week_completed_minutes = int(
            (await self._session.execute(prev_sess_stmt)).scalar() or 0
        )
        week_over_week_delta_pct: float | None = None
        if previous_week_completed_minutes > 0:
            week_over_week_delta_pct = round(
                (
                    (completed_minutes - previous_week_completed_minutes)
                    / previous_week_completed_minutes
                )
                * 100.0,
                1,
            )

        task_stmt = select(
            TaskORM.status,
            TaskORM.estimated_minutes,
            TaskORM.scheduled_date,
        ).where(
            TaskORM.roadmap_id == roadmap_id,
            TaskORM.status != "CANCELLED",
            TaskORM.scheduled_date >= period_start,
            TaskORM.scheduled_date <= period_end,
        )
        task_rows = (await self._session.execute(task_stmt)).all()
        planned_tasks_count = len(task_rows)
        completed_tasks_count = sum(
            1 for status_val, _, _ in task_rows if status_val == "COMPLETED"
        )
        planned_minutes = sum(int(est or 0) for _, est, _ in task_rows)

        completed_task_stmt = select(
            TaskORM.id,
            TaskORM.title,
            TaskORM.estimated_minutes,
        ).where(
            TaskORM.roadmap_id == roadmap_id,
            TaskORM.status == "COMPLETED",
            TaskORM.completed_at.is_not(None),
            TaskORM.completed_at >= start_dt,
            TaskORM.completed_at < end_dt,
        )
        completed_task_rows = (await self._session.execute(completed_task_stmt)).all()
        task_type_breakdown: dict[str, dict[str, int]] = {
            t_type: {"completed_tasks_count": 0, "completed_minutes": 0} for t_type in _TASK_TYPES
        }
        if completed_task_rows:
            type_by_id, type_by_title = await self._load_task_type_lookup(roadmap_id)
            for tid, title, est_min in completed_task_rows:
                resolved_type = type_by_id.get(str(tid)) or type_by_title.get(
                    str(title or "").strip().lower()
                )
                if resolved_type in task_type_breakdown:
                    task_type_breakdown[resolved_type]["completed_tasks_count"] += 1
                    task_type_breakdown[resolved_type]["completed_minutes"] += int(est_min or 0)

        open_statuses = ("TODO", "IN_PROGRESS")
        # Only incomplete tasks strictly before local_today are overdue; tasks on today or later
        # inside an in-progress week/month are not overdue yet.
        overdue_cutoff = min(period_end, local_today - timedelta(days=1))
        if overdue_cutoff >= period_start:
            overdue_stmt = select(func.count(TaskORM.id)).where(
                TaskORM.roadmap_id == roadmap_id,
                TaskORM.status.in_(open_statuses),
                TaskORM.scheduled_date >= period_start,
                TaskORM.scheduled_date <= overdue_cutoff,
            )
            overdue_tasks_count = int((await self._session.execute(overdue_stmt)).scalar() or 0)
        else:
            overdue_tasks_count = 0

        backlog_cutoff = min(period_start - timedelta(days=1), local_today - timedelta(days=1))
        backlog_stmt = select(func.count(TaskORM.id)).where(
            TaskORM.roadmap_id == roadmap_id,
            TaskORM.status.in_(open_statuses),
            TaskORM.scheduled_date <= backlog_cutoff,
        )
        backlog_overdue_tasks_count = int((await self._session.execute(backlog_stmt)).scalar() or 0)
        revision_stmt = select(func.count(TaskORM.id)).where(
            TaskORM.roadmap_id == roadmap_id,
            TaskORM.task_kind == "REVISION",
            TaskORM.status == "COMPLETED",
            TaskORM.completed_at >= start_dt,
            TaskORM.completed_at < end_dt,
        )
        revision_tasks_completed_count = int(
            (await self._session.execute(revision_stmt)).scalar() or 0
        )

        # For in-progress periods, evaluate adherence against tasks due up to local_today (plus
        # any future tasks already completed early) so upcoming tasks don't penalize adherence.
        if period_end >= local_today:
            due_rows = [
                (status_val, est)
                for status_val, est, sched_date in task_rows
                if (sched_date is not None and sched_date <= local_today)
                or status_val == "COMPLETED"
            ]
            adherence_denom_tasks = len(due_rows)
            adherence_denom_minutes = sum(int(est or 0) for _, est in due_rows)
        else:
            adherence_denom_tasks = planned_tasks_count
            adherence_denom_minutes = planned_minutes

        adherence_rate_pct: float | None = None
        if adherence_denom_tasks > 0:
            adherence_rate_pct = round((completed_tasks_count / adherence_denom_tasks) * 100.0, 1)
        elif adherence_denom_minutes > 0:
            adherence_rate_pct = round(
                min(100.0, (completed_minutes / adherence_denom_minutes) * 100.0), 1
            )

        return WeeklyExecutionMetricsDTO(
            completed_minutes=completed_minutes,
            planned_minutes=planned_minutes,
            completed_sessions_count=completed_sessions_count,
            completed_tasks_count=completed_tasks_count,
            planned_tasks_count=planned_tasks_count,
            overdue_tasks_count=overdue_tasks_count,
            adherence_rate_pct=adherence_rate_pct,
            task_type_breakdown=task_type_breakdown,
            previous_week_completed_minutes=previous_week_completed_minutes,
            week_over_week_delta_pct=week_over_week_delta_pct,
            backlog_overdue_tasks_count=backlog_overdue_tasks_count,
            revision_tasks_completed_count=revision_tasks_completed_count,
        )


def _weekly_execution_metrics_factory_impl(
    session: AsyncSession,
) -> WeeklyExecutionMetricsQueryPort:
    return WeeklyExecutionMetricsAdapter(session)


register_weekly_execution_metrics_factory(_weekly_execution_metrics_factory_impl)

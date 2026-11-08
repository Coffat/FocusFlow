from datetime import UTC, date, datetime
from uuid import UUID

from src.account.public_api import UserQueryPort
from src.evaluation.domain.exceptions import EvaluationResourceNotFoundError
from src.execution.public_api import (
    AnalyticsSummaryQueryDTO,
    AnalyticsWeeklyQueryDTO,
    EvidenceTimelineDTO,
    ExecutionDashboardQueryPort,
    WeeklyExecutionMetricsQueryPort,
)
from src.planning.public_api import MilestoneOwnershipQueryPort


class GetAnalyticsSummaryUseCase:
    """Deterministic quantitative analytics summary (Total Focused Hours, TCR, Adherence, WRLS)."""

    def __init__(
        self,
        *,
        execution_dashboard_port: ExecutionDashboardQueryPort,
        user_query_port: UserQueryPort | None = None,
        weekly_metrics_port: WeeklyExecutionMetricsQueryPort | None = None,
        ownership_port: MilestoneOwnershipQueryPort | None = None,
    ) -> None:
        self._execution_port = execution_dashboard_port
        self._user_query_port = user_query_port
        self._weekly_metrics_port = weekly_metrics_port
        self._ownership_port = ownership_port

    async def execute(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        now: datetime | None = None,
    ) -> AnalyticsSummaryQueryDTO:
        if roadmap_id is not None and self._ownership_port is not None:
            if not await self._ownership_port.roadmap_belongs_to(roadmap_id, user_id):
                raise EvaluationResourceNotFoundError
        tz_name: str | None = None
        if self._user_query_port is not None:
            user_snap = await self._user_query_port.get_user_by_id(user_id)
            if user_snap is not None and user_snap.timezone:
                tz_name = user_snap.timezone
        effective_now = now or datetime.now(UTC)
        return await self._execution_port.get_analytics_summary(
            user_id,
            roadmap_id=roadmap_id,
            user_timezone=tz_name,
            now=effective_now,
        )


class GetWeeklyAnalyticsUseCase:
    """Deterministic 7-day analytics breakdown + WRLS + Adherence + Check-in stats."""

    def __init__(
        self,
        *,
        execution_dashboard_port: ExecutionDashboardQueryPort,
        user_query_port: UserQueryPort | None = None,
        weekly_metrics_port: WeeklyExecutionMetricsQueryPort | None = None,
        ownership_port: MilestoneOwnershipQueryPort | None = None,
    ) -> None:
        self._execution_port = execution_dashboard_port
        self._user_query_port = user_query_port
        self._weekly_metrics_port = weekly_metrics_port
        self._ownership_port = ownership_port

    async def execute(
        self,
        user_id: UUID,
        *,
        week_start: date | None = None,
        roadmap_id: UUID | None = None,
        now: datetime | None = None,
    ) -> AnalyticsWeeklyQueryDTO:
        if roadmap_id is not None and self._ownership_port is not None:
            if not await self._ownership_port.roadmap_belongs_to(roadmap_id, user_id):
                raise EvaluationResourceNotFoundError
        tz_name: str | None = None
        if self._user_query_port is not None:
            user_snap = await self._user_query_port.get_user_by_id(user_id)
            if user_snap is not None and user_snap.timezone:
                tz_name = user_snap.timezone
        effective_now = now or datetime.now(UTC)
        return await self._execution_port.get_weekly_analytics(
            user_id,
            week_start=week_start,
            roadmap_id=roadmap_id,
            user_timezone=tz_name,
            now=effective_now,
        )


class GetEvidenceTimelineUseCase:
    """Paginated evidence timeline of study sessions (takeaways, check-ins, completed tasks)."""

    def __init__(
        self,
        *,
        execution_dashboard_port: ExecutionDashboardQueryPort,
        ownership_port: MilestoneOwnershipQueryPort | None = None,
    ) -> None:
        self._execution_port = execution_dashboard_port
        self._ownership_port = ownership_port

    async def execute(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> EvidenceTimelineDTO:
        if roadmap_id is not None and self._ownership_port is not None:
            if not await self._ownership_port.roadmap_belongs_to(roadmap_id, user_id):
                raise EvaluationResourceNotFoundError
        safe_limit = max(1, min(int(limit), 100))
        safe_offset = max(0, int(offset))
        return await self._execution_port.get_evidence_timeline(
            user_id,
            roadmap_id=roadmap_id,
            limit=safe_limit,
            offset=safe_offset,
        )

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Float, and_, case, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.execution.infrastructure.orm.session_orm import StudySessionORM
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.execution.public_api import (
    ExecutionQualitySignalsDTO,
    ExecutionQualityTelemetryPort,
    register_execution_quality_telemetry_factory,
)
from src.planning.public_api import create_planning_execution_bridge


class ExecutionQualityTelemetryAdapter(ExecutionQualityTelemetryPort):
    """Read-only SQLAlchemy adapter aggregating Task & StudySession quality telemetry.

    Resolves roadmap ownership via Planning's public bridge port to avoid cross-context SQL JOINs.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_execution_quality_signals(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ExecutionQualitySignalsDTO:
        roadmaps = await create_planning_execution_bridge(self._session).get_user_roadmaps_context(
            user_id,
            roadmap_id=roadmap_id,
        )
        owned_roadmap_ids = [r.roadmap_id for r in roadmaps]

        # IDOR protection: if caller requested a specific roadmap not owned by user_id, return empty signals.
        if roadmap_id is not None and not owned_roadmap_ids:
            return ExecutionQualitySignalsDTO()

        total_tasks = 0
        completed_tasks = 0
        cancelled_tasks = 0
        rescheduled_tasks = 0
        if owned_roadmap_ids:
            task_stmt = select(
                func.count(TaskORM.id),
                func.coalesce(func.sum(case((TaskORM.status == "COMPLETED", 1), else_=0)), 0),
                func.coalesce(func.sum(case((TaskORM.status == "CANCELLED", 1), else_=0)), 0),
                func.coalesce(func.sum(case((TaskORM.reschedule_count > 0, 1), else_=0)), 0),
            ).where(TaskORM.roadmap_id.in_(owned_roadmap_ids))
            if since is not None:
                task_stmt = task_stmt.where(TaskORM.created_at >= since)
            t_row = (await self._session.execute(task_stmt)).one()
            total_tasks = int(t_row[0] or 0)
            completed_tasks = int(t_row[1] or 0)
            cancelled_tasks = int(t_row[2] or 0)
            rescheduled_tasks = int(t_row[3] or 0)

        sess_conditions = [StudySessionORM.user_id == user_id]
        if roadmap_id is not None:
            sess_conditions.append(StudySessionORM.roadmap_id == roadmap_id)
        if since is not None:
            sess_conditions.append(StudySessionORM.created_at >= since)

        sess_stmt = select(
            func.count(StudySessionORM.id),
            func.coalesce(
                func.sum(case((StudySessionORM.status == "COMPLETED", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((StudySessionORM.status == "PARTIAL_COMPLETED", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((StudySessionORM.status == "CANCELLED", 1), else_=0)),
                0,
            ),
            func.avg(
                case(
                    (
                        and_(
                            StudySessionORM.status.in_(("COMPLETED", "PARTIAL_COMPLETED")),
                            StudySessionORM.planned_minutes > 0,
                        ),
                        cast(StudySessionORM.actual_minutes, Float)
                        / cast(StudySessionORM.planned_minutes, Float),
                    ),
                    else_=None,
                )
            ),
        ).where(*sess_conditions)
        s_row = (await self._session.execute(sess_stmt)).one()

        mean_ratio: float | None = float(s_row[4]) if s_row[4] is not None else None
        return ExecutionQualitySignalsDTO(
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            cancelled_tasks=cancelled_tasks,
            rescheduled_tasks=rescheduled_tasks,
            total_sessions=int(s_row[0] or 0),
            completed_sessions=int(s_row[1] or 0),
            partial_sessions=int(s_row[2] or 0),
            cancelled_sessions=int(s_row[3] or 0),
            mean_actual_to_planned_ratio=mean_ratio,
        )

    async def get_system_execution_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ExecutionQualitySignalsDTO:
        """Aggregate system-wide (or user/roadmap-scoped) Task & StudySession signals for Admin Telemetry (UC-28).

        Queries only Execution-owned `tasks` and `study_sessions` without cross-context SQL JOINs.
        When `user_id` is provided, delegates to the IDOR-protected per-user method.
        """
        if user_id is not None:
            return await self.get_execution_quality_signals(
                user_id,
                roadmap_id=roadmap_id,
                since=since,
            )

        task_stmt = select(
            func.count(TaskORM.id),
            func.coalesce(func.sum(case((TaskORM.status == "COMPLETED", 1), else_=0)), 0),
            func.coalesce(func.sum(case((TaskORM.status == "CANCELLED", 1), else_=0)), 0),
            func.coalesce(func.sum(case((TaskORM.reschedule_count > 0, 1), else_=0)), 0),
        )
        if roadmap_id is not None:
            task_stmt = task_stmt.where(TaskORM.roadmap_id == roadmap_id)
        if since is not None:
            task_stmt = task_stmt.where(TaskORM.created_at >= since)
        t_row = (await self._session.execute(task_stmt)).one()

        sess_stmt = select(
            func.count(StudySessionORM.id),
            func.coalesce(
                func.sum(case((StudySessionORM.status == "COMPLETED", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((StudySessionORM.status == "PARTIAL_COMPLETED", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((StudySessionORM.status == "CANCELLED", 1), else_=0)),
                0,
            ),
            func.avg(
                case(
                    (
                        and_(
                            StudySessionORM.status.in_(("COMPLETED", "PARTIAL_COMPLETED")),
                            StudySessionORM.planned_minutes > 0,
                        ),
                        cast(StudySessionORM.actual_minutes, Float)
                        / cast(StudySessionORM.planned_minutes, Float),
                    ),
                    else_=None,
                )
            ),
        )
        if roadmap_id is not None:
            sess_stmt = sess_stmt.where(StudySessionORM.roadmap_id == roadmap_id)
        if since is not None:
            sess_stmt = sess_stmt.where(StudySessionORM.created_at >= since)
        s_row = (await self._session.execute(sess_stmt)).one()

        mean_ratio: float | None = float(s_row[4]) if s_row[4] is not None else None
        return ExecutionQualitySignalsDTO(
            total_tasks=int(t_row[0] or 0),
            completed_tasks=int(t_row[1] or 0),
            cancelled_tasks=int(t_row[2] or 0),
            rescheduled_tasks=int(t_row[3] or 0),
            total_sessions=int(s_row[0] or 0),
            completed_sessions=int(s_row[1] or 0),
            partial_sessions=int(s_row[2] or 0),
            cancelled_sessions=int(s_row[3] or 0),
            mean_actual_to_planned_ratio=mean_ratio,
        )


def _execution_quality_telemetry_factory_impl(
    session: AsyncSession,
) -> ExecutionQualityTelemetryPort:
    return ExecutionQualityTelemetryAdapter(session)


register_execution_quality_telemetry_factory(_execution_quality_telemetry_factory_impl)

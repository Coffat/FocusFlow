from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.planning.infrastructure.orm.planning_orm import (
    RoadmapORM,
    ScheduleProposalORM,
)
from src.planning.public_api import (
    PlanningQualityTelemetryPort,
    ProposalQualitySignalsDTO,
    SystemProposalQualitySignalsDTO,
    register_planning_quality_telemetry_factory,
)


class PlanningQualityTelemetryAdapter(PlanningQualityTelemetryPort):
    """Read-only SQLAlchemy adapter aggregating Planning proposal & roadmap telemetry.

    Queries only `roadmaps` and `schedule_proposals` owned by `user_id` (no cross-context JOINs).
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_proposal_quality_signals(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ProposalQualitySignalsDTO:
        roadmap_stmt = select(RoadmapORM.id).where(RoadmapORM.user_id == user_id)
        if roadmap_id is not None:
            roadmap_stmt = roadmap_stmt.where(RoadmapORM.id == roadmap_id)
        roadmap_stmt = roadmap_stmt.order_by(RoadmapORM.created_at.asc())

        roadmap_rows = (await self._session.execute(roadmap_stmt)).fetchall()
        owned_roadmap_ids = tuple(row[0] for row in roadmap_rows)

        if not owned_roadmap_ids:
            return ProposalQualitySignalsDTO()

        proposal_stmt = select(
            func.count(ScheduleProposalORM.id),
            func.coalesce(
                func.sum(case((ScheduleProposalORM.status == "APPLIED", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((ScheduleProposalORM.status == "DISCARDED", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((ScheduleProposalORM.status == "DRAFT", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((ScheduleProposalORM.user_edit_count > 0, 1), else_=0)),
                0,
            ),
            func.coalesce(func.sum(ScheduleProposalORM.user_edit_count), 0),
        ).where(
            ScheduleProposalORM.user_id == user_id,
            ScheduleProposalORM.roadmap_id.in_(owned_roadmap_ids),
        )
        if since is not None:
            proposal_stmt = proposal_stmt.where(ScheduleProposalORM.created_at >= since)

        row = (await self._session.execute(proposal_stmt)).one()
        return ProposalQualitySignalsDTO(
            total_proposals=int(row[0] or 0),
            applied_proposals=int(row[1] or 0),
            discarded_proposals=int(row[2] or 0),
            draft_proposals=int(row[3] or 0),
            edited_proposals=int(row[4] or 0),
            total_user_edits=int(row[5] or 0),
            roadmap_ids=owned_roadmap_ids,
        )

    async def get_system_proposal_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> SystemProposalQualitySignalsDTO:
        """Aggregate system-wide (or user/roadmap-scoped) proposal signals for Admin Telemetry (UC-28).

        Queries only Planning-owned `roadmaps` and `schedule_proposals` (no cross-context JOINs).
        """
        roadmap_stmt = select(
            RoadmapORM.id,
            RoadmapORM.user_id,
            RoadmapORM.updated_at,
            RoadmapORM.last_study_activity_at,
        )
        if user_id is not None:
            roadmap_stmt = roadmap_stmt.where(RoadmapORM.user_id == user_id)
        if roadmap_id is not None:
            roadmap_stmt = roadmap_stmt.where(RoadmapORM.id == roadmap_id)
        roadmap_stmt = roadmap_stmt.order_by(RoadmapORM.created_at.asc())

        roadmap_rows = (await self._session.execute(roadmap_stmt)).fetchall()
        scoped_roadmap_ids = tuple(row[0] for row in roadmap_rows)

        if not scoped_roadmap_ids:
            return SystemProposalQualitySignalsDTO()

        proposal_conditions: list[ColumnElement[bool]] = [
            ScheduleProposalORM.roadmap_id.in_(scoped_roadmap_ids)
        ]
        if user_id is not None:
            proposal_conditions.append(ScheduleProposalORM.user_id == user_id)
        if since is not None:
            proposal_conditions.append(ScheduleProposalORM.created_at >= since)

        proposal_stmt = select(
            func.count(ScheduleProposalORM.id),
            func.coalesce(
                func.sum(case((ScheduleProposalORM.status == "APPLIED", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((ScheduleProposalORM.status == "DISCARDED", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((ScheduleProposalORM.status == "DRAFT", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((ScheduleProposalORM.user_edit_count > 0, 1), else_=0)),
                0,
            ),
            func.coalesce(func.sum(ScheduleProposalORM.user_edit_count), 0),
        ).where(*proposal_conditions)
        row = (await self._session.execute(proposal_stmt)).one()

        if since is None:
            active_users_count = len({r[1] for r in roadmap_rows})
            total_roadmaps_count = len(scoped_roadmap_ids)
        else:
            active_users: set[UUID] = {
                r[1] for r in roadmap_rows if r[2] >= since or (r[3] is not None and r[3] >= since)
            }
            active_roadmaps: set[UUID] = {
                r[0] for r in roadmap_rows if r[2] >= since or (r[3] is not None and r[3] >= since)
            }
            prop_pairs_stmt = (
                select(ScheduleProposalORM.user_id, ScheduleProposalORM.roadmap_id)
                .distinct()
                .where(*proposal_conditions)
            )
            for p_user_id, p_roadmap_id in (
                await self._session.execute(prop_pairs_stmt)
            ).fetchall():
                active_users.add(p_user_id)
                active_roadmaps.add(p_roadmap_id)
            active_users_count = len(active_users)
            total_roadmaps_count = len(active_roadmaps)

        return SystemProposalQualitySignalsDTO(
            total_proposals=int(row[0] or 0),
            applied_proposals=int(row[1] or 0),
            discarded_proposals=int(row[2] or 0),
            draft_proposals=int(row[3] or 0),
            edited_proposals=int(row[4] or 0),
            total_user_edits=int(row[5] or 0),
            active_users_count=active_users_count,
            total_roadmaps_count=total_roadmaps_count,
            roadmap_ids=scoped_roadmap_ids,
        )


def _planning_quality_telemetry_factory_impl(
    session: AsyncSession,
) -> PlanningQualityTelemetryPort:
    return PlanningQualityTelemetryAdapter(session)


register_planning_quality_telemetry_factory(_planning_quality_telemetry_factory_impl)

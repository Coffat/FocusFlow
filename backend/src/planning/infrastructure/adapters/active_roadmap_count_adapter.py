"""Batch ACTIVE-roadmap counts for the Admin user list (UC-26)."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.planning.infrastructure.orm.planning_orm import RoadmapORM
from src.planning.public_api import (
    ActiveRoadmapCountQueryPort,
    register_active_roadmap_count_factory,
)


class ActiveRoadmapCountAdapter(ActiveRoadmapCountQueryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def count_active_roadmaps_by_user(self, user_ids: Sequence[UUID]) -> dict[UUID, int]:
        if not user_ids:
            return {}
        stmt = (
            select(RoadmapORM.user_id, func.count(RoadmapORM.id))
            .where(RoadmapORM.user_id.in_(list(user_ids)), RoadmapORM.status == "ACTIVE")
            .group_by(RoadmapORM.user_id)
        )
        rows = (await self._session.execute(stmt)).all()
        return {uid: int(n) for uid, n in rows}


def _factory(session: AsyncSession) -> ActiveRoadmapCountQueryPort:
    return ActiveRoadmapCountAdapter(session)


register_active_roadmap_count_factory(_factory)

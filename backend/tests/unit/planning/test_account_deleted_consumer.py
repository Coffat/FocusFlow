from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from src.planning.application.use_cases.account_deleted_outbox_consumer import (
    HandleAccountDeletedEventUseCase,
)
from src.planning.domain.models.roadmap import RoadmapStatus

NOW = datetime(2026, 12, 3, tzinfo=UTC)


class _Obj(SimpleNamespace):
    def archive(self, now):  # noqa: ANN001, ANN201
        self.status, self.archived_at = RoadmapStatus.ARCHIVED, now


class RoadmapRepo:
    def __init__(self, roadmaps):  # noqa: ANN001
        self.roadmaps, self.saved = roadmaps, []

    async def list_by_user_id(self, uid, **kw):  # noqa: ANN001, ANN003, ANN201
        return self.roadmaps

    async def save(self, r):  # noqa: ANN001, ANN201
        self.saved.append(r)
        return r


class GoalRepo:
    def __init__(self, goal) -> None:  # noqa: ANN001
        self.goal, self.saved = goal, 0

    async def get_by_id(self, gid):  # noqa: ANN001, ANN201
        return self.goal

    async def save(self, g):  # noqa: ANN001, ANN201
        self.saved += 1


class Outbox:
    def __init__(self) -> None:
        self.done: set = set()

    async def is_event_processed(self, eid, name):  # noqa: ANN001, ANN201
        return (eid, name) in self.done

    async def mark_event_processed(self, eid, name):  # noqa: ANN001, ANN201
        self.done.add((eid, name))


class Uow:
    async def __aenter__(self):  # noqa: ANN204
        return self

    async def __aexit__(self, *a):  # noqa: ANN002, ANN204
        return False

    async def commit(self) -> None: ...


def test_archives_open_roadmaps_once() -> None:
    open_r = _Obj(status=RoadmapStatus.ACTIVE, goal_id=uuid4())
    done_r = _Obj(status=RoadmapStatus.COMPLETED, goal_id=uuid4())
    goal = _Obj(status="ACTIVE")
    goal.archive = lambda now: setattr(goal, "status", "ARCHIVED")  # type: ignore[method-assign]
    goals, roadmaps, outbox = GoalRepo(goal), RoadmapRepo([open_r, done_r]), Outbox()
    uc = HandleAccountDeletedEventUseCase(
        goal_repo=goals,
        roadmap_repo=roadmaps,
        outbox_repo=outbox,
        uow=Uow(),  # type: ignore[arg-type]
    )
    eid, uid = uuid4(), uuid4()
    assert asyncio.run(uc.execute(event_id=eid, user_id=uid, now=NOW)) == 1
    assert open_r.status == RoadmapStatus.ARCHIVED and done_r.status == RoadmapStatus.COMPLETED
    assert goals.saved == 1 and goal.status == "ARCHIVED"
    assert asyncio.run(uc.execute(event_id=eid, user_id=uid, now=NOW)) == 0  # idempotent

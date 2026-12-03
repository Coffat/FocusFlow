"""Unit tests for Planning EDF Tier Downgrade Outbox Consumer (UC-ACC-10, BR-DOWN-01, BR-DOWN-02)."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from uuid6 import uuid7

from src.evaluation.public_api import ScheduleChangeLogEntryDTO
from src.planning.application.use_cases import HandleUserDowngradedToFreeEventUseCase
from src.planning.domain.models.roadmap import (
    Roadmap,
    RoadmapStatus,
    select_roadmaps_to_pause_for_edf,
)
from src.planning.infrastructure.repositories.planning_repositories import (
    SqlAlchemyRoadmapRepository,
)
from src.planning.presentation import tasks as planning_tasks
from src.shared_kernel.infrastructure.outbox.relay import get_registered_outbox_handlers


class _FakeUoW:
    def __init__(self) -> None:
        self.commits = 0

    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(self, *args: Any) -> None:
        del args

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        pass

    def collect_events_from(self, *args: Any) -> None:
        del args


class _FakeRoadmapRepo:
    def __init__(self, roadmaps: Sequence[Roadmap]) -> None:
        self.by_id: dict[UUID, Roadmap] = {r.id: r for r in roadmaps}
        self.saved: list[Roadmap] = []
        self.list_calls: list[dict[str, Any]] = []

    async def save(self, roadmap: Roadmap) -> Roadmap:
        self.by_id[roadmap.id] = roadmap
        self.saved.append(roadmap)
        return roadmap

    async def get_by_id(self, roadmap_id: UUID) -> Roadmap | None:
        return self.by_id.get(roadmap_id)

    async def get_by_id_for_user(
        self,
        roadmap_id: UUID,
        user_id: UUID,
        *,
        for_update: bool = False,
    ) -> Roadmap | None:
        del for_update
        roadmap = self.by_id.get(roadmap_id)
        if roadmap is None or roadmap.user_id != user_id:
            return None
        return roadmap

    async def list_by_user_id(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        for_update: bool = False,
    ) -> list[Roadmap]:
        self.list_calls.append({"user_id": user_id, "status": status, "for_update": for_update})
        items = [r for r in self.by_id.values() if r.user_id == user_id]
        if status is not None:
            normalized = status.strip().upper()
            items = [r for r in items if r.status.value == normalized]
        return items

    async def count_active_by_user_id(
        self,
        user_id: UUID,
        *,
        exclude_roadmap_id: UUID | None = None,
    ) -> int:
        return sum(
            1
            for r in self.by_id.values()
            if r.user_id == user_id
            and r.status == RoadmapStatus.ACTIVE
            and r.id != exclude_roadmap_id
        )


class _FakeOutboxRepo:
    def __init__(self) -> None:
        self.processed: set[tuple[UUID, str]] = set()

    async def add_events(self, events: Sequence[Any]) -> None:
        del events

    async def is_event_processed(self, event_id: UUID, consumer_name: str) -> bool:
        return (event_id, consumer_name) in self.processed

    async def mark_event_processed(self, event_id: UUID, consumer_name: str) -> None:
        self.processed.add((event_id, consumer_name))


class _RecordingChangeLogPort:
    def __init__(self) -> None:
        self.logs: list[dict[str, Any]] = []

    async def log_schedule_change(self, **kwargs: Any) -> ScheduleChangeLogEntryDTO:
        return await self.record_change_log(**kwargs)

    async def record_change_log(
        self,
        *,
        roadmap_id: UUID,
        trigger_type: str = "AI_REPLAN",
        schedule_id: UUID | None = None,
        task_id: UUID | None = None,
        reason: str | None = None,
        affected_tasks_count: int = 1,
        total_shifted_minutes: int = 0,
        diff_payload: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> ScheduleChangeLogEntryDTO:
        self.logs.append(
            {
                "roadmap_id": roadmap_id,
                "trigger_type": trigger_type,
                "schedule_id": schedule_id,
                "task_id": task_id,
                "reason": reason,
                "affected_tasks_count": affected_tasks_count,
                "total_shifted_minutes": total_shifted_minutes,
                "diff_payload": dict(diff_payload or {}),
                "now": now,
            }
        )
        return ScheduleChangeLogEntryDTO(
            id=uuid7(),
            roadmap_id=roadmap_id,
            schedule_id=schedule_id,
            task_id=task_id,
            trigger_type=trigger_type,
            reason=reason,
            affected_tasks_count=affected_tasks_count,
            total_shifted_minutes=total_shifted_minutes,
            diff_payload=dict(diff_payload or {}),
            created_at=now,
        )


def _make_roadmap(
    *,
    user_id: UUID,
    title: str,
    status: RoadmapStatus = RoadmapStatus.ACTIVE,
    target_date: date | None = None,
    last_study_activity_at: datetime | None = None,
    created_at: datetime | None = None,
    weekly_reschedule_used: int = 1,
    roadmap_id: UUID | None = None,
) -> Roadmap:
    ts = created_at or datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
    return Roadmap(
        id=roadmap_id or uuid7(),
        user_id=user_id,
        goal_id=uuid7(),
        title=title,
        status=status,
        start_date=date(2026, 10, 1) if target_date is not None else None,
        target_date=target_date,
        weekly_reschedule_budget=3,
        weekly_reschedule_used=weekly_reschedule_used,
        last_study_activity_at=last_study_activity_at,
        created_at=ts,
        updated_at=ts,
    )


# =============================================================================
# 1. Pure Domain EDF Ranking & Repository Mapping
# =============================================================================


def test_select_roadmaps_to_pause_for_edf_ordering_and_tie_breakers() -> None:
    user_id = uuid7()
    base_created = datetime(2026, 11, 1, 10, 0, tzinfo=UTC)

    # 1. Earliest deadline (kept #1)
    rm_earliest = _make_roadmap(
        user_id=user_id,
        title="Earliest Deadline",
        target_date=date(2026, 12, 1),
        last_study_activity_at=None,
        created_at=base_created,
    )
    # 2. Same deadline 2026-12-15, MORE recent study activity (kept #2)
    rm_tie_recent = _make_roadmap(
        user_id=user_id,
        title="Mid Deadline Recent Activity",
        target_date=date(2026, 12, 15),
        last_study_activity_at=datetime(2026, 11, 26, 18, 0, tzinfo=UTC),
        created_at=base_created,
    )
    # 3. Same deadline 2026-12-15, OLDER study activity (kept #3)
    rm_tie_older = _make_roadmap(
        user_id=user_id,
        title="Mid Deadline Older Activity",
        target_date=date(2026, 12, 15),
        last_study_activity_at=datetime(2026, 11, 20, 18, 0, tzinfo=UTC),
        created_at=base_created,
    )
    # 4. Same deadline 2026-12-15, NO study activity (paused #1)
    rm_tie_no_activity = _make_roadmap(
        user_id=user_id,
        title="Mid Deadline No Activity",
        target_date=date(2026, 12, 15),
        last_study_activity_at=None,
        created_at=datetime(2026, 11, 27, 10, 0, tzinfo=UTC),
    )
    # 5. No target_date, newer created_at (paused #2)
    rm_no_deadline_newer = _make_roadmap(
        user_id=user_id,
        title="No Deadline Newer",
        target_date=None,
        last_study_activity_at=datetime(2026, 11, 27, 12, 0, tzinfo=UTC),
        created_at=datetime(2026, 11, 10, 10, 0, tzinfo=UTC),
    )
    # 6. No target_date, no activity, deterministic ID tie-break (paused #3 & #4)
    id_low = UUID("00000000-0000-7000-8000-000000000001")
    id_high = UUID("00000000-0000-7000-8000-000000000002")
    rm_det_low = _make_roadmap(
        user_id=user_id,
        title="Deterministic Low ID",
        target_date=None,
        last_study_activity_at=None,
        created_at=base_created,
        roadmap_id=id_low,
    )
    rm_det_high = _make_roadmap(
        user_id=user_id,
        title="Deterministic High ID",
        target_date=None,
        last_study_activity_at=None,
        created_at=base_created,
        roadmap_id=id_high,
    )

    shuffled = [
        rm_det_high,
        rm_no_deadline_newer,
        rm_tie_older,
        rm_tie_no_activity,
        rm_det_low,
        rm_earliest,
        rm_tie_recent,
    ]
    to_pause = select_roadmaps_to_pause_for_edf(shuffled, max_active=3)
    assert [r.title for r in to_pause] == [
        "Mid Deadline No Activity",
        "No Deadline Newer",
        "Deterministic Low ID",
        "Deterministic High ID",
    ]

    # Secondary tie-breaker: created_at DESC then str(id) ASC when target_date & activity match
    same_deadline = date(2026, 12, 20)
    rm_older_created = _make_roadmap(
        user_id=user_id,
        title="Older Created",
        target_date=same_deadline,
        last_study_activity_at=None,
        created_at=datetime(2026, 11, 1, 8, 0, tzinfo=UTC),
        roadmap_id=id_low,
    )
    rm_newer_created = _make_roadmap(
        user_id=user_id,
        title="Newer Created",
        target_date=same_deadline,
        last_study_activity_at=None,
        created_at=datetime(2026, 11, 5, 8, 0, tzinfo=UTC),
        roadmap_id=id_high,
    )
    paused_tie = select_roadmaps_to_pause_for_edf(
        [rm_older_created, rm_newer_created],
        max_active=1,
    )
    assert [r.id for r in paused_tie] == [rm_older_created.id]


def test_sqlalchemy_roadmap_repository_maps_last_study_activity_at() -> None:
    activity_ts = datetime(2026, 11, 26, 15, 30, tzinfo=UTC)
    now = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)
    fake_row = SimpleNamespace(
        id=uuid7(),
        user_id=uuid7(),
        goal_id=uuid7(),
        title="Mapped Roadmap",
        description=None,
        status="ACTIVE",
        start_date=date(2026, 11, 1),
        target_date=date(2026, 12, 31),
        weekly_reschedule_budget=3,
        weekly_reschedule_used=1,
        budget_week_start=None,
        last_study_activity_at=activity_ts,
        planning_metadata={},
        created_at=now,
        updated_at=now,
    )
    mapped = SqlAlchemyRoadmapRepository._to_domain(fake_row)  # type: ignore[arg-type]
    assert mapped.last_study_activity_at == activity_ts


# =============================================================================
# 2. Use Case: HandleUserDowngradedToFreeEventUseCase
# =============================================================================


@pytest.mark.asyncio
async def test_downgrade_with_three_or_fewer_active_roadmaps_pauses_zero_and_marks_processed() -> (
    None
):
    user_id = uuid7()
    rms = [
        _make_roadmap(user_id=user_id, title=f"RM-{i}", target_date=date(2026, 12, i + 1))
        for i in range(3)
    ]
    roadmap_repo = _FakeRoadmapRepo(rms)
    outbox_repo = _FakeOutboxRepo()
    uow = _FakeUoW()
    change_log_port = _RecordingChangeLogPort()

    uc = HandleUserDowngradedToFreeEventUseCase(
        roadmap_repo=roadmap_repo,
        outbox_repo=outbox_repo,
        uow=uow,  # type: ignore[arg-type]
        schedule_change_log_port=change_log_port,  # type: ignore[arg-type]
    )

    event_id = uuid7()
    paused_count = await uc.execute(event_id=event_id, user_id=user_id, max_active_roadmaps=3)

    assert paused_count == 0
    assert all(r.status == RoadmapStatus.ACTIVE for r in roadmap_repo.by_id.values())
    assert roadmap_repo.saved == []
    assert change_log_port.logs == []
    assert (event_id, HandleUserDowngradedToFreeEventUseCase.CONSUMER_NAME) in outbox_repo.processed
    assert uow.commits == 1
    assert roadmap_repo.list_calls == [{"user_id": user_id, "status": "ACTIVE", "for_update": True}]


@pytest.mark.asyncio
async def test_downgrade_five_active_roadmaps_pauses_two_lowest_priority_preserving_budget() -> (
    None
):
    user_id = uuid7()
    other_user_id = uuid7()
    now = datetime(2026, 11, 27, 14, 0, tzinfo=UTC)
    expired_at = datetime(2026, 11, 27, 13, 59, tzinfo=UTC)

    rm_keep_1 = _make_roadmap(
        user_id=user_id,
        title="Keep 1 - Earliest",
        target_date=date(2026, 12, 5),
        weekly_reschedule_used=2,
    )
    rm_keep_2 = _make_roadmap(
        user_id=user_id,
        title="Keep 2 - Second Earliest",
        target_date=date(2026, 12, 10),
        weekly_reschedule_used=1,
    )
    rm_keep_3 = _make_roadmap(
        user_id=user_id,
        title="Keep 3 - Tie Recent Activity",
        target_date=date(2026, 12, 20),
        last_study_activity_at=datetime(2026, 11, 26, 20, 0, tzinfo=UTC),
        weekly_reschedule_used=0,
    )
    rm_pause_1 = _make_roadmap(
        user_id=user_id,
        title="Pause 1 - Tie Older Activity",
        target_date=date(2026, 12, 20),
        last_study_activity_at=datetime(2026, 11, 15, 20, 0, tzinfo=UTC),
        weekly_reschedule_used=2,
    )
    rm_pause_2 = _make_roadmap(
        user_id=user_id,
        title="Pause 2 - No Target Date",
        target_date=None,
        last_study_activity_at=datetime(2026, 11, 27, 12, 0, tzinfo=UTC),
        weekly_reschedule_used=1,
    )
    # Non-active and other-user roadmaps must remain untouched
    rm_already_paused = _make_roadmap(
        user_id=user_id,
        title="Already Paused",
        status=RoadmapStatus.PAUSED,
        target_date=date(2026, 12, 1),
    )
    rm_foreign = _make_roadmap(
        user_id=other_user_id,
        title="Foreign Active",
        status=RoadmapStatus.ACTIVE,
        target_date=None,
    )

    roadmap_repo = _FakeRoadmapRepo(
        [
            rm_pause_2,
            rm_keep_3,
            rm_pause_1,
            rm_keep_1,
            rm_keep_2,
            rm_already_paused,
            rm_foreign,
        ]
    )
    outbox_repo = _FakeOutboxRepo()
    uow = _FakeUoW()
    change_log_port = _RecordingChangeLogPort()

    uc = HandleUserDowngradedToFreeEventUseCase(
        roadmap_repo=roadmap_repo,
        outbox_repo=outbox_repo,
        uow=uow,  # type: ignore[arg-type]
        schedule_change_log_port=change_log_port,  # type: ignore[arg-type]
    )

    event_id = uuid7()
    paused_count = await uc.execute(
        event_id=event_id,
        user_id=user_id,
        max_active_roadmaps=3,
        expired_at=expired_at,
        now=now,
    )

    assert paused_count == 2
    assert roadmap_repo.by_id[rm_keep_1.id].status == RoadmapStatus.ACTIVE
    assert roadmap_repo.by_id[rm_keep_2.id].status == RoadmapStatus.ACTIVE
    assert roadmap_repo.by_id[rm_keep_3.id].status == RoadmapStatus.ACTIVE
    assert roadmap_repo.by_id[rm_pause_1.id].status == RoadmapStatus.PAUSED
    assert roadmap_repo.by_id[rm_pause_2.id].status == RoadmapStatus.PAUSED
    assert roadmap_repo.by_id[rm_foreign.id].status == RoadmapStatus.ACTIVE

    # BUSR-07: reschedule_count / weekly_reschedule_used must NOT be incremented
    assert roadmap_repo.by_id[rm_pause_1.id].weekly_reschedule_used == 2
    assert roadmap_repo.by_id[rm_pause_2.id].weekly_reschedule_used == 1

    # Change logs recorded for each paused roadmap
    assert len(change_log_port.logs) == 2
    logged_ids = {entry["roadmap_id"] for entry in change_log_port.logs}
    assert logged_ids == {rm_pause_1.id, rm_pause_2.id}
    for entry in change_log_port.logs:
        assert entry["trigger_type"] == "TIER_DOWNGRADE_EDF"
        assert entry["diff_payload"]["reason"] == "premium_expired_edf"
        assert entry["diff_payload"]["counts_toward_budget"] is False
        assert entry["diff_payload"]["max_active_roadmaps"] == 3
        assert entry["diff_payload"]["expired_at"] == expired_at.isoformat()


@pytest.mark.asyncio
async def test_downgrade_consumer_is_idempotent_on_duplicate_event_id() -> None:
    user_id = uuid7()
    rms = [
        _make_roadmap(user_id=user_id, title=f"RM-{i}", target_date=date(2026, 12, i + 1))
        for i in range(4)
    ]
    roadmap_repo = _FakeRoadmapRepo(rms)
    outbox_repo = _FakeOutboxRepo()
    uow = _FakeUoW()

    uc = HandleUserDowngradedToFreeEventUseCase(
        roadmap_repo=roadmap_repo,
        outbox_repo=outbox_repo,
        uow=uow,  # type: ignore[arg-type]
    )

    event_id = uuid7()
    first = await uc.execute(event_id=event_id, user_id=user_id, max_active_roadmaps=3)
    assert first == 1
    assert uow.commits == 1

    # Even if another roadmap becomes ACTIVE later, replaying the same event_id is a strict no-op
    rms[3].status = RoadmapStatus.ACTIVE
    second = await uc.execute(event_id=event_id, user_id=user_id, max_active_roadmaps=3)
    assert second == 0
    assert rms[3].status == RoadmapStatus.ACTIVE
    assert uow.commits == 1


# =============================================================================
# 3. Presentation: Outbox Handler Registration & Fallback Polling
# =============================================================================


@pytest.mark.asyncio
async def test_poll_planning_outbox_events_processes_user_downgraded_and_registers_handler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handlers = get_registered_outbox_handlers()
    assert "UserDowngradedToFreeEvent" in handlers
    assert any(
        name == "planning.user_downgraded_dispatch"
        for name, _ in handlers["UserDowngradedToFreeEvent"]
    )

    user_id = uuid7()
    event_id = uuid7()
    expired_iso = "2026-11-27T14:00:00+00:00"
    executed_calls: list[tuple[UUID, UUID, int, datetime | None]] = []

    class _FakeOutboxRepoForPoll:
        def __init__(self, session: Any) -> None:
            del session

        async def list_unprocessed_events(
            self,
            *,
            event_type: str,
            consumer_name: str,
            limit: int = 50,
        ) -> list[Any]:
            del consumer_name, limit
            if event_type == "UserDowngradedToFreeEvent":
                return [
                    SimpleNamespace(
                        id=event_id,
                        payload={
                            "user_id": str(user_id),
                            "max_active_roadmaps": 3,
                            "expired_at": expired_iso,
                        },
                    )
                ]
            return []

    class _FakeDowngradeUseCase:
        async def execute(
            self,
            *,
            event_id: UUID,
            user_id: UUID,
            max_active_roadmaps: int = 3,
            expired_at: datetime | None = None,
        ) -> int:
            executed_calls.append((event_id, user_id, max_active_roadmaps, expired_at))
            return 2

    @asynccontextmanager
    async def _fake_session_factory() -> Any:
        yield object()

    monkeypatch.setattr(planning_tasks, "async_session_factory", _fake_session_factory)
    monkeypatch.setattr(planning_tasks, "SqlAlchemyOutboxRepository", _FakeOutboxRepoForPoll)
    monkeypatch.setattr(
        planning_tasks,
        "get_handle_user_downgraded_to_free_event_use_case",
        lambda **kwargs: _FakeDowngradeUseCase(),
    )
    monkeypatch.setattr(
        planning_tasks,
        "get_planning_schedule_change_log_port",
        lambda session: None,
    )

    processed = await planning_tasks.poll_planning_outbox_events(batch_size=25)
    assert processed == 1
    assert executed_calls == [(event_id, user_id, 3, datetime(2026, 11, 27, 14, 0, tzinfo=UTC))]

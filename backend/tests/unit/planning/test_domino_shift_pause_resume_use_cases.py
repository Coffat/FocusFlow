"""Unit tests for PauseRoadmapUseCase, ResumeRoadmapUseCase, DominoShiftOrchestrator, and Auto-Resume cron (UC-22)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi import FastAPI
from uuid6 import uuid7

from src.account.public_api import (
    AvailabilitySnapshotDTO,
    CalendarBusyIntervalDTO,
    CalendarConnectionSnapshotDTO,
    UserSnapshotDTO,
)
from src.evaluation.public_api import (
    DominoShiftMode,
    PauseRecordDTO,
    ScheduleChangeLogEntryDTO,
)
from src.execution.public_api import (
    DominoTaskScheduleUpdateDTO,
    ExistingScheduledTaskDTO,
    ExistingTaskDependencyDTO,
)
from src.planning.application.services.domino_shift_orchestrator import DominoShiftOrchestrator
from src.planning.application.use_cases.roadmap_management_use_cases import (
    PauseRoadmapUseCase,
    ResumeRoadmapUseCase,
)
from src.planning.domain.exceptions.planning_exceptions import (
    ActiveStudySessionBlocksPauseError,
    InvalidRoadmapStateTransitionError,
    PlanningDomainError,
    SoftOverflowConfirmationRequiredError,
)
from src.planning.domain.models.goal import Goal, GoalStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.models.schedule import OfficialSchedule
from src.planning.domain.models.schedule_block import ScheduleBlock
from src.planning.presentation import deps as planning_deps
from src.planning.presentation import tasks as planning_tasks
from src.planning.presentation.routers import roadmaps_router


class _FakeUoW:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        del exc, tb
        if exc_type is not None:
            self.rollbacks += 1

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class _FakeGoalRepo:
    def __init__(self, goals: Sequence[Goal] = ()) -> None:
        self.by_id: dict[UUID, Goal] = {g.id: g for g in goals}

    async def save(self, goal: Goal) -> Goal:
        self.by_id[goal.id] = goal
        return goal

    async def get_by_id(self, goal_id: UUID) -> Goal | None:
        return self.by_id.get(goal_id)

    async def get_by_id_for_user(self, goal_id: UUID, user_id: UUID) -> Goal | None:
        g = self.by_id.get(goal_id)
        return g if g is not None and g.user_id == user_id else None

    async def list_by_user_id(self, user_id: UUID) -> list[Goal]:
        return [g for g in self.by_id.values() if g.user_id == user_id]


class _FakeRoadmapRepo:
    def __init__(self, roadmaps: Sequence[Roadmap]) -> None:
        self.by_id: dict[UUID, Roadmap] = {r.id: r for r in roadmaps}

    async def save(self, roadmap: Roadmap) -> Roadmap:
        self.by_id[roadmap.id] = roadmap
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
        r = self.by_id.get(roadmap_id)
        return r if r is not None and r.user_id == user_id else None

    async def list_by_user_id(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        for_update: bool = False,
    ) -> list[Roadmap]:
        del for_update
        items = [r for r in self.by_id.values() if r.user_id == user_id]
        if status is not None:
            items = [r for r in items if r.status.value == status.strip().upper()]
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


class _FakeScheduleRepo:
    def __init__(self, schedules: Sequence[OfficialSchedule] = ()) -> None:
        self.by_roadmap_id: dict[UUID, OfficialSchedule] = {s.roadmap_id: s for s in schedules}

    async def save(self, schedule: OfficialSchedule) -> OfficialSchedule:
        self.by_roadmap_id[schedule.roadmap_id] = schedule
        return schedule

    async def get_by_roadmap_id(
        self,
        roadmap_id: UUID,
        *,
        for_update: bool = False,
    ) -> OfficialSchedule | None:
        del for_update
        return self.by_roadmap_id.get(roadmap_id)


class _FakeBlockRepo:
    def __init__(self, blocks: Sequence[ScheduleBlock] = ()) -> None:
        self.by_id: dict[UUID, ScheduleBlock] = {b.id: b for b in blocks}

    async def get_by_id(self, block_id: UUID) -> ScheduleBlock | None:
        return self.by_id.get(block_id)

    async def get_by_schedule_id(
        self,
        official_schedule_id: UUID,
        sync_status_in: list[str] | None = None,
        *,
        for_update: bool = False,
    ) -> list[ScheduleBlock]:
        del for_update
        return [
            b
            for b in self.by_id.values()
            if b.official_schedule_id == official_schedule_id
            and (sync_status_in is None or b.sync_status in sync_status_in)
        ]

    async def list_by_roadmap_ids(
        self,
        roadmap_ids: Sequence[UUID],
        *,
        for_update: bool = False,
    ) -> list[ScheduleBlock]:
        del for_update
        rset = set(roadmap_ids)
        return [b for b in self.by_id.values() if b.roadmap_id in rset]

    async def get_by_external_event_id(self, external_event_id: str) -> ScheduleBlock | None:
        del external_event_id
        return None

    async def save(self, block: ScheduleBlock) -> ScheduleBlock:
        self.by_id[block.id] = block
        return block

    async def save_all(self, blocks: list[ScheduleBlock]) -> list[ScheduleBlock]:
        for b in blocks:
            self.by_id[b.id] = b
        return blocks


class _FakeExecutionSyncPort:
    def __init__(
        self,
        tasks: Sequence[ExistingScheduledTaskDTO] = (),
        dependencies: Sequence[ExistingTaskDependencyDTO] = (),
        *,
        active_session_roadmaps: set[UUID] | None = None,
    ) -> None:
        self.tasks: dict[UUID, ExistingScheduledTaskDTO] = {t.task_id: t for t in tasks}
        self.dependencies = list(dependencies)
        self.active_session_roadmaps = set(active_session_roadmaps or ())
        self.applied_updates: list[list[DominoTaskScheduleUpdateDTO]] = []

    async def get_tasks_for_roadmaps(
        self,
        roadmap_ids: Sequence[UUID],
        *,
        roadmap_target_dates: Mapping[UUID, date | None] | None = None,
    ) -> list[ExistingScheduledTaskDTO]:
        del roadmap_target_dates
        rset = set(roadmap_ids)
        return [t for t in self.tasks.values() if t.roadmap_id in rset]

    async def get_task_dependencies_for_roadmap(
        self,
        roadmap_id: UUID,
    ) -> list[ExistingTaskDependencyDTO]:
        del roadmap_id
        return list(self.dependencies)

    async def get_active_roadmaps_tasks(
        self,
        user_id: UUID,
        exclude_roadmap_id: UUID | None = None,
        *,
        active_roadmap_ids: Sequence[UUID] | None = None,
        roadmap_target_dates: Mapping[UUID, date | None] | None = None,
    ) -> list[ExistingScheduledTaskDTO]:
        del user_id, active_roadmap_ids, roadmap_target_dates
        return [t for t in self.tasks.values() if t.roadmap_id != exclude_roadmap_id]

    async def apply_domino_task_schedule_updates(
        self,
        *,
        roadmap_id: UUID,
        updates: Sequence[DominoTaskScheduleUpdateDTO],
        now: datetime,
    ) -> int:
        del now
        self.applied_updates.append(list(updates))
        count = 0
        for upd in updates:
            existing = self.tasks.get(upd.task_id)
            if existing is None or existing.roadmap_id != roadmap_id:
                continue
            self.tasks[upd.task_id] = ExistingScheduledTaskDTO(
                task_id=existing.task_id,
                roadmap_id=existing.roadmap_id,
                milestone_id=existing.milestone_id,
                title=existing.title,
                estimated_minutes=existing.estimated_minutes,
                scheduled_date=upd.scheduled_date,
                scheduled_start=upd.scheduled_start,
                scheduled_end=upd.scheduled_end,
                status=existing.status,
                roadmap_target_date=existing.roadmap_target_date,
            )
            count += 1
        return count

    async def has_active_study_session(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID | None = None,
    ) -> bool:
        del user_id
        if roadmap_id is None:
            return bool(self.active_session_roadmaps)
        return roadmap_id in self.active_session_roadmaps


class _FakeAvailabilityPort:
    def __init__(self, snapshot: AvailabilitySnapshotDTO | None) -> None:
        self._snapshot = snapshot

    async def get_active_availability(self, user_id: UUID) -> AvailabilitySnapshotDTO | None:
        del user_id
        return self._snapshot


class _FakeCalendarPort:
    def __init__(
        self,
        *,
        connected: bool = False,
        busy_intervals: Sequence[CalendarBusyIntervalDTO] = (),
    ) -> None:
        self._connected = connected
        self._busy = list(busy_intervals)

    async def get_connection_snapshot(
        self,
        user_id: UUID,
        provider: str = "GOOGLE",
    ) -> CalendarConnectionSnapshotDTO | None:
        if not self._connected or provider != "GOOGLE":
            return None
        return CalendarConnectionSnapshotDTO(
            user_id=user_id,
            provider="GOOGLE",
            external_calendar_id="primary",
            source_calendars=("primary",),
            is_active=True,
            sync_status="SYNCED",
            last_synced_at="2026-06-01T00:00:00+00:00",
        )

    async def get_free_busy_intervals(
        self,
        *,
        user_id: UUID,
        time_min: datetime,
        time_max: datetime,
        provider: str = "GOOGLE",
    ) -> list[CalendarBusyIntervalDTO]:
        del user_id, time_min, time_max, provider
        return list(self._busy)


class _FakeUserQueryPort:
    def __init__(self, users: dict[UUID, UserSnapshotDTO]) -> None:
        self.users = users

    async def get_user_by_id(self, user_id: UUID) -> UserSnapshotDTO | None:
        return self.users.get(user_id)


class _InMemoryPauseRecordPort:
    def __init__(self, initial: Sequence[PauseRecordDTO] = ()) -> None:
        self.records: list[PauseRecordDTO] = list(initial)

    async def get_active_pause(self, roadmap_id: UUID) -> PauseRecordDTO | None:
        for rec in reversed(self.records):
            if rec.roadmap_id == roadmap_id and rec.status == "ACTIVE":
                return rec
        return None

    async def list_active_pauses(self) -> list[PauseRecordDTO]:
        return [r for r in self.records if r.status == "ACTIVE"]

    async def create_active_pause(
        self,
        *,
        roadmap_id: UUID,
        pause_start_date: date,
        pause_end_date: date | None = None,
        reason: str | None = None,
        now: datetime | None = None,
    ) -> PauseRecordDTO:
        eff_end = pause_end_date or pause_start_date
        dto = PauseRecordDTO(
            id=uuid7(),
            roadmap_id=roadmap_id,
            pause_start_date=pause_start_date,
            pause_end_date=eff_end,
            shifted_days=(eff_end - pause_start_date).days + 1,
            reason=reason,
            status="ACTIVE",
            created_at=now,
            updated_at=now,
        )
        self.records.append(dto)
        return dto

    async def complete_active_pause(
        self,
        *,
        roadmap_id: UUID,
        actual_end_date: date,
        shifted_days: int | None = None,
        now: datetime | None = None,
    ) -> PauseRecordDTO | None:
        del shifted_days
        for idx in range(len(self.records) - 1, -1, -1):
            rec = self.records[idx]
            if rec.roadmap_id == roadmap_id and rec.status == "ACTIVE":
                if actual_end_date < rec.pause_start_date:
                    updated = PauseRecordDTO(
                        id=rec.id,
                        roadmap_id=rec.roadmap_id,
                        pause_start_date=rec.pause_start_date,
                        pause_end_date=rec.pause_end_date,
                        shifted_days=rec.shifted_days,
                        reason=rec.reason,
                        status="CANCELLED",
                        created_at=rec.created_at,
                        updated_at=now,
                    )
                else:
                    updated = PauseRecordDTO(
                        id=rec.id,
                        roadmap_id=rec.roadmap_id,
                        pause_start_date=rec.pause_start_date,
                        pause_end_date=actual_end_date,
                        shifted_days=(actual_end_date - rec.pause_start_date).days + 1,
                        reason=rec.reason,
                        status="COMPLETED",
                        created_at=rec.created_at,
                        updated_at=now,
                    )
                self.records[idx] = updated
                return updated
        return None


class _RecordingChangeLogPort:
    def __init__(self) -> None:
        self.logs: list[dict[str, Any]] = []

    async def log_schedule_change(self, **kwargs: Any) -> ScheduleChangeLogEntryDTO:
        self.logs.append(dict(kwargs))
        return ScheduleChangeLogEntryDTO(
            id=uuid7(),
            roadmap_id=kwargs["roadmap_id"],
            schedule_id=kwargs.get("schedule_id"),
            task_id=kwargs.get("task_id"),
            trigger_type=kwargs.get("trigger_type", "DOMINO_SHIFT"),
            reason=kwargs.get("reason"),
            affected_tasks_count=int(kwargs.get("affected_tasks_count", 0)),
            total_shifted_minutes=int(kwargs.get("total_shifted_minutes", 0)),
            diff_payload=dict(kwargs.get("diff_payload") or {}),
            created_at=kwargs.get("now"),
            counts_toward_budget=bool(kwargs.get("counts_toward_budget", True)),
            disruption_category=kwargs.get("disruption_category"),
        )

    async def record_change_log(self, **kwargs: Any) -> ScheduleChangeLogEntryDTO:
        return await self.log_schedule_change(**kwargs)


def _make_user(
    user_id: UUID,
    *,
    timezone: str = "Asia/Ho_Chi_Minh",
    tier: str = "FREE",
) -> UserSnapshotDTO:
    return UserSnapshotDTO(
        id=user_id,
        email="learner@focusflow.vn",
        full_name="Domino Learner",
        role="LEARNER",
        tier=tier,
        is_locked=False,
        timezone=timezone,
    )


def _make_roadmap(
    *,
    user_id: UUID,
    goal_id: UUID | None = None,
    status: RoadmapStatus = RoadmapStatus.ACTIVE,
    start_date: date = date(2026, 6, 1),
    target_date: date | None = date(2026, 6, 10),
    now: datetime | None = None,
) -> Roadmap:
    ts = now or datetime(2026, 6, 1, 2, 0, tzinfo=UTC)
    return Roadmap(
        id=uuid7(),
        user_id=user_id,
        goal_id=goal_id or uuid7(),
        title="Domino Shift Roadmap",
        status=status,
        start_date=start_date,
        target_date=target_date,
        weekly_reschedule_budget=3,
        weekly_reschedule_used=1,
        created_at=ts,
        updated_at=ts,
    )


@pytest.mark.asyncio
async def test_pause_rejects_past_start_date_active_session_and_non_active_status() -> None:
    user_id = uuid7()
    now_utc = datetime(2026, 6, 1, 18, 0, tzinfo=UTC)  # 2026-06-02 01:00 in Asia/Ho_Chi_Minh
    rm_active = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE)
    rm_paused = _make_roadmap(user_id=user_id, status=RoadmapStatus.PAUSED)
    rm_init = _make_roadmap(user_id=user_id, status=RoadmapStatus.INITIALIZED)

    user_port = _FakeUserQueryPort({user_id: _make_user(user_id, timezone="Asia/Ho_Chi_Minh")})
    exec_port = _FakeExecutionSyncPort(active_session_roadmaps={rm_active.id})
    uow = _FakeUoW()

    uc = PauseRoadmapUseCase(
        roadmap_repo=_FakeRoadmapRepo([rm_active, rm_paused, rm_init]),
        schedule_repo=_FakeScheduleRepo(),
        uow=uow,  # type: ignore[arg-type]
        user_query_port=user_port,  # type: ignore[arg-type]
        execution_sync_port=exec_port,  # type: ignore[arg-type]
    )

    # 1. Timezone boundary: 2026-06-01 is yesterday in Asia/Ho_Chi_Minh at 18:00 UTC -> INVALID_PAUSE_DATE_RANGE
    with pytest.raises(PlanningDomainError) as exc_past:
        await uc.execute(
            user_id=user_id,
            roadmap_id=rm_active.id,
            pause_start_date=date(2026, 6, 1),
            pause_end_date=date(2026, 6, 3),
            now=now_utc,
        )
    assert exc_past.value.code == "INVALID_PAUSE_DATE_RANGE"

    # 2. Active IN_PROGRESS StudySession blocks Pause -> 409 ACTIVE_STUDY_SESSION_BLOCKS_PAUSE
    with pytest.raises(ActiveStudySessionBlocksPauseError) as exc_sess:
        await uc.execute(
            user_id=user_id,
            roadmap_id=rm_active.id,
            pause_start_date=date(2026, 6, 2),
            pause_end_date=date(2026, 6, 4),
            now=now_utc,
        )
    assert exc_sess.value.code == "ACTIVE_STUDY_SESSION_BLOCKS_PAUSE"

    # 3. Non-ACTIVE roadmaps (PAUSED / INITIALIZED) cannot be paused -> 422 INVALID_ROADMAP_STATE_TRANSITION
    exec_port.active_session_roadmaps.clear()
    for invalid_rm in (rm_paused, rm_init):
        with pytest.raises(InvalidRoadmapStateTransitionError):
            await uc.execute(
                user_id=user_id,
                roadmap_id=invalid_rm.id,
                pause_start_date=date(2026, 6, 2),
                now=now_utc,
            )

    assert uow.commits == 0


@pytest.mark.asyncio
async def test_resume_rejects_active_and_initialized_roadmaps_preventing_double_shift() -> None:
    user_id = uuid7()
    now_utc = datetime(2026, 6, 5, 3, 0, tzinfo=UTC)
    rm_active = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE)
    rm_init = _make_roadmap(user_id=user_id, status=RoadmapStatus.INITIALIZED)
    exec_port = _FakeExecutionSyncPort()
    uow = _FakeUoW()

    uc = ResumeRoadmapUseCase(
        goal_repo=_FakeGoalRepo(),
        roadmap_repo=_FakeRoadmapRepo([rm_active, rm_init]),
        schedule_repo=_FakeScheduleRepo(),
        uow=uow,  # type: ignore[arg-type]
        execution_sync_port=exec_port,  # type: ignore[arg-type]
        user_query_port=_FakeUserQueryPort({user_id: _make_user(user_id)}),  # type: ignore[arg-type]
    )

    for non_paused in (rm_active, rm_init):
        with pytest.raises(InvalidRoadmapStateTransitionError) as exc:
            await uc.execute(user_id=user_id, roadmap_id=non_paused.id, now=now_utc)
        assert exc.value.code == "INVALID_ROADMAP_STATE_TRANSITION"

    assert exec_port.applied_updates == []
    assert uow.commits == 0


@pytest.mark.asyncio
async def test_pause_and_resume_soft_overflow_two_step_confirmation_via_http_api() -> None:
    user_id = uuid7()
    rm = _make_roadmap(
        user_id=user_id,
        status=RoadmapStatus.ACTIVE,
        start_date=date(2026, 6, 1),
        target_date=date(2026, 6, 30),
    )
    sched = OfficialSchedule(
        id=uuid7(),
        roadmap_id=rm.id,
        total_sessions=1,
        total_planned_minutes=80,
        daily_workload_cap_minutes=180,
        activated_at=datetime(2026, 6, 1, 0, 0, tzinfo=UTC),
        created_at=datetime(2026, 6, 1, 0, 0, tzinfo=UTC),
        updated_at=datetime(2026, 6, 1, 0, 0, tzinfo=UTC),
    )
    # 80-minute task inside 60-minute Mode B slots (19:00-20:00) -> 20m Soft Overflow (<= 30m)
    today = date.today()
    pause_start = today + timedelta(days=2)
    pause_end = today + timedelta(days=3)
    task_id = uuid7()
    orig_start = datetime(
        pause_start.year, pause_start.month, pause_start.day, 12, 0, tzinfo=UTC
    )  # 19:00 +07
    orig_end = orig_start + timedelta(minutes=80)
    task = ExistingScheduledTaskDTO(
        task_id=task_id,
        roadmap_id=rm.id,
        milestone_id=uuid7(),
        title="Deep Dive 80m",
        estimated_minutes=80,
        scheduled_date=pause_start,
        scheduled_start=orig_start,
        scheduled_end=orig_end,
        status="TODO",
    )
    blk = ScheduleBlock(
        id=uuid7(),
        roadmap_id=rm.id,
        official_schedule_id=sched.id,
        task_id=task_id,
        sequence_in_task=1,
        block_date=pause_start,
        start_time=orig_start,
        end_time=orig_end,
        scheduled_duration_minutes=80,
        status="PLANNED",
        sync_status="SYNCED",
    )

    # Every day has 19:00-20:00 (60m) slot -> 80m block ALWAYS needs 20m Soft Overflow
    narrow_slots = tuple(
        {
            "day_of_week": d,
            "start_time": "19:00",
            "end_time": "20:00",
            "end_day_offset": 0,
            "is_active": True,
        }
        for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    )
    avail_port = _FakeAvailabilityPort(
        AvailabilitySnapshotDTO(
            user_id=user_id,
            mode="MODE_B",
            daily_cap_minutes=120,
            weekly_capacity_minutes=420,
            availability_slots=narrow_slots,
            is_persisted=True,
        )
    )
    roadmap_repo = _FakeRoadmapRepo([rm])
    schedule_repo = _FakeScheduleRepo([sched])
    block_repo = _FakeBlockRepo([blk])
    exec_port = _FakeExecutionSyncPort([task])
    pause_port = _InMemoryPauseRecordPort()
    change_log_port = _RecordingChangeLogPort()
    user_port = _FakeUserQueryPort({user_id: _make_user(user_id)})
    uow = _FakeUoW()

    def _pause_uc() -> PauseRoadmapUseCase:
        return PauseRoadmapUseCase(
            roadmap_repo=roadmap_repo,
            schedule_repo=schedule_repo,
            uow=uow,  # type: ignore[arg-type]
            schedule_change_log_port=change_log_port,  # type: ignore[arg-type]
            pause_record_port=pause_port,  # type: ignore[arg-type]
            user_query_port=user_port,  # type: ignore[arg-type]
            execution_sync_port=exec_port,  # type: ignore[arg-type]
            block_repo=block_repo,
            availability_query_port=avail_port,  # type: ignore[arg-type]
        )

    def _resume_uc() -> ResumeRoadmapUseCase:
        return ResumeRoadmapUseCase(
            goal_repo=_FakeGoalRepo(),
            roadmap_repo=roadmap_repo,
            schedule_repo=schedule_repo,
            uow=uow,  # type: ignore[arg-type]
            execution_sync_port=exec_port,  # type: ignore[arg-type]
            block_repo=block_repo,
            user_query_port=user_port,  # type: ignore[arg-type]
            schedule_change_log_port=change_log_port,  # type: ignore[arg-type]
            pause_record_port=pause_port,  # type: ignore[arg-type]
            availability_query_port=avail_port,  # type: ignore[arg-type]
        )

    app = FastAPI()
    app.include_router(roadmaps_router)
    app.dependency_overrides[planning_deps.get_current_learner_id] = lambda: user_id
    app.dependency_overrides[planning_deps.get_pause_roadmap_use_case] = _pause_uc
    app.dependency_overrides[planning_deps.get_resume_roadmap_use_case] = _resume_uc

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Step 1: Pause without confirmation -> 409 SOFT_OVERFLOW_CONFIRMATION_REQUIRED + warnings
        r1 = await client.post(
            f"/api/v1/roadmaps/{rm.id}/pause",
            json={
                "pause_start_date": pause_start.isoformat(),
                "pause_end_date": pause_end.isoformat(),
                "confirm_soft_overflow": False,
            },
        )
        assert r1.status_code == 409, r1.text
        b1 = r1.json()
        assert b1["code"] == "SOFT_OVERFLOW_CONFIRMATION_REQUIRED"
        assert b1["overflow_minutes"] == 20
        assert len(b1["soft_overflow_warnings"]) == 1
        assert b1["soft_overflow_warnings"][0]["overflow_minutes"] == 20
        assert roadmap_repo.by_id[rm.id].status == RoadmapStatus.ACTIVE
        assert uow.commits == 0

        # Step 2: Pause with confirm_soft_overflow=True -> 200 OK
        r2 = await client.post(
            f"/api/v1/roadmaps/{rm.id}/pause",
            json={
                "pause_start_date": pause_start.isoformat(),
                "pause_end_date": pause_end.isoformat(),
                "confirm_soft_overflow": True,
            },
        )
        assert r2.status_code == 200, r2.text
        b2 = r2.json()
        assert b2["status"] == "PAUSED"
        assert b2["domino_shift_summary"]["mode"] == "PAUSE"
        assert b2["domino_shift_summary"]["soft_overflow_applied"] is True
        assert b2["domino_shift_summary"]["affected_tasks_count"] == 1
        assert b2["domino_shift_summary"]["total_shifted_minutes"] == 80
        # M2: external calendar not connected -> sync_status stays SYNCED
        assert block_repo.by_id[blk.id].sync_status == "SYNCED"

        # Step 3: Resume without confirmation -> 409 SOFT_OVERFLOW_CONFIRMATION_REQUIRED
        r3 = await client.post(
            f"/api/v1/roadmaps/{rm.id}/resume",
            json={"confirm_soft_overflow": False},
        )
        assert r3.status_code == 409, r3.text
        assert r3.json()["code"] == "SOFT_OVERFLOW_CONFIRMATION_REQUIRED"
        assert len(r3.json()["soft_overflow_warnings"]) == 1

        # Step 4: Resume with confirm_soft_overflow=True -> 200 OK
        r4 = await client.post(
            f"/api/v1/roadmaps/{rm.id}/resume",
            json={"confirm_soft_overflow": True},
        )
        assert r4.status_code == 200, r4.text
        b4 = r4.json()
        assert b4["status"] == "ACTIVE"
        assert b4["domino_shift_summary"]["mode"] == "EARLY_RESUME"
        assert b4["domino_shift_summary"]["soft_overflow_applied"] is True


@pytest.mark.asyncio
async def test_pause_preserves_target_date_emits_deadline_exceeded_and_marks_pending_sync_only_when_connected() -> (
    None
):
    user_id = uuid7()
    goal_id = uuid7()
    orig_target = date(2026, 6, 3)
    now_utc = datetime(2026, 6, 1, 2, 0, tzinfo=UTC)  # 09:00 +07 on 2026-06-01

    goal = Goal(
        id=goal_id,
        user_id=user_id,
        title="Tight Deadline Goal",
        target_date=orig_target,
        status=GoalStatus.ACTIVE,
        created_at=now_utc,
        updated_at=now_utc,
    )
    rm = _make_roadmap(
        user_id=user_id,
        goal_id=goal_id,
        status=RoadmapStatus.ACTIVE,
        start_date=date(2026, 6, 1),
        target_date=orig_target,
        now=now_utc,
    )
    sched = OfficialSchedule(
        id=uuid7(),
        roadmap_id=rm.id,
        total_sessions=1,
        total_planned_minutes=60,
        daily_workload_cap_minutes=120,
        activated_at=now_utc,
        created_at=now_utc,
        updated_at=now_utc,
    )
    task_id = uuid7()
    t_start = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)
    t_end = datetime(2026, 6, 1, 13, 0, tzinfo=UTC)
    task = ExistingScheduledTaskDTO(
        task_id=task_id,
        roadmap_id=rm.id,
        milestone_id=uuid7(),
        title="Final Exam Prep",
        estimated_minutes=60,
        scheduled_date=date(2026, 6, 1),
        scheduled_start=t_start,
        scheduled_end=t_end,
        status="TODO",
    )
    blk = ScheduleBlock(
        id=uuid7(),
        roadmap_id=rm.id,
        official_schedule_id=sched.id,
        task_id=task_id,
        sequence_in_task=1,
        block_date=date(2026, 6, 1),
        start_time=t_start,
        end_time=t_end,
        scheduled_duration_minutes=60,
        status="PLANNED",
        sync_status="SYNCED",
    )

    avail_port = _FakeAvailabilityPort(
        AvailabilitySnapshotDTO(
            user_id=user_id,
            mode="MODE_A",
            daily_cap_minutes=120,
            weekly_capacity_minutes=840,
            daily_quota_minutes=dict.fromkeys(
                ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"), 120
            ),
            is_persisted=True,
        )
    )
    cal_port = _FakeCalendarPort(connected=True)
    block_repo = _FakeBlockRepo([blk])
    change_log_port = _RecordingChangeLogPort()
    pause_port = _InMemoryPauseRecordPort()

    uc = PauseRoadmapUseCase(
        roadmap_repo=_FakeRoadmapRepo([rm]),
        schedule_repo=_FakeScheduleRepo([sched]),
        uow=_FakeUoW(),  # type: ignore[arg-type]
        schedule_change_log_port=change_log_port,  # type: ignore[arg-type]
        pause_record_port=pause_port,  # type: ignore[arg-type]
        user_query_port=_FakeUserQueryPort({user_id: _make_user(user_id)}),  # type: ignore[arg-type]
        execution_sync_port=_FakeExecutionSyncPort([task]),  # type: ignore[arg-type]
        block_repo=block_repo,
        availability_query_port=avail_port,  # type: ignore[arg-type]
        calendar_connection_query_port=cal_port,  # type: ignore[arg-type]
    )

    result = await uc.execute_with_summary(
        user_id=user_id,
        roadmap_id=rm.id,
        pause_start_date=date(2026, 6, 1),
        pause_end_date=date(2026, 6, 5),
        now=now_utc,
    )

    # Decision #2: target_date strictly preserved while warning deadline_exceeded=True
    assert result.roadmap.target_date == orig_target
    assert goal.target_date == orig_target
    assert result.summary.deadline_exceeded is True
    assert result.summary.projected_end_date == date(2026, 6, 6)
    assert result.summary.affected_tasks_count == 1
    assert result.summary.total_shifted_minutes == 60
    # M2: external calendar connected -> PENDING_SYNC set
    assert block_repo.by_id[blk.id].sync_status == "PENDING_SYNC"
    # H3: counts_toward_budget=False explicitly passed
    assert change_log_port.logs[-1]["trigger_type"] == "DOMINO_SHIFT"
    assert change_log_port.logs[-1]["counts_toward_budget"] is False
    assert change_log_port.logs[-1]["disruption_category"] == "LEGITIMATE_EXTERNAL_CALENDAR"
    assert result.roadmap.weekly_reschedule_used == 1


@pytest.mark.asyncio
async def test_auto_resume_expired_paused_roadmaps_cron_happy_tier_cap_and_soft_overflow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 2026-06-05 18:00 UTC -> 2026-06-06 01:00 in Asia/Ho_Chi_Minh (+07)
    #                     -> 2026-06-05 14:00 in America/New_York (-04)
    cron_now = datetime(2026, 6, 5, 18, 0, tzinfo=UTC)

    user_ok = uuid7()
    user_cap = uuid7()
    user_overflow = uuid7()
    user_not_due = uuid7()

    rm_ok = _make_roadmap(user_id=user_ok, status=RoadmapStatus.PAUSED, now=cron_now)
    # user_cap already has 3 ACTIVE roadmaps (FREE cap = 3)
    rm_cap_active = [
        _make_roadmap(user_id=user_cap, status=RoadmapStatus.ACTIVE, now=cron_now) for _ in range(3)
    ]
    rm_cap_paused = _make_roadmap(user_id=user_cap, status=RoadmapStatus.PAUSED, now=cron_now)
    rm_overflow = _make_roadmap(user_id=user_overflow, status=RoadmapStatus.PAUSED, now=cron_now)
    rm_not_due = _make_roadmap(user_id=user_not_due, status=RoadmapStatus.PAUSED, now=cron_now)

    # All pause records end on 2026-06-05:
    # - In Asia/Ho_Chi_Minh, local today is 2026-06-06 > 2026-06-05 -> EXPIRED
    # - In America/New_York, local today is 2026-06-05 <= 2026-06-05 -> NOT EXPIRED YET
    pause_port = _InMemoryPauseRecordPort(
        [
            PauseRecordDTO(
                id=uuid7(),
                roadmap_id=rm_cap_paused.id,
                pause_start_date=date(2026, 6, 3),
                pause_end_date=date(2026, 6, 5),
                shifted_days=3,
                reason="Cap test",
                status="ACTIVE",
            ),
            PauseRecordDTO(
                id=uuid7(),
                roadmap_id=rm_overflow.id,
                pause_start_date=date(2026, 6, 3),
                pause_end_date=date(2026, 6, 5),
                shifted_days=3,
                reason="Overflow test",
                status="ACTIVE",
            ),
            PauseRecordDTO(
                id=uuid7(),
                roadmap_id=rm_not_due.id,
                pause_start_date=date(2026, 6, 3),
                pause_end_date=date(2026, 6, 5),
                shifted_days=3,
                reason="NY still on June 5",
                status="ACTIVE",
            ),
            PauseRecordDTO(
                id=uuid7(),
                roadmap_id=rm_ok.id,
                pause_start_date=date(2026, 6, 3),
                pause_end_date=date(2026, 6, 5),
                shifted_days=3,
                reason="Happy path",
                status="ACTIVE",
            ),
        ]
    )

    roadmap_repo = _FakeRoadmapRepo([rm_ok, rm_cap_paused, *rm_cap_active, rm_overflow, rm_not_due])
    user_port = _FakeUserQueryPort(
        {
            user_ok: _make_user(user_ok, timezone="Asia/Ho_Chi_Minh", tier="FREE"),
            user_cap: _make_user(user_cap, timezone="Asia/Ho_Chi_Minh", tier="FREE"),
            user_overflow: _make_user(user_overflow, timezone="Asia/Ho_Chi_Minh", tier="FREE"),
            user_not_due: _make_user(user_not_due, timezone="America/New_York", tier="FREE"),
        }
    )

    # Setup overflow task for user_overflow (80m in 60m Mode B slot)
    t_ov_id = uuid7()
    t_ov_start = datetime(2026, 6, 6, 12, 0, tzinfo=UTC)
    t_ov_end = t_ov_start + timedelta(minutes=80)
    exec_port = _FakeExecutionSyncPort(
        tasks=[
            ExistingScheduledTaskDTO(
                task_id=t_ov_id,
                roadmap_id=rm_overflow.id,
                milestone_id=uuid7(),
                title="Overflow Task",
                estimated_minutes=80,
                scheduled_date=date(2026, 6, 6),
                scheduled_start=t_ov_start,
                scheduled_end=t_ov_end,
                status="TODO",
            )
        ]
    )

    narrow_slots = tuple(
        {
            "day_of_week": d,
            "start_time": "19:00",
            "end_time": "20:00",
            "end_day_offset": 0,
            "is_active": True,
        }
        for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    )

    class _PerUserAvailabilityPort:
        async def get_active_availability(self, user_id: UUID) -> AvailabilitySnapshotDTO:
            if user_id == user_overflow:
                return AvailabilitySnapshotDTO(
                    user_id=user_id,
                    mode="MODE_B",
                    daily_cap_minutes=120,
                    weekly_capacity_minutes=420,
                    availability_slots=narrow_slots,
                    is_persisted=True,
                )
            return AvailabilitySnapshotDTO(
                user_id=user_id,
                mode="MODE_A",
                daily_cap_minutes=120,
                weekly_capacity_minutes=840,
                is_persisted=True,
            )

    class _DummySession:
        def __init__(self) -> None:
            self.rolled_back = 0

        async def rollback(self) -> None:
            self.rolled_back += 1

    @asynccontextmanager
    async def _fake_session_factory() -> Any:
        yield _DummySession()

    change_log_port = _RecordingChangeLogPort()
    goal_repo = _FakeGoalRepo()
    schedule_repo = _FakeScheduleRepo()
    block_repo = _FakeBlockRepo()
    avail_port = _PerUserAvailabilityPort()

    monkeypatch.setattr(planning_tasks, "create_pause_record_port", lambda _s: pause_port)
    monkeypatch.setattr(planning_tasks, "get_planning_pause_record_port", lambda _s: pause_port)
    monkeypatch.setattr(planning_tasks, "get_roadmap_repository", lambda _s: roadmap_repo)
    monkeypatch.setattr(planning_tasks, "get_planning_user_query_port", lambda _s: user_port)
    monkeypatch.setattr(planning_tasks, "get_goal_repository", lambda _s: goal_repo)
    monkeypatch.setattr(
        planning_tasks, "get_official_schedule_repository", lambda _s: schedule_repo
    )
    monkeypatch.setattr(planning_tasks, "get_planning_uow", lambda _s: _FakeUoW())
    monkeypatch.setattr(planning_tasks, "get_planning_execution_sync_port", lambda _s: exec_port)
    monkeypatch.setattr(planning_tasks, "get_schedule_block_repository", lambda _s: block_repo)
    monkeypatch.setattr(
        planning_tasks, "get_planning_schedule_change_log_port", lambda _s: change_log_port
    )
    monkeypatch.setattr(
        planning_tasks, "get_planning_availability_query_port", lambda _s: avail_port
    )
    monkeypatch.setattr(
        planning_tasks, "get_planning_calendar_connection_query_port", lambda _s: None
    )

    resumed_count = await planning_tasks.auto_resume_expired_paused_roadmaps(
        session_factory=_fake_session_factory,  # type: ignore[arg-type]
        now=cron_now,
    )

    # Only rm_ok should have resumed cleanly; others skipped gracefully without crashing cron
    assert resumed_count == 1
    assert roadmap_repo.by_id[rm_ok.id].status == RoadmapStatus.ACTIVE
    assert roadmap_repo.by_id[rm_cap_paused.id].status == RoadmapStatus.PAUSED
    assert roadmap_repo.by_id[rm_overflow.id].status == RoadmapStatus.PAUSED
    assert roadmap_repo.by_id[rm_not_due.id].status == RoadmapStatus.PAUSED
    assert any(r.roadmap_id == rm_ok.id and r.status == "COMPLETED" for r in pause_port.records)


def test_soft_overflow_exception_stores_warnings_list() -> None:
    warnings = [
        {
            "task_index": 0,
            "task_title": "T",
            "scheduled_date": "2026-06-01",
            "overflow_minutes": 15,
            "message": "m",
        }
    ]
    err = SoftOverflowConfirmationRequiredError(overflow_minutes=15, warnings=warnings)
    assert err.overflow_minutes == 15
    assert err.warnings == warnings


_EVENING_SLOTS = tuple(
    {
        "day_of_week": day,
        "start_time": "18:00",
        "end_time": "20:00",
        "end_day_offset": 0,
        "is_active": True,
    }
    for day in ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
)


async def _resume_blocks(
    *,
    mode: DominoShiftMode,
    now_local: datetime,
    block_starts: Sequence[datetime],
    fixed_slots: bool,
) -> list[ScheduleBlock]:
    """Run a resume through the real orchestrator + engine; returns the persisted 30-minute blocks."""
    user_id = uuid7()
    today = now_local.date()
    rm = _make_roadmap(user_id=user_id, status=RoadmapStatus.PAUSED, target_date=None)
    blocks = [
        ScheduleBlock(
            id=uuid7(),
            roadmap_id=rm.id,
            task_id=uuid7(),
            block_date=start.date(),
            start_time=start.astimezone(UTC),
            end_time=(start + timedelta(minutes=30)).astimezone(UTC),
            scheduled_duration_minutes=30,
        )
        for start in block_starts
    ]
    availability = (
        _FakeAvailabilityPort(
            AvailabilitySnapshotDTO(
                user_id=user_id,
                mode="MODE_B",
                daily_cap_minutes=120,
                weekly_capacity_minutes=840,
                availability_slots=_EVENING_SLOTS,
            )
        )
        if fixed_slots
        else None
    )
    repo = _FakeBlockRepo(blocks)
    await DominoShiftOrchestrator(
        block_repo=repo,  # type: ignore[arg-type]
        availability_query_port=availability,  # type: ignore[arg-type]
    ).execute(
        user_id=user_id,
        roadmap=rm,
        schedule=None,
        other_active_roadmaps=(),
        mode=mode,
        pause_start_date=today - timedelta(days=1),
        pause_end_date=today - timedelta(days=1),
        current_local_date=today,
        user_timezone="Asia/Ho_Chi_Minh",
        confirm_soft_overflow=False,
        effective_now=now_local.astimezone(UTC),
    )
    return [repo.by_id[b.id] for b in blocks]


def _vn(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))


@pytest.mark.asyncio
@pytest.mark.parametrize("fixed_slots", [True, False])
async def test_early_resume_after_todays_window_never_schedules_into_the_past(
    fixed_slots: bool,
) -> None:
    # UAT 23/12/2026 (P21-P25): resuming at 22:11 put sessions at 18:00 the same evening.
    blocks = await _resume_blocks(
        mode="EARLY_RESUME",
        now_local=_vn(23, 22, 11),
        block_starts=[_vn(30, 18), _vn(30, 18, 30)],
        fixed_slots=fixed_slots,
    )
    assert [b.block_date for b in blocks] == [date(2026, 12, 24)] * 2
    assert all(b.start_time > _vn(23, 22, 11) for b in blocks)


@pytest.mark.asyncio
async def test_early_resume_inside_todays_window_uses_only_the_remaining_time() -> None:
    blocks = await _resume_blocks(
        mode="EARLY_RESUME",
        now_local=_vn(23, 18, 30),
        block_starts=[_vn(30, 18), _vn(30, 18, 30), _vn(30, 19)],
        fixed_slots=True,
    )
    # 15 minutes of lead time, then two sessions fit before 20:00; the third goes to tomorrow.
    assert [b.start_time for b in blocks] == [_vn(23, 18, 45), _vn(23, 19, 15), _vn(24, 18)]


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["ON_TIME_RESUME", "LATE_RESUME"])
async def test_resume_moves_todays_elapsed_block_but_keeps_the_upcoming_one(
    mode: DominoShiftMode,
) -> None:
    elapsed, upcoming = await _resume_blocks(
        mode=mode,
        now_local=_vn(23, 18, 40),
        block_starts=[_vn(23, 18), _vn(23, 19, 30)],
        fixed_slots=True,
    )
    assert elapsed.start_time == _vn(23, 18, 55)
    assert upcoming.start_time == _vn(23, 19, 30)

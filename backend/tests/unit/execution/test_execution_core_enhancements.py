from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from uuid6 import uuid7

from src.account.public_api import (
    ExternalCalendarBusyBlockDTO,
    UserSnapshotDTO,
    WeeklyAvailabilitySnapshotDTO,
    WeeklyAvailabilityWindowDTO,
)
from src.execution.application.use_cases.task_use_cases import (
    BatchMoveToBacklogUseCase,
    GetWeeklyScheduleUseCase,
    ListTasksUseCase,
)
from src.execution.domain.exceptions.execution_exceptions import TaskNotFoundError
from src.execution.domain.models.task import Task, TaskDependency, TaskStatus
from src.execution.infrastructure.adapters.execution_dashboard_adapter import (
    ExecutionDashboardAdapter,
)
from src.execution.presentation.deps import (
    get_batch_move_to_backlog_use_case,
    get_current_execution_learner_id,
    get_list_tasks_use_case,
    get_weekly_schedule_use_case,
)
from src.execution.presentation.routers import tasks_router
from src.execution.public_api import (
    EvidenceSessionItemDTO,
    EvidenceTimelineDTO,
    ExecutionDashboardPort,
    ExecutionDashboardQueryPort,
    WeeklyCheckinSummaryDTO,
)
from src.planning.public_api import (
    ExecutionWeekScheduleBlockDTO,
    ManualSlotValidationResultDTO,
    MilestoneExecutionContextDTO,
    RoadmapExecutionContextDTO,
)
from src.shared_kernel.domain.exceptions import DomainError
from tests.unit.execution.test_execution_use_cases import (
    FakeChangeLogPort,
    FakeTaskRepo,
    FakeUow,
    FakeUserQueryPort,
)


class _MultiRoadmapPlanningBridge:
    """Planning bridge supporting multiple roadmaps, ownership checks, and weekly blocks."""

    def __init__(
        self,
        *,
        roadmaps: list[RoadmapExecutionContextDTO],
        blocks: list[ExecutionWeekScheduleBlockDTO] | None = None,
        milestones: dict[UUID, MilestoneExecutionContextDTO] | None = None,
    ) -> None:
        self.roadmaps = roadmaps
        self.blocks = blocks or []
        self.milestones = milestones or {}
        self.synced_calls: list[dict[str, Any]] = []

    async def get_user_roadmaps_context(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
    ) -> list[RoadmapExecutionContextDTO]:
        matched = [r for r in self.roadmaps if r.user_id == user_id]
        if roadmap_id is not None:
            matched = [r for r in matched if r.roadmap_id == roadmap_id]
        return matched

    async def get_roadmaps_context_by_ids(
        self,
        roadmap_ids: Sequence[UUID],
    ) -> dict[UUID, RoadmapExecutionContextDTO]:
        rset = set(roadmap_ids)
        return {r.roadmap_id: r for r in self.roadmaps if r.roadmap_id in rset}

    async def reset_weekly_reschedule_budgets(
        self, roadmap_ids: Sequence[UUID], current_monday: date, now: datetime
    ) -> int:
        del roadmap_ids, current_monday, now
        return 0

    async def get_milestone_sequences(self, roadmap_ids: Sequence[UUID]) -> dict[UUID, int]:
        rset = set(roadmap_ids)
        return {
            mid: ctx.sequence_order
            for mid, ctx in self.milestones.items()
            if ctx.roadmap_id in rset
        }

    async def get_milestones_context(
        self, roadmap_ids: Sequence[UUID]
    ) -> dict[UUID, MilestoneExecutionContextDTO]:
        rset = set(roadmap_ids)
        return {mid: ctx for mid, ctx in self.milestones.items() if ctx.roadmap_id in rset}

    async def verify_milestone_in_roadmap(
        self, user_id: UUID, roadmap_id: UUID, milestone_id: UUID
    ) -> bool:
        del milestone_id
        return any(r.user_id == user_id and r.roadmap_id == roadmap_id for r in self.roadmaps)

    async def get_week_schedule_blocks(
        self, user_id: UUID, start_date: date, end_date: date
    ) -> list[ExecutionWeekScheduleBlockDTO]:
        owned_ids = {r.roadmap_id for r in self.roadmaps if r.user_id == user_id}
        return [
            b
            for b in self.blocks
            if b.roadmap_id in owned_ids and start_date <= b.block_date <= end_date
        ]

    async def verify_roadmap_writable(self, user_id: UUID, roadmap_id: UUID) -> date | None:
        for r in self.roadmaps:
            if r.roadmap_id == roadmap_id and r.user_id == user_id:
                if r.status in ("COMPLETED", "ARCHIVED"):
                    raise DomainError("Roadmap is read-only.", code="ROADMAP_READ_ONLY")
                return r.target_date
        raise DomainError("Roadmap not found.", code="ROADMAP_NOT_FOUND")

    async def validate_manual_task_slot(self, **kwargs: Any) -> ManualSlotValidationResultDTO:
        del kwargs
        return ManualSlotValidationResultDTO(is_valid=True)

    async def sync_task_lifecycle_to_blocks(self, **kwargs: Any) -> None:
        self.synced_calls.append(kwargs)

    async def deduct_overdue_reschedule_budget(self, roadmap_id: UUID, now: datetime) -> int:
        del roadmap_id, now
        return 1

    async def record_study_activity_and_check_completion(
        self, roadmap_id: UUID, activity_at: datetime, all_tasks_completed: bool, now: datetime
    ) -> str:
        del roadmap_id, activity_at, all_tasks_completed, now
        return "ACTIVE"


class _FakeWeeklyAvailabilityPort:
    def __init__(self, snapshot: WeeklyAvailabilitySnapshotDTO) -> None:
        self.snapshot = snapshot
        self.calls: list[tuple[UUID, date, date]] = []

    async def get_weekly_availability_snapshot(
        self,
        user_id: UUID,
        week_start: date,
        week_end: date,
    ) -> WeeklyAvailabilitySnapshotDTO:
        self.calls.append((user_id, week_start, week_end))
        return self.snapshot


def _make_roadmap_ctx(
    user_id: UUID,
    roadmap_id: UUID,
    title: str = "Roadmap A",
    status: str = "ACTIVE",
) -> RoadmapExecutionContextDTO:
    return RoadmapExecutionContextDTO(
        roadmap_id=roadmap_id,
        user_id=user_id,
        title=title,
        status=status,
        target_date=date(2026, 12, 31),
        official_schedule_id=uuid7(),
        weekly_reschedule_budget=3,
        weekly_reschedule_used=0,
        budget_week_start=None,
    )


# =============================================================================
# 1. GET /api/v1/tasks/schedule/week (availability, busy blocks, roadmap_id, IDOR)
# =============================================================================


@pytest.mark.asyncio
async def test_weekly_schedule_includes_availability_busy_blocks_and_filters_by_roadmap() -> None:
    now = datetime(2026, 11, 18, 9, 0, tzinfo=UTC)
    uid, other_uid = uuid7(), uuid7()
    rid_a, rid_b, other_rid = uuid7(), uuid7(), uuid7()
    mid_a, mid_b = uuid7(), uuid7()
    sched_a, sched_b = uuid7(), uuid7()
    week_start = date(2026, 11, 16)
    week_end = date(2026, 11, 22)

    task_a = Task(
        id=uuid7(),
        roadmap_id=rid_a,
        milestone_id=mid_a,
        title="FastAPI Routing",
        scheduled_date=date(2026, 11, 17),
        created_at=now,
        updated_at=now,
    )
    task_b = Task(
        id=uuid7(),
        roadmap_id=rid_b,
        milestone_id=mid_b,
        title="K8s Pods",
        scheduled_date=date(2026, 11, 18),
        created_at=now,
        updated_at=now,
    )
    block_a = ExecutionWeekScheduleBlockDTO(
        id=uuid7(),
        roadmap_id=rid_a,
        roadmap_title="Backend Python",
        roadmap_status="ACTIVE",
        official_schedule_id=sched_a,
        task_id=task_a.id,
        sequence_in_task=1,
        block_type="STUDY",
        block_date=date(2026, 11, 17),
        start_time=datetime(2026, 11, 17, 12, 0, tzinfo=UTC),
        end_time=datetime(2026, 11, 17, 13, 0, tzinfo=UTC),
        scheduled_duration_minutes=60,
        is_protected=False,
        status="PLANNED",
        sync_status="PENDING",
    )
    block_b = ExecutionWeekScheduleBlockDTO(
        id=uuid7(),
        roadmap_id=rid_b,
        roadmap_title="Kubernetes",
        roadmap_status="ACTIVE",
        official_schedule_id=sched_b,
        task_id=task_b.id,
        sequence_in_task=1,
        block_type="STUDY",
        block_date=date(2026, 11, 18),
        start_time=datetime(2026, 11, 18, 12, 0, tzinfo=UTC),
        end_time=datetime(2026, 11, 18, 13, 0, tzinfo=UTC),
        scheduled_duration_minutes=60,
        is_protected=False,
        status="PLANNED",
        sync_status="SYNCED",
    )

    bridge = _MultiRoadmapPlanningBridge(
        roadmaps=[
            _make_roadmap_ctx(uid, rid_a, "Backend Python"),
            _make_roadmap_ctx(uid, rid_b, "Kubernetes"),
            _make_roadmap_ctx(other_uid, other_rid, "Other User Roadmap"),
        ],
        blocks=[block_a, block_b],
    )
    avail_snapshot = WeeklyAvailabilitySnapshotDTO(
        user_id=uid,
        week_start=week_start,
        week_end=week_end,
        availability_mode="MODE_A",
        daily_capacity_minutes=120,
        daily_capacity_by_day={"monday": 120, "tuesday": 90},
        windows=(
            WeeklyAvailabilityWindowDTO(
                day_of_week=0,
                day_name="monday",
                start_time=time(19, 0),
                end_time=time(21, 0),
                energy_level="HIGH",
                end_day_offset=0,
                slot_type="ALLOWED",
            ),
        ),
        external_busy_blocks=(
            ExternalCalendarBusyBlockDTO(
                start_at=datetime(2026, 11, 17, 2, 0, tzinfo=UTC),
                end_at=datetime(2026, 11, 17, 3, 0, tzinfo=UTC),
                summary="Standup",
                source="GOOGLE_CALENDAR",
            ),
        ),
    )
    avail_port = _FakeWeeklyAvailabilityPort(avail_snapshot)
    uc = GetWeeklyScheduleUseCase(
        task_repo=FakeTaskRepo([task_a, task_b]),
        planning_bridge=bridge,
        weekly_availability_port=avail_port,
    )

    # All roadmaps
    full_dto = await uc.execute(user_id=uid, week_start=week_start, now=now)
    assert len(full_dto.items) == 2
    assert full_dto.availability_mode == "MODE_A"
    assert full_dto.daily_capacity_minutes == 120
    assert full_dto.daily_capacity_by_day == {"monday": 120, "tuesday": 90}
    assert len(full_dto.availability_windows) == 1
    assert full_dto.availability_windows[0].day_name == "monday"
    assert len(full_dto.external_busy_blocks) == 1
    assert full_dto.external_busy_blocks[0].summary == "Standup"

    # Filtered by roadmap_id
    filtered_dto = await uc.execute(user_id=uid, week_start=week_start, roadmap_id=rid_a, now=now)
    assert len(filtered_dto.items) == 1
    assert filtered_dto.items[0].roadmap_id == rid_a
    assert filtered_dto.availability_mode == "MODE_A"

    # Empty week still returns availability snapshot
    empty_week_dto = await uc.execute(user_id=uid, week_start=date(2026, 12, 7), now=now)
    assert empty_week_dto.items == ()
    assert empty_week_dto.availability_mode == "MODE_A"
    assert len(empty_week_dto.availability_windows) == 1

    # Backward compatibility: without weekly_availability_port
    uc_compat = GetWeeklyScheduleUseCase(
        task_repo=FakeTaskRepo([task_a]),
        planning_bridge=bridge,
    )
    compat_dto = await uc_compat.execute(user_id=uid, week_start=week_start, now=now)
    assert compat_dto.availability_mode is None
    assert compat_dto.daily_capacity_minutes is None
    assert compat_dto.daily_capacity_by_day == {}
    assert compat_dto.availability_windows == ()
    assert compat_dto.external_busy_blocks == ()

    # IDOR check: another user's roadmap_id -> 404
    with pytest.raises(TaskNotFoundError):
        await uc.execute(user_id=uid, week_start=week_start, roadmap_id=other_rid, now=now)

    # Router integration check
    app = FastAPI()
    app.include_router(tasks_router)
    app.dependency_overrides[get_current_execution_learner_id] = lambda: uid
    app.dependency_overrides[get_weekly_schedule_use_case] = lambda: uc
    client = TestClient(app)

    resp = client.get(
        "/api/v1/tasks/schedule/week",
        params={"week_start": week_start.isoformat(), "roadmap_id": str(rid_a)},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["roadmap_id"] == str(rid_a)
    assert body["availability_mode"] == "MODE_A"
    assert body["daily_capacity_minutes"] == 120
    assert body["daily_capacity_by_day"] == {"monday": 120, "tuesday": 90}
    assert body["availability_windows"][0]["start_time"] == "19:00:00"
    assert body["external_busy_blocks"][0]["summary"] == "Standup"

    idor_resp = client.get(
        "/api/v1/tasks/schedule/week",
        params={"week_start": week_start.isoformat(), "roadmap_id": str(other_rid)},
    )
    assert idor_resp.status_code == 404


# =============================================================================
# 2. GET /api/v1/tasks (filters + X-Total-Count header)
# =============================================================================


@pytest.mark.asyncio
async def test_list_tasks_filters_and_x_total_count_header() -> None:
    now = datetime(2026, 11, 18, 10, 0, tzinfo=UTC)
    uid, rid = uuid7(), uuid7()
    mid_1, mid_2 = uuid7(), uuid7()

    t_overdue_stalled = Task(
        id=uuid7(),
        roadmap_id=rid,
        milestone_id=mid_1,
        title="SQLAlchemy Async Deep Dive",
        description="Learn asyncpg session lifecycle",
        scheduled_date=date(2026, 11, 15),
        reschedule_count=3,
        status=TaskStatus.TODO,
        created_at=now,
        updated_at=now,
    )
    t_blocked = Task(
        id=uuid7(),
        roadmap_id=rid,
        milestone_id=mid_1,
        title="Repository Unit Tests",
        description="Write pytest fixtures for asyncpg",
        scheduled_date=date(2026, 11, 20),
        reschedule_count=0,
        status=TaskStatus.TODO,
        created_at=now,
        updated_at=now,
    )
    t_other_milestone = Task(
        id=uuid7(),
        roadmap_id=rid,
        milestone_id=mid_2,
        title="Docker Compose Setup",
        description="Configure postgres and redis",
        scheduled_date=date(2026, 11, 19),
        reschedule_count=0,
        status=TaskStatus.TODO,
        created_at=now,
        updated_at=now,
    )
    dep = TaskDependency(
        predecessor_id=t_overdue_stalled.id,
        successor_id=t_blocked.id,
        roadmap_id=rid,
        is_mandatory=True,
    )

    bridge = _MultiRoadmapPlanningBridge(roadmaps=[_make_roadmap_ctx(uid, rid)])
    user_port = FakeUserQueryPort(
        {
            uid: UserSnapshotDTO(
                id=uid,
                email="u@test.dev",
                full_name="Learner",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
                timezone="UTC",
            )
        }
    )
    uc = ListTasksUseCase(
        task_repo=FakeTaskRepo([t_overdue_stalled, t_blocked, t_other_milestone], [dep]),
        planning_bridge=bridge,
        user_query_port=user_port,
    )

    # Filter checks at use-case level
    assert [v.task.id for v in await uc.execute(user_id=uid, overdue_only=True, now=now)] == [
        t_overdue_stalled.id
    ]
    assert [v.task.id for v in await uc.execute(user_id=uid, stalled_only=True, now=now)] == [
        t_overdue_stalled.id
    ]
    assert [v.task.id for v in await uc.execute(user_id=uid, blocked_only=True, now=now)] == [
        t_blocked.id
    ]
    assert [v.task.id for v in await uc.execute(user_id=uid, milestone_id=mid_2, now=now)] == [
        t_other_milestone.id
    ]
    # Case-insensitive search across both title and description
    search_desc = await uc.execute(user_id=uid, search="ASYNCPG", now=now)
    assert {v.task.id for v in search_desc} == {t_overdue_stalled.id, t_blocked.id}

    search_title = await uc.execute(user_id=uid, search="docker", now=now)
    assert [v.task.id for v in search_title] == [t_other_milestone.id]

    # Router check: X-Total-Count reflects filtered total BEFORE offset/limit slicing
    app = FastAPI()
    app.include_router(tasks_router)
    app.dependency_overrides[get_current_execution_learner_id] = lambda: uid
    app.dependency_overrides[get_list_tasks_use_case] = lambda: uc
    client = TestClient(app)

    resp = client.get("/api/v1/tasks", params={"search": "asyncpg", "limit": 1, "offset": 0})
    assert resp.status_code == 200
    assert resp.headers["X-Total-Count"] == "2"
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1

    resp_blocked = client.get("/api/v1/tasks", params={"blocked_only": "true"})
    assert resp_blocked.status_code == 200
    assert resp_blocked.headers["X-Total-Count"] == "1"
    assert resp_blocked.json()[0]["id"] == str(t_blocked.id)


# =============================================================================
# 3. POST /api/v1/tasks/batch-backlog
# =============================================================================


@pytest.mark.asyncio
async def test_batch_move_to_backlog_skips_stalled_and_completed_and_enforces_idor() -> None:
    now = datetime(2026, 11, 18, 10, 0, tzinfo=UTC)
    uid, other_uid = uuid7(), uuid7()
    rid, other_rid = uuid7(), uuid7()
    mid = uuid7()

    t_valid = Task(
        id=uuid7(),
        roadmap_id=rid,
        milestone_id=mid,
        title="Valid Task",
        scheduled_date=date(2026, 11, 19),
        scheduled_start=datetime(2026, 11, 19, 10, 0, tzinfo=UTC),
        scheduled_end=datetime(2026, 11, 19, 11, 0, tzinfo=UTC),
        status=TaskStatus.TODO,
        created_at=now,
        updated_at=now,
    )
    t_stalled = Task(
        id=uuid7(),
        roadmap_id=rid,
        milestone_id=mid,
        title="Stalled Task",
        scheduled_date=date(2026, 11, 15),
        reschedule_count=3,
        status=TaskStatus.TODO,
        created_at=now,
        updated_at=now,
    )
    t_completed = Task(
        id=uuid7(),
        roadmap_id=rid,
        milestone_id=mid,
        title="Done Task",
        scheduled_date=date(2026, 11, 17),
        status=TaskStatus.COMPLETED,
        completed_at=now,
        created_at=now,
        updated_at=now,
    )
    t_other_user = Task(
        id=uuid7(),
        roadmap_id=other_rid,
        milestone_id=mid,
        title="Other User Task",
        scheduled_date=date(2026, 11, 19),
        status=TaskStatus.TODO,
        created_at=now,
        updated_at=now,
    )

    task_repo = FakeTaskRepo([t_valid, t_stalled, t_completed, t_other_user])
    bridge = _MultiRoadmapPlanningBridge(
        roadmaps=[
            _make_roadmap_ctx(uid, rid, "My Roadmap"),
            _make_roadmap_ctx(other_uid, other_rid, "Other Roadmap"),
        ]
    )
    change_log = FakeChangeLogPort()
    uow = FakeUow()
    uc = BatchMoveToBacklogUseCase(
        task_repo=task_repo,
        planning_bridge=bridge,
        schedule_change_log_port=change_log,
        uow=uow,
    )

    # IDOR check: batch containing another user's task fails atomically with TASK_NOT_FOUND (404)
    with pytest.raises(TaskNotFoundError):
        await uc.execute(user_id=uid, task_ids=[t_valid.id, t_other_user.id], now=now)
    assert t_valid.scheduled_date == date(2026, 11, 19)
    assert uow.committed is False

    # Normal batch: valid task moved; stalled & completed skipped with clear reasons
    result = await uc.execute(
        user_id=uid,
        task_ids=[t_valid.id, t_stalled.id, t_completed.id],
        allow_stalled_commitment=False,
        now=now,
    )
    assert uow.committed is True
    assert [v.task.id for v in result.moved_tasks] == [t_valid.id]
    assert t_valid.scheduled_date is None
    assert t_valid.scheduled_start is None
    assert t_valid.scheduled_end is None
    assert result.skipped_task_ids == (t_stalled.id, t_completed.id)
    assert "TASK_STALLED_INTERVENTION_REQUIRED" in result.skipped_reasons[str(t_stalled.id)]
    assert "INVALID_TASK_STATE" in result.skipped_reasons[str(t_completed.id)]
    assert len(bridge.synced_calls) == 1
    assert bridge.synced_calls[0]["task_id"] == t_valid.id
    assert bridge.synced_calls[0]["scheduled_date"] is None
    assert len(change_log.logs) == 1

    # allow_stalled_commitment=True moves stalled task to backlog
    uow2 = FakeUow()
    uc2 = BatchMoveToBacklogUseCase(
        task_repo=task_repo,
        planning_bridge=bridge,
        schedule_change_log_port=change_log,
        uow=uow2,
    )
    res_allow = await uc2.execute(
        user_id=uid,
        task_ids=[t_stalled.id],
        allow_stalled_commitment=True,
        now=now,
    )
    assert [v.task.id for v in res_allow.moved_tasks] == [t_stalled.id]
    assert t_stalled.scheduled_date is None
    assert res_allow.skipped_task_ids == ()

    # Router integration check
    app = FastAPI()
    app.include_router(tasks_router)
    app.dependency_overrides[get_current_execution_learner_id] = lambda: uid
    app.dependency_overrides[get_batch_move_to_backlog_use_case] = lambda: uc2
    client = TestClient(app)

    resp_404 = client.post(
        "/api/v1/tasks/batch-backlog",
        json={"task_ids": [str(t_other_user.id)]},
    )
    assert resp_404.status_code == 404

    resp_422 = client.post("/api/v1/tasks/batch-backlog", json={"task_ids": []})
    assert resp_422.status_code == 422


# =============================================================================
# 4 & 5. ExecutionDashboardAdapter: Unified Plan Adherence, roadmap_id,
#        checkin_summary & get_evidence_timeline
# =============================================================================


class _SequenceResult:
    def __init__(self, rows: list[Any], *, scalar_val: Any = None) -> None:
        self._rows = rows
        self._scalar_val = scalar_val

    def scalars(self) -> _SequenceResult:
        return self

    def all(self) -> list[Any]:
        return list(self._rows)

    def fetchall(self) -> list[Any]:
        return list(self._rows)

    def scalar(self) -> Any:
        if self._scalar_val is not None:
            return self._scalar_val
        return self._rows[0] if self._rows else None


class _QueueAsyncSession:
    def __init__(self, responses: list[_SequenceResult]) -> None:
        self._responses = list(responses)
        self.executed_sql: list[str] = []

    async def execute(self, stmt: Any, params: Any = None) -> _SequenceResult:
        del params
        self.executed_sql.append(str(stmt))
        assert self._responses, f"Unexpected extra SQL execute: {stmt}"
        return self._responses.pop(0)


@pytest.mark.asyncio
async def test_unified_plan_adherence_matches_between_dashboard_kpis_and_analytics_summary() -> (
    None
):
    """Dashboard get_execution_kpis and get_analytics_summary use identical FR-REPORT-001 formula."""
    uid = uuid7()
    rid_active = uuid7()
    rid_paused = uuid7()
    today = date(2026, 11, 18)
    now = datetime(2026, 11, 18, 12, 0, tzinfo=UTC)

    # User has 2 official scheduled days in active roadmap (Nov 17, Nov 18)
    # and attended only Nov 18 with a valid study session (1/2 = 50.0%).
    # Even though 0 tasks are marked COMPLETED, adherence is 50.0% (NOT 0.0%!).
    # PAUSED roadmap is excluded from non-paused roadmaps.
    bridge = _MultiRoadmapPlanningBridge(
        roadmaps=[
            _make_roadmap_ctx(uid, rid_active, "Active RM", status="ACTIVE"),
            _make_roadmap_ctx(uid, rid_paused, "Paused RM", status="PAUSED"),
        ]
    )

    session_nov18 = SimpleNamespace(
        id=uuid7(),
        roadmap_id=rid_active,
        started_at=datetime(2026, 11, 18, 9, 0, tzinfo=UTC),
        actual_minutes=50,
        status="COMPLETED",
        session_mode="STANDARD",
        checkin_focus_level=4,
        checkin_perceived_difficulty=3,
        checkin_time_sufficiency="JUST_RIGHT",
    )

    # Queries executed by get_execution_kpis:
    # 1. monthly StudySessionORM
    # 2. sess_dates StudySessionORM.started_at
    # 3. completed tasks TaskORM.completed_at
    # 4. overdue count
    # 5. _compute_plan_adherence_rate -> TaskORM.scheduled_date
    kpi_session = _QueueAsyncSession(
        [
            _SequenceResult([session_nov18]),
            _SequenceResult([(session_nov18.started_at,)]),
            _SequenceResult([]),
            _SequenceResult([], scalar_val=1),
            _SequenceResult([date(2026, 11, 17), date(2026, 11, 18)]),
        ]
    )
    kpi_adapter = ExecutionDashboardAdapter(kpi_session)  # type: ignore[arg-type]

    # Queries executed by get_analytics_summary:
    # 1. weekly sessions (StudySessionORM)
    # 2. _compute_wrls_for_sessions (SessionTaskORM join TaskORM)
    # 3. weekly tasks (TaskORM.status, TaskORM.scheduled_date)
    # 4. all sessions (actual_minutes, checkin_focus_level, started_at)
    # 5. all tasks (status, completed_at)
    # 6. _compute_plan_adherence_rate (TaskORM.scheduled_date)
    summary_session = _QueueAsyncSession(
        [
            _SequenceResult([session_nov18]),
            _SequenceResult([]),
            _SequenceResult([("TODO", date(2026, 11, 17)), ("TODO", date(2026, 11, 18))]),
            _SequenceResult([(50, 4, session_nov18.started_at)]),
            _SequenceResult([("TODO", None), ("TODO", None)]),
            _SequenceResult([date(2026, 11, 17), date(2026, 11, 18)]),
        ]
    )
    summary_adapter = ExecutionDashboardAdapter(summary_session)  # type: ignore[arg-type]

    with patch(
        "src.execution.infrastructure.adapters.execution_dashboard_adapter.create_planning_execution_bridge",
        return_value=bridge,
    ):
        kpis = await kpi_adapter.get_execution_kpis(uid, today=today, user_timezone="UTC", now=now)
        summary = await summary_adapter.get_analytics_summary(uid, user_timezone="UTC", now=now)

    assert kpis.adherence_rate_pct == 50.0
    assert summary.plan_adherence_rate == 50.0
    assert kpis.adherence_rate_pct == summary.plan_adherence_rate


@pytest.mark.asyncio
async def test_weekly_analytics_roadmap_filter_and_checkin_summary() -> None:
    uid = uuid7()
    rid = uuid7()
    week_start = date(2026, 11, 16)
    now = datetime(2026, 11, 18, 12, 0, tzinfo=UTC)

    bridge = _MultiRoadmapPlanningBridge(
        roadmaps=[_make_roadmap_ctx(uid, rid, "FastAPI Mastery", status="ACTIVE")]
    )
    s1 = SimpleNamespace(
        id=uuid7(),
        roadmap_id=rid,
        started_at=datetime(2026, 11, 16, 10, 0, tzinfo=UTC),
        actual_minutes=45,
        status="COMPLETED",
        session_mode="STANDARD",
        checkin_focus_level=5,
        checkin_perceived_difficulty=2,
        checkin_time_sufficiency="JUST_RIGHT",
    )
    s2 = SimpleNamespace(
        id=uuid7(),
        roadmap_id=rid,
        started_at=datetime(2026, 11, 18, 10, 0, tzinfo=UTC),
        actual_minutes=30,
        status="PARTIAL_COMPLETED",
        session_mode="MVS",
        checkin_focus_level=3,
        checkin_perceived_difficulty=4,
        checkin_time_sufficiency="TOO_SHORT",
    )
    s3_no_checkin = SimpleNamespace(
        id=uuid7(),
        roadmap_id=rid,
        started_at=datetime(2026, 11, 18, 14, 0, tzinfo=UTC),
        actual_minutes=25,
        status="COMPLETED",
        session_mode="STANDARD",
        checkin_focus_level=None,
        checkin_perceived_difficulty=None,
        checkin_time_sufficiency=None,
    )

    fake_session = _QueueAsyncSession(
        [
            _SequenceResult([s1, s2, s3_no_checkin]),
            _SequenceResult([]),
            _SequenceResult([("COMPLETED", date(2026, 11, 16)), ("TODO", date(2026, 11, 18))]),
        ]
    )
    adapter = ExecutionDashboardAdapter(fake_session)  # type: ignore[arg-type]

    with patch(
        "src.execution.infrastructure.adapters.execution_dashboard_adapter.create_planning_execution_bridge",
        return_value=bridge,
    ):
        weekly = await adapter.get_weekly_analytics(
            uid,
            week_start=week_start,
            roadmap_id=rid,
            user_timezone="UTC",
            now=now,
        )

    assert "study_sessions.roadmap_id" in fake_session.executed_sql[0]
    assert weekly.completed_sessions_count == 3
    assert weekly.plan_adherence_rate == 100.0
    assert weekly.checkin_summary == WeeklyCheckinSummaryDTO(
        checkin_count=2,
        avg_focus_level=4.0,
        avg_perceived_difficulty=3.0,
        time_sufficiency_counts={"JUST_RIGHT": 1, "TOO_SHORT": 1},
    )


@pytest.mark.asyncio
async def test_get_evidence_timeline_returns_sessions_with_takeaway_checkin_and_tasks() -> None:
    assert ExecutionDashboardPort is ExecutionDashboardQueryPort

    uid, other_uid = uuid7(), uuid7()
    rid, other_rid = uuid7(), uuid7()
    sid1, sid2 = uuid7(), uuid7()

    bridge = _MultiRoadmapPlanningBridge(
        roadmaps=[
            _make_roadmap_ctx(uid, rid, "System Design"),
            _make_roadmap_ctx(other_uid, other_rid, "Foreign Roadmap"),
        ]
    )

    sess1 = SimpleNamespace(
        id=sid1,
        roadmap_id=rid,
        started_at=datetime(2026, 11, 18, 10, 0, tzinfo=UTC),
        ended_at=datetime(2026, 11, 18, 10, 50, tzinfo=UTC),
        planned_minutes=50,
        actual_minutes=50,
        status="COMPLETED",
        session_mode="STANDARD",
        checkin_time_sufficiency="JUST_RIGHT",
        checkin_perceived_difficulty=3,
        checkin_focus_level=5,
    )
    sess2 = SimpleNamespace(
        id=sid2,
        roadmap_id=rid,
        started_at=datetime(2026, 11, 17, 10, 0, tzinfo=UTC),
        ended_at=datetime(2026, 11, 17, 10, 15, tzinfo=UTC),
        planned_minutes=15,
        actual_minutes=15,
        status="PARTIAL_COMPLETED",
        session_mode="MVS",
        checkin_time_sufficiency="TOO_SHORT",
        checkin_perceived_difficulty=4,
        checkin_focus_level=3,
    )
    note1 = SimpleNamespace(
        session_id=sid1,
        content="Nắm vững mô hình outbox pattern và xử lý idempotency với Redis Streams.",
        self_confidence=4,
    )

    fake_session = _QueueAsyncSession(
        [
            _SequenceResult([], scalar_val=5),  # total count
            _SequenceResult([sess1, sess2]),  # paginated sessions
            _SequenceResult([note1]),  # takeaway notes
            _SequenceResult(
                [
                    (sid1, "Đọc ADR-004 Outbox"),
                    (sid1, "Viết test idempotency"),
                    (sid2, "Ôn tập Redis Streams"),
                ]
            ),  # session tasks -> task titles
        ]
    )
    adapter = ExecutionDashboardAdapter(fake_session)  # type: ignore[arg-type]

    with patch(
        "src.execution.infrastructure.adapters.execution_dashboard_adapter.create_planning_execution_bridge",
        return_value=bridge,
    ):
        timeline = await adapter.get_evidence_timeline(
            user_id=uid,
            roadmap_id=rid,
            limit=2,
            offset=0,
        )

    assert isinstance(timeline, EvidenceTimelineDTO)
    assert timeline.total == 5
    assert len(timeline.items) == 2

    first = timeline.items[0]
    assert isinstance(first, EvidenceSessionItemDTO)
    assert first.session_id == sid1
    assert first.roadmap_title == "System Design"
    assert first.takeaway_content == note1.content
    assert first.takeaway_self_confidence == 4
    assert first.checkin_time_sufficiency == "JUST_RIGHT"
    assert first.checkin_perceived_difficulty == 3
    assert first.checkin_focus_level == 5
    assert first.task_titles == ("Đọc ADR-004 Outbox", "Viết test idempotency")

    second = timeline.items[1]
    assert second.session_id == sid2
    assert second.takeaway_content is None
    assert second.takeaway_self_confidence is None
    assert second.task_titles == ("Ôn tập Redis Streams",)

    # IDOR check: foreign roadmap returns empty timeline without touching DB
    empty_db = AsyncMock()
    idor_adapter = ExecutionDashboardAdapter(empty_db)
    with patch(
        "src.execution.infrastructure.adapters.execution_dashboard_adapter.create_planning_execution_bridge",
        return_value=bridge,
    ):
        idor_timeline = await idor_adapter.get_evidence_timeline(
            user_id=uid,
            roadmap_id=other_rid,
        )
    assert idor_timeline == EvidenceTimelineDTO(items=(), total=0)
    empty_db.execute.assert_not_called()

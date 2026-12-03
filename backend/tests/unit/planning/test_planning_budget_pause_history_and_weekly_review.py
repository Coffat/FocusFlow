"""Unit tests for Planning reschedule budget exposure, Pause UC-22 upgrade, Schedule Change History API, and WeeklyReviewCompleted idempotent consumer."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, tzinfo
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from uuid6 import uuid7

from src.account.public_api import UserSnapshotDTO
from src.evaluation.public_api import PauseRecordDTO, ScheduleChangeLogEntryDTO
from src.planning.application.ports.schedule_change_history_port import (
    ActivePauseItemDTO,
    ScheduleChangeLogItemDTO,
)
from src.planning.application.use_cases import (
    GetRoadmapDetailUseCase,
    HandleWeeklyReviewCompletedEventUseCase,
    ListRoadmapsUseCase,
    ListScheduleChangesUseCase,
    PauseRoadmapUseCase,
)
from src.planning.domain.models.goal import Goal, GoalStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.models.schedule import OfficialSchedule
from src.planning.infrastructure.repositories.planning_repositories import (
    SqlAlchemyRoadmapRepository,
)
from src.planning.infrastructure.repositories.schedule_change_history_repository import (
    SqlAlchemyScheduleChangeHistoryRepository,
)
from src.planning.presentation import deps as planning_deps
from src.planning.presentation import tasks as planning_tasks
from src.planning.presentation.routers import roadmaps_router
from src.planning.presentation.routers import router as planning_router
from src.planning.public_api import (
    WEEKLY_REVIEW_COMPLETED_EVENT_TYPE,
    PlanningActiveRoadmapDTO,
    RoadmapExecutionContextDTO,
    WeeklyReviewCompletedPayloadDTO,
)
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
        del for_update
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


class _FakeGoalRepo:
    def __init__(self, goals: Sequence[Goal] = ()) -> None:
        self.by_id = {g.id: g for g in goals}

    async def save(self, goal: Goal) -> Goal:
        self.by_id[goal.id] = goal
        return goal

    async def get_by_id(self, goal_id: UUID) -> Goal | None:
        return self.by_id.get(goal_id)

    async def get_by_id_for_user(self, goal_id: UUID, user_id: UUID) -> Goal | None:
        goal = self.by_id.get(goal_id)
        if goal is None or goal.user_id != user_id:
            return None
        return goal

    async def list_by_user_id(self, user_id: UUID) -> list[Goal]:
        return [g for g in self.by_id.values() if g.user_id == user_id]


class _FakeMilestoneRepo:
    async def save_many(self, roadmap_id: UUID, milestones: Sequence[Any]) -> list[Any]:
        del roadmap_id
        return list(milestones)

    async def list_by_roadmap_id(self, roadmap_id: UUID) -> list[Any]:
        del roadmap_id
        return []

    async def approve_all_for_roadmap(self, roadmap_id: UUID, now: datetime) -> list[Any]:
        del roadmap_id, now
        return []


class _FakeProposalRepo:
    async def save(self, proposal: Any) -> Any:
        return proposal

    async def get_by_id(self, proposal_id: UUID, *, for_update: bool = False) -> Any:
        del proposal_id, for_update
        return None

    async def get_current_draft(self, roadmap_id: UUID) -> Any:
        del roadmap_id
        return None

    async def list_by_roadmap_id(self, roadmap_id: UUID) -> list[Any]:
        del roadmap_id
        return []

    async def discard_existing_drafts(self, roadmap_id: UUID, now: datetime) -> int:
        del roadmap_id, now
        return 0


class _FakeScheduleRepo:
    def __init__(self, schedule: OfficialSchedule | None = None) -> None:
        self.schedule = schedule

    async def save(self, schedule: OfficialSchedule) -> OfficialSchedule:
        self.schedule = schedule
        return schedule

    async def get_by_roadmap_id(
        self,
        roadmap_id: UUID,
        *,
        for_update: bool = False,
    ) -> OfficialSchedule | None:
        del for_update
        if self.schedule is not None and self.schedule.roadmap_id == roadmap_id:
            return self.schedule
        return None


class _FakeUserQueryPort:
    def __init__(self, users: dict[UUID, UserSnapshotDTO]) -> None:
        self.users = users

    async def get_user_by_id(self, user_id: UUID) -> UserSnapshotDTO | None:
        return self.users.get(user_id)

    async def get_user_by_email(self, email: str) -> UserSnapshotDTO | None:
        del email
        return None

    async def get_users_by_ids(self, user_ids: Sequence[UUID]) -> dict[UUID, UserSnapshotDTO]:
        return {uid: self.users[uid] for uid in user_ids if uid in self.users}


class _RecordingPauseRecordPort:
    def __init__(self) -> None:
        self.created: list[dict[str, Any]] = []

    async def get_active_pause(self, roadmap_id: UUID) -> PauseRecordDTO | None:
        del roadmap_id
        return None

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
        shifted_days = (eff_end - pause_start_date).days + 1
        self.created.append(
            {
                "roadmap_id": roadmap_id,
                "pause_start_date": pause_start_date,
                "pause_end_date": pause_end_date,
                "reason": reason,
                "now": now,
            }
        )
        return PauseRecordDTO(
            id=uuid7(),
            roadmap_id=roadmap_id,
            pause_start_date=pause_start_date,
            pause_end_date=eff_end,
            shifted_days=shifted_days,
            reason=reason,
            status="ACTIVE",
            created_at=now,
            updated_at=now,
        )

    async def complete_active_pause(
        self,
        *,
        roadmap_id: UUID,
        actual_end_date: date,
        shifted_days: int | None = None,
        now: datetime | None = None,
    ) -> PauseRecordDTO | None:
        del roadmap_id, actual_end_date, shifted_days, now
        return None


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
        counts_toward_budget: bool = True,
        disruption_category: str | None = None,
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
                "counts_toward_budget": counts_toward_budget,
                "disruption_category": disruption_category,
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
            counts_toward_budget=counts_toward_budget,
            disruption_category=disruption_category,
        )


class _FakeHistoryQueryPort:
    def __init__(
        self,
        items: list[ScheduleChangeLogItemDTO],
        pauses: list[ActivePauseItemDTO],
    ) -> None:
        self.items = items
        self.pauses = pauses
        self.called_roadmap_ids: list[list[UUID]] = []
        self.called_limits: list[int] = []

    async def list_schedule_change_logs(
        self,
        roadmap_ids: Sequence[UUID],
        *,
        limit: int = 30,
    ) -> list[ScheduleChangeLogItemDTO]:
        self.called_roadmap_ids.append(list(roadmap_ids))
        self.called_limits.append(limit)
        allowed = set(roadmap_ids)
        return [item for item in self.items if item.roadmap_id in allowed][:limit]

    async def list_active_pauses(
        self,
        roadmap_ids: Sequence[UUID],
    ) -> list[ActivePauseItemDTO]:
        allowed = set(roadmap_ids)
        return [pause for pause in self.pauses if pause.roadmap_id in allowed]


class _FakeOutboxRepo:
    def __init__(self) -> None:
        self.processed: set[tuple[UUID, str]] = set()

    async def add_events(self, events: Sequence[Any]) -> None:
        del events

    async def is_event_processed(self, event_id: UUID, consumer_name: str) -> bool:
        return (event_id, consumer_name) in self.processed

    async def mark_event_processed(self, event_id: UUID, consumer_name: str) -> None:
        self.processed.add((event_id, consumer_name))


def _build_test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(planning_router)
    app.include_router(roadmaps_router)
    return app


def _make_roadmap(
    *,
    user_id: UUID,
    goal_id: UUID | None = None,
    title: str = "FastAPI Mastery",
    status: RoadmapStatus = RoadmapStatus.ACTIVE,
    budget: int = 3,
    used: int = 2,
    budget_week_start: date | None = date(2026, 11, 23),
) -> Roadmap:
    now = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)
    return Roadmap(
        id=uuid7(),
        user_id=user_id,
        goal_id=goal_id or uuid7(),
        title=title,
        status=status,
        start_date=date(2026, 11, 1),
        target_date=date(2026, 12, 31),
        weekly_reschedule_budget=budget,
        weekly_reschedule_used=used,
        budget_week_start=budget_week_start,
        created_at=now,
        updated_at=now,
    )


# =============================================================================
# 1. Expose weekly_reschedule_budget & weekly_reschedule_used
# =============================================================================


@pytest.mark.asyncio
async def test_roadmap_budget_fields_domain_dtos_and_api_responses() -> None:
    user_id = uuid7()
    goal_id = uuid7()
    now = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)
    goal = Goal(
        id=goal_id,
        user_id=user_id,
        title="Backend Engineering",
        raw_description="Master Python backend",
        target_date=date(2026, 12, 31),
        status=GoalStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    roadmap = _make_roadmap(
        user_id=user_id,
        goal_id=goal_id,
        budget=4,
        used=3,
        budget_week_start=date(2026, 11, 23),
    )
    assert roadmap.weekly_reschedule_remaining == 1

    # Floor at 0 if used > budget
    overflow_rm = _make_roadmap(user_id=user_id, budget=3, used=5)
    assert overflow_rm.weekly_reschedule_remaining == 0

    # Public API DTOs
    exec_ctx = RoadmapExecutionContextDTO(
        roadmap_id=roadmap.id,
        user_id=user_id,
        title=roadmap.title,
        status=roadmap.status.value,
        target_date=roadmap.target_date,
        official_schedule_id=None,
        weekly_reschedule_budget=4,
        weekly_reschedule_used=3,
        budget_week_start=date(2026, 11, 23),
    )
    assert exec_ctx.weekly_reschedule_remaining == 1

    active_dto = PlanningActiveRoadmapDTO(
        id=roadmap.id,
        code="RD-TEST",
        title=roadmap.title,
        commitment_hours_per_week=8.0,
        deadline="2026-12-31",
        completed_tasks=2,
        total_tasks=10,
        progress_pct=20.0,
        next_task_code="TSK-1",
        next_task_title="Task 1",
        weekly_reschedule_budget=4,
        weekly_reschedule_used=3,
        weekly_reschedule_remaining=1,
    )
    assert active_dto.weekly_reschedule_budget == 4
    assert active_dto.weekly_reschedule_used == 3
    assert active_dto.weekly_reschedule_remaining == 1

    # ORM -> Domain mapper preserves reschedule budget columns
    fake_orm_row = SimpleNamespace(
        id=roadmap.id,
        user_id=user_id,
        goal_id=goal_id,
        title=roadmap.title,
        description=None,
        status="ACTIVE",
        start_date=roadmap.start_date,
        target_date=roadmap.target_date,
        weekly_reschedule_budget=5,
        weekly_reschedule_used=2,
        budget_week_start=date(2026, 11, 23),
        planning_metadata={},
        created_at=now,
        updated_at=now,
    )
    mapped = SqlAlchemyRoadmapRepository._to_domain(fake_orm_row)  # type: ignore[arg-type]
    assert mapped.weekly_reschedule_budget == 5
    assert mapped.weekly_reschedule_used == 2
    assert mapped.weekly_reschedule_remaining == 3
    assert mapped.budget_week_start == date(2026, 11, 23)

    # API list & detail endpoints expose budget fields
    app = _build_test_app()
    roadmap_repo = _FakeRoadmapRepo([roadmap])
    goal_repo = _FakeGoalRepo([goal])

    app.dependency_overrides[planning_deps.get_current_learner_id] = lambda: user_id
    app.dependency_overrides[planning_deps.get_list_roadmaps_use_case] = lambda: (
        ListRoadmapsUseCase(roadmap_repo=roadmap_repo)
    )
    app.dependency_overrides[planning_deps.get_get_roadmap_detail_use_case] = lambda: (
        GetRoadmapDetailUseCase(
            goal_repo=goal_repo,
            roadmap_repo=roadmap_repo,
            milestone_repo=_FakeMilestoneRepo(),
            schedule_repo=_FakeScheduleRepo(),
            proposal_repo=_FakeProposalRepo(),
            execution_sync_port=None,
        )
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        list_resp = await client.get("/api/v1/roadmaps")
        assert list_resp.status_code == 200
        list_data = list_resp.json()
        assert len(list_data) == 1
        assert list_data[0]["weekly_reschedule_budget"] == 4
        assert list_data[0]["weekly_reschedule_used"] == 3
        assert list_data[0]["weekly_reschedule_remaining"] == 1
        assert list_data[0]["budget_week_start"] == "2026-11-23"

        detail_resp = await client.get(f"/api/v1/roadmaps/{roadmap.id}")
        assert detail_resp.status_code == 200
        detail_data = detail_resp.json()
        assert detail_data["weekly_reschedule_budget"] == 4
        assert detail_data["weekly_reschedule_used"] == 3
        assert detail_data["weekly_reschedule_remaining"] == 1
        assert detail_data["budget_week_start"] == "2026-11-23"


# =============================================================================
# 2. Upgraded POST /api/v1/roadmaps/{roadmap_id}/pause (UC-22)
# =============================================================================


@pytest.mark.asyncio
async def test_pause_roadmap_backward_compat_no_body_uses_learner_timezone_and_preserves_budget() -> (
    None
):
    user_id = uuid7()
    roadmap = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE, budget=3, used=1)
    roadmap_repo = _FakeRoadmapRepo([roadmap])
    schedule = OfficialSchedule(
        id=uuid7(),
        roadmap_id=roadmap.id,
        total_sessions=5,
        total_planned_minutes=225,
        activated_at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC),
        created_at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC),
        updated_at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC),
    )
    pause_port = _RecordingPauseRecordPort()
    change_log_port = _RecordingChangeLogPort()
    user_port = _FakeUserQueryPort(
        {
            user_id: UserSnapshotDTO(
                id=user_id,
                email="learner@focusflow.vn",
                full_name="Learner",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
                timezone="Asia/Ho_Chi_Minh",
            )
        }
    )

    # 2026-06-01 20:00 UTC is 2026-06-02 03:00 in Asia/Ho_Chi_Minh (+07:00)
    utc_late_evening = datetime(2026, 6, 1, 20, 0, tzinfo=UTC)
    use_case = PauseRoadmapUseCase(
        roadmap_repo=roadmap_repo,
        schedule_repo=_FakeScheduleRepo(schedule),
        uow=_FakeUoW(),  # type: ignore[arg-type]
        schedule_change_log_port=change_log_port,  # type: ignore[arg-type]
        pause_record_port=pause_port,  # type: ignore[arg-type]
        user_query_port=user_port,  # type: ignore[arg-type]
    )

    paused = await use_case.execute(
        user_id=user_id,
        roadmap_id=roadmap.id,
        now=utc_late_evening,
    )
    assert paused.status == RoadmapStatus.PAUSED
    # BUSR-07: weekly_reschedule_used must never be incremented on pause
    assert paused.weekly_reschedule_used == 1
    assert len(pause_port.created) == 1
    assert pause_port.created[0]["pause_start_date"] == date(2026, 6, 2)
    assert pause_port.created[0]["pause_end_date"] is None
    assert pause_port.created[0]["reason"] == PauseRoadmapUseCase.DEFAULT_PAUSE_REASON
    assert len(change_log_port.logs) == 1
    assert change_log_port.logs[0]["trigger_type"] == "DOMINO_SHIFT"
    assert change_log_port.logs[0]["counts_toward_budget"] is False
    assert change_log_port.logs[0]["diff_payload"]["action"] == "ROADMAP_PAUSED"
    assert change_log_port.logs[0]["diff_payload"]["pause_start_date"] == "2026-06-02"
    assert change_log_port.logs[0]["diff_payload"]["counts_toward_budget"] is False


@pytest.mark.asyncio
async def test_pause_roadmap_api_with_and_without_body_and_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> datetime:
            return datetime(2026, 11, 30, 12, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(
        "src.planning.application.use_cases.roadmap_management_use_cases.datetime", FixedClock
    )
    user_id = uuid7()
    other_user_id = uuid7()
    rm_no_body = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE, used=2)
    rm_with_body = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE, used=1)
    rm_invalid_end = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE, used=0)
    rm_other = _make_roadmap(user_id=other_user_id, status=RoadmapStatus.ACTIVE, used=0)

    roadmap_repo = _FakeRoadmapRepo([rm_no_body, rm_with_body, rm_invalid_end, rm_other])
    pause_port = _RecordingPauseRecordPort()
    change_log_port = _RecordingChangeLogPort()
    user_port = _FakeUserQueryPort(
        {
            user_id: UserSnapshotDTO(
                id=user_id,
                email="learner@focusflow.vn",
                full_name="Learner",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
                timezone="Asia/Ho_Chi_Minh",
            )
        }
    )

    def _make_pause_uc() -> PauseRoadmapUseCase:
        return PauseRoadmapUseCase(
            roadmap_repo=roadmap_repo,
            schedule_repo=_FakeScheduleRepo(),
            uow=_FakeUoW(),  # type: ignore[arg-type]
            schedule_change_log_port=change_log_port,  # type: ignore[arg-type]
            pause_record_port=pause_port,  # type: ignore[arg-type]
            user_query_port=user_port,  # type: ignore[arg-type]
        )

    app = _build_test_app()
    app.dependency_overrides[planning_deps.get_current_learner_id] = lambda: user_id
    app.dependency_overrides[planning_deps.get_pause_roadmap_use_case] = _make_pause_uc

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Backward-compatible POST with no body at all
        resp_no_body = await client.post(f"/api/v1/roadmaps/{rm_no_body.id}/pause")
        assert resp_no_body.status_code == 200
        assert resp_no_body.json()["status"] == "PAUSED"
        assert resp_no_body.json()["weekly_reschedule_used"] == 2

        # 2. POST with explicit pause_start_date, pause_end_date, reason
        resp_with_body = await client.post(
            f"/api/v1/roadmaps/{rm_with_body.id}/pause",
            json={
                "pause_start_date": "2026-12-01",
                "pause_end_date": "2026-12-07",
                "reason": "Ôn thi học kỳ tại trường đại học",
            },
        )
        assert resp_with_body.status_code == 200
        assert resp_with_body.json()["status"] == "PAUSED"
        assert resp_with_body.json()["weekly_reschedule_used"] == 1
        last_pause = pause_port.created[-1]
        assert last_pause["pause_start_date"] == date(2026, 12, 1)
        assert last_pause["pause_end_date"] == date(2026, 12, 7)
        assert last_pause["reason"] == "Ôn thi học kỳ tại trường đại học"
        assert change_log_port.logs[-1]["reason"] == "Ôn thi học kỳ tại trường đại học"
        assert change_log_port.logs[-1]["diff_payload"]["pause_end_date"] == "2026-12-07"

        # 3. Validation: pause_end_date < pause_start_date -> 422
        resp_bad_range = await client.post(
            f"/api/v1/roadmaps/{rm_invalid_end.id}/pause",
            json={
                "pause_start_date": "2026-12-10",
                "pause_end_date": "2026-12-05",
                "reason": "Invalid range",
            },
        )
        assert resp_bad_range.status_code == 422

        # 4. Validation: pause_start_date omitted, pause_end_date in past (< local today) -> 422
        resp_bad_default_range = await client.post(
            f"/api/v1/roadmaps/{rm_invalid_end.id}/pause",
            json={
                "pause_end_date": "2020-01-01",
            },
        )
        assert resp_bad_default_range.status_code == 422
        assert resp_bad_default_range.json()["code"] == "INVALID_PAUSE_DATE_RANGE"

        # 5. Validation: reason exceeding max_length=500 -> 422
        resp_long_reason = await client.post(
            f"/api/v1/roadmaps/{rm_invalid_end.id}/pause",
            json={"reason": "x" * 501},
        )
        assert resp_long_reason.status_code == 422

        # 6. IDOR: pausing another user's roadmap -> 404
        resp_idor = await client.post(f"/api/v1/roadmaps/{rm_other.id}/pause")
        assert resp_idor.status_code == 404


# =============================================================================
# 3. GET /api/v1/planning/schedule-changes (History & Active Pauses + IDOR 404)
# =============================================================================


@pytest.mark.asyncio
async def test_list_schedule_changes_endpoint_and_idor_protection() -> None:
    user_id = uuid7()
    other_user_id = uuid7()
    rm1 = _make_roadmap(user_id=user_id, title="IELTS 7.5", status=RoadmapStatus.PAUSED)
    rm2 = _make_roadmap(user_id=user_id, title="System Design", status=RoadmapStatus.ACTIVE)
    rm_other = _make_roadmap(user_id=other_user_id, title="Secret Roadmap")

    now = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
    log_pause = ScheduleChangeLogItemDTO(
        id=uuid7(),
        roadmap_id=rm1.id,
        roadmap_title="",
        schedule_id=uuid7(),
        task_id=None,
        trigger_type="AI_REPLAN",
        action_type="ROADMAP_PAUSED",
        reason="Nghỉ phép công tác",
        affected_tasks_count=0,
        total_shifted_minutes=0,
        diff_payload={"original_trigger_type": "ROADMAP_PAUSED", "counts_toward_budget": False},
        disruption_category=None,
        counts_toward_budget=False,
        created_at=now,
    )
    log_domino = ScheduleChangeLogItemDTO(
        id=uuid7(),
        roadmap_id=rm2.id,
        roadmap_title="",
        schedule_id=uuid7(),
        task_id=None,
        trigger_type="DOMINO_SHIFT",
        action_type="DOMINO_SHIFT",
        reason="Dịch lịch Domino 3 ngày",
        affected_tasks_count=4,
        total_shifted_minutes=180,
        diff_payload={"shift_days": 3},
        disruption_category=None,
        counts_toward_budget=False,
        created_at=now,
    )
    log_other = ScheduleChangeLogItemDTO(
        id=uuid7(),
        roadmap_id=rm_other.id,
        roadmap_title="",
        schedule_id=None,
        task_id=None,
        trigger_type="MANUAL_EDIT",
        action_type="MANUAL_EDIT",
        reason="Other user's edit",
        affected_tasks_count=1,
        total_shifted_minutes=45,
        diff_payload={},
        disruption_category=None,
        counts_toward_budget=True,
        created_at=now,
    )
    active_pause = ActivePauseItemDTO(
        id=uuid7(),
        roadmap_id=rm1.id,
        roadmap_title="",
        pause_start_date=date(2026, 11, 25),
        pause_end_date=date(2026, 11, 30),
        shifted_days=6,
        reason="Nghỉ phép công tác",
        status="ACTIVE",
        created_at=now,
        updated_at=now,
    )

    roadmap_repo = _FakeRoadmapRepo([rm1, rm2, rm_other])
    history_port = _FakeHistoryQueryPort(
        items=[log_pause, log_domino, log_other],
        pauses=[active_pause],
    )

    app = _build_test_app()
    app.dependency_overrides[planning_deps.get_current_learner_id] = lambda: user_id
    app.dependency_overrides[planning_deps.get_list_schedule_changes_use_case] = lambda: (
        ListScheduleChangesUseCase(
            roadmap_repo=roadmap_repo,
            history_query_port=history_port,
        )
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. All roadmaps for current user (excludes other user's logs)
        resp_all = await client.get("/api/v1/planning/schedule-changes")
        assert resp_all.status_code == 200
        body = resp_all.json()
        assert len(body["items"]) == 2
        assert {item["roadmap_title"] for item in body["items"]} == {"IELTS 7.5", "System Design"}
        assert {item["action_type"] for item in body["items"]} == {"ROADMAP_PAUSED", "DOMINO_SHIFT"}
        assert len(body["active_pauses"]) == 1
        assert body["active_pauses"][0]["roadmap_title"] == "IELTS 7.5"
        assert body["active_pauses"][0]["pause_start_date"] == "2026-11-25"
        assert body["active_pauses"][0]["pause_end_date"] == "2026-11-30"
        assert body["active_pauses"][0]["reason"] == "Nghỉ phép công tác"

        # 2. Filtered by owned roadmap_id + limit
        resp_filtered = await client.get(
            "/api/v1/planning/schedule-changes",
            params={"roadmap_id": str(rm1.id), "limit": 10},
        )
        assert resp_filtered.status_code == 200
        filtered_body = resp_filtered.json()
        assert len(filtered_body["items"]) == 1
        assert filtered_body["items"][0]["roadmap_id"] == str(rm1.id)
        assert history_port.called_limits[-1] == 10

        # 3. IDOR: requesting another user's roadmap_id -> 404
        resp_idor = await client.get(
            "/api/v1/planning/schedule-changes",
            params={"roadmap_id": str(rm_other.id)},
        )
        assert resp_idor.status_code == 404
        assert resp_idor.json()["code"] == "ROADMAP_NOT_FOUND"

        # 4. Limit out of bounds -> 422
        resp_bad_limit = await client.get(
            "/api/v1/planning/schedule-changes",
            params={"limit": 101},
        )
        assert resp_bad_limit.status_code == 422


@pytest.mark.asyncio
async def test_sqlalchemy_schedule_change_history_repository_maps_rows() -> None:
    rm_id = uuid7()
    log_id = uuid7()
    pause_id = uuid7()
    now = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)

    class _FakeMappingsResult:
        def __init__(self, rows: list[dict[str, Any]]) -> None:
            self._rows = rows

        def mappings(self) -> _FakeMappingsResult:
            return self

        def all(self) -> list[dict[str, Any]]:
            return self._rows

    class _FakeAsyncSession:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []

        async def execute(self, stmt: Any, params: dict[str, Any]) -> _FakeMappingsResult:
            sql_text = str(stmt)
            self.calls.append({"sql": sql_text, "params": params})
            if "FROM schedule_change_logs" in sql_text:
                return _FakeMappingsResult(
                    [
                        {
                            "id": log_id,
                            "roadmap_id": rm_id,
                            "schedule_id": None,
                            "task_id": None,
                            "trigger_type": "AI_REPLAN",
                            "reason": "Pause reason",
                            "affected_tasks_count": 0,
                            "total_shifted_minutes": 0,
                            "diff_payload": '{"original_trigger_type": "ROADMAP_PAUSED"}',
                            "disruption_category": None,
                            "counts_toward_budget": False,
                            "created_at": now,
                        }
                    ]
                )
            return _FakeMappingsResult(
                [
                    {
                        "id": pause_id,
                        "roadmap_id": rm_id,
                        "pause_start_date": date(2026, 11, 25),
                        "pause_end_date": date(2026, 11, 28),
                        "shifted_days": 4,
                        "reason": "Pause reason",
                        "status": "ACTIVE",
                        "created_at": now,
                        "updated_at": now,
                    }
                ]
            )

    fake_session = _FakeAsyncSession()
    repo = SqlAlchemyScheduleChangeHistoryRepository(fake_session)  # type: ignore[arg-type]

    assert await repo.list_schedule_change_logs([], limit=10) == []
    assert await repo.list_active_pauses([]) == []

    logs = await repo.list_schedule_change_logs([rm_id], limit=15)
    assert len(logs) == 1
    assert logs[0].id == log_id
    assert logs[0].trigger_type == "AI_REPLAN"
    assert logs[0].action_type == "ROADMAP_PAUSED"
    assert logs[0].counts_toward_budget is False

    pauses = await repo.list_active_pauses([rm_id])
    assert len(pauses) == 1
    assert pauses[0].id == pause_id
    assert pauses[0].shifted_days == 4
    assert pauses[0].pause_end_date == date(2026, 11, 28)


# =============================================================================
# 4. Idempotent WeeklyReviewCompleted Outbox Consumer (FR-REPORT-002)
# =============================================================================


@pytest.mark.asyncio
async def test_weekly_review_completed_resets_single_roadmap_idempotently() -> None:
    user_id = uuid7()
    other_user_id = uuid7()
    rm_target = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE, budget=3, used=3)
    rm_other_owned = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE, budget=3, used=2)
    rm_foreign = _make_roadmap(user_id=other_user_id, status=RoadmapStatus.ACTIVE, budget=3, used=3)

    roadmap_repo = _FakeRoadmapRepo([rm_target, rm_other_owned, rm_foreign])
    outbox_repo = _FakeOutboxRepo()
    uow = _FakeUoW()

    uc = HandleWeeklyReviewCompletedEventUseCase(
        roadmap_repo=roadmap_repo,
        outbox_repo=outbox_repo,
        uow=uow,  # type: ignore[arg-type]
    )

    event_id = uuid7()
    payload = WeeklyReviewCompletedPayloadDTO(user_id=user_id, roadmap_id=rm_target.id)
    assert uc.EVENT_TYPE == WEEKLY_REVIEW_COMPLETED_EVENT_TYPE == "WeeklyReviewCompleted"

    # First delivery resets target roadmap only
    reset_count = await uc.execute(
        event_id=event_id,
        user_id=payload.user_id,
        roadmap_id=payload.roadmap_id,
    )
    assert reset_count == 1
    assert roadmap_repo.by_id[rm_target.id].weekly_reschedule_used == 0
    assert roadmap_repo.by_id[rm_other_owned.id].weekly_reschedule_used == 2
    assert roadmap_repo.by_id[rm_foreign.id].weekly_reschedule_used == 3
    assert (event_id, uc.CONSUMER_NAME) in outbox_repo.processed

    # Learner subsequently consumes 2 reschedules; replaying same event_id MUST NOT reset again
    roadmap_repo.by_id[rm_target.id].weekly_reschedule_used = 2
    replay_count = await uc.execute(
        event_id=event_id,
        user_id=payload.user_id,
        roadmap_id=payload.roadmap_id,
    )
    assert replay_count == 0
    assert roadmap_repo.by_id[rm_target.id].weekly_reschedule_used == 2

    # Foreign roadmap_id is never mutated (IDOR protection)
    idor_event_id = uuid7()
    idor_count = await uc.execute(
        event_id=idor_event_id,
        user_id=user_id,
        roadmap_id=rm_foreign.id,
    )
    assert idor_count == 0
    assert roadmap_repo.by_id[rm_foreign.id].weekly_reschedule_used == 3


@pytest.mark.asyncio
async def test_weekly_review_completed_with_none_roadmap_resets_only_active_roadmaps() -> None:
    user_id = uuid7()
    rm_active_1 = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE, budget=3, used=3)
    rm_active_2 = _make_roadmap(user_id=user_id, status=RoadmapStatus.ACTIVE, budget=3, used=1)
    rm_paused = _make_roadmap(user_id=user_id, status=RoadmapStatus.PAUSED, budget=3, used=2)
    rm_archived = _make_roadmap(user_id=user_id, status=RoadmapStatus.ARCHIVED, budget=3, used=2)

    roadmap_repo = _FakeRoadmapRepo([rm_active_1, rm_active_2, rm_paused, rm_archived])
    outbox_repo = _FakeOutboxRepo()
    uc = HandleWeeklyReviewCompletedEventUseCase(
        roadmap_repo=roadmap_repo,
        outbox_repo=outbox_repo,
        uow=_FakeUoW(),  # type: ignore[arg-type]
    )

    event_id = uuid7()
    reset_count = await uc.execute(event_id=event_id, user_id=user_id, roadmap_id=None)
    assert reset_count == 2
    assert roadmap_repo.by_id[rm_active_1.id].weekly_reschedule_used == 0
    assert roadmap_repo.by_id[rm_active_2.id].weekly_reschedule_used == 0
    assert roadmap_repo.by_id[rm_paused.id].weekly_reschedule_used == 2
    assert roadmap_repo.by_id[rm_archived.id].weekly_reschedule_used == 2


@pytest.mark.asyncio
async def test_poll_planning_outbox_events_processes_weekly_review_and_registers_handler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handlers = get_registered_outbox_handlers()
    assert WEEKLY_REVIEW_COMPLETED_EVENT_TYPE in handlers
    assert any(
        name == "planning.weekly_review_completed_dispatch"
        for name, _ in handlers[WEEKLY_REVIEW_COMPLETED_EVENT_TYPE]
    )

    user_id = uuid7()
    rm_id = uuid7()
    event_id = uuid7()
    executed_calls: list[tuple[UUID, UUID, UUID | None]] = []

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
            if event_type == "WeeklyReviewCompleted":
                return [
                    SimpleNamespace(
                        id=event_id,
                        payload={"user_id": str(user_id), "roadmap_id": str(rm_id)},
                    )
                ]
            return []

    class _FakeReviewUseCase:
        async def execute(
            self,
            *,
            event_id: UUID,
            user_id: UUID,
            roadmap_id: UUID | None = None,
        ) -> int:
            executed_calls.append((event_id, user_id, roadmap_id))
            return 1

    @asynccontextmanager
    async def _fake_session_factory() -> Any:
        yield object()

    monkeypatch.setattr(planning_tasks, "async_session_factory", _fake_session_factory)
    monkeypatch.setattr(planning_tasks, "SqlAlchemyOutboxRepository", _FakeOutboxRepoForPoll)
    monkeypatch.setattr(
        planning_tasks,
        "get_handle_weekly_review_completed_event_use_case",
        lambda **kwargs: _FakeReviewUseCase(),
    )

    processed = await planning_tasks.poll_planning_outbox_events(batch_size=25)
    assert processed == 1
    assert executed_calls == [(event_id, user_id, rm_id)]

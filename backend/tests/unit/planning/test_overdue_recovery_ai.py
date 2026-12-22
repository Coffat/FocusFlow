"""UC-23: AI strategy + solver placement + quota lifecycle + Apply bookkeeping."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest

from src.execution.public_api import EvidenceSessionItemDTO, ExistingScheduledTaskDTO
from src.planning.application.dtos.planning_dtos import SseJobTicketDTO
from src.planning.application.use_cases.overdue_recovery_use_cases import (
    InitiateOverdueRecoveryUseCase,
)
from src.planning.application.use_cases.proposal_management_use_cases import (
    ApplyScheduleProposalUseCase,
    GetCurrentScheduleProposalUseCase,
)
from src.planning.domain.exceptions.planning_exceptions import (
    PlanningDomainError,
    RescheduleBudgetExhaustedError,
)
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.models.schedule import ScheduleProposalStatus
from tests.helpers.llm_stubs import StubLLMAdapter
from tests.helpers.overdue_recovery import FakeQuota, _User, run_overdue_recovery
from tests.unit.planning.test_pr_c_reoptimize_and_overdue_recovery import (
    _FakeAvailabilityPort,
    _FakeBlockRepo,
    _FakeChangeLogPort,
    _FakeExecutionSyncPort,
    _FakeMilestoneRepo,
    _FakeProposalRepo,
    _FakeRoadmapRepo,
    _FakeScheduleRepo,
    _FakeSseStore,
    _FakeUow,
)

NOW = datetime(2026, 11, 11, 3, 0, tzinfo=UTC)  # Wednesday 10:00 in Vietnam
TODAY = date(2026, 11, 11)
MONDAY = date(2026, 11, 9)
LIGHT: dict[str, Any] = {
    "daily_load_percent": 50,
    "session_minutes": 30,
    "strategy_title": "Chia nhỏ để dễ bắt nhịp",
    "placement_rationale": "Bạn thấy bài khó và hụt thời gian, nên các buổi bù được chia ngắn hơn.",
}


class _World:
    def __init__(self, *, late_count: int = 1, reschedule_count: int = 0, used: int = 0) -> None:
        self.uid, self.rid, self.mid = uuid4(), uuid4(), uuid4()
        self.roadmap = Roadmap(
            id=self.rid,
            user_id=self.uid,
            goal_id=uuid4(),
            title="Docker",
            status=RoadmapStatus.ACTIVE,
            start_date=date(2026, 11, 2),
            target_date=date(2026, 12, 11),
            weekly_reschedule_used=used,
            budget_week_start=MONDAY,
            created_at=NOW,
            updated_at=NOW,
        )
        self.late = [
            self._task(f"Late {i}", date(2026, 11, 9) - timedelta(days=i), reschedule_count)
            for i in range(late_count)
        ]
        self.future = [self._task(f"Future {i}", date(2026, 11, 16 + i), 0) for i in range(3)]
        self.exec = _FakeExecutionSyncPort([*self.late, *self.future])
        self.proposals = _FakeProposalRepo()
        self.sse, self.uow, self.quota = _FakeSseStore(), _FakeUow(), FakeQuota()
        self.roadmaps = _FakeRoadmapRepo(self.roadmap)
        self.milestones = _FakeMilestoneRepo(
            [
                Milestone(
                    id=self.mid,
                    roadmap_id=self.rid,
                    title="Chặng 1",
                    estimated_effort_minutes=360,
                    status=MilestoneStatus.APPROVED,
                    created_at=NOW,
                    updated_at=NOW,
                )
            ]
        )
        self.availability = _FakeAvailabilityPort(
            slots=[
                {
                    "day_of_week": day,
                    "start_time": "19:00",
                    "end_time": "21:00",
                    "end_day_offset": 0,
                    "is_active": True,
                }
                for day in ("monday", "tuesday", "wednesday", "thursday", "friday")
            ]
        )

    def _task(self, title: str, day: date, count: int) -> ExistingScheduledTaskDTO:
        start = datetime(day.year, day.month, day.day, 12, 0, tzinfo=UTC)  # 19:00 in Vietnam
        return ExistingScheduledTaskDTO(
            task_id=uuid4(),
            roadmap_id=self.rid,
            milestone_id=self.mid,
            title=title,
            estimated_minutes=90,
            scheduled_date=day,
            scheduled_start=start,
            scheduled_end=start + timedelta(minutes=90),
            status="TODO",
            reschedule_count=count,
        )

    async def initiate(self) -> SseJobTicketDTO:
        return await InitiateOverdueRecoveryUseCase(
            roadmap_repo=self.roadmaps,  # type: ignore[arg-type]
            execution_sync_port=self.exec,  # type: ignore[arg-type]
            user_query_port=_User(),  # type: ignore[arg-type]
            quota_facade=self.quota,  # type: ignore[arg-type]
            sse_job_store=self.sse,  # type: ignore[arg-type]
            uow=self.uow,  # type: ignore[arg-type]
        ).execute(user_id=self.uid, roadmap_id=self.rid, now=NOW)

    async def recover(self, **kwargs: Any) -> Any:
        proposal, _ = await run_overdue_recovery(
            user_id=self.uid,
            roadmap_id=self.rid,
            now=NOW,
            quota=self.quota,
            roadmap_repo=self.roadmaps,
            milestone_repo=self.milestones,
            proposal_repo=self.proposals,
            availability_query_port=self.availability,
            execution_sync_port=self.exec,
            sse_job_store=self.sse,
            uow=self.uow,
            **kwargs,
        )
        return proposal

    async def apply(self, proposal_id: Any) -> _FakeChangeLogPort:
        log = _FakeChangeLogPort()
        await ApplyScheduleProposalUseCase(
            roadmap_repo=self.roadmaps,  # type: ignore[arg-type]
            milestone_repo=self.milestones,  # type: ignore[arg-type]
            proposal_repo=self.proposals,  # type: ignore[arg-type]
            schedule_repo=_FakeScheduleRepo(),  # type: ignore[arg-type]
            block_repo=_FakeBlockRepo(),  # type: ignore[arg-type]
            availability_query_port=self.availability,  # type: ignore[arg-type]
            execution_sync_port=self.exec,  # type: ignore[arg-type]
            schedule_change_log_port=log,  # type: ignore[arg-type]
            uow=self.uow,  # type: ignore[arg-type]
            user_query_port=_User(),  # type: ignore[arg-type]
        ).execute(user_id=self.uid, roadmap_id=self.rid, proposal_id=proposal_id, now=NOW)
        return log


@pytest.mark.asyncio
async def test_initiate_holds_one_credit_and_opens_a_job() -> None:
    world = _World()
    ticket = await world.initiate()
    assert ticket.job_type == "OVERDUE_RECOVERY"
    assert world.quota.reserved == ["OVERDUE_RECOVERY"]
    assert world.proposals.proposals == {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("world", "code"),
    [
        (_World(late_count=0), "NO_OVERDUE_TASKS"),
        (_World(reschedule_count=3), "TASK_STALLED_INTERVENTION_REQUIRED"),
        (_World(used=3), "RESCHEDULE_BUDGET_EXHAUSTED"),
    ],
)
async def test_blocked_requests_never_touch_the_quota(world: _World, code: str) -> None:
    with pytest.raises(PlanningDomainError) as err:
        await world.initiate()
    assert err.value.code == code
    assert world.quota.reserved == []


@pytest.mark.asyncio
async def test_ai_strategy_shapes_the_draft_and_the_solver_keeps_future_sessions() -> None:
    world = _World()
    checkin = EvidenceSessionItemDTO(
        session_id=uuid4(),
        roadmap_id=world.rid,
        roadmap_title="Docker",
        started_at=NOW - timedelta(days=3),
        ended_at=None,
        planned_minutes=60,
        actual_minutes=35,
        status="COMPLETED",
        session_mode="STANDARD",
        checkin_time_sufficiency="TOO_SHORT",
        checkin_perceived_difficulty=5,
    )
    seen: list[str] = []

    class _Spy(StubLLMAdapter):
        async def generate_structured(self, **kwargs: Any) -> Any:
            seen.append(kwargs["user_prompt"])
            return await super().generate_structured(**kwargs)

    proposal = await world.recover(
        llm=_Spy([LIGHT]), sessions=(checkin,), disruption_category="HARDER_THAN_EXPECTED"
    )
    assert "TOO_SHORT" in seen[0] and "HARDER_THAN_EXPECTED" in seen[0]
    assert world.quota.outcome == "COMMITTED"
    assert proposal.status is ScheduleProposalStatus.DRAFT

    late_id = str(world.late[0].task_id)
    late_blocks = [b for b in proposal.proposal_data["schedule_blocks"] if b["task_id"] == late_id]
    # 90 minutes at 50% of a 120-minute day cannot fit in one evening.
    assert len({b["block_date"] for b in late_blocks}) == 2
    assert sum(b["scheduled_duration_minutes"] for b in late_blocks) == 90

    view = await GetCurrentScheduleProposalUseCase(
        roadmap_repo=world.roadmaps,  # type: ignore[arg-type]
        proposal_repo=world.proposals,  # type: ignore[arg-type]
        execution_sync_port=world.exec,  # type: ignore[arg-type]
    ).execute(user_id=world.uid, roadmap_id=world.rid)
    assert [m["title"] for m in view.diff_summary["moved_tasks"]] == ["Late 0"]
    assert view.diff_summary["unchanged_tasks_count"] == 3
    recovery = view.diff_summary["recovery"]
    assert recovery["daily_load_percent"] == 50
    assert recovery["light_load_relaxed"] is False
    assert recovery["deadline_slip_days"] == 0
    assert recovery["weekly_reschedules_left_after_apply"] == 2
    assert recovery["window_minutes_after"] - recovery["window_minutes_before"] == 90
    assert recovery["next_session_start"].startswith("2026-11-11T19:00")
    assert world.sse.events[-1]["status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_lighter_days_are_dropped_honestly_when_they_cannot_fit() -> None:
    world = _World(late_count=2)
    world.roadmap.target_date = date(2026, 11, 18)
    # Wed, Thu, Fri and Mon-Wed: 180 minutes only fit with full evenings.
    world.availability = _FakeAvailabilityPort(
        slots=[
            {
                "day_of_week": day,
                "start_time": "19:00",
                "end_time": "20:30",
                "end_day_offset": 0,
                "is_active": True,
            }
            for day in ("monday", "tuesday", "wednesday", "thursday", "friday")
        ]
    )
    world.exec.tasks = [*world.late, *world.future]
    proposal = await world.recover(strategy=LIGHT)
    recovery = proposal.proposal_data["recovery"]
    assert recovery["light_load_relaxed"] is True
    assert recovery["daily_load_percent"] == 100
    # The learner must not read "lighter days" next to a plan at normal load.
    assert recovery["placement_rationale"] != LIGHT["placement_rationale"]
    assert "bình thường" in recovery["placement_rationale"]


@pytest.mark.asyncio
async def test_a_plan_that_cannot_fit_says_so_instead_of_promising_the_deadline() -> None:
    world = _World(late_count=5)
    world.roadmap.target_date = date(2026, 11, 13)
    recovery = (await world.recover(strategy=LIGHT)).proposal_data["recovery"]
    assert recovery["unscheduled_count"] > 0
    assert f"Còn {recovery['unscheduled_count']} bài" in recovery["placement_rationale"]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["ai_down", "bad_payload", "no_room"])
async def test_every_failure_returns_the_credit_and_saves_nothing(failure: str) -> None:
    world = _World()

    class _Down(StubLLMAdapter):
        async def generate_structured(self, **_: Any) -> Any:
            raise PermissionError("403 forbidden")

    llm: Any = _Down() if failure == "ai_down" else None
    strategy = LIGHT | {"daily_load_percent": 5} if failure == "bad_payload" else LIGHT
    if failure == "no_room":
        world.availability = _FakeAvailabilityPort(slots=[])
    if failure == "bad_payload":
        llm = StubLLMAdapter([dict(strategy) for _ in range(6)])
    with pytest.raises(Exception):  # noqa: B017 - the job must fail whatever the cause
        await world.recover(llm=llm, strategy=strategy)
    assert world.quota.outcome == "RELEASED"
    assert world.proposals.proposals == {}
    assert world.sse.events[-1]["event"] == "failed"
    assert "403" not in world.sse.events[-1]["data"]["error"]


@pytest.mark.asyncio
async def test_apply_counts_the_reschedule_and_records_the_reason() -> None:
    world = _World(used=1)
    proposal = await world.recover(disruption_category="UNEXPECTED_BUSY")
    assert world.roadmap.weekly_reschedule_used == 1  # a draft costs nothing
    log = await world.apply(proposal.id)
    assert world.exec.rescheduled_task_ids == (world.late[0].task_id,)
    assert world.roadmaps._roadmap.weekly_reschedule_used == 2
    assert log.logs[0]["disruption_category"] == "UNEXPECTED_BUSY"


def test_weekly_budget_resets_with_a_new_week_and_stops_at_the_limit() -> None:
    roadmap = _World(used=3).roadmap
    assert roadmap.weekly_reschedules_left_in(MONDAY) == 0
    with pytest.raises(RescheduleBudgetExhaustedError):
        roadmap.consume_weekly_reschedule(MONDAY, NOW)
    next_week = MONDAY + timedelta(days=7)
    roadmap.consume_weekly_reschedule(next_week, NOW)
    assert (roadmap.weekly_reschedule_used, roadmap.budget_week_start) == (1, next_week)

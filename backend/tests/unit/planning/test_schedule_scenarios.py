"""What-if simulation (UC-PLAN-06) and the Reset Ritual (UC-24) end to end, without a network."""

from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from src.evaluation.public_api import PauseRecordDTO
from src.execution.public_api import ExistingTaskDependencyDTO
from src.planning.application.services.dormancy_reader import RoadmapDormancyReader
from src.planning.application.use_cases.proposal_management_use_cases import (
    ApplyScheduleProposalUseCase,
    GetCurrentScheduleProposalUseCase,
)
from src.planning.application.use_cases.reset_ritual_use_cases import (
    ExecuteResetRitualUseCase,
    InitiateResetRitualUseCase,
    ResetChoice,
)
from src.planning.application.use_cases.what_if_use_cases import SimulateWhatIfUseCase
from src.planning.domain.exceptions.planning_exceptions import (
    PlanningDomainError,
    UnappliedDraftExistsError,
)
from src.planning.domain.models.goal import Goal
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.domain.models.roadmap import RoadmapStatus
from src.planning.domain.models.schedule import ScheduleProposalType
from src.planning.domain.services.dormancy import idle_study_days
from tests.helpers.llm_stubs import StubLLMAdapter
from tests.helpers.overdue_recovery import _Profile, _User
from tests.unit.planning.test_overdue_recovery_ai import NOW, TODAY, _World
from tests.unit.planning.test_pr_c_reoptimize_and_overdue_recovery import (
    _FakeAvailabilityPort,
    _FakeBlockRepo,
    _FakeChangeLogPort,
    _FakeScheduleRepo,
)

GENTLE: dict[str, Any] = {
    "ramp_up_load_percent": 100,
    "session_minutes": 30,
    "deferred_milestone_orders": [],
    "plan_title": "Quay lại thật nhẹ nhàng",
    "rationale": "Bạn đã nghỉ một thời gian, nên tuần đầu chỉ cần những buổi học ngắn.",
}
LIGHT_CHOICE = ResetChoice(strategy="LIGHT_REBOOT", disruption_category="LEGITIMATE_HEALTH")
RESCOPE_CHOICE = ResetChoice(strategy="RESCOPE", disruption_category="PLAN_OVERLOAD")


class _Pauses:
    def __init__(self, *pauses: PauseRecordDTO) -> None:
        self.pauses = list(pauses)

    async def list_past_pauses(self, roadmap_ids: Any) -> list[PauseRecordDTO]:
        return [p for p in self.pauses if p.roadmap_id in roadmap_ids]


class _Goals:
    def __init__(self, goal: Goal) -> None:
        self.goal = goal
        self.saves = 0

    async def get_by_id(self, goal_id: UUID) -> Goal | None:
        return self.goal if goal_id == self.goal.id else None

    async def save(self, goal: Goal) -> Goal:
        self.goal, self.saves = goal, self.saves + 1
        return goal


class _ScenarioWorld(_World):
    """Three future sessions of 90 minutes and one missed one; the learner stopped 9 days ago."""

    def __init__(self) -> None:
        super().__init__()
        self.roadmap.last_study_activity_at = NOW - timedelta(days=9)
        self.goals = _Goals(
            Goal(
                id=self.roadmap.goal_id,
                user_id=self.uid,
                title="Docker",
                target_date=self.roadmap.target_date,
                created_at=NOW,
                updated_at=NOW,
            )
        )
        self.pauses = _Pauses()
        self.blocks = _FakeBlockRepo()

    @property
    def shared(self) -> dict[str, Any]:
        return {
            "goal_repo": self.goals,
            "roadmap_repo": self.roadmaps,
            "milestone_repo": self.milestones,
            "proposal_repo": self.proposals,
            "schedule_repo": _FakeScheduleRepo(),
            "block_repo": self.blocks,
            "availability_query_port": self.availability,
            "execution_sync_port": self.exec,
            "learner_profile_port": _Profile(),
            "user_query_port": _User(),
            "calendar_connection_query_port": None,
            "uow": self.uow,
        }

    @property
    def dormancy(self) -> RoadmapDormancyReader:
        return RoadmapDormancyReader(pause_record_port=self.pauses, user_query_port=_User())  # type: ignore[arg-type]

    async def simulate(self, **kwargs: Any) -> Any:
        return await SimulateWhatIfUseCase(**self.shared).execute(
            user_id=self.uid, roadmap_id=self.rid, now=NOW, **kwargs
        )

    async def open_reset(self, choice: ResetChoice) -> Any:
        return await InitiateResetRitualUseCase(
            roadmap_repo=self.roadmaps,  # type: ignore[arg-type]
            milestone_repo=self.milestones,  # type: ignore[arg-type]
            execution_sync_port=self.exec,  # type: ignore[arg-type]
            user_query_port=_User(),  # type: ignore[arg-type]
            dormancy_reader=self.dormancy,
            quota_facade=self.quota,  # type: ignore[arg-type]
            sse_job_store=self.sse,  # type: ignore[arg-type]
            uow=self.uow,  # type: ignore[arg-type]
        ).execute(user_id=self.uid, roadmap_id=self.rid, choice=choice, now=NOW)

    async def reset(
        self, choice: ResetChoice, plan: dict[str, Any] | None = None, llm: Any = None
    ) -> Any:
        return await ExecuteResetRitualUseCase(
            **self.shared,
            learner_memory_port=None,
            dormancy_reader=self.dormancy,
            quota_facade=self.quota,  # type: ignore[arg-type]
            llm_provider=llm or StubLLMAdapter([plan or GENTLE]),
            sse_job_store=self.sse,  # type: ignore[arg-type]
        ).execute(
            job_id=uuid4(),
            user_id=self.uid,
            roadmap_id=self.rid,
            reservation_id=uuid4(),
            choice=choice,
            now=NOW,
        )

    async def apply_draft(self, proposal_id: UUID, **kwargs: Any) -> _FakeChangeLogPort:
        log = _FakeChangeLogPort()
        deps = {k: v for k, v in self.shared.items() if k != "learner_profile_port"}
        await ApplyScheduleProposalUseCase(**deps, schedule_change_log_port=log).execute(  # type: ignore[arg-type]
            user_id=self.uid, roadmap_id=self.rid, proposal_id=proposal_id, now=NOW, **kwargs
        )
        return log

    def split_into_milestones(self) -> list[Milestone]:
        """Milestone 1 holds the missed and first future session; 2 and 3 hold one each."""
        extra = [
            Milestone(
                id=uuid4(),
                roadmap_id=self.rid,
                title=f"Chặng {order}",
                sequence_order=order,
                estimated_effort_minutes=90,
                status=MilestoneStatus.APPROVED,
                created_at=NOW,
                updated_at=NOW,
            )
            for order in (2, 3)
        ]
        self.milestones._milestones.extend(extra)
        self.exec.tasks = [
            *self.late,
            self.future[0],
            replace(self.future[1], milestone_id=extra[0].id),
            replace(self.future[2], milestone_id=extra[1].id),
        ]
        return extra


def _minutes_by_day(proposal: Any) -> Counter[str]:
    days: Counter[str] = Counter()
    for block in proposal.proposal_data["schedule_blocks"]:
        days[str(block["block_date"])] += int(block["scheduled_duration_minutes"])
    return days


# --- What-if -------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_what_if_caps_each_day_and_costs_nothing() -> None:
    world = _ScenarioWorld()
    view = await world.simulate(daily_minutes=60)
    proposal = view.proposal
    assert proposal.proposal_type is ScheduleProposalType.WHAT_IF_SIMULATION
    days = _minutes_by_day(proposal)
    assert sum(days.values()) == 360
    assert max(days.values()) <= 60
    facts = proposal.proposal_data["what_if"]
    assert facts["daily_minutes"] == 60
    assert facts["projected_end_date"] == max(days)
    assert facts["current_end_date"] == "2026-11-18"
    assert facts["fits_current_availability"] is True
    assert world.quota.reserved == []


@pytest.mark.asyncio
async def test_more_minutes_a_day_finish_no_later() -> None:
    slow = (await _ScenarioWorld().simulate(daily_minutes=30)).proposal.proposal_data["what_if"]
    fast = (await _ScenarioWorld().simulate(daily_minutes=120)).proposal.proposal_data["what_if"]
    assert fast["projected_end_date"] < slow["projected_end_date"]


@pytest.mark.asyncio
async def test_a_new_deadline_is_saved_only_when_applied() -> None:
    world = _ScenarioWorld()
    old, new = world.roadmap.target_date, date(2026, 12, 25)
    proposal = (await world.simulate(target_date=new)).proposal
    assert (world.roadmap.target_date, world.goals.goal.target_date) == (old, old)
    log = await world.apply_draft(proposal.id)
    assert world.roadmaps._roadmap.target_date == new
    assert world.goals.goal.target_date == new
    assert log.logs[0]["reason"] == "Áp dụng kịch bản học giả định"


@pytest.mark.asyncio
async def test_what_if_never_silently_replaces_another_draft() -> None:
    world = _ScenarioWorld()
    first = await world.reset(LIGHT_CHOICE)
    with pytest.raises(UnappliedDraftExistsError):
        await world.simulate(daily_minutes=60)
    assert await world.proposals.get_current_draft(world.rid) is first
    replaced = await world.simulate(daily_minutes=60, replace_existing_draft=True)
    # A second try replaces the previous simulation without asking.
    again = await world.simulate(daily_minutes=90)
    assert replaced.proposal.id != again.proposal.id


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kwargs", "status", "code"),
    [
        ({}, RoadmapStatus.ACTIVE, "WHAT_IF_ASSUMPTION_REQUIRED"),
        ({"target_date": TODAY}, RoadmapStatus.ACTIVE, "WHAT_IF_TARGET_DATE_IN_PAST"),
        ({"daily_minutes": 60}, RoadmapStatus.PAUSED, "ROADMAP_NOT_ACTIVE"),
    ],
)
async def test_what_if_rejects_bad_requests(
    kwargs: dict[str, Any], status: RoadmapStatus, code: str
) -> None:
    world = _ScenarioWorld()
    world.roadmap.status = status
    with pytest.raises(PlanningDomainError) as err:
        await world.simulate(**kwargs)
    assert err.value.code == code
    assert world.proposals.proposals == {}


@pytest.mark.asyncio
async def test_what_if_hides_other_learners_roadmaps() -> None:
    world = _ScenarioWorld()
    world.uid = uuid4()
    with pytest.raises(PlanningDomainError) as err:
        await world.simulate(daily_minutes=60)
    assert err.value.code == "ROADMAP_NOT_FOUND"


# --- Dormancy ------------------------------------------------------------------------------------


def test_paused_days_do_not_count_as_idle() -> None:
    last, today = date(2026, 11, 1), date(2026, 11, 11)
    assert idle_study_days(last_activity=last, today=today) == 10
    pauses = [(date(2026, 11, 3), date(2026, 11, 6)), (date(2026, 11, 5), date(2026, 11, 7))]
    assert idle_study_days(last_activity=last, today=today, pauses=pauses) == 5
    assert idle_study_days(last_activity=today, today=last) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("days_ago", "status", "dormant"),
    [
        (6, RoadmapStatus.ACTIVE, False),
        (7, RoadmapStatus.ACTIVE, True),
        (30, RoadmapStatus.PAUSED, False),
    ],
)
async def test_dormant_starts_on_day_seven(
    days_ago: int, status: RoadmapStatus, dormant: bool
) -> None:
    world = _ScenarioWorld()
    world.roadmap.status = status
    world.roadmap.last_study_activity_at = NOW - timedelta(days=days_ago)
    state = await world.dormancy.read(user_id=world.uid, roadmaps=[world.roadmap], now=NOW)
    assert (world.rid in state and state[world.rid].is_dormant) is dormant


# --- Reset ritual --------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_reset_holds_one_credit_only_for_a_dormant_roadmap() -> None:
    world = _ScenarioWorld()
    assert (await world.open_reset(LIGHT_CHOICE)).job_type == "RESET_RITUAL"
    assert world.quota.reserved == ["OVERDUE_RECOVERY"]

    awake = _ScenarioWorld()
    awake.roadmap.last_study_activity_at = NOW - timedelta(days=2)
    with pytest.raises(PlanningDomainError) as err:
        await awake.open_reset(LIGHT_CHOICE)
    assert err.value.code == "ROADMAP_NOT_DORMANT"
    with pytest.raises(PlanningDomainError) as one_milestone:
        await _ScenarioWorld().open_reset(RESCOPE_CHOICE)
    assert one_milestone.value.code == "NO_MILESTONE_TO_DEFER"
    assert awake.quota.reserved == []


@pytest.mark.asyncio
async def test_light_restart_keeps_the_first_week_to_thirty_minutes_a_day() -> None:
    world = _ScenarioWorld()
    proposal = await world.reset(LIGHT_CHOICE)
    days = _minutes_by_day(proposal)
    week_end = (TODAY + timedelta(days=6)).isoformat()
    first_week = {d: m for d, m in days.items() if d <= week_end}
    assert first_week and max(first_week.values()) <= 30
    assert sum(days.values()) == 360
    assert world.quota.outcome == "COMMITTED"

    view = await GetCurrentScheduleProposalUseCase(
        roadmap_repo=world.roadmaps,  # type: ignore[arg-type]
        proposal_repo=world.proposals,  # type: ignore[arg-type]
        execution_sync_port=world.exec,  # type: ignore[arg-type]
    ).execute(user_id=world.uid, roadmap_id=world.rid)
    facts = view.diff_summary["reset"]
    assert facts["first_week_minutes"] == sum(first_week.values())
    assert facts["idle_days"] == 9
    assert facts["rationale"] == GENTLE["rationale"]


@pytest.mark.asyncio
async def test_apply_clears_dormant_and_counts_one_ritual() -> None:
    world = _ScenarioWorld()
    proposal = await world.reset(LIGHT_CHOICE)
    assert world.roadmap.reset_ritual_count == 0
    log = await world.apply_draft(proposal.id)
    roadmap = world.roadmaps._roadmap
    assert roadmap.reset_ritual_count == 1
    assert roadmap.weekly_reschedule_used == 0
    state = await world.dormancy.read(user_id=world.uid, roadmaps=[roadmap], now=NOW)
    assert state[world.rid].is_dormant is False
    assert log.logs[0]["disruption_category"] == "LEGITIMATE_HEALTH"


@pytest.mark.asyncio
async def test_rescope_defers_the_chosen_milestone_to_the_backlog() -> None:
    world = _ScenarioWorld()
    _, last = world.split_into_milestones()
    proposal = await world.reset(RESCOPE_CHOICE, GENTLE | {"deferred_milestone_orders": [3]})
    facts = proposal.proposal_data["reset"]
    assert facts["deferred_milestones"] == [{"id": str(last.id), "title": "Chặng 3"}]
    assert facts["rationale"] == GENTLE["rationale"]
    tasks = {t["task_id"]: t for t in proposal.proposal_data["tasks"]}
    deferred = tasks[str(world.future[2].task_id)]
    assert deferred["scheduled_date"] is None
    assert len(tasks) == 4  # nothing is lost


@pytest.mark.asyncio
async def test_rescope_keeps_a_milestone_that_kept_work_still_needs() -> None:
    world = _ScenarioWorld()
    world.split_into_milestones()
    # The session in milestone 3 needs the one in milestone 2, so 2 cannot wait alone.
    world.exec.dependencies = [
        ExistingTaskDependencyDTO(
            predecessor_id=world.future[1].task_id,
            successor_id=world.future[2].task_id,
            is_mandatory=True,
        )
    ]
    proposal = await world.reset(RESCOPE_CHOICE, GENTLE | {"deferred_milestone_orders": [2]})
    facts = proposal.proposal_data["reset"]
    assert [m["title"] for m in facts["deferred_milestones"]] == ["Chặng 3"]
    # The AI explained a different choice, so its words must not be shown.
    assert facts["rationale"] != GENTLE["rationale"]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["ai_down", "bad_payload", "no_room"])
async def test_every_reset_failure_returns_the_credit(failure: str) -> None:
    world = _ScenarioWorld()

    class _Down(StubLLMAdapter):
        async def generate_structured(self, **_: Any) -> Any:
            raise PermissionError("403 forbidden")

    llm: Any = None
    if failure == "ai_down":
        llm = _Down()
    elif failure == "bad_payload":
        llm = StubLLMAdapter([GENTLE | {"ramp_up_load_percent": 5} for _ in range(6)])
    else:
        world.availability = _FakeAvailabilityPort(slots=[])
    with pytest.raises(Exception):  # noqa: B017 - the job must fail whatever the cause
        await world.reset(LIGHT_CHOICE, llm=llm)
    assert world.quota.outcome == "RELEASED"
    assert world.proposals.proposals == {}
    assert world.sse.events[-1]["event"] == "failed"

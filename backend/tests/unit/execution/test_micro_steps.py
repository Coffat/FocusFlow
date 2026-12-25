"""UC-EXEC-06: the AI suggests short steps, the learner confirms, no study time gets lost."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from uuid6 import uuid7

from src.account.public_api import QuotaExceededError
from src.execution.application.dtos.execution_dtos import MicroStepDTO
from src.execution.application.use_cases.micro_step_use_cases import (
    SplitTaskUseCase,
    SuggestMicroStepsUseCase,
)
from src.execution.domain.exceptions.execution_exceptions import ExecutionDomainError
from src.execution.domain.models.task import Task, TaskDependency, TaskStatus
from src.execution.domain.services.micro_step_placer import StudySlot, place_in_order
from src.execution.presentation.routers import _handle_execution_error
from src.planning.public_api import ExecutionWeekScheduleBlockDTO
from tests.helpers.llm_stubs import StubLLMAdapter
from tests.helpers.overdue_recovery import FakeQuota
from tests.unit.execution.test_execution_use_cases import (
    FakeChangeLogPort,
    FakePlanningBridge,
    FakeTaskRepo,
    FakeUow,
)

NOW = datetime(2026, 11, 18, 3, 0, tzinfo=UTC)
TOMORROW = date(2026, 11, 19)
START = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)
AI_STEPS: dict[str, Any] = {
    "steps": [
        {"title": "Đọc phần mở đầu", "description": "Ghi ra ba ý chính.", "estimated_minutes": 25},
        {"title": "Chạy ví dụ đầu", "description": "Chạy được là xong.", "estimated_minutes": 30},
    ],
    "rationale": "Bắt đầu bằng phần đọc ngắn để dễ vào việc.",
}


class _Uow(FakeUow):
    def __init__(self) -> None:
        super().__init__()
        self.rolled_back = False

    async def rollback(self) -> None:
        self.rolled_back = True


class _Bridge(FakePlanningBridge):
    blocks: list[ExecutionWeekScheduleBlockDTO] = []

    async def get_week_schedule_blocks(
        self, user_id: UUID, start_date: date, end_date: date
    ) -> list[ExecutionWeekScheduleBlockDTO]:
        return [b for b in self.blocks if start_date <= b.block_date <= end_date]


class _World:
    def __init__(self, *, minutes: int = 120, postponed: int = 0, **task: Any) -> None:
        self.uid, self.rid, self.mid = uuid7(), uuid7(), uuid7()
        self.before, self.after = self._task("Before", 30), self._task("After", 30)
        self.task = self._task("Học Docker", minutes, reschedule_count=postponed, **task)
        self.repo = FakeTaskRepo(
            [self.before, self.task, self.after],
            [self._edge(self.before, self.task), self._edge(self.task, self.after)],
        )
        self.bridge = _Bridge(user_id=self.uid, roadmap_id=self.rid)
        self.log, self.uow, self.quota = FakeChangeLogPort(), _Uow(), FakeQuota()

    def _task(self, title: str, minutes: int, **kwargs: Any) -> Task:
        return Task(
            roadmap_id=self.rid,
            milestone_id=self.mid,
            title=title,
            estimated_minutes=minutes,
            created_at=NOW,
            updated_at=NOW,
            **kwargs,
        )

    def _edge(self, a: Task, b: Task) -> TaskDependency:
        return TaskDependency(predecessor_id=a.id, successor_id=b.id, roadmap_id=self.rid)

    def give_blocks(self, *blocks: tuple[datetime, int]) -> None:
        self.bridge.blocks = [
            ExecutionWeekScheduleBlockDTO(
                id=uuid7(),
                roadmap_id=self.rid,
                roadmap_title="R",
                roadmap_status="ACTIVE",
                official_schedule_id=uuid7(),
                task_id=self.task.id,
                sequence_in_task=i + 1,
                block_type="STUDY",
                block_date=start.date(),
                start_time=start,
                end_time=start + timedelta(minutes=minutes),
                scheduled_duration_minutes=minutes,
                is_protected=False,
                status="PLANNED",
                sync_status="SYNCED",
            )
            for i, (start, minutes) in enumerate(blocks)
        ]
        self.task.scheduled_date = blocks[0][0].date()

    def edges(self) -> set[tuple[UUID, UUID]]:
        return {(d.predecessor_id, d.successor_id) for d in self.repo.deps}

    async def suggest(self, llm: Any = None) -> Any:
        return await SuggestMicroStepsUseCase(
            task_repo=self.repo,
            planning_bridge=self.bridge,
            llm_provider=llm or StubLLMAdapter([AI_STEPS]),
            quota_facade=self.quota,  # type: ignore[arg-type]
            uow=self.uow,
        ).execute(user_id=self.uid, task_id=self.task.id)

    async def split(self, *minutes: int) -> Any:
        return await SplitTaskUseCase(
            task_repo=self.repo,
            planning_bridge=self.bridge,
            schedule_change_log_port=self.log,
            uow=self.uow,
        ).execute(
            user_id=self.uid,
            task_id=self.task.id,
            steps=[MicroStepDTO(f"Bước {i}", None, m) for i, m in enumerate(minutes, 1)],
            now=NOW,
        )


@pytest.mark.asyncio
async def test_suggestion_costs_one_credit_and_stores_nothing() -> None:
    world = _World()
    result = await world.suggest()
    assert [s.estimated_minutes for s in result.steps] == [25, 30]
    assert result.remaining_minutes == 65
    assert world.quota.reserved == ["TASK_DECOMPOSITION"]
    assert world.quota.outcome == "COMMITTED"
    assert len(world.repo.tasks) == 3
    assert world.uow.rolled_back  # no open transaction while the AI is thinking


@pytest.mark.asyncio
async def test_suggestion_longer_than_the_task_is_shortened() -> None:
    world = _World(minutes=40, postponed=3)
    result = await world.suggest()
    assert sum(s.estimated_minutes for s in result.steps) <= 40
    assert all(s.estimated_minutes >= 15 for s in result.steps)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["ai_down", "bad_payload"])
async def test_ai_failure_returns_the_credit(failure: str) -> None:
    class _Down(StubLLMAdapter):
        async def generate_structured(self, **_: Any) -> Any:
            raise PermissionError("403 forbidden")

    llm = _Down() if failure == "ai_down" else StubLLMAdapter([{"steps": []} for _ in range(6)])
    world = _World()
    with pytest.raises(ExecutionDomainError) as err:
        await world.suggest(llm)
    assert err.value.code == "AI_UNAVAILABLE"
    assert "403" not in err.value.message
    assert world.quota.outcome == "RELEASED"
    assert _handle_execution_error(err.value).status_code == 503


@pytest.mark.asyncio
async def test_running_out_of_credits_is_reported_as_such() -> None:
    world = _World()

    async def _empty(*_: Any, **__: Any) -> UUID:
        raise QuotaExceededError()

    world.quota.reserve_quota = _empty  # type: ignore[method-assign]
    with pytest.raises(QuotaExceededError) as err:
        await world.suggest()
    assert _handle_execution_error(err.value).status_code == 429


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("minutes", "postponed", "status", "allowed"),
    [
        (60, 0, TaskStatus.TODO, True),
        (59, 0, TaskStatus.TODO, False),
        (45, 3, TaskStatus.TODO, True),
        (29, 3, TaskStatus.TODO, False),
        (120, 0, TaskStatus.IN_PROGRESS, False),
        (120, 0, TaskStatus.COMPLETED, False),
    ],
)
async def test_only_long_or_stalled_waiting_tasks_can_be_split(
    minutes: int, postponed: int, status: TaskStatus, allowed: bool
) -> None:
    world = _World(minutes=minutes, postponed=postponed, status=status)
    if allowed:
        await world.suggest()
        return
    with pytest.raises(ExecutionDomainError):
        await world.suggest()
    assert world.quota.reserved == []


@pytest.mark.asyncio
async def test_uncovered_work_stays_on_the_task_after_the_steps() -> None:
    world = _World(postponed=3)
    world.give_blocks((START, 60), (START + timedelta(days=2), 60))
    result = await world.split(30, 30)
    one, two = (v.task for v in result.steps)
    rest = result.original_task.task
    assert (one.scheduled_start, two.scheduled_start) == (START, START + timedelta(minutes=30))
    assert (rest.estimated_minutes, rest.scheduled_date) == (60, date(2026, 11, 21))
    assert (rest.status, rest.reschedule_count) == (TaskStatus.TODO, 0)
    assert one.parent_task_id == rest.id
    assert world.edges() == {
        (world.before.id, one.id),
        (one.id, two.id),
        (two.id, rest.id),
        (rest.id, world.after.id),
    }
    assert result.original_task.is_blocked
    assert world.log.logs[0]["counts_toward_budget"] is False


@pytest.mark.asyncio
async def test_a_fully_covered_task_is_replaced_and_later_tasks_wait_for_the_last_step() -> None:
    world = _World(minutes=60)
    world.give_blocks((START, 60))
    result = await world.split(30, 30)
    one, two = (v.task for v in result.steps)
    assert result.original_task.task.status is TaskStatus.CANCELLED
    assert world.edges() == {
        (world.before.id, one.id),
        (one.id, two.id),
        (two.id, world.after.id),
    }
    assert world.bridge.synced_calls[0]["new_status"] == "CANCELLED"


@pytest.mark.asyncio
async def test_a_missed_task_sends_its_steps_to_the_backlog() -> None:
    world = _World(minutes=60, postponed=3)
    world.give_blocks((NOW - timedelta(days=2), 60))
    result = await world.split(15, 15)
    assert [v.task.scheduled_date for v in result.steps] == [None, None]
    rest = result.original_task.task
    assert (rest.estimated_minutes, rest.scheduled_date) == (30, None)


@pytest.mark.asyncio
async def test_a_day_without_hours_is_shared_by_the_steps() -> None:
    world = _World(minutes=60, scheduled_date=TOMORROW)
    result = await world.split(30, 15)
    days = [v.task.scheduled_date for v in (*result.steps, result.original_task)]
    assert days == [TOMORROW] * 3


@pytest.mark.asyncio
@pytest.mark.parametrize("minutes", [(30,), (30, 45), (10, 30), (30, 30, 15)])
async def test_invalid_steps_change_nothing(minutes: tuple[int, ...]) -> None:
    world = _World(minutes=60)
    with pytest.raises(ExecutionDomainError) as err:
        await world.split(*minutes)
    assert err.value.code == "INVALID_MICRO_STEPS"
    assert len(world.repo.tasks) == 3
    assert not world.uow.committed


@pytest.mark.asyncio
async def test_a_second_click_cannot_split_twice() -> None:
    world = _World()
    await world.split(30, 30)
    with pytest.raises(ExecutionDomainError) as err:
        await world.split(15, 15)
    assert err.value.code == "TASK_ALREADY_SPLIT"
    assert _handle_execution_error(err.value).status_code == 409


def test_a_piece_that_does_not_fit_leaves_the_later_ones_unplaced() -> None:
    slot = StudySlot(TOMORROW, START, START + timedelta(minutes=40))
    placed = place_in_order([30, 30, 10], [slot])
    assert [p is not None for p in placed] == [True, False, False]
    assert place_in_order([30], []) == [None]

"""FR-TASK-002: input-order invariance and duplicate/cancelled edge semantics."""

from itertools import permutations
from uuid import UUID

from src.execution.domain.models.task import Task, TaskDependency, TaskStatus
from src.execution.domain.services.backlog_priority_ranker import BacklogPriorityRanker


def test_equal_priority_is_stable_across_all_input_permutations() -> None:
    tasks = [Task(id=UUID(int=i), title=f"Task {i}") for i in (3, 1, 2)]
    for ordering in permutations(tasks):
        ranked = BacklogPriorityRanker.rank(ordering)
        assert [item.task.id.int for item in ranked] == [1, 2, 3]
        assert [item.priority_rank for item in ranked] == [1, 2, 3]


def test_duplicate_and_cancelled_successors_do_not_inflate_priority() -> None:
    first = Task(id=UUID(int=1), title="One live successor")
    second = Task(id=UUID(int=2), title="Two live successors")
    edges = [
        TaskDependency(predecessor_id=first.id, successor_id=UUID(int=3)),
        TaskDependency(predecessor_id=first.id, successor_id=UUID(int=3)),
        TaskDependency(predecessor_id=first.id, successor_id=UUID(int=4)),
        TaskDependency(predecessor_id=second.id, successor_id=UUID(int=5)),
        TaskDependency(predecessor_id=second.id, successor_id=UUID(int=6)),
    ]
    statuses = {UUID(int=i): TaskStatus.TODO for i in (3, 5, 6)}
    statuses[UUID(int=4)] = TaskStatus.CANCELLED
    ranked = BacklogPriorityRanker.rank(
        [first, second], dependencies=edges, active_task_statuses=statuses
    )
    assert [(item.task.id.int, item.out_degree) for item in ranked] == [(2, 2), (1, 1)]

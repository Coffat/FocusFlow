"""The roadmap view shows how far each milestone is, read from its tasks."""

import pytest

from src.planning.domain.models.milestone import Milestone, MilestoneStatus


@pytest.mark.parametrize(
    ("stored", "tasks", "expected"),
    [
        ("APPROVED", ["TODO", "TODO"], "APPROVED"),
        ("APPROVED", ["COMPLETED", "TODO"], "IN_PROGRESS"),
        ("APPROVED", ["IN_PROGRESS"], "IN_PROGRESS"),
        ("APPROVED", ["COMPLETED", "CANCELLED"], "COMPLETED"),
        ("APPROVED", ["CANCELLED"], "APPROVED"),
        ("APPROVED", [], "APPROVED"),
        ("PENDING", ["COMPLETED"], "PENDING"),
    ],
)
def test_progress_comes_from_the_tasks(stored: str, tasks: list[str], expected: str) -> None:
    milestone = Milestone(
        title="Chặng 1", estimated_effort_minutes=60, status=MilestoneStatus(stored)
    )
    assert milestone.progress_status(tasks) == expected

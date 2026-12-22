"""Every DRAFT view must report how many sessions Apply would preserve and replace."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

import pytest
from uuid6 import uuid7

from src.execution.public_api import ExistingScheduledTaskDTO
from src.planning.application.use_cases.proposal_management_use_cases import (
    summarize_replaced_tasks,
)
from src.planning.domain.models.schedule import ScheduleProposalType


def _task(roadmap_id: UUID, status: str, **overrides: Any) -> ExistingScheduledTaskDTO:
    return ExistingScheduledTaskDTO(
        task_id=uuid7(),
        roadmap_id=roadmap_id,
        milestone_id=uuid7(),
        title="Docker",
        estimated_minutes=60,
        scheduled_date=date(2026, 12, 23),
        scheduled_start=None,
        scheduled_end=None,
        status=status,
        **overrides,
    )


@pytest.mark.parametrize(
    ("proposal_type", "expected_replaced"),
    [
        (ScheduleProposalType.INITIAL_SCHEDULE, 2),
        (ScheduleProposalType.SCHEDULE_ONLY_REOPTIMIZE, 2),
        # Applying a remedial insertion only adds a block; nothing is replaced.
        (ScheduleProposalType.REVISION_INSERT, 0),
    ],
)
def test_counts_match_what_apply_does(
    proposal_type: ScheduleProposalType, expected_replaced: int
) -> None:
    rid = uuid7()
    tasks = [
        _task(rid, "COMPLETED"),
        _task(rid, "TODO"),
        _task(rid, "IN_PROGRESS"),
        # Learner-applied remedial work survives a full re-plan.
        _task(rid, "TODO", task_kind="REVISION"),
    ]

    assert summarize_replaced_tasks(tasks, proposal_type) == {
        "preserved_completed_tasks_count": 1,
        "replaceable_pending_tasks_count": expected_replaced,
    }

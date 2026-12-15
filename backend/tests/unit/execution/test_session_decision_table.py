"""OS-01 decision table: independently vary each predicate and threshold."""

from datetime import UTC, datetime
from itertools import product

import pytest

from src.execution.domain.models.study_session import SessionMode, SessionStatus, StudySession


@pytest.mark.parametrize(
    ("mode", "minutes", "completed", "takeaway"),
    list(product(SessionMode, [0, 9, 10, 11, 29, 30, 31], [False, True], [False, True])),
    ids=lambda value: str(value),
)
def test_os01_decision_table(
    mode: SessionMode, minutes: int, completed: bool, takeaway: bool
) -> None:
    """WB-SESSION: completed task overrides time; MVS needs both predicates."""
    session = StudySession(
        session_mode=mode,
        planned_minutes=60,
        actual_minutes=minutes,
        started_at=datetime(2026, 12, 13, tzinfo=UTC),
    )
    # Oracle taken from SRS OS-01, independent of the implementation's constants.
    qualifying = completed or (mode == SessionMode.STANDARD and minutes >= 30)
    qualifying = qualifying or (mode == SessionMode.MVS and minutes >= 10 and takeaway)
    expected = SessionStatus.PARTIAL_COMPLETED if qualifying else SessionStatus.CANCELLED
    assert (
        session.evaluate_early_stop_status(
            has_completed_task=completed, has_valid_takeaway=takeaway
        )
        == expected
    )

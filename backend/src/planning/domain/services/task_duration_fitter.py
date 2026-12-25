"""Fit AI task durations to the learner's usual study windows (EXP-20 rerun, D15)."""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Any

from src.planning.domain.services.validation_types import AI_BLOCK_MIN_MINUTES

# From this length on, a window holds a 45-minute task whole, so any 15-minute step fits.
_ANY_DURATION_WINDOW_MINUTES = AI_BLOCK_MIN_MINUTES * 3 // 2


def fit_task_durations_to_window(
    tasks: Sequence[dict[str, Any]], *, usual_window_minutes: int
) -> list[dict[str, Any]]:
    """Return copies of `tasks` whose durations can be split into the learner's usual windows.

    A session lasts at least 30 minutes, so a 45-minute task can not be split and waits for a
    rare long day, holding back every task that depends on it. When the usual window is that
    short, the minutes above a multiple of 30 move to a later task of the same milestone. The
    effort of each milestone is unchanged; a remainder under 30 minutes stays on its last task.
    """
    fitted = [dict(task) for task in tasks]
    if not AI_BLOCK_MIN_MINUTES <= usual_window_minutes < _ANY_DURATION_WINDOW_MINUTES:
        return fitted
    return round_durations_to_half_hours(fitted)


def round_durations_to_half_hours(
    tasks: Sequence[dict[str, Any]], *, fixed_task_ids: Collection[str] = ()
) -> list[dict[str, Any]]:
    """Return copies whose durations are multiples of 30, moving the rest within each milestone.

    Such durations fill a 60-minute day completely where a 45-minute task wastes a quarter of it.
    Tasks in `fixed_task_ids` (timed exams) keep their length.
    """
    fitted = [dict(task) for task in tasks]
    odd_by_milestone: dict[str, list[dict[str, Any]]] = {}
    for task in fitted:
        minutes = task.get("estimated_minutes")
        if (
            isinstance(minutes, int)
            and minutes > AI_BLOCK_MIN_MINUTES
            and minutes % AI_BLOCK_MIN_MINUTES
            and str(task.get("task_id")) not in fixed_task_ids
        ):
            odd_by_milestone.setdefault(str(task.get("milestone_id")), []).append(task)

    for odd_tasks in odd_by_milestone.values():
        carried = 0
        for task in odd_tasks:
            extra = task["estimated_minutes"] % AI_BLOCK_MIN_MINUTES
            task["estimated_minutes"] -= extra
            carried += extra
            if carried >= AI_BLOCK_MIN_MINUTES:
                task["estimated_minutes"] += AI_BLOCK_MIN_MINUTES
                carried -= AI_BLOCK_MIN_MINUTES
        odd_tasks[-1]["estimated_minutes"] += carried
    return fitted

"""DORMANT is derived, never stored: an ACTIVE roadmap without a study session for 7+ days."""

from collections.abc import Iterable
from datetime import date, timedelta

DORMANT_AFTER_DAYS = 7


def idle_study_days(
    *, last_activity: date, today: date, pauses: Iterable[tuple[date, date]] = ()
) -> int:
    """Days since the last session, leaving out every day the learner had paused the roadmap."""
    if today <= last_activity:
        return 0
    paused: set[date] = set()
    for start, end in pauses:
        day = max(start, last_activity + timedelta(days=1))
        while day <= min(end, today):
            paused.add(day)
            day += timedelta(days=1)
    return (today - last_activity).days - len(paused)

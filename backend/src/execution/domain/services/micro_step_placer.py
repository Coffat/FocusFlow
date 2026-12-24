"""Put micro-steps into the time the original task already owned, so no other session moves."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta


@dataclass(frozen=True, slots=True)
class StudySlot:
    day: date
    start: datetime
    end: datetime


def place_in_order(minutes: Sequence[int], slots: Sequence[StudySlot]) -> list[StudySlot | None]:
    """One slot per piece, in order. The first piece that does not fit leaves the rest unplaced."""
    placed: list[StudySlot | None] = []
    ordered = sorted(slots, key=lambda s: s.start)
    index = 0
    cursor = ordered[0].start if ordered else None
    for piece in minutes:
        length = timedelta(minutes=piece)
        while cursor is not None and cursor + length > ordered[index].end:
            index += 1
            cursor = ordered[index].start if index < len(ordered) else None
        if cursor is None:
            placed.append(None)
            continue
        placed.append(StudySlot(day=ordered[index].day, start=cursor, end=cursor + length))
        cursor += length
    return placed

"""Soft preferences for already feasible local-time intervals in Planning and Evaluation."""

from dataclasses import dataclass

_PERIODS = ((0, "NIGHT"), (300, "MORNING"), (720, "AFTERNOON"), (1080, "EVENING"), (1380, "NIGHT"))


@dataclass(frozen=True, slots=True)
class StudyWindow:
    weekday: int
    start: int
    end: int
    energy: str = "MEDIUM"
    preferred_period: str = "ANY"


@dataclass(frozen=True, slots=True)
class StudyPreferences:
    windows: tuple[StudyWindow, ...] = ()
    peaks: tuple[str, ...] = ()
    enabled: bool = True

    @property
    def has_preferences(self) -> bool:
        return self.enabled and bool(
            self.peaks
            or any(w.energy != "MEDIUM" or w.preferred_period != "ANY" for w in self.windows)
        )

    def chronological(self) -> "StudyPreferences":
        return StudyPreferences(self.windows, enabled=False)

    def on_day(self, weekday: int) -> tuple[StudyWindow, ...]:
        return tuple(w for w in self.windows if w.weekday == weekday)

    def rank(
        self,
        intervals: list[tuple[int, int]],
        weekday: int,
        duration: int,
        *,
        priority: bool,
        earliest: int = 0,
    ) -> list[tuple[int, int]]:
        """Rank starts within one day. Keep original intervals as fallback for splits."""
        if not self.enabled:
            return intervals
        windows = self.on_day(weekday)
        if not windows and not self.peaks:
            return intervals
        scores: dict[tuple[int, int], int] = {}
        for start, end in intervals:
            first = max(start, earliest)
            candidates = {first}
            candidates.update(m for m, _ in _PERIODS if first < m and m + duration <= end)
            candidates.update(
                w.start for w in windows if first < w.start and w.start + duration <= end
            )
            for minute in sorted(candidates):
                window = next((w for w in windows if w.start <= minute < w.end), None)
                period = next(name for m, name in reversed(_PERIODS) if m <= minute % 1440)
                energy = {"HIGH": 1, "LOW": -1}.get(window.energy, 0) if window else 0
                # TODO(spec): calibrate weights against accepted suggestions. Never trade days.
                score = energy * (4 if priority else 1)
                if period in self.peaks:
                    score += max(0, 2 - self.peaks.index(period))
                if window and window.preferred_period == period:
                    score += 1
                scores[(start if minute == first else minute, end)] = score
        return sorted(scores, key=lambda iv: -scores[iv])

"""Pure Skill Mastery update policy (SRS UC-20: Skill Mastery Tracking + Intelligent Revision).

Turns one piece of verified evidence (a Prove Mode result for a concept) into the next mastery
state: blended score, mastery level, mistake pattern and the next spaced-repetition review date.

Design notes
- Evidence-weighted blending: the first evidence sets the score; later evidence moves it by
  ``max(min_new_weight, 1 / (evidence_count + 1))`` so one lucky retake cannot erase history,
  while recent evidence still matters (floor) for learners who genuinely improve.
- MASTERED additionally requires spaced confirmation (``mastered_min_passes`` consecutive passes);
  a single high score caps at PROFICIENT.
- Leitner-style intervals: each consecutive pass advances one box; a failure resets to box 1.
- No I/O and no clock access: ``now`` is always passed in.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum


class MasteryLevel(StrEnum):
    NOVICE = "NOVICE"
    DEVELOPING = "DEVELOPING"
    PROFICIENT = "PROFICIENT"
    MASTERED = "MASTERED"


class EvidenceType(StrEnum):
    """Only verified evidence moves mastery; ticking a task as done is deliberately not here."""

    PROVE_MODE = "PROVE_MODE"


class MistakeCategory(StrEnum):
    """SRS Mistake Intelligence taxonomy (mistake_taxonomy_json)."""

    MISSING_FOUNDATION = "MISSING_FOUNDATION"
    CONCEPT_MISCONCEPTION = "CONCEPT_MISCONCEPTION"
    PROCESS_ERROR = "PROCESS_ERROR"
    LACK_OF_PRACTICE = "LACK_OF_PRACTICE"


@dataclass(frozen=True, slots=True)
class MasteryPolicyConfig:
    min_new_weight: float = 0.35
    pass_threshold: float = 0.70
    review_intervals_days: tuple[int, ...] = (1, 3, 7, 14, 30)
    fail_interval_days: int = 1
    developing_threshold: float = 0.50
    proficient_threshold: float = 0.75
    mastered_threshold: float = 0.90
    mastered_min_passes: int = 2

    def __post_init__(self) -> None:
        if not 0 < self.min_new_weight <= 1:
            raise ValueError("min_new_weight must be in (0, 1]")
        if not self.review_intervals_days or any(d <= 0 for d in self.review_intervals_days):
            raise ValueError("review_intervals_days must be positive")
        if not (
            0
            <= self.developing_threshold
            <= self.proficient_threshold
            <= self.mastered_threshold
            <= 1
        ):
            raise ValueError("level thresholds must be ordered within [0, 1]")


@dataclass(frozen=True, slots=True)
class MasteryEvidence:
    score: float
    evidence_type: EvidenceType = EvidenceType.PROVE_MODE
    passed: bool | None = None
    mistake_categories: Sequence[str] = ()

    def __post_init__(self) -> None:
        if not 0 <= self.score <= 1:
            raise ValueError("evidence score must be between 0 and 1")


@dataclass(frozen=True, slots=True)
class MasteryState:
    score: float
    evidence_count: int
    level: MasteryLevel
    consecutive_passes: int
    review_interval_days: int
    next_review_at: datetime | None
    mistake_pattern_summary: Mapping[str, int] = field(default_factory=dict)


class MasteryPolicy:
    def __init__(self, config: MasteryPolicyConfig | None = None) -> None:
        self._config = config or MasteryPolicyConfig()

    @property
    def config(self) -> MasteryPolicyConfig:
        return self._config

    def apply(
        self,
        previous: MasteryState | None,
        evidence: MasteryEvidence,
        *,
        now: datetime,
    ) -> MasteryState:
        cfg = self._config
        passed = (
            evidence.passed if evidence.passed is not None else evidence.score >= cfg.pass_threshold
        )

        if previous is None:
            score = evidence.score
            evidence_count = 1
            prev_passes = 0
            mistakes: dict[str, int] = {}
        else:
            weight = max(cfg.min_new_weight, 1.0 / (previous.evidence_count + 1))
            score = previous.score * (1.0 - weight) + evidence.score * weight
            evidence_count = previous.evidence_count + 1
            prev_passes = previous.consecutive_passes
            mistakes = dict(previous.mistake_pattern_summary)

        for raw in evidence.mistake_categories:
            key = str(raw).strip().upper()
            if key in MistakeCategory.__members__:
                mistakes[key] = mistakes.get(key, 0) + 1

        consecutive_passes = prev_passes + 1 if passed else 0
        if passed:
            box = min(consecutive_passes, len(cfg.review_intervals_days)) - 1
            interval = cfg.review_intervals_days[box]
        else:
            interval = cfg.fail_interval_days

        score = round(max(0.0, min(1.0, score)), 4)
        return MasteryState(
            score=score,
            evidence_count=evidence_count,
            level=self.level_for(score, consecutive_passes),
            consecutive_passes=consecutive_passes,
            review_interval_days=interval,
            next_review_at=now + timedelta(days=interval),
            mistake_pattern_summary=mistakes,
        )

    def level_for(self, score: float, consecutive_passes: int) -> MasteryLevel:
        cfg = self._config
        if score >= cfg.mastered_threshold and consecutive_passes >= cfg.mastered_min_passes:
            return MasteryLevel.MASTERED
        if score >= cfg.proficient_threshold:
            return MasteryLevel.PROFICIENT
        if score >= cfg.developing_threshold:
            return MasteryLevel.DEVELOPING
        return MasteryLevel.NOVICE


__all__ = [
    "EvidenceType",
    "MasteryEvidence",
    "MasteryLevel",
    "MasteryPolicy",
    "MasteryPolicyConfig",
    "MasteryState",
    "MistakeCategory",
]

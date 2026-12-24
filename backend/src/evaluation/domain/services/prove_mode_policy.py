"""Pure Prove Mode v2 policies (SRS UC-20). No I/O, no clock access, no LLM.

Two deterministic responsibilities kept out of the LLM on purpose:

1. ``ProveScoringPolicy`` turns per-question rubric grades into the verdict. Each question has one
   pedagogical role with its own point budget (conceptual 40 / example 30 / application 30). The
   server — not the model — decides the total, the pass threshold, that an unanswered question
   scores 0, and the per-concept evidence used for Skill Mastery.
2. ``ProveAttemptPolicy`` decides whether a new attempt may start: all active milestone tasks must
   be COMPLETED (remedial REVISION tasks included, so the learner revises before retaking), an
   open attempt is resumed instead of regenerated, and a failed attempt imposes a cooldown.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum

from src.evaluation.domain.models.intelligence import MilestoneProof


class ProveQuestionRole(StrEnum):
    CONCEPTUAL = "CONCEPTUAL"
    EXAMPLE = "EXAMPLE"
    APPLICATION = "APPLICATION"


class ProveMistakeCategory(StrEnum):
    MISSING_FOUNDATION = "MISSING_FOUNDATION"
    CONCEPT_MISCONCEPTION = "CONCEPT_MISCONCEPTION"
    PROCESS_ERROR = "PROCESS_ERROR"
    LACK_OF_PRACTICE = "LACK_OF_PRACTICE"


class ProveVerdictStatus(StrEnum):
    PASSED = "PASSED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


ROLE_MAX_POINTS: Mapping[ProveQuestionRole, int] = {
    ProveQuestionRole.CONCEPTUAL: 40,
    ProveQuestionRole.EXAMPLE: 30,
    ProveQuestionRole.APPLICATION: 30,
}
DEFAULT_ROLE_BY_QUESTION_ID: Mapping[str, ProveQuestionRole] = {
    "q1": ProveQuestionRole.CONCEPTUAL,
    "q2": ProveQuestionRole.EXAMPLE,
    "q3": ProveQuestionRole.APPLICATION,
}


@dataclass(frozen=True, slots=True)
class ProvePolicyConfig:
    pass_threshold: int = 70
    retake_cooldown: timedelta = timedelta(hours=24)
    min_answer_chars: int = 15
    # An answer the grader marks as not addressing the question cannot earn more than this share
    # of its points, whatever the raw score says (guards against lenient grading).
    unaddressed_points_cap_ratio: float = 0.25
    # Passing requires EVERY role to be demonstrated: each question answered and earning at least
    # this share of its own budget. Prevents "perfect theory, skipped application" from passing
    # on the total alone (found by the golden eval: 40 + 30 + 0 = 70).
    min_role_ratio_to_pass: float = 0.4

    def __post_init__(self) -> None:
        if not 0 < self.pass_threshold <= 100:
            raise ValueError("pass_threshold must be in (0, 100]")
        if not 0 <= self.unaddressed_points_cap_ratio <= 1:
            raise ValueError("unaddressed_points_cap_ratio must be in [0, 1]")
        if not 0 <= self.min_role_ratio_to_pass <= 1:
            raise ValueError("min_role_ratio_to_pass must be in [0, 1]")


@dataclass(frozen=True, slots=True)
class ProveQuestionSpec:
    question_id: str
    role: ProveQuestionRole
    concept_keys: tuple[str, ...] = ()

    @property
    def max_points(self) -> int:
        return ROLE_MAX_POINTS[self.role]


@dataclass(frozen=True, slots=True)
class RawQuestionGrade:
    """What the grader model said about one answered question (already schema-validated)."""

    points: int
    is_addressed: bool
    mistake_category: str | None = None
    evidence: str = ""


@dataclass(frozen=True, slots=True)
class QuestionGrade:
    question_id: str
    role: ProveQuestionRole
    points: int
    max_points: int
    answered: bool
    is_addressed: bool
    mistake_category: ProveMistakeCategory | None
    evidence: str
    concept_keys: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ProveVerdict:
    total_score: int
    status: ProveVerdictStatus
    question_grades: tuple[QuestionGrade, ...]
    concept_scores: Mapping[str, float]
    mistake_categories: tuple[ProveMistakeCategory, ...]

    @property
    def passed(self) -> bool:
        return self.status is ProveVerdictStatus.PASSED


def parse_question_specs(
    question_meta: Sequence[Mapping[str, object]],
) -> tuple[ProveQuestionSpec, ...]:
    """Rebuild specs from stored `question_meta`, defaulting roles by id (q1/q2/q3)."""
    specs: list[ProveQuestionSpec] = []
    for idx, raw in enumerate(question_meta):
        qid = str(raw.get("id") or f"q{idx + 1}")
        raw_role = str(raw.get("role") or "").upper()
        role = (
            ProveQuestionRole(raw_role)
            if raw_role in ProveQuestionRole.__members__
            else DEFAULT_ROLE_BY_QUESTION_ID.get(qid, ProveQuestionRole.CONCEPTUAL)
        )
        raw_keys = raw.get("concept_keys")
        keys = (
            tuple(str(k).strip() for k in raw_keys if str(k).strip())
            if isinstance(raw_keys, (list, tuple))
            else ()
        )
        specs.append(ProveQuestionSpec(question_id=qid, role=role, concept_keys=keys))
    return tuple(specs)


class ProveScoringPolicy:
    def __init__(self, config: ProvePolicyConfig | None = None) -> None:
        self._config = config or ProvePolicyConfig()

    @property
    def config(self) -> ProvePolicyConfig:
        return self._config

    def is_answered(self, answer: str | None) -> bool:
        return len((answer or "").strip()) >= self._config.min_answer_chars

    def grade(
        self,
        *,
        specs: Sequence[ProveQuestionSpec],
        answers: Mapping[str, str],
        raw_grades: Mapping[str, RawQuestionGrade],
        vietnamese: bool = True,
    ) -> ProveVerdict:
        cfg = self._config
        grades: list[QuestionGrade] = []
        for spec in specs:
            answered = self.is_answered(answers.get(spec.question_id))
            raw = raw_grades.get(spec.question_id) if answered else None
            if raw is None:
                grades.append(
                    QuestionGrade(
                        question_id=spec.question_id,
                        role=spec.role,
                        points=0,
                        max_points=spec.max_points,
                        answered=answered,
                        is_addressed=False,
                        mistake_category=None
                        if not answered
                        else ProveMistakeCategory.LACK_OF_PRACTICE,
                        evidence=(
                            ("Không có kết quả chấm." if answered else "Chưa trả lời câu hỏi này.")
                            if vietnamese
                            else (
                                "No grading result."
                                if answered
                                else "This question was not answered."
                            )
                        ),
                        concept_keys=spec.concept_keys,
                    )
                )
                continue
            points = max(0, min(spec.max_points, int(raw.points)))
            if not raw.is_addressed:
                points = min(points, int(spec.max_points * cfg.unaddressed_points_cap_ratio))
            raw_mistake = str(raw.mistake_category or "").strip().upper()
            mistake = (
                ProveMistakeCategory(raw_mistake)
                if raw_mistake in ProveMistakeCategory.__members__
                else None
            )
            if mistake is None and points < spec.max_points * cfg.pass_threshold / 100:
                # A clearly weak answer must carry a diagnosable cause for remediation.
                mistake = ProveMistakeCategory.LACK_OF_PRACTICE
            grades.append(
                QuestionGrade(
                    question_id=spec.question_id,
                    role=spec.role,
                    points=points,
                    max_points=spec.max_points,
                    answered=True,
                    is_addressed=raw.is_addressed,
                    mistake_category=mistake,
                    evidence=raw.evidence.strip()[:400],
                    concept_keys=spec.concept_keys,
                )
            )

        max_total = sum(g.max_points for g in grades) or 100
        total = round(sum(g.points for g in grades) * 100 / max_total)
        every_role_demonstrated = all(
            g.answered and g.points >= g.max_points * cfg.min_role_ratio_to_pass for g in grades
        )
        status = (
            ProveVerdictStatus.PASSED
            if total >= cfg.pass_threshold and every_role_demonstrated
            else ProveVerdictStatus.NEEDS_REVIEW
        )
        return ProveVerdict(
            total_score=total,
            status=status,
            question_grades=tuple(grades),
            concept_scores=self._concept_scores(grades),
            mistake_categories=tuple(
                dict.fromkeys(g.mistake_category for g in grades if g.mistake_category is not None)
            ),
        )

    @staticmethod
    def _concept_scores(grades: Sequence[QuestionGrade]) -> dict[str, float]:
        earned: dict[str, int] = {}
        possible: dict[str, int] = {}
        for g in grades:
            for key in g.concept_keys:
                earned[key] = earned.get(key, 0) + g.points
                possible[key] = possible.get(key, 0) + g.max_points
        return {k: round(earned[k] / possible[k], 4) for k in earned if possible[k] > 0}


class ProveAttemptBlockReason(StrEnum):
    MILESTONE_HAS_NO_TASKS = "MILESTONE_HAS_NO_TASKS"
    MILESTONE_TASKS_INCOMPLETE = "MILESTONE_TASKS_INCOMPLETE"
    ALREADY_PROVEN = "ALREADY_PROVEN"
    PROVE_COOLDOWN_ACTIVE = "PROVE_COOLDOWN_ACTIVE"


@dataclass(frozen=True, slots=True)
class ProveAttemptDecision:
    allowed: bool
    attempt_no: int = 1
    resume_proof: MilestoneProof | None = None
    block_reason: ProveAttemptBlockReason | None = None
    retry_at: datetime | None = None
    incomplete_task_titles: tuple[str, ...] = ()
    previous_questions: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class ProveTaskState:
    title: str
    status: str


class ProveAttemptPolicy:
    def __init__(self, config: ProvePolicyConfig | None = None) -> None:
        self._config = config or ProvePolicyConfig()

    def cooldown_until(self, graded_at: datetime) -> datetime:
        return graded_at + self._config.retake_cooldown

    def decide(
        self,
        *,
        tasks: Sequence[ProveTaskState],
        attempts: Sequence[MilestoneProof],
        now: datetime,
    ) -> ProveAttemptDecision:
        graded = [a for a in attempts if a.is_graded]
        previous_questions = tuple(
            str(q.get("prompt") or "").strip()
            for a in attempts
            for q in a.questions
            if str(q.get("prompt") or "").strip()
        )
        attempt_no = len(graded) + 1

        if any(a.status == ProveVerdictStatus.PASSED.value for a in graded):
            return ProveAttemptDecision(
                allowed=False,
                attempt_no=attempt_no,
                block_reason=ProveAttemptBlockReason.ALREADY_PROVEN,
            )

        active = [t for t in tasks if t.status != "CANCELLED"]
        if not active:
            return ProveAttemptDecision(
                allowed=False,
                attempt_no=attempt_no,
                block_reason=ProveAttemptBlockReason.MILESTONE_HAS_NO_TASKS,
            )
        incomplete = tuple(t.title for t in active if t.status != "COMPLETED")
        if incomplete:
            return ProveAttemptDecision(
                allowed=False,
                attempt_no=attempt_no,
                block_reason=ProveAttemptBlockReason.MILESTONE_TASKS_INCOMPLETE,
                incomplete_task_titles=incomplete,
            )

        open_attempts = [a for a in attempts if not a.is_graded]
        if open_attempts:
            latest_open = max(open_attempts, key=lambda a: a.created_at)
            return ProveAttemptDecision(
                allowed=True,
                attempt_no=latest_open.attempt_no,
                resume_proof=latest_open,
                previous_questions=previous_questions,
            )

        if graded:
            latest = max(graded, key=lambda a: a.graded_at or a.submitted_at or a.created_at)
            graded_ts = latest.graded_at or latest.submitted_at
            retry_at = latest.next_attempt_allowed_at
            if retry_at is None and graded_ts is not None:
                retry_at = self.cooldown_until(graded_ts)
            if retry_at is not None and now < retry_at:
                return ProveAttemptDecision(
                    allowed=False,
                    attempt_no=attempt_no,
                    block_reason=ProveAttemptBlockReason.PROVE_COOLDOWN_ACTIVE,
                    retry_at=retry_at,
                )

        return ProveAttemptDecision(
            allowed=True, attempt_no=attempt_no, previous_questions=previous_questions
        )


__all__ = [
    "DEFAULT_ROLE_BY_QUESTION_ID",
    "ROLE_MAX_POINTS",
    "ProveAttemptBlockReason",
    "ProveAttemptDecision",
    "ProveAttemptPolicy",
    "ProveMistakeCategory",
    "ProvePolicyConfig",
    "ProveQuestionRole",
    "ProveQuestionSpec",
    "ProveScoringPolicy",
    "ProveTaskState",
    "ProveVerdict",
    "ProveVerdictStatus",
    "QuestionGrade",
    "RawQuestionGrade",
    "parse_question_specs",
]

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from src.evaluation.domain.models.intelligence import MilestoneProof
from src.evaluation.domain.services.prove_mode_policy import (
    ProveAttemptBlockReason,
    ProveAttemptPolicy,
    ProveMistakeCategory,
    ProveQuestionRole,
    ProveQuestionSpec,
    ProveScoringPolicy,
    ProveTaskState,
    RawQuestionGrade,
    parse_question_specs,
)

NOW = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
GOOD = "Event loop chạy coroutine theo lượt, await nhường quyền điều khiển cho task khác."

SPECS = (
    ProveQuestionSpec("q1", ProveQuestionRole.CONCEPTUAL, ("event-loop",)),
    ProveQuestionSpec("q2", ProveQuestionRole.EXAMPLE, ("event-loop", "blocking-io")),
    ProveQuestionSpec("q3", ProveQuestionRole.APPLICATION, ("async-context",)),
)


def _proof(**kw: object) -> MilestoneProof:
    base: dict[str, object] = {
        "milestone_id": uuid4(),
        "user_id": uuid4(),
        "status": "READY",
        "questions": [{"id": "q1", "prompt": "Câu hỏi cũ"}],
        "created_at": NOW - timedelta(days=2),
    }
    base.update(kw)
    return MilestoneProof(**base)  # type: ignore[arg-type]


# --- Scoring ---------------------------------------------------------------------------


def test_unanswered_question_scores_zero_even_if_grader_awards_points() -> None:
    verdict = ProveScoringPolicy().grade(
        specs=SPECS,
        answers={"q1": GOOD, "q2": "", "q3": "ok"},
        raw_grades={
            "q1": RawQuestionGrade(points=40, is_addressed=True),
            "q2": RawQuestionGrade(points=30, is_addressed=True),
            "q3": RawQuestionGrade(points=30, is_addressed=True),
        },
    )
    assert [g.points for g in verdict.question_grades] == [40, 0, 0]
    assert verdict.total_score == 40
    assert not verdict.passed


def test_skipping_hard_question_cannot_pass() -> None:
    verdict = ProveScoringPolicy().grade(
        specs=SPECS,
        answers={"q1": GOOD, "q2": GOOD, "q3": ""},
        raw_grades={
            "q1": RawQuestionGrade(points=40, is_addressed=True),
            "q2": RawQuestionGrade(points=29, is_addressed=True),
        },
    )
    assert verdict.total_score == 69
    assert not verdict.passed


def test_unaddressed_answer_is_capped_and_gets_mistake_category() -> None:
    verdict = ProveScoringPolicy().grade(
        specs=SPECS,
        answers={"q1": GOOD, "q2": GOOD, "q3": GOOD},
        raw_grades={
            "q1": RawQuestionGrade(points=38, is_addressed=False, mistake_category="nonsense"),
            "q2": RawQuestionGrade(points=30, is_addressed=True),
            "q3": RawQuestionGrade(points=28, is_addressed=True),
        },
    )
    q1 = verdict.question_grades[0]
    assert q1.points == 10  # 25% of 40
    assert q1.mistake_category is ProveMistakeCategory.LACK_OF_PRACTICE
    assert verdict.total_score == 68


def test_concept_scores_are_per_concept_not_one_score_for_all() -> None:
    verdict = ProveScoringPolicy().grade(
        specs=SPECS,
        answers={"q1": GOOD, "q2": GOOD, "q3": GOOD},
        raw_grades={
            "q1": RawQuestionGrade(points=40, is_addressed=True),
            "q2": RawQuestionGrade(points=15, is_addressed=True, mistake_category="PROCESS_ERROR"),
            "q3": RawQuestionGrade(
                points=6, is_addressed=True, mistake_category="concept_misconception"
            ),
        },
    )
    assert verdict.concept_scores == {
        "event-loop": round(55 / 70, 4),
        "blocking-io": 0.5,
        "async-context": 0.2,
    }
    assert verdict.mistake_categories == (
        ProveMistakeCategory.PROCESS_ERROR,
        ProveMistakeCategory.CONCEPT_MISCONCEPTION,
    )
    assert not verdict.passed


def test_parse_question_specs_defaults_roles_by_id() -> None:
    specs = parse_question_specs(
        [{"id": "q1"}, {"id": "q2", "role": "example", "concept_keys": ["a", " "]}, {"id": "q3"}]
    )
    assert [s.role for s in specs] == [
        ProveQuestionRole.CONCEPTUAL,
        ProveQuestionRole.EXAMPLE,
        ProveQuestionRole.APPLICATION,
    ]
    assert specs[1].concept_keys == ("a",)


# --- Attempts ---------------------------------------------------------------------------


def test_attempt_blocked_until_all_active_tasks_including_revision_done() -> None:
    decision = ProveAttemptPolicy().decide(
        tasks=[
            ProveTaskState("Bài 1", "COMPLETED"),
            ProveTaskState("Bài bỏ", "CANCELLED"),
            ProveTaskState("Ôn tập bù", "TODO"),
        ],
        attempts=[],
        now=NOW,
    )
    assert not decision.allowed
    assert decision.block_reason is ProveAttemptBlockReason.MILESTONE_TASKS_INCOMPLETE
    assert decision.incomplete_task_titles == ("Ôn tập bù",)


def test_milestone_without_tasks_is_blocked() -> None:
    decision = ProveAttemptPolicy().decide(tasks=[], attempts=[], now=NOW)
    assert decision.block_reason is ProveAttemptBlockReason.MILESTONE_HAS_NO_TASKS


def test_open_attempt_is_resumed_instead_of_regenerated() -> None:
    open_proof = _proof(attempt_no=2)
    decision = ProveAttemptPolicy().decide(
        tasks=[ProveTaskState("Bài 1", "COMPLETED")], attempts=[open_proof], now=NOW
    )
    assert decision.allowed
    assert decision.resume_proof is open_proof


def test_failed_attempt_imposes_cooldown_then_allows_new_attempt_with_history() -> None:
    graded_at = NOW - timedelta(hours=3)
    failed = _proof(
        status="NEEDS_REVIEW",
        score=40,
        submitted_at=graded_at,
        graded_at=graded_at,
        next_attempt_allowed_at=graded_at + timedelta(hours=24),
    )
    tasks = [ProveTaskState("Bài 1", "COMPLETED")]
    policy = ProveAttemptPolicy()

    blocked = policy.decide(tasks=tasks, attempts=[failed], now=NOW)
    assert blocked.block_reason is ProveAttemptBlockReason.PROVE_COOLDOWN_ACTIVE
    assert blocked.retry_at == graded_at + timedelta(hours=24)

    later = policy.decide(tasks=tasks, attempts=[failed], now=NOW + timedelta(days=1))
    assert later.allowed
    assert later.attempt_no == 2
    assert later.previous_questions == ("Câu hỏi cũ",)


def test_passed_milestone_cannot_be_retaken() -> None:
    passed = _proof(status="PASSED", score=85, submitted_at=NOW, graded_at=NOW)
    decision = ProveAttemptPolicy().decide(
        tasks=[ProveTaskState("Bài 1", "COMPLETED")], attempts=[passed], now=NOW
    )
    assert decision.block_reason is ProveAttemptBlockReason.ALREADY_PROVEN


def test_total_at_threshold_still_fails_when_a_role_is_skipped() -> None:
    """Regression from golden eval: 40 + 30 + skipped = 70 must NOT pass."""
    verdict = ProveScoringPolicy().grade(
        specs=SPECS,
        answers={"q1": GOOD, "q2": GOOD, "q3": ""},
        raw_grades={
            "q1": RawQuestionGrade(points=40, is_addressed=True),
            "q2": RawQuestionGrade(points=30, is_addressed=True),
        },
    )
    assert verdict.total_score == 70
    assert not verdict.passed


def test_total_above_threshold_fails_when_one_role_is_too_weak() -> None:
    verdict = ProveScoringPolicy().grade(
        specs=SPECS,
        answers={"q1": GOOD, "q2": GOOD, "q3": GOOD},
        raw_grades={
            "q1": RawQuestionGrade(points=40, is_addressed=True),
            "q2": RawQuestionGrade(points=30, is_addressed=True),
            "q3": RawQuestionGrade(points=10, is_addressed=True),  # 33% < 40% of APPLICATION
        },
    )
    assert verdict.total_score == 80
    assert not verdict.passed

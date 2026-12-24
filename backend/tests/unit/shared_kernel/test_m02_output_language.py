"""Hồi quy M-02: mục tiêu tiếng Anh không được bị ép sang tiếng Việt."""

from types import SimpleNamespace

from src.evaluation.application.prompts import (
    ProveGradingItem,
    build_prove_grader_prompt,
    build_prove_question_prompt,
)
from src.evaluation.application.use_cases.prove_mode import _default_questions
from src.shared_kernel.application.harness.output_language import is_vietnamese_content


def test_prove_user_prompts_follow_output_language() -> None:
    question_prompt = build_prove_question_prompt(
        milestone_title="Rust ownership",
        description="Learn borrowing",
        learning_outcomes=["Explain ownership"],
        completion_criteria=None,
        required_concepts=[],
        unverified_concepts=[],
        task_titles=[],
        takeaways=[],
        previous_questions=[],
    )
    grader_prompt = build_prove_grader_prompt(
        [ProveGradingItem("q1", "CONCEPTUAL", "Why?", "moves", "Because.")]
    )
    for prompt in (question_prompt, grader_prompt):
        assert "bằng tiếng Việt" not in prompt
        assert "output_language" in prompt


def test_fallback_questions_match_milestone_language() -> None:
    def milestone(title: str) -> SimpleNamespace:
        return SimpleNamespace(
            title=title,
            description="",
            learning_outcomes=[],
            completion_criteria=None,
            required_concepts=[],
            unverified_concepts=[],
        )

    english = _default_questions(milestone("Rust ownership"))  # type: ignore[arg-type]
    assert all(not is_vietnamese_content(q["prompt"]) for q in english)
    vietnamese = _default_questions(milestone("Quyền sở hữu trong Rust"))  # type: ignore[arg-type]
    assert all(is_vietnamese_content(q["prompt"]) for q in vietnamese)


def test_is_vietnamese_content() -> None:
    assert is_vietnamese_content("Làm quen Java")
    assert is_vietnamese_content("REST API", "Đọc tài liệu")
    assert not is_vietnamese_content("Async Rust Programming")
    assert is_vietnamese_content("", "")

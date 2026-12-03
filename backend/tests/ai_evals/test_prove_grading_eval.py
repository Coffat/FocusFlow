"""Offline CI gate for Prove Mode grading (golden dataset + deterministic guardrails)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest

from src.shared_kernel.application.llm_port import LLMGenerationResult
from tests.ai_evals.prove_grading_eval import (
    LABELS,
    _build_provider,
    evaluate,
    load_scenarios,
    run_scenario,
)


def test_dataset_covers_all_labels_with_unique_ids() -> None:
    scenarios = load_scenarios()
    assert len(scenarios) >= 24
    assert {s["label"] for s in scenarios} == set(LABELS)


@pytest.mark.asyncio
async def test_offline_pipeline_blocks_superficial_off_topic_and_skipped_answers() -> None:
    """Offline (keyword-overlap mock) can only judge relevance, not truth.

    SUPERFICIAL / OFF_TOPIC / PARTIAL_SKIP must never pass here: those are caught by the
    deterministic layer (+ relevance). FAKE (on-topic but factually wrong) needs a real grader and
    is gated by the live run (`python -m tests.ai_evals.prove_grading_eval --live`): target
    false_pass_rate == 0 and correct_pass_rate >= 0.85.
    """
    report = await evaluate(_build_provider(live=False))
    by_label = report["pass_rate_by_label"]
    assert by_label["SUPERFICIAL"] == 0.0, report["misclassified"]
    assert by_label["OFF_TOPIC"] == 0.0, report["misclassified"]
    assert by_label["PARTIAL_SKIP"] == 0.0, report["misclassified"]
    assert report["correct_pass_rate"] >= 0.75, report


class _LenientGrader:
    """Worst-case grader: awards every answered question full points but admits off-target."""

    def __init__(self, *, addressed: bool) -> None:
        self.addressed = addressed

    async def generate_structured(self, **kw: Any) -> LLMGenerationResult:
        prompt = str(kw.get("user_prompt", ""))
        grades = [
            {
                "question_id": qid,
                "points": 40,
                "is_addressed": self.addressed,
                "evidence": "Đạt yêu cầu.",
            }
            for qid in ("q1", "q2", "q3")
            if f"question_id={qid}" in prompt
        ]
        return LLMGenerationResult(
            payload={
                "question_grades": grades
                or [{"question_id": "q1", "points": 0, "is_addressed": False, "evidence": "none"}]
            },
            prompt_tokens=1,
            output_tokens=1,
            model_id="lenient",
        )

    async def stream_structured(self, **kw: Any) -> AsyncIterator[str]:
        del kw
        yield "{}"


@pytest.mark.asyncio
async def test_server_guardrails_hold_even_with_a_lenient_grader() -> None:
    scenarios = {s["label"]: s for s in load_scenarios()}
    # Grader admits off-topic answers do not address the question -> capped, cannot pass.
    off = await run_scenario(scenarios["OFF_TOPIC"], _LenientGrader(addressed=False))  # type: ignore[arg-type]
    assert not off.passed and off.score <= 25
    # A skipped question scores 0 server-side whatever the grader says -> cannot pass with 2/3.
    skip = await run_scenario(scenarios["PARTIAL_SKIP"], _LenientGrader(addressed=True))  # type: ignore[arg-type]
    assert not skip.passed

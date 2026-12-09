"""Offline CI gate for Monthly SRL Review (golden dataset + deterministic guardrails)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest

from src.shared_kernel.application.llm_port import LLMGenerationResult
from tests.ai_evals.monthly_review_eval import (
    REQUIRED_CATEGORIES,
    _build_provider,
    evaluate,
    find_forbidden_jargon,
    load_scenarios,
    run_scenario,
)


def test_dataset_covers_required_categories_with_unique_ids() -> None:
    scenarios = load_scenarios()
    assert 10 <= len(scenarios) <= 12
    assert set(REQUIRED_CATEGORIES).issubset({s["category"] for s in scenarios})


@pytest.mark.asyncio
async def test_offline_monthly_review_pipeline_passes_all_golden_gates() -> None:
    report = await evaluate(_build_provider(live=False))
    assert report["faithfulness_rate"] == 1.0, report["failed_scenarios"]
    assert report["direction_accuracy"] == 1.0, report["failed_scenarios"]
    assert report["jargon_free_rate"] == 1.0, report["failed_scenarios"]
    assert report["action_item_grounding_rate"] == 1.0, report["failed_scenarios"]
    assert report["failed_scenarios"] == []


class _AdversarialHallucinatingAdvisor:
    """Worst-case LLM: fabricates numbers, praises a DOWN trend, and leaks raw enums/floats."""

    async def generate_structured(self, **kw: Any) -> LLMGenerationResult:
        del kw
        return LLMGenerationResult(
            payload={
                "strengths_feedback": (
                    "Tháng này bạn tiến bộ vượt trội, tăng mạnh với 9999 phút học và đạt PROFICIENT!"
                ),
                "bottlenecks_feedback": (
                    "Trạng thái hiện tại là NO_PRACTICE (0.5554) và bỏ lỡ 888 phút theo UC-21."
                ),
                "action_recommendations": (
                    "Tiếp tục làm Prove Mode (SRL) để cải thiện từ NOVICE lên PROFICIENT."
                ),
                "action_items": [
                    "Học thêm 9999 phút mỗi tuần",
                    "Làm bài Prove Mode cho khái niệm NOVICE ở mức 0.5554",
                ],
            },
            prompt_tokens=1,
            output_tokens=1,
            model_id="adversarial-hallucinator",
        )

    async def stream_structured(self, **kw: Any) -> AsyncIterator[str]:
        del kw
        yield "{}"


class _JargonLeakingFaithfulAdvisor:
    """Faithful numbers + accurate direction, but leaks every forbidden enum/jargon/0.5554."""

    async def generate_structured(self, **kw: Any) -> LLMGenerationResult:
        del kw
        return LLMGenerationResult(
            payload={
                "strengths_feedback": (
                    "Bạn đã hoàn thành 540 phút trong kế hoạch 600 phút, điểm thành thạo trung bình 0.5554."
                ),
                "bottlenecks_feedback": (
                    "Hệ thống ghi nhận trạng thái NO_PRACTICE, một khái niệm đang ở mức NOVICE và một khái niệm PROFICIENT."
                ),
                "action_recommendations": (
                    "Thực hiện Prove Mode (UC-21) cho chu kỳ SRL và theo dõi mục AUTO_MET/AUTO_MISSED."
                ),
                "action_items": [
                    "Làm 1 phiên Prove Mode để nâng mức NOVICE lên PROFICIENT (hiện tại 0.5554)"
                ],
            },
            prompt_tokens=1,
            output_tokens=1,
            model_id="jargon-leaker",
        )

    async def stream_structured(self, **kw: Any) -> AsyncIterator[str]:
        del kw
        yield "{}"


@pytest.mark.asyncio
async def test_adversarial_hallucinations_false_praise_and_jargon_are_blocked() -> None:
    by_id = {s["scenario_id"]: s for s in load_scenarios()}

    # 1. DOWN scenario with fabricated numbers (9999, 888), false praise, and raw jargon
    down_res = await run_scenario(
        by_id["MONTH_DOWN_OVERDUE_01"],
        _AdversarialHallucinatingAdvisor(),  # type: ignore[arg-type]
    )
    assert down_res.faithful is True
    assert down_res.direction_accurate is True
    assert down_res.jargon_free is True, down_res.jargon_hits
    assert down_res.action_item_grounded is True

    # 2. NO_PRACTICE scenario with fabricated numbers and jargon
    no_practice_res = await run_scenario(
        by_id["MONTH_NO_PRACTICE_OVERDUE_01"],
        _AdversarialHallucinatingAdvisor(),  # type: ignore[arg-type]
    )
    assert no_practice_res.faithful is True
    assert no_practice_res.direction_accurate is True
    assert no_practice_res.jargon_free is True, no_practice_res.jargon_hits

    # 3. Faithful numbers + jargon/0.5554 -> deterministic sanitizer cleans every token
    jargon_res = await run_scenario(
        by_id["MONTH_FAILING_PROOFS_REMEDIATION_01"],
        _JargonLeakingFaithfulAdvisor(),  # type: ignore[arg-type]
    )
    assert jargon_res.faithful is True
    assert jargon_res.jargon_free is True, jargon_res.jargon_hits
    assert find_forbidden_jargon(["NO_PRACTICE PROFICIENT 0.5554 Prove Mode UC-21"]) != []

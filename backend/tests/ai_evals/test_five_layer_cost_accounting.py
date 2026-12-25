"""Regression tests for USD accounting in the 5-layer eval harness (EVAL-08)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from src.account.domain.services.ai_cost_accounting_service import calculate_cost_accounting
from src.shared_kernel.application.llm_port import LLMGenerationResult
from src.shared_kernel.domain.model_pricing import UnknownModelPricingError
from tests.ai_evals.five_layer import judge_and_sim
from tests.ai_evals.five_layer.ports import (
    BudgetTracker,
    RecordingLLMProvider,
    compute_call_cost_usd,
)

MODEL = "gemini-4-hydrogen-low"
ON = date(2026, 12, 24)


class _StubProvider:
    model_identifier = MODEL
    last_model_used = MODEL

    def __init__(self, model_id: str = MODEL) -> None:
        self.model_identifier = self.last_model_used = model_id
        self.calls = 0
        self.last_stream_usage: dict[str, Any] = {}

    async def generate_structured(self, **_: Any) -> LLMGenerationResult:
        self.calls += 1
        return LLMGenerationResult(
            payload={},
            prompt_tokens=4000,
            output_tokens=2400,
            thinking_tokens=900,
            model_id=self.model_identifier,
        )

    async def stream_structured(self, **_: Any) -> Any:
        self.calls += 1
        self.last_stream_usage = {
            "prompt_tokens": 4000,
            "output_tokens": 2400,
            "thinking_tokens": 900,
            "model_id": self.model_identifier,
        }
        yield "{}"


def test_hydrogen_uses_registry_rates_with_output_already_including_thinking() -> None:
    # 4000 * $1.50/1M + 2400 * $7.50/1M; the 900 thinking tokens are inside the 2400.
    assert compute_call_cost_usd(4000, 2400, model_id=MODEL, on=ON) == pytest.approx(0.024)


def test_eval_cost_matches_production_accounting() -> None:
    production = calculate_cost_accounting(
        prompt_tokens=4000,
        completion_tokens=2400,
        thinking_tokens=900,
        model_name=MODEL,
        as_of_date=ON,
    )
    assert compute_call_cost_usd(4000, 2400, model_id=MODEL, on=ON) == pytest.approx(
        float(production.estimated_provider_cost_usd)
    )


def test_unpriced_model_fails_instead_of_reporting_zero() -> None:
    with pytest.raises(UnknownModelPricingError):
        compute_call_cost_usd(4000, 2400, model_id="model-without-price", on=ON)


@pytest.mark.asyncio
@pytest.mark.parametrize("streaming", [False, True])
async def test_wrapper_and_budget_do_not_double_count_thinking(streaming: bool) -> None:
    tracker = BudgetTracker()
    wrapper = RecordingLLMProvider(_StubProvider(), budget_tracker=tracker, billable=True)

    if streaming:
        async for _ in wrapper.stream_structured(system_prompt="", user_prompt=""):
            pass
    else:
        await wrapper.generate_structured()

    assert wrapper.records[0]["cost_usd"] == pytest.approx(0.024)
    assert tracker.total_usd == pytest.approx(0.024)
    assert tracker.total_output_tokens == 2400
    assert tracker.total_thinking_tokens == 900


@pytest.mark.asyncio
async def test_unpriced_model_is_rejected_before_any_paid_call() -> None:
    provider = _StubProvider("model-without-price")
    wrapper = RecordingLLMProvider(provider, budget_tracker=BudgetTracker(), billable=True)

    with pytest.raises(UnknownModelPricingError):
        await wrapper.generate_structured()

    assert provider.calls == 0


@pytest.mark.asyncio
async def test_provider_prefixed_model_identifier_is_priced() -> None:
    # LiteLLMAdapter.model_identifier is "gemini/<model>" while responses carry the bare name.
    provider = _StubProvider(f"gemini/{MODEL}")
    tracker = BudgetTracker()
    await RecordingLLMProvider(
        provider, budget_tracker=tracker, billable=True
    ).generate_structured()

    assert provider.calls == 1
    assert tracker.total_usd == pytest.approx(0.024)
    assert list(tracker.pricing) == ["gemini-4-hydrogen"]


class _JudgeOut(BaseModel):
    ok: bool


@pytest.mark.asyncio
async def test_judge_call_adds_thinking_to_candidate_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def generate_content(**_: Any) -> Any:
        return SimpleNamespace(text='{"ok": true}')

    common = SimpleNamespace(
        build_cobhub_client=lambda: SimpleNamespace(
            aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
        ),
        render_compact_schema_spec=lambda _: "",
        build_genai_config=lambda **_: None,
        # candidate_tokens excludes thinking, unlike LLMGenerationResult.output_tokens.
        extract_response_telemetry=lambda *_: {
            "prompt_tokens": 4000,
            "candidate_tokens": 1500,
            "thinking_tokens": 900,
            "actual_model_id": MODEL,
        },
        parse_json_text=json.loads,
        sanitize_error_message=str,
    )
    monkeypatch.setattr(judge_and_sim, "_load_experiments_common", lambda: common)
    tracker = BudgetTracker()

    await judge_and_sim._call_cobhub_json(
        model_name=MODEL,
        system_instruction="",
        user_prompt="",
        response_schema=_JudgeOut,
        thinking_level="LOW",
        stage="judge_roadmap",
        budget_tracker=tracker,
    )

    assert tracker.total_output_tokens == 2400
    assert tracker.total_usd == pytest.approx(0.024)


@pytest.mark.asyncio
async def test_budget_file_records_pricing_and_resumes(tmp_path: Path) -> None:
    path = tmp_path / "budget.json"
    tracker = BudgetTracker(path=path)
    await tracker.record_usage(
        stage="layer1_milestone", prompt_tokens=4000, output_tokens=2400, model_id=MODEL
    )

    saved = json.loads(path.read_text("utf-8"))
    assert saved["pricing_usd_per_1m"]["gemini-4-hydrogen"]["input"] == 1.5
    assert saved["pricing_usd_per_1m"]["gemini-4-hydrogen"]["output_including_thinking"] == 7.5
    assert BudgetTracker(path=path).total_usd == pytest.approx(0.024)


def test_resume_refuses_totals_from_the_old_pricing(tmp_path: Path) -> None:
    path = tmp_path / "budget.json"
    path.write_text(
        json.dumps(
            {
                "total_usd": 2.3,
                "pricing_usd_per_1m": {"input": 0.3, "output_and_thinking": 2.5},
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="pricing"):
        BudgetTracker(path=path)


def test_offline_eval_never_wires_external_resource_search() -> None:
    from tests.ai_evals.five_layer.runner import eval_resource_discovery

    assert eval_resource_discovery(False) is None
    assert eval_resource_discovery(True) is not None

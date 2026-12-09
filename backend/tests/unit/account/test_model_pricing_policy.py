from datetime import date
from decimal import Decimal

import pytest

from src.account.domain.services.ai_cost_accounting_service import (
    calculate_cost_accounting,
    get_pricing_schedule,
    summarize_cost_accounting_logs,
)


def test_hydrogen_standard_is_not_flash_pricing() -> None:
    result = calculate_cost_accounting(
        1_000_000, 1_000_000, "gemini-4-hydrogen-high", date(2026, 12, 4)
    )
    assert result.estimated_provider_cost_usd == Decimal("9.00")


def test_unknown_model_is_not_silently_priced_as_flash() -> None:
    result = calculate_cost_accounting(1000, 1000, "future-model", date(2026, 12, 4))
    assert result.cost_status == "UNPRICED"
    assert result.pricing_version == "UNPRICED"
    with pytest.raises(ValueError, match="future-model"):
        get_pricing_schedule("future-model", date(2025, 1, 1))


def test_unpriced_tokens_survive_but_cost_summary_is_incomplete() -> None:
    report = summarize_cost_accounting_logs(
        [
            {
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "estimated_cost_usd": "0",
                "audit_metadata": {"cost_status": "UNPRICED", "usage_completeness": "COMPLETE"},
            },
            {"prompt_tokens": 10, "completion_tokens": 20, "estimated_cost_usd": "1.5"},
        ],
        successful_runs_count=2,
    )
    assert report.observed_total_tokens == 180
    assert report.observed_estimated_provider_cost_usd == Decimal("1.5")
    assert report.unpriced_attempts == 1
    assert report.cost_completeness_status == "INCOMPLETE_LOWER_BOUND"
    assert report.cost_per_successful_run_usd is None


def test_cached_input_and_thinking_are_not_double_charged() -> None:
    result = calculate_cost_accounting(
        1_000_000,
        100_000,
        "gemini-4-hydrogen",
        date(2026, 12, 4),
        thinking_tokens=90_000,
        cached_input_tokens=500_000,
    )
    assert result.estimated_provider_cost_usd == Decimal("1.5375")


def test_registry_rejects_unknown_aliases_and_unverified_historical_dates() -> None:
    for model, on in [
        ("gemini-4-hydrogen-impostor", date(2026, 12, 4)),
        ("gemini-4-hydrogen", date(2026, 12, 3)),
        ("gemini-3.8-unknown", date(2026, 12, 4)),
        ("gemini-3.8-flash", date(2027, 1, 1)),
    ]:
        with pytest.raises(ValueError):
            get_pricing_schedule(model, on)
    assert (
        get_pricing_schedule("models/gemini-3.8-flash-high", date(2026, 6, 1)).version
        == "2026-Q1-STANDARD"
    )
    assert get_pricing_schedule("gemini-3.8-flash", date(2025, 6, 1)).version == "2025-LEGACY"


def test_override_only_applies_to_same_model_and_keeps_workflow_quote() -> None:
    from src.shared_kernel.config import Settings
    from src.shared_kernel.domain.ai_provider_config import AIProviderConfig
    from src.shared_kernel.infrastructure.external_ai.provider_config_runtime import (
        settings_from_config,
    )

    config = AIProviderConfig(
        provider="gemini",
        model="future-model",
        api_key="",
        base_url="https://gateway.example.invalid",
        input_price_per_million=Decimal("2"),
        cached_input_price_per_million=Decimal("1"),
        output_price_per_million=Decimal("10"),
    )
    snapshot = settings_from_config(Settings(), config, "ADMIN-CONFIG-12")
    quote = snapshot.llm_pricing_override
    result = calculate_cost_accounting(
        1_000_000, 1_000_000, "future-model-high", pricing_override=quote
    )
    assert result.estimated_provider_cost_usd == Decimal("12")
    assert result.pricing_version == "ADMIN-CONFIG-12"
    assert (
        calculate_cost_accounting(10, 10, "different-model", pricing_override=quote).cost_status
        == "UNPRICED"
    )
    assert calculate_cost_accounting(10, 10, "future-model").cost_status == "UNPRICED"
    from dataclasses import replace

    newer = settings_from_config(
        Settings(), replace(config, output_price_per_million=Decimal("20")), "ADMIN-CONFIG-13"
    )
    assert calculate_cost_accounting(
        1_000_000, 1_000_000, "future-model", pricing_override=newer.llm_pricing_override
    ).estimated_provider_cost_usd == Decimal("22")
    assert calculate_cost_accounting(
        1_000_000, 1_000_000, "future-model", pricing_override=quote
    ).estimated_provider_cost_usd == Decimal("12")
    assert snapshot.llm_pricing_override is quote


@pytest.mark.asyncio
async def test_quota_recorder_keeps_unknown_usage_and_snapshot_prices() -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from uuid6 import uuid7

    from src.account.infrastructure.adapters.quota_facade_adapter import QuotaFacadeAdapter
    from src.shared_kernel.application.harness.execution_manager import AIExecutionManager
    from src.shared_kernel.domain.model_pricing import ModelPricingOverride

    session = SimpleNamespace(add=lambda row: rows.append(row), flush=AsyncMock())
    rows: list = []
    quota = QuotaFacadeAdapter(session)
    manager = AIExecutionManager(provider=SimpleNamespace(), quota=quota)
    await manager._safe_record_usage(
        user_id=uuid7(),
        action_type="ROADMAP_GENERATION",
        requested_model="new-unpriced-model",
        prompt_tokens=100,
        completion_tokens=20,
    )
    assert len(rows) == 1
    assert rows[0].audit_metadata["cost_status"] == "UNPRICED"
    assert rows[0].total_tokens == 120
    quote = ModelPricingOverride(
        "new-unpriced-model", Decimal("1"), Decimal("0"), Decimal("2"), "ADMIN-CONFIG-9"
    )
    manager2 = AIExecutionManager(provider=SimpleNamespace(pricing_override=quote), quota=quota)
    await manager2._safe_record_usage(
        user_id=uuid7(),
        action_type="ROADMAP_GENERATION",
        requested_model="new-unpriced-model-high",
        prompt_tokens=1_000_000,
        completion_tokens=1_000_000,
    )
    assert len(rows) == 2
    assert rows[1].estimated_cost_usd == Decimal("3")
    assert rows[1].audit_metadata["pricing_version"] == "ADMIN-CONFIG-9"


def test_unpriced_checkpoint_is_known_zero_not_missing_cost() -> None:
    result = calculate_cost_accounting(0, 0, "future-model", usage_source="CACHE")
    assert result.cost_status == "CACHED"
    report = summarize_cost_accounting_logs(
        [
            {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "estimated_cost_usd": 0,
                "audit_metadata": {
                    "usage_source": "CACHE",
                    "cost_status": result.cost_status,
                    "pricing_version": result.pricing_version,
                },
            }
        ]
    )
    assert report.cost_completeness_status == "COMPLETE"
    assert report.cached_attempts == 1

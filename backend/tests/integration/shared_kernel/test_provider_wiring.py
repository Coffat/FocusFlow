from __future__ import annotations

import pytest

from src.evaluation.presentation.deps import get_evaluation_llm_provider
from src.planning.presentation.deps import get_llm_provider
from src.shared_kernel.config import Settings
from tests.helpers.mock_llm_adapter import MockLLMAdapter


@pytest.mark.asyncio
async def test_provider_wiring_always_uses_litellm_and_test_stub_works_directly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(llm_provider="gemini", ai_circuit_breaker_enabled=False)
    monkeypatch.setattr("src.planning.presentation.deps.get_settings", lambda: settings)
    monkeypatch.setattr("src.evaluation.presentation.deps.get_settings", lambda: settings)
    for provider in (await get_llm_provider(), await get_evaluation_llm_provider()):
        assert not isinstance(provider, MockLLMAdapter)

    stub = MockLLMAdapter()
    result = await stub.generate_structured()
    assert result.model_id == "mock-deterministic"
    assert result.payload["status"] == "stub_generated"

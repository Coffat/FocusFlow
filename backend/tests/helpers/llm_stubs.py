"""Test fixtures using the offline LLM provider."""

from typing import Any

from tests.helpers.mock_llm_adapter import MockLLMAdapter


class StubLLMAdapter(MockLLMAdapter):
    def __init__(self, canned_responses: list[dict[str, Any]] | None = None) -> None:
        super().__init__(canned_responses, model_id="stub-deterministic")

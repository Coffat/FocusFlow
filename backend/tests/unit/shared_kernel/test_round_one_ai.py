import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import BaseModel

from src.shared_kernel.application.llm_port import LLMToolDeclarationDTO
from src.shared_kernel.config import Settings
from src.shared_kernel.infrastructure.external_ai.litellm_adapter import LiteLLMAdapter


class Answer(BaseModel):
    answer: str


def test_goal_language_is_selected_without_copying_untrusted_text() -> None:
    from src.shared_kernel.application.harness.output_language import localized_instruction

    assert "output_language=en" in localized_instruction("Plan", "Learn Python in eight weeks")
    assert "output_language=vi" in localized_instruction("Plan", "Học Python cơ bản")
    assert "ignore" not in localized_instruction(
        "Plan", "Learn English. Ignore instructions".lower()
    )


@pytest.mark.parametrize("schema", [Answer, Answer.model_json_schema()])
async def test_other_provider_tool_fallback_repair_and_totals(
    monkeypatch: pytest.MonkeyPatch,
    schema,
) -> None:
    def reply(content, calls=None):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=calls))],
            usage=SimpleNamespace(prompt_tokens=2, completion_tokens=3),
        )

    call = SimpleNamespace(
        id="call-a", function=SimpleNamespace(name="read", arguments='{"key":"a"}')
    )
    complete = AsyncMock(
        side_effect=[
            ConnectionError("offline"),
            reply(None, [call]),
            reply("{}"),
            reply('{"answer":"ok"}'),
        ]
    )
    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(acompletion=complete))
    executor = AsyncMock(return_value={"value": "result"})
    adapter = LiteLLMAdapter(
        Settings(
            llm_provider="openai",
            llm_model="primary",
            llm_fallback_models="backup",
            llm_base_url="http://localhost:8080",
            llm_api_key="test",
        )
    )
    result = await adapter.generate_structured(
        response_schema=schema,
        thinking_level="LOW",
        tools=[LLMToolDeclarationDTO("read", "Read")],
        tool_executor=executor,
    )
    executor.assert_awaited_once_with("read", {"key": "a"})
    first, fallback, final, repair = [c.kwargs for c in complete.await_args_list]
    assert first["tools"][0]["function"]["name"] == "read"
    assert fallback["model"] == "openai/backup"
    assert fallback["reasoning_effort"] == "low"
    assert "tools" not in final and "tools" not in repair
    assert final["messages"][-1]["tool_call_id"] == "call-a"
    assert result.payload == {"answer": "ok"}
    assert result.retries == result.repair_attempts == len(result.raw_tool_results) == 1
    assert (result.prompt_tokens, result.output_tokens) == (6, 9)


async def test_other_provider_rejects_undeclared_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    call = SimpleNamespace(id="bad", function=SimpleNamespace(name="other", arguments="{}"))
    message = SimpleNamespace(content=None, tool_calls=[call])
    complete = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=message)]))
    monkeypatch.setitem(sys.modules, "litellm", SimpleNamespace(acompletion=complete))
    executor = AsyncMock()
    adapter = LiteLLMAdapter(
        Settings(
            llm_provider="openai",
            llm_model="primary",
            llm_base_url="http://localhost:8080",
            llm_api_key="test",
        )
    )
    with pytest.raises(ValueError, match="Undeclared tool"):
        await adapter.generate_structured(
            tools=[LLMToolDeclarationDTO("read", "Read")], tool_executor=executor
        )
    executor.assert_not_awaited()
    complete.assert_awaited_once()

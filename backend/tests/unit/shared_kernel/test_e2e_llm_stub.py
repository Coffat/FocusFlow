"""Unit test verifying LiteLLMAdapter communicates with tests.e2e_stub.server over HTTP."""

from __future__ import annotations

import json
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
import uvicorn
from pydantic import BaseModel

from src.shared_kernel.config import Settings
from src.shared_kernel.infrastructure.external_ai.litellm_adapter import LiteLLMAdapter
from tests.e2e_stub.server import app as stub_app


class _ProbeOutput(BaseModel):
    status: str


class _ClarificationOutput(BaseModel):
    questions: list[dict[str, object]]
    initial_assumptions: list[str]
    missing_dimensions: list[str]


@contextmanager
def _running_stub_server() -> Iterator[str]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = int(sock.getsockname()[1])
    sock.close()

    config = uvicorn.Config(
        stub_app,
        host="127.0.0.1",
        port=port,
        log_level="error",
        access_log=False,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + 5.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)

    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)


@pytest.mark.asyncio
async def test_litellm_adapter_talks_to_e2e_http_stub_non_streaming_and_streaming() -> None:
    with _running_stub_server() as base_url:
        settings = Settings(
            _env_file=None,
            environment="test",
            llm_provider="gemini",
            llm_base_url=base_url,
            llm_api_key="e2e-stub-key",
            llm_model="gemini-4-hydrogen-medium",
            llm_model_low="gemini-4-hydrogen-low",
            llm_model_medium="gemini-4-hydrogen-medium",
            llm_model_high="gemini-4-hydrogen-high",
            llm_thinking_control="model_suffix",
            llm_schema_enforced_by_gateway=True,
        )
        adapter = LiteLLMAdapter(settings=settings)

        probe_res = await adapter.generate_structured(
            system_prompt="Return status OK",
            user_prompt="Connection test.",
            response_schema=_ProbeOutput,
            thinking_level="LOW",
        )
        assert probe_res.payload == {"status": "OK"}
        assert probe_res.prompt_tokens == 128
        assert probe_res.output_tokens == 256

        # Tool stage turn falls through cleanly to structured JSON output
        async def _noop_tool(name: str, args: dict[str, object]) -> dict[str, object]:
            del name, args
            return {}

        tool_res = await adapter.generate_structured(
            system_prompt="Return status OK",
            user_prompt="Connection test.",
            response_schema=_ProbeOutput,
            tools=[
                {
                    "name": "search_learning_concepts",
                    "description": "Search catalog",
                    "parameters": {
                        "type": "object",
                        "properties": {"query": {"type": "string"}},
                        "required": ["query"],
                    },
                }
            ],
            tool_executor=_noop_tool,
            max_tool_calls=1,
            thinking_level="LOW",
        )
        assert tool_res.payload == {"status": "OK"}

        streamed_parts: list[str] = []
        async for piece in adapter.stream_structured(
            system_prompt="Generate diagnostic questions",
            user_prompt="Goal: Learn FastAPI",
            response_schema=_ClarificationOutput,
            thinking_level="MEDIUM",
        ):
            streamed_parts.append(piece)

        parsed = json.loads("".join(streamed_parts))
        assert len(parsed["questions"]) == 3
        assert parsed["missing_dimensions"] == [
            "PRIOR_KNOWLEDGE",
            "TARGET_OUTCOME",
            "LEARNING_PREFERENCE",
        ]
        assert adapter.last_stream_usage["prompt_tokens"] == 128
        assert adapter.last_stream_usage["output_tokens"] == 256

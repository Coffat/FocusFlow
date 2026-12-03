import json
import math

import httpx
import pytest

from src.shared_kernel.infrastructure.external_ai.embedding_factory import create_embedding_provider
from src.shared_kernel.infrastructure.external_ai.local_embedding_adapter import (
    LocalEmbeddingAdapter,
)


def _vec(seed: int, dims: int = 768, scale: float = 2.0) -> list[float]:
    v = [0.0] * dims
    v[seed % dims] = scale
    return v


def _transport(calls: list[dict], *, fail_first: int = 0, status: int = 200, dims: int = 768):
    state = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        state["n"] += 1
        body = json.loads(request.content)
        calls.append(body)
        if state["n"] <= fail_first:
            return httpx.Response(503, json={"detail": "loading"})
        if status != 200:
            return httpx.Response(status, json={"detail": "bad"})
        data = [
            {"object": "embedding", "index": i, "embedding": _vec(i, dims)}
            for i, _ in enumerate(body["input"])
        ]
        return httpx.Response(200, json={"object": "list", "data": data})

    return httpx.MockTransport(handler)


def _adapter(transport: httpx.MockTransport, **kw) -> LocalEmbeddingAdapter:
    return LocalEmbeddingAdapter(
        base_url="http://embed.local:8090",
        model="google/embeddinggemma-300m",
        dimensions=768,
        transport=transport,
        retry_backoff_seconds=0.0,
        **kw,
    )


@pytest.mark.asyncio
async def test_sends_task_type_and_returns_normalized_vectors() -> None:
    calls: list[dict] = []
    vectors = await _adapter(_transport(calls)).embed(["a", "b"], task_type="RETRIEVAL_QUERY")

    assert calls[0]["task_type"] == "RETRIEVAL_QUERY"
    assert calls[0]["model"] == "google/embeddinggemma-300m"
    assert len(vectors) == 2
    assert all(math.isclose(math.sqrt(sum(x * x for x in v)), 1.0) for v in vectors)


@pytest.mark.asyncio
async def test_splits_large_inputs_into_batches_preserving_order() -> None:
    calls: list[dict] = []
    texts = [f"chunk {i}" for i in range(70)]
    vectors = await _adapter(_transport(calls), batch_size=32).embed(texts)

    assert [len(c["input"]) for c in calls] == [32, 32, 6]
    assert len(vectors) == 70


@pytest.mark.asyncio
async def test_retries_transient_server_errors() -> None:
    calls: list[dict] = []
    vectors = await _adapter(_transport(calls, fail_first=1), max_attempts=3).embed(["a"])

    assert len(calls) == 2 and len(vectors) == 1


@pytest.mark.asyncio
async def test_raises_after_exhausting_retries() -> None:
    calls: list[dict] = []
    with pytest.raises(RuntimeError, match="AI_EMBEDDING_FAILED"):
        await _adapter(_transport(calls, fail_first=99), max_attempts=2).embed(["a"])
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_client_errors_are_not_retried() -> None:
    calls: list[dict] = []
    with pytest.raises(RuntimeError, match="AI_EMBEDDING_FAILED"):
        await _adapter(_transport(calls, status=422), max_attempts=3).embed(["a"])
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_rejects_dimension_mismatch() -> None:
    with pytest.raises(RuntimeError, match="AI_EMBEDDING_DIMENSION_MISMATCH"):
        await _adapter(_transport([], dims=1024)).embed(["a"])


@pytest.mark.asyncio
async def test_connection_error_is_reported_as_embedding_failure() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(RuntimeError, match="AI_EMBEDDING_FAILED"):
        await _adapter(httpx.MockTransport(boom), max_attempts=2).embed(["a"])


@pytest.mark.asyncio
async def test_empty_input_makes_no_request() -> None:
    calls: list[dict] = []
    assert await _adapter(_transport(calls)).embed([]) == []
    assert calls == []


class _Settings:
    embedding_provider = "local"
    embedding_base_url = "http://host.docker.internal:8090"
    embedding_model = "google/embeddinggemma-300m"
    embedding_dimensions = 768


def test_factory_selects_local_adapter_for_local_provider() -> None:
    provider = create_embedding_provider(_Settings())
    assert isinstance(provider, LocalEmbeddingAdapter)
    assert provider.model_name == "google/embeddinggemma-300m"
    assert provider.dimensions == 768


def test_factory_keeps_litellm_adapter_for_google_provider() -> None:
    class Google(_Settings):
        embedding_provider = "google_ai_studio"

    provider = create_embedding_provider(Google())
    assert not isinstance(provider, LocalEmbeddingAdapter)


def test_local_provider_requires_base_url() -> None:
    class Missing(_Settings):
        embedding_base_url = ""

    with pytest.raises(RuntimeError, match="AI_EMBEDDING_PROVIDER_NOT_CONFIGURED"):
        create_embedding_provider(Missing())

"""Self-hosted embedding adapter (EmbeddingGemma-300m via tools/embedding-server).

Calls the local OpenAI-shaped ``POST /v1/embeddings`` endpoint with FocusFlow's ``task_type`` so the
server can apply EmbeddingGemma's query/document prompts. Inputs are batched, transient failures
(connection errors, 429, 5xx) are retried with backoff, and every vector is validated for
dimension and L2 norm, mirroring the fail-closed behaviour of the Google AI Studio adapter.
"""

from __future__ import annotations

import asyncio
import math
from typing import Any

import httpx

from src.shared_kernel.application.embedding_port import EmbeddingProviderPort

_RETRYABLE_STATUS = frozenset({408, 429, 500, 502, 503, 504})


class LocalEmbeddingAdapter(EmbeddingProviderPort):
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        dimensions: int = 768,
        # Measured on Apple M2 Pro (MPS): ~0.6 s per near-2048-token chunk, so a 16-chunk batch
        # takes ~10 s; 120 s leaves headroom for cold starts. Ingestion runs in the worker.
        batch_size: int = 16,
        timeout_seconds: float = 120.0,
        max_attempts: int = 3,
        retry_backoff_seconds: float = 0.5,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not base_url.strip():
            raise RuntimeError(
                "AI_EMBEDDING_PROVIDER_NOT_CONFIGURED: Missing EMBEDDING_BASE_URL for local provider."
            )
        if dimensions <= 0 or batch_size <= 0 or max_attempts <= 0:
            raise ValueError("dimensions, batch_size and max_attempts must be positive")
        self._endpoint = base_url.rstrip("/") + "/v1/embeddings"
        self._model = model.strip()
        self._dimensions = dimensions
        self._batch_size = batch_size
        self._timeout = timeout_seconds
        self._max_attempts = max_attempts
        self._backoff = retry_backoff_seconds
        self._transport = transport

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(
        self,
        texts: list[str],
        *,
        task_type: str | None = None,
    ) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            for start in range(0, len(texts), self._batch_size):
                batch = texts[start : start + self._batch_size]
                vectors.extend(await self._embed_batch(client, batch, task_type))
        return vectors

    async def _embed_batch(
        self,
        client: httpx.AsyncClient,
        batch: list[str],
        task_type: str | None,
    ) -> list[list[float]]:
        payload: dict[str, Any] = {"input": batch, "model": self._model}
        if task_type is not None:
            payload["task_type"] = task_type

        last_error = "no attempt made"
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = await client.post(self._endpoint, json=payload)
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}"
            else:
                if response.status_code == 200:
                    return self._parse(response.json(), expected=len(batch))
                last_error = f"HTTP {response.status_code}"
                if response.status_code not in _RETRYABLE_STATUS:
                    break
            if attempt < self._max_attempts and self._backoff > 0:
                await asyncio.sleep(self._backoff * (2 ** (attempt - 1)))
        raise RuntimeError(
            f"AI_EMBEDDING_FAILED: Local embedding server failed ({self._model}): {last_error}"
        )

    def _parse(self, body: Any, *, expected: int) -> list[list[float]]:
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, list) or len(data) != expected:
            raise RuntimeError(
                f"AI_EMBEDDING_FAILED: Invalid embedding response shape from model={self._model}"
            )
        ordered = sorted(data, key=lambda item: int(item.get("index", 0)))
        vectors: list[list[float]] = []
        for item in ordered:
            emb = item.get("embedding") if isinstance(item, dict) else None
            if not isinstance(emb, list):
                raise RuntimeError(
                    f"AI_EMBEDDING_FAILED: Invalid embedding item shape from model={self._model}"
                )
            if len(emb) != self._dimensions:
                raise RuntimeError(
                    "AI_EMBEDDING_DIMENSION_MISMATCH: "
                    f"Expected {self._dimensions} dimensions, got {len(emb)} from model={self._model}"
                )
            vec = [float(v) for v in emb]
            norm = math.sqrt(sum(v * v for v in vec))
            if not math.isfinite(norm) or norm <= 0.0:
                raise RuntimeError(
                    "AI_EMBEDDING_INVALID_NORM: "
                    f"Embedding vector has invalid L2 norm={norm} from model={self._model}"
                )
            if abs(norm - 1.0) > 1e-4:
                vec = [v / norm for v in vec]
            vectors.append(vec)
        return vectors

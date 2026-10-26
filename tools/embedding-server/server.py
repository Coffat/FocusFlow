"""Local embedding API serving google/embeddinggemma-300m for FocusFlow.

Contract (OpenAI-compatible shape, plus FocusFlow's optional ``task_type``):

    POST /v1/embeddings
      {"input": "text" | ["text", ...], "model": "...", "task_type": "RETRIEVAL_QUERY" | "RETRIEVAL_DOCUMENT" | null}
    -> {"object": "list", "model": "...", "data": [{"object": "embedding", "index": i, "embedding": [768 floats]}],
        "usage": {"prompt_tokens": n, "total_tokens": n}}

    GET /health -> {"status": "ok", "model": "...", "dimensions": 768, "device": "mps"}

EmbeddingGemma is trained with task prompts, so queries are encoded with ``encode_query`` and
documents with ``encode_document``. Vectors are L2-normalized. The server binds to 127.0.0.1 by
default; Docker Desktop containers reach it via ``host.docker.internal``.
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

MODEL_ID = os.environ.get("EMBEDDING_SERVER_MODEL", "google/embeddinggemma-300m")
DIMENSIONS = int(os.environ.get("EMBEDDING_SERVER_DIMENSIONS", "768"))
MAX_INPUTS = int(os.environ.get("EMBEDDING_SERVER_MAX_INPUTS", "256"))
MAX_CHARS = int(os.environ.get("EMBEDDING_SERVER_MAX_CHARS", "8000"))
BATCH_SIZE = int(os.environ.get("EMBEDDING_SERVER_BATCH_SIZE", "32"))

logger = logging.getLogger("embedding-server")
_state: dict[str, Any] = {}


def _pick_device() -> str:
    import torch

    forced = os.environ.get("EMBEDDING_SERVER_DEVICE", "").strip()
    if forced:
        return forced
    if torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


def load_model() -> Any:
    from sentence_transformers import SentenceTransformer

    device = _pick_device()
    # EmbeddingGemma does not support float16 activations; keep default float32.
    model = SentenceTransformer(MODEL_ID, device=device, truncate_dim=DIMENSIONS)
    _state.update(model=model, device=device)
    return model


@asynccontextmanager
async def lifespan(_: FastAPI):  # type: ignore[no-untyped-def]
    if "model" not in _state:
        await asyncio.to_thread(load_model)
    _state["lock"] = asyncio.Lock()
    logger.info("embedding model ready: %s on %s", MODEL_ID, _state["device"])
    yield


app = FastAPI(title="FocusFlow Embedding Server", version="0.1.0", lifespan=lifespan)


class EmbeddingRequest(BaseModel):
    input: str | list[str]
    model: str | None = None
    task_type: Literal["RETRIEVAL_QUERY", "RETRIEVAL_DOCUMENT"] | None = Field(default=None)


def _encode(texts: list[str], task_type: str | None) -> list[list[float]]:
    model = _state["model"]
    kwargs: dict[str, Any] = {
        "batch_size": BATCH_SIZE,
        "normalize_embeddings": True,
        "convert_to_numpy": True,
        "show_progress_bar": False,
    }
    if task_type == "RETRIEVAL_QUERY":
        vectors = model.encode_query(texts, **kwargs)
    elif task_type == "RETRIEVAL_DOCUMENT":
        vectors = model.encode_document(texts, **kwargs)
    else:
        vectors = model.encode(texts, **kwargs)
    return [[float(x) for x in row] for row in vectors]


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok" if "model" in _state else "loading",
        "model": MODEL_ID,
        "dimensions": DIMENSIONS,
        "device": _state.get("device"),
    }


@app.post("/v1/embeddings")
async def embeddings(request: EmbeddingRequest) -> dict[str, Any]:
    texts = [request.input] if isinstance(request.input, str) else list(request.input)
    if not texts:
        raise HTTPException(status_code=422, detail="input must not be empty")
    if len(texts) > MAX_INPUTS:
        raise HTTPException(status_code=413, detail=f"at most {MAX_INPUTS} inputs per request")
    if any(not isinstance(t, str) or not t.strip() for t in texts):
        raise HTTPException(status_code=422, detail="every input must be a non-empty string")
    texts = [t[:MAX_CHARS] for t in texts]

    async with _state["lock"]:  # one encode at a time: MPS/torch models are not re-entrant
        vectors = await asyncio.to_thread(_encode, texts, request.task_type)

    approx_tokens = sum(len(t.split()) for t in texts)
    return {
        "object": "list",
        "model": MODEL_ID,
        "data": [
            {"object": "embedding", "index": i, "embedding": vec} for i, vec in enumerate(vectors)
        ],
        "usage": {"prompt_tokens": approx_tokens, "total_tokens": approx_tokens},
    }

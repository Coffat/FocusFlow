"""Select the embedding provider adapter from settings (``EMBEDDING_PROVIDER``)."""

from __future__ import annotations

from typing import Any

from src.shared_kernel.application.embedding_port import EmbeddingProviderPort
from src.shared_kernel.config import get_settings
from src.shared_kernel.infrastructure.external_ai.embedding_adapter import LiteLLMEmbeddingAdapter
from src.shared_kernel.infrastructure.external_ai.local_embedding_adapter import (
    LocalEmbeddingAdapter,
)

LOCAL_EMBEDDING_PROVIDERS = frozenset({"local", "embeddinggemma"})


def create_embedding_provider(settings: Any | None = None) -> EmbeddingProviderPort:
    effective = settings if settings is not None else get_settings()
    provider = (getattr(effective, "embedding_provider", "") or "").strip().lower()
    if provider in LOCAL_EMBEDDING_PROVIDERS:
        return LocalEmbeddingAdapter(
            base_url=str(getattr(effective, "embedding_base_url", "") or ""),
            model=str(getattr(effective, "embedding_model", "") or "google/embeddinggemma-300m"),
            dimensions=int(getattr(effective, "embedding_dimensions", 768) or 768),
        )
    return LiteLLMEmbeddingAdapter()

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from src.shared_kernel.config import get_settings

# Deterministic test-only 32-byte url-safe base64 Fernet key for integration tests
# that boot the FastAPI app or invoke calendar adapters without a real `.env` file.
_TEST_CALENDAR_ENCRYPTION_KEY = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="


@pytest.fixture(autouse=True)
def _ensure_integration_calendar_encryption_key(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Provide a deterministic test-only Fernet key when CALENDAR_ENCRYPTION_KEY is unset."""
    if not os.environ.get("CALENDAR_ENCRYPTION_KEY", "").strip():
        monkeypatch.setenv("CALENDAR_ENCRYPTION_KEY", _TEST_CALENDAR_ENCRYPTION_KEY)
    get_settings.cache_clear()
    try:
        yield
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()

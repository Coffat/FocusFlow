"""Unit tests must not inherit provider credentials or infrastructure from real .env files."""

from collections.abc import Iterator

import pytest

from src.shared_kernel.config import Settings, get_settings


@pytest.fixture(autouse=True)
def isolate_unit_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Explicit Settings(_env_file=...) tests still control their own file. Only the
    # default lookup is disabled; production Settings/configuration is unchanged.
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

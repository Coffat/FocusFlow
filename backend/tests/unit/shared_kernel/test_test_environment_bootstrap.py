"""Regression for safe settings before any test collection imports the app."""

from src.shared_kernel.config import Settings

# Evaluated during collection, before the per-test autouse fixture can help.
_DOTENV_AT_COLLECTION = Settings.model_config.get("env_file")


def test_dotenv_disabled_before_collection() -> None:
    assert _DOTENV_AT_COLLECTION is None
    assert Settings.model_config.get("env_file") is None

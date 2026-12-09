from dataclasses import replace

import pytest

from src.shared_kernel.domain.ai_provider_config import AIProviderConfig


def config(**values: object) -> AIProviderConfig:
    return replace(
        AIProviderConfig(
            provider="gemini",
            model="gemini-4-hydrogen-medium",
            api_key="FIXTURE_KEY",
            base_url="https://gateway.example.invalid",
        ),
        **values,
    )


def test_cobhub_config_retains_hydrogen_and_hides_key_in_repr() -> None:
    value = config()
    value.validate("production")
    assert value.model == "gemini-4-hydrogen-medium"
    assert "FIXTURE_KEY" not in repr(value)


@pytest.mark.parametrize(
    "url",
    [
        "http://gateway.example.invalid",
        "https://169.254.169.254/latest",
        "https://10.0.0.1",
        "https://127.0.0.1",
        "https://[::1]",
        "https://key:secret@example.invalid",
        "https://example.invalid/?key=secret",
        "file:///etc/passwd",
        "https://host.docker.internal",
        "https://metadata.google.internal",
    ],
)
def test_rejects_unsafe_production_endpoint(url: str) -> None:
    with pytest.raises(ValueError):
        config(base_url=url).validate("production")


@pytest.mark.parametrize(
    "url", ["http://localhost:8045", "http://127.0.0.1:8045", "http://host.docker.internal:8045"]
)
def test_local_http_only_outside_production(url: str) -> None:
    config(base_url=url).validate("development")
    with pytest.raises(ValueError):
        config(base_url=url).validate("production")


@pytest.mark.parametrize(
    "values",
    [
        {"provider": "unknown"},
        {"model": ""},
        {"api_key": "", "base_url": None, "thinking_control": "param"},
        {"thinking_control": "other"},
        {"base_url": None, "thinking_control": "model_suffix"},
    ],
)
def test_invalid_config(values: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        config(**values).validate("production")


def test_direct_providers_use_param_mode_and_optional_base_url() -> None:
    for provider in ("gemini", "openai", "anthropic"):
        config(provider=provider, base_url=None, thinking_control="param").validate("production")

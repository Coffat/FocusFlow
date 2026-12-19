from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from uuid6 import uuid7

from src.account.presentation import admin_ai_config_router as routes
from src.account.presentation.deps import (
    get_ai_config_repository,
    get_current_user,
    get_update_ai_config_use_case,
)
from src.shared_kernel.application.ai_config_resolver import AIConfigResolver
from src.shared_kernel.application.ai_provider_config import (
    AIConfigConflictError,
    StoredAIProviderConfig,
    UpdateAIProviderConfig,
    guard_credential_reuse,
)
from src.shared_kernel.config import Settings
from src.shared_kernel.domain.ai_provider_config import AIProviderConfig
from src.shared_kernel.infrastructure.external_ai.provider_config_runtime import (
    settings_from_config,
)
from src.shared_kernel.infrastructure.security.encryption import (
    decrypt_token,
    encrypt_token,
    generate_fernet_key,
)


def entry(version: int = 1) -> StoredAIProviderConfig:
    return StoredAIProviderConfig(
        uuid7(),
        AIProviderConfig(
            provider="gemini",
            model="gemini-4-hydrogen-medium",
            api_key="FIXTURE_KEY_ABCD",
            base_url="https://gateway.example.invalid",
        ),
        version,
        uuid7(),
        datetime(2026, 12, 4, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_resolver_env_never_touch_db_or_redis() -> None:
    load, version = AsyncMock(), AsyncMock()
    resolver = AIConfigResolver(load=load, version=version, clock=lambda: 0)
    assert await resolver.resolve(source="env") is None
    load.assert_not_awaited()
    version.assert_not_awaited()


@pytest.mark.asyncio
async def test_cache_version_and_ttl_preserve_old_workflow_snapshot() -> None:
    now = [0.0]
    first, second = entry(), entry(2)
    load = AsyncMock(side_effect=[first, second, None])
    version = AsyncMock(return_value=0)
    resolver = AIConfigResolver(load=load, version=version, clock=lambda: now[0])
    snapshot = await resolver.resolve(source="auto")
    assert await resolver.resolve(source="auto") is first
    assert load.await_count == 1
    version.return_value = 1
    assert await resolver.resolve(source="auto") is second
    assert snapshot is first and snapshot.version == 1
    now[0] = 16
    assert await resolver.resolve(source="auto") is None
    assert load.await_count == 3


@pytest.mark.asyncio
async def test_update_checks_role_version_and_keeps_existing_key() -> None:
    previous = entry()
    repo = SimpleNamespace(
        active=AsyncMock(return_value=previous), lock_updates=AsyncMock(), append=AsyncMock()
    )
    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=False)
    uow.commit = AsyncMock()
    use_case = UpdateAIProviderConfig(repo, uow)
    kwargs = dict(
        acting_role="ADMIN",
        actor_id=uuid7(),
        config_id=uuid7(),
        config=replace(previous.config, api_key=""),
        version=1,
        clear_api_key=False,
        environment="production",
        now=previous.created_at,
    )
    saved = await use_case.execute(**kwargs)
    assert saved.config.api_key == previous.config.api_key
    assert saved.version == 2
    uow.commit.assert_awaited_once()
    with pytest.raises(AIConfigConflictError):
        await use_case.execute(**{**kwargs, "version": 0})
    with pytest.raises(PermissionError):
        await use_case.execute(**{**kwargs, "acting_role": "LEARNER"})


def test_settings_snapshot_does_not_mutate_global_defaults_and_key_is_encrypted() -> None:
    base = Settings(llm_provider="gemini", llm_model="gemini-4-hydrogen-medium")
    changed = settings_from_config(base, replace(entry().config, model="custom-model"))
    assert base.llm_model == "gemini-4-hydrogen-medium"
    assert changed.llm_model == "custom-model"
    key = generate_fernet_key()
    encrypted = encrypt_token("FIXTURE_SECRET", key)
    assert "FIXTURE_SECRET" not in encrypted
    assert decrypt_token(encrypted, key) == "FIXTURE_SECRET"


def test_blank_key_cannot_forward_existing_credential_to_a_different_host() -> None:
    old = entry().config
    changed = replace(old, api_key="", base_url="https://another.example.invalid")
    with pytest.raises(ValueError):
        guard_credential_reuse(changed, old, clear=False)
    guard_credential_reuse(changed, old, clear=True)
    guard_credential_reuse(replace(changed, api_key="FIXTURE_NEW_KEY"), old, clear=False)
    guard_credential_reuse(
        replace(old, api_key="", base_url=old.base_url + "/v1beta"), old, clear=False
    )


def make_app(role: str = "ADMIN") -> tuple[FastAPI, SimpleNamespace]:
    app = FastAPI()
    app.include_router(routes.router)
    user = SimpleNamespace(id=uuid7(), role=role, is_admin=lambda: role == "ADMIN")
    repository = SimpleNamespace(
        active=AsyncMock(return_value=entry()), history=AsyncMock(return_value=[entry()])
    )
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_ai_config_repository] = lambda: repository
    app.dependency_overrides[get_update_ai_config_use_case] = lambda: SimpleNamespace(
        execute=AsyncMock(side_effect=AIConfigConflictError())
    )
    return app, repository


@pytest.mark.asyncio
async def test_admin_reads_masked_only_and_learner_is_forbidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(routes, "get_settings", lambda: Settings(llm_provider="gemini"))
    for role, expected in [("ADMIN", 200), ("LEARNER", 403)]:
        app, _ = make_app(role)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/admin/ai-provider-config")
            assert response.status_code == expected
            assert "FIXTURE_KEY" not in response.text
            assert "api_key_encrypted" not in response.text
            if expected == 200:
                assert response.json()["api_key_last4"] == "ABCD"
                assert "api_key" not in response.json()
                history = await client.get("/api/v1/admin/ai-provider-config/history")
                assert "FIXTURE_KEY" not in history.text


@pytest.mark.asyncio
async def test_connection_probe_sanitizes_provider_error_and_enforces_admin_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app, _ = make_app()
    limiter = AsyncMock()
    monkeypatch.setattr(routes, "enforce_rate_limit", limiter)
    monkeypatch.setattr(routes, "validate_public_endpoint", AsyncMock())
    monkeypatch.setattr(
        routes,
        "LiteLLMAdapter",
        lambda **kwargs: SimpleNamespace(
            generate_structured=AsyncMock(side_effect=RuntimeError("LEAK_THIS_FIXTURE_KEY"))
        ),
    )
    body = dict(
        provider="gemini",
        model="gemini-4-hydrogen-medium",
        thinking_control="model_suffix",
        base_url="https://gateway.example.invalid",
        version=1,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/v1/admin/ai-provider-config/test", json=body)
        assert response.status_code == 200
        assert not response.json()["ok"]
        assert "LEAK_THIS" not in response.text
        assert limiter.await_args.args[1] == "admin_ai_config_test"
        conflict = await client.put("/api/v1/admin/ai-provider-config", json=body)
        assert conflict.status_code == 409


@pytest.mark.asyncio
async def test_validation_response_does_not_echo_invalid_api_key() -> None:
    app, _ = make_app()
    body = dict(
        provider="gemini",
        model="model",
        thinking_control="model_suffix",
        version=1,
        api_key="LEAK_THIS_FIXTURE" * 300,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.put("/api/v1/admin/ai-provider-config", json=body)
        assert response.status_code == 422
        assert "LEAK_THIS" not in response.text


@pytest.mark.asyncio
async def test_first_save_keeps_env_key_when_form_leaves_it_blank(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app, repository = make_app()
    repository.active.return_value = None
    use_case = SimpleNamespace(execute=AsyncMock(return_value=entry()))
    app.dependency_overrides[get_update_ai_config_use_case] = lambda: use_case
    monkeypatch.setattr(
        routes,
        "get_settings",
        lambda: Settings(
            llm_provider="gemini",
            llm_base_url="https://gateway.example.invalid",
            llm_api_key="FIXTURE_ENV_KEY",
        ),
    )
    monkeypatch.setattr(routes, "validate_public_endpoint", AsyncMock())
    monkeypatch.setattr(routes, "redis_version", AsyncMock(return_value=1))
    body = dict(
        provider="gemini",
        model="model",
        thinking_control="model_suffix",
        base_url="https://gateway.example.invalid",
        version=0,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.put("/api/v1/admin/ai-provider-config", json=body)
        assert response.status_code == 200
        assert use_case.execute.await_args.kwargs["config"].api_key == "FIXTURE_ENV_KEY"
        assert "FIXTURE_ENV_KEY" not in response.text


@pytest.mark.asyncio
async def test_save_unknown_model_without_prices_and_optional_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from decimal import Decimal

    app, repository = make_app()
    repository.lock_updates = AsyncMock()
    repository.append = AsyncMock()
    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=False)
    uow.commit = AsyncMock()
    use_case = UpdateAIProviderConfig(repository, uow)
    app.dependency_overrides[get_update_ai_config_use_case] = lambda: use_case
    monkeypatch.setattr(
        routes, "get_settings", lambda: Settings(llm_provider="gemini", environment="development")
    )
    monkeypatch.setattr(routes, "redis_version", AsyncMock(return_value=2))
    body = dict(
        provider="gemini",
        model="unknown-new-model",
        model_high="another-model-high",
        thinking_control="model_suffix",
        base_url="https://gateway.example.invalid",
        version=1,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.put("/api/v1/admin/ai-provider-config", json=body)
        assert response.status_code == 200
        assert [p["cost_status"] for p in response.json()["pricing"]] == ["UNPRICED", "UNPRICED"]
        assert repository.append.await_count == 1
        uow.commit.assert_awaited_once()
        bad = await client.put(
            "/api/v1/admin/ai-provider-config", json={**body, "input_price_per_million": "1"}
        )
        assert bad.status_code == 422
        priced = await client.put(
            "/api/v1/admin/ai-provider-config",
            json={
                **body,
                "input_price_per_million": "2",
                "cached_input_price_per_million": "0.1",
                "output_price_per_million": "3",
            },
        )
        assert priced.status_code == 200
        prices = priced.json()["pricing"]
        assert prices[0]["cost_status"] == "ESTIMATED"
        assert prices[1]["cost_status"] == "UNPRICED"
        stored = repository.append.await_args.args[0]
        assert stored.config.input_price_per_million == Decimal("2")
        assert stored.config.cached_input_price_per_million == Decimal("0.1")


@pytest.mark.asyncio
async def test_get_config_exposes_supported_providers_and_updated_by_and_rollback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.account.presentation.deps import get_rollback_ai_config_use_case
    from src.shared_kernel.application.ai_provider_config import (
        AIConfigNotFoundError,
        RollbackAIProviderConfig,
    )

    v1 = entry(version=1)
    v2 = StoredAIProviderConfig(
        id=uuid7(),
        config=replace(v1.config, model="gemini-new-model", api_key="FIXTURE_KEY_V2"),
        version=2,
        updated_by_user_id=uuid7(),
        created_at=v1.created_at,
    )
    app, repository = make_app()
    repository.active = AsyncMock(return_value=v2)
    repository.history = AsyncMock(return_value=[v2, v1])
    repository.get_by_version = AsyncMock(side_effect=lambda v: {1: v1, 2: v2}.get(v))
    repository.lock_updates = AsyncMock()
    repository.append = AsyncMock()

    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=False)
    uow.commit = AsyncMock()
    rollback_uc = RollbackAIProviderConfig(repository, uow)
    app.dependency_overrides[get_rollback_ai_config_use_case] = lambda: rollback_uc

    audit_events: list[tuple[str, dict[str, object]]] = []
    monkeypatch.setattr(
        routes,
        "emit_audit_event",
        lambda event_type, **kw: audit_events.append((event_type, kw)),
    )
    monkeypatch.setattr(
        routes, "get_settings", lambda: Settings(llm_provider="gemini", environment="development")
    )
    monkeypatch.setattr(routes, "redis_version", AsyncMock(return_value=3))
    monkeypatch.setattr(routes, "validate_public_endpoint", AsyncMock())

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        get_resp = await client.get("/api/v1/admin/ai-provider-config")
        assert get_resp.status_code == 200
        get_data = get_resp.json()
        assert get_data["updated_by_user_id"] == str(v2.updated_by_user_id)
        provider_ids = [p["id"] for p in get_data["supported_providers"]]
        assert provider_ids == ["gemini", "openai", "anthropic"]
        assert all(p["suggested_models"] for p in get_data["supported_providers"])

        # Optimistic concurrency conflict -> 409
        conflict_resp = await client.post(
            "/api/v1/admin/ai-provider-config/rollback",
            json={"target_version": 1, "expected_version": 1, "reason": "stale"},
        )
        assert conflict_resp.status_code == 409

        # Missing target version -> 404
        missing_resp = await client.post(
            "/api/v1/admin/ai-provider-config/rollback",
            json={"target_version": 99, "expected_version": 2, "reason": "missing"},
        )
        assert missing_resp.status_code == 404

        # Valid rollback appends v3 copying v1 settings & key
        ok_resp = await client.post(
            "/api/v1/admin/ai-provider-config/rollback",
            json={"target_version": 1, "expected_version": 2, "reason": "revert regression"},
        )
        assert ok_resp.status_code == 200
        ok_data = ok_resp.json()
        assert ok_data["version"] == 3
        assert ok_data["model"] == v1.config.model
        assert ok_data["api_key_last4"] == "ABCD"
        assert "FIXTURE_KEY" not in ok_resp.text
        saved_entry = repository.append.await_args.args[0]
        assert saved_entry.config.api_key == v1.config.api_key
        assert any(ev[0] == "admin.ai_config.rolled_back" for ev in audit_events)

    # Also assert non-ADMIN is rejected at use-case layer
    with pytest.raises(PermissionError):
        await rollback_uc.execute(
            acting_role="LEARNER",
            actor_id=uuid7(),
            config_id=uuid7(),
            target_version=1,
            expected_version=2,
            environment="development",
            now=v1.created_at,
        )
    with pytest.raises(AIConfigNotFoundError):
        await rollback_uc.execute(
            acting_role="ADMIN",
            actor_id=uuid7(),
            config_id=uuid7(),
            target_version=77,
            expected_version=2,
            environment="development",
            now=v1.created_at,
        )

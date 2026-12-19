import asyncio
import time
from collections.abc import Callable, Coroutine
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field
from starlette.responses import Response
from uuid6 import uuid7

from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import (
    get_ai_config_repository,
    get_current_admin_user,
    get_rollback_ai_config_use_case,
    get_update_ai_config_use_case,
)
from src.shared_kernel.application.admin_ai_probe import build_system_prompt_registry
from src.shared_kernel.application.ai_provider_config import (
    AIConfigConflictError,
    AIConfigNotFoundError,
    RollbackAIProviderConfig,
    StoredAIProviderConfig,
    UpdateAIProviderConfig,
    guard_credential_reuse,
)
from src.shared_kernel.application.audit import emit_audit_event
from src.shared_kernel.application.harness.execution_manager import AIExecutionManager
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.ai_provider_config import (
    SUPPORTED_AI_PROVIDERS,
    AIProviderConfig,
)
from src.shared_kernel.domain.model_pricing import UnknownModelPricingError, get_pricing_schedule
from src.shared_kernel.infrastructure.external_ai.litellm_adapter import LiteLLMAdapter
from src.shared_kernel.infrastructure.external_ai.provider_config_repository import (
    SqlAlchemyAIConfigRepository,
)
from src.shared_kernel.infrastructure.external_ai.provider_config_runtime import (
    config_from_settings,
    redis_version,
    settings_from_config,
    validate_public_endpoint,
)
from src.shared_kernel.infrastructure.security.rate_limiter import enforce_rate_limit


class SensitiveAIConfigRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()

        async def sanitized_handler(request: Request) -> Response:
            try:
                return await original(request)
            except RequestValidationError:
                # FastAPI's default validation response includes raw input, including secret fields.
                raise HTTPException(422, detail="Dữ liệu cấu hình AI không hợp lệ") from None

        return sanitized_handler


router = APIRouter(
    prefix="/api/v1/admin/ai-provider-config",
    tags=["Admin AI configuration"],
    route_class=SensitiveAIConfigRoute,
)


class AIProviderConfigRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["gemini", "openai", "anthropic"]
    base_url: str | None = Field(default=None, max_length=2048)
    model: str = Field(min_length=1, max_length=200)
    model_low: str | None = Field(default=None, max_length=200)
    model_medium: str | None = Field(default=None, max_length=200)
    model_high: str | None = Field(default=None, max_length=200)
    thinking_control: Literal["model_suffix", "param"]
    api_key: str = Field(default="", max_length=4096, repr=False)
    clear_api_key: bool = False
    version: int = Field(ge=0)
    input_price_per_million: Decimal | None = Field(
        default=None, ge=0, le=1000000, decimal_places=8
    )
    cached_input_price_per_million: Decimal | None = Field(
        default=None, ge=0, le=1000000, decimal_places=8
    )
    output_price_per_million: Decimal | None = Field(
        default=None, ge=0, le=1000000, decimal_places=8
    )

    def to_domain(self) -> AIProviderConfig:
        return AIProviderConfig(
            provider=self.provider,
            model=self.model.strip(),
            api_key=self.api_key.strip(),
            base_url=self.base_url.strip() if self.base_url else None,
            model_low=self.model_low,
            model_medium=self.model_medium,
            model_high=self.model_high,
            thinking_control=self.thinking_control,
            input_price_per_million=self.input_price_per_million,
            cached_input_price_per_million=self.cached_input_price_per_million,
            output_price_per_million=self.output_price_per_million,
        )


class ModelPriceResponse(BaseModel):
    model: str
    cost_status: Literal["ESTIMATED", "UNPRICED"]
    pricing_version: str | None = None
    input_price_per_million: Decimal | None = None
    cached_input_price_per_million: Decimal | None = None
    output_price_per_million: Decimal | None = None
    source_url: str | None = None
    gateway_cost_status: Literal["UNVERIFIED"] = "UNVERIFIED"


class SupportedAIProviderResponse(BaseModel):
    id: str
    label: str
    default_base_url: str | None = None
    suggested_models: list[str] = Field(default_factory=list)


class AIProviderConfigRollbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    expected_version: int = Field(ge=1)
    reason: str = Field(default="", max_length=500)


class AIProviderConfigResponse(BaseModel):
    provider: str
    base_url: str | None
    model: str
    model_low: str | None
    model_medium: str | None
    model_high: str | None
    thinking_control: str
    api_key_last4: str | None
    version: int
    source: Literal["DATABASE", "ENV"]
    updated_at: datetime | None
    updated_by_user_id: str | None = None
    input_price_per_million: Decimal | None = None
    cached_input_price_per_million: Decimal | None = None
    output_price_per_million: Decimal | None = None
    pricing: list[ModelPriceResponse] = Field(default_factory=list)
    supported_providers: list[SupportedAIProviderResponse] = Field(default_factory=list)


class AIConnectionTestResponse(BaseModel):
    ok: bool
    latency_ms: int
    model: str
    message: str


class _ConnectionProbe(BaseModel):
    status: Literal["OK"]


def _supported_provider_responses() -> list[SupportedAIProviderResponse]:
    return [
        SupportedAIProviderResponse(
            id=p.id,
            label=p.label,
            default_base_url=p.default_base_url,
            suggested_models=list(p.suggested_models),
        )
        for p in SUPPORTED_AI_PROVIDERS
    ]


def public_config(
    config: AIProviderConfig,
    version: int,
    source: Literal["DATABASE", "ENV"],
    updated_at: datetime | None = None,
    *,
    updated_by_user_id: str | None = None,
    include_supported_providers: bool = False,
) -> AIProviderConfigResponse:
    pricing = []
    override = config.pricing_override(f"ADMIN-CONFIG-{version}")
    on = datetime.now(UTC).date()
    for model in dict.fromkeys(
        m for m in (config.model, config.model_low, config.model_medium, config.model_high) if m
    ):
        schedule = override.schedule_for(model, on) if override else None
        if schedule is None:
            try:
                schedule = get_pricing_schedule(model, on)
            except UnknownModelPricingError:
                pass
        pricing.append(
            ModelPriceResponse(
                model=model,
                cost_status="ESTIMATED" if schedule else "UNPRICED",
                pricing_version=schedule.version if schedule else None,
                input_price_per_million=schedule.input_price_per_million if schedule else None,
                cached_input_price_per_million=schedule.cached_input_price_per_million
                if schedule
                else None,
                output_price_per_million=schedule.output_price_per_million if schedule else None,
                source_url=schedule.source_url if schedule else None,
            )
        )
    return AIProviderConfigResponse(
        input_price_per_million=config.input_price_per_million,
        cached_input_price_per_million=config.cached_input_price_per_million,
        output_price_per_million=config.output_price_per_million,
        pricing=pricing,
        provider=config.provider,
        base_url=config.base_url,
        model=config.model,
        model_low=config.model_low,
        model_medium=config.model_medium,
        model_high=config.model_high,
        thinking_control=config.thinking_control,
        api_key_last4=config.api_key[-4:] if config.api_key else None,
        version=version,
        source=source,
        updated_at=updated_at,
        updated_by_user_id=updated_by_user_id,
        supported_providers=(
            _supported_provider_responses() if include_supported_providers else []
        ),
    )


def public_entry(
    entry: StoredAIProviderConfig,
    *,
    include_supported_providers: bool = False,
) -> AIProviderConfigResponse:
    return public_config(
        entry.config,
        entry.version,
        "DATABASE",
        entry.created_at,
        updated_by_user_id=str(entry.updated_by_user_id),
        include_supported_providers=include_supported_providers,
    )


@router.get("", response_model=AIProviderConfigResponse)
async def get_config(
    admin: UserORM = Depends(get_current_admin_user),
    repository: SqlAlchemyAIConfigRepository = Depends(get_ai_config_repository),
) -> AIProviderConfigResponse:
    stored = await repository.active()
    base = get_settings()
    database_active = base.ai_config_source.lower() != "env"
    if stored and database_active:
        return public_entry(stored, include_supported_providers=True)
    effective = base
    source: Literal["DATABASE", "ENV"] = "ENV"
    return public_config(
        config_from_settings(effective),
        stored.version if stored else 0,
        source,
        stored.created_at if stored else None,
        updated_by_user_id=str(stored.updated_by_user_id) if stored else None,
        include_supported_providers=True,
    )


@router.get("/history", response_model=list[AIProviderConfigResponse])
async def history(
    limit: int = Query(default=20, ge=1, le=100),
    admin: UserORM = Depends(get_current_admin_user),
    repository: SqlAlchemyAIConfigRepository = Depends(get_ai_config_repository),
) -> list[AIProviderConfigResponse]:
    return [public_entry(entry) for entry in await repository.history(limit)]


@router.put("", response_model=AIProviderConfigResponse)
async def update_config(
    body: AIProviderConfigRequest,
    admin: UserORM = Depends(get_current_admin_user),
    repository: SqlAlchemyAIConfigRepository = Depends(get_ai_config_repository),
    use_case: UpdateAIProviderConfig = Depends(get_update_ai_config_use_case),
) -> AIProviderConfigResponse:
    settings = get_settings()
    config = body.to_domain()
    old = await repository.active()
    try:
        guard_credential_reuse(
            config, old.config if old else config_from_settings(settings), clear=body.clear_api_key
        )
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    key = (
        ""
        if body.clear_api_key
        else config.api_key or (old.config.api_key if old else settings.llm_api_key)
    )
    if old is None and not body.clear_api_key:
        config = replace(config, api_key=key)
    try:
        await validate_public_endpoint(replace(config, api_key=key), settings.environment)
        entry = await use_case.execute(
            acting_role=admin.role,
            actor_id=admin.id,
            config_id=uuid7(),
            config=config,
            version=body.version,
            clear_api_key=body.clear_api_key,
            environment=settings.environment,
            now=datetime.now(UTC),
        )
    except AIConfigConflictError as exc:
        raise HTTPException(
            409, detail="Cấu hình vừa thay đổi. Hãy tải lại trước khi lưu."
        ) from exc
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    await redis_version(settings, increment=True)
    emit_audit_event(
        "admin.ai_config.updated",
        actor_id=str(admin.id),
        target_id=str(entry.id),
        before=(
            {
                "version": old.version,
                "provider": old.config.provider,
                "model": old.config.model,
                "base_url_host": urlsplit(old.config.base_url or "").hostname,
            }
            if old is not None
            else None
        ),
        after={
            "version": entry.version,
            "provider": entry.config.provider,
            "model": entry.config.model,
            "base_url_host": urlsplit(entry.config.base_url or "").hostname,
            "api_key_last4": entry.config.api_key[-4:] if entry.config.api_key else None,
        },
    )
    return public_entry(entry, include_supported_providers=True)


@router.post("/rollback", response_model=AIProviderConfigResponse)
async def rollback_config(
    body: AIProviderConfigRollbackRequest,
    admin: UserORM = Depends(get_current_admin_user),
    repository: SqlAlchemyAIConfigRepository = Depends(get_ai_config_repository),
    use_case: RollbackAIProviderConfig = Depends(get_rollback_ai_config_use_case),
) -> AIProviderConfigResponse:
    settings = get_settings()
    target_preview = await repository.get_by_version(body.target_version)
    if target_preview is not None:
        try:
            await validate_public_endpoint(target_preview.config, settings.environment)
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
    try:
        entry, previous = await use_case.execute(
            acting_role=admin.role,
            actor_id=admin.id,
            config_id=uuid7(),
            target_version=body.target_version,
            expected_version=body.expected_version,
            environment=settings.environment,
            now=datetime.now(UTC),
        )
    except AIConfigConflictError as exc:
        raise HTTPException(
            409, detail="Cấu hình vừa thay đổi. Hãy tải lại trước khi khôi phục."
        ) from exc
    except AIConfigNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    await redis_version(settings, increment=True)
    emit_audit_event(
        "admin.ai_config.rolled_back",
        actor_id=str(admin.id),
        target_id=str(entry.id),
        before={
            "version": previous.version,
            "provider": previous.config.provider,
            "model": previous.config.model,
            "base_url_host": urlsplit(previous.config.base_url or "").hostname,
        },
        after={
            "version": entry.version,
            "restored_from_version": body.target_version,
            "provider": entry.config.provider,
            "model": entry.config.model,
            "base_url_host": urlsplit(entry.config.base_url or "").hostname,
            "api_key_last4": entry.config.api_key[-4:] if entry.config.api_key else None,
        },
        reason=body.reason.strip() or None,
    )
    return public_entry(entry, include_supported_providers=True)


@router.post("/test", response_model=AIConnectionTestResponse)
async def test_connection(
    body: AIProviderConfigRequest,
    request: Request,
    admin: UserORM = Depends(get_current_admin_user),
    repository: SqlAlchemyAIConfigRepository = Depends(get_ai_config_repository),
) -> AIConnectionTestResponse:
    await enforce_rate_limit(request, "admin_ai_config_test", identifier=str(admin.id))
    started = time.perf_counter()
    config = body.to_domain()
    settings = get_settings()
    try:
        async with asyncio.timeout(15):
            old = await repository.active()
            guard_credential_reuse(
                config,
                old.config if old else config_from_settings(settings),
                clear=body.clear_api_key,
            )
            key = (
                ""
                if body.clear_api_key
                else config.api_key or (old.config.api_key if old else settings.llm_api_key)
            )
            config = replace(config, api_key=key)
            await validate_public_endpoint(config, settings.environment)
            provider = LiteLLMAdapter(settings=settings_from_config(settings, config))
            template = build_system_prompt_registry().list_templates()[0]
            manager = AIExecutionManager(
                provider=provider, manage_quota=False, timeout_seconds=15, max_retries=0
            )
            result = await manager.execute(
                user_id=admin.id,
                operation_type="ADMIN_CONNECTION_TEST",
                system_prompt=template.system_template,
                prompt_template=template,
                user_prompt="Connection test.",
                response_schema=_ConnectionProbe,
                thinking_level="LOW",
            )
            ok = getattr(result.value, "status", None) == "OK"
            message = "Kết nối thành công" if ok else "Phản hồi kiểm tra không hợp lệ"
            model = result.model_id or config.model
    except Exception:
        # Provider errors may contain headers, request URLs or API keys; never return str(exc).
        ok, model, message = (
            False,
            config.model,
            "Không kết nối được. Hãy kiểm tra URL, model và API key.",
        )
    elapsed = round((time.perf_counter() - started) * 1000)
    emit_audit_event(
        "admin.ai_config.connection_tested",
        actor_id=str(admin.id),
        target_id=None,
        ok=ok,
        latency_ms=elapsed,
        model=model,
        provider=config.provider,
    )
    return AIConnectionTestResponse(ok=ok, model=model, latency_ms=elapsed, message=message)

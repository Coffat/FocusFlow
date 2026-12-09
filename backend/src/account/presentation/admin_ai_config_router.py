import asyncio
import time
from collections.abc import Callable, Coroutine
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal
from urllib.parse import urlsplit

import structlog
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
    get_update_ai_config_use_case,
)
from src.shared_kernel.application.admin_ai_probe import build_system_prompt_registry
from src.shared_kernel.application.ai_provider_config import (
    AIConfigConflictError,
    StoredAIProviderConfig,
    UpdateAIProviderConfig,
    guard_credential_reuse,
)
from src.shared_kernel.application.harness.execution_manager import AIExecutionManager
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.ai_provider_config import AIProviderConfig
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
logger = structlog.get_logger(__name__)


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
    input_price_per_million: Decimal | None = None
    cached_input_price_per_million: Decimal | None = None
    output_price_per_million: Decimal | None = None
    pricing: list[ModelPriceResponse] = Field(default_factory=list)


class AIConnectionTestResponse(BaseModel):
    ok: bool
    latency_ms: int
    model: str
    message: str


class _ConnectionProbe(BaseModel):
    status: Literal["OK"]


def public_config(
    config: AIProviderConfig,
    version: int,
    source: Literal["DATABASE", "ENV"],
    updated_at: datetime | None = None,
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
    )


def public_entry(entry: StoredAIProviderConfig) -> AIProviderConfigResponse:
    return public_config(entry.config, entry.version, "DATABASE", entry.created_at)


@router.get("", response_model=AIProviderConfigResponse)
async def get_config(
    admin: UserORM = Depends(get_current_admin_user),
    repository: SqlAlchemyAIConfigRepository = Depends(get_ai_config_repository),
) -> AIProviderConfigResponse:
    stored = await repository.active()
    base = get_settings()
    database_active = base.ai_config_source.lower() != "env"
    if stored and database_active:
        return public_entry(stored)
    effective = base
    source: Literal["DATABASE", "ENV"] = "ENV"
    return public_config(
        config_from_settings(effective),
        stored.version if stored else 0,
        source,
        stored.created_at if stored else None,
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
    logger.info(
        "admin_ai_config_updated",
        admin_id=str(admin.id),
        provider=entry.config.provider,
        model=entry.config.model,
        base_url_host=urlsplit(entry.config.base_url or "").hostname,
        api_key_last4=entry.config.api_key[-4:] if entry.config.api_key else None,
        version=entry.version,
    )
    return public_entry(entry)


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
    logger.info(
        "admin_ai_config_connection_test",
        admin_id=str(admin.id),
        ok=ok,
        latency_ms=elapsed,
        model=model,
    )
    return AIConnectionTestResponse(ok=ok, model=model, latency_ms=elapsed, message=message)

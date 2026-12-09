import asyncio
import socket
import time
from ipaddress import ip_address
from urllib.parse import urlsplit

import structlog
from redis.asyncio import Redis

from src.shared_kernel.application.ai_config_resolver import AIConfigResolver
from src.shared_kernel.application.ai_provider_config import StoredAIProviderConfig
from src.shared_kernel.config import Settings
from src.shared_kernel.domain.ai_provider_config import AIProviderConfig
from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.external_ai.provider_config_repository import (
    SqlAlchemyAIConfigRepository,
)

logger = structlog.get_logger(__name__)
_resolvers: dict[int, tuple[Settings, AIConfigResolver]] = {}


async def redis_version(settings: Settings, *, increment: bool = False) -> int:
    try:
        async with Redis.from_url(
            settings.redis_url, socket_connect_timeout=0.2, socket_timeout=0.2
        ) as redis:
            if increment:
                return int(await redis.incr("ai_provider_config:version"))
            return int(await redis.get("ai_provider_config:version") or 0)
    except Exception:
        # TTL still bounds propagation when invalidation transport is down.
        logger.warning("ai_config_version_transport_unavailable")
        return 0


async def validate_public_endpoint(config: AIProviderConfig, environment: str) -> None:
    config.validate(environment)
    if environment.lower() != "production" or not config.base_url:
        return
    host = urlsplit(config.base_url).hostname
    try:
        addresses = await asyncio.wait_for(
            asyncio.to_thread(socket.getaddrinfo, host, None), timeout=3
        )
    except (OSError, TimeoutError) as exc:
        raise ValueError("Không phân giải được Base URL") from exc
    if not addresses or any(not ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError("Base URL phải phân giải hoàn toàn tới địa chỉ công khai")


def config_from_settings(settings: Settings) -> AIProviderConfig:
    return AIProviderConfig(
        provider=settings.llm_provider,
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url or None,
        model_low=settings.llm_model_low or None,
        model_medium=settings.llm_model_medium or None,
        model_high=settings.llm_model_high or None,
        thinking_control=settings.llm_thinking_control,
    )


def settings_from_config(
    settings: Settings, config: AIProviderConfig, pricing_version: str = "ADMIN-PREVIEW"
) -> Settings:
    return settings.model_copy(
        update={
            "llm_pricing_override": config.pricing_override(pricing_version),
            "llm_provider": config.provider,
            "llm_model": config.model,
            "llm_api_key": config.api_key,
            "llm_base_url": config.base_url or "",
            "llm_model_low": config.model_low or config.model,
            "llm_model_medium": config.model_medium or config.model,
            "llm_model_high": config.model_high or config.model,
            "llm_thinking_control": config.thinking_control,
            "llm_fallback_models": "",
        }
    )


async def resolve_llm_settings(settings: Settings) -> Settings:
    if settings.ai_config_source.lower() == "env":
        return settings
    key = id(settings)
    if key not in _resolvers:

        async def load() -> StoredAIProviderConfig | None:
            async with async_session_factory() as session:
                return await SqlAlchemyAIConfigRepository(session, settings.fernet_key).active()

        async def version() -> int:
            return await redis_version(settings)

        _resolvers[key] = (
            settings,
            AIConfigResolver(
                load=load,
                version=version,
                clock=time.monotonic,
                ttl=settings.ai_config_cache_ttl_seconds,
            ),
        )
    entry = await _resolvers[key][1].resolve(source=settings.ai_config_source)
    if entry is None:
        return settings
    logger.info(
        "ai_provider_config_snapshot",
        source="DATABASE",
        version=entry.version,
        provider=entry.config.provider,
        model=entry.config.model,
    )
    return settings_from_config(settings, entry.config, f"ADMIN-CONFIG-{entry.version}")

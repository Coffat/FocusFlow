from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Protocol
from urllib.parse import urlsplit
from uuid import UUID

from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.domain.ai_provider_config import AIProviderConfig


class AIConfigConflictError(Exception):
    pass


class AIConfigNotFoundError(Exception):
    pass


def guard_credential_reuse(
    config: AIProviderConfig, previous: AIProviderConfig, *, clear: bool
) -> None:
    if config.api_key or clear or not previous.api_key:
        return
    old_url, new_url = urlsplit(previous.base_url or ""), urlsplit(config.base_url or "")
    old_identity = (previous.provider, old_url.scheme.lower(), old_url.netloc.lower())
    new_identity = (config.provider, new_url.scheme.lower(), new_url.netloc.lower())
    if old_identity != new_identity:
        raise ValueError(
            "Khi đổi nhà cung cấp hoặc host Base URL, hãy nhập lại khóa hoặc chọn xóa khóa"
        )


@dataclass(frozen=True, slots=True)
class StoredAIProviderConfig:
    id: UUID
    config: AIProviderConfig = field(repr=False)
    version: int
    updated_by_user_id: UUID
    created_at: datetime


class AIConfigRepositoryPort(Protocol):
    async def active(self) -> StoredAIProviderConfig | None: ...
    async def get_by_version(self, version: int) -> StoredAIProviderConfig | None: ...
    async def history(self, limit: int) -> list[StoredAIProviderConfig]: ...
    async def lock_updates(self) -> None: ...
    async def append(self, config: StoredAIProviderConfig) -> None: ...


class AIConfigVersionPort(Protocol):
    async def current(self) -> int: ...
    async def increment(self) -> None: ...


class UpdateAIProviderConfig:
    def __init__(self, repository: AIConfigRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self.repository = repository
        self.uow = uow

    async def execute(
        self,
        *,
        acting_role: str,
        actor_id: UUID,
        config_id: UUID,
        config: AIProviderConfig,
        version: int,
        clear_api_key: bool,
        environment: str,
        now: datetime,
    ) -> StoredAIProviderConfig:
        if acting_role != "ADMIN":
            raise PermissionError("Chỉ quản trị viên được đổi cấu hình AI")
        async with self.uow:
            await self.repository.lock_updates()
            previous = await self.repository.active()
            if version != (previous.version if previous else 0):
                raise AIConfigConflictError("Cấu hình vừa được người khác cập nhật")
            if clear_api_key and config.api_key:
                raise ValueError("Không thể vừa xóa vừa thay API key")
            if previous:
                guard_credential_reuse(config, previous.config, clear=clear_api_key)
            key = (
                ""
                if clear_api_key
                else config.api_key or (previous.config.api_key if previous else "")
            )
            effective = replace(config, api_key=key)
            effective.validate(environment)
            # Approved 2026-12-04: unknown models can be saved; accounting marks UNPRICED.
            entry = StoredAIProviderConfig(config_id, effective, version + 1, actor_id, now)
            await self.repository.append(entry)
            await self.uow.commit()
            return entry


class RollbackAIProviderConfig:
    """Append a new config version copying an older version's settings and encrypted key."""

    def __init__(self, repository: AIConfigRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self.repository = repository
        self.uow = uow

    async def execute(
        self,
        *,
        acting_role: str,
        actor_id: UUID,
        config_id: UUID,
        target_version: int,
        expected_version: int,
        environment: str,
        now: datetime,
    ) -> tuple[StoredAIProviderConfig, StoredAIProviderConfig]:
        if acting_role != "ADMIN":
            raise PermissionError("Chỉ quản trị viên được khôi phục cấu hình AI")
        async with self.uow:
            await self.repository.lock_updates()
            current = await self.repository.active()
            if current is None or current.version != expected_version:
                raise AIConfigConflictError("Cấu hình vừa được người khác cập nhật")
            target = await self.repository.get_by_version(target_version)
            if target is None:
                raise AIConfigNotFoundError(f"Không tìm thấy cấu hình phiên bản v{target_version}")
            target.config.validate(environment)
            entry = StoredAIProviderConfig(
                id=config_id,
                config=target.config,
                version=current.version + 1,
                updated_by_user_id=actor_id,
                created_at=now,
            )
            await self.repository.append(entry)
            await self.uow.commit()
            return entry, current

"""Admin inspection acknowledges delivery failures without changing delivery state."""

from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, Field

from src.account.domain.exceptions.admin_users import AdminUserForbiddenError
from src.shared_kernel.application.uow import AsyncUnitOfWork


class AdminOutboxFailureDTO(BaseModel):
    id: UUID
    event_type: str
    retry_count: int
    created_at: datetime
    failure_code: str
    error_type: str | None = None
    correlation_id: str | None = None
    acknowledged: bool


class AdminOutboxFailuresDTO(BaseModel):
    items: list[AdminOutboxFailureDTO]
    total: int
    unread_count: int
    snapshot_at: datetime


class AcknowledgeOutboxRequest(BaseModel):
    event_ids: list[UUID] = Field(min_length=1, max_length=100)


class AdminOutboxPort(Protocol):
    async def failures(self, admin_id: UUID, limit: int, offset: int) -> AdminOutboxFailuresDTO: ...

    async def acknowledge(self, admin_id: UUID, event_ids: list[UUID]) -> None: ...

    async def acknowledge_before(self, admin_id: UUID, before: datetime) -> None: ...


class AdminInspectOutboxUseCase:
    def __init__(self, repo: AdminOutboxPort, uow: AsyncUnitOfWork) -> None:
        self.repo = repo
        self.uow = uow

    @staticmethod
    def _authorize(role: str) -> None:
        if role != "ADMIN":
            raise AdminUserForbiddenError("Chỉ quản trị viên được xem lỗi Outbox.")

    async def list_failures(
        self, *, admin_id: UUID, role: str, limit: int = 20, offset: int = 0
    ) -> AdminOutboxFailuresDTO:
        self._authorize(role)
        return await self.repo.failures(admin_id, limit, offset)

    async def acknowledge(self, *, admin_id: UUID, role: str, event_ids: list[UUID]) -> None:
        self._authorize(role)
        async with self.uow:
            await self.repo.acknowledge(admin_id, event_ids)
            await self.uow.commit()

    async def acknowledge_all(self, *, admin_id: UUID, role: str, before: datetime) -> None:
        self._authorize(role)
        if before.tzinfo is None or before > datetime.now(UTC):
            raise ValueError("Mốc thời gian đã xem không hợp lệ.")
        async with self.uow:
            await self.repo.acknowledge_before(admin_id, before)
            await self.uow.commit()

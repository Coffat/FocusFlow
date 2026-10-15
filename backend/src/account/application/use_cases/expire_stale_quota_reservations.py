from datetime import datetime

from src.account.public_api import QuotaFacadePort
from src.shared_kernel.application.uow import AsyncUnitOfWork


class ExpireStaleQuotaReservationsUseCase:
    def __init__(self, quota: QuotaFacadePort, uow: AsyncUnitOfWork) -> None:
        self._quota = quota
        self._uow = uow

    async def execute(self, *, now: datetime | None = None) -> int:
        async with self._uow:
            expired_count = await self._quota.expire_stale_reservations(now=now)
            await self._uow.commit()
        return expired_count

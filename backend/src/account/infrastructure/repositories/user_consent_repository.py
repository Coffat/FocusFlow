from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid6 import uuid7

from src.account.domain.models.user_consent import (
    ConsentPurpose,
    ConsentSource,
    UserConsentRecord,
)
from src.account.infrastructure.orm.user_consent_orm import UserConsentORM


class SqlAlchemyUserConsentRepository:
    """Append-only SQLAlchemy repository for `user_consents`. Never commits."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: UserConsentORM) -> UserConsentRecord:
        return UserConsentRecord(
            id=row.id,
            user_id=row.user_id,
            purpose=ConsentPurpose(row.purpose),
            granted=bool(row.granted),
            policy_version=row.policy_version,
            source=ConsentSource(row.source),
            ip_hash=row.ip_hash,
            user_agent=row.user_agent,
            created_at=row.created_at,
        )

    async def append_consent(
        self,
        *,
        user_id: UUID,
        purpose: ConsentPurpose | str,
        granted: bool,
        policy_version: str,
        source: ConsentSource | str,
        ip_hash: str | None = None,
        user_agent: str | None = None,
        created_at: datetime | None = None,
    ) -> UserConsentRecord:
        purpose_val = purpose.value if isinstance(purpose, ConsentPurpose) else str(purpose)
        source_val = source.value if isinstance(source, ConsentSource) else str(source)
        row = UserConsentORM(
            id=uuid7(),
            user_id=user_id,
            purpose=purpose_val,
            granted=bool(granted),
            policy_version=policy_version,
            source=source_val,
            ip_hash=ip_hash,
            user_agent=(user_agent[:255] if user_agent else None),
            created_at=created_at or datetime.now(UTC),
        )
        self._session.add(row)
        await self._session.flush()
        return self._to_domain(row)

    async def list_by_user_id(
        self,
        user_id: UUID,
        *,
        limit: int = 100,
    ) -> list[UserConsentRecord]:
        stmt = (
            select(UserConsentORM)
            .where(UserConsentORM.user_id == user_id)
            .order_by(UserConsentORM.created_at.desc(), UserConsentORM.id.desc())
            .limit(max(1, min(limit, 500)))
        )
        rows = list((await self._session.execute(stmt)).scalars().all())
        return [self._to_domain(row) for row in rows]

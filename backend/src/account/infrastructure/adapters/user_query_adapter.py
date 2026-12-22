from collections.abc import Sequence
from dataclasses import replace
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.infrastructure.orm.user_orm import PaymentTransactionORM, UserORM
from src.account.public_api import UserQueryPort, UserSnapshotDTO


class SqlAlchemyUserQueryAdapter(UserQueryPort):
    """Cross-context read-only adapter for UserQueryPort."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_dto(row: UserORM) -> UserSnapshotDTO:
        return UserSnapshotDTO(
            id=row.id,
            email=row.email,
            full_name=row.full_name,
            role=row.role,
            tier=row.tier,
            is_locked=bool(row.is_locked),
            timezone=row.timezone or "Asia/Ho_Chi_Minh",
            learner_memory_enabled=bool(getattr(row, "learner_memory_enabled", True)),
            analytics_consent_enabled=bool(getattr(row, "analytics_consent_enabled", False)),
            processing_restricted=bool(getattr(row, "processing_restricted", False)),
            age_verified_16_plus=bool(getattr(row, "age_verified_16_plus", False)),
            privacy_policy_version=getattr(row, "privacy_policy_version", None),
            deleted_at=getattr(row, "deleted_at", None),
        )

    async def get_user_by_id(self, user_id: UUID) -> UserSnapshotDTO | None:
        row = await self._session.get(UserORM, user_id)
        if row is None:
            return None
        result = self._to_dto(row)
        if row.tier == "PREMIUM":
            snapshot = await self._session.scalar(
                select(PaymentTransactionORM.plan_snapshot)
                .where(
                    PaymentTransactionORM.user_id == user_id,
                    PaymentTransactionORM.status == "PAID",
                )
                .order_by(
                    PaymentTransactionORM.paid_at.desc().nulls_last(),
                    PaymentTransactionORM.id.desc(),
                )
                .limit(1)
            )
            if snapshot:
                result = replace(result, max_active_roadmaps=int(snapshot["max_active_roadmaps"]))
        return result

    async def get_user_by_email(self, email: str) -> UserSnapshotDTO | None:
        stmt = select(UserORM).where(UserORM.email == email.lower().strip())
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return None
        return self._to_dto(row)

    async def get_users_by_ids(self, user_ids: Sequence[UUID]) -> dict[UUID, UserSnapshotDTO]:
        if not user_ids:
            return {}
        unique_ids = list(dict.fromkeys(user_ids))
        stmt = select(UserORM).where(UserORM.id.in_(unique_ids))
        rows = list((await self._session.execute(stmt)).scalars().all())
        return {row.id: self._to_dto(row) for row in rows}


UserQueryAdapter = SqlAlchemyUserQueryAdapter

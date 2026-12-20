from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Integer, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.account.application.use_cases.admin_plans import BillingCatalogDTO, default_catalog
from src.shared_kernel.infrastructure.database.session import Base


class BillingPlanVersionORM(Base):
    __tablename__ = "billing_plan_versions"
    __table_args__ = (CheckConstraint("version > 0", name="chk_billing_plan_version"),)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    catalog: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    updated_by: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SqlAlchemyBillingCatalogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def current(self) -> BillingCatalogDTO:
        row = await self.session.scalar(
            select(BillingPlanVersionORM).order_by(BillingPlanVersionORM.version.desc()).limit(1)
        )
        return BillingCatalogDTO.model_validate(row.catalog) if row else default_catalog()

    async def history(self, limit: int) -> list[BillingCatalogDTO]:
        rows = await self.session.scalars(
            select(BillingPlanVersionORM)
            .order_by(BillingPlanVersionORM.version.desc())
            .limit(limit)
        )
        return [BillingCatalogDTO.model_validate(row.catalog) for row in rows]

    async def lock(self) -> None:
        await self.session.execute(text("SELECT pg_advisory_xact_lock(641087212)"))

    async def append(self, catalog: BillingCatalogDTO) -> None:
        assert catalog.updated_at is not None and catalog.updated_by is not None
        self.session.add(
            BillingPlanVersionORM(
                version=catalog.version,
                catalog=catalog.model_dump(mode="json"),
                updated_by=catalog.updated_by,
                created_at=catalog.updated_at,
            )
        )
        await self.session.flush()

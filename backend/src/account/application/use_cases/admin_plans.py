"""Versioned paid catalog. Existing transactions retain their purchased terms."""

from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.account.application.dtos.billing import BillingPlanDTO
from src.account.application.use_cases.billing import BILLING_PLANS
from src.account.domain.exceptions.admin_users import AdminUserForbiddenError
from src.shared_kernel.application.audit import emit_audit_event
from src.shared_kernel.application.uow import AsyncUnitOfWork


class ManagedBillingPlan(BillingPlanDTO):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    amount_vnd: int = Field(ge=1000, le=1_000_000_000, strict=True)
    duration_days: int = Field(ge=1, le=3650, strict=True)
    ai_monthly_limit: int = Field(ge=1, le=1_000_000, strict=True)
    max_active_roadmaps: int = Field(ge=1, le=10_000, strict=True)
    enabled: bool = True
    features: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_plan(self) -> "ManagedBillingPlan":
        self.name = self.name.strip()
        if not self.name or self.currency != "VND":
            raise ValueError("Tên gói và đơn vị VND phải hợp lệ.")
        expected = "MONTHLY" if self.plan_code == "PREMIUM_MONTHLY" else "YEARLY"
        if self.billing_cycle != expected:
            raise ValueError("Không được thay đổi chu kỳ của mã gói.")
        if any(not item.strip() or len(item) > 200 for item in self.features):
            raise ValueError("Mỗi quyền lợi cần từ 1 đến 200 ký tự.")
        return self


class BillingCatalogDTO(BaseModel):
    version: int = 0
    plans: list[ManagedBillingPlan]
    updated_at: datetime | None = None
    updated_by: UUID | None = None


class UpdateBillingCatalogRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=0)
    plans: list[ManagedBillingPlan] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def validate_catalog(self) -> "UpdateBillingCatalogRequest":
        if {plan.plan_code for plan in self.plans} != {"PREMIUM_MONTHLY", "PREMIUM_YEARLY"}:
            raise ValueError("Phải có đủ hai gói tháng và năm, không trùng mã.")
        return self


class BillingCatalogConflictError(ValueError):
    pass


class BillingCatalogPort(Protocol):
    async def current(self) -> BillingCatalogDTO: ...

    async def history(self, limit: int) -> list[BillingCatalogDTO]: ...

    async def lock(self) -> None: ...

    async def append(self, catalog: BillingCatalogDTO) -> None: ...


def default_catalog() -> BillingCatalogDTO:
    return BillingCatalogDTO(plans=[ManagedBillingPlan(**p.model_dump()) for p in BILLING_PLANS])


class AdminUpdateBillingCatalogUseCase:
    def __init__(self, repo: BillingCatalogPort, uow: AsyncUnitOfWork) -> None:
        self.repo = repo
        self.uow = uow

    async def execute(
        self, *, admin_id: UUID, role: str, request: UpdateBillingCatalogRequest
    ) -> BillingCatalogDTO:
        if role != "ADMIN":
            raise AdminUserForbiddenError("Chỉ quản trị viên được điều chỉnh gói.")
        async with self.uow:
            await self.repo.lock()
            current = await self.repo.current()
            if request.expected_version != current.version:
                raise BillingCatalogConflictError("Gói đã được cập nhật ở phiên khác. Hãy tải lại.")
            catalog = BillingCatalogDTO(
                version=current.version + 1,
                plans=request.plans,
                updated_at=datetime.now(UTC),
                updated_by=admin_id,
            )
            await self.repo.append(catalog)
            await self.uow.commit()
        emit_audit_event(
            "BILLING_CATALOG_UPDATED",
            actor_id=str(admin_id),
            before={"version": current.version},
            after={"version": catalog.version},
        )
        return catalog

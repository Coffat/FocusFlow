from fastapi import APIRouter, Depends, HTTPException, Query

from src.account.application.use_cases.admin_plans import (
    AdminUpdateBillingCatalogUseCase,
    BillingCatalogConflictError,
    BillingCatalogDTO,
    BillingCatalogPort,
    UpdateBillingCatalogRequest,
)
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import (
    get_admin_update_catalog_use_case,
    get_billing_catalog_repository,
    get_current_admin_user,
)

router = APIRouter(prefix="/api/v1/admin/plans", tags=["Admin billing plans"])


@router.get("", response_model=BillingCatalogDTO)
async def get_catalog(
    admin: UserORM = Depends(get_current_admin_user),
    repo: BillingCatalogPort = Depends(get_billing_catalog_repository),
) -> BillingCatalogDTO:
    return await repo.current()


@router.get("/history", response_model=list[BillingCatalogDTO])
async def get_catalog_history(
    limit: int = Query(default=10, ge=1, le=50),
    admin: UserORM = Depends(get_current_admin_user),
    repo: BillingCatalogPort = Depends(get_billing_catalog_repository),
) -> list[BillingCatalogDTO]:
    return await repo.history(limit)


@router.put("", response_model=BillingCatalogDTO)
async def update_catalog(
    request: UpdateBillingCatalogRequest,
    admin: UserORM = Depends(get_current_admin_user),
    use_case: AdminUpdateBillingCatalogUseCase = Depends(get_admin_update_catalog_use_case),
) -> BillingCatalogDTO:
    try:
        return await use_case.execute(admin_id=admin.id, role=admin.role, request=request)
    except BillingCatalogConflictError as exc:
        raise HTTPException(409, str(exc)) from exc

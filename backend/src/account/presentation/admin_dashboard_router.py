"""Admin operations dashboard API Router (UC-28, FR-ADM-003)."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.account.application.dtos.admin_dashboard import AdminOperationsDashboardDTO
from src.account.application.use_cases.admin_dashboard import AdminGetOperationsDashboardUseCase
from src.account.domain.exceptions.admin_users import AdminUserForbiddenError
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import (
    get_admin_operations_dashboard_use_case,
    get_current_admin_user,
)

_PROCESS_STARTED_MONOTONIC = time.monotonic()

router = APIRouter(
    prefix="/api/v1/admin/dashboard",
    tags=["Admin Operations Dashboard (UC-28)"],
)


@router.get(
    "",
    response_model=AdminOperationsDashboardDTO,
    summary="Operations, AI usage and revenue dashboard (UC-28)",
)
async def get_admin_operations_dashboard(
    window_days: int = Query(default=30, ge=1, le=365),
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminGetOperationsDashboardUseCase = Depends(get_admin_operations_dashboard_use_case),
) -> AdminOperationsDashboardDTO:
    try:
        return await use_case.execute(
            acting_user_role=admin_user.role,
            window_days=window_days,
            process_uptime_seconds=int(time.monotonic() - _PROCESS_STARTED_MONOTONIC),
        )
    except AdminUserForbiddenError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message) from exc

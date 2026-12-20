"""Admin operations dashboard API Router (UC-28, FR-ADM-003)."""

from __future__ import annotations

import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.account.application.dtos.admin_dashboard import AdminOperationsDashboardDTO
from src.account.application.use_cases.admin_dashboard import (
    AdminAcknowledgeAIErrorsUseCase,
    AdminGetOperationsDashboardUseCase,
)
from src.account.application.use_cases.admin_outbox import (
    AcknowledgeOutboxRequest,
    AdminInspectOutboxUseCase,
    AdminOutboxFailuresDTO,
)
from src.account.domain.exceptions.admin_users import AdminUserForbiddenError
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import (
    get_admin_acknowledge_ai_errors_use_case,
    get_admin_operations_dashboard_use_case,
    get_admin_outbox_use_case,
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
            acting_admin_id=admin_user.id,
            window_days=window_days,
            process_uptime_seconds=int(time.monotonic() - _PROCESS_STARTED_MONOTONIC),
        )
    except AdminUserForbiddenError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message) from exc


@router.get("/outbox", response_model=AdminOutboxFailuresDTO)
async def list_outbox_failures(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    admin: UserORM = Depends(get_current_admin_user),
    use_case: AdminInspectOutboxUseCase = Depends(get_admin_outbox_use_case),
) -> AdminOutboxFailuresDTO:
    return await use_case.list_failures(
        admin_id=admin.id, role=admin.role, limit=limit, offset=offset
    )


@router.post("/outbox/acknowledge", status_code=204)
async def acknowledge_outbox_failures(
    request: AcknowledgeOutboxRequest,
    admin: UserORM = Depends(get_current_admin_user),
    use_case: AdminInspectOutboxUseCase = Depends(get_admin_outbox_use_case),
) -> None:
    await use_case.acknowledge(admin_id=admin.id, role=admin.role, event_ids=request.event_ids)


@router.post("/outbox/acknowledge-all", status_code=204)
async def acknowledge_all_outbox_failures(
    before: datetime,
    admin: UserORM = Depends(get_current_admin_user),
    use_case: AdminInspectOutboxUseCase = Depends(get_admin_outbox_use_case),
) -> None:
    try:
        await use_case.acknowledge_all(admin_id=admin.id, role=admin.role, before=before)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/ai-errors/acknowledge", status_code=204)
async def acknowledge_ai_errors(
    before: datetime,
    window_days: int = Query(ge=1, le=365),
    admin: UserORM = Depends(get_current_admin_user),
    use_case: AdminAcknowledgeAIErrorsUseCase = Depends(get_admin_acknowledge_ai_errors_use_case),
) -> None:
    try:
        await use_case.execute(
            admin_id=admin.id, role=admin.role, window_days=window_days, before=before
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

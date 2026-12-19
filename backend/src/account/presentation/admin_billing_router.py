"""Admin Billing & Manual Payment Reconciliation API Router (UC-27, ADR-008)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.account.application.dtos.billing import (
    AdminBillingTransactionListDTO,
    AdminGatewayReconcileRequestDTO,
    AdminGatewayReconcileResultDTO,
    AdminReconcileRequestDTO,
    PaymentTransactionDTO,
)
from src.account.application.use_cases.billing_lifecycle import (
    AdminGatewayReconcileUseCase,
    AdminListBillingTransactionsUseCase,
    AdminReconcilePaymentUseCase,
)
from src.account.domain.exceptions.billing import (
    BillingForbiddenError,
    InvalidPaymentStateTransitionError,
    PaymentAmountMismatchError,
    PaymentGatewayError,
    PaymentTransactionNotFoundError,
)
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import (
    get_admin_gateway_reconcile_use_case,
    get_admin_list_billing_transactions_use_case,
    get_admin_reconcile_payment_use_case,
    get_current_admin_user,
)

router = APIRouter(
    prefix="/api/v1/admin/billing",
    tags=["Admin Billing & Reconciliation (UC-27)"],
)


@router.get(
    "/transactions",
    response_model=AdminBillingTransactionListDTO,
    status_code=status.HTTP_200_OK,
    summary="List payment transactions and revenue KPIs for Admin Portal (UC-27)",
)
async def list_admin_billing_transactions(
    status_filter: str | None = Query(default=None, alias="status"),
    payment_method: str | None = Query(default=None),
    search: str | None = Query(default=None),
    created_from: datetime | None = Query(default=None),
    created_to: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminListBillingTransactionsUseCase = Depends(
        get_admin_list_billing_transactions_use_case
    ),
) -> AdminBillingTransactionListDTO:
    try:
        return await use_case.execute(
            acting_user_role=admin_user.role,
            status=status_filter,
            payment_method=payment_method,
            search=search,
            created_from=created_from,
            created_to=created_to,
            limit=limit,
            offset=offset,
        )
    except BillingForbiddenError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.message,
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/transactions/{transaction_id}/reconcile",
    response_model=PaymentTransactionDTO,
    status_code=status.HTTP_200_OK,
    summary="Manually reconcile a PENDING, EXPIRED, FAILED, or CANCELLED transaction to PAID (UC-27)",
)
async def reconcile_admin_billing_transaction(
    transaction_id: UUID,
    request: AdminReconcileRequestDTO,
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminReconcilePaymentUseCase = Depends(get_admin_reconcile_payment_use_case),
) -> PaymentTransactionDTO:
    try:
        return await use_case.execute(
            acting_admin_id=admin_user.id,
            acting_user_role=admin_user.role,
            transaction_id=transaction_id,
            request=request,
        )
    except BillingForbiddenError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.message,
        ) from exc
    except PaymentTransactionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.message,
        ) from exc
    except InvalidPaymentStateTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=exc.message,
        ) from exc


@router.post(
    "/transactions/{transaction_id}/reconcile-gateway",
    response_model=AdminGatewayReconcileResultDTO,
    status_code=status.HTTP_200_OK,
    summary="Reconcile a transaction by querying the Payment Gateway (UC-27)",
)
async def reconcile_admin_billing_transaction_via_gateway(
    transaction_id: UUID,
    request: AdminGatewayReconcileRequestDTO,
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminGatewayReconcileUseCase = Depends(get_admin_gateway_reconcile_use_case),
) -> AdminGatewayReconcileResultDTO:
    try:
        return await use_case.execute(
            acting_admin_id=admin_user.id,
            acting_user_role=admin_user.role,
            transaction_id=transaction_id,
            request=request,
        )
    except BillingForbiddenError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message) from exc
    except PaymentTransactionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.message) from exc
    except InvalidPaymentStateTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=exc.message) from exc
    except PaymentAmountMismatchError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=exc.message) from exc
    except PaymentGatewayError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=exc.message) from exc

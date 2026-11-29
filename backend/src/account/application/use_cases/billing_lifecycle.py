"""Subscription lifecycle background use cases (UC-ACC-08/09/10) and Admin reconciliation (UC-27)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import structlog

from src.account.application.dtos.billing import (
    AdminBillingSummaryDTO,
    AdminBillingTransactionDTO,
    AdminBillingTransactionListDTO,
    AdminReconcileRequestDTO,
    PaymentTransactionDTO,
)
from src.account.application.ports.payment_ports import (
    AdminPaymentTransactionRowDTO,
    PaymentTransactionRepositoryPort,
)
from src.account.application.ports.user_repository_port import UserRepositoryPort
from src.account.application.use_cases.billing import (
    FREE_MAX_ACTIVE_ROADMAPS,
    FREE_MONTHLY_AI_QUOTA,
    PREMIUM_MONTHLY_AI_QUOTA,
    infer_plan_code,
    to_transaction_dto,
)
from src.account.domain.exceptions.billing import (
    BillingForbiddenError,
    InvalidPaymentStateTransitionError,
    PaymentTransactionNotFoundError,
)
from src.account.domain.services.payment_policy import (
    compute_extended_premium_expiry,
    validate_settlement_transition,
)
from src.account.public_api import UserDowngradedToFreeEvent, UserUpgradedToPremiumEvent
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork

_logger = structlog.get_logger(__name__)


def _to_admin_transaction_dto(row: AdminPaymentTransactionRowDTO) -> AdminBillingTransactionDTO:
    base = to_transaction_dto(row.transaction)
    rec = row.transaction
    return AdminBillingTransactionDTO(
        **base.model_dump(),
        user_id=rec.user_id,
        user_email=row.user_email,
        user_full_name=row.user_full_name,
        provider_order_id=rec.provider_order_id,
        bank_ref_code=rec.bank_ref_code,
        reconciliation_reason=rec.reconciliation_reason,
        reconciled_by_admin_id=rec.reconciled_by_admin_id,
        reconciled_at=rec.reconciled_at,
    )


def _require_admin_role(acting_user_role: str) -> None:
    if (acting_user_role or "").strip().upper() != "ADMIN":
        raise BillingForbiddenError(
            "Chỉ quản trị viên (ADMIN) mới có quyền thực hiện thao tác đối soát thanh toán."
        )


class ExpirePendingPaymentsUseCase:
    """Sweep overdue PENDING payment transactions -> EXPIRED using SKIP LOCKED (UC-ACC-08)."""

    def __init__(
        self,
        *,
        payment_repo: PaymentTransactionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._payment_repo = payment_repo
        self._uow = uow

    async def execute(self, *, now: datetime | None = None, limit: int = 200) -> int:
        effective_now = now or datetime.now(UTC)
        async with self._uow:
            expired = await self._payment_repo.expire_overdue_pending_batch(
                now=effective_now,
                limit=limit,
            )
            await self._uow.commit()
        return len(expired)


class ResetMonthlyAIQuotaUseCase:
    """Reset monthly AI quota used_calls=0 at month start without rollover (UC-ACC-09, BR-QUOTA-04)."""

    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._user_repo = user_repo
        self._uow = uow

    async def execute(self, *, now: datetime | None = None, limit: int = 500) -> int:
        effective_now = now or datetime.now(UTC)
        month_start = effective_now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        next_cycle_end = (month_start + timedelta(days=32)).replace(day=1)

        async with self._uow:
            reset_count = await self._user_repo.reset_monthly_quotas_batch(
                now=effective_now,
                reset_before=month_start,
                next_cycle_end=next_cycle_end,
                limit=limit,
            )
            await self._uow.commit()
        return reset_count


class DowngradeExpiredPremiumUsersUseCase:
    """Downgrade expired PREMIUM users -> FREE and emit UserDowngradedToFreeEvent (UC-ACC-10)."""

    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._user_repo = user_repo
        self._outbox_repo = outbox_repo
        self._uow = uow

    async def execute(self, *, now: datetime | None = None, limit: int = 100) -> int:
        effective_now = now or datetime.now(UTC)
        async with self._uow:
            expired_users = await self._user_repo.find_expired_premium_users_for_update(
                now=effective_now,
                limit=limit,
            )
            events: list[UserDowngradedToFreeEvent] = []
            for user in expired_users:
                await self._user_repo.downgrade_user_to_free(
                    user.id,
                    free_monthly_limit=FREE_MONTHLY_AI_QUOTA,
                )
                expired_at = getattr(user, "premium_expires_at", None) or effective_now
                events.append(
                    UserDowngradedToFreeEvent(
                        aggregate_type="User",
                        aggregate_id=user.id,
                        user_id=user.id,
                        expired_at=expired_at,
                        max_active_roadmaps=FREE_MAX_ACTIVE_ROADMAPS,
                    )
                )
            if events:
                await self._outbox_repo.add_events(events)
            await self._uow.commit()
        return len(expired_users)


class AdminListBillingTransactionsUseCase:
    """List billing transactions and aggregate revenue KPIs for Admin Portal (UC-27)."""

    def __init__(self, *, payment_repo: PaymentTransactionRepositoryPort) -> None:
        self._payment_repo = payment_repo

    async def execute(
        self,
        *,
        acting_user_role: str,
        status: str | None = None,
        payment_method: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AdminBillingTransactionListDTO:
        _require_admin_role(acting_user_role)
        rows, total = await self._payment_repo.list_all_for_admin(
            status=status,
            payment_method=payment_method,
            search=search,
            limit=limit,
            offset=offset,
        )
        summary_rec = await self._payment_repo.get_admin_billing_summary()
        return AdminBillingTransactionListDTO(
            items=[_to_admin_transaction_dto(row) for row in rows],
            total=total,
            summary=AdminBillingSummaryDTO(
                total_paid_vnd=summary_rec.total_paid_vnd,
                paid_count=summary_rec.paid_count,
                pending_count=summary_rec.pending_count,
                expired_count=summary_rec.expired_count,
                failed_count=summary_rec.failed_count,
                cancelled_count=summary_rec.cancelled_count,
                late_reconciled_count=summary_rec.late_reconciled_count,
                manual_reconciled_count=summary_rec.manual_reconciled_count,
            ),
        )


class AdminReconcilePaymentUseCase:
    """Manually reconcile PENDING or EXPIRED payment transactions -> PAID with audit trail (UC-27)."""

    def __init__(
        self,
        *,
        payment_repo: PaymentTransactionRepositoryPort,
        user_repo: UserRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._payment_repo = payment_repo
        self._user_repo = user_repo
        self._outbox_repo = outbox_repo
        self._uow = uow

    async def execute(
        self,
        *,
        acting_admin_id: UUID,
        acting_user_role: str,
        transaction_id: UUID,
        request: AdminReconcileRequestDTO,
        now: datetime | None = None,
    ) -> PaymentTransactionDTO:
        _require_admin_role(acting_user_role)
        effective_now = now or datetime.now(UTC)
        bank_ref_code = request.bank_ref_code.strip()
        reason = request.reason.strip()

        async with self._uow:
            record = await self._payment_repo.find_by_id_for_update(transaction_id)
            if record is None:
                raise PaymentTransactionNotFoundError("Không tìm thấy giao dịch thanh toán.")

            is_already_paid, _ = validate_settlement_transition(
                record.status,
                allow_late_expired=True,
                manual_reconcile=True,
            )
            if is_already_paid:
                raise InvalidPaymentStateTransitionError(
                    "Giao dịch đã ở trạng thái PAID, không thể đối soát thủ công lại."
                )

            updated = await self._payment_repo.mark_paid(
                record.id,
                paid_at=effective_now,
                webhook_signature_verified=record.webhook_signature_verified,
                allow_expired=True,
                late_payment_reconciled=False,
                manual_reconciled=True,
                bank_ref_code=bank_ref_code,
                reconciliation_reason=reason,
                reconciled_by_admin_id=acting_admin_id,
                reconciled_at=effective_now,
            )
            if updated is None:
                raise InvalidPaymentStateTransitionError(
                    "Không thể đối soát giao dịch ở trạng thái hiện tại."
                )

            user = await self._user_repo.find_by_id_for_update(updated.user_id)
            current_expires_at = (
                getattr(user, "premium_expires_at", None) if user is not None else None
            )
            plan_code = updated.plan_code or infer_plan_code(
                updated.transaction_ref, updated.amount_vnd
            )
            new_expires_at = compute_extended_premium_expiry(
                current_expires_at,
                plan_code,
                effective_now,
            )
            await self._user_repo.upgrade_user_to_premium(
                updated.user_id,
                premium_monthly_limit=PREMIUM_MONTHLY_AI_QUOTA,
                premium_expires_at=new_expires_at,
            )

            event = UserUpgradedToPremiumEvent(
                aggregate_type="User",
                aggregate_id=updated.user_id,
                user_id=updated.user_id,
                plan_tier="PREMIUM",
                plan_code=plan_code,
                premium_expires_at=new_expires_at,
                transaction_id=updated.id,
            )
            await self._outbox_repo.add_events([event])
            await self._uow.commit()

        _logger.info(
            "admin_payment_reconciled",
            transaction_id=str(updated.id),
            transaction_ref=updated.transaction_ref,
            target_user_id=str(updated.user_id),
            admin_id=str(acting_admin_id),
            bank_ref_code=bank_ref_code,
            previous_status=record.status,
            amount_vnd=updated.amount_vnd,
        )
        return to_transaction_dto(updated)

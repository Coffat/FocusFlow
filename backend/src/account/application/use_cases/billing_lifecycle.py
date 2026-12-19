"""Subscription lifecycle background use cases (UC-ACC-08/09/10) and Admin reconciliation (UC-27)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

import structlog

from src.account.application.dtos.billing import (
    AdminBillingSummaryDTO,
    AdminBillingTransactionDTO,
    AdminBillingTransactionListDTO,
    AdminGatewayReconcileRequestDTO,
    AdminGatewayReconcileResultDTO,
    AdminReconcileRequestDTO,
    PaymentTransactionDTO,
)
from src.account.application.ports.payment_ports import (
    AdminPaymentTransactionRowDTO,
    PaymentGatewayRegistryPort,
    PaymentTransactionRepositoryPort,
)
from src.account.application.ports.user_repository_port import UserRepositoryPort
from src.account.application.use_cases.billing import (
    FREE_MAX_ACTIVE_ROADMAPS,
    FREE_MONTHLY_AI_QUOTA,
    PREMIUM_MONTHLY_AI_QUOTA,
    build_payment_failed_event,
    infer_plan_code,
    to_transaction_dto,
)
from src.account.domain.exceptions.billing import (
    BillingForbiddenError,
    InvalidPaymentStateTransitionError,
    PaymentAmountMismatchError,
    PaymentGatewayError,
    PaymentTransactionNotFoundError,
)
from src.account.domain.services.payment_policy import (
    compute_extended_premium_expiry,
    validate_settlement_transition,
)
from src.account.public_api import UserDowngradedToFreeEvent, UserUpgradedToPremiumEvent
from src.shared_kernel.application.audit import emit_audit_event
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
            "Chỉ quản trị viên mới có quyền thực hiện thao tác đối soát thanh toán."
        )


class ExpirePendingPaymentsUseCase:
    """Sweep overdue PENDING payment transactions -> EXPIRED using SKIP LOCKED (UC-ACC-08)."""

    def __init__(
        self,
        *,
        payment_repo: PaymentTransactionRepositoryPort,
        uow: AsyncUnitOfWork,
        outbox_repo: OutboxRepositoryPort | None = None,
    ) -> None:
        self._payment_repo = payment_repo
        self._uow = uow
        self._outbox_repo = outbox_repo

    async def execute(self, *, now: datetime | None = None, limit: int = 200) -> int:
        effective_now = now or datetime.now(UTC)
        async with self._uow:
            expired = await self._payment_repo.expire_overdue_pending_batch(
                now=effective_now,
                limit=limit,
            )
            if expired and self._outbox_repo is not None:
                await self._outbox_repo.add_events(
                    [
                        build_payment_failed_event(
                            rec,
                            status="EXPIRED",
                            failure_reason="Giao dịch đã hết hạn thanh toán sau 15 phút.",
                        )
                        for rec in expired
                    ]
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

    def __init__(
        self,
        *,
        payment_repo: PaymentTransactionRepositoryPort,
        supported_methods: tuple[str, ...] | list[str] | None = None,
    ) -> None:
        self._payment_repo = payment_repo
        self._supported_methods: tuple[str, ...] = (
            tuple(supported_methods) if supported_methods is not None else ("VIETQR",)
        )

    async def execute(
        self,
        *,
        acting_user_role: str,
        status: str | None = None,
        payment_method: str | None = None,
        search: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AdminBillingTransactionListDTO:
        _require_admin_role(acting_user_role)
        if created_from and created_to and created_from >= created_to:
            raise ValueError("Thời điểm bắt đầu phải nhỏ hơn thời điểm kết thúc.")
        rows, total = await self._payment_repo.list_all_for_admin(
            status=status,
            payment_method=payment_method,
            search=search,
            created_from=created_from,
            created_to=created_to,
            limit=limit,
            offset=offset,
        )
        summary_rec = await self._payment_repo.get_admin_billing_summary(
            status=status,
            payment_method=payment_method,
            search=search,
            created_from=created_from,
            created_to=created_to,
        )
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
            supported_methods=list(self._supported_methods),
        )


class AdminReconcilePaymentUseCase:
    """Manually reconcile PENDING/EXPIRED/CANCELLED/FAILED payment transactions -> PAID with audit trail (UC-27)."""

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
                allow_terminal_recovery=True,
            )
            if is_already_paid:
                raise InvalidPaymentStateTransitionError(
                    "Giao dịch đã hoàn tất thanh toán, không thể đối soát thủ công lại."
                )

            updated = await self._payment_repo.mark_paid(
                record.id,
                paid_at=effective_now,
                webhook_signature_verified=record.webhook_signature_verified,
                allow_expired=True,
                allow_terminal_recovery=True,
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
                duration_days=int(updated.plan_snapshot["duration_days"])
                if updated.plan_snapshot
                else None,
            )
            await self._user_repo.upgrade_user_to_premium(
                updated.user_id,
                premium_monthly_limit=int(updated.plan_snapshot["ai_monthly_limit"])
                if updated.plan_snapshot
                else PREMIUM_MONTHLY_AI_QUOTA,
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

        emit_audit_event(
            "admin.payment.reconciled",
            actor_id=str(acting_admin_id),
            target_id=str(updated.user_id),
            before={"status": record.status},
            after={"status": updated.status},
            reason=request.reason,
            transaction_id=str(updated.id),
            transaction_ref=updated.transaction_ref,
            bank_ref_code=bank_ref_code,
            amount_vnd=updated.amount_vnd,
        )
        return to_transaction_dto(updated)


class AdminGatewayReconcileUseCase:
    """Query the Payment Gateway for an order and sync our transaction (UC-27, FR-ADM-002).

    PAID -> settle through the manual-reconcile path (idempotent, upgrades the user);
    FAILED/CANCELLED/EXPIRED -> sync the terminal status; PENDING/UNSUPPORTED -> no change.
    The network call happens outside any DB transaction.
    """

    def __init__(
        self,
        *,
        payment_repo: PaymentTransactionRepositoryPort,
        gateway_registry: PaymentGatewayRegistryPort,
        settle_use_case: AdminReconcilePaymentUseCase,
        uow: AsyncUnitOfWork,
        outbox_repo: OutboxRepositoryPort | None = None,
    ) -> None:
        self._payment_repo = payment_repo
        self._gateway_registry = gateway_registry
        self._settle = settle_use_case
        self._uow = uow
        self._outbox_repo = outbox_repo

    async def execute(
        self,
        *,
        acting_admin_id: UUID,
        acting_user_role: str,
        transaction_id: UUID,
        request: AdminGatewayReconcileRequestDTO,
        now: datetime | None = None,
    ) -> AdminGatewayReconcileResultDTO:
        _require_admin_role(acting_user_role)
        effective_now = now or datetime.now(UTC)

        record = await self._payment_repo.find_by_id(transaction_id)
        if record is None:
            raise PaymentTransactionNotFoundError("Không tìm thấy giao dịch thanh toán.")
        if record.status == "PAID":
            raise InvalidPaymentStateTransitionError(
                "Giao dịch đã hoàn tất thanh toán, không cần đối soát."
            )

        gateway = self._gateway_registry.get_gateway_by_provider(record.gateway_provider)
        if gateway is None:
            raise PaymentGatewayError("Không tìm thấy cổng thanh toán tương ứng cho giao dịch này.")
        gw = await gateway.query_payment_status(
            transaction_ref=record.transaction_ref,
            provider_order_id=record.provider_order_id,
        )

        if gw.status == "PAID":
            if gw.amount_vnd is not None and gw.amount_vnd != record.amount_vnd:
                raise PaymentAmountMismatchError(
                    "Số tiền cổng thanh toán xác nhận không khớp với giao dịch."
                )
            settled = await self._settle.execute(
                acting_admin_id=acting_admin_id,
                acting_user_role=acting_user_role,
                transaction_id=transaction_id,
                request=AdminReconcileRequestDTO(
                    bank_ref_code=(gw.bank_ref_code or f"GW-{record.transaction_ref}")[:100],
                    reason=request.reason,
                ),
                now=effective_now,
            )
            return AdminGatewayReconcileResultDTO(
                outcome="SETTLED",
                gateway_status=gw.status,
                message=gw.message,
                transaction=settled,
            )

        if gw.status in ("FAILED", "CANCELLED", "EXPIRED"):
            updated = None
            async with self._uow:
                locked = await self._payment_repo.find_by_id_for_update(transaction_id)
                if locked is not None and locked.status == "PENDING":
                    failed_status: Literal["FAILED", "CANCELLED", "EXPIRED"]
                    failure_reason: str | None
                    if gw.status == "FAILED":
                        updated = await self._payment_repo.mark_failed(
                            locked.id, failure_reason=gw.message, now=effective_now
                        )
                        failed_status = "FAILED"
                        failure_reason = gw.message
                    elif gw.status == "CANCELLED":
                        updated = await self._payment_repo.mark_cancelled(
                            locked.id, reason=request.reason, now=effective_now
                        )
                        failed_status = "CANCELLED"
                        failure_reason = request.reason
                    else:
                        updated = await self._payment_repo.mark_expired(
                            locked.id, now=effective_now
                        )
                        failed_status = "EXPIRED"
                        failure_reason = gw.message or "Giao dịch đã hết hạn thanh toán."
                    if updated is not None and self._outbox_repo is not None:
                        await self._outbox_repo.add_events(
                            [
                                build_payment_failed_event(
                                    updated,
                                    status=failed_status,
                                    failure_reason=failure_reason,
                                )
                            ]
                        )
                    await self._uow.commit()
            if updated is not None:
                emit_audit_event(
                    "admin.payment.gateway_synced",
                    actor_id=str(acting_admin_id),
                    target_id=str(updated.user_id),
                    before={"status": record.status},
                    after={"status": updated.status},
                    reason=request.reason,
                    transaction_id=str(updated.id),
                    gateway_provider=record.gateway_provider,
                )
                return AdminGatewayReconcileResultDTO(
                    outcome="SYNCED",
                    gateway_status=gw.status,
                    message=gw.message,
                    transaction=to_transaction_dto(updated),
                )

        outcome = "UNSUPPORTED" if gw.status == "UNSUPPORTED" else "UNCHANGED"
        emit_audit_event(
            "admin.payment.gateway_checked",
            actor_id=str(acting_admin_id),
            target_id=str(record.user_id),
            before={"status": record.status},
            after={"status": record.status},
            reason=request.reason,
            transaction_id=str(record.id),
            gateway_status=gw.status,
        )
        return AdminGatewayReconcileResultDTO(
            outcome=outcome,  # type: ignore[arg-type]
            gateway_status=gw.status,
            message=gw.message,
            transaction=to_transaction_dto(record),
        )

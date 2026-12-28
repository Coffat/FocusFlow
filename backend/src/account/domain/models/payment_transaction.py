"""PaymentTransaction aggregate: the billing state machine (UC-04/05/27, BR-PAY-02..05).

Pure Python: no I/O and no clock. Callers inject timestamps and persist through the repository port.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from src.account.domain.exceptions.billing import InvalidPaymentStateTransitionError
from src.account.domain.services.payment_policy import (
    validate_payment_amount,
    validate_settlement_transition,
)

PENDING_CHECKOUT_TTL = timedelta(minutes=15)
_MAX_FAILURE_REASON_LENGTH = 255


@dataclass(slots=True)
class PaymentTransaction:
    """One Premium order. Status changes only through the methods below."""

    id: UUID
    user_id: UUID
    transaction_ref: str
    gateway_provider: str
    amount_vnd: int
    currency: str
    status: str
    qr_code_url: str | None
    webhook_signature_verified: bool
    paid_at: datetime | None
    created_at: datetime
    updated_at: datetime
    plan_snapshot: dict[str, Any] | None = None
    payment_method: str = "VIETQR"
    plan_code: str = "PREMIUM_MONTHLY"
    expires_at: datetime | None = None
    checkout_url: str | None = None
    qr_code_data: str | None = None
    provider_order_id: str | None = None
    provider_txn_id: str | None = None
    payment_instructions: dict[str, Any] | None = None
    failure_reason: str | None = None
    late_payment_reconciled: bool = False
    manual_reconciled: bool = False
    bank_ref_code: str | None = None
    reconciliation_reason: str | None = None
    reconciled_by_admin_id: UUID | None = None
    reconciled_at: datetime | None = None

    @property
    def effective_expires_at(self) -> datetime:
        return self.expires_at or (self.created_at + PENDING_CHECKOUT_TTL)

    @property
    def is_pending(self) -> bool:
        return self.status == "PENDING"

    @property
    def is_paid(self) -> bool:
        return self.status == "PAID"

    def is_overdue(self, now: datetime) -> bool:
        return self.is_pending and self.effective_expires_at <= now

    def ensure_amount(self, amount_vnd: int, currency: str) -> None:
        validate_payment_amount(self.amount_vnd, amount_vnd, currency)

    def settle_from_gateway(
        self,
        *,
        paid_at: datetime,
        webhook_signature_verified: bool,
        provider_txn_id: str | None = None,
    ) -> bool:
        """Move to PAID on a verified gateway event. Returns False when it was already PAID.

        Money that arrives after the order was closed is still honoured and flagged as late.
        """
        already_paid, late = validate_settlement_transition(
            self.status, allow_late_expired=True, allow_terminal_recovery=True
        )
        if already_paid:
            return False
        self._mark_paid(paid_at)
        self.webhook_signature_verified = webhook_signature_verified
        self.late_payment_reconciled = late
        self.manual_reconciled = False
        if provider_txn_id:
            self.provider_txn_id = provider_txn_id
        return True

    def reconcile_manually(
        self,
        *,
        admin_id: UUID,
        bank_ref_code: str,
        reason: str,
        now: datetime,
    ) -> None:
        """Move to PAID on an admin's decision, keeping who, why and which bank reference."""
        already_paid, _ = validate_settlement_transition(
            self.status, manual_reconcile=True, allow_terminal_recovery=True
        )
        if already_paid:
            raise InvalidPaymentStateTransitionError(
                "Giao dịch đã hoàn tất thanh toán, không thể đối soát thủ công lại."
            )
        self._mark_paid(now)
        self.late_payment_reconciled = False
        self.manual_reconciled = True
        self.bank_ref_code = bank_ref_code
        self.reconciliation_reason = reason
        self.reconciled_by_admin_id = admin_id
        self.reconciled_at = now

    def cancel(self, *, reason: str | None, now: datetime) -> None:
        self._close("CANCELLED", reason=reason, now=now)

    def fail(
        self, *, reason: str | None, now: datetime, provider_txn_id: str | None = None
    ) -> None:
        self._close("FAILED", reason=reason, now=now)
        if provider_txn_id:
            self.provider_txn_id = provider_txn_id

    def expire(self, *, now: datetime) -> None:
        self._close("EXPIRED", reason=None, now=now)

    def _mark_paid(self, paid_at: datetime) -> None:
        self.status = "PAID"
        self.paid_at = paid_at
        self.updated_at = paid_at

    def _close(self, status: str, *, reason: str | None, now: datetime) -> None:
        if not self.is_pending:
            raise InvalidPaymentStateTransitionError(
                f"Không thể chuyển giao dịch từ trạng thái '{self.status}' sang '{status}'."
            )
        self.status = status
        if reason:
            self.failure_reason = reason[:_MAX_FAILURE_REASON_LENGTH]
        self.updated_at = now

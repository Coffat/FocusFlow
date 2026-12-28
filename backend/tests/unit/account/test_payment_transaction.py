"""State machine of the PaymentTransaction aggregate."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from src.account.domain.exceptions.billing import InvalidPaymentStateTransitionError
from src.account.domain.models.payment_transaction import PaymentTransaction

NOW = datetime(2026, 12, 26, 9, 0, tzinfo=UTC)


def _txn(status: str = "PENDING") -> PaymentTransaction:
    return PaymentTransaction(
        id=uuid4(),
        user_id=uuid4(),
        transaction_ref="FF-PM-1",
        gateway_provider="PAYOS",
        amount_vnd=99_000,
        currency="VND",
        status=status,
        qr_code_url=None,
        webhook_signature_verified=False,
        paid_at=NOW if status == "PAID" else None,
        created_at=NOW,
        updated_at=NOW,
    )


@pytest.mark.parametrize(
    ("status", "late"),
    [("PENDING", False), ("EXPIRED", True), ("CANCELLED", True), ("FAILED", True)],
)
def test_gateway_settlement_flags_late_money(status: str, late: bool) -> None:
    txn = _txn(status)
    assert txn.settle_from_gateway(paid_at=NOW, webhook_signature_verified=True) is True
    assert (txn.status, txn.paid_at, txn.late_payment_reconciled) == ("PAID", NOW, late)


def test_repeated_settlement_changes_nothing() -> None:
    txn = _txn("PAID")
    later = NOW + timedelta(hours=1)
    assert txn.settle_from_gateway(paid_at=later, webhook_signature_verified=True) is False
    assert txn.paid_at == NOW


def test_manual_reconcile_keeps_the_audit_trail_and_rejects_paid() -> None:
    txn, admin = _txn("EXPIRED"), uuid4()
    txn.reconcile_manually(admin_id=admin, bank_ref_code="FT1", reason="sao kê", now=NOW)
    assert txn.status == "PAID"
    assert (txn.reconciled_by_admin_id, txn.bank_ref_code) == (admin, "FT1")
    assert txn.late_payment_reconciled is False
    with pytest.raises(InvalidPaymentStateTransitionError):
        txn.reconcile_manually(admin_id=admin, bank_ref_code="FT2", reason="lặp", now=NOW)


@pytest.mark.parametrize("status", ["PAID", "FAILED", "CANCELLED", "EXPIRED"])
def test_only_pending_orders_can_be_closed(status: str) -> None:
    for close in (
        lambda t: t.cancel(reason=None, now=NOW),
        lambda t: t.fail(reason=None, now=NOW),
        lambda t: t.expire(now=NOW),
    ):
        txn = _txn(status)
        with pytest.raises(InvalidPaymentStateTransitionError):
            close(txn)
        assert txn.status == status


def test_overdue_after_fifteen_minutes_and_long_reasons_are_cut() -> None:
    txn = _txn()
    assert not txn.is_overdue(NOW + timedelta(minutes=14))
    assert txn.is_overdue(NOW + timedelta(minutes=15))
    txn.fail(reason="x" * 400, now=NOW)
    assert txn.failure_reason == "x" * 255

"""Pure Python domain policy for FocusFlow subscription billing (UC-04/05/27, BR-PAY-03/05).

Zero I/O, zero datetime.now() — all timestamps must be injected by callers.
"""

from datetime import datetime, timedelta

from src.account.domain.exceptions.billing import (
    InvalidPaymentPlanError,
    InvalidPaymentStateTransitionError,
    PaymentAmountMismatchError,
)

PLAN_DURATION_DAYS: dict[str, int] = {
    "PREMIUM_MONTHLY": 30,
    "PREMIUM_YEARLY": 365,
}

PLAN_PRICING_VND: dict[str, int] = {
    "PREMIUM_MONTHLY": 99_000,
    "PREMIUM_YEARLY": 990_000,
}


def compute_extended_premium_expiry(
    current_expires_at: datetime | None,
    plan_code: str,
    now: datetime,
    *,
    duration_days: int | None = None,
) -> datetime:
    """Compute cumulative Premium expiration date (BR-PAY-03).

    Rule: `MAX(current_expires_at, now) + timedelta(days=duration_days)`.
    """
    duration_days = (
        duration_days if duration_days is not None else PLAN_DURATION_DAYS.get(plan_code)
    )
    if duration_days is None or duration_days < 1:
        raise InvalidPaymentPlanError(f"Gói đăng ký không hợp lệ: {plan_code}")

    base = (
        current_expires_at if current_expires_at is not None and current_expires_at > now else now
    )
    return base + timedelta(days=duration_days)


def validate_settlement_transition(
    current_status: str,
    *,
    allow_late_expired: bool = True,
    manual_reconcile: bool = False,
    allow_terminal_recovery: bool = False,
) -> tuple[bool, bool]:
    """Validate whether a transaction can transition to PAID.

    Returns:
        `(is_already_paid, is_late_reconciled)`

    Raises:
        `InvalidPaymentStateTransitionError` if the current status cannot settle.
    """
    normalized = (current_status or "").strip().upper()
    if normalized == "PAID":
        return (True, False)
    if normalized == "PENDING":
        return (False, False)
    if normalized == "EXPIRED":
        if manual_reconcile:
            return (False, False)
        if allow_late_expired:
            return (False, True)
        raise InvalidPaymentStateTransitionError(
            "Giao dịch đã hết hạn và không được phép ghi nhận thanh toán trễ."
        )
    if normalized in ("CANCELLED", "FAILED") and allow_terminal_recovery:
        if manual_reconcile:
            return (False, False)
        return (False, True)
    raise InvalidPaymentStateTransitionError(
        f"Không thể hoàn tất giao dịch ở trạng thái '{current_status}'."
    )


def validate_payment_amount(
    expected_vnd: int,
    actual_vnd: int,
    currency: str = "VND",
) -> None:
    """Verify exact VND payment amount and currency match."""
    if expected_vnd <= 0 or actual_vnd <= 0:
        raise PaymentAmountMismatchError("Số tiền thanh toán phải lớn hơn 0 VND.")

    normalized_currency = (currency or "").strip().upper()
    if normalized_currency != "VND":
        raise PaymentAmountMismatchError(
            f"Đơn vị tiền tệ '{currency}' không hợp lệ; hệ thống chỉ chấp nhận VND."
        )

    if actual_vnd != expected_vnd:
        raise PaymentAmountMismatchError(
            f"Số tiền nhận được ({actual_vnd} VND) không khớp số tiền đơn hàng ({expected_vnd} VND)."
        )

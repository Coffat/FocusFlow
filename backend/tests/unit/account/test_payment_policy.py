"""Unit tests for pure payment domain policy, billing capabilities, and secret redaction."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from src.account.domain.exceptions.billing import (
    InvalidPaymentPlanError,
    InvalidPaymentStateTransitionError,
    PaymentAmountMismatchError,
)
from src.account.domain.services.payment_policy import (
    PLAN_DURATION_DAYS,
    compute_extended_premium_expiry,
    validate_payment_amount,
    validate_settlement_transition,
)
from src.shared_kernel.config import Settings, resolve_billing_capabilities
from src.shared_kernel.logging import redact_pii_processor

_SAFE_JWT = "unit_test_jwt_secret_key_64_chars_long_1234567890abcdef1234567890"


def test_compute_extended_premium_expiry_cumulative_and_fresh() -> None:
    now = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)

    # Fresh FREE user (None) -> now + 30d / 365d
    assert compute_extended_premium_expiry(None, "PREMIUM_MONTHLY", now) == now + timedelta(
        days=PLAN_DURATION_DAYS["PREMIUM_MONTHLY"]
    )
    assert compute_extended_premium_expiry(None, "PREMIUM_YEARLY", now) == now + timedelta(
        days=PLAN_DURATION_DAYS["PREMIUM_YEARLY"]
    )

    # Expired in the past -> extends from now, not from past date
    past = now - timedelta(days=10)
    assert compute_extended_premium_expiry(past, "PREMIUM_MONTHLY", now) == now + timedelta(days=30)

    # Active Premium in the future -> stacks cumulatively (BR-PAY-03)
    future = now + timedelta(days=12)
    assert compute_extended_premium_expiry(future, "PREMIUM_MONTHLY", now) == future + timedelta(
        days=30
    )
    assert compute_extended_premium_expiry(future, "PREMIUM_YEARLY", now) == future + timedelta(
        days=365
    )

    with pytest.raises(InvalidPaymentPlanError):
        compute_extended_premium_expiry(None, "UNKNOWN_PLAN", now)


def test_validate_settlement_transition_matrix() -> None:
    assert validate_settlement_transition("PENDING") == (False, False)
    assert validate_settlement_transition("PAID") == (True, False)
    assert validate_settlement_transition("EXPIRED", allow_late_expired=True) == (False, True)
    assert validate_settlement_transition(
        "EXPIRED", allow_late_expired=False, manual_reconcile=True
    ) == (False, False)
    assert validate_settlement_transition("PENDING", manual_reconcile=True) == (False, False)

    with pytest.raises(InvalidPaymentStateTransitionError):
        validate_settlement_transition("EXPIRED", allow_late_expired=False, manual_reconcile=False)

    for terminal in ("FAILED", "CANCELLED", "REFUNDED", "BOGUS"):
        with pytest.raises(InvalidPaymentStateTransitionError):
            validate_settlement_transition(terminal, allow_late_expired=True, manual_reconcile=True)

    # Explicit terminal recovery allows CANCELLED/FAILED for verified late webhook & admin reconcile
    for recoverable in ("CANCELLED", "FAILED"):
        assert validate_settlement_transition(
            recoverable,
            allow_late_expired=True,
            manual_reconcile=False,
            allow_terminal_recovery=True,
        ) == (False, True)
        assert validate_settlement_transition(
            recoverable,
            allow_late_expired=True,
            manual_reconcile=True,
            allow_terminal_recovery=True,
        ) == (False, False)

    for unrecoverable in ("REFUNDED", "BOGUS"):
        with pytest.raises(InvalidPaymentStateTransitionError):
            validate_settlement_transition(
                unrecoverable,
                allow_late_expired=True,
                manual_reconcile=True,
                allow_terminal_recovery=True,
            )


def test_settings_default_payment_provider_is_payos(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PAYMENT_PROVIDER", raising=False)
    monkeypatch.delenv("BILLING_ENABLED_METHODS", raising=False)
    default_settings = Settings(_env_file=None)
    assert default_settings.payment_provider == "payos"
    assert default_settings.billing_enabled_methods == "vietqr"


def test_validate_payment_amount_and_currency() -> None:
    validate_payment_amount(99_000, 99_000, "VND")
    validate_payment_amount(990_000, 990_000, "vnd")

    with pytest.raises(PaymentAmountMismatchError):
        validate_payment_amount(99_000, 98_999, "VND")
    with pytest.raises(PaymentAmountMismatchError):
        validate_payment_amount(99_000, 0, "VND")
    with pytest.raises(PaymentAmountMismatchError):
        validate_payment_amount(99_000, -100, "VND")
    with pytest.raises(PaymentAmountMismatchError):
        validate_payment_amount(99_000, 99_000, "USD")


def test_resolve_billing_capabilities_free_beta_and_unconfigured_boundaries() -> None:
    free_beta = Settings(
        _env_file=None,
        environment="development",
        billing_release_mode="FREE_BETA",
        payment_provider="payos",
        secret_key=_SAFE_JWT,
    )
    cap_fb = resolve_billing_capabilities(free_beta)
    assert cap_fb.checkout_enabled is False
    assert cap_fb.mock_confirm_enabled is False
    assert cap_fb.unavailable_code == "BILLING_FREE_BETA_DISABLED"
    assert cap_fb.disabled_code == "BILLING_FREE_BETA_DISABLED"
    assert len(cap_fb.methods) == 1
    assert cap_fb.methods[0].method == "VIETQR"
    assert cap_fb.methods[0].provider == "PAYOS"
    assert all(not m.enabled for m in cap_fb.methods)

    unknown_provider = Settings(
        _env_file=None,
        environment="test",
        billing_release_mode="PAID_ENABLED",
        payment_provider="local_mock",
        billing_enabled_methods="vietqr",
        secret_key=_SAFE_JWT,
    )
    cap_unknown = resolve_billing_capabilities(unknown_provider)
    assert cap_unknown.checkout_enabled is False
    assert cap_unknown.mock_confirm_enabled is False
    assert cap_unknown.provider == "none"
    assert cap_unknown.unavailable_code == "BILLING_PROVIDER_UNCONFIGURED"
    assert all(not m.enabled for m in cap_unknown.methods)

    prod_unconfigured = Settings(
        _env_file=None,
        environment="production",
        debug=False,
        billing_release_mode="PAID_ENABLED",
        payment_provider="sepay",
        calendar_provider="google",
        calendar_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        secret_key=_SAFE_JWT,
    )
    cap_prod = resolve_billing_capabilities(prod_unconfigured)
    assert cap_prod.checkout_enabled is False
    assert cap_prod.mock_confirm_enabled is False
    assert cap_prod.unavailable_code == "BILLING_PROVIDER_UNCONFIGURED"
    assert all(not m.enabled for m in cap_prod.methods)


def test_resolve_billing_capabilities_payos_activation_and_fail_closed() -> None:
    configured_live = Settings(
        _env_file=None,
        environment="production",
        debug=False,
        billing_release_mode="PAID_ENABLED",
        payment_provider="payos",
        calendar_provider="google",
        calendar_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        secret_key=_SAFE_JWT,
        payos_client_id="cid",
        payos_api_key="akey",
        payos_checksum_key="ckey",
    )
    cap = resolve_billing_capabilities(configured_live)
    assert cap.checkout_enabled is True
    assert cap.mock_confirm_enabled is False
    assert cap.provider == "payos"
    assert len(cap.methods) == 1
    assert cap.methods[0].method == "VIETQR"
    assert cap.methods[0].provider == "PAYOS"
    assert cap.methods[0].enabled is True

    # Legacy `multi` alias resolves cleanly to PayOS VietQR only
    legacy_multi = Settings(
        _env_file=None,
        environment="production",
        debug=False,
        billing_release_mode="PAID_ENABLED",
        payment_provider="multi",
        calendar_provider="google",
        calendar_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        secret_key=_SAFE_JWT,
        payos_client_id="cid",
        payos_api_key="akey",
        payos_checksum_key="ckey",
    )
    cap_legacy = resolve_billing_capabilities(legacy_multi)
    assert cap_legacy.checkout_enabled is True
    assert cap_legacy.provider == "payos"
    assert len(cap_legacy.methods) == 1
    assert cap_legacy.methods[0].method == "VIETQR"
    assert cap_legacy.methods[0].enabled is True

    # Unconfigured PayOS fails closed
    empty_live = Settings(
        _env_file=None,
        environment="production",
        debug=False,
        billing_release_mode="PAID_ENABLED",
        payment_provider="payos",
        calendar_provider="google",
        calendar_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        secret_key=_SAFE_JWT,
    )
    cap_empty = resolve_billing_capabilities(empty_live)
    assert cap_empty.checkout_enabled is False
    assert cap_empty.provider == "none"
    assert cap_empty.unavailable_code == "BILLING_PROVIDER_UNCONFIGURED"
    assert len(cap_empty.methods) == 1
    assert cap_empty.methods[0].enabled is False


def test_logging_redacts_payment_gateway_secrets() -> None:
    event = {
        "event": "billing_debug",
        "payos_api_key": "secret1",
        "payos_checksum_key": "secret2",
        "payment_webhook_secret": "secret3",
        "nested": {
            "signature": "sig_value",
            "x-api-key": "hdr_key",
            "x-client-id": "hdr_client",
            "x-webhook-signature": "hdr_sig",
            "safe_field": "visible",
        },
    }
    redacted = redact_pii_processor(None, "info", dict(event))
    assert redacted["payos_api_key"] == "[REDACTED]"
    assert redacted["payos_checksum_key"] == "[REDACTED]"
    assert redacted["payment_webhook_secret"] == "[REDACTED]"
    assert redacted["nested"]["signature"] == "[REDACTED]"
    assert redacted["nested"]["x-api-key"] == "[REDACTED]"
    assert redacted["nested"]["x-client-id"] == "[REDACTED]"
    assert redacted["nested"]["x-webhook-signature"] == "[REDACTED]"
    assert redacted["nested"]["safe_field"] == "visible"

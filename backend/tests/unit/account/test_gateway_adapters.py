"""Offline unit tests for Production PayOS (VietQR) Payment Gateway Adapter & Registry.

Uses `httpx.MockTransport` and exact cryptographic signature vectors — ZERO real network calls.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
import pytest

from src.account.domain.exceptions.billing import (
    BillingUnavailableError,
    InvalidWebhookPayloadError,
    PaymentGatewayError,
)
from src.account.infrastructure.adapters.payment_gateway_registry import (
    ConfiguredPaymentGatewayRegistry,
)
from src.account.infrastructure.adapters.payos_payment_adapter import (
    PayOSPaymentAdapter,
    _resolve_vietqr_bank_name,
    _sanitize_payos_description,
    compute_payos_request_signature,
    compute_payos_webhook_signature,
)
from src.shared_kernel.config import Settings
from tests.helpers.payment_stubs import FakePaymentGateway, FakePaymentGatewayRegistry

_SAFE_JWT = "unit_test_jwt_secret_key_64_chars_long_1234567890abcdef1234567890"
_TXN_ID = UUID("0196d1e2-1111-7222-8333-444455556666")
_NOW = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)
_EXPIRES = _NOW + timedelta(minutes=15)


def _live_payos_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "_env_file": None,
        "environment": "production",
        "debug": False,
        "billing_release_mode": "PAID_ENABLED",
        "payment_provider": "payos",
        "calendar_provider": "google",
        "calendar_encryption_key": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "secret_key": _SAFE_JWT,
        "app_public_api_url": "https://api.focusflow.vn",
        "payos_base_url": "https://api-merchant.payos.vn",
        "payos_client_id": "payos-client-prod",
        "payos_api_key": "payos-api-key-prod",
        "payos_checksum_key": "payos-checksum-key-prod",
    }
    base.update(overrides)
    return Settings(**base)


@pytest.mark.asyncio
async def test_payos_create_checkout_signature_vietqr_and_cancel() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        if request.url.path == "/v2/payment-requests":
            body = json.loads(request.content.decode("utf-8"))
            expected_sig = compute_payos_request_signature(
                amount=body["amount"],
                cancel_url=body["cancelUrl"],
                description=body["description"],
                order_code=body["orderCode"],
                return_url=body["returnUrl"],
                checksum_key="payos-checksum-key-prod",
            )
            assert body["signature"] == expected_sig
            assert len(body["description"]) <= 25
            assert body["expiredAt"] == int(_EXPIRES.timestamp())
            assert request.headers["x-client-id"] == "payos-client-prod"
            assert request.headers["x-api-key"] == "payos-api-key-prod"
            return httpx.Response(
                200,
                json={
                    "code": "00",
                    "desc": "success",
                    "data": {
                        "bin": "970422",
                        "accountNumber": "0123456789",
                        "accountName": "CONG TY FOCUSFLOW",
                        "amount": 99000,
                        "description": body["description"],
                        "orderCode": body["orderCode"],
                        "checkoutUrl": "https://pay.payos.vn/web/abc123",
                        "qrCode": "00020101021238570010A000000727",
                    },
                },
            )
        if request.url.path.endswith("/cancel"):
            return httpx.Response(200, json={"code": "00", "desc": "cancelled"})
        return httpx.Response(404)

    settings = _live_payos_settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = PayOSPaymentAdapter(settings, http_client=client)
        result = await adapter.create_checkout(
            transaction_id=_TXN_ID,
            transaction_ref="FF-PM-0196D1E211117222",
            plan_code="PREMIUM_MONTHLY",
            payment_method="VIETQR",
            amount_vnd=99_000,
            expires_at=_EXPIRES,
            return_url="https://app.focusflow.vn/billing/result?ref=FF-PM-0196D1E211117222",
            cancel_url="https://app.focusflow.vn/checkout",
            ipn_url="https://api.focusflow.vn/api/v1/account/billing/webhooks/payos",
            now=_NOW,
        )
        assert result.provider == "PAYOS"
        assert result.is_mock_provider is False
        assert result.checkout_url == "https://pay.payos.vn/web/abc123"
        assert result.qr_code_data == "00020101021238570010A000000727"
        assert result.qr_code_url is not None
        assert result.qr_code_url.startswith(
            "https://img.vietqr.io/image/970422-0123456789-compact2.png?"
        )
        assert result.payment_instructions is not None
        assert result.payment_instructions["bank_name"] == "MB Bank"
        assert result.payment_instructions["bank_account_number"] == "0123456789"
        assert result.provider_order_id is not None

        await adapter.cancel_checkout(
            provider_order_id=result.provider_order_id,
            reason="Learner switched method",
        )
        assert len(captured) == 2
        assert captured[1].url.path == f"/v2/payment-requests/{result.provider_order_id}/cancel"


@pytest.mark.asyncio
async def test_payos_create_checkout_raises_gateway_error_on_upstream_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": "231", "desc": "Duplicate orderCode"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = PayOSPaymentAdapter(_live_payos_settings(), http_client=client)
        with pytest.raises(PaymentGatewayError):
            await adapter.create_checkout(
                transaction_id=_TXN_ID,
                transaction_ref="FF-PM-ERR",
                plan_code="PREMIUM_MONTHLY",
                payment_method="VIETQR",
                amount_vnd=99_000,
                expires_at=_EXPIRES,
                return_url="https://app.focusflow.vn/billing/result",
                cancel_url="https://app.focusflow.vn/checkout",
                ipn_url="https://api.focusflow.vn/api/v1/account/billing/webhooks/payos",
                now=_NOW,
            )


def test_payos_verify_webhook_canonical_hmac_and_test_ping() -> None:
    settings = _live_payos_settings()
    adapter = PayOSPaymentAdapter(settings)

    data = {
        "orderCode": 1781517600000123,
        "amount": 99000,
        "description": "FF FF-PM-0196D1E211117222",
        "accountNumber": "0123456789",
        "reference": "FT26166000123",
        "transactionDateTime": "2026-06-15 17:02:00",
        "currency": "VND",
        "paymentLinkId": "plink-1",
        "code": "00",
        "desc": "success",
        "counterAccountBankId": None,
        "virtualAccountName": "",
    }
    sig = compute_payos_webhook_signature(data, "payos-checksum-key-prod")
    event = adapter.verify_webhook(
        {"code": "00", "desc": "success", "success": True, "data": data, "signature": sig}
    )
    assert event.provider == "PAYOS"
    assert event.provider_order_id == "1781517600000123"
    assert event.provider_txn_id == "FT26166000123"
    assert event.amount_vnd == 99_000
    assert event.outcome == "PAID"
    assert event.is_test_ping is False

    # Tampered amount fails HMAC check
    tampered_data = {**data, "amount": 1000}
    with pytest.raises(InvalidWebhookPayloadError):
        adapter.verify_webhook(
            {
                "code": "00",
                "desc": "success",
                "success": True,
                "data": tampered_data,
                "signature": sig,
            }
        )

    # PayOS test webhook ping detection
    ping_data = {
        "orderCode": 123,
        "amount": 3000,
        "description": "VQRIO123",
        "accountNumber": "12345678",
        "reference": "TF230204212323",
        "currency": "VND",
        "code": "00",
        "desc": "success",
    }
    ping_sig = compute_payos_webhook_signature(ping_data, "payos-checksum-key-prod")
    ping_event = adapter.verify_webhook(
        {"code": "00", "desc": "success", "success": True, "data": ping_data, "signature": ping_sig}
    )
    assert ping_event.is_test_ping is True


@pytest.mark.asyncio
async def test_fake_gateway_stub_and_configured_gateway_registry() -> None:
    stub_registry = FakePaymentGatewayRegistry()
    gw = stub_registry.get_gateway("VIETQR")
    assert isinstance(gw, FakePaymentGateway)
    payload = await gw.create_checkout(
        transaction_id=_TXN_ID,
        transaction_ref="FF-PM-VIETQR",
        plan_code="PREMIUM_MONTHLY",
        payment_method="VIETQR",
        amount_vnd=99_000,
        expires_at=_EXPIRES,
        return_url="http://localhost:3000/billing/result",
        cancel_url="http://localhost:3000/checkout",
        ipn_url="",
        now=_NOW,
    )
    assert payload.provider == "PAYOS"
    assert payload.is_mock_provider is False
    assert payload.checkout_url

    unsupported_registry = ConfiguredPaymentGatewayRegistry(
        _live_payos_settings(payment_provider="local_mock")
    )
    with pytest.raises(BillingUnavailableError):
        unsupported_registry.get_gateway("VIETQR")

    # Configured PayOS registry routes VIETQR to PayOSPaymentAdapter
    live_registry = ConfiguredPaymentGatewayRegistry(_live_payos_settings())
    assert isinstance(live_registry.get_gateway("VIETQR"), PayOSPaymentAdapter)
    assert isinstance(live_registry.get_gateway_by_provider("PAYOS"), PayOSPaymentAdapter)
    assert live_registry.get_gateway_by_provider("UNKNOWN") is None

    # Missing PayOS credentials fails closed globally
    unconfigured_registry = ConfiguredPaymentGatewayRegistry(
        _live_payos_settings(payos_checksum_key="")
    )
    with pytest.raises(BillingUnavailableError):
        unconfigured_registry.get_gateway("VIETQR")

    # FREE_BETA fails closed globally
    free_beta_registry = ConfiguredPaymentGatewayRegistry(
        _live_payos_settings(billing_release_mode="FREE_BETA")
    )
    with pytest.raises(BillingUnavailableError):
        free_beta_registry.get_gateway("VIETQR")


@pytest.mark.asyncio
async def test_payos_description_sanitization_and_bank_bin_fallback() -> None:
    assert _sanitize_payos_description("FF-PM-0196D1E211117222") == "FFPM0196D1E211117222"
    assert _sanitize_payos_description("FF-PY-0196D1E211117222") == "FFPY0196D1E211117222"
    assert _sanitize_payos_description("ORDER-98765") == "FFORDER98765"
    assert len(_sanitize_payos_description("FF-PM-0123456789ABCDEF0123456789")) == 25
    assert _sanitize_payos_description("") == "FFPAY"

    assert _resolve_vietqr_bank_name("970452") == "KienlongBank"
    assert _resolve_vietqr_bank_name("963388") == "Timo by BVBank"
    assert _resolve_vietqr_bank_name("970454") == "BVBank"
    assert _resolve_vietqr_bank_name("546034") == "Cake by VPBank"
    assert _resolve_vietqr_bank_name("546035") == "Ubank by VPBank"
    assert _resolve_vietqr_bank_name("970449") == "LPBank"
    assert _resolve_vietqr_bank_name("999999") == "Ngân hàng (BIN 999999)"
    assert _resolve_vietqr_bank_name("") is None

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["description"] == "FFPM0196D1E211117222"
        return httpx.Response(
            200,
            json={
                "code": "00",
                "desc": "success",
                "data": {
                    "bin": "999888",
                    "accountNumber": "1234567890",
                    "accountName": "CONG TY FOCUSFLOW",
                    "amount": 99000,
                    "description": body["description"],
                    "orderCode": body["orderCode"],
                    "checkoutUrl": "https://pay.payos.vn/web/unknown-bin",
                    "qrCode": "000201",
                },
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = PayOSPaymentAdapter(_live_payos_settings(), http_client=client)
        result = await adapter.create_checkout(
            transaction_id=_TXN_ID,
            transaction_ref="FF-PM-0196D1E211117222",
            plan_code="PREMIUM_MONTHLY",
            payment_method="VIETQR",
            amount_vnd=99_000,
            expires_at=_EXPIRES,
            return_url="https://app.focusflow.vn/billing/result?ref=FF-PM-0196D1E211117222",
            cancel_url="https://app.focusflow.vn/checkout",
            ipn_url="https://api.focusflow.vn/api/v1/account/billing/webhooks/payos",
            now=_NOW,
        )
        assert result.payment_instructions is not None
        assert result.payment_instructions["bank_name"] == "Ngân hàng (BIN 999888)"
        assert result.payment_instructions["transfer_content"] == "FFPM0196D1E211117222"

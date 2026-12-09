"""Offline unit tests for Production Payment Gateway Adapters (PayOS, MoMo, VNPay) & Registry.

Uses `httpx.MockTransport` and exact cryptographic signature vectors — ZERO real network calls.
"""

from __future__ import annotations

import json
import urllib.parse
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
import pytest

from src.account.domain.exceptions.billing import (
    BillingUnavailableError,
    InvalidWebhookPayloadError,
    PaymentGatewayError,
    PaymentMethodUnavailableError,
)
from src.account.infrastructure.adapters.momo_payment_adapter import (
    MoMoPaymentAdapter,
    compute_momo_create_signature,
    compute_momo_ipn_signature,
)
from src.account.infrastructure.adapters.payment_gateway_registry import (
    ConfiguredPaymentGatewayRegistry,
)
from src.account.infrastructure.adapters.payos_payment_adapter import (
    PayOSPaymentAdapter,
    compute_payos_request_signature,
    compute_payos_webhook_signature,
)
from src.account.infrastructure.adapters.vnpay_payment_adapter import (
    VNPayPaymentAdapter,
    compute_vnpay_signature,
)
from src.shared_kernel.config import Settings
from tests.helpers.payment_stubs import FakePaymentGateway, FakePaymentGatewayRegistry

_SAFE_JWT = "unit_test_jwt_secret_key_64_chars_long_1234567890abcdef1234567890"
_TXN_ID = UUID("0196d1e2-1111-7222-8333-444455556666")
_NOW = datetime(2026, 6, 15, 10, 0, 0, tzinfo=UTC)
_EXPIRES = _NOW + timedelta(minutes=15)


def _live_multi_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "_env_file": None,
        "environment": "production",
        "debug": False,
        "billing_release_mode": "PAID_ENABLED",
        "payment_provider": "multi",
        "calendar_provider": "google",
        "calendar_encryption_key": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "secret_key": _SAFE_JWT,
        "app_public_api_url": "https://api.focusflow.vn",
        "payos_base_url": "https://api-merchant.payos.vn",
        "payos_client_id": "payos-client-prod",
        "payos_api_key": "payos-api-key-prod",
        "payos_checksum_key": "payos-checksum-key-prod",
        "momo_base_url": "https://payment.momo.vn",
        "momo_partner_code": "MOMO_PROD",
        "momo_access_key": "momo-access-key-prod",
        "momo_secret_key": "momo-secret-key-prod",
        "vnpay_payment_url": "https://pay.vnpay.vn/vpcpay.html",
        "vnpay_tmn_code": "VNPAYTMN",
        "vnpay_hash_secret": "vnpay-hash-secret-prod-0123456789",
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

    settings = _live_multi_settings()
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
        adapter = PayOSPaymentAdapter(_live_multi_settings(), http_client=client)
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
    settings = _live_multi_settings()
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
async def test_momo_create_checkout_and_verify_ipn() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://payment.momo.vn/v2/gateway/api/create"
        body = json.loads(request.content.decode("utf-8"))
        assert body["requestType"] == "captureWallet"
        assert body["lang"] == "vi"
        assert body["autoCapture"] is True
        assert body["orderExpireTime"] == 15
        expected_sig = compute_momo_create_signature(
            access_key="momo-access-key-prod",
            amount=body["amount"],
            extra_data=body["extraData"],
            ipn_url=body["ipnUrl"],
            order_id=body["orderId"],
            order_info=body["orderInfo"],
            partner_code="MOMO_PROD",
            redirect_url=body["redirectUrl"],
            request_id=body["requestId"],
            request_type="captureWallet",
            secret_key="momo-secret-key-prod",
        )
        assert body["signature"] == expected_sig
        return httpx.Response(
            200,
            json={
                "partnerCode": "MOMO_PROD",
                "orderId": body["orderId"],
                "requestId": body["requestId"],
                "amount": body["amount"],
                "resultCode": 0,
                "message": "Successful.",
                "payUrl": "https://payment.momo.vn/v2/gateway/pay?t=xyz",
                "qrCodeUrl": "momo://qr/xyz",
                "deeplink": "momo://app?action=payWithApp&isScanQR=false",
            },
        )

    settings = _live_multi_settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = MoMoPaymentAdapter(settings, http_client=client)
        res = await adapter.create_checkout(
            transaction_id=_TXN_ID,
            transaction_ref="FF-PY-0196D1E211117222",
            plan_code="PREMIUM_YEARLY",
            payment_method="MOMO",
            amount_vnd=990_000,
            expires_at=_EXPIRES,
            return_url="https://app.focusflow.vn/billing/result?ref=FF-PY-0196D1E211117222",
            cancel_url="https://app.focusflow.vn/checkout",
            ipn_url="https://api.focusflow.vn/api/v1/account/billing/webhooks/momo",
            now=_NOW,
        )
        assert res.provider == "MOMO"
        assert res.checkout_url == "https://payment.momo.vn/v2/gateway/pay?t=xyz"
        assert res.provider_order_id == str(_TXN_ID)
        assert res.payment_instructions is not None
        assert res.payment_instructions["deeplink"] == "momo://app?action=payWithApp&isScanQR=false"

    # Verify MoMo IPN PAID, CANCELLED, and invalid signature
    ipn_base: dict[str, Any] = {
        "partnerCode": "MOMO_PROD",
        "orderId": "FF-PY-0196D1E211117222",
        "requestId": str(_TXN_ID),
        "amount": 990_000,
        "orderInfo": "Thanh toan FocusFlow PREMIUM_YEARLY",
        "orderType": "momo_wallet",
        "transId": 4012345678,
        "resultCode": 0,
        "message": "Successful.",
        "payType": "qr",
        "responseTime": 1781517700000,
        "extraData": "",
    }
    ipn_paid = {
        **ipn_base,
        "signature": compute_momo_ipn_signature(
            access_key="momo-access-key-prod",
            payload=ipn_base,
            secret_key="momo-secret-key-prod",
        ),
    }
    verified_paid = adapter.verify_ipn(ipn_paid)
    assert verified_paid.outcome == "PAID"
    assert verified_paid.transaction_ref == "FF-PY-0196D1E211117222"
    assert verified_paid.provider_txn_id == "4012345678"
    assert verified_paid.amount_vnd == 990_000

    ipn_cancel_payload = {**ipn_base, "resultCode": 1006, "message": "User cancelled"}
    ipn_cancel_payload["signature"] = compute_momo_ipn_signature(
        access_key="momo-access-key-prod",
        payload=ipn_cancel_payload,
        secret_key="momo-secret-key-prod",
    )
    verified_cancel = adapter.verify_ipn(ipn_cancel_payload)
    assert verified_cancel.outcome == "CANCELLED"

    with pytest.raises(InvalidWebhookPayloadError):
        adapter.verify_ipn({**ipn_paid, "amount": 100})

    # Null optional field (extraData=None) must serialize as empty string, not "None"
    sig_empty = compute_momo_ipn_signature(
        access_key="momo-access-key-prod",
        payload={**ipn_base, "extraData": ""},
        secret_key="momo-secret-key-prod",
    )
    sig_null = compute_momo_ipn_signature(
        access_key="momo-access-key-prod",
        payload={**ipn_base, "extraData": None},
        secret_key="momo-secret-key-prod",
    )
    assert sig_null == sig_empty


@pytest.mark.asyncio
async def test_vnpay_create_checkout_timezone_hmac512_and_verify_ipn() -> None:
    settings = _live_multi_settings()
    adapter = VNPayPaymentAdapter(settings)

    res = await adapter.create_checkout(
        transaction_id=_TXN_ID,
        transaction_ref="FF-PM-0196D1E211117222",
        plan_code="PREMIUM_MONTHLY",
        payment_method="VNPAY",
        amount_vnd=99_000,
        expires_at=_EXPIRES,
        return_url="https://app.focusflow.vn/billing/result?ref=FF-PM-0196D1E211117222",
        cancel_url="https://app.focusflow.vn/checkout",
        ipn_url="https://api.focusflow.vn/api/v1/account/billing/webhooks/vnpay",
        client_ip="203.0.113.10, 10.0.0.1",
        now=_NOW,
    )
    assert res.provider == "VNPAY"
    assert res.is_mock_provider is False
    assert res.checkout_url.startswith("https://pay.vnpay.vn/vpcpay.html?")

    parsed = urllib.parse.urlsplit(res.checkout_url)
    params = dict(urllib.parse.parse_qsl(parsed.query))
    assert params["vnp_TmnCode"] == "VNPAYTMN"
    assert params["vnp_Amount"] == "9900000"  # 99_000 * 100
    assert params["vnp_IpAddr"] == "203.0.113.10"
    # 10:00:00 UTC == 17:00:00 Asia/Ho_Chi_Minh
    assert params["vnp_CreateDate"] == "20260615170000"
    assert params["vnp_ExpireDate"] == "20260615171500"
    assert params["vnp_SecureHash"] == compute_vnpay_signature(
        params, "vnpay-hash-secret-prod-0123456789"
    )

    # Verify IPN query params (PAID, CANCELLED, tampered checksum, bad amount)
    ipn_params: dict[str, str] = {
        "vnp_TmnCode": "VNPAYTMN",
        "vnp_Amount": "9900000",
        "vnp_BankCode": "NCB",
        "vnp_OrderInfo": "Thanh toan FocusFlow PREMIUM_MONTHLY",
        "vnp_PayDate": "20260615170312",
        "vnp_ResponseCode": "00",
        "vnp_TransactionNo": "14455667",
        "vnp_TransactionStatus": "00",
        "vnp_TxnRef": "FF-PM-0196D1E211117222",
    }
    ipn_params["vnp_SecureHash"] = compute_vnpay_signature(
        ipn_params, "vnpay-hash-secret-prod-0123456789"
    )
    verified = adapter.verify_ipn(ipn_params)
    assert verified.outcome == "PAID"
    assert verified.amount_vnd == 99_000
    assert verified.transaction_ref == "FF-PM-0196D1E211117222"
    assert verified.provider_txn_id == "14455667"

    cancel_params = {**ipn_params, "vnp_ResponseCode": "24", "vnp_TransactionStatus": "02"}
    cancel_params["vnp_SecureHash"] = compute_vnpay_signature(
        cancel_params, "vnpay-hash-secret-prod-0123456789"
    )
    assert adapter.verify_ipn(cancel_params).outcome == "CANCELLED"

    with pytest.raises(InvalidWebhookPayloadError):
        adapter.verify_ipn({**ipn_params, "vnp_Amount": "100000"})

    bad_amt = {**ipn_params, "vnp_Amount": "9900050"}  # not divisible by 100
    bad_amt["vnp_SecureHash"] = compute_vnpay_signature(
        bad_amt, "vnpay-hash-secret-prod-0123456789"
    )
    with pytest.raises(InvalidWebhookPayloadError):
        adapter.verify_ipn(bad_amt)


@pytest.mark.asyncio
async def test_fake_gateway_stub_and_configured_gateway_registry() -> None:
    stub_registry = FakePaymentGatewayRegistry()
    for method in ("VIETQR", "MOMO", "VNPAY"):
        gw = stub_registry.get_gateway(method)
        assert isinstance(gw, FakePaymentGateway)
        payload = await gw.create_checkout(
            transaction_id=_TXN_ID,
            transaction_ref=f"FF-PM-{method}",
            plan_code="PREMIUM_MONTHLY",
            payment_method=method,
            amount_vnd=99_000,
            expires_at=_EXPIRES,
            return_url="http://localhost:3000/billing/result",
            cancel_url="http://localhost:3000/checkout",
            ipn_url="",
            now=_NOW,
        )
        assert payload.provider in {"PAYOS", "MOMO", "VNPAY"}
        assert payload.is_mock_provider is False
        assert payload.checkout_url

    unsupported_registry = ConfiguredPaymentGatewayRegistry(
        _live_multi_settings(payment_provider="local_mock")
    )
    with pytest.raises(BillingUnavailableError):
        unsupported_registry.get_gateway("VIETQR")

    # Live multi registry routes each method to its production adapter and blocks unconfigured ones
    partial_settings = _live_multi_settings(momo_secret_key="")
    live_registry = ConfiguredPaymentGatewayRegistry(partial_settings)
    assert isinstance(live_registry.get_gateway("VIETQR"), PayOSPaymentAdapter)
    assert isinstance(live_registry.get_gateway("VNPAY"), VNPayPaymentAdapter)
    with pytest.raises(PaymentMethodUnavailableError):
        live_registry.get_gateway("MOMO")

    # FREE_BETA fails closed globally
    free_beta_registry = ConfiguredPaymentGatewayRegistry(
        _live_multi_settings(billing_release_mode="FREE_BETA")
    )
    with pytest.raises(BillingUnavailableError):
        free_beta_registry.get_gateway("VIETQR")

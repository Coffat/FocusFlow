"""Production MoMo Payment Gateway API v2 Adapter (https://payment.momo.vn)."""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime
from typing import Any
from uuid import UUID

import httpx
import structlog

from src.account.application.dtos.billing import (
    PaymentMethod,
    PaymentOutcome,
    PlanCode,
    VerifiedGatewayEventDTO,
)
from src.account.application.ports.payment_ports import (
    GatewayPaymentStatus,
    GatewayPaymentStatusDTO,
    PaymentCheckoutPayloadDTO,
    PaymentGatewayPort,
)
from src.account.domain.exceptions.billing import (
    BillingUnavailableError,
    InvalidWebhookPayloadError,
    PaymentGatewayError,
)
from src.shared_kernel.config import Settings

_logger = structlog.get_logger(__name__)

_MOMO_TIMEOUT_SECONDS = 15.0
_MOMO_REQUEST_TYPE = "captureWallet"
_MOMO_ORDER_EXPIRE_MINUTES = 15


def compute_momo_create_signature(
    *,
    access_key: str,
    amount: int,
    extra_data: str,
    ipn_url: str,
    order_id: str,
    order_info: str,
    partner_code: str,
    redirect_url: str,
    request_id: str,
    request_type: str,
    secret_key: str,
) -> str:
    """Compute MoMo API v2 create-payment HMAC-SHA256 signature."""
    raw = (
        f"accessKey={access_key}"
        f"&amount={amount}"
        f"&extraData={extra_data}"
        f"&ipnUrl={ipn_url}"
        f"&orderId={order_id}"
        f"&orderInfo={order_info}"
        f"&partnerCode={partner_code}"
        f"&redirectUrl={redirect_url}"
        f"&requestId={request_id}"
        f"&requestType={request_type}"
    )
    return hmac.new(secret_key.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()


def _momo_ipn_field(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    return "" if value is None else str(value)


def compute_momo_ipn_signature(
    *,
    access_key: str,
    payload: dict[str, Any],
    secret_key: str,
) -> str:
    """Compute MoMo API v2 13-field canonical IPN HMAC-SHA256 signature."""
    raw = (
        f"accessKey={access_key}"
        f"&amount={_momo_ipn_field(payload, 'amount')}"
        f"&extraData={_momo_ipn_field(payload, 'extraData')}"
        f"&message={_momo_ipn_field(payload, 'message')}"
        f"&orderId={_momo_ipn_field(payload, 'orderId')}"
        f"&orderInfo={_momo_ipn_field(payload, 'orderInfo')}"
        f"&orderType={_momo_ipn_field(payload, 'orderType')}"
        f"&partnerCode={_momo_ipn_field(payload, 'partnerCode')}"
        f"&payType={_momo_ipn_field(payload, 'payType')}"
        f"&requestId={_momo_ipn_field(payload, 'requestId')}"
        f"&responseTime={_momo_ipn_field(payload, 'responseTime')}"
        f"&resultCode={_momo_ipn_field(payload, 'resultCode')}"
        f"&transId={_momo_ipn_field(payload, 'transId')}"
    )
    return hmac.new(secret_key.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()


class MoMoPaymentAdapter(PaymentGatewayPort):
    """Production MoMo API v2 (`captureWallet`) adapter for checkout & IPN verification."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client

    @property
    def provider_name(self) -> str:
        return "MOMO"

    def _require_credentials(self) -> tuple[str, str, str, str]:
        base_url = (self._settings.momo_base_url or "https://payment.momo.vn").rstrip("/")
        partner_code = (self._settings.momo_partner_code or "").strip()
        access_key = (self._settings.momo_access_key or "").strip()
        secret_key = (self._settings.momo_secret_key or "").strip()
        if not (partner_code and access_key and secret_key):
            raise BillingUnavailableError(
                "Cổng thanh toán MoMo chưa được cấu hình đầy đủ thông tin kết nối."
            )
        return base_url, partner_code, access_key, secret_key

    async def create_checkout(
        self,
        *,
        transaction_id: UUID,
        transaction_ref: str,
        plan_code: PlanCode,
        payment_method: PaymentMethod,
        amount_vnd: int,
        expires_at: datetime,
        return_url: str,
        cancel_url: str,
        ipn_url: str,
        client_ip: str = "127.0.0.1",
        now: datetime | None = None,
    ) -> PaymentCheckoutPayloadDTO:
        del payment_method, expires_at, cancel_url, client_ip, now
        base_url, partner_code, access_key, secret_key = self._require_credentials()
        if not ipn_url.strip():
            raise BillingUnavailableError(
                "APP_PUBLIC_API_URL bắt buộc phải được cấu hình để nhận IPN từ MoMo."
            )

        request_id = str(transaction_id)
        order_id = transaction_ref
        order_info = f"Thanh toan FocusFlow {plan_code} ({transaction_ref})"
        extra_data = ""
        signature = compute_momo_create_signature(
            access_key=access_key,
            amount=amount_vnd,
            extra_data=extra_data,
            ipn_url=ipn_url,
            order_id=order_id,
            order_info=order_info,
            partner_code=partner_code,
            redirect_url=return_url,
            request_id=request_id,
            request_type=_MOMO_REQUEST_TYPE,
            secret_key=secret_key,
        )
        payload: dict[str, Any] = {
            "partnerCode": partner_code,
            "partnerName": "FocusFlow",
            "storeId": "FocusFlow",
            "requestId": request_id,
            "amount": amount_vnd,
            "orderId": order_id,
            "orderInfo": order_info,
            "redirectUrl": return_url,
            "ipnUrl": ipn_url,
            "lang": "vi",
            "requestType": _MOMO_REQUEST_TYPE,
            "autoCapture": True,
            "extraData": extra_data,
            "orderExpireTime": _MOMO_ORDER_EXPIRE_MINUTES,
            "signature": signature,
        }

        try:
            if self._http_client is not None:
                resp = await self._http_client.post(
                    f"{base_url}/v2/gateway/api/create",
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=_MOMO_TIMEOUT_SECONDS,
                )
            else:
                async with httpx.AsyncClient(timeout=_MOMO_TIMEOUT_SECONDS) as client:
                    resp = await client.post(
                        f"{base_url}/v2/gateway/api/create",
                        json=payload,
                        headers={"Content-Type": "application/json"},
                    )
        except httpx.HTTPError as exc:
            _logger.warning(
                "momo_create_checkout_http_error",
                transaction_ref=transaction_ref,
                error_type=type(exc).__name__,
            )
            raise PaymentGatewayError(
                "Không thể kết nối tới cổng thanh toán MoMo. Vui lòng thử lại sau."
            ) from exc

        if resp.status_code >= 400:
            _logger.warning(
                "momo_create_checkout_bad_status",
                transaction_ref=transaction_ref,
                status_code=resp.status_code,
            )
            raise PaymentGatewayError(
                f"Cổng thanh toán MoMo từ chối yêu cầu (HTTP {resp.status_code})."
            )

        try:
            body = resp.json()
        except ValueError as exc:
            raise PaymentGatewayError("Phản hồi từ MoMo không phải định dạng JSON hợp lệ.") from exc

        if not isinstance(body, dict) or body.get("resultCode") != 0 or not body.get("payUrl"):
            msg = body.get("message") if isinstance(body, dict) else None
            _logger.warning(
                "momo_create_checkout_rejected",
                transaction_ref=transaction_ref,
                result_code=body.get("resultCode") if isinstance(body, dict) else None,
            )
            raise PaymentGatewayError(
                f"MoMo không thể tạo giao dịch thanh toán: {msg or 'Lỗi không xác định'}."
            )

        pay_url = str(body["payUrl"])
        qr_code_url = str(body.get("qrCodeUrl") or "") or None
        deeplink = str(body.get("deeplink") or "") or None

        return PaymentCheckoutPayloadDTO(
            provider="MOMO",
            checkout_url=pay_url,
            qr_code_url=qr_code_url,
            is_mock_provider=False,
            qr_code_data=qr_code_url,
            provider_order_id=request_id,
            payment_instructions={
                "deeplink": deeplink,
                "transfer_content": transaction_ref,
            },
        )

    async def cancel_checkout(
        self,
        *,
        provider_order_id: str,
        reason: str,
    ) -> None:
        """MoMo captureWallet orders auto-expire after 15 minutes; remote cancel is a no-op."""
        del provider_order_id, reason
        return None

    async def query_payment_status(
        self,
        *,
        transaction_ref: str,
        provider_order_id: str | None,
    ) -> GatewayPaymentStatusDTO:
        """Query MoMo `/v2/gateway/api/query` (orderId = transaction_ref)."""
        base_url, partner_code, access_key, secret_key = self._require_credentials()
        request_id = provider_order_id or transaction_ref
        raw = (
            f"accessKey={access_key}&orderId={transaction_ref}"
            f"&partnerCode={partner_code}&requestId={request_id}"
        )
        signature = hmac.new(
            secret_key.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        payload: dict[str, Any] = {
            "partnerCode": partner_code,
            "requestId": request_id,
            "orderId": transaction_ref,
            "lang": "vi",
            "signature": signature,
        }
        url = f"{base_url}/v2/gateway/api/query"
        try:
            if self._http_client is not None:
                resp = await self._http_client.post(
                    url, json=payload, timeout=_MOMO_TIMEOUT_SECONDS
                )
            else:
                async with httpx.AsyncClient(timeout=_MOMO_TIMEOUT_SECONDS) as client:
                    resp = await client.post(url, json=payload)
        except httpx.HTTPError as exc:
            raise PaymentGatewayError(
                "Không thể kết nối tới cổng thanh toán MoMo. Vui lòng thử lại sau."
            ) from exc
        if resp.status_code >= 400:
            raise PaymentGatewayError(
                f"Cổng thanh toán MoMo từ chối yêu cầu tra cứu (HTTP {resp.status_code})."
            )
        try:
            body = resp.json()
        except ValueError as exc:
            raise PaymentGatewayError("Phản hồi từ MoMo không phải JSON hợp lệ.") from exc
        if not isinstance(body, dict) or "resultCode" not in body:
            raise PaymentGatewayError("MoMo không trả về kết quả tra cứu hợp lệ.")

        code = body.get("resultCode")
        status: GatewayPaymentStatus
        if code == 0:
            status = "PAID"
        elif code in (1000, 7000, 7002, 9000):
            status = "PENDING"
        elif code == 1005:
            status = "EXPIRED"
        elif code in (1003, 1006):
            status = "CANCELLED"
        else:
            status = "FAILED"
        trans_id = str(body.get("transId") or "") or None
        amount = body.get("amount")
        return GatewayPaymentStatusDTO(
            status=status,
            bank_ref_code=trans_id,
            provider_txn_id=trans_id,
            amount_vnd=int(amount) if isinstance(amount, int) and amount > 0 else None,
            message=str(body.get("message") or "") or None,
        )

    def verify_ipn(self, payload: dict[str, Any]) -> VerifiedGatewayEventDTO:
        """Verify MoMo IPN HMAC-SHA256 signature and normalize into VerifiedGatewayEventDTO."""
        _, partner_code, access_key, secret_key = self._require_credentials()
        if not isinstance(payload, dict):
            raise InvalidWebhookPayloadError("Payload IPN MoMo không hợp lệ.")

        provided_signature = payload.get("signature")
        if not isinstance(provided_signature, str) or not provided_signature.strip():
            raise InvalidWebhookPayloadError("Thiếu chữ ký trong IPN MoMo.")

        payload_partner = str(payload.get("partnerCode") or "").strip()
        if payload_partner != partner_code:
            raise InvalidWebhookPayloadError("partnerCode trong IPN MoMo không khớp cấu hình.")

        expected_signature = compute_momo_ipn_signature(
            access_key=access_key,
            payload=payload,
            secret_key=secret_key,
        )
        if not hmac.compare_digest(expected_signature, provided_signature.strip().lower()):
            raise InvalidWebhookPayloadError("Chữ ký IPN MoMo không hợp lệ.")

        try:
            result_code = int(payload["resultCode"])
            amount_vnd = int(payload["amount"])
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidWebhookPayloadError(
                "Thiếu hoặc sai định dạng resultCode/amount trong IPN MoMo."
            ) from exc

        outcome: PaymentOutcome
        failure_reason: str | None = None
        if result_code == 0:
            outcome = "PAID"
        elif result_code in (1003, 1006):
            outcome = "CANCELLED"
            failure_reason = f"MOMO_{result_code}: {payload.get('message', 'Cancelled')}"[:255]
        else:
            outcome = "FAILED"
            failure_reason = f"MOMO_{result_code}: {payload.get('message', 'Payment failed')}"[:255]

        order_id = str(payload.get("orderId") or "").strip() or None
        request_id = str(payload.get("requestId") or "").strip() or None
        trans_id = str(payload.get("transId") or "").strip() or None

        return VerifiedGatewayEventDTO(
            provider="MOMO",
            transaction_ref=order_id,
            provider_order_id=request_id,
            provider_txn_id=trans_id,
            outcome=outcome,
            amount_vnd=amount_vnd,
            currency="VND",
            failure_reason=failure_reason,
            is_test_ping=False,
        )

"""Production PayOS v2 Payment Gateway Adapter for VietQR (https://api-merchant.payos.vn)."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import urllib.parse
from datetime import UTC, datetime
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

_PAYOS_TIMEOUT_SECONDS = 15.0
_MAX_SAFE_INT_53 = 9_007_199_254_740_991

_VIETQR_BANK_NAMES_BY_BIN: dict[str, str] = {
    "970436": "Vietcombank",
    "970415": "VietinBank",
    "970418": "BIDV",
    "970405": "Agribank",
    "970422": "MB Bank",
    "970407": "Techcombank",
    "970416": "ACB",
    "970432": "VPBank",
    "970423": "TPBank",
    "970403": "Sacombank",
    "970437": "HDBank",
    "970441": "VIB",
    "970448": "OCB",
    "970426": "MSB",
    "970443": "SHB",
    "970431": "Eximbank",
    "970452": "KienlongBank",
    "963388": "Timo by BVBank",
    "970454": "BVBank",
    "546034": "Cake by VPBank",
    "546035": "Ubank by VPBank",
    "970428": "Nam A Bank",
    "970440": "SeABank",
    "970409": "Bac A Bank",
    "970449": "LPBank",
    "970412": "PVcomBank",
    "970419": "NCB",
    "970425": "ABBank",
    "970427": "VietABank",
    "970433": "VietBank",
    "970429": "SCB",
    "970438": "BaoViet Bank",
    "970430": "PGBank",
    "970414": "OceanBank",
    "970406": "DongA Bank",
    "970400": "SaigonBank",
    "970424": "Shinhan Bank",
    "970439": "Public Bank",
    "970442": "Hong Leong Bank",
    "970458": "UOB",
    "970457": "Woori Bank",
    "422589": "CIMB Bank",
}


def _resolve_vietqr_bank_name(bank_bin: str) -> str | None:
    """Resolve VietQR BIN to a readable bank name, preserving unknown BINs as fallback."""
    if not bank_bin:
        return None
    return _VIETQR_BANK_NAMES_BY_BIN.get(bank_bin) or f"Ngân hàng (BIN {bank_bin})"


def _sanitize_payos_description(transaction_ref: str) -> str:
    """PayOS caps description at 25 ASCII alphanumeric chars for interbank VietQR compatibility."""
    compact = "".join(ch for ch in transaction_ref.upper() if ch.isalnum())
    if not compact:
        return "FFPAY"
    if compact.startswith("FF"):
        return compact[:25]
    return f"FF{compact}"[:25]


def _generate_payos_order_code(now: datetime) -> int:
    """Generate a positive 53-bit-safe numeric orderCode for PayOS."""
    ms = int(now.timestamp() * 1000)
    candidate = (ms * 1000) + secrets.randbelow(1000)
    if candidate <= 0 or candidate > _MAX_SAFE_INT_53:
        candidate = int(now.timestamp()) * 1000 + secrets.randbelow(1000)
    return candidate


def _format_payos_webhook_value(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (dict, list)):
        return json.dumps(val, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    s = str(val)
    if s in ("null", "undefined"):
        return ""
    return s


def compute_payos_request_signature(
    *,
    amount: int,
    cancel_url: str,
    description: str,
    order_code: int,
    return_url: str,
    checksum_key: str,
) -> str:
    """Compute PayOS v2 payment request HMAC-SHA256 signature."""
    canonical = (
        f"amount={amount}"
        f"&cancelUrl={cancel_url}"
        f"&description={description}"
        f"&orderCode={order_code}"
        f"&returnUrl={return_url}"
    )
    return hmac.new(
        checksum_key.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def compute_payos_webhook_signature(data: dict[str, Any], checksum_key: str) -> str:
    """Compute PayOS v2 sorted-key canonical HMAC-SHA256 signature over webhook `data`."""
    parts = [f"{key}={_format_payos_webhook_value(data[key])}" for key in sorted(data.keys())]
    canonical = "&".join(parts)
    return hmac.new(
        checksum_key.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def build_vietqr_image_url(
    *,
    bank_bin: str,
    account_number: str,
    amount_vnd: int,
    description: str,
    account_name: str,
) -> str:
    """Construct an img.vietqr.io compact2 QR image URL from PayOS bank account fields."""
    safe_bin = urllib.parse.quote(bank_bin.strip(), safe="")
    safe_account = urllib.parse.quote(account_number.strip(), safe="")
    query = urllib.parse.urlencode(
        {
            "amount": str(amount_vnd),
            "addInfo": description,
            "accountName": account_name,
        }
    )
    return f"https://img.vietqr.io/image/{safe_bin}-{safe_account}-compact2.png?{query}"


class PayOSPaymentAdapter(PaymentGatewayPort):
    """Production PayOS API v2 adapter for VietQR bank-transfer checkout & webhook verification."""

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
        return "PAYOS"

    def _require_credentials(self) -> tuple[str, str, str, str]:
        base_url = (self._settings.payos_base_url or "https://api-merchant.payos.vn").rstrip("/")
        client_id = (self._settings.payos_client_id or "").strip()
        api_key = (self._settings.payos_api_key or "").strip()
        checksum_key = (self._settings.payos_checksum_key or "").strip()
        if not (client_id and api_key and checksum_key):
            raise BillingUnavailableError(
                "Cổng thanh toán PayOS (VietQR) chưa được cấu hình đầy đủ thông tin kết nối."
            )
        return base_url, client_id, api_key, checksum_key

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
        del transaction_id, plan_code, payment_method, ipn_url, client_ip
        base_url, client_id, api_key, checksum_key = self._require_credentials()
        effective_now = now or datetime.now(UTC)

        order_code = _generate_payos_order_code(effective_now)
        description = _sanitize_payos_description(transaction_ref)
        signature = compute_payos_request_signature(
            amount=amount_vnd,
            cancel_url=cancel_url,
            description=description,
            order_code=order_code,
            return_url=return_url,
            checksum_key=checksum_key,
        )
        payload: dict[str, Any] = {
            "orderCode": order_code,
            "amount": amount_vnd,
            "description": description,
            "returnUrl": return_url,
            "cancelUrl": cancel_url,
            "expiredAt": int(expires_at.timestamp()),
            "signature": signature,
        }
        headers = {
            "x-client-id": client_id,
            "x-api-key": api_key,
            "Content-Type": "application/json",
        }

        try:
            if self._http_client is not None:
                resp = await self._http_client.post(
                    f"{base_url}/v2/payment-requests",
                    json=payload,
                    headers=headers,
                    timeout=_PAYOS_TIMEOUT_SECONDS,
                )
            else:
                async with httpx.AsyncClient(timeout=_PAYOS_TIMEOUT_SECONDS) as client:
                    resp = await client.post(
                        f"{base_url}/v2/payment-requests",
                        json=payload,
                        headers=headers,
                    )
        except httpx.HTTPError as exc:
            _logger.warning(
                "payos_create_checkout_http_error",
                transaction_ref=transaction_ref,
                error_type=type(exc).__name__,
            )
            raise PaymentGatewayError(
                "Không thể kết nối tới cổng thanh toán PayOS. Vui lòng thử lại sau."
            ) from exc

        if resp.status_code >= 400:
            _logger.warning(
                "payos_create_checkout_bad_status",
                transaction_ref=transaction_ref,
                status_code=resp.status_code,
            )
            raise PaymentGatewayError(
                "Cổng thanh toán PayOS tạm thời từ chối yêu cầu. Vui lòng thử lại sau."
            )

        try:
            body = resp.json()
        except ValueError as exc:
            raise PaymentGatewayError(
                "Phản hồi từ PayOS không phải định dạng JSON hợp lệ."
            ) from exc

        data = body.get("data") if isinstance(body, dict) else None
        if (
            not isinstance(body, dict)
            or str(body.get("code")) != "00"
            or not isinstance(data, dict)
        ):
            gateway_desc = body.get("desc") if isinstance(body, dict) else None
            _logger.warning(
                "payos_create_checkout_rejected",
                transaction_ref=transaction_ref,
                gateway_code=body.get("code") if isinstance(body, dict) else None,
            )
            raise PaymentGatewayError(
                f"PayOS không thể tạo link thanh toán: {gateway_desc or 'Lỗi không xác định'}."
            )

        checkout_url = str(data.get("checkoutUrl") or "")
        if not checkout_url:
            raise PaymentGatewayError("PayOS không trả về liên kết thanh toán hợp lệ.")

        bank_bin = str(data.get("bin") or "").strip()
        account_number = str(data.get("accountNumber") or "").strip()
        account_name = str(data.get("accountName") or "").strip()
        transfer_desc = str(data.get("description") or description).strip()
        qr_code_data = str(data.get("qrCode") or "") or None
        returned_order_code = str(data.get("orderCode") or order_code)

        qr_code_url: str | None = None
        if bank_bin and account_number:
            qr_code_url = build_vietqr_image_url(
                bank_bin=bank_bin,
                account_number=account_number,
                amount_vnd=amount_vnd,
                description=transfer_desc,
                account_name=account_name,
            )

        instructions: dict[str, Any] = {
            "bank_bin": bank_bin or None,
            "bank_name": _resolve_vietqr_bank_name(bank_bin),
            "bank_account_number": account_number or None,
            "bank_account_name": account_name or None,
            "transfer_content": transfer_desc or None,
        }

        return PaymentCheckoutPayloadDTO(
            provider="PAYOS",
            checkout_url=checkout_url,
            qr_code_url=qr_code_url,
            is_mock_provider=False,
            qr_code_data=qr_code_data,
            provider_order_id=returned_order_code,
            payment_instructions=instructions,
        )

    async def cancel_checkout(
        self,
        *,
        provider_order_id: str,
        reason: str,
    ) -> None:
        """Best-effort cancellation of a pending PayOS payment link."""
        try:
            base_url, client_id, api_key, _ = self._require_credentials()
        except BillingUnavailableError:
            return

        headers = {
            "x-client-id": client_id,
            "x-api-key": api_key,
            "Content-Type": "application/json",
        }
        body = {"cancellationReason": (reason or "Cancelled by learner")[:255]}
        url = f"{base_url}/v2/payment-requests/{urllib.parse.quote(provider_order_id, safe='')}/cancel"

        try:
            if self._http_client is not None:
                resp = await self._http_client.post(
                    url,
                    json=body,
                    headers=headers,
                    timeout=_PAYOS_TIMEOUT_SECONDS,
                )
            else:
                async with httpx.AsyncClient(timeout=_PAYOS_TIMEOUT_SECONDS) as client:
                    resp = await client.post(url, json=body, headers=headers)
            if resp.status_code >= 400:
                _logger.warning(
                    "payos_cancel_checkout_non_2xx",
                    provider_order_id=provider_order_id,
                    status_code=resp.status_code,
                )
        except httpx.HTTPError as exc:
            _logger.warning(
                "payos_cancel_checkout_failed",
                provider_order_id=provider_order_id,
                error_type=type(exc).__name__,
            )

    async def query_payment_status(
        self,
        *,
        transaction_ref: str,
        provider_order_id: str | None,
    ) -> GatewayPaymentStatusDTO:
        """Query PayOS `GET /v2/payment-requests/{id}` and normalize the order status."""
        if not provider_order_id:
            raise PaymentGatewayError("Giao dịch chưa có mã đơn PayOS để đối soát.")
        base_url, client_id, api_key, _ = self._require_credentials()
        headers = {"x-client-id": client_id, "x-api-key": api_key}
        url = f"{base_url}/v2/payment-requests/{urllib.parse.quote(provider_order_id, safe='')}"
        try:
            if self._http_client is not None:
                resp = await self._http_client.get(
                    url, headers=headers, timeout=_PAYOS_TIMEOUT_SECONDS
                )
            else:
                async with httpx.AsyncClient(timeout=_PAYOS_TIMEOUT_SECONDS) as client:
                    resp = await client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            _logger.warning(
                "payos_query_status_http_error",
                transaction_ref=transaction_ref,
                error_type=type(exc).__name__,
            )
            raise PaymentGatewayError(
                "Không thể kết nối tới cổng thanh toán PayOS. Vui lòng thử lại sau."
            ) from exc
        if resp.status_code >= 400:
            raise PaymentGatewayError("Cổng thanh toán PayOS từ chối yêu cầu tra cứu giao dịch.")
        try:
            body = resp.json()
        except ValueError as exc:
            raise PaymentGatewayError("Phản hồi từ PayOS không phải JSON hợp lệ.") from exc
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, dict):
            raise PaymentGatewayError("PayOS không trả về dữ liệu đơn hàng.")

        raw_status = str(data.get("status") or "").upper()
        mapping: dict[str, GatewayPaymentStatus] = {
            "PAID": "PAID",
            "PENDING": "PENDING",
            "PROCESSING": "PENDING",
            "UNDERPAID": "PENDING",
            "CANCELLED": "CANCELLED",
            "EXPIRED": "EXPIRED",
            "FAILED": "FAILED",
        }
        status = mapping.get(raw_status)
        if status is None:
            raise PaymentGatewayError(
                f"Trạng thái PayOS không nhận diện được: {raw_status or '?'}."
            )
        txns = data.get("transactions")
        reference: str | None = None
        if isinstance(txns, list) and txns and isinstance(txns[0], dict):
            reference = str(txns[0].get("reference") or "") or None
        amount_paid = data.get("amountPaid")
        return GatewayPaymentStatusDTO(
            status=status,
            bank_ref_code=reference,
            amount_vnd=int(amount_paid)
            if isinstance(amount_paid, int) and amount_paid > 0
            else None,
            message=raw_status,
        )

    def verify_webhook(self, payload: dict[str, Any]) -> VerifiedGatewayEventDTO:
        """Verify PayOS v2 webhook HMAC-SHA256 signature and normalize into VerifiedGatewayEventDTO."""
        checksum_key = (self._settings.payos_checksum_key or "").strip()
        if not checksum_key:
            raise BillingUnavailableError("Khóa xác thực cổng thanh toán PayOS chưa được cấu hình.")

        if not isinstance(payload, dict):
            raise InvalidWebhookPayloadError("Dữ liệu thông báo PayOS không hợp lệ.")

        data = payload.get("data")
        provided_signature = payload.get("signature")
        if not isinstance(data, dict) or not isinstance(provided_signature, str):
            raise InvalidWebhookPayloadError(
                "Thiếu dữ liệu hoặc chữ ký xác thực trong thông báo PayOS."
            )

        cleaned_sig = provided_signature.strip().lower()
        if not cleaned_sig:
            raise InvalidWebhookPayloadError("Chữ ký webhook PayOS rỗng.")

        expected_sig = compute_payos_webhook_signature(data, checksum_key)
        if not hmac.compare_digest(expected_sig, cleaned_sig):
            raise InvalidWebhookPayloadError("Chữ ký webhook PayOS không hợp lệ.")

        order_code_raw = data.get("orderCode")
        order_code_str = str(order_code_raw) if order_code_raw is not None else None
        description = str(data.get("description") or "")
        account_number = str(data.get("accountNumber") or "")

        # Detect PayOS Merchant Portal webhook URL connectivity verification ping
        is_test_ping = order_code_str == "123" and (
            description == "VQRIO123" or account_number == "12345678"
        )
        try:
            amount_vnd = int(data.get("amount", 0) or 0)
        except (TypeError, ValueError) as exc:
            raise InvalidWebhookPayloadError("Số tiền trong webhook PayOS không hợp lệ.") from exc

        currency = str(data.get("currency") or "VND").strip().upper() or "VND"
        top_code = str(payload.get("code") or "")
        data_code = str(data.get("code") or top_code)
        success_flag = payload.get("success")

        outcome: PaymentOutcome
        failure_reason: str | None = None
        if top_code == "00" and data_code == "00" and success_flag is not False:
            outcome = "PAID"
        else:
            outcome = "FAILED"
            desc = str(data.get("desc") or payload.get("desc") or "PAYOS_PAYMENT_FAILED")
            failure_reason = f"PAYOS_{data_code or top_code}: {desc}"[:255]

        reference = str(data.get("reference") or "").strip() or None
        return VerifiedGatewayEventDTO(
            provider="PAYOS",
            transaction_ref=None,
            provider_order_id=order_code_str,
            provider_txn_id=reference,
            outcome=outcome,
            amount_vnd=amount_vnd,
            currency=currency,
            failure_reason=failure_reason,
            is_test_ping=is_test_ping,
        )

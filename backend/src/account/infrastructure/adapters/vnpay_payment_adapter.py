"""Production VNPay Payment Gateway v2.1.0 Adapter (https://pay.vnpay.vn/vpcpay.html)."""

from __future__ import annotations

import hashlib
import hmac
import urllib.parse
from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from src.account.application.dtos.billing import (
    PaymentMethod,
    PaymentOutcome,
    PlanCode,
    VerifiedGatewayEventDTO,
)
from src.account.application.ports.payment_ports import (
    GatewayPaymentStatusDTO,
    PaymentCheckoutPayloadDTO,
    PaymentGatewayPort,
)
from src.account.domain.exceptions.billing import (
    BillingUnavailableError,
    InvalidWebhookPayloadError,
)
from src.shared_kernel.config import Settings

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
_VNPAY_DATE_FORMAT = "%Y%m%d%H%M%S"


def build_vnpay_hash_data(params: Mapping[str, str]) -> str:
    """Build VNPay v2.1.0 sorted query string using quote_plus encoding."""
    filtered_keys = sorted(
        k
        for k, v in params.items()
        if k not in ("vnp_SecureHash", "vnp_SecureHashType") and v is not None and v != ""
    )
    return "&".join(
        f"{urllib.parse.quote_plus(k)}={urllib.parse.quote_plus(str(params[k]))}"
        for k in filtered_keys
    )


def compute_vnpay_signature(params: Mapping[str, str], hash_secret: str) -> str:
    """Compute VNPay v2.1.0 HMAC-SHA512 hex digest."""
    hash_data = build_vnpay_hash_data(params)
    return hmac.new(
        hash_secret.encode("utf-8"),
        hash_data.encode("utf-8"),
        hashlib.sha512,
    ).hexdigest()


class VNPayPaymentAdapter(PaymentGatewayPort):
    """Production VNPay v2.1.0 redirect URL signer and IPN verifier."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def provider_name(self) -> str:
        return "VNPAY"

    def _require_credentials(self) -> tuple[str, str, str]:
        payment_url = (
            self._settings.vnpay_payment_url or "https://pay.vnpay.vn/vpcpay.html"
        ).strip()
        tmn_code = (self._settings.vnpay_tmn_code or "").strip()
        hash_secret = (self._settings.vnpay_hash_secret or "").strip()
        if not (tmn_code and hash_secret):
            raise BillingUnavailableError(
                "Cổng thanh toán VNPay chưa được cấu hình đầy đủ thông tin kết nối."
            )
        return payment_url, tmn_code, hash_secret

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
        del transaction_id, payment_method, cancel_url, ipn_url
        payment_url, tmn_code, hash_secret = self._require_credentials()
        effective_now = now or datetime.now(UTC)

        create_date = effective_now.astimezone(_VN_TZ).strftime(_VNPAY_DATE_FORMAT)
        expire_date = expires_at.astimezone(_VN_TZ).strftime(_VNPAY_DATE_FORMAT)
        safe_ip = (client_ip or "127.0.0.1").split(",")[0].strip() or "127.0.0.1"

        params: dict[str, str] = {
            "vnp_Version": "2.1.0",
            "vnp_Command": "pay",
            "vnp_TmnCode": tmn_code,
            "vnp_Amount": str(amount_vnd * 100),
            "vnp_CurrCode": "VND",
            "vnp_TxnRef": transaction_ref,
            "vnp_OrderInfo": f"Thanh toan FocusFlow {plan_code} {transaction_ref}",
            "vnp_OrderType": "other",
            "vnp_Locale": "vn",
            "vnp_ReturnUrl": return_url,
            "vnp_IpAddr": safe_ip,
            "vnp_CreateDate": create_date,
            "vnp_ExpireDate": expire_date,
        }
        query_string = build_vnpay_hash_data(params)
        secure_hash = hmac.new(
            hash_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha512,
        ).hexdigest()
        checkout_url = f"{payment_url}?{query_string}&vnp_SecureHash={secure_hash}"

        return PaymentCheckoutPayloadDTO(
            provider="VNPAY",
            checkout_url=checkout_url,
            qr_code_url=None,
            is_mock_provider=False,
            qr_code_data=None,
            provider_order_id=transaction_ref,
            payment_instructions={"transfer_content": transaction_ref},
        )

    async def cancel_checkout(
        self,
        *,
        provider_order_id: str,
        reason: str,
    ) -> None:
        """VNPay redirect sessions auto-expire at vnp_ExpireDate; remote cancel is a no-op."""
        del provider_order_id, reason
        return None

    async def query_payment_status(
        self,
        *,
        transaction_ref: str,
        provider_order_id: str | None,
    ) -> GatewayPaymentStatusDTO:
        """VNPay querydr API is not configured here; admin must reconcile manually."""
        del transaction_ref, provider_order_id
        return GatewayPaymentStatusDTO(
            status="UNSUPPORTED",
            message="VNPay chưa hỗ trợ tra cứu trạng thái tự động; hãy đối soát thủ công.",
        )

    def verify_ipn(self, query_params: Mapping[str, str]) -> VerifiedGatewayEventDTO:
        """Verify VNPay v2.1.0 IPN HMAC-SHA512 checksum and normalize into VerifiedGatewayEventDTO."""
        _, tmn_code, hash_secret = self._require_credentials()
        provided_hash = (query_params.get("vnp_SecureHash") or "").strip().lower()
        if not provided_hash:
            raise InvalidWebhookPayloadError("INVALID_CHECKSUM: Thiếu vnp_SecureHash.")

        expected_hash = compute_vnpay_signature(query_params, hash_secret).lower()
        if not hmac.compare_digest(expected_hash, provided_hash):
            raise InvalidWebhookPayloadError("INVALID_CHECKSUM: Chữ ký VNPay không hợp lệ.")

        received_tmn = (query_params.get("vnp_TmnCode") or "").strip()
        if received_tmn and received_tmn != tmn_code:
            raise InvalidWebhookPayloadError("INVALID_TMN_CODE: vnp_TmnCode không khớp cấu hình.")

        raw_amount_str = (query_params.get("vnp_Amount") or "").strip()
        try:
            raw_amount = int(raw_amount_str)
        except ValueError as exc:
            raise InvalidWebhookPayloadError("INVALID_AMOUNT: vnp_Amount không hợp lệ.") from exc

        if raw_amount <= 0 or raw_amount % 100 != 0:
            raise InvalidWebhookPayloadError(
                "INVALID_AMOUNT: vnp_Amount phải là bội số dương của 100."
            )
        amount_vnd = raw_amount // 100

        txn_ref = (query_params.get("vnp_TxnRef") or "").strip() or None
        txn_no = (query_params.get("vnp_TransactionNo") or "").strip() or None
        resp_code = (query_params.get("vnp_ResponseCode") or "").strip()
        txn_status = (query_params.get("vnp_TransactionStatus") or "").strip()

        outcome: PaymentOutcome
        failure_reason: str | None = None
        if resp_code == "00" and txn_status == "00":
            outcome = "PAID"
        elif resp_code == "24":
            outcome = "CANCELLED"
            failure_reason = f"VNPAY_CANCELLED_RC_{resp_code}_TS_{txn_status}"[:255]
        else:
            outcome = "FAILED"
            failure_reason = f"VNPAY_RC_{resp_code}_TS_{txn_status}"[:255]

        return VerifiedGatewayEventDTO(
            provider="VNPAY",
            transaction_ref=txn_ref,
            provider_order_id=txn_ref,
            provider_txn_id=txn_no,
            outcome=outcome,
            amount_vnd=amount_vnd,
            currency="VND",
            failure_reason=failure_reason,
            is_test_ping=False,
        )

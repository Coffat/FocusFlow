"""Fail-closed local-mock PaymentGatewayPort adapter for dev/test/CI isolation."""

from __future__ import annotations

import urllib.parse
from datetime import datetime
from typing import Any
from uuid import UUID

from src.account.application.dtos.billing import PaymentMethod, PlanCode
from src.account.application.ports.payment_ports import (
    GatewayPaymentStatusDTO,
    PaymentCheckoutPayloadDTO,
    PaymentGatewayPort,
)
from src.account.domain.exceptions.billing import BillingUnavailableError
from src.shared_kernel.config import Settings, resolve_billing_capabilities


def is_local_mock_billing_allowed(settings: Settings) -> bool:
    """Return True ONLY when PAID_ENABLED + local_mock inside dev/test/local environments."""
    capabilities = resolve_billing_capabilities(settings)
    return capabilities.mock_confirm_enabled and capabilities.provider == "local_mock"


class LocalMockPaymentAdapter(PaymentGatewayPort):
    """Fail-closed PaymentGatewayPort adapter for FocusFlow dev/test/CI environments.

    Mock vs. Live Boundary:
    - In FREE_BETA: fails closed across all environments with `BillingUnavailableError` (HTTP 503).
    - In PAID_ENABLED + dev/test/local with `PAYMENT_PROVIDER=local_mock`: returns deterministic
      mock payloads for VIETQR, MOMO, and VNPAY without making external network calls.
    - Outside dev/test/local: fails closed with `BillingUnavailableError` (HTTP 503).
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def provider_name(self) -> str:
        return "MOCK"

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
        del plan_code, expires_at, return_url, cancel_url, ipn_url, client_ip, now
        capabilities = resolve_billing_capabilities(self._settings)
        if not (capabilities.checkout_enabled and capabilities.provider == "local_mock"):
            raise BillingUnavailableError(
                capabilities.unavailable_reason
                or "Cổng thanh toán hiện chưa sẵn sàng trong môi trường này."
            )

        frontend_base = (self._settings.frontend_url or "http://localhost:3000").rstrip("/")
        safe_ref = urllib.parse.quote(transaction_ref, safe="")

        if payment_method == "MOMO":
            checkout_url = (
                f"{frontend_base}/billing/result?ref={safe_ref}"
                f"&mock_method=MOMO&mock_tx={transaction_id}"
            )
            qr_code_url = (
                f"https://img.vietqr.io/image/970422-FOCUSFLOWMOMO-compact2.png"
                f"?amount={amount_vnd}&addInfo={safe_ref}"
            )
            instructions: dict[str, Any] = {
                "deeplink": f"momo://app?action=payWithApp&mock_tx={transaction_id}",
                "transfer_content": transaction_ref,
            }
            return PaymentCheckoutPayloadDTO(
                provider="MOCK",
                checkout_url=checkout_url,
                qr_code_url=qr_code_url,
                is_mock_provider=True,
                qr_code_data=f"MOCK-MOMO-{transaction_ref}",
                provider_order_id=f"MOCK-MOMO-{transaction_id.hex[:12].upper()}",
                payment_instructions=instructions,
            )

        if payment_method == "VNPAY":
            checkout_url = (
                f"{frontend_base}/billing/result?ref={safe_ref}"
                f"&mock_method=VNPAY&mock_tx={transaction_id}"
            )
            return PaymentCheckoutPayloadDTO(
                provider="MOCK",
                checkout_url=checkout_url,
                qr_code_url=None,
                is_mock_provider=True,
                qr_code_data=None,
                provider_order_id=transaction_ref,
                payment_instructions={"transfer_content": transaction_ref},
            )

        # Default: VIETQR mock
        checkout_url = f"{frontend_base}/checkout?mock_tx={transaction_id}"
        qr_code_url = (
            f"https://img.vietqr.io/image/970422-FOCUSFLOWMOCK-compact2.png"
            f"?amount={amount_vnd}&addInfo={safe_ref}"
        )
        vietqr_instructions: dict[str, Any] = {
            "bank_bin": "970422",
            "bank_name": "MB Bank (Mock)",
            "bank_account_number": "FOCUSFLOWMOCK",
            "bank_account_name": "FOCUSFLOW DEV MOCK",
            "transfer_content": transaction_ref,
        }
        return PaymentCheckoutPayloadDTO(
            provider="MOCK",
            checkout_url=checkout_url,
            qr_code_url=qr_code_url,
            is_mock_provider=True,
            qr_code_data=f"000201010212MOCK{transaction_ref}",
            provider_order_id=f"MOCK-VIETQR-{transaction_id.hex[:12].upper()}",
            payment_instructions=vietqr_instructions,
        )

    async def cancel_checkout(
        self,
        *,
        provider_order_id: str,
        reason: str,
    ) -> None:
        del provider_order_id, reason
        return None

    async def query_payment_status(
        self,
        *,
        transaction_ref: str,
        provider_order_id: str | None,
    ) -> GatewayPaymentStatusDTO:
        """Offline/demo only: mock gateway reports the order as PAID."""
        del provider_order_id
        return GatewayPaymentStatusDTO(status="PAID", bank_ref_code=f"MOCK-{transaction_ref}"[:100])

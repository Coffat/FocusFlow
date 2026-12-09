"""Deterministic test stubs for PaymentGatewayPort and PaymentGatewayRegistryPort."""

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
    PaymentGatewayRegistryPort,
)

_METHOD_TO_PROVIDER: dict[PaymentMethod, str] = {
    "VIETQR": "PAYOS",
    "MOMO": "MOMO",
    "VNPAY": "VNPAY",
}


class FakePaymentGateway(PaymentGatewayPort):
    """In-memory PaymentGatewayPort stub for unit and integration tests."""

    def __init__(self, *, payment_method: PaymentMethod = "VIETQR") -> None:
        self._payment_method = payment_method
        self._provider = _METHOD_TO_PROVIDER[payment_method]
        self.cancelled_orders: list[tuple[str, str]] = []

    @property
    def provider_name(self) -> str:
        return self._provider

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
        safe_ref = urllib.parse.quote(transaction_ref, safe="")
        provider = _METHOD_TO_PROVIDER[payment_method]

        if payment_method == "MOMO":
            return PaymentCheckoutPayloadDTO(
                provider=provider,
                checkout_url=f"https://payment.test/momo?ref={safe_ref}&tx={transaction_id}",
                qr_code_url=f"https://qr.test/momo.png?amount={amount_vnd}&ref={safe_ref}",
                is_mock_provider=False,
                qr_code_data=f"STUB-MOMO-{transaction_ref}",
                provider_order_id=f"STUB-MOMO-{transaction_id.hex[:12].upper()}",
                payment_instructions={
                    "deeplink": f"momo://app?action=payWithApp&tx={transaction_id}",
                    "transfer_content": transaction_ref,
                },
            )

        if payment_method == "VNPAY":
            return PaymentCheckoutPayloadDTO(
                provider=provider,
                checkout_url=f"https://payment.test/vnpay?ref={safe_ref}&tx={transaction_id}",
                qr_code_url=None,
                is_mock_provider=False,
                qr_code_data=None,
                provider_order_id=transaction_ref,
                payment_instructions={"transfer_content": transaction_ref},
            )

        vietqr_instructions: dict[str, Any] = {
            "bank_bin": "970422",
            "bank_name": "MB Bank",
            "bank_account_number": "FOCUSFLOWTEST",
            "bank_account_name": "FOCUSFLOW TEST",
            "transfer_content": transaction_ref,
        }
        return PaymentCheckoutPayloadDTO(
            provider=provider,
            checkout_url=f"https://payment.test/payos?tx={transaction_id}",
            qr_code_url=f"https://qr.test/vietqr.png?amount={amount_vnd}&ref={safe_ref}",
            is_mock_provider=False,
            qr_code_data=f"000201010212TEST{transaction_ref}",
            provider_order_id=f"STUB-PAYOS-{transaction_id.hex[:12].upper()}",
            payment_instructions=vietqr_instructions,
        )

    async def cancel_checkout(
        self,
        *,
        provider_order_id: str,
        reason: str,
    ) -> None:
        self.cancelled_orders.append((provider_order_id, reason))

    async def query_payment_status(
        self,
        *,
        transaction_ref: str,
        provider_order_id: str | None,
    ) -> GatewayPaymentStatusDTO:
        del provider_order_id
        return GatewayPaymentStatusDTO(status="PAID", bank_ref_code=f"TEST-{transaction_ref}"[:100])


class FakePaymentGatewayRegistry(PaymentGatewayRegistryPort):
    """Registry returning FakePaymentGateway instances for tests."""

    def __init__(self) -> None:
        self._by_method: dict[PaymentMethod, FakePaymentGateway] = {
            "VIETQR": FakePaymentGateway(payment_method="VIETQR"),
            "MOMO": FakePaymentGateway(payment_method="MOMO"),
            "VNPAY": FakePaymentGateway(payment_method="VNPAY"),
        }

    def get_gateway(self, method: PaymentMethod) -> PaymentGatewayPort:
        return self._by_method[method]

    def get_gateway_by_provider(self, gateway_provider: str) -> PaymentGatewayPort | None:
        normalized = (gateway_provider or "").strip().upper()
        for gw in self._by_method.values():
            if gw.provider_name == normalized:
                return gw
        return None

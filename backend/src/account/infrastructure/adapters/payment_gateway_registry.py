"""Configured PaymentGatewayRegistry mapping PaymentMethod -> live or mock PaymentGatewayPort."""

from __future__ import annotations

import httpx

from src.account.application.dtos.billing import PaymentMethod
from src.account.application.ports.payment_ports import (
    PaymentGatewayPort,
    PaymentGatewayRegistryPort,
)
from src.account.domain.exceptions.billing import (
    BillingUnavailableError,
    PaymentMethodUnavailableError,
)
from src.account.infrastructure.adapters.momo_payment_adapter import MoMoPaymentAdapter
from src.account.infrastructure.adapters.payment_provider_adapter import LocalMockPaymentAdapter
from src.account.infrastructure.adapters.payos_payment_adapter import PayOSPaymentAdapter
from src.account.infrastructure.adapters.vnpay_payment_adapter import VNPayPaymentAdapter
from src.shared_kernel.config import Settings, resolve_billing_capabilities


class ConfiguredPaymentGatewayRegistry(PaymentGatewayRegistryPort):
    """Fail-closed registry resolving a payment method to its configured production/mock adapter."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client

    def get_gateway(self, method: PaymentMethod) -> PaymentGatewayPort:
        capabilities = resolve_billing_capabilities(self._settings)
        if not capabilities.checkout_enabled:
            raise BillingUnavailableError(
                capabilities.unavailable_reason
                or "Cổng thanh toán hiện chưa sẵn sàng trong môi trường này."
            )

        method_cap = next((m for m in capabilities.methods if m.method == method), None)
        if method_cap is None or not method_cap.enabled:
            raise PaymentMethodUnavailableError(
                (method_cap.disabled_reason if method_cap is not None else None)
                or f"Phương thức thanh toán {method} hiện chưa khả dụng."
            )

        if method_cap.is_mock:
            return LocalMockPaymentAdapter(self._settings)

        if method == "VIETQR":
            return PayOSPaymentAdapter(self._settings, http_client=self._http_client)
        if method == "MOMO":
            return MoMoPaymentAdapter(self._settings, http_client=self._http_client)
        if method == "VNPAY":
            return VNPayPaymentAdapter(self._settings)

        raise PaymentMethodUnavailableError(f"Phương thức thanh toán không được hỗ trợ: {method}")

    def get_gateway_by_provider(self, gateway_provider: str) -> PaymentGatewayPort | None:
        normalized = (gateway_provider or "").strip().upper()
        if normalized == "PAYOS":
            return PayOSPaymentAdapter(self._settings, http_client=self._http_client)
        if normalized == "MOMO":
            return MoMoPaymentAdapter(self._settings, http_client=self._http_client)
        if normalized == "VNPAY":
            return VNPayPaymentAdapter(self._settings)
        if normalized == "MOCK":
            return LocalMockPaymentAdapter(self._settings)
        return None

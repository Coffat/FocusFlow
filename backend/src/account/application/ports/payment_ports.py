from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from src.account.application.dtos.billing import PaymentMethod, PlanCode
from src.account.domain.models.payment_transaction import PaymentTransaction


@dataclass(frozen=True, slots=True)
class AdminPaymentTransactionRowDTO:
    """Admin-facing joined snapshot of a payment transaction with learner metadata."""

    transaction: PaymentTransaction
    user_email: str | None = None
    user_full_name: str | None = None


@dataclass(frozen=True, slots=True)
class AdminBillingSummaryRecordDTO:
    """Aggregate billing counters returned by PaymentTransactionRepositoryPort."""

    total_paid_vnd: int
    paid_count: int
    pending_count: int
    expired_count: int
    failed_count: int
    cancelled_count: int
    late_reconciled_count: int
    manual_reconciled_count: int


@dataclass(frozen=True, slots=True)
class PaymentCheckoutPayloadDTO:
    """Checkout details returned by a PaymentGatewayPort implementation."""

    provider: str
    checkout_url: str
    qr_code_url: str | None = None
    qr_code_data: str | None = None
    provider_order_id: str | None = None
    payment_instructions: dict[str, Any] | None = None


class PaymentTransactionRepositoryPort(Protocol):
    """Driven port for `payment_transactions` persistence in Account context."""

    async def find_recent_pending(
        self,
        *,
        user_id: UUID,
        amount_vnd: int,
        since: datetime,
    ) -> PaymentTransaction | None: ...

    async def find_active_pending_for_user_for_update(
        self,
        user_id: UUID,
    ) -> list[PaymentTransaction]: ...

    async def has_pending_for_user(self, user_id: UUID) -> bool: ...

    async def find_by_id(self, transaction_id: UUID) -> PaymentTransaction | None: ...

    async def find_by_id_for_update(self, transaction_id: UUID) -> PaymentTransaction | None: ...

    async def find_by_ref(self, transaction_ref: str) -> PaymentTransaction | None: ...

    async def find_by_ref_for_update(self, transaction_ref: str) -> PaymentTransaction | None: ...

    async def find_by_provider_order_id_for_update(
        self,
        *,
        gateway_provider: str,
        provider_order_id: str,
    ) -> PaymentTransaction | None: ...

    async def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int = 50,
    ) -> list[PaymentTransaction]: ...

    async def add(self, transaction: PaymentTransaction) -> None: ...

    async def save(self, transaction: PaymentTransaction) -> None: ...

    async def list_overdue_pending_for_update(
        self,
        *,
        now: datetime,
        limit: int = 100,
    ) -> list[PaymentTransaction]: ...

    async def list_all_for_admin(
        self,
        *,
        status: str | None = None,
        payment_method: str | None = None,
        search: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AdminPaymentTransactionRowDTO], int]: ...

    async def get_admin_billing_summary(
        self,
        *,
        status: str | None = None,
        payment_method: str | None = None,
        search: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
    ) -> AdminBillingSummaryRecordDTO: ...


GatewayPaymentStatus = Literal["PAID", "PENDING", "FAILED", "CANCELLED", "EXPIRED", "UNSUPPORTED"]


@dataclass(frozen=True, slots=True)
class GatewayPaymentStatusDTO:
    """Normalized order status returned by a gateway status query (UC-27)."""

    status: GatewayPaymentStatus
    bank_ref_code: str | None = None
    provider_txn_id: str | None = None
    amount_vnd: int | None = None
    message: str | None = None


class PaymentGatewayPort(Protocol):
    """Async driven port for external payment gateways."""

    @property
    def provider_name(self) -> str: ...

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
    ) -> PaymentCheckoutPayloadDTO: ...

    async def cancel_checkout(
        self,
        *,
        provider_order_id: str,
        reason: str,
    ) -> None: ...

    async def query_payment_status(
        self,
        *,
        transaction_ref: str,
        provider_order_id: str | None,
    ) -> GatewayPaymentStatusDTO: ...


class PaymentGatewayRegistryPort(Protocol):
    """Driven port resolving a requested PaymentMethod to its active PaymentGatewayPort."""

    def get_gateway(self, method: PaymentMethod) -> PaymentGatewayPort: ...

    def get_gateway_by_provider(self, gateway_provider: str) -> PaymentGatewayPort | None: ...

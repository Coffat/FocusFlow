from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

PlanCode = Literal["PREMIUM_MONTHLY", "PREMIUM_YEARLY"]
BillingReleaseMode = Literal["FREE_BETA", "PAID_ENABLED"]
PaymentMethod = Literal["VIETQR"]
PaymentOutcome = Literal["PAID", "PENDING", "FAILED", "CANCELLED", "EXPIRED"]
GatewayProviderCode = Literal["PAYOS"]


class BillingPlanDTO(BaseModel):
    """Server-owned subscription plan pricing and entitlement catalog."""

    plan_code: PlanCode
    name: str
    amount_vnd: int
    currency: str
    billing_cycle: Literal["MONTHLY", "YEARLY"]
    duration_days: int = 30
    ai_monthly_limit: int
    max_active_roadmaps: int
    features: list[str] = Field(default_factory=list)


class PaymentMethodConfigDTO(BaseModel):
    """Public capability metadata for a single payment method."""

    method: PaymentMethod
    provider: str
    enabled: bool
    display_name: str
    description: str
    disabled_reason: str | None = None


class PaymentInstructionsDTO(BaseModel):
    """Non-sensitive learner-facing payment instructions (bank transfer / wallet deeplink)."""

    bank_bin: str | None = None
    bank_name: str | None = None
    bank_account_number: str | None = None
    bank_account_name: str | None = None
    transfer_content: str | None = None
    deeplink: str | None = None


class BillingConfigResponseDTO(BaseModel):
    """Public server-owned billing release mode and capability response."""

    release_mode: BillingReleaseMode
    checkout_enabled: bool
    provider: str
    status_message: str
    plans: list[BillingPlanDTO]
    available_methods: list[PaymentMethodConfigDTO] = Field(default_factory=list)


class CreateCheckoutRequestDTO(BaseModel):
    """Request payload to initiate a subscription checkout session."""

    plan_code: PlanCode
    payment_method: PaymentMethod = "VIETQR"


class CheckoutResponseDTO(BaseModel):
    """Response returned when initiating or reusing an active PENDING checkout."""

    transaction_id: UUID
    transaction_ref: str
    plan_code: str
    payment_method: PaymentMethod = "VIETQR"
    amount_vnd: int
    currency: str = "VND"
    status: str
    provider: str
    gateway_provider: str | None = None
    checkout_url: str
    qr_code_url: str | None = None
    qr_code_data: str | None = None
    payment_instructions: PaymentInstructionsDTO | None = None
    expires_at: datetime
    reused_pending: bool = False


class PaymentTransactionDTO(BaseModel):
    """Historical or pending payment transaction item for the authenticated learner."""

    id: UUID
    transaction_ref: str
    plan_code: str
    payment_method: PaymentMethod = "VIETQR"
    amount_vnd: int
    currency: str
    status: str
    provider: str
    checkout_url: str | None = None
    qr_code_url: str | None = None
    qr_code_data: str | None = None
    payment_instructions: PaymentInstructionsDTO | None = None
    expires_at: datetime | None = None
    webhook_signature_verified: bool
    late_payment_reconciled: bool = False
    manual_reconciled: bool = False
    failure_reason: str | None = None
    provider_txn_id: str | None = None
    paid_at: datetime | None = None
    created_at: datetime


class BillingWebhookRequestDTO(BaseModel):
    """Incoming payment gateway webhook payload (verified via X-Webhook-Signature + X-Webhook-Timestamp)."""

    event_id: str | None = None
    event_type: str
    transaction_id: UUID | None = None
    provider_txn_id: str | None = None
    transaction_ref: str | None = None
    status: str
    amount_vnd: int
    currency: str
    user_id: UUID | None = None


class BillingWebhookResponseDTO(BaseModel):
    """Idempotent webhook settlement acknowledgement."""

    status: str
    transaction_id: UUID
    already_processed: bool


class VerifiedGatewayEventDTO(BaseModel):
    """Normalized, cryptographically verified webhook/IPN event from a live payment gateway."""

    provider: GatewayProviderCode
    transaction_ref: str | None = None
    provider_order_id: str | None = None
    provider_txn_id: str | None = None
    outcome: PaymentOutcome
    amount_vnd: int
    currency: str = "VND"
    failure_reason: str | None = None
    is_test_ping: bool = False


class AdminReconcileRequestDTO(BaseModel):
    """Request payload for manual admin reconciliation of PENDING/EXPIRED/FAILED/CANCELLED payments (UC-27)."""

    bank_ref_code: str = Field(min_length=2, max_length=100)
    reason: str = Field(min_length=3, max_length=1000)


class AdminBillingSummaryDTO(BaseModel):
    """Aggregate billing & reconciliation KPIs for Admin Dashboard (UC-27)."""

    total_paid_vnd: int
    paid_count: int
    pending_count: int
    expired_count: int
    failed_count: int
    cancelled_count: int
    late_reconciled_count: int
    manual_reconciled_count: int


class AdminBillingTransactionDTO(PaymentTransactionDTO):
    """Admin view of a payment transaction including learner identity and reconciliation trail."""

    user_id: UUID
    user_email: str | None = None
    user_full_name: str | None = None
    provider_order_id: str | None = None
    bank_ref_code: str | None = None
    reconciliation_reason: str | None = None
    reconciled_by_admin_id: UUID | None = None
    reconciled_at: datetime | None = None


class AdminBillingTransactionListDTO(BaseModel):
    """Paginated list of billing transactions plus aggregate summary for Admin Portal."""

    items: list[AdminBillingTransactionDTO]
    total: int
    summary: AdminBillingSummaryDTO
    supported_methods: list[str] = Field(default_factory=list)


class AdminGatewayReconcileRequestDTO(BaseModel):
    """Admin request to reconcile a transaction against the Payment Gateway (UC-27)."""

    reason: str = Field(min_length=3, max_length=1000)


class AdminGatewayReconcileResultDTO(BaseModel):
    """Outcome of a gateway-driven reconciliation."""

    outcome: Literal["SETTLED", "SYNCED", "UNCHANGED", "UNSUPPORTED"]
    gateway_status: str
    message: str | None = None
    transaction: PaymentTransactionDTO

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from src.account.application.use_cases.admin_plans import BillingCatalogPort
from uuid import UUID

import structlog
from uuid6 import uuid7

from src.account.application.dtos.billing import (
    BillingPlanDTO,
    BillingWebhookResponseDTO,
    CheckoutResponseDTO,
    CreateCheckoutRequestDTO,
    PaymentInstructionsDTO,
    PaymentMethod,
    PaymentTransactionDTO,
    VerifiedGatewayEventDTO,
)
from src.account.application.ports.payment_ports import (
    PaymentGatewayRegistryPort,
    PaymentTransactionRecordDTO,
    PaymentTransactionRepositoryPort,
)
from src.account.application.ports.user_repository_port import UserRepositoryPort
from src.account.domain.exceptions.billing import (
    BillingUnavailableError,
    InvalidPaymentPlanError,
    InvalidPaymentStateTransitionError,
    InvalidWebhookPayloadError,
    PaymentMethodUnavailableError,
    PaymentTransactionNotFoundError,
)
from src.account.domain.services.payment_policy import (
    PLAN_DURATION_DAYS,
    compute_extended_premium_expiry,
    validate_payment_amount,
    validate_settlement_transition,
)
from src.account.public_api import PaymentFailedEvent, UserUpgradedToPremiumEvent
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.config import Settings, resolve_billing_capabilities

_logger = structlog.get_logger(__name__)

FREE_MONTHLY_AI_QUOTA = 30
PREMIUM_MONTHLY_AI_QUOTA = 300
FREE_MAX_ACTIVE_ROADMAPS = 3
PREMIUM_MAX_ACTIVE_ROADMAPS = 15

BILLING_PLANS: tuple[BillingPlanDTO, ...] = (
    BillingPlanDTO(
        plan_code="PREMIUM_MONTHLY",
        name="Premium Hàng Tháng",
        amount_vnd=99_000,
        currency="VND",
        billing_cycle="MONTHLY",
        duration_days=PLAN_DURATION_DAYS["PREMIUM_MONTHLY"],
        ai_monthly_limit=PREMIUM_MONTHLY_AI_QUOTA,
        max_active_roadmaps=PREMIUM_MAX_ACTIVE_ROADMAPS,
    ),
    BillingPlanDTO(
        plan_code="PREMIUM_YEARLY",
        name="Premium Hàng Năm",
        amount_vnd=990_000,
        currency="VND",
        billing_cycle="YEARLY",
        duration_days=PLAN_DURATION_DAYS["PREMIUM_YEARLY"],
        ai_monthly_limit=PREMIUM_MONTHLY_AI_QUOTA,
        max_active_roadmaps=PREMIUM_MAX_ACTIVE_ROADMAPS,
    ),
)

PLAN_PRICING_VND: dict[str, int] = {plan.plan_code: plan.amount_vnd for plan in BILLING_PLANS}
_PLAN_REF_PREFIX: dict[str, str] = {
    "PREMIUM_MONTHLY": "FF-PM-",
    "PREMIUM_YEARLY": "FF-PY-",
}
_METHOD_WEBHOOK_SLUG: dict[PaymentMethod, str] = {
    "VIETQR": "payos",
}
PENDING_CHECKOUT_TTL = timedelta(minutes=15)
ALLOWED_SETTLEMENT_EVENT_TYPES: frozenset[str] = frozenset(
    {"payment.succeeded", "payment_succeeded", "paid"}
)


def infer_plan_code(transaction_ref: str, amount_vnd: int) -> str:
    if transaction_ref.startswith("FF-PY-") or amount_vnd >= PLAN_PRICING_VND["PREMIUM_YEARLY"]:
        return "PREMIUM_YEARLY"
    return "PREMIUM_MONTHLY"


def normalize_payment_method(raw: str | None) -> PaymentMethod:
    del raw
    return "VIETQR"


def parse_payment_instructions(raw: dict[str, Any] | None) -> PaymentInstructionsDTO | None:
    if not isinstance(raw, dict):
        return None
    if not any(v is not None and v != "" for v in raw.values()):
        return None
    return PaymentInstructionsDTO.model_validate(raw)


def build_payment_failed_event(
    record: PaymentTransactionRecordDTO,
    *,
    status: Literal["FAILED", "CANCELLED", "EXPIRED"],
    failure_reason: str | None = None,
) -> PaymentFailedEvent:
    plan_code = record.plan_code or infer_plan_code(record.transaction_ref, record.amount_vnd)
    return PaymentFailedEvent(
        aggregate_type="PaymentTransaction",
        aggregate_id=record.id,
        user_id=record.user_id,
        transaction_id=record.id,
        transaction_ref=record.transaction_ref,
        plan_code=plan_code,
        amount_vnd=record.amount_vnd,
        status=status,
        failure_reason=failure_reason if failure_reason is not None else record.failure_reason,
    )


def to_transaction_dto(rec: PaymentTransactionRecordDTO) -> PaymentTransactionDTO:
    plan_code = rec.plan_code or infer_plan_code(rec.transaction_ref, rec.amount_vnd)
    return PaymentTransactionDTO(
        id=rec.id,
        transaction_ref=rec.transaction_ref,
        plan_code=plan_code,
        payment_method=normalize_payment_method(rec.payment_method),
        amount_vnd=rec.amount_vnd,
        currency=rec.currency,
        status=rec.status,
        provider=rec.gateway_provider,
        checkout_url=rec.checkout_url,
        qr_code_url=rec.qr_code_url,
        qr_code_data=rec.qr_code_data,
        payment_instructions=parse_payment_instructions(rec.payment_instructions),
        expires_at=rec.expires_at or (rec.created_at + PENDING_CHECKOUT_TTL),
        webhook_signature_verified=rec.webhook_signature_verified,
        late_payment_reconciled=rec.late_payment_reconciled,
        manual_reconciled=rec.manual_reconciled,
        failure_reason=rec.failure_reason,
        provider_txn_id=rec.provider_txn_id,
        paid_at=rec.paid_at,
        created_at=rec.created_at,
    )


class CreateBillingCheckoutUseCase:
    """Create or reuse a 15-minute PENDING VietQR (PayOS) checkout transaction (UC-04/05, BR-PAY-02)."""

    def __init__(
        self,
        *,
        payment_repo: PaymentTransactionRepositoryPort,
        gateway_registry: PaymentGatewayRegistryPort,
        uow: AsyncUnitOfWork,
        settings: Settings,
        catalog_repo: BillingCatalogPort | None = None,
    ) -> None:
        self._payment_repo = payment_repo
        self._gateway_registry = gateway_registry
        self._uow = uow
        self._settings = settings
        self._catalog_repo = catalog_repo

    async def execute(
        self,
        *,
        user_id: UUID,
        request: CreateCheckoutRequestDTO,
        client_ip: str = "127.0.0.1",
        now: datetime | None = None,
    ) -> CheckoutResponseDTO:
        plan_code = request.plan_code
        plans = (await self._catalog_repo.current()).plans if self._catalog_repo else BILLING_PLANS
        plan = next(
            (p for p in plans if p.plan_code == plan_code and getattr(p, "enabled", True)), None
        )
        if plan is None:
            raise InvalidPaymentPlanError("Gói đăng ký không hợp lệ hoặc đã ngừng bán.")
        amount_vnd = plan.amount_vnd

        capabilities = resolve_billing_capabilities(self._settings)
        if not capabilities.checkout_enabled:
            raise BillingUnavailableError(
                capabilities.unavailable_reason
                or "Cổng thanh toán hiện chưa sẵn sàng trong môi trường này."
            )

        method = request.payment_method
        method_cap = next((m for m in capabilities.methods if m.method == method), None)
        if method_cap is None or not method_cap.enabled:
            raise PaymentMethodUnavailableError(
                (method_cap.disabled_reason if method_cap is not None else None)
                or f"Phương thức thanh toán {method} hiện chưa khả dụng."
            )

        gateway = self._gateway_registry.get_gateway(method)
        effective_now = now or datetime.now(UTC)

        # UoW 1: enforce BR-PAY-02 single active PENDING transaction under row lock
        reusable: PaymentTransactionRecordDTO | None = None
        remote_cancellations: list[tuple[str, str]] = []
        async with self._uow:
            active_pendings = await self._payment_repo.find_active_pending_for_user_for_update(
                user_id
            )
            mutated = False
            for existing in active_pendings:
                existing_expires = existing.expires_at or (
                    existing.created_at + PENDING_CHECKOUT_TTL
                )
                if existing_expires <= effective_now:
                    await self._payment_repo.mark_expired(existing.id, now=effective_now)
                    mutated = True
                    continue

                if (
                    reusable is None
                    and existing.plan_code == plan_code
                    and normalize_payment_method(existing.payment_method) == method
                    and existing.gateway_provider == gateway.provider_name
                ):
                    reusable = existing
                    continue

                await self._payment_repo.mark_cancelled(
                    existing.id,
                    reason="Replaced by new checkout request",
                    now=effective_now,
                )
                mutated = True
                if existing.provider_order_id:
                    remote_cancellations.append(
                        (existing.gateway_provider, existing.provider_order_id)
                    )

            if mutated:
                await self._uow.commit()

        # Best-effort upstream cancellation outside DB lock
        for old_provider, old_order_id in remote_cancellations:
            old_gateway = self._gateway_registry.get_gateway_by_provider(old_provider)
            if old_gateway is None:
                continue
            try:
                await old_gateway.cancel_checkout(
                    provider_order_id=old_order_id,
                    reason="Learner switched plan or payment method",
                )
            except Exception as exc:
                _logger.warning(
                    "billing_remote_cancel_failed",
                    gateway_provider=old_provider,
                    provider_order_id=old_order_id,
                    error_type=type(exc).__name__,
                )

        if reusable is not None:
            reusable_expires = reusable.expires_at or (reusable.created_at + PENDING_CHECKOUT_TTL)
            return CheckoutResponseDTO(
                transaction_id=reusable.id,
                transaction_ref=reusable.transaction_ref,
                plan_code=reusable.plan_code,
                payment_method=normalize_payment_method(reusable.payment_method),
                amount_vnd=reusable.amount_vnd,
                currency=reusable.currency,
                status=reusable.status,
                provider=reusable.gateway_provider,
                gateway_provider=reusable.gateway_provider,
                checkout_url=reusable.checkout_url or "",
                qr_code_url=reusable.qr_code_url,
                qr_code_data=reusable.qr_code_data,
                payment_instructions=parse_payment_instructions(reusable.payment_instructions),
                expires_at=reusable_expires,
                reused_pending=True,
            )

        # Call external gateway outside DB transaction lock
        new_txn_id = uuid7()
        prefix = _PLAN_REF_PREFIX[plan_code]
        txn_ref = f"{prefix}{new_txn_id.hex[:16].upper()}"
        expires_at = effective_now + PENDING_CHECKOUT_TTL

        frontend_base = (self._settings.frontend_url or "http://localhost:3000").rstrip("/")
        return_url = f"{frontend_base}/billing/result?ref={txn_ref}"
        cancel_url = f"{frontend_base}/checkout?cancelled=1&ref={txn_ref}"
        api_base = (self._settings.app_public_api_url or "").rstrip("/")
        ipn_url = (
            f"{api_base}/api/v1/account/billing/webhooks/{_METHOD_WEBHOOK_SLUG[method]}"
            if api_base
            else ""
        )

        checkout = await gateway.create_checkout(
            transaction_id=new_txn_id,
            transaction_ref=txn_ref,
            plan_code=plan_code,
            payment_method=method,
            amount_vnd=amount_vnd,
            expires_at=expires_at,
            return_url=return_url,
            cancel_url=cancel_url,
            ipn_url=ipn_url,
            client_ip=client_ip,
            now=effective_now,
        )

        # UoW 2: persist newly created PENDING transaction
        async with self._uow:
            created = await self._payment_repo.create_pending(
                transaction_id=new_txn_id,
                user_id=user_id,
                transaction_ref=txn_ref,
                gateway_provider=checkout.provider,
                payment_method=method,
                plan_code=plan_code,
                amount_vnd=amount_vnd,
                expires_at=expires_at,
                checkout_url=checkout.checkout_url,
                qr_code_url=checkout.qr_code_url,
                qr_code_data=checkout.qr_code_data,
                provider_order_id=checkout.provider_order_id,
                payment_instructions=checkout.payment_instructions,
                plan_snapshot=plan.model_dump(mode="json"),
                now=effective_now,
            )
            await self._uow.commit()

        return CheckoutResponseDTO(
            transaction_id=created.id,
            transaction_ref=created.transaction_ref,
            plan_code=created.plan_code,
            payment_method=normalize_payment_method(created.payment_method),
            amount_vnd=created.amount_vnd,
            currency=created.currency,
            status=created.status,
            provider=created.gateway_provider,
            gateway_provider=created.gateway_provider,
            checkout_url=created.checkout_url or checkout.checkout_url,
            qr_code_url=created.qr_code_url or checkout.qr_code_url,
            qr_code_data=created.qr_code_data or checkout.qr_code_data,
            payment_instructions=parse_payment_instructions(
                created.payment_instructions or checkout.payment_instructions
            ),
            expires_at=created.expires_at or expires_at,
            reused_pending=False,
        )


class ListBillingTransactionsUseCase:
    """List billing transactions belonging to the authenticated learner."""

    def __init__(self, *, payment_repo: PaymentTransactionRepositoryPort) -> None:
        self._payment_repo = payment_repo

    async def execute(self, *, user_id: UUID, limit: int = 50) -> list[PaymentTransactionDTO]:
        rows = await self._payment_repo.list_for_user(user_id, limit=limit)
        return [to_transaction_dto(r) for r in rows]


class GetBillingTransactionUseCase:
    """Fetch a single payment transaction with strict IDOR ownership check (404 on mismatch)."""

    def __init__(self, *, payment_repo: PaymentTransactionRepositoryPort) -> None:
        self._payment_repo = payment_repo

    async def get_by_id(self, *, user_id: UUID, transaction_id: UUID) -> PaymentTransactionDTO:
        record = await self._payment_repo.find_by_id(transaction_id)
        if record is None or record.user_id != user_id:
            raise PaymentTransactionNotFoundError("Không tìm thấy giao dịch thanh toán.")
        return to_transaction_dto(record)

    async def get_by_ref(self, *, user_id: UUID, transaction_ref: str) -> PaymentTransactionDTO:
        cleaned_ref = (transaction_ref or "").strip()
        if not cleaned_ref:
            raise PaymentTransactionNotFoundError("Không tìm thấy giao dịch thanh toán.")
        record = await self._payment_repo.find_by_ref(cleaned_ref)
        if record is None or record.user_id != user_id:
            raise PaymentTransactionNotFoundError("Không tìm thấy giao dịch thanh toán.")
        return to_transaction_dto(record)


class CancelBillingTransactionUseCase:
    """Allow an authenticated learner to cancel their own PENDING checkout transaction."""

    def __init__(
        self,
        *,
        payment_repo: PaymentTransactionRepositoryPort,
        gateway_registry: PaymentGatewayRegistryPort,
        uow: AsyncUnitOfWork,
        outbox_repo: OutboxRepositoryPort | None = None,
    ) -> None:
        self._payment_repo = payment_repo
        self._gateway_registry = gateway_registry
        self._uow = uow
        self._outbox_repo = outbox_repo

    async def execute(
        self,
        *,
        user_id: UUID,
        transaction_id: UUID,
        now: datetime | None = None,
    ) -> PaymentTransactionDTO:
        effective_now = now or datetime.now(UTC)
        provider_to_cancel: str | None = None
        provider_order_id: str | None = None

        async with self._uow:
            record = await self._payment_repo.find_by_id_for_update(transaction_id)
            if record is None or record.user_id != user_id:
                raise PaymentTransactionNotFoundError("Không tìm thấy giao dịch thanh toán.")

            if record.status != "PENDING":
                raise InvalidPaymentStateTransitionError(
                    "Chỉ có thể hủy giao dịch đang chờ thanh toán."
                )

            updated = await self._payment_repo.mark_cancelled(
                record.id,
                reason="Cancelled by learner",
                now=effective_now,
            )
            if updated is None:
                raise InvalidPaymentStateTransitionError(
                    "Không thể hủy giao dịch thanh toán ở trạng thái hiện tại."
                )

            if self._outbox_repo is not None:
                await self._outbox_repo.add_events(
                    [
                        build_payment_failed_event(
                            updated,
                            status="CANCELLED",
                            failure_reason="Cancelled by learner",
                        )
                    ]
                )

            provider_to_cancel = record.gateway_provider
            provider_order_id = record.provider_order_id
            await self._uow.commit()

        if provider_to_cancel and provider_order_id:
            gateway = self._gateway_registry.get_gateway_by_provider(provider_to_cancel)
            if gateway is not None:
                try:
                    await gateway.cancel_checkout(
                        provider_order_id=provider_order_id,
                        reason="Cancelled by learner",
                    )
                except Exception as exc:
                    _logger.warning(
                        "billing_manual_cancel_remote_failed",
                        gateway_provider=provider_to_cancel,
                        provider_order_id=provider_order_id,
                        error_type=type(exc).__name__,
                    )

        return to_transaction_dto(updated)


class SettlePaymentTransactionUseCase:
    """Idempotently settle payment transactions -> PAID/FAILED/CANCELLED and upgrade user to PREMIUM (UC-05/27).

    Uses row-level locking (`SELECT ... FOR UPDATE`) inside `AsyncUnitOfWork` so concurrent
    webhook deliveries for the same transaction never double-credit AI quota or duplicate
    entitlement upgrades. Emits `UserUpgradedToPremiumEvent` atomically inside the same UoW.
    """

    def __init__(
        self,
        *,
        payment_repo: PaymentTransactionRepositoryPort,
        user_repo: UserRepositoryPort,
        uow: AsyncUnitOfWork,
        outbox_repo: OutboxRepositoryPort | None = None,
    ) -> None:
        self._payment_repo = payment_repo
        self._user_repo = user_repo
        self._uow = uow
        self._outbox_repo = outbox_repo

    async def _upgrade_user_and_emit_outbox(
        self,
        record: PaymentTransactionRecordDTO,
        effective_now: datetime,
    ) -> None:
        user = await self._user_repo.find_by_id_for_update(record.user_id)
        current_expires_at = getattr(user, "premium_expires_at", None) if user is not None else None
        plan_code = record.plan_code or infer_plan_code(record.transaction_ref, record.amount_vnd)
        new_expires_at = compute_extended_premium_expiry(
            current_expires_at,
            plan_code,
            effective_now,
            duration_days=int(record.plan_snapshot["duration_days"])
            if record.plan_snapshot
            else None,
        )

        await self._user_repo.upgrade_user_to_premium(
            record.user_id,
            premium_monthly_limit=int(record.plan_snapshot["ai_monthly_limit"])
            if record.plan_snapshot
            else PREMIUM_MONTHLY_AI_QUOTA,
            premium_expires_at=new_expires_at,
        )

        if self._outbox_repo is not None:
            event = UserUpgradedToPremiumEvent(
                aggregate_type="User",
                aggregate_id=record.user_id,
                user_id=record.user_id,
                plan_tier="PREMIUM",
                plan_code=plan_code,
                premium_expires_at=new_expires_at,
                transaction_id=record.id,
            )
            await self._outbox_repo.add_events([event])

    async def execute(
        self,
        *,
        transaction_id: UUID | None = None,
        transaction_ref: str | None = None,
        event_type: str,
        payment_status: str,
        amount_vnd: int,
        currency: str,
        payload_user_id: UUID | None = None,
        webhook_signature_verified: bool = True,
        now: datetime | None = None,
    ) -> BillingWebhookResponseDTO:
        if not webhook_signature_verified:
            raise InvalidWebhookPayloadError("Yêu cầu xác thực chữ ký webhook thanh toán.")

        normalized_event = event_type.strip().lower()
        if normalized_event not in ALLOWED_SETTLEMENT_EVENT_TYPES:
            raise InvalidWebhookPayloadError(
                "Loại sự kiện thanh toán trong webhook không được hỗ trợ."
            )

        normalized_status = payment_status.strip().upper()
        if normalized_status != "PAID":
            raise InvalidWebhookPayloadError(
                "Trạng thái thanh toán trong webhook chưa hợp lệ để hoàn tất."
            )

        if amount_vnd <= 0:
            raise InvalidWebhookPayloadError("Số tiền thanh toán phải lớn hơn 0.")

        normalized_currency = currency.strip().upper()
        if not normalized_currency:
            raise InvalidWebhookPayloadError("Thiếu đơn vị tiền tệ trong thông báo thanh toán.")

        effective_now = now or datetime.now(UTC)
        async with self._uow:
            record: PaymentTransactionRecordDTO | None = None
            if transaction_id is not None:
                record = await self._payment_repo.find_by_id_for_update(transaction_id)
            elif transaction_ref:
                record = await self._payment_repo.find_by_ref_for_update(transaction_ref)

            if record is None:
                raise PaymentTransactionNotFoundError("Không tìm thấy giao dịch thanh toán.")

            if (
                transaction_id is not None
                and transaction_ref
                and record.transaction_ref != transaction_ref
            ):
                raise InvalidWebhookPayloadError(
                    "Mã tham chiếu giao dịch trong webhook không khớp."
                )

            if payload_user_id is not None and record.user_id != payload_user_id:
                raise InvalidWebhookPayloadError(
                    "Thông tin người dùng không khớp với chủ sở hữu giao dịch."
                )

            if amount_vnd != record.amount_vnd:
                raise InvalidWebhookPayloadError(
                    f"Số tiền nhận được ({amount_vnd} VND) không khớp với số tiền đơn hàng ({record.amount_vnd} VND)."
                )

            if normalized_currency != record.currency.strip().upper():
                raise InvalidWebhookPayloadError(
                    "Đơn vị tiền tệ trong webhook không khớp với đơn hàng."
                )

            # Idempotency guard under FOR UPDATE lock: already PAID -> no-op
            if record.status == "PAID":
                return BillingWebhookResponseDTO(
                    status="PAID",
                    transaction_id=record.id,
                    already_processed=True,
                )

            if record.status != "PENDING":
                raise InvalidWebhookPayloadError(
                    "Không thể hoàn tất giao dịch ở trạng thái hiện tại."
                )

            updated = await self._payment_repo.mark_paid(
                record.id,
                paid_at=effective_now,
                webhook_signature_verified=webhook_signature_verified,
            )
            if updated is None:
                return BillingWebhookResponseDTO(
                    status="PAID",
                    transaction_id=record.id,
                    already_processed=True,
                )

            await self._upgrade_user_and_emit_outbox(updated, effective_now)
            await self._uow.commit()

        return BillingWebhookResponseDTO(
            status="PAID",
            transaction_id=updated.id,
            already_processed=False,
        )

    async def execute_gateway_event(
        self,
        *,
        event: VerifiedGatewayEventDTO,
        now: datetime | None = None,
    ) -> BillingWebhookResponseDTO:
        """Settle a cryptographically verified live gateway event (PayOS)."""
        effective_now = now or datetime.now(UTC)

        async with self._uow:
            record: PaymentTransactionRecordDTO | None = None
            if event.transaction_ref:
                record = await self._payment_repo.find_by_ref_for_update(event.transaction_ref)
            if record is None and event.provider_order_id:
                record = await self._payment_repo.find_by_provider_order_id_for_update(
                    gateway_provider=event.provider,
                    provider_order_id=event.provider_order_id,
                )

            if record is None or record.gateway_provider != event.provider:
                raise PaymentTransactionNotFoundError("Không tìm thấy giao dịch thanh toán.")

            validate_payment_amount(record.amount_vnd, event.amount_vnd, event.currency)

            if event.outcome == "PENDING":
                return BillingWebhookResponseDTO(
                    status=record.status,
                    transaction_id=record.id,
                    already_processed=False,
                )

            if event.outcome == "PAID":
                is_already_paid, is_late_reconciled = validate_settlement_transition(
                    record.status,
                    allow_late_expired=True,
                    manual_reconcile=False,
                    allow_terminal_recovery=True,
                )
                if is_already_paid:
                    return BillingWebhookResponseDTO(
                        status="PAID",
                        transaction_id=record.id,
                        already_processed=True,
                    )

                if record.status in ("CANCELLED", "FAILED"):
                    _logger.warning(
                        "billing_late_payment_reconciled_from_terminal_status",
                        transaction_id=str(record.id),
                        transaction_ref=record.transaction_ref,
                        gateway_provider=event.provider,
                        previous_status=record.status,
                    )

                updated = await self._payment_repo.mark_paid(
                    record.id,
                    paid_at=effective_now,
                    webhook_signature_verified=True,
                    provider_txn_id=event.provider_txn_id,
                    allow_expired=is_late_reconciled,
                    allow_terminal_recovery=is_late_reconciled,
                    late_payment_reconciled=is_late_reconciled,
                )
                if updated is None:
                    return BillingWebhookResponseDTO(
                        status="PAID",
                        transaction_id=record.id,
                        already_processed=True,
                    )

                await self._upgrade_user_and_emit_outbox(updated, effective_now)
                await self._uow.commit()
                return BillingWebhookResponseDTO(
                    status="PAID",
                    transaction_id=updated.id,
                    already_processed=False,
                )

            # FAILED / CANCELLED / EXPIRED outcomes only transition PENDING transactions
            if record.status != "PENDING":
                return BillingWebhookResponseDTO(
                    status=record.status,
                    transaction_id=record.id,
                    already_processed=True,
                )

            if event.outcome == "CANCELLED":
                updated = await self._payment_repo.mark_cancelled(
                    record.id,
                    reason=event.failure_reason,
                    now=effective_now,
                )
                failed_status: Literal["FAILED", "CANCELLED", "EXPIRED"] = "CANCELLED"
            elif event.outcome == "EXPIRED":
                updated = await self._payment_repo.mark_expired(
                    record.id,
                    now=effective_now,
                )
                failed_status = "EXPIRED"
            else:
                updated = await self._payment_repo.mark_failed(
                    record.id,
                    failure_reason=event.failure_reason,
                    provider_txn_id=event.provider_txn_id,
                    now=effective_now,
                )
                failed_status = "FAILED"

            if updated is not None and self._outbox_repo is not None:
                await self._outbox_repo.add_events(
                    [
                        build_payment_failed_event(
                            updated,
                            status=failed_status,
                            failure_reason=event.failure_reason,
                        )
                    ]
                )

            await self._uow.commit()
            final_status = updated.status if updated is not None else event.outcome
            return BillingWebhookResponseDTO(
                status=final_status,
                transaction_id=record.id,
                already_processed=False,
            )

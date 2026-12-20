"""Unit tests for real payment hardening: IP extraction, return URLs, late settlement, and reconciliation."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.account.application.dtos.billing import (
    AdminReconcileRequestDTO,
    CreateCheckoutRequestDTO,
    VerifiedGatewayEventDTO,
)
from src.account.application.ports.payment_ports import (
    PaymentCheckoutPayloadDTO,
    PaymentTransactionRecordDTO,
)
from src.account.application.use_cases.billing import (
    CreateBillingCheckoutUseCase,
    SettlePaymentTransactionUseCase,
)
from src.account.application.use_cases.billing_lifecycle import AdminReconcilePaymentUseCase
from src.account.domain.exceptions.billing import (
    InvalidPaymentStateTransitionError,
    PaymentAmountMismatchError,
)
from src.account.presentation.billing_router import _extract_checkout_client_ip
from src.shared_kernel.config import Settings

_SAFE_JWT = "unit_test_jwt_secret_key_64_chars_long_1234567890abcdef1234567890"
_NOW = datetime(2026, 12, 13, 10, 0, 0, tzinfo=UTC)


def _live_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "_env_file": None,
        "environment": "production",
        "debug": False,
        "billing_release_mode": "PAID_ENABLED",
        "payment_provider": "payos",
        "calendar_provider": "google",
        "calendar_encryption_key": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "secret_key": _SAFE_JWT,
        "frontend_url": "https://focusflow.coftech.dev",
        "app_public_api_url": "https://focusflow.coftech.dev",
        "payos_client_id": "cid",
        "payos_api_key": "akey",
        "payos_checksum_key": "ckey",
        "rate_limit_trusted_proxies": "127.0.0.1/32,::1/128,173.245.48.0/20,2400:cb00::/32",
    }
    base.update(overrides)
    return Settings(**base)


def _fake_request(peer_host: str | None, headers: dict[str, str] | None = None) -> Any:
    client = SimpleNamespace(host=peer_host) if peer_host is not None else None
    return SimpleNamespace(client=client, headers=headers or {})


def _make_record(
    *, status: str = "PENDING", provider: str = "PAYOS"
) -> PaymentTransactionRecordDTO:
    return PaymentTransactionRecordDTO(
        id=uuid4(),
        user_id=uuid4(),
        transaction_ref="FF-PM-0196D1E211117222",
        gateway_provider=provider,
        payment_method="VIETQR",
        plan_code="PREMIUM_MONTHLY",
        amount_vnd=99_000,
        currency="VND",
        status=status,
        qr_code_url=None,
        webhook_signature_verified=False,
        paid_at=None,
        expires_at=_NOW + timedelta(minutes=15),
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_uow() -> MagicMock:
    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=False)
    uow.commit = AsyncMock()
    return uow


def test_extract_checkout_client_ip_trusted_proxies_and_ipv4_only() -> None:
    settings = _live_settings()
    with patch("src.account.presentation.billing_router.get_settings", return_value=settings):
        # Trusted Cloudflare proxy forwarding real IPv4 client
        req_ipv4 = _fake_request(
            "173.245.48.10",
            {"x-forwarded-for": "203.0.113.42, 173.245.48.10"},
        )
        assert _extract_checkout_client_ip(req_ipv4) == "203.0.113.42"

        # Trusted Cloudflare proxy forwarding IPv6 client -> safe IPv4 fallback
        req_ipv6 = _fake_request(
            "2400:cb00::1",
            {"x-forwarded-for": "2001:ee0:41c1:1234::5, 2400:cb00::1"},
        )
        assert _extract_checkout_client_ip(req_ipv6) == "127.0.0.1"

        # IPv4-mapped IPv6 unwraps cleanly to IPv4
        req_mapped = _fake_request("127.0.0.1", {"x-forwarded-for": "::ffff:198.51.100.25"})
        assert _extract_checkout_client_ip(req_mapped) == "198.51.100.25"

        # Untrusted direct client cannot spoof X-Forwarded-For
        req_spoof = _fake_request("198.51.100.7", {"x-forwarded-for": "1.2.3.4"})
        assert _extract_checkout_client_ip(req_spoof) == "198.51.100.7"

        # Untrusted IPv6 peer falls back to 127.0.0.1
        req_untrusted_v6 = _fake_request("2001:db8::9")
        assert _extract_checkout_client_ip(req_untrusted_v6) == "127.0.0.1"

        # Missing client falls back to 127.0.0.1
        assert _extract_checkout_client_ip(_fake_request(None)) == "127.0.0.1"


@pytest.mark.asyncio
async def test_create_checkout_return_url_includes_transaction_ref_for_vietqr() -> None:
    captured_return_urls: list[str] = []

    async def fake_create_checkout(**kwargs: Any) -> PaymentCheckoutPayloadDTO:
        captured_return_urls.append(str(kwargs["return_url"]))
        return PaymentCheckoutPayloadDTO(
            provider="PAYOS",
            checkout_url="https://gateway.example.invalid/pay",
            provider_order_id="ord-1",
        )

    gateway = MagicMock()
    gateway.provider_name = "PAYOS"
    gateway.create_checkout = AsyncMock(side_effect=fake_create_checkout)

    registry = MagicMock()
    registry.get_gateway = MagicMock(return_value=gateway)

    payment_repo = MagicMock()
    payment_repo.find_active_pending_for_user_for_update = AsyncMock(return_value=[])

    async def fake_create_pending(**kwargs: Any) -> PaymentTransactionRecordDTO:
        return PaymentTransactionRecordDTO(
            id=kwargs["transaction_id"],
            user_id=kwargs["user_id"],
            transaction_ref=kwargs["transaction_ref"],
            gateway_provider=kwargs["gateway_provider"],
            payment_method=kwargs["payment_method"],
            plan_code=kwargs["plan_code"],
            amount_vnd=kwargs["amount_vnd"],
            currency="VND",
            status="PENDING",
            qr_code_url=kwargs["qr_code_url"],
            checkout_url=kwargs["checkout_url"],
            webhook_signature_verified=False,
            paid_at=None,
            expires_at=kwargs["expires_at"],
            created_at=kwargs["now"],
            updated_at=kwargs["now"],
        )

    payment_repo.create_pending = AsyncMock(side_effect=fake_create_pending)
    uow = _make_uow()

    uc = CreateBillingCheckoutUseCase(
        payment_repo=payment_repo,
        gateway_registry=registry,
        uow=uow,
        settings=_live_settings(),
    )
    res = await uc.execute(
        user_id=uuid4(),
        request=CreateCheckoutRequestDTO(plan_code="PREMIUM_MONTHLY", payment_method="VIETQR"),
        now=_NOW,
    )

    assert len(captured_return_urls) == 1
    assert (
        captured_return_urls[0]
        == f"https://focusflow.coftech.dev/billing/result?ref={res.transaction_ref}"
    )


@pytest.mark.asyncio
async def test_gateway_event_pending_leaves_transaction_untouched() -> None:
    record = _make_record(status="PENDING", provider="PAYOS")
    payment_repo = MagicMock()
    payment_repo.find_by_ref_for_update = AsyncMock(return_value=record)
    payment_repo.mark_paid = AsyncMock()
    payment_repo.mark_failed = AsyncMock()
    payment_repo.mark_cancelled = AsyncMock()
    payment_repo.mark_expired = AsyncMock()

    user_repo = MagicMock()
    uow = _make_uow()
    uc = SettlePaymentTransactionUseCase(
        payment_repo=payment_repo,
        user_repo=user_repo,
        uow=uow,
    )

    event = VerifiedGatewayEventDTO(
        provider="PAYOS",
        transaction_ref=record.transaction_ref,
        outcome="PENDING",
        amount_vnd=99_000,
        currency="VND",
    )
    result = await uc.execute_gateway_event(event=event, now=_NOW)

    assert result.status == "PENDING"
    assert result.transaction_id == record.id
    assert result.already_processed is False
    payment_repo.mark_paid.assert_not_awaited()
    payment_repo.mark_failed.assert_not_awaited()
    payment_repo.mark_cancelled.assert_not_awaited()
    payment_repo.mark_expired.assert_not_awaited()
    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_gateway_event_expired_marks_pending_as_expired() -> None:
    record = _make_record(status="PENDING", provider="PAYOS")
    expired_record = dataclasses.replace(record, status="EXPIRED")
    payment_repo = MagicMock()
    payment_repo.find_by_ref_for_update = AsyncMock(return_value=record)
    payment_repo.mark_expired = AsyncMock(return_value=expired_record)
    payment_repo.mark_failed = AsyncMock()

    uow = _make_uow()
    uc = SettlePaymentTransactionUseCase(
        payment_repo=payment_repo,
        user_repo=MagicMock(),
        uow=uow,
    )
    event = VerifiedGatewayEventDTO(
        provider="PAYOS",
        transaction_ref=record.transaction_ref,
        outcome="EXPIRED",
        amount_vnd=99_000,
        currency="VND",
        failure_reason="PAYOS_EXPIRED",
    )
    result = await uc.execute_gateway_event(event=event, now=_NOW)
    assert result.status == "EXPIRED"
    assert result.already_processed is False
    payment_repo.mark_expired.assert_awaited_once()
    payment_repo.mark_failed.assert_not_awaited()
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("prior_status", ["CANCELLED", "FAILED"])
async def test_gateway_event_paid_reconciles_late_settlement_from_cancelled_or_failed(
    prior_status: str,
) -> None:
    record = _make_record(status=prior_status, provider="PAYOS")
    settled = dataclasses.replace(
        record,
        status="PAID",
        paid_at=_NOW,
        late_payment_reconciled=True,
        webhook_signature_verified=True,
    )
    payment_repo = MagicMock()
    payment_repo.find_by_ref_for_update = AsyncMock(return_value=record)
    payment_repo.mark_paid = AsyncMock(return_value=settled)

    user_repo = MagicMock()
    user_repo.find_by_id_for_update = AsyncMock(
        return_value=SimpleNamespace(id=record.user_id, premium_expires_at=None)
    )
    user_repo.upgrade_user_to_premium = AsyncMock()

    outbox_repo = MagicMock()
    outbox_repo.add_events = AsyncMock()
    uow = _make_uow()

    uc = SettlePaymentTransactionUseCase(
        payment_repo=payment_repo,
        user_repo=user_repo,
        uow=uow,
        outbox_repo=outbox_repo,
    )
    event = VerifiedGatewayEventDTO(
        provider="PAYOS",
        transaction_ref=record.transaction_ref,
        provider_txn_id="FT26166999",
        outcome="PAID",
        amount_vnd=99_000,
        currency="VND",
    )

    with patch("src.account.application.use_cases.billing._logger") as mock_logger:
        result = await uc.execute_gateway_event(event=event, now=_NOW)

    assert result.status == "PAID"
    assert result.already_processed is False
    mark_kwargs = payment_repo.mark_paid.call_args.kwargs
    assert mark_kwargs["allow_expired"] is True
    assert mark_kwargs["allow_terminal_recovery"] is True
    assert mark_kwargs["late_payment_reconciled"] is True
    user_repo.upgrade_user_to_premium.assert_awaited_once()
    outbox_repo.add_events.assert_awaited_once()
    uow.commit.assert_awaited_once()
    mock_logger.warning.assert_called_once()


@pytest.mark.asyncio
async def test_gateway_event_paid_from_cancelled_still_rejects_amount_mismatch() -> None:
    record = _make_record(status="CANCELLED", provider="PAYOS")
    payment_repo = MagicMock()
    payment_repo.find_by_ref_for_update = AsyncMock(return_value=record)
    payment_repo.mark_paid = AsyncMock()

    uc = SettlePaymentTransactionUseCase(
        payment_repo=payment_repo,
        user_repo=MagicMock(),
        uow=_make_uow(),
    )
    event = VerifiedGatewayEventDTO(
        provider="PAYOS",
        transaction_ref=record.transaction_ref,
        outcome="PAID",
        amount_vnd=10_000,
        currency="VND",
    )
    with pytest.raises(PaymentAmountMismatchError):
        await uc.execute_gateway_event(event=event, now=_NOW)
    payment_repo.mark_paid.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("prior_status", ["CANCELLED", "FAILED"])
async def test_admin_reconcile_allows_cancelled_and_failed_transactions(prior_status: str) -> None:
    record = _make_record(status=prior_status, provider="PAYOS")
    admin_id = uuid4()
    settled = dataclasses.replace(
        record,
        status="PAID",
        paid_at=_NOW,
        manual_reconciled=True,
        bank_ref_code="VCB-12345",
        reconciliation_reason="Confirmed bank statement",
        reconciled_by_admin_id=admin_id,
        reconciled_at=_NOW,
    )
    payment_repo = MagicMock()
    payment_repo.find_by_id_for_update = AsyncMock(return_value=record)
    payment_repo.mark_paid = AsyncMock(return_value=settled)

    user_repo = MagicMock()
    user_repo.find_by_id_for_update = AsyncMock(
        return_value=SimpleNamespace(id=record.user_id, premium_expires_at=None)
    )
    user_repo.upgrade_user_to_premium = AsyncMock()

    outbox_repo = MagicMock()
    outbox_repo.add_events = AsyncMock()
    uow = _make_uow()

    uc = AdminReconcilePaymentUseCase(
        payment_repo=payment_repo,
        user_repo=user_repo,
        outbox_repo=outbox_repo,
        uow=uow,
    )
    dto = await uc.execute(
        acting_admin_id=admin_id,
        acting_user_role="ADMIN",
        transaction_id=record.id,
        request=AdminReconcileRequestDTO(
            bank_ref_code="VCB-12345",
            reason="Confirmed bank statement",
        ),
        now=_NOW,
    )
    assert dto.status == "PAID"
    assert dto.manual_reconciled is True
    mark_kwargs = payment_repo.mark_paid.call_args.kwargs
    assert mark_kwargs["allow_expired"] is True
    assert mark_kwargs["allow_terminal_recovery"] is True
    assert mark_kwargs["manual_reconciled"] is True
    assert mark_kwargs["late_payment_reconciled"] is False
    user_repo.upgrade_user_to_premium.assert_awaited_once()
    outbox_repo.add_events.assert_awaited_once()
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_admin_reconcile_still_blocks_already_paid() -> None:
    record = _make_record(status="PAID", provider="PAYOS")
    payment_repo = MagicMock()
    payment_repo.find_by_id_for_update = AsyncMock(return_value=record)
    payment_repo.mark_paid = AsyncMock()

    uc = AdminReconcilePaymentUseCase(
        payment_repo=payment_repo,
        user_repo=MagicMock(),
        outbox_repo=MagicMock(),
        uow=_make_uow(),
    )
    with pytest.raises(InvalidPaymentStateTransitionError):
        await uc.execute(
            acting_admin_id=uuid4(),
            acting_user_role="ADMIN",
            transaction_id=record.id,
            request=AdminReconcileRequestDTO(
                bank_ref_code="VCB-12345",
                reason="Duplicate attempt",
            ),
            now=_NOW,
        )
    payment_repo.mark_paid.assert_not_awaited()


@pytest.mark.asyncio
async def test_settlement_uses_purchased_snapshot_for_expiry_and_quota() -> None:
    record = dataclasses.replace(
        _make_record(),
        plan_snapshot={
            "duration_days": 45,
            "ai_monthly_limit": 450,
            "max_active_roadmaps": 25,
        },
    )
    payment_repo = MagicMock()
    payment_repo.find_by_ref_for_update = AsyncMock(return_value=record)
    payment_repo.mark_paid = AsyncMock(
        return_value=dataclasses.replace(record, status="PAID", paid_at=_NOW)
    )
    user_repo = MagicMock()
    user_repo.find_by_id_for_update = AsyncMock(
        return_value=SimpleNamespace(premium_expires_at=_NOW + timedelta(days=5))
    )
    user_repo.upgrade_user_to_premium = AsyncMock()
    uc = SettlePaymentTransactionUseCase(
        payment_repo=payment_repo, user_repo=user_repo, uow=_make_uow()
    )
    await uc.execute(
        transaction_ref=record.transaction_ref,
        event_type="paid",
        payment_status="PAID",
        amount_vnd=record.amount_vnd,
        currency="VND",
        now=_NOW,
    )
    user_repo.upgrade_user_to_premium.assert_awaited_once_with(
        record.user_id,
        premium_monthly_limit=450,
        premium_expires_at=_NOW + timedelta(days=50),
    )

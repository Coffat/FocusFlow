"""Gateway-driven reconciliation (UC-27): adapter status queries + use case. No real network."""

from __future__ import annotations

import asyncio
import dataclasses
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest

from src.account.application.dtos.billing import AdminGatewayReconcileRequestDTO
from src.account.application.ports.payment_ports import (
    GatewayPaymentStatusDTO,
    PaymentTransactionRecordDTO,
)
from src.account.application.use_cases.billing import to_transaction_dto
from src.account.application.use_cases.billing_lifecycle import AdminGatewayReconcileUseCase
from src.account.domain.exceptions.billing import (
    BillingForbiddenError,
    InvalidPaymentStateTransitionError,
    PaymentAmountMismatchError,
    PaymentGatewayError,
)
from src.account.infrastructure.adapters.payos_payment_adapter import PayOSPaymentAdapter
from src.shared_kernel.config import Settings

_KEY = "unit_test_jwt_secret_key_64_chars_long_1234567890abcdef1234567890"
NOW = datetime(2026, 12, 3, tzinfo=UTC)


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="production",
        debug=False,
        billing_release_mode="PAID_ENABLED",
        payment_provider="payos",
        calendar_provider="google",
        calendar_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        secret_key=_KEY,
        app_public_api_url="https://api.example.com",
        payos_client_id="c",
        payos_api_key="k",
        payos_checksum_key="s",
    )


def _client(handler: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("PAID", "PAID"),
        ("PROCESSING", "PENDING"),
        ("CANCELLED", "CANCELLED"),
        ("EXPIRED", "EXPIRED"),
    ],
)
async def test_payos_query_maps_status(raw: str, expected: str) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.method == "GET" and req.url.path.endswith("/v2/payment-requests/12345")
        assert req.headers["x-client-id"] == "c"
        return httpx.Response(
            200,
            json={
                "code": "00",
                "data": {
                    "status": raw,
                    "amountPaid": 99000,
                    "transactions": [{"reference": "FT123"}],
                },
            },
        )

    async with _client(handler) as client:
        res = await PayOSPaymentAdapter(_settings(), http_client=client).query_payment_status(
            transaction_ref="R", provider_order_id="12345"
        )
    assert res.status == expected
    assert res.bank_ref_code == "FT123"


@pytest.mark.asyncio
async def test_payos_query_errors_are_gateway_errors() -> None:
    async with _client(lambda r: httpx.Response(500)) as client:
        with pytest.raises(PaymentGatewayError):
            await PayOSPaymentAdapter(_settings(), http_client=client).query_payment_status(
                transaction_ref="R", provider_order_id="1"
            )
    with pytest.raises(PaymentGatewayError):
        await PayOSPaymentAdapter(_settings()).query_payment_status(
            transaction_ref="R", provider_order_id=None
        )


def _record(status: str = "PENDING", amount: int = 99000) -> PaymentTransactionRecordDTO:
    return PaymentTransactionRecordDTO(
        id=uuid4(),
        user_id=uuid4(),
        transaction_ref="REF",
        gateway_provider="PAYOS",
        amount_vnd=amount,
        currency="VND",
        status=status,
        qr_code_url=None,
        webhook_signature_verified=False,
        paid_at=None,
        created_at=NOW,
        updated_at=NOW,
        provider_order_id="1",
    )


def _uc(record: Any, gw: GatewayPaymentStatusDTO | Exception):  # type: ignore[no-untyped-def]
    repo = MagicMock()
    repo.find_by_id = AsyncMock(return_value=record)
    repo.find_by_id_for_update = AsyncMock(return_value=record)
    updated = dataclasses.replace(record, status="CANCELLED")
    for name in ("mark_failed", "mark_cancelled", "mark_expired"):
        setattr(repo, name, AsyncMock(return_value=updated))
    gateway = MagicMock()
    if isinstance(gw, Exception):
        gateway.query_payment_status = AsyncMock(side_effect=gw)
    else:
        gateway.query_payment_status = AsyncMock(return_value=gw)
    registry = MagicMock()
    registry.get_gateway_by_provider = MagicMock(return_value=gateway)
    settle = MagicMock()
    settle.execute = AsyncMock(
        return_value=to_transaction_dto(dataclasses.replace(record, status="PAID"))
    )
    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=False)
    uow.commit = AsyncMock()
    uc = AdminGatewayReconcileUseCase(
        payment_repo=repo, gateway_registry=registry, settle_use_case=settle, uow=uow
    )
    return uc, repo, settle


def _run(uc: AdminGatewayReconcileUseCase, role: str = "ADMIN"):  # type: ignore[no-untyped-def]
    return asyncio.run(
        uc.execute(
            acting_admin_id=uuid4(),
            acting_user_role=role,
            transaction_id=uuid4(),
            request=AdminGatewayReconcileRequestDTO(reason="user says paid"),
            now=NOW,
        )
    )


def test_paid_settles_via_manual_path() -> None:
    uc, _, settle = _uc(
        _record(), GatewayPaymentStatusDTO("PAID", bank_ref_code="FT9", amount_vnd=99000)
    )
    res = _run(uc)
    assert res.outcome == "SETTLED"
    assert settle.execute.call_args.kwargs["request"].bank_ref_code == "FT9"


def test_paid_amount_mismatch_rejected() -> None:
    uc, _, settle = _uc(_record(), GatewayPaymentStatusDTO("PAID", amount_vnd=1000))
    with pytest.raises(PaymentAmountMismatchError):
        _run(uc)
    settle.execute.assert_not_called()


def test_cancelled_is_synced_when_pending() -> None:
    uc, repo, _ = _uc(_record(), GatewayPaymentStatusDTO("CANCELLED"))
    res = _run(uc)
    assert res.outcome == "SYNCED"
    repo.mark_cancelled.assert_awaited_once()


def test_pending_and_unsupported_change_nothing() -> None:
    uc, repo, settle = _uc(_record(), GatewayPaymentStatusDTO("PENDING"))
    assert _run(uc).outcome == "UNCHANGED"
    uc2, _, _ = _uc(_record(), GatewayPaymentStatusDTO("UNSUPPORTED"))
    assert _run(uc2).outcome == "UNSUPPORTED"
    settle.execute.assert_not_called()
    repo.mark_failed.assert_not_called()


def test_guards() -> None:
    uc, _, _ = _uc(_record(), GatewayPaymentStatusDTO("PAID"))
    with pytest.raises(BillingForbiddenError):
        _run(uc, role="LEARNER")
    uc_paid, _, _ = _uc(_record("PAID"), GatewayPaymentStatusDTO("PAID"))
    with pytest.raises(InvalidPaymentStateTransitionError):
        _run(uc_paid)
    uc_err, _, _ = _uc(_record(), PaymentGatewayError("down"))
    with pytest.raises(PaymentGatewayError):
        _run(uc_err)


@pytest.mark.asyncio
async def test_admin_list_billing_forwards_filters_to_summary_and_exposes_supported_methods() -> (
    None
):
    from src.account.application.ports.payment_ports import AdminBillingSummaryRecordDTO
    from src.account.application.use_cases.billing_lifecycle import (
        AdminListBillingTransactionsUseCase,
    )

    repo = MagicMock()
    repo.list_all_for_admin = AsyncMock(return_value=([], 0))
    repo.get_admin_billing_summary = AsyncMock(
        return_value=AdminBillingSummaryRecordDTO(
            total_paid_vnd=99_000,
            paid_count=1,
            pending_count=0,
            expired_count=0,
            failed_count=0,
            cancelled_count=0,
            late_reconciled_count=0,
            manual_reconciled_count=0,
        )
    )
    uc = AdminListBillingTransactionsUseCase(payment_repo=repo, supported_methods=["VIETQR"])
    t_from = datetime(2026, 12, 1, tzinfo=UTC)
    t_to = datetime(2026, 12, 4, tzinfo=UTC)
    res = await uc.execute(
        acting_user_role="ADMIN",
        status="PAID",
        payment_method="VIETQR",
        search="alice",
        created_from=t_from,
        created_to=t_to,
    )
    assert res.supported_methods == ["VIETQR"]
    assert res.summary.total_paid_vnd == 99_000
    repo.get_admin_billing_summary.assert_awaited_once_with(
        status="PAID",
        payment_method="VIETQR",
        search="alice",
        created_from=t_from,
        created_to=t_to,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("initial_status", ["PENDING", "EXPIRED", "FAILED", "CANCELLED"])
async def test_admin_reconcile_supports_all_recoverable_statuses(initial_status: str) -> None:
    from src.account.application.dtos.billing import AdminReconcileRequestDTO
    from src.account.application.use_cases.billing_lifecycle import AdminReconcilePaymentUseCase

    rec = _record(status=initial_status)
    paid_rec = dataclasses.replace(rec, status="PAID", manual_reconciled=True, paid_at=NOW)
    payment_repo = MagicMock()
    payment_repo.find_by_id_for_update = AsyncMock(return_value=rec)
    payment_repo.mark_paid = AsyncMock(return_value=paid_rec)
    user_repo = MagicMock()
    user_repo.find_by_id_for_update = AsyncMock(return_value=MagicMock(premium_expires_at=None))
    user_repo.upgrade_user_to_premium = AsyncMock()
    outbox_repo = MagicMock()
    outbox_repo.add_events = AsyncMock()
    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=False)
    uow.commit = AsyncMock()

    uc = AdminReconcilePaymentUseCase(
        payment_repo=payment_repo,
        user_repo=user_repo,
        outbox_repo=outbox_repo,
        uow=uow,
    )
    dto = await uc.execute(
        acting_admin_id=uuid4(),
        acting_user_role="ADMIN",
        transaction_id=rec.id,
        request=AdminReconcileRequestDTO(bank_ref_code="FT998877", reason="Bank statement match"),
        now=NOW,
    )
    assert dto.status == "PAID"
    assert dto.manual_reconciled is True
    payment_repo.mark_paid.assert_awaited_once()
    assert payment_repo.mark_paid.await_args.kwargs["allow_terminal_recovery"] is True
    uow.commit.assert_awaited_once()

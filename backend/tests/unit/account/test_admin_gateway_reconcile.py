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
from src.account.infrastructure.adapters.momo_payment_adapter import MoMoPaymentAdapter
from src.account.infrastructure.adapters.payos_payment_adapter import PayOSPaymentAdapter
from src.account.infrastructure.adapters.vnpay_payment_adapter import VNPayPaymentAdapter
from src.shared_kernel.config import Settings

_KEY = "unit_test_jwt_secret_key_64_chars_long_1234567890abcdef1234567890"
NOW = datetime(2026, 12, 3, tzinfo=UTC)


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="production",
        debug=False,
        billing_release_mode="PAID_ENABLED",
        payment_provider="multi",
        calendar_provider="google",
        calendar_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        secret_key=_KEY,
        app_public_api_url="https://api.example.com",
        payos_client_id="c",
        payos_api_key="k",
        payos_checksum_key="s",
        momo_partner_code="P",
        momo_access_key="A",
        momo_secret_key="S",
        vnpay_tmn_code="T",
        vnpay_hash_secret="H" * 20,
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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("code", "expected"),
    [(0, "PAID"), (7000, "PENDING"), (1005, "EXPIRED"), (1006, "CANCELLED"), (99, "FAILED")],
)
async def test_momo_query_maps_status(code: int, expected: str) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v2/gateway/api/query"
        return httpx.Response(200, json={"resultCode": code, "transId": 777, "amount": 99000})

    async with _client(handler) as client:
        res = await MoMoPaymentAdapter(_settings(), http_client=client).query_payment_status(
            transaction_ref="REF", provider_order_id="rid"
        )
    assert res.status == expected


@pytest.mark.asyncio
async def test_vnpay_query_is_unsupported() -> None:
    res = await VNPayPaymentAdapter(_settings()).query_payment_status(
        transaction_ref="R", provider_order_id=None
    )
    assert res.status == "UNSUPPORTED"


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

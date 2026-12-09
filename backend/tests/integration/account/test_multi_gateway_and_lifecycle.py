"""End-to-end integration tests for Multi-Gateway Billing (Phase B), Lifecycle Jobs, and Admin Reconciliation.

Covers:
1. Multi-method checkout (`VIETQR`, `MOMO`, `VNPAY`), BR-PAY-02 reuse same `(plan, method)`,
   auto-cancel on switch, manual cancel, and strict learner IDOR -> 404.
2. Per-method capability gating (`GET /config` and `POST /checkout`): only PayOS configured vs none configured.
3. Live gateway webhooks/IPN:
   - PayOS (`POST /webhooks/payos`): real HMAC-SHA256, merchant ping, late payment `EXPIRED -> PAID` (`BR-PAY-05`),
     `UserUpgradedToPremiumEvent` outbox + notification persistence + `premium_expires_at` on `/profile` & `/auth/me`.
   - MoMo (`POST /webhooks/momo`): HTTP `204`, `resultCode=0` settlement + cumulative expiry extension (`BR-PAY-03`),
     `resultCode=1006` cancel, `resultCode=41` fail, invalid sig -> 401.
   - VNPay (`GET /webhooks/vnpay`): exact JSON `RspCode` `97`, `01`, `04`, `00`, `02`.
4. Lifecycle jobs (`UC-ACC-08`, `UC-ACC-09`, `UC-ACC-10`) + cross-context Planning EDF consumer
   pausing excess active roadmaps while keeping top 3 without touching `weekly_reschedule_used`.
5. Admin Billing API (`UC-27`, `/api/v1/admin/billing/transactions` & `/reconcile`):
   401/403 RBAC at presentation AND use-case layers, filters + summary KPIs, manual reconciliation
   of `EXPIRED -> PAID` with `manual_reconciled=True`, `bank_ref_code`, upgrade + outbox event.
"""

from __future__ import annotations

import json
import urllib.parse
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch
from uuid import UUID

import httpx
import pytest
from httpx import ASGITransport
from sqlalchemy import delete, select
from uuid6 import uuid7

from src.account.application.dtos.billing import AdminReconcileRequestDTO
from src.account.application.use_cases.billing_lifecycle import (
    AdminListBillingTransactionsUseCase,
    AdminReconcilePaymentUseCase,
)
from src.account.domain.exceptions.billing import BillingForbiddenError
from src.account.infrastructure.adapters.momo_payment_adapter import compute_momo_ipn_signature
from src.account.infrastructure.adapters.payos_payment_adapter import (
    compute_payos_webhook_signature,
)
from src.account.infrastructure.adapters.vnpay_payment_adapter import compute_vnpay_signature
from src.account.infrastructure.orm.notification_orm import NotificationORM
from src.account.infrastructure.orm.user_orm import (
    AIQuotaORM,
    PaymentTransactionORM,
    UserORM,
)
from src.account.infrastructure.repositories.payment_transaction_repository import (
    SqlAlchemyPaymentTransactionRepository,
)
from src.account.infrastructure.repositories.user_repository import SqlAlchemyUserRepository
from src.account.infrastructure.security.jwt_token_provider import JwtTokenProvider
from src.account.presentation.deps import get_payment_gateway_registry
from src.account.presentation.tasks import (
    _handle_user_downgraded_to_free_notification,
    _handle_user_upgraded_to_premium_notification,
    downgrade_expired_premium_users,
    reset_monthly_ai_quotas,
    sweep_expired_pending_payments,
)
from src.main import app
from src.planning.infrastructure.orm.planning_orm import GoalORM, RoadmapORM
from src.planning.presentation.tasks import consume_user_downgraded_to_free_event
from src.shared_kernel.config import Settings
from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork
from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM, ProcessedEventORM
from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository
from tests.helpers.payment_stubs import FakePaymentGatewayRegistry

_JWT_SECRET = "test_jwt_secret_key_64_chars_long_1234567890abcdef1234567890abcd"
_PAYOS_CHECKSUM_KEY = "payos_test_checksum_key_32_bytes_secret"
_MOMO_PARTNER_CODE = "MOMOPROD"
_MOMO_ACCESS_KEY = "momo_prod_access_key"
_MOMO_SECRET_KEY = "momo_prod_secret_key_32_bytes_00"
_VNPAY_TMN_CODE = "VNPAYPROD"
_VNPAY_HASH_SECRET = "vnpay_prod_hash_secret_32_bytes_00"


async def _seed_user(
    *,
    role: str = "LEARNER",
    tier: str = "FREE",
    premium_expires_at: datetime | None = None,
    used_calls: int = 0,
    monthly_limit: int | None = None,
    cycle_start: datetime | None = None,
) -> tuple[UUID, str]:
    user_id = uuid7()
    email = f"mg_billing_{role.lower()}_{user_id.hex}@focusflow.vn"
    now = datetime.now(UTC)
    c_start = cycle_start or now
    limit = monthly_limit if monthly_limit is not None else (300 if tier == "PREMIUM" else 30)

    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=email,
                password_hash="argon2id$mockhash",
                full_name=f"Test {role.title()}",
                timezone="Asia/Ho_Chi_Minh",
                role=role,
                tier=tier,
                premium_expires_at=premium_expires_at,
                is_locked=False,
            )
        )
        await session.flush()
        session.add(
            AIQuotaORM(
                id=uuid7(),
                user_id=user_id,
                monthly_limit=limit,
                used_calls=used_calls,
                reserved_calls=0,
                tokens_consumed=0,
                cycle_start=c_start,
                cycle_end=c_start + timedelta(days=30),
            )
        )
        await session.commit()

    token = JwtTokenProvider.create_access_token(
        user_id=user_id,
        email=email,
        role=role,
        tier=tier,
    )
    return user_id, token


async def _cleanup_users(*user_ids: UUID) -> None:
    if not user_ids:
        return
    async with async_session_factory() as session:
        event_ids = list(
            (
                await session.execute(
                    select(OutboxEventORM.id).where(OutboxEventORM.aggregate_id.in_(user_ids))
                )
            )
            .scalars()
            .all()
        )
        if event_ids:
            await session.execute(
                delete(ProcessedEventORM).where(ProcessedEventORM.event_id.in_(event_ids))
            )
            await session.execute(delete(OutboxEventORM).where(OutboxEventORM.id.in_(event_ids)))
        await session.execute(delete(NotificationORM).where(NotificationORM.user_id.in_(user_ids)))
        await session.execute(delete(RoadmapORM).where(RoadmapORM.user_id.in_(user_ids)))
        await session.execute(delete(GoalORM).where(GoalORM.user_id.in_(user_ids)))
        await session.execute(
            delete(PaymentTransactionORM).where(PaymentTransactionORM.user_id.in_(user_ids))
        )
        await session.execute(delete(UserORM).where(UserORM.id.in_(user_ids)))
        await session.commit()


def _live_gateway_settings(
    *,
    enable_payos: bool = True,
    enable_momo: bool = True,
    enable_vnpay: bool = True,
) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        debug=True,
        billing_release_mode="PAID_ENABLED",
        payment_provider="multi",
        secret_key=_JWT_SECRET,
        frontend_url="https://app.focusflow.vn",
        app_public_api_url="https://api.focusflow.vn",
        payos_client_id="payos-client-id" if enable_payos else "",
        payos_api_key="payos-api-key" if enable_payos else "",
        payos_checksum_key=_PAYOS_CHECKSUM_KEY if enable_payos else "",
        momo_partner_code=_MOMO_PARTNER_CODE if enable_momo else "",
        momo_access_key=_MOMO_ACCESS_KEY if enable_momo else "",
        momo_secret_key=_MOMO_SECRET_KEY if enable_momo else "",
        vnpay_tmn_code=_VNPAY_TMN_CODE if enable_vnpay else "",
        vnpay_hash_secret=_VNPAY_HASH_SECRET if enable_vnpay else "",
    )


@pytest.mark.asyncio
async def test_multi_method_checkout_reuse_switch_cancel_and_idor() -> None:
    owner_id, owner_token = await _seed_user()
    other_id, other_token = await _seed_user()
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}
    live_settings = _live_gateway_settings()

    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            app.dependency_overrides[get_payment_gateway_registry] = FakePaymentGatewayRegistry
            with (
                patch("src.account.presentation.deps.get_settings", return_value=live_settings),
                patch(
                    "src.account.presentation.billing_router.get_settings",
                    return_value=live_settings,
                ),
            ):
                # 1. Create VIETQR checkout -> reused_pending=False
                r1 = await client.post(
                    "/api/v1/account/billing/checkout",
                    json={"plan_code": "PREMIUM_MONTHLY", "payment_method": "VIETQR"},
                    headers=owner_headers,
                )
                assert r1.status_code == 200
                tx1 = r1.json()
                assert tx1["status"] == "PENDING"
                assert tx1["payment_method"] == "VIETQR"
                assert tx1["reused_pending"] is False
                assert tx1["payment_instructions"]["bank_bin"] == "970422"

                # 2. Same (plan, method) -> reused_pending=True, identical transaction_id
                r2 = await client.post(
                    "/api/v1/account/billing/checkout",
                    json={"plan_code": "PREMIUM_MONTHLY", "payment_method": "VIETQR"},
                    headers=owner_headers,
                )
                assert r2.status_code == 200
                tx2 = r2.json()
                assert tx2["transaction_id"] == tx1["transaction_id"]
                assert tx2["reused_pending"] is True

                # 3. Switch method to MOMO -> auto-cancels tx1 and creates new MOMO PENDING tx
                r3 = await client.post(
                    "/api/v1/account/billing/checkout",
                    json={"plan_code": "PREMIUM_MONTHLY", "payment_method": "MOMO"},
                    headers=owner_headers,
                )
                assert r3.status_code == 200
                tx3 = r3.json()
                assert tx3["transaction_id"] != tx1["transaction_id"]
                assert tx3["payment_method"] == "MOMO"
                assert tx3["reused_pending"] is False
                assert tx3["payment_instructions"]["deeplink"].startswith("momo://")

                tx1_after = await client.get(
                    f"/api/v1/account/billing/transactions/{tx1['transaction_id']}",
                    headers=owner_headers,
                )
                assert tx1_after.status_code == 200
                assert tx1_after.json()["status"] == "CANCELLED"

                # 4. Switch plan & method to VNPAY + PREMIUM_YEARLY -> auto-cancels tx3
                r4 = await client.post(
                    "/api/v1/account/billing/checkout",
                    json={"plan_code": "PREMIUM_YEARLY", "payment_method": "VNPAY"},
                    headers=owner_headers,
                )
                assert r4.status_code == 200
                tx4 = r4.json()
                assert tx4["payment_method"] == "VNPAY"
                assert tx4["plan_code"] == "PREMIUM_YEARLY"
                assert tx4["amount_vnd"] == 990_000
                assert tx4["reused_pending"] is False

                # 5. Get by ID and by ref succeed for owner, return 404 (IDOR) for another user
                by_ref_ok = await client.get(
                    f"/api/v1/account/billing/transactions/by-ref/{tx4['transaction_ref']}",
                    headers=owner_headers,
                )
                assert by_ref_ok.status_code == 200
                assert by_ref_ok.json()["id"] == tx4["transaction_id"]

                idor_by_id = await client.get(
                    f"/api/v1/account/billing/transactions/{tx4['transaction_id']}",
                    headers=other_headers,
                )
                assert idor_by_id.status_code == 404

                idor_by_ref = await client.get(
                    f"/api/v1/account/billing/transactions/by-ref/{tx4['transaction_ref']}",
                    headers=other_headers,
                )
                assert idor_by_ref.status_code == 404

                idor_cancel = await client.post(
                    f"/api/v1/account/billing/transactions/{tx4['transaction_id']}/cancel",
                    headers=other_headers,
                )
                assert idor_cancel.status_code == 404

                # 6. Manual cancel succeeds once, second cancel returns 409
                cancel_ok = await client.post(
                    f"/api/v1/account/billing/transactions/{tx4['transaction_id']}/cancel",
                    headers=owner_headers,
                )
                assert cancel_ok.status_code == 200
                assert cancel_ok.json()["status"] == "CANCELLED"

                cancel_again = await client.post(
                    f"/api/v1/account/billing/transactions/{tx4['transaction_id']}/cancel",
                    headers=owner_headers,
                )
                assert cancel_again.status_code == 409
    finally:
        app.dependency_overrides.pop(get_payment_gateway_registry, None)
        await _cleanup_users(owner_id, other_id)


@pytest.mark.asyncio
async def test_per_method_capability_gating_only_payos_vs_none_configured() -> None:
    user_id, token = await _seed_user()
    headers = {"Authorization": f"Bearer {token}"}

    payos_only = _live_gateway_settings(enable_payos=True, enable_momo=False, enable_vnpay=False)
    none_configured = _live_gateway_settings(
        enable_payos=False, enable_momo=False, enable_vnpay=False
    )

    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Only PayOS configured -> VIETQR enabled, MOMO & VNPAY disabled
            with (
                patch("src.account.presentation.deps.get_settings", return_value=payos_only),
                patch(
                    "src.account.presentation.billing_router.get_settings", return_value=payos_only
                ),
            ):
                cfg = (await client.get("/api/v1/account/billing/config")).json()
                assert cfg["checkout_enabled"] is True
                assert cfg["mock_confirm_enabled"] is False
                methods = {m["method"]: m for m in cfg["available_methods"]}
                assert methods["VIETQR"]["enabled"] is True
                assert methods["MOMO"]["enabled"] is False
                assert methods["VNPAY"]["enabled"] is False
                plans = {p["plan_code"]: p for p in cfg["plans"]}
                assert plans["PREMIUM_MONTHLY"]["duration_days"] == 30
                assert plans["PREMIUM_YEARLY"]["duration_days"] == 365

                # Attempting MOMO checkout fails closed with 503
                momo_attempt = await client.post(
                    "/api/v1/account/billing/checkout",
                    json={"plan_code": "PREMIUM_MONTHLY", "payment_method": "MOMO"},
                    headers=headers,
                )
                assert momo_attempt.status_code == 503

            # Zero gateways configured -> global fail closed
            with (
                patch("src.account.presentation.deps.get_settings", return_value=none_configured),
                patch(
                    "src.account.presentation.billing_router.get_settings",
                    return_value=none_configured,
                ),
            ):
                cfg_none = (await client.get("/api/v1/account/billing/config")).json()
                assert cfg_none["checkout_enabled"] is False
                assert all(not m["enabled"] for m in cfg_none["available_methods"])

                vietqr_attempt = await client.post(
                    "/api/v1/account/billing/checkout",
                    json={"plan_code": "PREMIUM_MONTHLY", "payment_method": "VIETQR"},
                    headers=headers,
                )
                assert vietqr_attempt.status_code == 503
    finally:
        await _cleanup_users(user_id)


@pytest.mark.asyncio
async def test_payos_momo_vnpay_webhooks_late_payment_and_profile_expiry() -> None:
    user_id, token = await _seed_user()
    headers = {"Authorization": f"Bearer {token}"}
    live_settings = _live_gateway_settings()
    now = datetime.now(UTC)

    payos_tx_id = uuid7()
    payos_order_code = str(int(now.timestamp() * 1000) % 900_000_000 + 100_000)
    momo_paid_id = uuid7()
    momo_paid_ref = f"FF-PM-{momo_paid_id.hex[:16].upper()}"
    momo_cancel_id = uuid7()
    momo_cancel_ref = f"FF-PM-{momo_cancel_id.hex[:16].upper()}"
    momo_fail_id = uuid7()
    momo_fail_ref = f"FF-PM-{momo_fail_id.hex[:16].upper()}"
    vnpay_tx_id = uuid7()
    vnpay_tx_ref = f"FF-PY-{vnpay_tx_id.hex[:16].upper()}"

    try:
        async with async_session_factory() as session:
            # Seed an EXPIRED PayOS transaction to test late payment reconciliation (BR-PAY-05)
            session.add(
                PaymentTransactionORM(
                    id=payos_tx_id,
                    user_id=user_id,
                    transaction_ref=f"FF-PM-{payos_tx_id.hex[:16].upper()}",
                    gateway_provider="PAYOS",
                    payment_method="VIETQR",
                    plan_code="PREMIUM_MONTHLY",
                    amount_vnd=99_000,
                    currency="VND",
                    status="EXPIRED",
                    expires_at=now - timedelta(minutes=5),
                    provider_order_id=payos_order_code,
                    created_at=now - timedelta(minutes=20),
                    updated_at=now - timedelta(minutes=5),
                )
            )
            # Seed 3 MoMo PENDING transactions (paid, cancelled, failed)
            for tx_id, tx_ref in (
                (momo_paid_id, momo_paid_ref),
                (momo_cancel_id, momo_cancel_ref),
                (momo_fail_id, momo_fail_ref),
            ):
                session.add(
                    PaymentTransactionORM(
                        id=tx_id,
                        user_id=user_id,
                        transaction_ref=tx_ref,
                        gateway_provider="MOMO",
                        payment_method="MOMO",
                        plan_code="PREMIUM_MONTHLY",
                        amount_vnd=99_000,
                        currency="VND",
                        status="PENDING",
                        expires_at=now + timedelta(minutes=15),
                        provider_order_id=str(tx_id),
                        created_at=now,
                        updated_at=now,
                    )
                )
            # Seed 1 VNPay PENDING yearly transaction
            session.add(
                PaymentTransactionORM(
                    id=vnpay_tx_id,
                    user_id=user_id,
                    transaction_ref=vnpay_tx_ref,
                    gateway_provider="VNPAY",
                    payment_method="VNPAY",
                    plan_code="PREMIUM_YEARLY",
                    amount_vnd=990_000,
                    currency="VND",
                    status="PENDING",
                    expires_at=now + timedelta(minutes=15),
                    provider_order_id=vnpay_tx_ref,
                    created_at=now,
                    updated_at=now,
                )
            )
            await session.commit()

        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            with (
                patch("src.account.presentation.deps.get_settings", return_value=live_settings),
                patch(
                    "src.account.presentation.billing_router.get_settings",
                    return_value=live_settings,
                ),
            ):
                # --- A. PayOS Webhook ---
                # 1. Invalid signature -> 401
                bad_payos = await client.post(
                    "/api/v1/account/billing/webhooks/payos",
                    json={
                        "code": "00",
                        "data": {"orderCode": int(payos_order_code)},
                        "signature": "bad",
                    },
                )
                assert bad_payos.status_code == 401

                # 2. PayOS Merchant Portal connectivity ping -> 200 {"success": True, "message": "ok"}
                ping_data: dict[str, Any] = {
                    "orderCode": 123,
                    "amount": 3000,
                    "description": "VQRIO123",
                    "accountNumber": "12345678",
                    "code": "00",
                    "currency": "VND",
                }
                ping_resp = await client.post(
                    "/api/v1/account/billing/webhooks/payos",
                    json={
                        "code": "00",
                        "desc": "success",
                        "success": True,
                        "data": ping_data,
                        "signature": compute_payos_webhook_signature(
                            ping_data, _PAYOS_CHECKSUM_KEY
                        ),
                    },
                )
                assert ping_resp.status_code == 200
                assert ping_resp.json() == {"success": True, "message": "ok"}

                # 3. Late PayOS payment (EXPIRED -> PAID, late_payment_reconciled=True)
                payos_data: dict[str, Any] = {
                    "orderCode": int(payos_order_code),
                    "amount": 99_000,
                    "description": "FF LATE PAY",
                    "reference": "FT2611270001",
                    "code": "00",
                    "currency": "VND",
                }
                payos_ok = await client.post(
                    "/api/v1/account/billing/webhooks/payos",
                    json={
                        "code": "00",
                        "desc": "success",
                        "success": True,
                        "data": payos_data,
                        "signature": compute_payos_webhook_signature(
                            payos_data, _PAYOS_CHECKSUM_KEY
                        ),
                    },
                )
                assert payos_ok.status_code == 200
                assert payos_ok.json() == {"success": True}

                async with async_session_factory() as session:
                    payos_row = (
                        await session.execute(
                            select(PaymentTransactionORM).where(
                                PaymentTransactionORM.id == payos_tx_id
                            )
                        )
                    ).scalar_one()
                    user_row = (
                        await session.execute(select(UserORM).where(UserORM.id == user_id))
                    ).scalar_one()
                    outbox_rows = list(
                        (
                            await session.execute(
                                select(OutboxEventORM).where(
                                    OutboxEventORM.aggregate_id == user_id,
                                    OutboxEventORM.event_type == "UserUpgradedToPremiumEvent",
                                )
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert payos_row.status == "PAID"
                    assert payos_row.late_payment_reconciled is True
                    assert payos_row.provider_txn_id == "FT2611270001"
                    assert user_row.tier == "PREMIUM"
                    assert user_row.premium_expires_at is not None
                    first_expiry = user_row.premium_expires_at
                    assert len(outbox_rows) == 1
                    first_event = outbox_rows[0]

                # Exercise account upgrade notification handler idempotently
                await _handle_user_upgraded_to_premium_notification(
                    first_event.id, dict(first_event.payload or {})
                )
                await _handle_user_upgraded_to_premium_notification(
                    first_event.id, dict(first_event.payload or {})
                )
                async with async_session_factory() as session:
                    notifs = list(
                        (
                            await session.execute(
                                select(NotificationORM).where(
                                    NotificationORM.user_id == user_id,
                                    NotificationORM.notification_type == "BILLING_UPGRADED",
                                )
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(notifs) == 1

                # Profile and /auth/me expose premium_expires_at
                profile_resp = await client.get("/api/v1/account/profile", headers=headers)
                assert profile_resp.status_code == 200
                assert profile_resp.json()["premium_expires_at"] is not None

                me_resp = await client.get("/api/v1/auth/me", headers=headers)
                assert me_resp.status_code == 200
                assert me_resp.json()["premium_expires_at"] is not None

                # --- B. MoMo IPN ---
                def _momo_body(
                    *, order_id: str, request_id: str, result_code: int, trans_id: int
                ) -> dict[str, Any]:
                    body: dict[str, Any] = {
                        "partnerCode": _MOMO_PARTNER_CODE,
                        "orderId": order_id,
                        "requestId": request_id,
                        "amount": 99_000,
                        "orderInfo": f"FocusFlow {order_id}",
                        "orderType": "momo_wallet",
                        "transId": trans_id,
                        "resultCode": result_code,
                        "message": "Successful" if result_code == 0 else "Failed",
                        "payType": "qr",
                        "responseTime": int(now.timestamp() * 1000),
                        "extraData": "",
                    }
                    body["signature"] = compute_momo_ipn_signature(
                        access_key=_MOMO_ACCESS_KEY,
                        payload=body,
                        secret_key=_MOMO_SECRET_KEY,
                    )
                    return body

                # Bad signature -> 401
                bad_momo = _momo_body(
                    order_id=momo_paid_ref,
                    request_id=str(momo_paid_id),
                    result_code=0,
                    trans_id=1001,
                )
                bad_momo["signature"] = "00" * 32
                assert (
                    await client.post("/api/v1/account/billing/webhooks/momo", json=bad_momo)
                ).status_code == 401

                # Valid PAID -> 204 and cumulative +30d expiry extension (BR-PAY-03)
                momo_ok = await client.post(
                    "/api/v1/account/billing/webhooks/momo",
                    json=_momo_body(
                        order_id=momo_paid_ref,
                        request_id=str(momo_paid_id),
                        result_code=0,
                        trans_id=1002,
                    ),
                )
                assert momo_ok.status_code == 204

                # Cancelled (1006) & Failed (41) -> 204 and status updated cleanly
                momo_cancel_resp = await client.post(
                    "/api/v1/account/billing/webhooks/momo",
                    json=_momo_body(
                        order_id=momo_cancel_ref,
                        request_id=str(momo_cancel_id),
                        result_code=1006,
                        trans_id=1003,
                    ),
                )
                assert momo_cancel_resp.status_code == 204

                momo_fail_resp = await client.post(
                    "/api/v1/account/billing/webhooks/momo",
                    json=_momo_body(
                        order_id=momo_fail_ref,
                        request_id=str(momo_fail_id),
                        result_code=41,
                        trans_id=1004,
                    ),
                )
                assert momo_fail_resp.status_code == 204

                async with async_session_factory() as session:
                    user_after_momo = (
                        await session.execute(select(UserORM).where(UserORM.id == user_id))
                    ).scalar_one()
                    assert user_after_momo.premium_expires_at is not None
                    assert user_after_momo.premium_expires_at > first_expiry + timedelta(days=29)
                    cancel_row = (
                        await session.execute(
                            select(PaymentTransactionORM).where(
                                PaymentTransactionORM.id == momo_cancel_id
                            )
                        )
                    ).scalar_one()
                    fail_row = (
                        await session.execute(
                            select(PaymentTransactionORM).where(
                                PaymentTransactionORM.id == momo_fail_id
                            )
                        )
                    ).scalar_one()
                    assert cancel_row.status == "CANCELLED"
                    assert fail_row.status == "FAILED"

                # --- C. VNPay IPN (GET) ---
                def _vnpay_qs(
                    *,
                    txn_ref: str,
                    amount_vnd: int,
                    resp_code: str = "00",
                    txn_status: str = "00",
                    tamper_sig: bool = False,
                ) -> str:
                    params = {
                        "vnp_TmnCode": _VNPAY_TMN_CODE,
                        "vnp_Amount": str(amount_vnd * 100),
                        "vnp_TxnRef": txn_ref,
                        "vnp_TransactionNo": "14455667",
                        "vnp_ResponseCode": resp_code,
                        "vnp_TransactionStatus": txn_status,
                        "vnp_OrderInfo": f"Thanh toan {txn_ref}",
                    }
                    sig = (
                        "bad" * 32
                        if tamper_sig
                        else compute_vnpay_signature(params, _VNPAY_HASH_SECRET)
                    )
                    params["vnp_SecureHash"] = sig
                    return urllib.parse.urlencode(params)

                # Invalid sig -> RspCode 97
                r97 = await client.get(
                    f"/api/v1/account/billing/webhooks/vnpay?{_vnpay_qs(txn_ref=vnpay_tx_ref, amount_vnd=990_000, tamper_sig=True)}"
                )
                assert r97.status_code == 200
                assert r97.json()["RspCode"] == "97"

                # Order not found -> RspCode 01
                r01 = await client.get(
                    f"/api/v1/account/billing/webhooks/vnpay?{_vnpay_qs(txn_ref='FF-PY-UNKNOWN0000000', amount_vnd=990_000)}"
                )
                assert r01.status_code == 200
                assert r01.json()["RspCode"] == "01"

                # Cross-provider confusion guard: VNPay IPN referencing a MoMo txn -> RspCode 01
                r_cross = await client.get(
                    f"/api/v1/account/billing/webhooks/vnpay?{_vnpay_qs(txn_ref=momo_paid_ref, amount_vnd=99_000)}"
                )
                assert r_cross.status_code == 200
                assert r_cross.json()["RspCode"] == "01"

                # Amount mismatch on non-00 outcome -> RspCode 04
                r04_cancel = await client.get(
                    f"/api/v1/account/billing/webhooks/vnpay?{_vnpay_qs(txn_ref=vnpay_tx_ref, amount_vnd=99_000, resp_code='24', txn_status='02')}"
                )
                assert r04_cancel.status_code == 200
                assert r04_cancel.json()["RspCode"] == "04"

                # Amount mismatch -> RspCode 04
                r04 = await client.get(
                    f"/api/v1/account/billing/webhooks/vnpay?{_vnpay_qs(txn_ref=vnpay_tx_ref, amount_vnd=99_000)}"
                )
                assert r04.status_code == 200
                assert r04.json()["RspCode"] == "04"

                # Valid payment -> RspCode 00
                r00 = await client.get(
                    f"/api/v1/account/billing/webhooks/vnpay?{_vnpay_qs(txn_ref=vnpay_tx_ref, amount_vnd=990_000)}"
                )
                assert r00.status_code == 200
                assert r00.json() == {"RspCode": "00", "Message": "Confirm Success"}

                # Replay -> RspCode 02 (already confirmed)
                r02 = await client.get(
                    f"/api/v1/account/billing/webhooks/vnpay?{_vnpay_qs(txn_ref=vnpay_tx_ref, amount_vnd=990_000)}"
                )
                assert r02.status_code == 200
                assert r02.json()["RspCode"] == "02"
    finally:
        await _cleanup_users(user_id)


@pytest.mark.asyncio
async def test_lifecycle_jobs_expiry_quota_reset_and_edf_downgrade() -> None:
    now = datetime.now(UTC)
    last_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(days=10)
    free_user_id, _ = await _seed_user(
        tier="FREE",
        used_calls=17,
        monthly_limit=30,
        cycle_start=last_month,
    )
    premium_user_id, _ = await _seed_user(
        tier="PREMIUM",
        premium_expires_at=now - timedelta(hours=2),
        used_calls=120,
        monthly_limit=300,
        cycle_start=last_month,
    )

    overdue_tx_id = uuid7()
    fresh_tx_id = uuid7()
    goal_id = uuid7()
    roadmap_ids: list[UUID] = []

    try:
        async with async_session_factory() as session:
            # 1. Seed overdue & fresh PENDING transactions for UC-ACC-08
            session.add(
                PaymentTransactionORM(
                    id=overdue_tx_id,
                    user_id=free_user_id,
                    transaction_ref=f"FF-PM-{overdue_tx_id.hex[:16].upper()}",
                    gateway_provider="PAYOS",
                    payment_method="VIETQR",
                    plan_code="PREMIUM_MONTHLY",
                    amount_vnd=99_000,
                    currency="VND",
                    status="PENDING",
                    expires_at=now - timedelta(minutes=1),
                    created_at=now - timedelta(minutes=16),
                    updated_at=now - timedelta(minutes=16),
                )
            )
            session.add(
                PaymentTransactionORM(
                    id=fresh_tx_id,
                    user_id=free_user_id,
                    transaction_ref=f"FF-PM-{fresh_tx_id.hex[:16].upper()}",
                    gateway_provider="PAYOS",
                    payment_method="VIETQR",
                    plan_code="PREMIUM_MONTHLY",
                    amount_vnd=99_000,
                    currency="VND",
                    status="PENDING",
                    expires_at=now + timedelta(minutes=10),
                    created_at=now,
                    updated_at=now,
                )
            )

            # 2. Seed 5 ACTIVE roadmaps for expired PREMIUM user with distinct EDF target_dates
            session.add(
                GoalORM(
                    id=goal_id,
                    user_id=premium_user_id,
                    title="EDF Downgrade Goal",
                    raw_description="Goal for testing UC-ACC-10 EDF pause",
                    status="ACTIVE",
                )
            )
            await session.flush()
            today = now.date()
            target_offsets = [5, 10, 15, 30, 60]
            for idx, offset_days in enumerate(target_offsets):
                rid = uuid7()
                roadmap_ids.append(rid)
                session.add(
                    RoadmapORM(
                        id=rid,
                        user_id=premium_user_id,
                        goal_id=goal_id,
                        title=f"Roadmap EDF #{idx + 1}",
                        status="ACTIVE",
                        start_date=today,
                        target_date=today + timedelta(days=offset_days),
                        weekly_reschedule_budget=3,
                        weekly_reschedule_used=1,
                    )
                )
            await session.commit()

        # Run UC-ACC-08: expire overdue pending payments
        expired_count = await sweep_expired_pending_payments(
            session_factory=async_session_factory,
            now=now,
        )
        assert expired_count >= 1
        async with async_session_factory() as session:
            overdue_row = (
                await session.execute(
                    select(PaymentTransactionORM).where(PaymentTransactionORM.id == overdue_tx_id)
                )
            ).scalar_one()
            fresh_row = (
                await session.execute(
                    select(PaymentTransactionORM).where(PaymentTransactionORM.id == fresh_tx_id)
                )
            ).scalar_one()
            assert overdue_row.status == "EXPIRED"
            assert fresh_row.status == "PENDING"

        # Run UC-ACC-09: monthly quota reset (first run resets both, second run is idempotent)
        reset_first = await reset_monthly_ai_quotas(
            session_factory=async_session_factory,
            now=now,
        )
        assert reset_first >= 2
        async with async_session_factory() as session:
            free_q = (
                await session.execute(select(AIQuotaORM).where(AIQuotaORM.user_id == free_user_id))
            ).scalar_one()
            prem_q = (
                await session.execute(
                    select(AIQuotaORM).where(AIQuotaORM.user_id == premium_user_id)
                )
            ).scalar_one()
            assert free_q.used_calls == 0
            assert free_q.monthly_limit == 30
            assert prem_q.used_calls == 0
            assert prem_q.monthly_limit == 300

        # Run UC-ACC-10: downgrade expired PREMIUM user -> FREE + emit UserDowngradedToFreeEvent
        downgraded = await downgrade_expired_premium_users(
            session_factory=async_session_factory,
            now=now,
        )
        assert downgraded >= 1

        async with async_session_factory() as session:
            downgraded_user = (
                await session.execute(select(UserORM).where(UserORM.id == premium_user_id))
            ).scalar_one()
            downgraded_quota = (
                await session.execute(
                    select(AIQuotaORM).where(AIQuotaORM.user_id == premium_user_id)
                )
            ).scalar_one()
            outbox_event = (
                await session.execute(
                    select(OutboxEventORM).where(
                        OutboxEventORM.aggregate_id == premium_user_id,
                        OutboxEventORM.event_type == "UserDowngradedToFreeEvent",
                    )
                )
            ).scalar_one()
            assert downgraded_user.tier == "FREE"
            assert downgraded_quota.monthly_limit == 30

        # Execute Planning EDF consumer & Account downgrade notification handler for the emitted event
        payload = dict(outbox_event.payload or {})
        paused_count = await consume_user_downgraded_to_free_event(
            event_id=str(outbox_event.id),
            user_id=str(premium_user_id),
            max_active_roadmaps=int(payload.get("max_active_roadmaps", 3)),
            expired_at=str(payload.get("expired_at") or ""),
            session_factory=async_session_factory,
        )
        assert paused_count == 2

        # Re-consuming the same event_id is idempotent (0 paused)
        paused_replay = await consume_user_downgraded_to_free_event(
            event_id=str(outbox_event.id),
            user_id=str(premium_user_id),
            max_active_roadmaps=3,
            session_factory=async_session_factory,
        )
        assert paused_replay == 0

        await _handle_user_downgraded_to_free_notification(outbox_event.id, payload)

        async with async_session_factory() as session:
            roadmaps = list(
                (
                    await session.execute(
                        select(RoadmapORM).where(RoadmapORM.user_id == premium_user_id)
                    )
                )
                .scalars()
                .all()
            )
            by_id = {r.id: r for r in roadmaps}
            # Earliest 3 target_dates stay ACTIVE; farthest 2 become PAUSED with reschedule_used unchanged
            for kept_id in roadmap_ids[:3]:
                assert by_id[kept_id].status == "ACTIVE"
                assert by_id[kept_id].weekly_reschedule_used == 1
            for paused_id in roadmap_ids[3:]:
                assert by_id[paused_id].status == "PAUSED"
                assert by_id[paused_id].weekly_reschedule_used == 1

            notif = (
                await session.execute(
                    select(NotificationORM).where(
                        NotificationORM.user_id == premium_user_id,
                        NotificationORM.notification_type == "BILLING_DOWNGRADED",
                    )
                )
            ).scalar_one()
            assert "Premium" in notif.title
    finally:
        await _cleanup_users(free_user_id, premium_user_id)


@pytest.mark.asyncio
async def test_admin_billing_transactions_and_manual_reconcile_rbac_and_audit() -> None:
    learner_id, learner_token = await _seed_user(role="LEARNER", tier="FREE")
    admin_id, admin_token = await _seed_user(role="ADMIN", tier="FREE")
    learner_headers = {"Authorization": f"Bearer {learner_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    now = datetime.now(UTC)

    expired_tx_id = uuid7()
    expired_tx_ref = f"FF-PM-{expired_tx_id.hex[:16].upper()}"

    try:
        async with async_session_factory() as session:
            session.add(
                PaymentTransactionORM(
                    id=expired_tx_id,
                    user_id=learner_id,
                    transaction_ref=expired_tx_ref,
                    gateway_provider="PAYOS",
                    payment_method="VIETQR",
                    plan_code="PREMIUM_MONTHLY",
                    amount_vnd=99_000,
                    currency="VND",
                    status="EXPIRED",
                    expires_at=now - timedelta(minutes=10),
                    created_at=now - timedelta(minutes=25),
                    updated_at=now - timedelta(minutes=10),
                )
            )
            await session.commit()

        # Use-case layer RBAC enforcement (independent of presentation layer)
        async with async_session_factory() as session:
            list_uc = AdminListBillingTransactionsUseCase(
                payment_repo=SqlAlchemyPaymentTransactionRepository(session)
            )
            with pytest.raises(BillingForbiddenError):
                await list_uc.execute(acting_user_role="LEARNER")

            rec_uc = AdminReconcilePaymentUseCase(
                payment_repo=SqlAlchemyPaymentTransactionRepository(session),
                user_repo=SqlAlchemyUserRepository(session),
                outbox_repo=SqlAlchemyOutboxRepository(session),
                uow=SqlAlchemyUnitOfWork(session),
            )
            with pytest.raises(BillingForbiddenError):
                await rec_uc.execute(
                    acting_admin_id=learner_id,
                    acting_user_role="LEARNER",
                    transaction_id=expired_tx_id,
                    request=AdminReconcileRequestDTO(
                        bank_ref_code="VCB123456",
                        reason="Attempt by learner",
                    ),
                )

        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # 1. Unauthenticated -> 401
            assert (await client.get("/api/v1/admin/billing/transactions")).status_code == 401

            # 2. Learner -> 403 on list & reconcile
            assert (
                await client.get("/api/v1/admin/billing/transactions", headers=learner_headers)
            ).status_code == 403
            assert (
                await client.post(
                    f"/api/v1/admin/billing/transactions/{expired_tx_id}/reconcile",
                    json={"bank_ref_code": "VCB999", "reason": "Learner forbidden"},
                    headers=learner_headers,
                )
            ).status_code == 403

            # 3. Admin list filtered by search & status
            list_resp = await client.get(
                f"/api/v1/admin/billing/transactions?status=EXPIRED&payment_method=VIETQR&search={expired_tx_ref}",
                headers=admin_headers,
            )
            assert list_resp.status_code == 200
            list_data = list_resp.json()
            assert list_data["total"] == 1
            assert list_data["items"][0]["id"] == str(expired_tx_id)
            assert list_data["items"][0]["user_id"] == str(learner_id)
            assert list_data["summary"]["expired_count"] >= 1

            # 4. Admin reconciles EXPIRED -> PAID with bank_ref_code & reason
            rec_resp = await client.post(
                f"/api/v1/admin/billing/transactions/{expired_tx_id}/reconcile",
                json={
                    "bank_ref_code": "VCB-STMT-20261127-88",
                    "reason": "Khớp sao kê Vietcombank chuyển khoản muộn",
                },
                headers=admin_headers,
            )
            assert rec_resp.status_code == 200
            rec_data = rec_resp.json()
            assert rec_data["status"] == "PAID"
            assert rec_data["manual_reconciled"] is True

            # 5. Reconciling already PAID -> 409
            rec_again = await client.post(
                f"/api/v1/admin/billing/transactions/{expired_tx_id}/reconcile",
                json={"bank_ref_code": "VCB-STMT-DUP", "reason": "Duplicate reconcile attempt"},
                headers=admin_headers,
            )
            assert rec_again.status_code == 409

        async with async_session_factory() as session:
            tx_row = (
                await session.execute(
                    select(PaymentTransactionORM).where(PaymentTransactionORM.id == expired_tx_id)
                )
            ).scalar_one()
            user_row = (
                await session.execute(select(UserORM).where(UserORM.id == learner_id))
            ).scalar_one()
            quota_row = (
                await session.execute(select(AIQuotaORM).where(AIQuotaORM.user_id == learner_id))
            ).scalar_one()
            outbox_row = (
                await session.execute(
                    select(OutboxEventORM).where(
                        OutboxEventORM.aggregate_id == learner_id,
                        OutboxEventORM.event_type == "UserUpgradedToPremiumEvent",
                    )
                )
            ).scalar_one()
            assert tx_row.manual_reconciled is True
            assert tx_row.bank_ref_code == "VCB-STMT-20261127-88"
            assert tx_row.reconciled_by_admin_id == admin_id
            assert tx_row.reconciled_at is not None
            assert user_row.tier == "PREMIUM"
            assert user_row.premium_expires_at is not None
            assert quota_row.monthly_limit == 300
            assert outbox_row.payload is not None
            assert json.loads(json.dumps(outbox_row.payload))["transaction_id"] == str(
                expired_tx_id
            )
    finally:
        await _cleanup_users(learner_id, admin_id)

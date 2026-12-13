from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest

from src.account.application.dtos.auth import (
    ConfirmPasswordResetCommand,
    GoogleAuthCommand,
    RegisterCommand,
    VerifyRegisterOtpCommand,
)
from src.account.application.dtos.billing import (
    AdminGatewayReconcileRequestDTO,
    VerifiedGatewayEventDTO,
)
from src.account.application.dtos.profile import ChangePasswordRequestDTO
from src.account.application.ports.payment_ports import (
    GatewayPaymentStatusDTO,
    PaymentTransactionRecordDTO,
)
from src.account.application.use_cases.auth.google_auth_use_case import GoogleAuthUseCase
from src.account.application.use_cases.auth.password_reset_otp_use_case import (
    ConfirmPasswordResetUseCase,
)
from src.account.application.use_cases.auth.register_otp_use_case import (
    VerifyRegisterOtpUseCase,
)
from src.account.application.use_cases.auth.register_use_case import RegisterUseCase
from src.account.application.use_cases.billing import (
    CancelBillingTransactionUseCase,
    SettlePaymentTransactionUseCase,
)
from src.account.application.use_cases.billing_lifecycle import (
    AdminGatewayReconcileUseCase,
    ExpirePendingPaymentsUseCase,
)
from src.account.application.use_cases.profile.change_password_use_case import (
    ChangePasswordUseCase,
)
from src.account.domain.services.password_hasher import PasswordHasher
from src.account.infrastructure.email.email_service import EmailService
from src.account.presentation import tasks as account_tasks
from src.account.public_api import PaymentFailedEvent
from src.shared_kernel.infrastructure.outbox.relay import get_registered_outbox_handlers


def _fake_settings(
    *, email_backend: str = "smtp", environment: str = "production"
) -> SimpleNamespace:
    return SimpleNamespace(
        email_backend=email_backend,
        environment=environment,
        email_from="FocusFlow Support <no-reply@focusflow.local>",
        email_host="smtp.example.com",
        email_port=587,
        email_user="mailer",
        email_pass="secret",
        otp_ttl_seconds=300,
        otp_max_attempts=3,
    )


class _DummyUoW:
    def __init__(self) -> None:
        self.committed = False

    async def __aenter__(self) -> _DummyUoW:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        return None


class _FakeOutboxRepo:
    def __init__(self) -> None:
        self.events: list[object] = []

    async def add_events(self, events: list[object]) -> None:
        self.events.extend(events)


def _sample_txn(
    *,
    user_id: UUID | None = None,
    status: str = "PENDING",
    plan_code: str = "PREMIUM_MONTHLY",
    amount_vnd: int = 99_000,
) -> PaymentTransactionRecordDTO:
    now = datetime.now(UTC)
    return PaymentTransactionRecordDTO(
        id=uuid4(),
        user_id=user_id or uuid4(),
        transaction_ref="FF-PM-TEST1234567890",
        gateway_provider="PAYOS",
        amount_vnd=amount_vnd,
        currency="VND",
        status=status,
        qr_code_url=None,
        webhook_signature_verified=False,
        paid_at=None,
        created_at=now - timedelta(minutes=20),
        updated_at=now - timedelta(minutes=20),
        payment_method="VIETQR",
        plan_code=plan_code,
        expires_at=now - timedelta(minutes=5),
    )


@pytest.mark.asyncio
async def test_smtp_failure_never_leaks_otp_to_stdout_stderr_or_logs(
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_otp = "849271"
    settings = _fake_settings(email_backend="smtp", environment="production")

    with (
        caplog.at_level(logging.DEBUG, logger="focusflow.email"),
        patch("src.account.infrastructure.email.email_service.get_settings", return_value=settings),
        patch(
            "src.account.infrastructure.email.email_service.aiosmtplib.send",
            new=AsyncMock(side_effect=RuntimeError("SMTP connection refused")),
        ),
        pytest.raises(RuntimeError, match="SMTP connection refused"),
    ):
        await EmailService.send_otp_email(
            to_email="learner@example.com",
            otp_code=secret_otp,
            purpose="register",
        )

    captured = capsys.readouterr()
    assert secret_otp not in captured.out
    assert secret_otp not in captured.err
    assert secret_otp not in caplog.text


@pytest.mark.asyncio
async def test_valid_smtp_send_succeeds_without_printing_otp(
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_otp = "513904"
    settings = _fake_settings(email_backend="smtp", environment="production")
    mock_send = AsyncMock(return_value=({}, "250 OK"))

    with (
        caplog.at_level(logging.DEBUG, logger="focusflow.email"),
        patch("src.account.infrastructure.email.email_service.get_settings", return_value=settings),
        patch("src.account.infrastructure.email.email_service.aiosmtplib.send", new=mock_send),
    ):
        await EmailService.send_otp_email(
            to_email="learner@example.com",
            otp_code=secret_otp,
            purpose="reset_password",
        )

    mock_send.assert_awaited_once()
    captured = capsys.readouterr()
    assert secret_otp not in captured.out
    assert secret_otp not in captured.err
    assert secret_otp not in caplog.text


@pytest.mark.asyncio
async def test_overdue_alert_email_dispatches_via_smtp_without_console_bypass(
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = _fake_settings(email_backend="console", environment="production")
    mock_send = AsyncMock(return_value=({}, "250 OK"))

    with (
        patch("src.account.infrastructure.email.email_service.get_settings", return_value=settings),
        patch("src.account.infrastructure.email.email_service.aiosmtplib.send", new=mock_send),
    ):
        await EmailService.send_overdue_alert_email(
            to_email="learner@example.com",
            overdue_task_titles=["Ôn tập Python"],
            remaining_reschedule_budget=2,
        )

    mock_send.assert_awaited_once()
    sent_msg: EmailMessage = mock_send.await_args.args[0]
    assert sent_msg.is_multipart()
    body_types = {part.get_content_type() for part in sent_msg.walk()}
    assert "text/plain" in body_types
    assert "text/html" in body_types
    captured = capsys.readouterr()
    assert "MOCK EMAIL DISPATCH" not in captured.out


@pytest.mark.asyncio
async def test_all_eight_email_methods_send_multipart_and_mask_recipient_in_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = _fake_settings()  # intentionally lacks frontend_url
    mock_send = AsyncMock(return_value=({}, "250 OK"))
    raw_email = "nguyen.an@focusflow.edu.vn"

    with (
        caplog.at_level(logging.INFO, logger="focusflow.email"),
        patch("src.account.infrastructure.email.email_service.get_settings", return_value=settings),
        patch("src.account.infrastructure.email.email_service.aiosmtplib.send", new=mock_send),
    ):
        await EmailService.send_otp_email(raw_email, "112233", "register")
        await EmailService.send_otp_email(raw_email, "445566", "reset_password")
        await EmailService.send_welcome_email(raw_email, "Nguyễn An")
        await EmailService.send_password_changed_email(
            raw_email, "Nguyễn An", "13/12/2026 17:30 (Asia/Ho_Chi_Minh)"
        )
        await EmailService.send_overdue_alert_email(raw_email, ["Học FastAPI"], 2)
        await EmailService.send_payment_success_email(
            raw_email,
            "Nguyễn An",
            "Premium Hàng Tháng",
            99_000,
            "FF-PM-1234",
            "12/01/2027 17:30 (Asia/Ho_Chi_Minh)",
        )
        await EmailService.send_payment_failed_email(
            raw_email,
            "Nguyễn An",
            "Premium Hàng Tháng",
            99_000,
            "FF-PM-1234",
            "Thẻ bị từ chối",
            "thất bại",
        )
        await EmailService.send_subscription_downgraded_email(
            raw_email,
            "Nguyễn An",
            "13/12/2026 00:10 (Asia/Ho_Chi_Minh)",
            max_active_roadmaps=3,
        )

    assert mock_send.await_count == 8
    for call in mock_send.await_args_list:
        sent_msg: EmailMessage = call.args[0]
        body_types = {part.get_content_type() for part in sent_msg.walk()}
        assert {"text/plain", "text/html"}.issubset(body_types)
        assert call.kwargs["start_tls"] is True

    assert raw_email not in caplog.text
    assert "112233" not in caplog.text
    assert "445566" not in caplog.text
    assert "n***@focusflow.edu.vn" in caplog.text


@pytest.mark.asyncio
async def test_non_blocking_methods_swallow_smtp_error_when_raise_on_error_false(
    caplog: pytest.LogCaptureFixture,
) -> None:
    settings = _fake_settings()
    with (
        caplog.at_level(logging.ERROR, logger="focusflow.email"),
        patch("src.account.infrastructure.email.email_service.get_settings", return_value=settings),
        patch(
            "src.account.infrastructure.email.email_service.aiosmtplib.send",
            new=AsyncMock(side_effect=RuntimeError("SMTP down")),
        ),
    ):
        await EmailService.send_welcome_email("learner@example.com", "An", raise_on_error=False)
        await EmailService.send_password_changed_email(
            "learner@example.com", "An", "13/12/2026 17:30", raise_on_error=False
        )

    assert "learner@example.com" not in caplog.text
    assert "l***@example.com" in caplog.text


@pytest.mark.asyncio
async def test_register_and_verify_otp_use_cases_send_welcome_email_non_blocking() -> None:
    saved_user = SimpleNamespace(
        id=uuid4(),
        email="newlearner@example.com",
        full_name="Lê An",
        role="LEARNER",
        tier="FREE",
        created_at=datetime.now(UTC),
    )

    user_repo = AsyncMock()
    user_repo.find_by_email.return_value = None
    user_repo.create_user_with_quota.return_value = saved_user

    token_provider = MagicMock()
    token_provider.create_access_token.return_value = "access-tok"
    token_provider.create_refresh_token.return_value = "refresh-tok"
    token_provider.hash_token.return_value = "refresh-hash"

    refresh_repo = AsyncMock()
    email_service = AsyncMock()
    email_service.send_welcome_email.side_effect = RuntimeError("SMTP unreachable")

    register_uc = RegisterUseCase(
        user_repo=user_repo,
        token_provider=token_provider,
        refresh_token_repo=refresh_repo,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        email_service=email_service,
    )
    res = await register_uc.execute(
        RegisterCommand(
            email="newlearner@example.com",
            password="StrongPassword123!",
            full_name="Lê An",
        )
    )
    assert res.user.email == "newlearner@example.com"
    email_service.send_welcome_email.assert_awaited_once_with(
        to_email="newlearner@example.com", full_name="Lê An"
    )

    # VerifyRegisterOtpUseCase also sends welcome email non-blocking
    email_service.send_welcome_email.reset_mock()
    otp_repo = AsyncMock()
    otp_repo.verify_and_consume_otp.return_value = (
        True,
        "OK",
        {"full_name": "Lê An", "password_hash": "hashed"},
    )
    verify_uc = VerifyRegisterOtpUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
        token_provider=token_provider,
        refresh_token_repo=refresh_repo,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        email_service=email_service,
    )
    res_otp = await verify_uc.execute(
        VerifyRegisterOtpCommand(email="newlearner@example.com", otp_code="123456")
    )
    assert res_otp.user.email == "newlearner@example.com"
    email_service.send_welcome_email.assert_awaited_once_with(
        to_email="newlearner@example.com", full_name="Lê An"
    )


@pytest.mark.asyncio
async def test_google_auth_sends_welcome_email_only_for_new_users() -> None:
    google_user = SimpleNamespace(
        id=uuid4(),
        email="sso@example.com",
        full_name="SSO User",
        role="LEARNER",
        tier="FREE",
        is_locked=False,
        created_at=datetime.now(UTC),
    )
    auth_service = MagicMock()
    auth_service.verify_id_token.return_value = {
        "email": "sso@example.com",
        "email_verified": True,
        "name": "SSO User",
    }
    token_provider = MagicMock()
    token_provider.create_access_token.return_value = "access-tok"
    token_provider.create_refresh_token.return_value = "refresh-tok"
    token_provider.hash_token.return_value = "refresh-hash"

    # Case 1: New user -> welcome email sent (and SMTP error swallowed)
    user_repo_new = AsyncMock()
    user_repo_new.find_by_email.return_value = None
    user_repo_new.create_user_with_quota.return_value = google_user
    email_service_new = AsyncMock()
    email_service_new.send_welcome_email.side_effect = RuntimeError("SMTP down")

    uc_new = GoogleAuthUseCase(
        user_repo=user_repo_new,
        auth_service=auth_service,
        token_provider=token_provider,
        refresh_token_repo=AsyncMock(),
        uow=_DummyUoW(),  # type: ignore[arg-type]
        email_service=email_service_new,
    )
    await uc_new.execute(GoogleAuthCommand(id_token="valid-id-token"))
    email_service_new.send_welcome_email.assert_awaited_once_with(
        to_email="sso@example.com", full_name="SSO User"
    )

    # Case 2: Existing user -> welcome email NOT sent
    user_repo_existing = AsyncMock()
    user_repo_existing.find_by_email.return_value = google_user
    email_service_existing = AsyncMock()

    uc_existing = GoogleAuthUseCase(
        user_repo=user_repo_existing,
        auth_service=auth_service,
        token_provider=token_provider,
        refresh_token_repo=AsyncMock(),
        uow=_DummyUoW(),  # type: ignore[arg-type]
        email_service=email_service_existing,
    )
    await uc_existing.execute(GoogleAuthCommand(id_token="valid-id-token"))
    email_service_existing.send_welcome_email.assert_not_awaited()


@pytest.mark.asyncio
async def test_password_change_and_reset_send_security_email_non_blocking() -> None:
    user_id = uuid4()
    hashed_old = PasswordHasher.hash_password("OldPassword123!")
    user = SimpleNamespace(
        id=user_id,
        email="learner@example.com",
        full_name="Trần Minh",
        password_hash=hashed_old,
        timezone="Asia/Ho_Chi_Minh",
    )

    user_repo = AsyncMock()
    user_repo.find_by_id.return_value = user
    user_repo.find_by_email.return_value = user

    email_service = AsyncMock()
    email_service.send_password_changed_email.side_effect = RuntimeError("SMTP error")

    change_uc = ChangePasswordUseCase(
        user_repo=user_repo,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        refresh_token_repo=AsyncMock(),
        email_service=email_service,
    )
    change_res = await change_uc.execute(
        user_id,
        ChangePasswordRequestDTO(
            current_password="OldPassword123!",
            new_password="NewStrongPassword456!",
        ),
    )
    assert "thành công" in change_res["message"]
    email_service.send_password_changed_email.assert_awaited_once()
    call_kwargs = email_service.send_password_changed_email.await_args.kwargs
    assert call_kwargs["to_email"] == "learner@example.com"
    assert call_kwargs["full_name"] == "Trần Minh"
    assert "Asia/Ho_Chi_Minh" in call_kwargs["changed_at_display"]

    # ConfirmPasswordResetUseCase also dispatches security email non-blocking
    email_service.send_password_changed_email.reset_mock()
    otp_repo = AsyncMock()
    otp_repo.consume_reset_token.return_value = "learner@example.com"

    reset_uc = ConfirmPasswordResetUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        refresh_token_repo=AsyncMock(),
        email_service=email_service,
    )
    reset_msg = await reset_uc.execute(
        ConfirmPasswordResetCommand(
            email="learner@example.com",
            reset_token="valid-reset-token",
            new_password="AnotherStrongPassword789!",
        )
    )
    assert "thành công" in reset_msg
    email_service.send_password_changed_email.assert_awaited_once()


@pytest.mark.asyncio
async def test_billing_failed_cancelled_expired_emit_payment_failed_event() -> None:
    pending_txn = _sample_txn(status="PENDING")
    cancelled_txn = _sample_txn(user_id=pending_txn.user_id, status="CANCELLED")
    failed_txn = _sample_txn(user_id=pending_txn.user_id, status="FAILED")
    expired_txn = _sample_txn(user_id=pending_txn.user_id, status="EXPIRED")

    # 1. CancelBillingTransactionUseCase -> CANCELLED event
    outbox_cancel = _FakeOutboxRepo()
    payment_repo_cancel = AsyncMock()
    payment_repo_cancel.find_by_id_for_update.return_value = pending_txn
    payment_repo_cancel.mark_cancelled.return_value = cancelled_txn
    gateway_registry = MagicMock()
    gateway_registry.get_gateway_by_provider.return_value = None

    cancel_uc = CancelBillingTransactionUseCase(
        payment_repo=payment_repo_cancel,
        gateway_registry=gateway_registry,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        outbox_repo=outbox_cancel,  # type: ignore[arg-type]
    )
    await cancel_uc.execute(user_id=pending_txn.user_id, transaction_id=pending_txn.id)
    assert len(outbox_cancel.events) == 1
    assert isinstance(outbox_cancel.events[0], PaymentFailedEvent)
    assert outbox_cancel.events[0].status == "CANCELLED"

    # 2. SettlePaymentTransactionUseCase.execute_gateway_event -> FAILED event
    outbox_fail = _FakeOutboxRepo()
    payment_repo_fail = AsyncMock()
    payment_repo_fail.find_by_ref_for_update.return_value = pending_txn
    payment_repo_fail.mark_failed.return_value = failed_txn
    settle_uc = SettlePaymentTransactionUseCase(
        payment_repo=payment_repo_fail,
        user_repo=AsyncMock(),
        uow=_DummyUoW(),  # type: ignore[arg-type]
        outbox_repo=outbox_fail,  # type: ignore[arg-type]
    )
    await settle_uc.execute_gateway_event(
        event=VerifiedGatewayEventDTO(
            provider="PAYOS",
            outcome="FAILED",
            transaction_ref=pending_txn.transaction_ref,
            amount_vnd=pending_txn.amount_vnd,
            currency="VND",
            failure_reason="Gateway declined",
        )
    )
    assert len(outbox_fail.events) == 1
    assert isinstance(outbox_fail.events[0], PaymentFailedEvent)
    assert outbox_fail.events[0].status == "FAILED"
    assert outbox_fail.events[0].failure_reason == "Gateway declined"

    # 3. ExpirePendingPaymentsUseCase -> EXPIRED event
    outbox_expire = _FakeOutboxRepo()
    payment_repo_expire = AsyncMock()
    payment_repo_expire.expire_overdue_pending_batch.return_value = [expired_txn]
    expire_uc = ExpirePendingPaymentsUseCase(
        payment_repo=payment_repo_expire,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        outbox_repo=outbox_expire,  # type: ignore[arg-type]
    )
    expired_count = await expire_uc.execute()
    assert expired_count == 1
    assert len(outbox_expire.events) == 1
    assert isinstance(outbox_expire.events[0], PaymentFailedEvent)
    assert outbox_expire.events[0].status == "EXPIRED"

    # 4. AdminGatewayReconcileUseCase -> FAILED sync event
    outbox_admin = _FakeOutboxRepo()
    payment_repo_admin = AsyncMock()
    payment_repo_admin.find_by_id.return_value = pending_txn
    payment_repo_admin.find_by_id_for_update.return_value = pending_txn
    payment_repo_admin.mark_failed.return_value = failed_txn
    gw_mock = AsyncMock()
    gw_mock.query_payment_status.return_value = GatewayPaymentStatusDTO(
        status="FAILED", message="Bank rejected"
    )
    gw_registry_admin = MagicMock()
    gw_registry_admin.get_gateway_by_provider.return_value = gw_mock
    admin_uc = AdminGatewayReconcileUseCase(
        payment_repo=payment_repo_admin,
        gateway_registry=gw_registry_admin,
        settle_use_case=AsyncMock(),
        uow=_DummyUoW(),  # type: ignore[arg-type]
        outbox_repo=outbox_admin,  # type: ignore[arg-type]
    )
    await admin_uc.execute(
        acting_admin_id=uuid4(),
        acting_user_role="ADMIN",
        transaction_id=pending_txn.id,
        request=AdminGatewayReconcileRequestDTO(reason="Check gateway status"),
    )
    assert len(outbox_admin.events) == 1
    assert isinstance(outbox_admin.events[0], PaymentFailedEvent)
    assert outbox_admin.events[0].status == "FAILED"


def test_account_billing_email_outbox_handlers_registered() -> None:
    handlers = get_registered_outbox_handlers()
    upgraded_names = {name for name, _ in handlers.get("UserUpgradedToPremiumEvent", [])}
    failed_names = {name for name, _ in handlers.get("PaymentFailedEvent", [])}
    downgraded_names = {name for name, _ in handlers.get("UserDowngradedToFreeEvent", [])}

    assert "account.user_upgraded_email" in upgraded_names
    assert "account.payment_failed_email" in failed_names
    assert "account.user_downgraded_email" in downgraded_names


@pytest.mark.asyncio
async def test_outbox_email_dispatchers_fall_back_when_taskiq_unavailable() -> None:
    with (
        patch.object(
            account_tasks.send_welcome_email_task,
            "kiq",
            new=AsyncMock(side_effect=RuntimeError("Redis unavailable")),
        ),
        patch.object(
            EmailService,
            "send_welcome_email",
            new=AsyncMock(),
        ) as direct_welcome,
    ):
        await account_tasks.dispatch_welcome_email("a@example.com", "An")
        direct_welcome.assert_awaited_once_with(
            to_email="a@example.com", full_name="An", raise_on_error=False
        )

    with (
        patch.object(
            account_tasks.send_password_changed_email_task,
            "kiq",
            new=AsyncMock(side_effect=RuntimeError("Redis unavailable")),
        ),
        patch.object(
            EmailService,
            "send_password_changed_email",
            new=AsyncMock(),
        ) as direct_pwd,
    ):
        await account_tasks.dispatch_password_changed_email(
            "a@example.com", "An", "13/12/2026 17:30"
        )
        direct_pwd.assert_awaited_once_with(
            to_email="a@example.com",
            full_name="An",
            changed_at_display="13/12/2026 17:30",
            raise_on_error=False,
        )


@pytest.mark.asyncio
async def test_billing_email_tasks_enforce_idempotency_via_processed_events() -> None:
    user_id = uuid4()
    event_id = uuid4()
    txn = _sample_txn(user_id=user_id, status="PAID", amount_vnd=990_000)
    user = SimpleNamespace(
        id=user_id,
        email="premium@example.com",
        full_name="Lê Thu Hà",
        timezone="Asia/Ho_Chi_Minh",
    )

    processed: set[tuple[UUID, str]] = set()

    class _FakeSession:
        async def __aenter__(self) -> _FakeSession:
            return self

        async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
            return None

        async def commit(self) -> None:
            return None

    class _FakeOutboxRepoIdem:
        def __init__(self, _session: object) -> None:
            pass

        async def is_event_processed(self, ev_id: UUID, handler_name: str) -> bool:
            return (ev_id, handler_name) in processed

        async def mark_event_processed(self, ev_id: UUID, handler_name: str) -> None:
            processed.add((ev_id, handler_name))

    class _FakeUserRepo:
        def __init__(self, _session: object) -> None:
            pass

        async def find_by_id(self, _uid: UUID) -> object:
            return user

    class _FakePaymentRepo:
        def __init__(self, _session: object) -> None:
            pass

        async def find_by_id(self, _tid: UUID) -> PaymentTransactionRecordDTO:
            return txn

    send_success_mock = AsyncMock()
    send_failed_mock = AsyncMock()
    send_downgraded_mock = AsyncMock()

    with (
        patch(
            "src.shared_kernel.infrastructure.outbox.repository.SqlAlchemyOutboxRepository",
            _FakeOutboxRepoIdem,
        ),
        patch(
            "src.account.infrastructure.repositories.user_repository.SqlAlchemyUserRepository",
            _FakeUserRepo,
        ),
        patch(
            "src.account.infrastructure.repositories.payment_transaction_repository.SqlAlchemyPaymentTransactionRepository",
            _FakePaymentRepo,
        ),
        patch.object(EmailService, "send_payment_success_email", send_success_mock),
        patch.object(EmailService, "send_payment_failed_email", send_failed_mock),
        patch.object(EmailService, "send_subscription_downgraded_email", send_downgraded_mock),
    ):
        first = await account_tasks.send_payment_success_email_task(
            user_id=str(user_id),
            plan_code="PREMIUM_YEARLY",
            transaction_id=str(txn.id),
            premium_expires_at="2027-12-13T10:00:00+00:00",
            event_id=str(event_id),
            session_factory=_FakeSession,
        )
        second = await account_tasks.send_payment_success_email_task(
            user_id=str(user_id),
            plan_code="PREMIUM_YEARLY",
            transaction_id=str(txn.id),
            premium_expires_at="2027-12-13T10:00:00+00:00",
            event_id=str(event_id),
            session_factory=_FakeSession,
        )
        assert first is True
        assert second is False
        send_success_mock.assert_awaited_once()
        assert send_success_mock.await_args.kwargs["amount_vnd"] == 990_000
        assert send_success_mock.await_args.kwargs["transaction_ref"] == txn.transaction_ref

        ev_fail = uuid4()
        assert (
            await account_tasks.send_payment_failed_email_task(
                user_id=str(user_id),
                transaction_ref=txn.transaction_ref,
                plan_code="PREMIUM_MONTHLY",
                amount_vnd=99_000,
                status="EXPIRED",
                failure_reason="Hết hạn",
                event_id=str(ev_fail),
                session_factory=_FakeSession,
            )
            is True
        )
        assert (
            await account_tasks.send_payment_failed_email_task(
                user_id=str(user_id),
                transaction_ref=txn.transaction_ref,
                plan_code="PREMIUM_MONTHLY",
                amount_vnd=99_000,
                status="EXPIRED",
                failure_reason="Hết hạn",
                event_id=str(ev_fail),
                session_factory=_FakeSession,
            )
            is False
        )
        send_failed_mock.assert_awaited_once()
        assert send_failed_mock.await_args.kwargs["status_label"] == "đã hết hạn"

        ev_down = uuid4()
        assert (
            await account_tasks.send_subscription_downgraded_email_task(
                user_id=str(user_id),
                expired_at="2026-12-13T00:10:00+00:00",
                max_active_roadmaps=3,
                event_id=str(ev_down),
                session_factory=_FakeSession,
            )
            is True
        )
        assert (
            await account_tasks.send_subscription_downgraded_email_task(
                user_id=str(user_id),
                expired_at="2026-12-13T00:10:00+00:00",
                max_active_roadmaps=3,
                event_id=str(ev_down),
                session_factory=_FakeSession,
            )
            is False
        )
        send_downgraded_mock.assert_awaited_once()

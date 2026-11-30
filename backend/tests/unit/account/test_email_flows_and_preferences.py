from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.account.application.dtos.auth import (
    ConfirmPasswordResetCommand,
    GoogleAuthCommand,
    VerifyRegisterOtpCommand,
)
from src.account.application.dtos.profile import (
    ChangePasswordRequestDTO,
    NotificationPreferencesDTO,
    UpdateProfileRequestDTO,
)
from src.account.application.use_cases.auth.google_auth_use_case import GoogleAuthUseCase
from src.account.application.use_cases.auth.password_reset_otp_use_case import (
    ConfirmPasswordResetUseCase,
)
from src.account.application.use_cases.auth.register_otp_use_case import (
    VerifyRegisterOtpUseCase,
)
from src.account.application.use_cases.profile.change_password_use_case import (
    ChangePasswordUseCase,
)
from src.account.application.use_cases.profile.update_profile_use_case import (
    GetProfileUseCase,
    UpdateProfileUseCase,
)
from src.account.domain.services.password_hasher import PasswordHasher
from src.account.presentation.tasks import (
    send_dormant_roadmap_reminder_email_task,
    send_overdue_task_alert_email_task,
    send_premium_downgraded_email_task,
    send_premium_upgraded_email_task,
)
from src.planning.presentation.tasks import sweep_dormant_roadmaps


class _DummyUoW:
    def __init__(self) -> None:
        self.committed = False

    async def __aenter__(self) -> _DummyUoW:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        return None


def _make_user(
    *,
    email: str = "learner@focusflow.vn",
    full_name: str = "Minh Anh",
    password: str = "OldPass123!",
    prefs: dict[str, bool] | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        email=email,
        full_name=full_name,
        password_hash=PasswordHasher.hash_password(password),
        timezone="Asia/Ho_Chi_Minh",
        role="LEARNER",
        tier="FREE",
        is_locked=False,
        premium_expires_at=None,
        notification_preferences=prefs
        if prefs is not None
        else {"overdue_task_alerts": True, "dormant_roadmap_reminders": True},
        created_at=datetime.now(UTC),
    )


class _InMemoryUserRepo:
    def __init__(self, initial: list[SimpleNamespace] | None = None) -> None:
        self.by_id: dict[uuid.UUID, SimpleNamespace] = {}
        self.by_email: dict[str, SimpleNamespace] = {}
        for u in initial or []:
            self.by_id[u.id] = u
            self.by_email[u.email] = u

    async def find_by_email(self, email: str) -> SimpleNamespace | None:
        return self.by_email.get(email.lower().strip())

    async def find_by_id(self, user_id: uuid.UUID) -> SimpleNamespace | None:
        return self.by_id.get(user_id)

    async def create_user_with_quota(self, user: Any, quota: Any = None) -> SimpleNamespace:
        _ = quota
        record = SimpleNamespace(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            password_hash=user.password_hash,
            timezone=user.timezone,
            role=user.role,
            tier=user.tier,
            is_locked=user.is_locked,
            notification_preferences=dict(user.notification_preferences),
            created_at=datetime.now(UTC),
        )
        self.by_id[record.id] = record
        self.by_email[record.email] = record
        return record

    async def update_password(self, user_id: uuid.UUID, password_hash: str) -> None:
        if user_id in self.by_id:
            self.by_id[user_id].password_hash = password_hash

    async def update_profile(
        self,
        user_id: uuid.UUID,
        full_name: str,
        timezone: str,
        notification_preferences: dict[str, bool] | None = None,
    ) -> SimpleNamespace | None:
        user = self.by_id.get(user_id)
        if user is not None:
            user.full_name = full_name
            user.timezone = timezone
            if notification_preferences is not None:
                user.notification_preferences = dict(notification_preferences)
        return user


@pytest.mark.asyncio
async def test_verify_register_otp_dispatches_welcome_email_fail_open() -> None:
    repo = _InMemoryUserRepo()
    otp_repo = MagicMock()
    otp_repo.verify_and_consume_otp = AsyncMock(
        return_value=(
            True,
            "OK",
            {
                "full_name": "Lan Anh",
                "email": "lan@focusflow.vn",
                "password_hash": PasswordHasher.hash_password("Secret123!"),
            },
        )
    )
    token_provider = MagicMock()
    token_provider.create_access_token.return_value = "access-tok"
    token_provider.create_refresh_token.return_value = "refresh-tok"
    token_provider.hash_token.return_value = "hashed-tok"
    refresh_repo = MagicMock()
    refresh_repo.save_refresh_token = AsyncMock()
    email_service = MagicMock()
    email_service.send_welcome_email = AsyncMock(side_effect=RuntimeError("SMTP down"))

    uc = VerifyRegisterOtpUseCase(
        user_repo=repo,  # type: ignore[arg-type]
        otp_repo=otp_repo,
        token_provider=token_provider,
        refresh_token_repo=refresh_repo,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        email_service=email_service,
    )

    result = await uc.execute(VerifyRegisterOtpCommand(email="lan@focusflow.vn", otp_code="123456"))
    assert result.user.email == "lan@focusflow.vn"
    email_service.send_welcome_email.assert_awaited_once_with(
        to_email="lan@focusflow.vn",
        full_name="Lan Anh",
    )


@pytest.mark.asyncio
async def test_google_auth_sends_welcome_only_for_new_users() -> None:
    existing = _make_user(email="existing@focusflow.vn", full_name="Existing User")
    repo = _InMemoryUserRepo([existing])
    auth_service = MagicMock()
    token_provider = MagicMock()
    token_provider.create_access_token.return_value = "access-tok"
    token_provider.create_refresh_token.return_value = "refresh-tok"
    token_provider.hash_token.return_value = "hashed-tok"
    refresh_repo = MagicMock()
    refresh_repo.save_refresh_token = AsyncMock()
    email_service = MagicMock()
    email_service.send_welcome_email = AsyncMock()

    uc = GoogleAuthUseCase(
        user_repo=repo,  # type: ignore[arg-type]
        auth_service=auth_service,
        token_provider=token_provider,
        refresh_token_repo=refresh_repo,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        email_service=email_service,
    )

    # Existing user -> no welcome email
    auth_service.verify_id_token.return_value = {
        "email": "existing@focusflow.vn",
        "email_verified": True,
        "name": "Existing User",
    }
    await uc.execute(GoogleAuthCommand(id_token="tok-existing"))
    email_service.send_welcome_email.assert_not_awaited()

    # New user -> welcome email sent
    auth_service.verify_id_token.return_value = {
        "email": "brandnew@focusflow.vn",
        "email_verified": True,
        "name": "New Learner",
    }
    await uc.execute(GoogleAuthCommand(id_token="tok-new"))
    email_service.send_welcome_email.assert_awaited_once_with(
        to_email="brandnew@focusflow.vn",
        full_name="New Learner",
    )


@pytest.mark.asyncio
async def test_password_reset_and_change_password_send_confirmation_email_fail_open() -> None:
    user = _make_user(email="sec@focusflow.vn", full_name="Security User", password="OldPass123!")
    repo = _InMemoryUserRepo([user])
    otp_repo = MagicMock()
    otp_repo.consume_reset_token = AsyncMock(return_value="sec@focusflow.vn")
    refresh_repo = MagicMock()
    refresh_repo.revoke_all_for_user = AsyncMock()
    email_service = MagicMock()
    email_service.send_password_changed_email = AsyncMock(side_effect=RuntimeError("Mailpit down"))

    reset_uc = ConfirmPasswordResetUseCase(
        user_repo=repo,  # type: ignore[arg-type]
        otp_repo=otp_repo,
        uow=_DummyUoW(),  # type: ignore[arg-type]
        refresh_token_repo=refresh_repo,
        email_service=email_service,
    )
    msg = await reset_uc.execute(
        ConfirmPasswordResetCommand(
            email="sec@focusflow.vn",
            reset_token="valid-reset-token",
            new_password="NewPassword123!",
        )
    )
    assert "thành công" in msg
    assert email_service.send_password_changed_email.await_count == 1

    # Now test ChangePasswordUseCase with the updated password
    change_uc = ChangePasswordUseCase(
        user_repo=repo,  # type: ignore[arg-type]
        uow=_DummyUoW(),  # type: ignore[arg-type]
        refresh_token_repo=refresh_repo,
        email_service=email_service,
    )
    res = await change_uc.execute(
        user.id,
        ChangePasswordRequestDTO(
            current_password="NewPassword123!",
            new_password="AnotherPassword123!",
        ),
    )
    assert "thành công" in res["message"]
    assert email_service.send_password_changed_email.await_count == 2


@pytest.mark.asyncio
async def test_profile_reads_and_updates_notification_preferences() -> None:
    user = _make_user()
    repo = _InMemoryUserRepo([user])
    uow = _DummyUoW()
    update_uc = UpdateProfileUseCase(user_repo=repo, uow=uow)  # type: ignore[arg-type]
    get_uc = GetProfileUseCase(user_repo=repo)  # type: ignore[arg-type]

    initial_profile = await get_uc.execute(user.id)
    assert initial_profile.notification_preferences.overdue_task_alerts is True
    assert initial_profile.notification_preferences.dormant_roadmap_reminders is True

    updated = await update_uc.execute(
        user.id,
        UpdateProfileRequestDTO(
            full_name="Minh Anh Updated",
            timezone="Asia/Ho_Chi_Minh",
            notification_preferences=NotificationPreferencesDTO(
                overdue_task_alerts=False,
                dormant_roadmap_reminders=True,
            ),
        ),
    )
    assert updated.notification_preferences.overdue_task_alerts is False
    assert updated.notification_preferences.dormant_roadmap_reminders is True
    assert user.notification_preferences["overdue_task_alerts"] is False


@pytest.mark.asyncio
async def test_overdue_task_email_worker_respects_opt_out_preference() -> None:
    user = _make_user(
        email="optout@focusflow.vn",
        prefs={"overdue_task_alerts": False, "dormant_roadmap_reminders": True},
    )
    event_id = uuid.uuid4()
    processed_set: set[tuple[uuid.UUID, str]] = set()

    @asynccontextmanager
    async def _fake_session_factory() -> AsyncIterator[MagicMock]:
        sess = MagicMock()
        sess.commit = AsyncMock()
        yield sess

    mock_outbox = MagicMock()
    mock_outbox.is_event_processed = AsyncMock(side_effect=lambda eid, h: (eid, h) in processed_set)
    mock_outbox.mark_event_processed = AsyncMock(
        side_effect=lambda eid, h: processed_set.add((eid, h))
    )
    mock_user_repo = MagicMock()
    mock_user_repo.find_by_id = AsyncMock(return_value=user)
    mock_send = AsyncMock()

    with (
        patch(
            "src.shared_kernel.infrastructure.outbox.repository.SqlAlchemyOutboxRepository",
            return_value=mock_outbox,
        ),
        patch(
            "src.account.infrastructure.repositories.user_repository.SqlAlchemyUserRepository",
            return_value=mock_user_repo,
        ),
        patch(
            "src.account.infrastructure.email.email_service.EmailService.send_overdue_alert_email",
            new=mock_send,
        ),
    ):
        await send_overdue_task_alert_email_task(
            email=user.email,
            overdue_task_titles=["Task A"],
            remaining_reschedule_budget=2,
            event_id=str(event_id),
            session_factory=_fake_session_factory,
            user_id=str(user.id),
        )

    mock_send.assert_not_awaited()
    assert (event_id, "account.overdue_task_alert_email_worker") in processed_set


@pytest.mark.asyncio
async def test_dormant_roadmap_email_worker_respects_preference_and_idempotency() -> None:
    user = _make_user(
        email="active@focusflow.vn",
        prefs={"overdue_task_alerts": True, "dormant_roadmap_reminders": True},
    )
    event_id = uuid.uuid4()
    processed_set: set[tuple[uuid.UUID, str]] = set()

    @asynccontextmanager
    async def _fake_session_factory() -> AsyncIterator[MagicMock]:
        sess = MagicMock()
        sess.commit = AsyncMock()
        yield sess

    mock_outbox = MagicMock()
    mock_outbox.is_event_processed = AsyncMock(side_effect=lambda eid, h: (eid, h) in processed_set)
    mock_outbox.mark_event_processed = AsyncMock(
        side_effect=lambda eid, h: processed_set.add((eid, h))
    )
    mock_user_repo = MagicMock()
    mock_user_repo.find_by_id = AsyncMock(return_value=user)
    mock_send = AsyncMock()

    with (
        patch(
            "src.shared_kernel.infrastructure.outbox.repository.SqlAlchemyOutboxRepository",
            return_value=mock_outbox,
        ),
        patch(
            "src.account.infrastructure.repositories.user_repository.SqlAlchemyUserRepository",
            return_value=mock_user_repo,
        ),
        patch(
            "src.account.infrastructure.email.email_service.EmailService.send_dormant_roadmap_reminder_email",
            new=mock_send,
        ),
    ):
        first = await send_dormant_roadmap_reminder_email_task(
            user_id=str(user.id),
            roadmap_id=str(uuid.uuid4()),
            roadmap_title="Python Backend",
            progress_percent=40,
            days_inactive=8,
            event_id=str(event_id),
            session_factory=_fake_session_factory,
        )
        second = await send_dormant_roadmap_reminder_email_task(
            user_id=str(user.id),
            roadmap_id=str(uuid.uuid4()),
            roadmap_title="Python Backend",
            progress_percent=40,
            days_inactive=8,
            event_id=str(event_id),
            session_factory=_fake_session_factory,
        )

    assert first is True
    assert second is False
    mock_send.assert_awaited_once()


@pytest.mark.asyncio
async def test_billing_email_workers_send_upgrade_and_downgrade_emails() -> None:
    user = _make_user(email="billing@focusflow.vn", full_name="Billing User")
    txn_id = uuid.uuid4()
    txn_record = SimpleNamespace(amount_vnd=99000, transaction_ref="FF-TXN-888")
    processed_set: set[tuple[uuid.UUID, str]] = set()

    @asynccontextmanager
    async def _fake_session_factory() -> AsyncIterator[MagicMock]:
        sess = MagicMock()
        sess.commit = AsyncMock()
        exec_result = MagicMock()
        exec_result.scalar_one_or_none.return_value = txn_record
        sess.execute = AsyncMock(return_value=exec_result)
        yield sess

    mock_outbox = MagicMock()
    mock_outbox.is_event_processed = AsyncMock(side_effect=lambda eid, h: (eid, h) in processed_set)
    mock_outbox.mark_event_processed = AsyncMock(
        side_effect=lambda eid, h: processed_set.add((eid, h))
    )
    mock_user_repo = MagicMock()
    mock_user_repo.find_by_id = AsyncMock(return_value=user)
    mock_upgrade_send = AsyncMock()
    mock_downgrade_send = AsyncMock()

    upgrade_eid = uuid.uuid4()
    downgrade_eid = uuid.uuid4()

    with (
        patch(
            "src.shared_kernel.infrastructure.outbox.repository.SqlAlchemyOutboxRepository",
            return_value=mock_outbox,
        ),
        patch(
            "src.account.infrastructure.repositories.user_repository.SqlAlchemyUserRepository",
            return_value=mock_user_repo,
        ),
        patch(
            "src.account.infrastructure.email.email_service.EmailService.send_premium_upgraded_email",
            new=mock_upgrade_send,
        ),
        patch(
            "src.account.infrastructure.email.email_service.EmailService.send_premium_downgraded_email",
            new=mock_downgrade_send,
        ),
    ):
        ok_up = await send_premium_upgraded_email_task(
            user_id=str(user.id),
            plan_code="PREMIUM_MONTHLY",
            premium_expires_at="2026-06-15T00:00:00+00:00",
            transaction_id=str(txn_id),
            event_id=str(upgrade_eid),
            session_factory=_fake_session_factory,
        )
        ok_down = await send_premium_downgraded_email_task(
            user_id=str(user.id),
            expired_at="2026-06-15T00:00:00+00:00",
            max_active_roadmaps=3,
            event_id=str(downgrade_eid),
            session_factory=_fake_session_factory,
        )

    assert ok_up is True
    assert ok_down is True
    mock_upgrade_send.assert_awaited_once_with(
        to_email="billing@focusflow.vn",
        plan_code="PREMIUM_MONTHLY",
        amount_vnd=99000,
        transaction_ref="FF-TXN-888",
        premium_expires_at="2026-06-15T00:00:00+00:00",
        full_name="Billing User",
        raise_on_error=True,
    )
    mock_downgrade_send.assert_awaited_once_with(
        to_email="billing@focusflow.vn",
        expired_at="2026-06-15T00:00:00+00:00",
        max_active_roadmaps=3,
        full_name="Billing User",
        raise_on_error=True,
    )


@pytest.mark.asyncio
async def test_sweep_dormant_roadmaps_emits_outbox_event_and_dedupes() -> None:
    now = datetime(2026, 5, 20, 9, 0, tzinfo=UTC)
    rm_emit_id = uuid.uuid4()
    rm_dedup_id = uuid.uuid4()
    uid = uuid.uuid4()

    rm_emit = SimpleNamespace(
        id=rm_emit_id,
        user_id=uid,
        title="Học System Design",
        status="ACTIVE",
        last_study_activity_at=now - timedelta(days=10),
        created_at=now - timedelta(days=20),
    )
    rm_dedup = SimpleNamespace(
        id=rm_dedup_id,
        user_id=uid,
        title="Đã nhắc gần đây",
        status="ACTIVE",
        last_study_activity_at=now - timedelta(days=12),
        created_at=now - timedelta(days=30),
    )

    added_entries: list[Any] = []

    @asynccontextmanager
    async def _fake_session_factory() -> AsyncIterator[MagicMock]:
        sess = MagicMock()
        sess.bind = None
        sess.add = MagicMock(side_effect=lambda obj: added_entries.append(obj))

        @asynccontextmanager
        async def _begin() -> AsyncIterator[None]:
            yield

        sess.begin = _begin

        res_roadmaps = MagicMock()
        res_roadmaps.scalars.return_value.all.return_value = [rm_emit, rm_dedup]

        res_existing = MagicMock()
        res_existing.all.return_value = [(rm_dedup_id,)]

        res_milestones = MagicMock()
        res_milestones.all.return_value = [
            (rm_emit_id, "COMPLETED"),
            (rm_emit_id, "IN_PROGRESS"),
        ]

        sess.execute = AsyncMock(side_effect=[res_roadmaps, res_existing, res_milestones])
        yield sess

    emitted = await sweep_dormant_roadmaps(
        session_factory=_fake_session_factory,  # type: ignore[arg-type]
        now=now,
    )

    assert emitted == 1
    assert len(added_entries) == 1
    outbox_entry = added_entries[0]
    assert outbox_entry.event_type == "RoadmapDormantReminderEvent"
    assert outbox_entry.aggregate_id == rm_emit_id
    assert outbox_entry.payload["roadmap_title"] == "Học System Design"
    assert outbox_entry.payload["progress_percent"] == 50
    assert outbox_entry.payload["days_inactive"] == 10

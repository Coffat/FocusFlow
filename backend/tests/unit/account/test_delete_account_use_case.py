"""Unit tests for GDPR account deletion (FR-PROFILE-002)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from src.account.application.use_cases.profile.delete_account_use_case import (
    DeleteAccountUseCase,
    anonymized_email_for,
)
from src.account.domain.exceptions.account_deletion import (
    AccountDeletionBlockedError,
    AccountDeletionForbiddenError,
    AccountDeletionInvalidPasswordError,
    AccountDeletionNotFoundError,
)
from src.account.domain.services.password_hasher import PasswordHasher
from src.account.public_api import AccountDeletedEvent

PASSWORD = "Correct-Horse-9"


def _user(role: str = "LEARNER") -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        email="real@example.com",
        role=role,
        password_hash=PasswordHasher.hash_password(PASSWORD),
    )


class Repo:
    def __init__(self, user: SimpleNamespace | None) -> None:
        self.user = user
        self.purged: dict[str, Any] | None = None

    async def find_by_id_for_update(self, uid):  # noqa: ANN001, ANN201
        return self.user

    async def anonymize_and_purge_user(self, uid, **kw):  # noqa: ANN001, ANN003, ANN201
        self.purged = {"id": uid, **kw}


class Payments:
    def __init__(self, pending: bool = False) -> None:
        self.pending = pending

    async def has_pending_for_user(self, uid) -> bool:  # noqa: ANN001
        return self.pending


class Tokens:
    def __init__(self, fail: bool = False) -> None:
        self.fail, self.revoked = fail, []

    async def revoke_all_for_user(self, uid: str) -> None:
        if self.fail:
            raise ConnectionError("redis down")
        self.revoked.append(uid)


class Outbox:
    def __init__(self) -> None:
        self.events: list[object] = []

    async def add_events(self, events):  # noqa: ANN001, ANN201
        self.events.extend(events)


class Uow:
    committed = 0

    async def __aenter__(self):  # noqa: ANN204
        return self

    async def __aexit__(self, *a):  # noqa: ANN002, ANN204
        return False

    async def commit(self) -> None:
        self.committed += 1


def _uc(user, pending=False, token_fail=False):  # noqa: ANN001, ANN202
    repo, tokens, outbox, uow = Repo(user), Tokens(token_fail), Outbox(), Uow()
    uc = DeleteAccountUseCase(
        user_repo=repo,  # type: ignore[arg-type]
        payment_repo=Payments(pending),  # type: ignore[arg-type]
        refresh_token_repo=tokens,  # type: ignore[arg-type]
        outbox_repo=outbox,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
    )
    return uc, repo, tokens, outbox, uow


def test_success_anonymizes_emits_event_and_revokes() -> None:
    user = _user()
    uc, repo, tokens, outbox, uow = _uc(user)
    asyncio.run(uc.execute(user_id=user.id, current_password=PASSWORD))
    assert repo.purged is not None
    assert repo.purged["anonymized_email"] == anonymized_email_for(user.id)
    assert "real@example.com" not in repo.purged["anonymized_email"]
    assert repo.purged["password_hash"] != user.password_hash
    assert isinstance(outbox.events[0], AccountDeletedEvent) and uow.committed == 1
    assert tokens.revoked == [str(user.id)]


def test_wrong_password_changes_nothing() -> None:
    user = _user()
    uc, repo, _, outbox, uow = _uc(user)
    with pytest.raises(AccountDeletionInvalidPasswordError):
        asyncio.run(uc.execute(user_id=user.id, current_password="nope-nope-1"))
    assert repo.purged is None and not outbox.events and uow.committed == 0


def test_admin_missing_user_and_pending_payment_are_rejected() -> None:
    admin = _user("ADMIN")
    with pytest.raises(AccountDeletionForbiddenError):
        asyncio.run(_uc(admin)[0].execute(user_id=admin.id, current_password=PASSWORD))
    with pytest.raises(AccountDeletionNotFoundError):
        asyncio.run(_uc(None)[0].execute(user_id=uuid4(), current_password=PASSWORD))
    user = _user()
    with pytest.raises(AccountDeletionBlockedError):
        asyncio.run(_uc(user, pending=True)[0].execute(user_id=user.id, current_password=PASSWORD))


def test_already_deleted_account_is_not_found() -> None:
    user = _user()
    user.email = anonymized_email_for(user.id)
    with pytest.raises(AccountDeletionNotFoundError):
        asyncio.run(_uc(user)[0].execute(user_id=user.id, current_password=PASSWORD))


def test_redis_failure_does_not_undo_deletion() -> None:
    user = _user()
    uc, repo, _, _, uow = _uc(user, token_fail=True)
    asyncio.run(uc.execute(user_id=user.id, current_password=PASSWORD))
    assert repo.purged is not None and uow.committed == 1

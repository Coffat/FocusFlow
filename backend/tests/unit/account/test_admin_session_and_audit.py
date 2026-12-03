"""Admin absolute session (FR-ADM-001) and structured audit stream (BUSR-11) tests."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import structlog

from src.account.application.dtos.auth import LoginCommand, RefreshTokenCommand
from src.account.application.ports.auth_ports import (
    RefreshTokenInspectResult,
    RefreshTokenRotateResult,
)
from src.account.application.use_cases.auth.login_use_case import LoginUseCase
from src.account.application.use_cases.auth.refresh_token_use_case import RefreshTokenUseCase
from src.account.domain.services.password_hasher import PasswordHasher
from src.account.domain.services.session_policy import (
    access_token_seconds,
    refresh_family_ttl_seconds,
)
from src.shared_kernel.application.audit import emit_audit_event


def test_policy_ttls() -> None:
    assert refresh_family_ttl_seconds("ADMIN", default_days=7, admin_max_hours=8) == 8 * 3600
    assert refresh_family_ttl_seconds("LEARNER", default_days=7, admin_max_hours=8) == 7 * 86400
    assert access_token_seconds("ADMIN", family_remaining_seconds=100) == 100
    assert access_token_seconds("ADMIN", family_remaining_seconds=5000) == 900
    assert access_token_seconds("LEARNER", family_remaining_seconds=100) == 900


@dataclass
class _User:
    id: uuid.UUID
    role: str
    email: str = "a@example.com"
    full_name: str = "A"
    tier: str = "FREE"
    is_locked: bool = False
    password_hash: str = ""
    created_at: datetime = datetime.now(UTC)


class _Tokens:
    def __init__(self) -> None:
        self.expires: list[Any] = []

    def create_access_token(self, user_id, email, role, tier, expires_delta=None) -> str:  # type: ignore[no-untyped-def]
        self.expires.append(expires_delta)
        return "access"

    def create_refresh_token(self) -> str:
        return "raw"

    def hash_token(self, raw: str) -> str:
        return "h-" + raw


def _login(role: str):  # type: ignore[no-untyped-def]
    user = _User(
        id=uuid.uuid4(), role=role, password_hash=PasswordHasher.hash_password("Passw0rd!x")
    )
    repo = MagicMock()
    repo.find_by_email = AsyncMock(return_value=user)
    refresh = MagicMock()
    refresh.save_refresh_token = AsyncMock()
    tokens = _Tokens()
    uc = LoginUseCase(user_repo=repo, token_provider=tokens, refresh_token_repo=refresh)
    result = asyncio.run(uc.execute(LoginCommand(email="a@example.com", password="Passw0rd!x")))
    return result, refresh, tokens


def test_admin_login_caps_family_at_8h() -> None:
    result, refresh, _ = _login("ADMIN")
    assert refresh.save_refresh_token.call_args.kwargs["ttl_seconds"] == 8 * 3600
    assert result.expires_in == 900


def test_learner_login_keeps_7d() -> None:
    _, refresh, _ = _login("LEARNER")
    assert refresh.save_refresh_token.call_args.kwargs["ttl_seconds"] == 7 * 86400


def _refresh(role: str, remaining: int):  # type: ignore[no-untyped-def]
    user = _User(id=uuid.uuid4(), role=role)
    repo = MagicMock()
    repo.find_by_id = AsyncMock(return_value=user)
    rt = MagicMock()
    rt.inspect_refresh_token_atomic = AsyncMock(
        return_value=RefreshTokenInspectResult("ACTIVE", str(user.id), "fam", remaining)
    )
    rt.rotate_refresh_token_atomic = AsyncMock(
        return_value=RefreshTokenRotateResult("ROTATED", remaining)
    )
    uc = RefreshTokenUseCase(user_repo=repo, token_provider=_Tokens(), refresh_token_repo=rt)
    return asyncio.run(uc.execute(RefreshTokenCommand(raw_refresh_token="x")))


def test_admin_refresh_access_never_outlives_session() -> None:
    assert _refresh("ADMIN", 120).expires_in == 120
    assert _refresh("ADMIN", 7200).expires_in == 900
    assert _refresh("LEARNER", 120).expires_in == 900


def test_emit_audit_event_shape() -> None:
    with structlog.testing.capture_logs() as logs:
        emit_audit_event(
            "admin.user.tier_changed",
            actor_id="a",
            target_id="t",
            before={"tier": "FREE"},
            after={"tier": "PREMIUM"},
            reason="upgrade",
        )
        emit_audit_event("security.admin_access_denied", actor_id="u", outcome="DENIED", path="/x")
    ok, denied = logs
    assert (
        ok["stream"] == "audit" and ok["before"] == {"tier": "FREE"} and ok["reason"] == "upgrade"
    )
    assert denied["outcome"] == "DENIED" and denied["log_level"] == "warning"

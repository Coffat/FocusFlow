"""Login and refresh must report the PDPL consent gate, matching GET /auth/me."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.account.application.dtos.auth import LoginCommand, RefreshTokenCommand
from src.account.application.ports.auth_ports import (
    RefreshTokenInspectResult,
    RefreshTokenRotateResult,
)
from src.account.application.use_cases.auth.login_use_case import LoginUseCase
from src.account.application.use_cases.auth.refresh_token_use_case import RefreshTokenUseCase
from src.account.domain.services.password_hasher import PasswordHasher

CONSENT_CASES = [
    (False, None, True),
    (True, None, True),
    (False, "2026-12-v1", True),
    (True, "2026-12-v1", False),
]


def _user(age_verified: bool, policy_version: str | None) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        email="learner@example.com",
        full_name="Learner",
        role="LEARNER",
        tier="FREE",
        is_locked=False,
        password_hash=PasswordHasher.hash_password("Passw0rd!x"),
        created_at="2026-12-01T00:00:00+00:00",
        age_verified_16_plus=age_verified,
        privacy_policy_version=policy_version,
    )


def _tokens() -> MagicMock:
    tokens = MagicMock()
    tokens.create_access_token.return_value = "access"
    tokens.create_refresh_token.return_value = "refresh"
    tokens.hash_token.side_effect = lambda raw: f"h-{raw}"
    return tokens


@pytest.mark.parametrize(("age", "version", "expected"), CONSENT_CASES)
async def test_login_reports_consent_gate(age: bool, version: str | None, expected: bool) -> None:
    repo = MagicMock(find_by_email=AsyncMock(return_value=_user(age, version)))
    refresh = MagicMock(save_refresh_token=AsyncMock())
    use_case = LoginUseCase(user_repo=repo, token_provider=_tokens(), refresh_token_repo=refresh)

    result = await use_case.execute(
        LoginCommand(email="learner@example.com", password="Passw0rd!x")
    )

    assert result.user.requires_consent is expected


@pytest.mark.parametrize(("age", "version", "expected"), CONSENT_CASES)
async def test_refresh_reports_consent_gate(age: bool, version: str | None, expected: bool) -> None:
    user = _user(age, version)
    repo = MagicMock(find_by_id=AsyncMock(return_value=user))
    refresh = MagicMock(
        inspect_refresh_token_atomic=AsyncMock(
            return_value=RefreshTokenInspectResult(
                status="ACTIVE", user_id=str(user.id), family_id="fam", remaining_ttl=3600
            )
        ),
        rotate_refresh_token_atomic=AsyncMock(
            return_value=RefreshTokenRotateResult(status="ROTATED")
        ),
    )
    use_case = RefreshTokenUseCase(
        user_repo=repo, token_provider=_tokens(), refresh_token_repo=refresh
    )

    result = await use_case.execute(RefreshTokenCommand(raw_refresh_token="raw"))

    assert result.user.requires_consent is expected

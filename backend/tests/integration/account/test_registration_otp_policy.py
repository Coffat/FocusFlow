from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.main import app
from src.shared_kernel.config import Settings
from src.shared_kernel.infrastructure.security.encryption import generate_fernet_key


@pytest.mark.asyncio
@pytest.mark.parametrize("env", ["production", "staging", "PRODUCTION", "STAGING"])
async def test_direct_register_blocked_in_production_and_staging(env: str) -> None:
    transport = ASGITransport(app=app)
    prod_settings = Settings(
        environment=env,
        debug=False,
        secret_key="a-very-strong-non-default-secret-key-for-prod-testing-12345",
        calendar_encryption_key=generate_fernet_key(),
    )

    with (
        patch(
            "src.account.presentation.auth_router.get_settings",
            return_value=prod_settings,
        ),
        patch(
            "src.account.application.use_cases.auth.register_use_case.RegisterUseCase.execute",
            new_callable=AsyncMock,
        ) as mock_register_exec,
    ):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Bypass Tester",
                    "email": "bypass@focusflow.vn",
                    "password": "SecurePassword123!",
                    "terms_privacy_accepted": True,
                    "age_confirmed_16_plus": True,
                },
            )

    assert resp.status_code == 403, resp.text
    assert "xác thực email bằng mã OTP" in str(resp.json()["detail"])
    mock_register_exec.assert_not_awaited()

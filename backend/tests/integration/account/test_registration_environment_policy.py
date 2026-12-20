from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.main import app
from src.shared_kernel.config import Settings


@pytest.mark.asyncio
@pytest.mark.parametrize("env", ["development", "dev", "test", "local"])
async def test_direct_register_allowed_in_dev_and_test(env: str) -> None:
    import uuid

    transport = ASGITransport(app=app)
    dev_settings = Settings(environment=env, debug=True)

    with patch(
        "src.account.presentation.auth_router.get_settings",
        return_value=dev_settings,
    ):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            email = f"dev_reg_{env}_{uuid.uuid4().hex[:8]}@focusflow.vn"
            resp = await client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Dev Tester",
                    "email": email,
                    "password": "SecurePassword123!",
                    "terms_privacy_accepted": True,
                    "age_confirmed_16_plus": True,
                },
            )

    assert resp.status_code == 201, resp.text
    assert resp.json()["user"]["email"] == email

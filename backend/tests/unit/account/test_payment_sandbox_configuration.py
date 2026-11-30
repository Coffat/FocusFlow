"""Exercise sandbox isolation and the precise network surface offered to a tunnel."""

import configparser
import json
import os
import runpy
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[4]
PROXY = runpy.run_path(str(ROOT / "scripts/payment_callback_proxy.py"))
VNPAY_PATH = PROXY["VNPAY_PATH"]


@pytest.mark.parametrize(
    "path,method,status",
    [
        ("/", "GET", 200),
        ("/docs", "GET", 404),
        ("/api/v1/account/billing/config", "GET", 404),
        ("/api/v1/account/billing/checkout", "POST", 404),
        ("/api/v1/account/billing/mock-confirm/123", "POST", 404),
        ("/api/v1/admin/billing/transactions", "GET", 404),
        ("/api/v1/account/billing/webhooks/momo", "POST", 404),
        (VNPAY_PATH, "POST", 405),
        (VNPAY_PATH, "HEAD", 405),
        (VNPAY_PATH + "/", "GET", 404),
    ],
)
async def test_callback_ingress_does_not_expose_other_api_routes(
    path: str, method: str, status: int
) -> None:
    def unexpected_network(request: httpx.Request) -> httpx.Response:
        pytest.fail("A denied route must not reach the backend")

    app = PROXY["create_callback_app"](transport=httpx.MockTransport(unexpected_network))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        response = await client.request(method, path)
    assert response.status_code == status


async def test_proxy_keeps_signed_query_and_does_not_forward_cookies_or_auth() -> None:
    query = b"vnp_OrderInfo=a%2Bb+c&vnp_SecureHash=offline-signature"
    seen: list[httpx.Request] = []

    def backend(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"RspCode": "97", "Message": "Invalid signature"},
            headers={"Set-Cookie": "must-not-forward=1", "Location": "https://elsewhere.invalid"},
        )

    app = PROXY["create_callback_app"](transport=httpx.MockTransport(backend))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        response = await client.get(
            VNPAY_PATH + "?" + query.decode(),
            headers={"Authorization": "Bearer offline-token", "Cookie": "session=offline-cookie"},
        )
    assert len(seen) == 1
    assert seen[0].url.host == "127.0.0.1" and seen[0].url.port == 58000
    assert seen[0].url.query == query
    assert "authorization" not in seen[0].headers and "cookie" not in seen[0].headers
    assert "set-cookie" not in response.headers and "location" not in response.headers
    assert response.json()["RspCode"] == "97"


@pytest.mark.parametrize("failure", ["timeout", "redirect", "server_error"])
async def test_ingress_fails_closed_on_upstream_failures(failure: str) -> None:
    def backend(request: httpx.Request) -> httpx.Response:
        if failure == "timeout":
            raise httpx.ReadTimeout("sensitive-upstream-detail", request=request)
        return httpx.Response(
            302 if failure == "redirect" else 500,
            text="sensitive-upstream-detail",
            headers={"Location": "https://elsewhere.invalid"},
        )

    app = PROXY["create_callback_app"](transport=httpx.MockTransport(backend))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        response = await client.get(VNPAY_PATH)
    assert response.status_code == 502
    assert "sensitive-upstream-detail" not in response.text


async def test_ingress_rejects_oversized_query_before_network() -> None:
    def unexpected_network(request: httpx.Request) -> httpx.Response:
        pytest.fail("Oversized query must not reach the backend")

    app = PROXY["create_callback_app"](transport=httpx.MockTransport(unexpected_network))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as client:
        response = await client.get(VNPAY_PATH + "?" + "q" * 8193)
    assert response.status_code == 414


@pytest.mark.parametrize("ui_mode", ["FREE_BETA", "PAID_ENABLED"])
def test_compose_cannot_inherit_production_credentials(tmp_path: Path, ui_mode: str) -> None:
    docker = shutil.which("docker")
    if docker is None:
        pytest.skip("Compose CLI unavailable; daemon is not required for config validation")
    env_file = tmp_path / "sandbox.env"
    env_file.write_text(
        "FF_SANDBOX_VNPAY_TMN_CODE=offline-terminal\n"
        "FF_SANDBOX_VNPAY_HASH_SECRET=offline-hash\n"
        f"FF_SANDBOX_BILLING_RELEASE_MODE={ui_mode}\n"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("FF_SANDBOX_")}
    env.update(
        PAYOS_API_KEY="production-must-not-leak",
        MOMO_SECRET_KEY="production-must-not-leak",
        VNPAY_HASH_SECRET="production-must-not-leak",
        LLM_API_KEY="production-must-not-leak",
    )
    result = subprocess.run(
        [
            docker,
            "compose",
            "--env-file",
            str(env_file),
            "-f",
            str(ROOT / "docker-compose.payment-sandbox.yml"),
            "config",
            "--format",
            "json",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    config = json.loads(result.stdout)
    services = config["services"]
    backend = services["backend"]["environment"]
    assert backend["PAYMENT_PROVIDER"] == "vnpay"
    assert backend["BILLING_ENABLED_METHODS"] == "vnpay"
    assert backend["BILLING_RELEASE_MODE"] == ui_mode
    assert backend["VNPAY_HASH_SECRET"] == "offline-hash"
    assert backend["VNPAY_PAYMENT_URL"] == "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
    assert backend["MOMO_BASE_URL"] == "https://test-payment.momo.vn"
    assert backend["PAYOS_API_KEY"] == backend["MOMO_SECRET_KEY"] == backend["LLM_API_KEY"] == ""
    assert "production-must-not-leak" not in result.stdout
    assert "focusflow_payment_test" in backend["DATABASE_URL"]
    assert backend["CALENDAR_PROVIDER"] == "local_mock"
    supervisor_mount = next(
        volume
        for volume in services["backend"]["volumes"]
        if volume["target"] == "/etc/supervisor/conf.d/supervisord.conf"
    )
    assert supervisor_mount["read_only"]
    supervisor = configparser.ConfigParser()
    supervisor.read(supervisor_mount["source"])
    assert "--no-access-log" in supervisor["program:backend"]["command"]
    assert "--reload" not in supervisor["program:backend"]["command"]
    for service in services.values():
        assert "container_name" not in service
        for port in service.get("ports", []):
            assert port["host_ip"] == "127.0.0.1"

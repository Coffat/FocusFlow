"""The opt-in CLI must never inherit production keys or allow production hosts."""

import runpy
from pathlib import Path

import pytest

RUNNER = runpy.run_path(str(Path(__file__).resolve().parents[4] / "scripts/payment_sandbox.py"))


def values() -> dict[str, str]:
    return {
        "FF_SANDBOX_MOMO_PARTNER_CODE": "offline-partner",
        "FF_SANDBOX_MOMO_ACCESS_KEY": "offline-access",
        "FF_SANDBOX_MOMO_SECRET_KEY": "offline-secret",
        "FF_SANDBOX_VNPAY_TMN_CODE": "offline-terminal",
        "FF_SANDBOX_VNPAY_HASH_SECRET": "offline-hash",
        "FF_SANDBOX_PUBLIC_API_URL": "https://api.sandbox-focusflow.vn",
        "FF_SANDBOX_FRONTEND_URL": "https://sandbox-focusflow.vn",
    }


@pytest.mark.parametrize("provider", ["momo", "vnpay"])
def test_runner_pins_hosts_and_cannot_inherit_generic_gateway_keys(
    provider: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PAYOS_API_KEY", "production-key-must-not-leak")
    monkeypatch.setenv("MOMO_BASE_URL", "https://payment.momo.vn")
    cfg = RUNNER["build_settings"](provider, values())
    assert cfg.payos_api_key == ""
    assert cfg.momo_base_url == "https://test-payment.momo.vn"
    assert cfg.vnpay_payment_url == "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
    assert cfg.momo_secret_key == ("offline-secret" if provider == "momo" else "")


@pytest.mark.parametrize("provider", ["payos", "multi", "local_mock"])
def test_runner_excludes_non_sandbox_providers(provider: str) -> None:
    with pytest.raises(ValueError):
        RUNNER["build_settings"](provider, values())


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8000",
        "https://localhost",
        "https://api.invalid",
        "https://user:password@host.vn",
        "https://host.vn?token=bad",
        "https://host.vn/api",
        "https://host.vn:invalid",
        "https://host.vn:0",
        "https://host.local",
        "https://api.localhost",
        "https://host.vn/\n",
        "",
    ],
)
def test_runner_rejects_invalid_callback_urls(url: str) -> None:
    with pytest.raises(ValueError):
        RUNNER["build_settings"]("momo", {**values(), "FF_SANDBOX_PUBLIC_API_URL": url})


@pytest.mark.parametrize(
    "provider,key",
    [
        ("momo", "MOMO_PARTNER_CODE"),
        ("momo", "MOMO_ACCESS_KEY"),
        ("momo", "MOMO_SECRET_KEY"),
        ("vnpay", "VNPAY_TMN_CODE"),
        ("vnpay", "VNPAY_HASH_SECRET"),
    ],
)
def test_runner_missing_secret_reports_name_only(provider: str, key: str) -> None:
    data = values()
    del data[f"FF_SANDBOX_{key}"]
    with pytest.raises(ValueError, match=f"FF_SANDBOX_{key}") as error:
        RUNNER["build_settings"](provider, data)
    assert "offline-secret" not in str(error.value)


def test_credential_file_keeps_values_literal(tmp_path: Path) -> None:
    path = tmp_path / "payment.env"
    path.write_text("FF_SANDBOX_VNPAY_HASH_SECRET='$(echo never-execute)'\n")
    path.chmod(0o600)
    data = RUNNER["load_sandbox_file"](str(path))
    assert data["FF_SANDBOX_VNPAY_HASH_SECRET"] == "$(echo never-execute)"


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o666])
def test_credential_file_rejects_shared_permissions(tmp_path: Path, mode: int) -> None:
    path = tmp_path / "payment.env"
    path.write_text("FF_SANDBOX_VNPAY_HASH_SECRET=offline-secret\n")
    path.chmod(mode)
    with pytest.raises(ValueError, match="mode 600 or 400"):
        RUNNER["load_sandbox_file"](str(path))


@pytest.mark.parametrize(
    "text",
    [
        "PAYOS_API_KEY=offline-secret",
        "FF_SANDBOX_ENABLE=0\nFF_SANDBOX_ENABLE=1",
        "FF_SANDBOX_VNPAY_HASH_SECRET='unclosed",
    ],
)
def test_credential_file_rejects_ambiguous_settings_without_leaking_values(
    tmp_path: Path, text: str
) -> None:
    path = tmp_path / "payment.env"
    path.write_text(text)
    path.chmod(0o600)
    with pytest.raises(ValueError) as error:
        RUNNER["load_sandbox_file"](str(path))
    assert "offline-secret" not in str(error.value)
    assert "unclosed" not in str(error.value)


def test_inventory_reports_presence_without_secret_values() -> None:
    report = RUNNER["inspect_configuration"]("vnpay", values())
    assert report["network_called"] is False
    assert report["credentials_verified_remotely"] is False
    assert report["missing_variable_names"] == []
    assert "offline-hash" not in str(report)


def test_credential_file_rejects_symlink(tmp_path: Path) -> None:
    path = tmp_path / "payment.env"
    path.write_text("FF_SANDBOX_ENABLE=0\n")
    path.chmod(0o600)
    link = tmp_path / "link.env"
    link.symlink_to(path)
    with pytest.raises(ValueError, match="symlink"):
        RUNNER["load_sandbox_file"](str(link))


def test_ui_checkout_remains_disabled_without_explicit_opt_in(tmp_path: Path) -> None:
    path = tmp_path / "sandbox.env"
    path.write_text("FF_SANDBOX_BILLING_RELEASE_MODE=FREE_BETA\n")
    path.chmod(0o600)
    config = RUNNER["load_sandbox_file"](str(path))
    assert not RUNNER["inspect_configuration"]("vnpay", config)["ui_checkout_opted_in"]
    path.write_text("FF_SANDBOX_BILLING_RELEASE_MODE=unknown\n")
    with pytest.raises(ValueError, match="billing release mode"):
        RUNNER["load_sandbox_file"](str(path))


@pytest.mark.parametrize("url", ["http://localhost:53000", "http://127.0.0.1:53000/"])
def test_local_browser_return_does_not_require_exposing_frontend(url: str) -> None:
    config = RUNNER["build_settings"]("vnpay", {**values(), "FF_SANDBOX_FRONTEND_URL": url})
    assert config.frontend_url == url.rstrip("/")


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:3000",
        "http://192.168.1.2:53000",
        "http://host.vn",
        "http://localhost:53000/api",
    ],
)
def test_return_url_cannot_target_unrelated_http_service(url: str) -> None:
    with pytest.raises(ValueError):
        RUNNER["build_settings"]("vnpay", {**values(), "FF_SANDBOX_FRONTEND_URL": url})

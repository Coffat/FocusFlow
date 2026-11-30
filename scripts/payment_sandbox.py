"""Opt-in adapter smoke tests. Never contacts production or fabricates settlement.

Run from backend: PYTHONPATH=. python ../scripts/payment_sandbox.py preflight momo
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import os
import stat
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from src.account.infrastructure.adapters.momo_payment_adapter import MoMoPaymentAdapter
from src.account.infrastructure.adapters.vnpay_payment_adapter import (
    VNPayPaymentAdapter,
)
from src.shared_kernel.config import Settings

SANDBOX_ENDPOINTS = {
    "momo": "https://test-payment.momo.vn",
    "vnpay": "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html",
}
REQUIRED = {
    "momo": ("MOMO_PARTNER_CODE", "MOMO_ACCESS_KEY", "MOMO_SECRET_KEY"),
    "vnpay": ("VNPAY_TMN_CODE", "VNPAY_HASH_SECRET"),
}


class SandboxConfigurationError(ValueError):
    """Safe-to-display configuration diagnostics; never contains credential values."""


def load_sandbox_file(path: str) -> dict[str, str]:
    credential_file = Path(path)
    if credential_file.is_symlink():
        raise SandboxConfigurationError("Credential file must not be a symlink")
    metadata = credential_file.stat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_mode & 0o077:
        raise SandboxConfigurationError(
            "Credential file must be a regular file with mode 600 or 400"
        )
    allowed = {
        "FF_SANDBOX_PUBLIC_API_URL",
        "FF_SANDBOX_FRONTEND_URL",
        "FF_SANDBOX_ENABLE",
        "FF_SANDBOX_BILLING_RELEASE_MODE",
        *(f"FF_SANDBOX_{key}" for fields in REQUIRED.values() for key in fields),
    }
    values: dict[str, str] = {}
    for number, raw in enumerate(credential_file.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not separator or key not in allowed:
            raise SandboxConfigurationError(f"Unsupported sandbox setting on line {number}")
        if key in values:
            raise SandboxConfigurationError(f"Duplicate sandbox setting on line {number}")
        if value.startswith(('"', "'")):
            if len(value) < 2 or value[-1] != value[0]:
                raise SandboxConfigurationError(f"Invalid quoted sandbox setting on line {number}")
            value = value[1:-1]
        # Values remain literal: never source the file or expand shell/environment expressions.
        values[key] = value
    if values.get("FF_SANDBOX_BILLING_RELEASE_MODE", "FREE_BETA") not in (
        "FREE_BETA",
        "PAID_ENABLED",
    ):
        raise SandboxConfigurationError("Invalid sandbox billing release mode")
    return values


def inspect_configuration(provider: str, values: dict[str, str]) -> dict[str, Any]:
    names = (*REQUIRED[provider], "PUBLIC_API_URL", "FRONTEND_URL")
    missing = [
        f"FF_SANDBOX_{name}" for name in names if not values.get(f"FF_SANDBOX_{name}", "").strip()
    ]
    return {
        "provider": provider,
        "network_called": False,
        "credentials_verified_remotely": False,
        "configured": {name: bool(values.get(f"FF_SANDBOX_{name}", "").strip()) for name in names},
        "missing_variable_names": missing,
        "checkout_opted_in": values.get("FF_SANDBOX_ENABLE") == "1",
        "ui_checkout_opted_in": values.get("FF_SANDBOX_BILLING_RELEASE_MODE") == "PAID_ENABLED",
    }


def validate_https_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise SandboxConfigurationError("Invalid public HTTPS origin") from exc
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or any(character.isspace() for character in value)
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or port == 0
        or parsed.query
        or parsed.fragment
    ):
        raise SandboxConfigurationError(
            "Callback/return URL must be an HTTPS origin, with no credentials/path/query/fragment"
        )
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(
        (".test", ".invalid", ".example", ".local", ".localhost", ".internal")
    ):
        raise SandboxConfigurationError("Configure a public HTTPS callback/return URL")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise SandboxConfigurationError("Configure a public HTTPS callback/return URL")
    return value.rstrip("/")


def validate_frontend_url(value: str) -> str:
    # The return is browser navigation on the developer's machine, unlike server-to-server IPN.
    if value.rstrip("/") in ("http://localhost:53000", "http://127.0.0.1:53000"):
        return value.rstrip("/")
    return validate_https_url(value)


def build_settings(provider: str, values: dict[str, str]) -> Settings:
    if provider not in REQUIRED:
        raise SandboxConfigurationError(
            "Only MoMo and VNPay have supported sandbox endpoints; PayOS is excluded"
        )
    missing = [
        f"FF_SANDBOX_{key}"
        for key in REQUIRED[provider]
        if not values.get(f"FF_SANDBOX_{key}", "").strip()
    ]
    if missing:
        raise SandboxConfigurationError("Missing variable names: " + ", ".join(missing))
    api_url = validate_https_url(values.get("FF_SANDBOX_PUBLIC_API_URL", ""))
    frontend_url = validate_frontend_url(values.get("FF_SANDBOX_FRONTEND_URL", ""))
    # Pass every gateway value explicitly: never inherit generic production payment keys.
    cfg: dict[str, Any] = {
        "_env_file": None,
        "environment": "test",
        "debug": False,
        "secret_key": "sandbox-process-only-no-auth-server-started-0123456789",
        "calendar_provider": "local_mock",
        "llm_provider": "mock",
        "llm_api_key": "",
        "embedding_api_key": "",
        "billing_release_mode": "PAID_ENABLED",
        "payment_provider": provider,
        "app_public_api_url": api_url,
        "frontend_url": frontend_url,
        "payos_base_url": "https://payos-disabled.invalid",
        "payos_client_id": "",
        "payos_api_key": "",
        "payos_checksum_key": "",
        "momo_base_url": SANDBOX_ENDPOINTS["momo"],
        "vnpay_payment_url": SANDBOX_ENDPOINTS["vnpay"],
        "billing_enabled_methods": provider,
    }
    for gateway_fields in REQUIRED.values():
        for key in gateway_fields:
            cfg[key.lower()] = (
                values.get(f"FF_SANDBOX_{key}", "") if key in REQUIRED[provider] else ""
            )
    return Settings(**cfg)


async def create_checkout(provider: str, cfg: Settings) -> dict[str, str | bool]:
    now = datetime.now(UTC)
    transaction_id = uuid4()
    ref = f"FF-SBX-{transaction_id.hex}"
    adapter = MoMoPaymentAdapter(cfg) if provider == "momo" else VNPayPaymentAdapter(cfg)
    result = await adapter.create_checkout(
        transaction_id=transaction_id,
        transaction_ref=ref,
        plan_code="PREMIUM_MONTHLY",
        payment_method="MOMO" if provider == "momo" else "VNPAY",
        amount_vnd=99000,
        expires_at=now + timedelta(minutes=15),
        return_url=f"{cfg.frontend_url}/billing/result?ref={ref}",
        cancel_url=f"{cfg.frontend_url}/checkout?cancelled=1&ref={ref}",
        ipn_url=f"{cfg.app_public_api_url}/api/v1/account/billing/webhooks/{provider}",
        now=now,
    )
    url = urlsplit(result.checkout_url)
    if (
        url.scheme != "https"
        or url.hostname != urlsplit(SANDBOX_ENDPOINTS[provider]).hostname
        or url.username
        or url.password
    ):
        raise SandboxConfigurationError(
            "Gateway returned a non-sandbox checkout URL; do not open it"
        )
    return {
        "provider": provider,
        "transaction_ref": ref,
        "checkout_url": result.checkout_url,
        "is_mock": result.is_mock_provider,
        "subscription_verified": False,
        "scope": "adapter smoke only; no FocusFlow transaction was persisted",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inventory", "preflight", "checkout"])
    parser.add_argument("provider", choices=sorted(REQUIRED))
    parser.add_argument(
        "--env-file", help="Read sandbox-only variables literally from a mode-600 file"
    )
    args = parser.parse_args()
    try:
        values = load_sandbox_file(args.env_file) if args.env_file else dict(os.environ)
        if args.action == "inventory":
            print(json.dumps(inspect_configuration(args.provider, values)))
            return 0
        cfg = build_settings(args.provider, values)
        if args.action == "preflight":
            print(
                json.dumps(
                    {
                        "ready": True,
                        "network_called": False,
                        "provider": args.provider,
                        "scope": "local configuration only",
                    }
                )
            )
            return 0
        if values.get("FF_SANDBOX_ENABLE") != "1":
            raise SandboxConfigurationError(
                "Set FF_SANDBOX_ENABLE=1 to explicitly enable sandbox checkout"
            )
        print(json.dumps(asyncio.run(create_checkout(args.provider, cfg)), ensure_ascii=False))
        return 0
    except Exception as exc:
        # Gateway errors can contain payloads or credentials: report only their class.
        if isinstance(exc, SandboxConfigurationError):
            message = str(exc)
        else:
            message = (
                f"Sandbox operation failed ({type(exc).__name__}); inspect redacted local logs"
            )
        print(json.dumps({"ready": False, "message": message}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

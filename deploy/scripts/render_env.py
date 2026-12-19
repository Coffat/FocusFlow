"""Render deployment secrets from stdin JSON, atomically, without shell evaluation."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

REQUIRED = (
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
    "REDIS_PASSWORD",
    "SECRET_KEY",
    "FERNET_KEY",
    "CALENDAR_ENCRYPTION_KEY",
    "WEBCAL_SALT",
    "GOOGLE_CLIENT_ID",
    "GOOGLE_CLIENT_SECRET",
    "LLM_BASE_URL",
    "EMAIL_HOST",
    "EMAIL_FROM",
)
OPTIONAL = (
    "EMAIL_PORT",
    "EMAIL_USER",
    "EMAIL_PASS",
    "GEMINI_API_KEY",
    "TAVILY_API_KEY",
    "EXA_API_KEY",
    "SEARXNG_BASE_URL",
    "EMBEDDING_API_KEY",
    "EMBEDDING_PROVIDER",
    "EMBEDDING_BASE_URL",
    "EMBEDDING_MODEL",
    "EMBEDDING_DIMENSIONS",
    "BILLING_ENABLED_METHODS",
    "PAYMENT_WEBHOOK_SECRET",
    "APP_PUBLIC_API_URL",
    "PAYOS_BASE_URL",
    "PAYOS_CLIENT_ID",
    "PAYOS_API_KEY",
    "PAYOS_CHECKSUM_KEY",
)
BILLING_RELEASE_MODES = frozenset({"FREE_BETA", "PAID_ENABLED"})
EMBEDDING_PROVIDERS = frozenset({"google_ai_studio", "local", "embeddinggemma"})


def _validate_https_endpoint(name: str, raw: str, local_error: str) -> None:
    """Validate that a staging external endpoint uses HTTPS and is non-local."""
    url = urlsplit(raw)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError(f"{name} must be an HTTPS endpoint without credentials/query")
    if url.hostname in ("localhost", "host.docker.internal") or url.hostname.startswith(
        "127."
    ):
        raise ValueError(local_error)


CLOUDFLARE_TRUSTED_PROXIES = (
    "127.0.0.1/32,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,"
    "173.245.48.0/20,103.21.244.0/22,103.22.200.0/22,103.31.4.0/22,"
    "141.101.64.0/18,108.162.192.0/18,190.93.240.0/20,188.114.96.0/20,"
    "197.234.240.0/22,198.41.128.0/17,162.158.0.0/15,104.16.0.0/13,"
    "104.24.0.0/14,172.64.0.0/13,131.0.72.0/22,"
    "2400:cb00::/32,2606:4700::/32,2803:f800::/32,2405:b500::/32,"
    "2405:8100::/32,2a06:98c0::/29,2c0f:f248::/32"
)


def render(values: dict[str, str]) -> tuple[str, dict[str, str]]:
    for key in REQUIRED:
        if not values.get(key):
            raise ValueError(f"Missing required setting: {key}")
    domain = values.get("FOCUSFLOW_DOMAIN", "")
    namespace = values.get("IMAGE_NAMESPACE", "")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]+", domain) or "." not in domain:
        raise ValueError("Invalid FOCUSFLOW_DOMAIN")
    if not re.fullmatch(r"ghcr\.io/[a-z0-9_.-]+", namespace):
        raise ValueError("Invalid IMAGE_NAMESPACE")
    for key in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "REDIS_PASSWORD"):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", values[key]):
            raise ValueError(
                f"{key} must be URL-safe (letters, digits, underscore, hyphen)"
            )
    _validate_https_endpoint(
        "LLM_BASE_URL",
        values["LLM_BASE_URL"],
        "Staging needs a CobHub endpoint reachable from the VM",
    )
    embedding_provider = values.get("EMBEDDING_PROVIDER") or ""
    if embedding_provider and embedding_provider not in EMBEDDING_PROVIDERS:
        raise ValueError("Invalid EMBEDDING_PROVIDER")
    embedding_base_url = values.get("EMBEDDING_BASE_URL") or ""
    if embedding_base_url:
        _validate_https_endpoint(
            "EMBEDDING_BASE_URL",
            embedding_base_url,
            "Staging needs an embedding endpoint reachable from the VM",
        )
    elif embedding_provider in ("local", "embeddinggemma"):
        raise ValueError(
            "EMBEDDING_BASE_URL is required for local/embeddinggemma provider"
        )
    searxng_base_url = values.get("SEARXNG_BASE_URL") or ""
    if searxng_base_url:
        _validate_https_endpoint(
            "SEARXNG_BASE_URL",
            searxng_base_url,
            "Staging needs a SearXNG endpoint reachable from the VM",
        )
    embedding_dimensions = values.get("EMBEDDING_DIMENSIONS") or ""
    if embedding_dimensions and (
        not isinstance(embedding_dimensions, str)
        or not embedding_dimensions.isascii()
        or not embedding_dimensions.isdigit()
        or int(embedding_dimensions) <= 0
    ):
        raise ValueError("EMBEDDING_DIMENSIONS must be a positive integer")
    billing_release_mode = values.get("BILLING_RELEASE_MODE") or "FREE_BETA"
    if billing_release_mode not in BILLING_RELEASE_MODES:
        raise ValueError("Invalid BILLING_RELEASE_MODE")
    app_public_api_url = values.get("APP_PUBLIC_API_URL") or ""
    if app_public_api_url:
        _validate_https_endpoint(
            "APP_PUBLIC_API_URL",
            app_public_api_url,
            "Staging needs a public HTTPS APP_PUBLIC_API_URL reachable from payment gateways",
        )
        if urlsplit(app_public_api_url).path.rstrip("/").lower().endswith("/api"):
            raise ValueError(
                "APP_PUBLIC_API_URL must be the public API origin without a trailing /api path"
            )
        app_public_api_url = app_public_api_url.rstrip("/")
    else:
        app_public_api_url = f"https://{domain}"
    settings = {key: values[key] for key in REQUIRED}
    settings.update({key: values[key] for key in OPTIONAL if values.get(key)})
    settings.update(
        ENVIRONMENT="production",
        DEBUG="false",
        BILLING_RELEASE_MODE=billing_release_mode,
        BILLING_ENABLED_METHODS=values.get("BILLING_ENABLED_METHODS") or "vietqr",
        PAYMENT_PROVIDER="payos",
        APP_PUBLIC_API_URL=app_public_api_url,
        CALENDAR_PROVIDER="google",
        GOOGLE_REDIRECT_URI=f"https://{domain}/api/v1/account/calendar/google/callback",
        CALENDAR_WEBHOOK_BASE_URL=f"https://{domain}",
        RATE_LIMIT_TRUSTED_PROXIES=CLOUDFLARE_TRUSTED_PROXIES,
        FRONTEND_URL=f"https://{domain}",
        BACKEND_CORS_ORIGINS=f"https://{domain}",
        CSRF_TRUSTED_ORIGINS=f"https://{domain}",
        AI_CONFIG_SOURCE="auto",
        LLM_API_KEY=values.get("LLM_API_KEY", ""),
        LLM_PROVIDER="gemini",
        LLM_THINKING_CONTROL="model_suffix",
        LLM_MODEL="gemini-4-hydrogen-medium",
        LLM_MODEL_LOW="gemini-4-hydrogen-low",
        LLM_MODEL_MEDIUM="gemini-4-hydrogen-medium",
        LLM_MODEL_HIGH="gemini-4-hydrogen-high",
        LLM_FALLBACK_MODELS="",
    )
    lines = []
    for key, value in settings.items():
        if any(char in value for char in ("\n", "\r", "\0")):
            raise ValueError(f"Multiline/control setting rejected: {key}")
        escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$")
        lines.append(f'{key}="{escaped}"')
    return "\n".join(lines) + "\n", {"domain": domain, "image_namespace": namespace}


def atomic_write(path: Path, data: str) -> None:
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main() -> None:
    try:
        values = json.load(sys.stdin)
        if not isinstance(values, dict) or any(
            not isinstance(v, str) for v in values.values()
        ):
            raise ValueError("Expected a JSON object of string settings")
        text, public = render(values)
        directory = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/opt/focusflow")
        atomic_write(directory / ".env", text)
        atomic_write(directory / ".deployment.json", json.dumps(public))
    except (ValueError, OSError) as exc:
        # Exceptions above contain only field names, never their secret values.
        if isinstance(exc, ValueError) and not isinstance(exc, json.JSONDecodeError):
            print(str(exc), file=sys.stderr)
        else:
            print("Deployment settings could not be rendered", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()

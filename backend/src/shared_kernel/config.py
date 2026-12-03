import base64
import json
import logging
import os
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, Self
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_logger = logging.getLogger(__name__)

_DEFAULT_SECRET_KEY = "change_this_to_a_super_secret_64_character_hex_key_for_jwt_signing"


def _is_valid_fernet_key(key: str) -> bool:
    """Return True iff key is a valid 32-byte url-safe base64 Fernet key."""
    cleaned = (key or "").strip()
    if not cleaned:
        return False
    try:
        raw_key = cleaned.encode("utf-8")
        decoded = base64.urlsafe_b64decode(raw_key)
        if len(decoded) != 32:
            return False
        Fernet(raw_key)
        return True
    except Exception:
        return False


_DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:4200",
    "http://127.0.0.1:4200",
)


def normalize_origin(raw: str, *, allow_url_path: bool = False) -> str | None:
    """Normalize an HTTP(S) origin string to ``scheme://host[:port]``.

    Returns ``None`` for wildcards, ``null``, non-HTTP(S) schemes, credentials,
    malformed URLs, or (when ``allow_url_path=False``) values containing a path,
    query, or fragment.
    """
    cleaned = (raw or "").strip()
    if not cleaned or cleaned == "*" or cleaned.lower() == "null":
        return None
    if any(ch.isspace() for ch in cleaned):
        return None

    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        return None

    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        return None
    if parsed.username is not None or parsed.password is not None:
        return None
    if not allow_url_path and (parsed.path or parsed.query or parsed.fragment):
        return None

    hostname = (parsed.hostname or "").lower()
    if not hostname:
        return None

    try:
        port = parsed.port
    except ValueError:
        return None

    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None

    host_part = f"[{hostname}]" if ":" in hostname else hostname
    if port is not None:
        return f"{scheme}://{host_part}:{port}"
    return f"{scheme}://{host_part}"


def _parse_origin_list(raw: str) -> list[str]:
    """Parse a JSON array or comma-separated origin string into raw entries."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return []
    if cleaned.startswith("["):
        parsed = json.loads(cleaned)
        if not isinstance(parsed, list):
            raise ValueError("Origin configuration JSON must be a list of origin strings")
        return [str(item).strip() for item in parsed if str(item).strip()]
    return [part.strip() for part in cleaned.split(",") if part.strip()]


class Settings(BaseSettings):
    """Application settings loaded from environment variables (.env)."""

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Environment
    environment: str = "development"
    debug: bool = True
    backend_cors_origins: str = '["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:4200", "http://127.0.0.1:4200"]'
    csrf_trusted_origins: str = ""
    frontend_url: str = "http://localhost:3000"

    # PostgreSQL 16 (Asyncpg)
    database_url: str = (
        "postgresql+asyncpg://focusflow_user:focusflow_secure_password@localhost:5432/focusflow_db"
    )
    database_url_sync: str = (
        "postgresql://focusflow_user:focusflow_secure_password@localhost:5432/focusflow_db"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_timeout: float = 15.0
    db_pool_recycle: int = 1800
    db_pool_pre_ping: bool = True
    db_connect_timeout: float = 10.0
    db_command_timeout: float = 23.0
    db_statement_timeout_ms: int = 20000
    db_lock_timeout_ms: int = 10000

    # Redis 7 (AOF + Streams)
    redis_url: str = "redis://localhost:6379/0"

    # Distributed Rate Limiting (AUD-HIGH-05)
    rate_limit_enabled: bool = True
    rate_limit_trusted_proxies: str = "127.0.0.1/32,::1/128,172.16.0.0/12,10.0.0.0/8,192.168.0.0/16"
    rate_limit_overrides_json: str = ""

    # Security & Auth (Argon2id + PyJWT + Fernet)
    secret_key: str = _DEFAULT_SECRET_KEY
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    admin_session_max_hours: int = 8
    fernet_key: str = ""
    google_client_id: str = ""

    # Mail & OTP Configuration (ADR-008, Mailpit on localhost:1025 in dev/test)
    email_backend: str = "smtp"
    email_host: str = "localhost"
    email_port: int = 1025
    email_user: str = ""
    email_pass: str = ""
    email_from: str = "FocusFlow Support <no-reply@focusflow.local>"
    otp_ttl_seconds: int = 300
    otp_cooldown_seconds: int = 60
    otp_max_attempts: int = 3

    # Provider-Agnostic LLM (ADR-006: gemini | openai | anthropic | ollama)
    llm_provider: str = "gemini"
    llm_thinking_control: Literal["model_suffix", "param"] = "model_suffix"
    llm_model: str = "gemini-3.8-flash-medium"
    llm_model_low: str = "gemini-3.8-flash-low"
    llm_model_medium: str = "gemini-3.8-flash-medium"
    llm_model_high: str = "gemini-3.8-flash-high"
    llm_embedding_model: str = "gemini/gemini-embedding-2"
    llm_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("llm_api_key", "llm_key"),
    )
    llm_base_url: str = ""
    llm_fallback_models: str = ""
    llm_thinking_level: str = "MEDIUM"
    llm_schema_enforced_by_gateway: bool = False
    llm_max_tool_calls: int = 4
    llm_tool_timeout_seconds: float = 5.0

    # Dedicated Google AI Studio Embedding (isolated from cobhub LLM gateway)
    embedding_provider: str = "google_ai_studio"
    embedding_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("embedding_api_key"),
    )
    embedding_model: str = "gemini/gemini-embedding-2"
    embedding_base_url: str = ""
    embedding_dimensions: int = 768

    # AI Hard Timeout & Stage Budgets (SRS v1.3 hard cap 55s; measured p95 * 1.3..1.5)
    ai_hard_timeout_seconds: float = 55.0
    ai_sse_pipeline_timeout_seconds: float = 55.0
    ai_clarifier_timeout_seconds: float = 15.0
    ai_clarifier_followup_timeout_seconds: float = 7.5
    ai_milestone_planner_timeout_seconds: float = 50.0
    ai_task_decomposer_timeout_seconds: float = 36.0
    ai_tool_call_timeout_seconds: float = 40.0
    tier3_judge_timeout_seconds: float = 5.0
    ai_weekly_review_timeout_seconds: float = 10.5
    ai_prove_question_timeout_seconds: float = 20.0
    ai_prove_grader_timeout_seconds: float = 25.0
    # Prove Mode v2 governance (UC-20)
    prove_pass_threshold: int = 70
    prove_retake_cooldown_hours: float = 24.0
    ai_min_judge_remaining_seconds: float = 3.0
    ai_min_retry_remaining_seconds: float = 12.0
    ai_proposal_finalize_reserve_seconds: float = 6.0
    ai_multi_wave_extra_seconds_per_wave: float = Field(default=42.0, ge=10.0, le=120.0)
    ai_multi_wave_max_pipeline_timeout_seconds: float = Field(default=300.0, ge=55.0, le=600.0)
    ai_prefetch_budget_seconds: float = 5.0
    ai_grounded_min_remaining_to_dispatch_seconds: float = 2.0
    ai_grounded_resource_per_query_timeout_seconds: float = 3.5
    ai_grounded_resource_max_calls_per_job: int = 3
    ai_grounded_resource_max_concurrency: int = 2
    ai_grounded_circuit_failure_threshold: int = 3
    ai_grounded_circuit_open_seconds: int = 60
    ai_min_wave_llm_budget_seconds: float = 20.0
    ai_max_tasks_per_subjob: int = 10
    ai_max_milestone_minutes_per_subjob: int = 900
    ai_decomposer_prompt_resource_cap: int = 3
    ai_grounded_cache_ttl_seconds: int = 86_400

    enable_tier3_judge: bool = False
    decomposer_architecture_mode: Literal["monolithic", "milestone_scoped"] = "milestone_scoped"
    ai_max_concurrent_llm_requests: int = 6
    ai_decomposer_max_concurrency: int = 6
    ai_harness_v2_enabled: bool = True
    ai_circuit_breaker_enabled: bool = True
    clarification_engine_v2_enabled: bool = True
    knowledge_rag_enabled: bool = True
    learner_memory_enabled: bool = True
    spatio_temporal_v2_hard_solver_enabled: bool = True
    spatio_temporal_v2_soft_pacing_enabled: bool = True
    spatio_temporal_soft_end_buffer_ratio: float = 0.12
    spatio_temporal_soft_max_consecutive_days: int = 5
    milestone_effort_allocator_enabled: bool = True
    ai_milestone_thinking_level: str = "MEDIUM"
    ai_enable_grounded_resource_search: bool = True
    ai_grounded_resource_timeout_seconds: float = 10.0
    ai_grounded_resource_min_tier1_count: int = 3
    ai_milestone_target_utilization: float = 0.85
    ai_milestone_min_effort_ratio: float = 0.65
    ai_milestone_alpha_beginner: float = 1.15
    ai_milestone_alpha_intermediate: float = 1.00
    ai_milestone_alpha_advanced: float = 0.85
    ai_circuit_failure_threshold: int = 3
    ai_circuit_window_seconds: int = 60
    ai_circuit_open_seconds: int = 60
    knowledge_upload_dir: str = Field(
        default_factory=lambda: str(
            Path(tempfile.gettempdir())
            / f"focusflow-knowledge-{os.getuid() if hasattr(os, 'getuid') else 'private'}"
        )
    )
    knowledge_file_max_bytes: int = 20 * 1024 * 1024
    knowledge_url_max_bytes: int = 5 * 1024 * 1024
    knowledge_url_timeout_seconds: float = 8.0
    knowledge_max_extracted_chars: int = 500_000
    knowledge_docx_max_entries: int = 500
    knowledge_docx_max_uncompressed_bytes: int = 50 * 1024 * 1024
    knowledge_docx_max_compression_ratio: float = 100.0
    knowledge_pdf_max_pages: int = 500

    # External Providers & Billing Release Gating
    billing_release_mode: Literal["FREE_BETA", "PAID_ENABLED"] = "FREE_BETA"
    payment_provider: str = "sepay"
    payment_webhook_secret: str = ""
    app_public_api_url: str = ""
    payos_base_url: str = "https://api-merchant.payos.vn"
    payos_client_id: str = ""
    payos_api_key: str = ""
    payos_checksum_key: str = ""
    momo_base_url: str = "https://payment.momo.vn"
    momo_partner_code: str = ""
    momo_access_key: str = ""
    momo_secret_key: str = ""
    vnpay_payment_url: str = "https://pay.vnpay.vn/vpcpay.html"
    vnpay_tmn_code: str = ""
    vnpay_hash_secret: str = ""
    billing_enabled_methods: str = "vietqr,momo,vnpay"
    calendar_provider: str = "google"
    calendar_encryption_key: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:3000/api/v1/account/calendar/google/callback"
    calendar_webhook_base_url: str = "http://localhost:3000"

    @model_validator(mode="after")
    def _validate_db_pool_settings(self) -> Self:
        if int(self.db_pool_size) < 1:
            raise ValueError("db_pool_size must be >= 1")
        if int(self.db_max_overflow) < 0:
            raise ValueError("db_max_overflow must be >= 0")
        if float(self.db_pool_timeout) <= 0:
            raise ValueError("db_pool_timeout must be > 0")
        if int(self.db_pool_recycle) < 0:
            raise ValueError("db_pool_recycle must be >= 0")
        if float(self.db_connect_timeout) <= 0:
            raise ValueError("db_connect_timeout must be > 0")
        if float(self.db_command_timeout) <= 0:
            raise ValueError("db_command_timeout must be > 0")
        if int(self.db_statement_timeout_ms) <= 0:
            raise ValueError("db_statement_timeout_ms must be > 0")
        if int(self.db_lock_timeout_ms) <= 0:
            raise ValueError("db_lock_timeout_ms must be > 0")
        return self

    @model_validator(mode="after")
    def _validate_ai_timeout_budgets(self) -> Self:
        if not (0.0 < float(self.ai_milestone_target_utilization) <= 1.0):
            raise ValueError("ai_milestone_target_utilization must be in (0.0, 1.0]")
        if not (0.0 < float(self.ai_milestone_min_effort_ratio) <= 1.0):
            raise ValueError("ai_milestone_min_effort_ratio must be in (0.0, 1.0]")
        if not (0.0 <= float(self.spatio_temporal_soft_end_buffer_ratio) < 1.0):
            raise ValueError("spatio_temporal_soft_end_buffer_ratio must be in [0.0, 1.0)")
        if int(self.spatio_temporal_soft_max_consecutive_days) < 1:
            raise ValueError("spatio_temporal_soft_max_consecutive_days must be >= 1")
        if int(self.embedding_dimensions) <= 0:
            raise ValueError("embedding_dimensions must be > 0")
        if int(self.ai_max_concurrent_llm_requests) < 1:
            raise ValueError("ai_max_concurrent_llm_requests must be >= 1")
        if int(self.ai_decomposer_max_concurrency) < 1:
            raise ValueError("ai_decomposer_max_concurrency must be >= 1")
        positive_float_fields = (
            "ai_prefetch_budget_seconds",
            "ai_grounded_min_remaining_to_dispatch_seconds",
            "ai_grounded_resource_per_query_timeout_seconds",
            "ai_min_wave_llm_budget_seconds",
        )
        for field_name in positive_float_fields:
            val = float(getattr(self, field_name))
            if val <= 0:
                raise ValueError(f"{field_name} must be > 0 (got {val})")
        positive_int_fields = (
            "ai_grounded_resource_max_calls_per_job",
            "ai_grounded_resource_max_concurrency",
            "ai_grounded_circuit_failure_threshold",
            "ai_grounded_circuit_open_seconds",
            "ai_max_tasks_per_subjob",
            "ai_max_milestone_minutes_per_subjob",
            "ai_decomposer_prompt_resource_cap",
            "ai_grounded_cache_ttl_seconds",
        )
        for field_name in positive_int_fields:
            int_val = int(getattr(self, field_name))
            if int_val < 1:
                raise ValueError(f"{field_name} must be >= 1 (got {int_val})")
        hard_cap = float(self.ai_hard_timeout_seconds)
        if hard_cap <= 0:
            raise ValueError("ai_hard_timeout_seconds must be > 0")

        stage_fields = (
            "ai_sse_pipeline_timeout_seconds",
            "ai_clarifier_timeout_seconds",
            "ai_clarifier_followup_timeout_seconds",
            "ai_milestone_planner_timeout_seconds",
            "ai_task_decomposer_timeout_seconds",
            "ai_tool_call_timeout_seconds",
            "tier3_judge_timeout_seconds",
            "ai_weekly_review_timeout_seconds",
            "ai_prove_question_timeout_seconds",
            "ai_prove_grader_timeout_seconds",
            "ai_min_judge_remaining_seconds",
            "ai_min_retry_remaining_seconds",
            "ai_proposal_finalize_reserve_seconds",
        )
        for field_name in stage_fields:
            val = float(getattr(self, field_name))
            if val <= 0:
                raise ValueError(f"{field_name} must be > 0 (got {val})")
            if val > hard_cap:
                raise ValueError(
                    f"{field_name} ({val}s) cannot exceed ai_hard_timeout_seconds ({hard_cap}s)"
                )

        if self.ai_tool_call_timeout_seconds > self.ai_milestone_planner_timeout_seconds:
            raise ValueError(
                "ai_tool_call_timeout_seconds cannot exceed ai_milestone_planner_timeout_seconds"
            )
        if self.ai_tool_call_timeout_seconds > self.ai_sse_pipeline_timeout_seconds:
            raise ValueError(
                "ai_tool_call_timeout_seconds cannot exceed ai_sse_pipeline_timeout_seconds"
            )
        if self.ai_milestone_planner_timeout_seconds > self.ai_sse_pipeline_timeout_seconds:
            raise ValueError(
                "ai_milestone_planner_timeout_seconds cannot exceed ai_sse_pipeline_timeout_seconds"
            )
        if self.ai_task_decomposer_timeout_seconds > self.ai_sse_pipeline_timeout_seconds:
            raise ValueError(
                "ai_task_decomposer_timeout_seconds cannot exceed ai_sse_pipeline_timeout_seconds"
            )
        if self.ai_proposal_finalize_reserve_seconds >= self.ai_sse_pipeline_timeout_seconds:
            raise ValueError(
                "ai_proposal_finalize_reserve_seconds must be smaller than "
                "ai_sse_pipeline_timeout_seconds"
            )
        if float(self.ai_multi_wave_max_pipeline_timeout_seconds) < float(
            self.ai_sse_pipeline_timeout_seconds
        ):
            raise ValueError(
                "ai_multi_wave_max_pipeline_timeout_seconds cannot be smaller than "
                "ai_sse_pipeline_timeout_seconds"
            )
        return self

    @model_validator(mode="after")
    def _validate_environment_security(self) -> Self:
        env = (self.environment or "").strip().lower()
        if env in ("staging", "production") and self.debug:
            raise ValueError("debug must be False in staging/production")
        using_default_secret = not self.secret_key.strip() or self.secret_key == _DEFAULT_SECRET_KEY
        if env == "production" and using_default_secret:
            raise ValueError("secret_key must not use the default value in production")
        if env == "staging" and using_default_secret:
            _logger.warning(
                "Staging environment is using the default secret_key; override SECRET_KEY before public exposure."
            )
        cal_provider = (self.calendar_provider or "").strip().lower()
        if cal_provider in ("google", "google_calendar"):
            effective_cal_key = (self.calendar_encryption_key or self.fernet_key).strip()
            if not _is_valid_fernet_key(effective_cal_key):
                if env == "production":
                    raise ValueError(
                        "CALENDAR_ENCRYPTION_KEY (or FERNET_KEY) must be a valid 32-byte "
                        "url-safe base64 Fernet key in production when calendar_provider='google'"
                    )
                if env == "staging":
                    _logger.warning(
                        "Staging environment has calendar_provider='google' without a valid "
                        "CALENDAR_ENCRYPTION_KEY; configure a valid Fernet key before public exposure."
                    )
        raw_cors_entries = _parse_origin_list(self.backend_cors_origins)
        if any(entry == "*" for entry in raw_cors_entries):
            raise ValueError(
                "backend_cors_origins must not contain '*' when credentialed CORS is enabled"
            )
        raw_csrf_entries = _parse_origin_list(self.csrf_trusted_origins)
        if any(entry == "*" for entry in raw_csrf_entries):
            raise ValueError("csrf_trusted_origins must not contain '*'")
        return self

    @property
    def cors_origins(self) -> list[str]:
        """Return normalized explicit CORS origins (never containing wildcard '*')."""
        raw_entries = _parse_origin_list(self.backend_cors_origins)
        if not raw_entries:
            raw_entries = list(_DEFAULT_CORS_ORIGINS)

        normalized: list[str] = []
        for entry in raw_entries:
            origin = normalize_origin(entry, allow_url_path=False)
            if origin and origin not in normalized:
                normalized.append(origin)
        return normalized

    @property
    def csrf_trusted_origin_set(self) -> frozenset[str]:
        """Return normalized origins trusted for cookie-authenticated CSRF checks."""
        trusted: set[str] = set(self.cors_origins)

        frontend_origin = normalize_origin(self.frontend_url, allow_url_path=True)
        if frontend_origin:
            trusted.add(frontend_origin)

        for entry in _parse_origin_list(self.csrf_trusted_origins):
            origin = normalize_origin(entry, allow_url_path=False)
            if origin:
                trusted.add(origin)

        return frozenset(trusted)

    def staging_readiness_summary(self) -> dict[str, Any]:
        """Return strictly non-secret readiness flags for health/staging diagnostics."""
        return {
            "environment": self.environment,
            "debug": self.debug,
            "rag_embedding_configured": (
                bool((self.embedding_base_url or "").strip())
                if (self.embedding_provider or "").strip().lower() in {"local", "embeddinggemma"}
                else bool((self.embedding_api_key or "").strip())
            ),
            "email_backend": self.email_backend,
            "email_host": self.email_host,
            "calendar_webhook_https_ready": (
                (self.calendar_webhook_base_url or "").strip().lower().startswith("https://")
            ),
            "secret_key_is_default": self.secret_key == _DEFAULT_SECRET_KEY,
        }


DEV_TEST_ENVIRONMENTS: frozenset[str] = frozenset({"development", "dev", "test", "local"})
IMPLEMENTED_LIVE_PAYMENT_PROVIDERS: frozenset[str] = frozenset({"payos", "momo", "vnpay", "multi"})

PaymentMethodKey = Literal["VIETQR", "MOMO", "VNPAY"]

_PAYMENT_METHOD_METADATA: dict[PaymentMethodKey, tuple[str, str, str]] = {
    "VIETQR": (
        "PAYOS",
        "VietQR (Chuyển khoản ngân hàng 24/7)",
        "Quét mã QR bằng ứng dụng ngân hàng hoặc sao chép thông tin chuyển khoản. Tự động xác nhận qua PayOS.",
    ),
    "MOMO": (
        "MOMO",
        "Ví MoMo",
        "Thanh toán nhanh qua ứng dụng ví điện tử MoMo hoặc quét mã QR MoMo.",
    ),
    "VNPAY": (
        "VNPAY",
        "VNPay (ATM / VNPAY-QR / Thẻ quốc tế)",
        "Chuyển hướng an toàn đến cổng VNPay hỗ trợ thẻ nội địa, VNPAY-QR và Visa/Mastercard.",
    ),
}

_PROVIDER_ALLOWED_METHODS: dict[str, frozenset[PaymentMethodKey]] = {
    "multi": frozenset({"VIETQR", "MOMO", "VNPAY"}),
    "payos": frozenset({"VIETQR"}),
    "momo": frozenset({"MOMO"}),
    "vnpay": frozenset({"VNPAY"}),
}

FREE_BETA_STATUS_MESSAGE = "FocusFlow đang trong giai đoạn Free Beta — gói Premium sẽ sớm mở bán."
PAID_UNAVAILABLE_STATUS_MESSAGE = (
    "Cổng thanh toán trực tuyến chưa sẵn sàng trong môi trường hiện tại."
)
LOCAL_MOCK_STATUS_MESSAGE = (
    "Chế độ thanh toán giả lập (local_mock) đang bật cho môi trường thử nghiệm cô lập."
)


@dataclass(frozen=True, slots=True)
class PaymentMethodCapability:
    """Server-owned availability status for a single payment method."""

    method: PaymentMethodKey
    provider: str
    enabled: bool
    display_name: str
    description: str
    is_mock: bool
    disabled_reason: str | None = None


@dataclass(frozen=True, slots=True)
class BillingCapabilities:
    """Server-owned, fail-closed billing capability matrix derived from Settings."""

    release_mode: Literal["FREE_BETA", "PAID_ENABLED"]
    checkout_enabled: bool
    mock_confirm_enabled: bool
    provider: str
    status_message: str
    unavailable_code: str | None = None
    unavailable_reason: str | None = None
    methods: tuple[PaymentMethodCapability, ...] = ()

    @property
    def disabled_code(self) -> str | None:
        return self.unavailable_code

    @property
    def disabled_message(self) -> str | None:
        return self.unavailable_reason


def _parse_enabled_billing_methods(raw: str) -> frozenset[PaymentMethodKey]:
    parsed: set[PaymentMethodKey] = set()
    for token in (raw or "").split(","):
        normalized = token.strip().upper()
        if normalized == "VIETQR":
            parsed.add("VIETQR")
        elif normalized == "MOMO":
            parsed.add("MOMO")
        elif normalized == "VNPAY":
            parsed.add("VNPAY")
    return frozenset(parsed)


def _disabled_methods(reason: str) -> tuple[PaymentMethodCapability, ...]:
    ordered: tuple[PaymentMethodKey, ...] = ("VIETQR", "MOMO", "VNPAY")
    return tuple(
        PaymentMethodCapability(
            method=method,
            provider=_PAYMENT_METHOD_METADATA[method][0],
            enabled=False,
            display_name=_PAYMENT_METHOD_METADATA[method][1],
            description=_PAYMENT_METHOD_METADATA[method][2],
            is_mock=False,
            disabled_reason=reason,
        )
        for method in ordered
    )


def _has_live_method_credentials(settings: Settings, method: PaymentMethodKey) -> bool:
    if method == "VIETQR":
        return bool(
            (settings.payos_client_id or "").strip()
            and (settings.payos_api_key or "").strip()
            and (settings.payos_checksum_key or "").strip()
        )
    if method == "MOMO":
        return bool(
            (settings.momo_partner_code or "").strip()
            and (settings.momo_access_key or "").strip()
            and (settings.momo_secret_key or "").strip()
            and (settings.app_public_api_url or "").strip()
        )
    if method == "VNPAY":
        return bool(
            (settings.vnpay_tmn_code or "").strip() and (settings.vnpay_hash_secret or "").strip()
        )
    return False


def resolve_billing_capabilities(settings: Settings) -> BillingCapabilities:
    """Resolve billing release mode and per-gateway payment capabilities fail-closed.

    - FREE_BETA: Disables all payment methods, checkout, and mock-confirm across all environments.
    - PAID_ENABLED + local_mock:
      * In dev/test/local: enables configured methods in mock mode (`provider="MOCK"`).
      * Outside dev/test/local: fails closed (`BILLING_MOCK_FORBIDDEN`).
    - PAID_ENABLED + live provider (`multi`, `payos`, `momo`, `vnpay`):
      * Evaluates each payment method's production credentials independently.
      * If zero methods are enabled (or provider is unimplemented like `sepay`), fails closed
        with `BILLING_PROVIDER_UNCONFIGURED`.
    """
    release_mode = settings.billing_release_mode
    env = (settings.environment or "").strip().lower()
    provider = (settings.payment_provider or "").strip().lower()
    configured_methods = _parse_enabled_billing_methods(settings.billing_enabled_methods)
    ordered_methods: tuple[PaymentMethodKey, ...] = ("VIETQR", "MOMO", "VNPAY")

    if release_mode == "FREE_BETA":
        return BillingCapabilities(
            release_mode="FREE_BETA",
            checkout_enabled=False,
            mock_confirm_enabled=False,
            provider="none",
            status_message=FREE_BETA_STATUS_MESSAGE,
            unavailable_code="BILLING_FREE_BETA_DISABLED",
            unavailable_reason=f"BILLING_FREE_BETA_DISABLED: {FREE_BETA_STATUS_MESSAGE}",
            methods=_disabled_methods(FREE_BETA_STATUS_MESSAGE),
        )

    # MODE B: PAID_ENABLED
    if provider == "local_mock":
        if env in DEV_TEST_ENVIRONMENTS:
            mock_methods = tuple(
                PaymentMethodCapability(
                    method=method,
                    provider="MOCK",
                    enabled=method in configured_methods,
                    display_name=_PAYMENT_METHOD_METADATA[method][1],
                    description=_PAYMENT_METHOD_METADATA[method][2],
                    is_mock=True,
                    disabled_reason=(
                        None
                        if method in configured_methods
                        else "Phương thức thanh toán này đang tạm tắt trong cấu hình hệ thống."
                    ),
                )
                for method in ordered_methods
            )
            if not any(m.enabled for m in mock_methods):
                return BillingCapabilities(
                    release_mode="PAID_ENABLED",
                    checkout_enabled=False,
                    mock_confirm_enabled=False,
                    provider="none",
                    status_message=PAID_UNAVAILABLE_STATUS_MESSAGE,
                    unavailable_code="BILLING_PROVIDER_UNCONFIGURED",
                    unavailable_reason=(
                        "No billing payment methods are enabled in BILLING_ENABLED_METHODS."
                    ),
                    methods=mock_methods,
                )
            return BillingCapabilities(
                release_mode="PAID_ENABLED",
                checkout_enabled=True,
                mock_confirm_enabled=True,
                provider="local_mock",
                status_message=LOCAL_MOCK_STATUS_MESSAGE,
                methods=mock_methods,
            )
        return BillingCapabilities(
            release_mode="PAID_ENABLED",
            checkout_enabled=False,
            mock_confirm_enabled=False,
            provider="none",
            status_message=PAID_UNAVAILABLE_STATUS_MESSAGE,
            unavailable_code="BILLING_MOCK_FORBIDDEN",
            unavailable_reason=(
                f"Mock payment provider (local_mock) is disabled in '{env}' environment; "
                f"a live payment gateway adapter is not configured."
            ),
            methods=_disabled_methods(
                "Chế độ thanh toán giả lập (local_mock) bị vô hiệu hóa ngoài môi trường phát triển."
            ),
        )

    if provider in IMPLEMENTED_LIVE_PAYMENT_PROVIDERS:
        allowed_for_provider = _PROVIDER_ALLOWED_METHODS[provider]
        live_methods: list[PaymentMethodCapability] = []
        for method in ordered_methods:
            gateway_name, display_name, description = _PAYMENT_METHOD_METADATA[method]
            if method not in configured_methods or method not in allowed_for_provider:
                live_methods.append(
                    PaymentMethodCapability(
                        method=method,
                        provider=gateway_name,
                        enabled=False,
                        display_name=display_name,
                        description=description,
                        is_mock=False,
                        disabled_reason="Phương thức thanh toán này đang tắt trong cấu hình hệ thống.",
                    )
                )
            elif not _has_live_method_credentials(settings, method):
                live_methods.append(
                    PaymentMethodCapability(
                        method=method,
                        provider=gateway_name,
                        enabled=False,
                        display_name=display_name,
                        description=description,
                        is_mock=False,
                        disabled_reason="Cổng thanh toán chưa được cấu hình đầy đủ thông tin kết nối.",
                    )
                )
            else:
                live_methods.append(
                    PaymentMethodCapability(
                        method=method,
                        provider=gateway_name,
                        enabled=True,
                        display_name=display_name,
                        description=description,
                        is_mock=False,
                        disabled_reason=None,
                    )
                )

        methods_tuple = tuple(live_methods)
        if any(m.enabled for m in methods_tuple):
            return BillingCapabilities(
                release_mode="PAID_ENABLED",
                checkout_enabled=True,
                mock_confirm_enabled=False,
                provider=provider,
                status_message="Thanh toán Premium trực tuyến đã sẵn sàng.",
                methods=methods_tuple,
            )

        return BillingCapabilities(
            release_mode="PAID_ENABLED",
            checkout_enabled=False,
            mock_confirm_enabled=False,
            provider="none",
            status_message=PAID_UNAVAILABLE_STATUS_MESSAGE,
            unavailable_code="BILLING_PROVIDER_UNCONFIGURED",
            unavailable_reason=(
                f"Live payment provider '{provider}' has no configured gateway credentials; "
                f"checkout is disabled (fail-closed)."
            ),
            methods=methods_tuple,
        )

    return BillingCapabilities(
        release_mode="PAID_ENABLED",
        checkout_enabled=False,
        mock_confirm_enabled=False,
        provider="none",
        status_message=PAID_UNAVAILABLE_STATUS_MESSAGE,
        unavailable_code="BILLING_PROVIDER_UNCONFIGURED",
        unavailable_reason=(
            f"Live payment provider '{provider or 'none'}' is not configured; "
            f"checkout is disabled (fail-closed)."
        ),
        methods=_disabled_methods(PAID_UNAVAILABLE_STATUS_MESSAGE),
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal, Protocol

from pydantic import ValidationError

ObservableTimeoutCategory = Literal[
    "LOCAL_QUEUE_TIMEOUT",
    "PREFETCH_BUDGET_EXHAUSTED",
    "UPSTREAM_REQUEST_TIMEOUT",
    "PIPELINE_BUDGET_EXHAUSTED",
    "SCHEMA_ERROR",
    "VALIDATION_ERROR",
    "GATEWAY_TIMEOUT",
    "MODEL_TIMEOUT",
]


class LocalQueueTimeoutError(TimeoutError):
    """Timeout waiting on local outbound concurrency semaphore before upstream dispatch."""

    error_category: ObservableTimeoutCategory = "LOCAL_QUEUE_TIMEOUT"

    def __init__(
        self, message: str = "Timed out waiting for local outbound LLM queue slot"
    ) -> None:
        super().__init__(message)
        self.error_category = "LOCAL_QUEUE_TIMEOUT"


class UpstreamRequestTimeoutError(TimeoutError):
    """Timeout while awaiting an upstream LLM gateway or provider response."""

    error_category: ObservableTimeoutCategory = "UPSTREAM_REQUEST_TIMEOUT"

    def __init__(
        self,
        message: str = "Timed out awaiting upstream LLM response",
        *,
        upstream_origin: str | None = None,
    ) -> None:
        super().__init__(message)
        self.error_category = "UPSTREAM_REQUEST_TIMEOUT"
        self.upstream_origin = upstream_origin


class PipelineBudgetExhaustedError(TimeoutError):
    """Timeout raised when the end-to-end pipeline budget or finalization reserve is exhausted."""

    error_category: ObservableTimeoutCategory = "PIPELINE_BUDGET_EXHAUSTED"

    def __init__(self, message: str = "Pipeline timeout budget exhausted") -> None:
        super().__init__(message)
        self.error_category = "PIPELINE_BUDGET_EXHAUSTED"


class AIErrorCategory(StrEnum):
    """Canonical 6-category error taxonomy for FocusFlow AI executions."""

    SCHEMA_MISMATCH = "SCHEMA_MISMATCH"
    TIMEOUT = "TIMEOUT"
    GATEWAY_ERROR = "GATEWAY_ERROR"
    VALIDATION_GATE = "VALIDATION_GATE"
    QUOTA = "QUOTA"
    OTHER = "OTHER"


class SchemaMismatchError(ValueError):
    """Structured output schema mismatch error carrying adapter repair state."""

    code = "AI_SCHEMA_VALIDATION_ERROR"

    def __init__(
        self,
        message: str,
        *,
        already_repaired: bool = False,
        validation_summary: str = "",
        prompt_tokens: int = 0,
        output_tokens: int = 0,
        thinking_tokens: int = 0,
        model_id: str = "",
    ) -> None:
        super().__init__(message)
        self.already_repaired = already_repaired
        self.validation_summary = validation_summary or message
        self.prompt_tokens = prompt_tokens
        self.output_tokens = output_tokens
        self.thinking_tokens = thinking_tokens
        self.model_id = model_id


def format_concise_schema_errors(exc: BaseException, *, max_errors: int = 8) -> str:
    """Format ValidationError / JSONDecodeError / ValueError into concise field diagnostics."""
    if isinstance(exc, SchemaMismatchError) and exc.validation_summary:
        return exc.validation_summary[:600]
    if isinstance(exc, ValidationError):
        parts: list[str] = []
        for err in exc.errors(include_url=False, include_context=False, include_input=False)[
            :max_errors
        ]:
            loc = ".".join(str(p) for p in err.get("loc", ())) or "<root>"
            msg = str(err.get("msg", "invalid value"))
            err_type = str(err.get("type", ""))
            parts.append(f"{loc}: {msg}" + (f" [{err_type}]" if err_type else ""))
        return "; ".join(parts)[:600] or str(exc)[:600]
    if isinstance(exc, json.JSONDecodeError):
        return f"Invalid JSON at line {exc.lineno} col {exc.colno}: {exc.msg}"[:600]
    return str(exc)[:600]


_QUOTA_ERROR_CODES = frozenset(
    {"QUOTA", "QUOTA_EXCEEDED", "INSUFFICIENT_QUOTA", "AI_QUOTA_EXCEEDED"}
)
_VALIDATION_GATE_CODES = frozenset(
    {
        "VALIDATION_GATE",
        "VALIDATION_OVERLOAD",
        "DEPENDENCY_CYCLE_DETECTED",
        "INSUFFICIENT_TASKS",
    }
)
_GATEWAY_HTTP_STATUS_CODES = frozenset({400, 401, 403, 404, 408, 422, 429, 500, 502, 503, 504})
_GATEWAY_EXCEPTION_TYPES = frozenset(
    {
        "ServerError",
        "APIError",
        "ClientError",
        "APIConnectionError",
        "ServiceUnavailableError",
        "InternalServerError",
        "BadGatewayError",
        "GatewayTimeoutError",
        "RateLimitError",
        "AIServiceUnavailableError",
    }
)
_GATEWAY_MESSAGE_MARKERS = (
    "500",
    "502",
    "503",
    "504",
    "429",
    "400",
    "401",
    "403",
    "404",
    "408",
    "422",
    "stream interrupted",
    "servererror",
    "unavailable",
    "resource_exhausted",
    "rate limit",
    "high demand",
    "gateway",
    "unauthorized",
    "forbidden",
    "bad request",
    "invalid api key",
    "permission_denied",
    "permission denied",
    "connection",
    "not_found",
)
_SCHEMA_MESSAGE_MARKERS = (
    "ai_schema_validation_error",
    "missing required keys",
    "expected json object payload",
    "schema mismatch",
    "empty json response",
    "malformed_function_call",
    "validationerror",
    "jsondecodeerror",
)


def is_gateway_pool_unavailable(exc: BaseException) -> bool:
    """CofHub returns 503 without a status number in the SDK exception text."""
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    return status == 503 and "all accounts failed or unhealthy" in str(exc).lower()


def classify_ai_error(exc: BaseException) -> AIErrorCategory:
    """Classify an AI execution exception into the canonical 6-category taxonomy."""
    explicit_category = getattr(exc, "error_category", None)
    if isinstance(explicit_category, AIErrorCategory):
        return explicit_category

    code_upper = str(getattr(exc, "code", "") or "").strip().upper()
    exc_type_name = type(exc).__name__
    exc_type_upper = exc_type_name.upper()
    msg_lower = str(exc).lower()

    if "QUOTAEXCEEDED" in exc_type_upper or code_upper in _QUOTA_ERROR_CODES:
        return AIErrorCategory.QUOTA

    if "VALIDATIONGATE" in exc_type_upper or code_upper in _VALIDATION_GATE_CODES:
        return AIErrorCategory.VALIDATION_GATE

    if isinstance(exc, (SchemaMismatchError, ValidationError, json.JSONDecodeError)):
        return AIErrorCategory.SCHEMA_MISMATCH

    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)) or "TIMEOUT" in exc_type_upper:
        return AIErrorCategory.TIMEOUT

    status_code = getattr(exc, "status_code", None)
    if status_code is None and isinstance(getattr(exc, "code", None), int):
        status_code = getattr(exc, "code", None)
    if isinstance(status_code, int) and status_code in _GATEWAY_HTTP_STATUS_CODES:
        return AIErrorCategory.GATEWAY_ERROR

    if "UNKNOWNAPIRESPONSEERROR" in exc_type_upper:
        return AIErrorCategory.GATEWAY_ERROR

    if any(marker in msg_lower for marker in _SCHEMA_MESSAGE_MARKERS):
        return AIErrorCategory.SCHEMA_MISMATCH

    if isinstance(exc, ValueError) and any(
        marker in msg_lower
        for marker in ("json", "schema", "validation", "empty", "malformed", "parse")
    ):
        return AIErrorCategory.SCHEMA_MISMATCH

    if any(
        marker in msg_lower
        for marker in (
            "timeout",
            "timed out",
            "time budget",
            "quá thời gian chờ",
            "exceeded 60 seconds",
        )
    ):
        return AIErrorCategory.TIMEOUT

    if isinstance(exc, PermissionError) and not any(
        marker in msg_lower
        for marker in ("401", "403", "unauthorized", "forbidden", "permission_denied", "api key")
    ):
        return AIErrorCategory.OTHER

    if (
        isinstance(exc, ConnectionError)
        or (isinstance(exc, OSError) and not isinstance(exc, PermissionError))
        or exc_type_name in _GATEWAY_EXCEPTION_TYPES
        or any(marker in msg_lower for marker in _GATEWAY_MESSAGE_MARKERS)
    ):
        return AIErrorCategory.GATEWAY_ERROR

    return AIErrorCategory.OTHER


def resolve_observable_error_category(
    exc: BaseException | None,
    category: AIErrorCategory | None = None,
) -> str:
    """Resolve granular observable timeout/error category for telemetry logs."""
    if exc is not None:
        explicit = getattr(exc, "error_category", None)
        if isinstance(explicit, str) and not isinstance(explicit, AIErrorCategory):
            cleaned = explicit.strip()
            if cleaned:
                return cleaned
    resolved_cat = (
        category
        if category is not None
        else (classify_ai_error(exc) if exc is not None else AIErrorCategory.OTHER)
    )
    if resolved_cat is AIErrorCategory.TIMEOUT or isinstance(
        exc, (TimeoutError, asyncio.TimeoutError)
    ):
        return "UPSTREAM_REQUEST_TIMEOUT"
    return resolved_cat.value


@dataclass(frozen=True, slots=True)
class LLMToolDeclarationDTO:
    """Provider-agnostic read-only tool declaration for structured LLM calls."""

    name: str
    description: str
    parameters_schema: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class LLMToolCallResultDTO:
    """Audit record of a single read-only tool invocation during an LLM turn."""

    tool_name: str
    arguments: dict[str, Any]
    output: dict[str, Any]


LLMToolExecutor = Callable[[str, dict[str, Any]], Awaitable[dict[str, Any]]]


@dataclass(frozen=True, slots=True)
class LLMUsageMetadata:
    """Token usage and model metadata returned from an LLM invocation."""

    prompt_tokens: int
    completion_tokens: int
    thinking_tokens: int = 0
    model_name: str = "gemini-3.8-flash"

    @property
    def output_tokens(self) -> int:
        return self.completion_tokens

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass(frozen=True, slots=True)
class LLMGenerationResult:
    """Structured generation result unpackable as `(payload, prompt_tokens, output_tokens)`."""

    payload: dict[str, Any]
    prompt_tokens: int
    output_tokens: int
    thinking_tokens: int = 0
    model_id: str = "gemini-3.8-flash"
    raw_tool_results: tuple[LLMToolCallResultDTO, ...] = ()
    repair_attempts: int = 0
    error_category: AIErrorCategory | None = None
    latency_metrics: dict[str, Any] = field(default_factory=dict)
    retries: int = 0
    resolved_model: str | None = None

    @property
    def value(self) -> dict[str, Any]:
        return self.payload

    @property
    def completion_tokens(self) -> int:
        return self.output_tokens

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.output_tokens

    @property
    def queue_wait_ms(self) -> float:
        val = self.latency_metrics.get("queue_wait_ms", 0.0)
        return float(val) if isinstance(val, (int, float)) else 0.0

    @property
    def connect_ms(self) -> float | None:
        val = self.latency_metrics.get("connect_ms")
        return float(val) if isinstance(val, (int, float)) else None

    @property
    def connect_source(self) -> str:
        return str(self.latency_metrics.get("connect_source") or "unavailable")

    @property
    def provider_ttft_ms(self) -> float | None:
        val = self.latency_metrics.get("provider_ttft_ms")
        if val is None:
            val = self.latency_metrics.get("ttft_ms")
        return float(val) if isinstance(val, (int, float)) else None

    @property
    def ttft_ms(self) -> float | None:
        return self.provider_ttft_ms

    @property
    def ttft_source(self) -> str:
        return str(self.latency_metrics.get("ttft_source") or "unavailable_non_streaming")

    @property
    def request_elapsed_ms(self) -> float:
        val = self.latency_metrics.get("request_elapsed_ms", 0.0)
        return float(val) if isinstance(val, (int, float)) else 0.0

    @property
    def parse_ms(self) -> float:
        val = self.latency_metrics.get("parse_ms", 0.0)
        return float(val) if isinstance(val, (int, float)) else 0.0

    @property
    def generation_ms(self) -> float:
        val = self.latency_metrics.get("generation_ms", 0.0)
        return float(val) if isinstance(val, (int, float)) else 0.0

    @property
    def total_elapsed_ms(self) -> float:
        val = self.latency_metrics.get("total_elapsed_ms", 0.0)
        return float(val) if isinstance(val, (int, float)) else 0.0

    def __iter__(self) -> Iterator[Any]:
        yield self.payload
        yield self.prompt_tokens
        yield self.output_tokens

    def __len__(self) -> int:
        return 3

    def __getitem__(self, index: int) -> Any:
        return (self.payload, self.prompt_tokens, self.output_tokens)[index]


def extract_upstream_model_from_response(
    resp: Any,
    default_model: str = "gemini-3.8-flash",
) -> tuple[str | None, str]:
    """Resolve actual upstream model from CofHub HTTP response headers or metadata.

    Returns tuple of (verified_upstream_model, effective_model).
    If CofHub exposes headers like x-upstream-model or x-mapped-model, returns
    (header_value, header_value).
    If not verified, returns (None, default_model).
    """
    if resp is None:
        return None, default_model

    sdk_http = getattr(resp, "sdk_http_response", None)
    if sdk_http is not None:
        headers = getattr(sdk_http, "headers", None)
        if isinstance(headers, dict):
            for k in (
                "x-upstream-model",
                "x-mapped-model",
                "X-Upstream-Model",
                "X-Mapped-Model",
            ):
                val = headers.get(k)
                if val and str(val).strip():
                    cleaned = str(val).strip()
                    return cleaned, cleaned

    mv = getattr(resp, "model_version", None)
    if mv and str(mv).strip():
        cleaned_mv = str(mv).strip()
        return cleaned_mv, cleaned_mv

    return None, default_model


class LLMProviderPort(Protocol):
    """Provider-agnostic Output Port for LLM Structured JSON & Streaming generation (ADR-006)."""

    @property
    def supports_native_structured_output(self) -> bool:
        """Whether this provider natively enforces JSON Schema at generation time."""
        return True

    @property
    def supports_structured_streaming(self) -> bool:
        """Whether this provider supports structured JSON streaming via stream_structured."""
        return False

    async def generate_structured(
        self,
        *,
        system_prompt: str = "",
        user_prompt: str = "",
        response_schema: dict[str, Any] | type[Any] | None = None,
        tools: Sequence[LLMToolDeclarationDTO | dict[str, Any]] | None = None,
        tool_executor: LLMToolExecutor | None = None,
        max_tool_calls: int = 2,
        thinking_level: str | None = None,
        timeout_seconds: float | None = None,
        tool_call_timeout_seconds: float | None = None,
    ) -> tuple[dict[str, Any], int, int] | LLMGenerationResult:
        """Return structured JSON result with prompt, output (candidate + thinking), and model metadata."""
        ...

    def stream_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: dict[str, Any] | type[Any] | None = None,
        thinking_level: str | None = None,
        timeout_seconds: float | None = None,
    ) -> AsyncIterator[str]:
        """Yield incremental text/JSON chunks for 2-Stage SSE Streaming (ADR-005)."""
        ...

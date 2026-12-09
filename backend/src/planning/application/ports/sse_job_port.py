import asyncio
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from src.planning.domain.exceptions.planning_exceptions import (
    IdempotencyInProgressError,
    PlanningDomainError,
)
from src.shared_kernel.domain.exceptions import DomainError

# Keep the transport alive beyond the multi-wave pipeline ceiling (300s),
# leaving enough buffer to persist and deliver the terminal completed/failed event.
DEFAULT_SSE_STREAM_TIMEOUT_SECONDS = 330.0

DEFAULT_SSE_TIMEOUT_MESSAGE = "Quá thời gian xử lý AI. Vui lòng thử lại."
DEFAULT_SSE_FALLBACK_MESSAGE = "Đã xảy ra lỗi trong quá trình xử lý AI. Vui lòng thử lại."

_INTERNAL_SSE_LEAK_RE = re.compile(
    r"(\b(?:UC|FR|BR|BUSR|OS|ADR)-\d+\b"
    r"|\bTier\s*[123]\b"
    r"|\b(?:REVIEW_PENDING|UNDETERMINED|FIT_CAPACITY|PEDAGOGY_ADVISORY|PROPOSAL_VALIDATION_FAILED|AI_SCHEMA_VALIDATION_ERROR|MILESTONE_OUTCOMES_NOT_COVERED|DEADLINE_CAPACITY_EXCEEDED|NO_AVAILABILITY_CONFIGURED)\b"
    r"|\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,}\b"
    r"|\b(?:Pedagogical Judge|Fail-Open|Domino Shift|Soft Overflow|OfficialSchedule|checkpoint|tất định)\b)",
    re.IGNORECASE,
)

_SSE_CODE_FRIENDLY_MESSAGES: dict[str, str] = {
    "AI_GATEWAY_TIMEOUT": DEFAULT_SSE_TIMEOUT_MESSAGE,
    "AI_SCHEMA_VALIDATION_ERROR": (
        "Hệ thống chưa thể sắp xếp lịch học phù hợp với các ràng buộc hiện tại. "
        "Vui lòng điều chỉnh quỹ thời gian rảnh hoặc thử tạo lại."
    ),
    "PROPOSAL_VALIDATION_FAILED": (
        "Đề xuất lịch học chưa đáp ứng đủ ràng buộc về thời gian rảnh hoặc thứ tự bài học. "
        "Vui lòng thử lại hoặc điều chỉnh mục tiêu."
    ),
    "SCOPE_APPROVAL_REQUIRED": ("Phạm vi lộ trình cần được bạn xác nhận lại trước khi tiếp tục."),
    "PLAN_INFEASIBLE": (
        "Không đủ thời gian rảnh trước ngày mục tiêu để hoàn thành khối lượng học dự kiến. "
        "Vui lòng mở rộng lịch rảnh, lùi ngày mục tiêu hoặc thu gọn phạm vi."
    ),
}

ALLOWED_SSE_ERROR_CATEGORIES: frozenset[str] = frozenset(
    {
        "LOCAL_QUEUE_TIMEOUT",
        "PREFETCH_BUDGET_EXHAUSTED",
        "UPSTREAM_REQUEST_TIMEOUT",
        "PIPELINE_BUDGET_EXHAUSTED",
        "SCHEMA_ERROR",
        "SCHEMA_MISMATCH",
        "VALIDATION_ERROR",
        "VALIDATION_GATE",
        "GATEWAY_TIMEOUT",
        "GATEWAY_ERROR",
        "MODEL_TIMEOUT",
        "TIMEOUT",
        "QUOTA",
    }
)

ALLOWED_SSE_RECOMMENDED_ACTIONS: frozenset[str] = frozenset(
    {
        "RETRY_WITH_NEW_IDEMPOTENCY_KEY",
        "RETRY",
        "REDUCE_SCOPE",
    }
)


def _extract_sanitized_error_details(exc: BaseException) -> dict[str, Any]:
    """Extract allowlisted, sanitized diagnostic metadata from an exception for SSE `failed` payloads."""
    details: dict[str, Any] = {}

    raw_category = getattr(exc, "error_category", None)
    if isinstance(raw_category, str):
        token = raw_category.strip().upper()
        if token in ALLOWED_SSE_ERROR_CATEGORIES:
            details["error_category"] = token

    for int_field in (
        "completed_milestones",
        "total_milestones",
        "failed_milestone_sequence",
        "prefetch_elapsed_ms",
    ):
        val = getattr(exc, int_field, None)
        if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
            details[int_field] = val

    resumable_val = getattr(exc, "resumable", None)
    if isinstance(resumable_val, bool):
        details["resumable"] = resumable_val

    raw_action = getattr(exc, "recommended_action", None)
    if isinstance(raw_action, str):
        action_token = raw_action.strip().upper()
        if action_token in ALLOWED_SSE_RECOMMENDED_ACTIONS:
            details["recommended_action"] = action_token

    timeout_granted = getattr(exc, "llm_timeout_granted_s", None)
    if (
        isinstance(timeout_granted, (int, float))
        and not isinstance(timeout_granted, bool)
        and timeout_granted >= 0
    ):
        details["llm_timeout_granted_s"] = round(float(timeout_granted), 3)

    return details


def _sanitize_sse_error_message(
    code: str,
    raw_message: str,
    default_message: str,
) -> str:
    """Ensure SSE user-facing error messages never leak raw rule codes or internal jargon."""
    cleaned = raw_message.strip()
    if not cleaned:
        return _SSE_CODE_FRIENDLY_MESSAGES.get(code, default_message)
    if _INTERNAL_SSE_LEAK_RE.search(cleaned):
        return _SSE_CODE_FRIENDLY_MESSAGES.get(code, default_message)
    return cleaned


def sanitize_sse_error_details(
    exc: BaseException,
    *,
    default_code: str = "AI_GENERATION_FAILED",
    default_message: str = DEFAULT_SSE_FALLBACK_MESSAGE,
) -> tuple[str, str, dict[str, Any]]:
    """Return stable, sanitized `(error_code, error_message, details)` for SSE `failed` payloads."""
    details = _extract_sanitized_error_details(exc)
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return ("AI_GATEWAY_TIMEOUT", DEFAULT_SSE_TIMEOUT_MESSAGE, details)
    if isinstance(exc, DomainError):
        code = str(getattr(exc, "code", "") or default_code).strip() or default_code
        raw_message = str(getattr(exc, "message", "") or "")
        message = _sanitize_sse_error_message(code, raw_message, default_message)
        return (code, message, details)
    return (default_code, default_message, details)


class SseJobNotFoundError(PlanningDomainError):
    """Raised when an SSE job does not exist or does not belong to the requesting user (IDOR 404)."""

    def __init__(self, message: str = "Không tìm thấy tiến trình sinh lộ trình AI.") -> None:
        super().__init__(message=message, code="SSE_JOB_NOT_FOUND")


@dataclass(frozen=True, slots=True)
class IdempotencySlotClaim:
    """Result of an atomic idempotency slot claim (`SET NX EX` or in-memory lock)."""

    acquired: bool
    token: str | None = None
    existing_job: "SseJobRecord | None" = None
    in_progress: bool = False


@dataclass(frozen=True, slots=True)
class SseEventRecord:
    """Single Server-Sent Event item with monotonic integer ID for Last-Event-ID replay (ADR-005)."""

    id: int
    event: str  # "stage" | "chunk" | "validation_retry" | "completed" | "failed"
    data: dict[str, Any] = field(default_factory=dict)

    def format_sse(self) -> str:
        """Render standard SSE wire format (`id:`, `event:`, `data:`)."""
        import json

        payload_str = json.dumps(self.data, ensure_ascii=False)
        return f"id: {self.id}\nevent: {self.event}\ndata: {payload_str}\n\n"


@dataclass(slots=True)
class SseJobRecord:
    """Metadata and event history of a 2-Stage SSE AI generation job."""

    job_id: UUID
    user_id: UUID
    roadmap_id: UUID
    reservation_id: UUID
    job_type: str  # "MILESTONE_GEN" | "SCHEDULE_PROPOSAL_GEN"
    status: str  # "RESERVED" | "STREAMING" | "COMPLETED" | "FAILED"
    created_at: datetime
    updated_at: datetime
    events: list[SseEventRecord] = field(default_factory=list)


class SseJobPort(Protocol):
    """Application port for 2-Stage SSE Job Store & Event Streamer (ADR-005)."""

    async def get_by_idempotency_key(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
    ) -> SseJobRecord | None: ...

    async def claim_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        pending_ttl_seconds: int = 30,
    ) -> IdempotencySlotClaim: ...

    async def finalize_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        token: str,
        job_id: UUID,
        ttl_seconds: int = 86400,
    ) -> bool: ...

    async def release_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        token: str,
    ) -> bool: ...

    async def create_job(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        roadmap_id: UUID,
        reservation_id: UUID,
        job_type: str,
        operation: str,
        idempotency_key: str | None = None,
        ttl_seconds: int = 86400,
        register_idempotency: bool = True,
    ) -> SseJobRecord: ...

    async def get_job_for_user(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
    ) -> SseJobRecord: ...

    async def append_event(
        self,
        *,
        job_id: UUID,
        event: str,
        data: dict[str, Any],
        status: str | None = None,
    ) -> SseEventRecord: ...

    def stream_events(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        last_event_id: int | None = None,
        timeout_seconds: float = DEFAULT_SSE_STREAM_TIMEOUT_SECONDS,
    ) -> AsyncIterator[SseEventRecord]: ...


async def claim_idempotency_slot_with_wait(
    sse_store: SseJobPort,
    *,
    user_id: UUID,
    operation: str,
    idempotency_key: str,
    max_wait_seconds: float = 2.0,
    pending_ttl_seconds: int = 30,
) -> tuple[IdempotencySlotClaim, SseJobRecord | None]:
    """Claim an idempotency slot or wait briefly for an in-flight winner to commit."""
    cleaned_key = idempotency_key.strip()
    claim = await sse_store.claim_idempotency_slot(
        user_id=user_id,
        operation=operation,
        idempotency_key=cleaned_key,
        pending_ttl_seconds=pending_ttl_seconds,
    )
    if claim.acquired:
        return (claim, None)
    if claim.existing_job is not None:
        existing = await sse_store.get_job_for_user(
            job_id=claim.existing_job.job_id,
            user_id=user_id,
        )
        return (claim, existing)

    deadline = asyncio.get_running_loop().time() + max(0.05, float(max_wait_seconds))
    delay = 0.02
    while claim.in_progress:
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            raise IdempotencyInProgressError()
        await asyncio.sleep(min(delay, remaining))
        delay = min(0.2, delay * 2.0)
        claim = await sse_store.claim_idempotency_slot(
            user_id=user_id,
            operation=operation,
            idempotency_key=cleaned_key,
            pending_ttl_seconds=pending_ttl_seconds,
        )
        if claim.acquired:
            return (claim, None)
        if claim.existing_job is not None:
            existing = await sse_store.get_job_for_user(
                job_id=claim.existing_job.job_id,
                user_id=user_id,
            )
            return (claim, existing)

    raise IdempotencyInProgressError()

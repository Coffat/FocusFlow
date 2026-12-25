import asyncio
import inspect
import json
import logging
import random
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from src.shared_kernel.application.llm_port import (
    AIErrorCategory,
    LLMGenerationResult,
    LLMProviderPort,
    LLMToolDeclarationDTO,
    LLMToolExecutor,
    SchemaMismatchError,
    classify_ai_error,
    format_concise_schema_errors,
    is_gateway_pool_unavailable,
    resolve_observable_error_category,
)
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.base import generate_uuid7
from src.shared_kernel.domain.model_pricing import ModelPricingOverride

from .models import (
    PromptTemplate,
    WorkflowRun,
    WorkflowStatus,
    WorkflowStepExecution,
    WorkflowStepStatus,
    WorkflowType,
)
from .output_engine import OutputEngine
from .prompt_registry import build_prompt_audit_metadata
from .workflow_port import WorkflowRepositoryPort

logger = logging.getLogger(__name__)

T = TypeVar("T")


class AIQuotaPort(Protocol):
    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "ROADMAP_GENERATION",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID: ...

    async def commit_reservation(
        self,
        reservation_id: UUID,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "",
    ) -> None: ...

    async def release_reservation(
        self,
        reservation_id: UUID,
        reason: str = "RELEASED",
    ) -> None: ...

    async def record_attempt_usage(
        self,
        *,
        user_id: UUID,
        action_type: str,
        requested_model: str = "gemini-3.8-flash",
        resolved_model: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        thinking_tokens: int = 0,
        latency_ms: int = 0,
        status: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = "SUCCESS",
        usage_completeness: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = "COMPLETE",
        usage_source: Literal[
            "GATEWAY_TELEMETRY", "CACHE", "ESTIMATED", "UNKNOWN"
        ] = "GATEWAY_TELEMETRY",
        error_code: str | None = None,
        error_message: str | None = None,
        attempt_no: int = 1,
        idempotency_key: str | None = None,
        reservation_id: UUID | None = None,
        pricing_override: ModelPricingOverride | None = None,
    ) -> Any: ...


class _NoOpQuotaAdapter:
    """Internal no-op quota adapter when `manage_quota=False` for sub-steps."""

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "INTERNAL_STEP",
        cost: int = 0,
        ttl_seconds: int = 120,
    ) -> UUID:
        del user_id, operation_type, cost, ttl_seconds
        return generate_uuid7()

    async def commit_reservation(
        self,
        reservation_id: UUID,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "",
    ) -> None:
        del reservation_id, prompt_tokens, completion_tokens, model_name

    async def release_reservation(
        self,
        reservation_id: UUID,
        reason: str = "RELEASED",
    ) -> None:
        del reservation_id, reason

    async def record_attempt_usage(
        self,
        *,
        user_id: UUID,
        action_type: str,
        requested_model: str = "gemini-3.8-flash",
        resolved_model: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        thinking_tokens: int = 0,
        latency_ms: int = 0,
        status: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = "SUCCESS",
        usage_completeness: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = "COMPLETE",
        usage_source: Literal[
            "GATEWAY_TELEMETRY", "CACHE", "ESTIMATED", "UNKNOWN"
        ] = "GATEWAY_TELEMETRY",
        error_code: str | None = None,
        error_message: str | None = None,
        attempt_no: int = 1,
        idempotency_key: str | None = None,
        reservation_id: UUID | None = None,
        pricing_override: ModelPricingOverride | None = None,
    ) -> Any:
        del user_id, action_type, requested_model, resolved_model, prompt_tokens, completion_tokens
        del thinking_tokens, latency_ms, status, usage_completeness, usage_source, pricing_override
        del error_code, error_message, attempt_no, idempotency_key, reservation_id
        return None


@dataclass(frozen=True, slots=True)
class AIExecutionResult:
    value: Any
    prompt_tokens: int
    completion_tokens: int
    attempts: int
    reservation_id: UUID
    thinking_tokens: int = 0
    model_id: str = ""
    repair_attempts: int = 0
    error_category: AIErrorCategory | None = None

    @property
    def output_tokens(self) -> int:
        return self.completion_tokens


RetryPredicate = Callable[[Exception], bool]
SleepFn = Callable[[float], Awaitable[None]]

_NON_RETRYABLE_STATUS_CODES = frozenset({400, 401, 403, 404, 422})
_RETRYABLE_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})
_NON_RETRYABLE_MARKERS = (
    "400",
    "bad request",
    "401",
    "unauthorized",
    "invalid api key",
    "403",
    "forbidden",
    "404",
    "not_found",
    "422",
    "permission_denied",
    "permission denied",
)


def _is_http_500_stream_error(exc: Exception) -> bool:
    status_code = getattr(exc, "status_code", None)
    if status_code is None and isinstance(getattr(exc, "code", None), int):
        status_code = getattr(exc, "code", None)
    text = str(exc)
    text_lower = text.lower()
    return (
        status_code == 500
        or "500" in text
        or "stream interrupted" in text_lower
        or "INTERNAL" in text
    )


def default_ai_retry_predicate(exc: Exception) -> bool:
    """Retry only transient TIMEOUT and transient GATEWAY_ERROR (never circuit-open/SCHEMA_MISMATCH/QUOTA/VALIDATION_GATE/4xx)."""
    if (
        getattr(exc, "code", None) == "AI_SERVICE_UNAVAILABLE"
        or type(exc).__name__ == "AIServiceUnavailableError"
        or is_gateway_pool_unavailable(exc)
    ):
        return False

    if isinstance(
        exc,
        (
            PermissionError,
            TypeError,
            KeyError,
            AttributeError,
            NotImplementedError,
        ),
    ):
        return False

    module_name = type(exc).__module__.lower()
    exc_type_name = type(exc).__name__.lower()
    if any(
        db_marker in module_name or db_marker in exc_type_name
        for db_marker in ("sqlalchemy", "asyncpg", "psycopg", "integrityerror", "operationalerror")
    ):
        return False

    category = classify_ai_error(exc)
    if category not in (AIErrorCategory.TIMEOUT, AIErrorCategory.GATEWAY_ERROR):
        return False

    if category is AIErrorCategory.TIMEOUT:
        return True

    status_code = getattr(exc, "status_code", None)
    if status_code is None and isinstance(getattr(exc, "code", None), int):
        status_code = getattr(exc, "code", None)
    if isinstance(status_code, int):
        if status_code in _NON_RETRYABLE_STATUS_CODES:
            return False
        if status_code in _RETRYABLE_STATUS_CODES:
            return True

    text = str(exc).lower()
    if any(marker in text for marker in _NON_RETRYABLE_MARKERS):
        return False

    return True


def _parse_streamed_json_text(raw: str) -> Any:
    clean = (raw or "").strip()
    if clean.startswith("```json"):
        clean = clean[7:]
    elif clean.startswith("```"):
        clean = clean[3:]
    if clean.endswith("```"):
        clean = clean[:-3]
    clean = clean.strip()
    if not clean:
        raise ValueError("Empty JSON response from streaming model")
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        obj_match = re.search(r"(\{.*\})", clean, re.DOTALL)
        if obj_match:
            return json.loads(obj_match.group(1))
        arr_match = re.search(r"(\[.*\])", clean, re.DOTALL)
        if arr_match:
            return json.loads(arr_match.group(1))
        raise


def _normalize_streamed_payload(
    parsed: Any,
    response_schema: type[Any] | dict[str, Any] | None,
) -> Any:
    if isinstance(parsed, list):
        if isinstance(response_schema, type) and issubclass(response_schema, BaseModel):
            fields = getattr(response_schema, "model_fields", {})
            if "milestones" in fields:
                parsed = {
                    "milestones": parsed,
                    "scope_summary": "Lộ trình cột mốc thích ứng theo mục tiêu.",
                    "deferred_scope": [],
                }
            elif "tasks" in fields:
                parsed = {"tasks": parsed, "dependencies": []}
            elif "questions" in fields:
                parsed = {"questions": parsed}
        elif isinstance(response_schema, dict):
            props = response_schema.get("properties", {})
            if "milestones" in props:
                parsed = {
                    "milestones": parsed,
                    "scope_summary": "Lộ trình cột mốc thích ứng theo mục tiêu.",
                    "deferred_scope": [],
                }
            elif "tasks" in props:
                parsed = {"tasks": parsed, "dependencies": []}
            elif "questions" in props:
                parsed = {"questions": parsed}
    if isinstance(parsed, dict):
        copied = dict(parsed)
        if isinstance(response_schema, dict):
            props = response_schema.get("properties", {})
            if "milestones" in props:
                copied.setdefault(
                    "scope_summary",
                    str(copied.get("summary") or "Lộ trình cột mốc thích ứng theo mục tiêu."),
                )
                copied.setdefault("deferred_scope", [])
        elif isinstance(response_schema, type) and issubclass(response_schema, BaseModel):
            fields = getattr(response_schema, "model_fields", {})
            if "milestones" in fields:
                copied.setdefault(
                    "scope_summary",
                    str(copied.get("summary") or "Lộ trình cột mốc thích ứng theo mục tiêu."),
                )
                copied.setdefault("deferred_scope", [])
            validated = response_schema.model_validate(copied)
            return validated.model_dump(mode="json")
        return copied
    return parsed


def _extract_raw_gen(
    raw_gen: Any,
    default_model_name: str,
    provider: LLMProviderPort,
) -> tuple[Any, int, int, int, str, int]:
    if isinstance(raw_gen, LLMGenerationResult):
        p_tok = int(raw_gen.prompt_tokens or 0)
        t_tok = int(raw_gen.thinking_tokens or 0)
        c_tok = max(int(raw_gen.output_tokens or 0), t_tok)
        return (
            raw_gen.payload,
            p_tok,
            c_tok,
            t_tok,
            raw_gen.model_id or default_model_name,
            int(raw_gen.repair_attempts or 0),
        )
    payload, p_tok, c_tok = raw_gen
    t_tok = int(getattr(raw_gen, "thinking_tokens", 0) or 0)
    resolved_model = str(
        getattr(provider, "last_model_used", None)
        or getattr(provider, "model_used", None)
        or default_model_name
    )
    return (
        payload,
        int(p_tok or 0),
        max(int(c_tok or 0), t_tok),
        t_tok,
        resolved_model,
        0,
    )


class HedgeBudget:
    """Duplicate calls one job may still send, so a slow gateway is not hit with double traffic."""

    def __init__(self, max_hedges: int) -> None:
        self._remaining = max(0, int(max_hedges))

    def try_acquire(self) -> bool:
        if self._remaining <= 0:
            return False
        self._remaining -= 1
        return True


class AIExecutionManager:
    """Single quota-safe execution path for structured FocusFlow AI calls."""

    def __init__(
        self,
        *,
        provider: LLMProviderPort,
        quota: AIQuotaPort | None = None,
        timeout_seconds: float = 60.0,
        tool_call_timeout_seconds: float | None = None,
        max_retries: int = 2,
        sleep: SleepFn = asyncio.sleep,
        retry_predicate: RetryPredicate | None = None,
        workflow_repo: WorkflowRepositoryPort | None = None,
        manage_quota: bool = True,
        min_retry_remaining_seconds: float | None = None,
        hedge_after_seconds: float | None = None,
        hedge_budget: HedgeBudget | None = None,
    ) -> None:
        self._provider = provider
        self._quota: AIQuotaPort = quota if quota is not None else _NoOpQuotaAdapter()
        self._timeout_seconds = timeout_seconds
        self._tool_call_timeout_seconds = tool_call_timeout_seconds
        self._max_retries = max_retries
        self._sleep = sleep
        self._retry_predicate = retry_predicate or default_ai_retry_predicate
        self._workflow_repo = workflow_repo
        self._manage_quota = manage_quota and (quota is not None)
        self._min_retry_remaining_seconds = min_retry_remaining_seconds
        self._hedge_after_seconds = hedge_after_seconds
        self._hedge_budget = hedge_budget

    def _resolve_timeout_retry_floor(self) -> float:
        if self._min_retry_remaining_seconds is not None:
            return max(0.0, float(self._min_retry_remaining_seconds))
        configured = float(getattr(get_settings(), "ai_min_retry_remaining_seconds", 12.0))
        return min(max(0.0, configured), max(0.0, float(self._timeout_seconds)) * 0.25)

    async def _generate_hedged(
        self,
        call_kwargs: dict[str, Any],
        *,
        timeout_seconds: float,
        on_duplicate: Callable[[int, bool], Awaitable[None]],
    ) -> Any:
        """Call the provider; if it stalls, race one duplicate and return the first answer.

        ``on_duplicate(latency_ms, answered)`` reports the extra call so usage logs stay honest.
        """
        loop = asyncio.get_running_loop()
        started = loop.time()
        deadline = started + timeout_seconds
        hedge_after = float(self._hedge_after_seconds or 0.0)
        can_hedge = (
            hedge_after > 0
            and self._hedge_budget is not None
            and not call_kwargs.get("tools")
            and timeout_seconds - hedge_after >= self._resolve_timeout_retry_floor()
        )
        if not can_hedge:
            return await asyncio.wait_for(
                self._provider.generate_structured(**call_kwargs), timeout=timeout_seconds
            )

        calls: set[asyncio.Task[Any]] = {
            asyncio.ensure_future(self._provider.generate_structured(**call_kwargs))
        }
        hedge_started: float | None = None
        answered = False
        try:
            pending = calls
            done, pending = await asyncio.wait(pending, timeout=hedge_after)
            if not done and self._hedge_budget is not None and self._hedge_budget.try_acquire():
                hedge_started = loop.time()
                logger.info(
                    "ai_execution_hedge_dispatched",
                    extra={"hedge_after_s": round(hedge_started - started, 3)},
                )
                duplicate = asyncio.ensure_future(
                    self._provider.generate_structured(
                        **{**call_kwargs, "timeout_seconds": deadline - hedge_started}
                    )
                )
                calls = {*calls, duplicate}
                pending = {*pending, duplicate}
            first_error: BaseException | None = None
            while True:
                for call in done:
                    error = call.exception()
                    if error is None:
                        answered = True
                        return call.result()
                    first_error = first_error or error
                if not pending:
                    assert first_error is not None
                    raise first_error
                done, pending = await asyncio.wait(
                    pending,
                    timeout=max(0.0, deadline - loop.time()),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if not done:
                    raise TimeoutError("AI execution exceeded the total timeout budget")
        finally:
            for call in calls:
                call.cancel()
            await asyncio.gather(*calls, return_exceptions=True)
            if hedge_started is not None:
                await on_duplicate(
                    max(1, int(round((loop.time() - hedge_started) * 1000))), answered
                )

    async def _safe_record_usage(
        self,
        *,
        user_id: UUID,
        action_type: str,
        requested_model: str,
        resolved_model: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        thinking_tokens: int = 0,
        latency_ms: int = 0,
        status: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = "SUCCESS",
        usage_completeness: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = "COMPLETE",
        usage_source: Literal[
            "GATEWAY_TELEMETRY", "CACHE", "ESTIMATED", "UNKNOWN"
        ] = "GATEWAY_TELEMETRY",
        error_code: str | None = None,
        error_message: str | None = None,
        attempt_no: int = 1,
        idempotency_key: str | None = None,
        reservation_id: UUID | None = None,
    ) -> None:
        recorder = getattr(self._quota, "record_attempt_usage", None)
        if recorder is not None and callable(recorder):
            try:
                pricing = getattr(self._provider, "pricing_override", None)
                pricing_kwargs = (
                    {"pricing_override": pricing}
                    if isinstance(pricing, ModelPricingOverride)
                    else {}
                )
                await recorder(
                    **pricing_kwargs,
                    user_id=user_id,
                    action_type=action_type,
                    requested_model=requested_model,
                    resolved_model=resolved_model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    thinking_tokens=thinking_tokens,
                    latency_ms=latency_ms,
                    status=status,
                    usage_completeness=usage_completeness,
                    usage_source=usage_source,
                    error_code=error_code,
                    error_message=error_message,
                    attempt_no=attempt_no,
                    idempotency_key=idempotency_key,
                    reservation_id=reservation_id,
                )
            except Exception as rec_exc:
                logger.warning(
                    "ai_execution_record_usage_failed: %s",
                    rec_exc,
                    extra={"idempotency_key": idempotency_key},
                )

    async def execute(
        self,
        *,
        user_id: UUID,
        operation_type: str,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T] | dict[str, Any] | None,
        model_name: str = "gemini-3.8-flash",
        tools: Sequence[LLMToolDeclarationDTO | dict[str, Any]] | None = None,
        tool_executor: LLMToolExecutor | None = None,
        max_tool_calls: int = 2,
        thinking_level: str | None = None,
        tool_call_timeout_seconds: float | None = None,
        existing_reservation_id: UUID | None = None,
        commit_on_success: bool = True,
        release_on_failure: bool = True,
        manage_quota: bool | None = None,
        workflow_type: WorkflowType | None = None,
        step_name: str | None = None,
        step_order: int = 1,
        goal_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        context_snapshot: dict[str, Any] | None = None,
        prompt_template: PromptTemplate | None = None,
        idempotency_key: str | None = None,
    ) -> AIExecutionResult:
        resolved_thinking_level = (thinking_level or "").strip()
        if not resolved_thinking_level and prompt_template is not None:
            resolved_thinking_level = (prompt_template.thinking_level or "").strip()
        if not resolved_thinking_level:
            raise ValueError(
                "AI_MODEL_SELECTION_ERROR: thinking_level must be explicitly specified per stage"
            )

        effective_manage_quota = self._manage_quota if manage_quota is None else manage_quota
        effective_commit = commit_on_success and effective_manage_quota
        effective_release = release_on_failure and effective_manage_quota

        if existing_reservation_id is not None:
            reservation_id = existing_reservation_id
        elif effective_manage_quota:
            reservation_id = await self._quota.reserve_quota(
                user_id,
                operation_type=operation_type,
                ttl_seconds=max(120, int(self._timeout_seconds) + 30),
            )
        else:
            reservation_id = generate_uuid7()

        prompt_audit = (
            build_prompt_audit_metadata(prompt_template) if prompt_template is not None else {}
        )
        merged_snapshot = {**dict(context_snapshot or {}), **prompt_audit}

        started_at = datetime.now(UTC)
        run: WorkflowRun | None = None
        if self._workflow_repo is not None and workflow_type is not None:
            run = WorkflowRun(
                id=generate_uuid7(),
                user_id=user_id,
                goal_id=goal_id,
                roadmap_id=roadmap_id,
                workflow_type=workflow_type,
                current_step=step_name or operation_type,
                status=WorkflowStatus.RUNNING,
                context_snapshot=merged_snapshot,
                started_at=started_at,
            )

        reservation_finalized = False

        async def _commit_once(
            *,
            p_tokens: int,
            c_tokens: int,
            t_tokens: int,
            actual_model: str,
        ) -> None:
            nonlocal reservation_finalized
            if reservation_finalized or not effective_commit:
                return
            reservation_finalized = True
            billable_completion_tokens = max(int(c_tokens or 0), int(t_tokens or 0))
            await self._quota.commit_reservation(
                reservation_id,
                prompt_tokens=p_tokens,
                completion_tokens=billable_completion_tokens,
                model_name=actual_model,
            )

        async def _release_once(reason: str) -> None:
            nonlocal reservation_finalized
            if reservation_finalized or not effective_release:
                return
            reservation_finalized = True
            try:
                await self._quota.release_reservation(
                    reservation_id,
                    reason=reason,
                )
            except Exception as rel_exc:
                if getattr(rel_exc, "code", None) == "QUOTA_RESERVATION_NOT_FOUND" or (
                    type(rel_exc).__name__ == "QuotaReservationNotFoundError"
                ):
                    logger.info(
                        "ai_execution_release_not_found",
                        extra={"reservation_id": str(reservation_id)},
                    )
                    return
                raise

        async def _cleanup_on_cancel() -> None:
            await _release_once("CANCELLED")
            if run is not None and self._workflow_repo is not None:
                await self._workflow_repo.add_run(
                    run.fail(now=datetime.now(UTC), error_detail="CANCELLED")
                )

        async def _cleanup_on_failure(
            err: Exception | None,
            attempts_made: int,
            category: AIErrorCategory,
            repairs_made: int,
            p_tokens: int,
            c_tokens: int,
            t_tokens: int,
            total_latency_ms: int,
        ) -> None:
            err_name = type(err).__name__ if err else "AI_EXECUTION_FAILED"
            observable_category = resolve_observable_error_category(err, category)
            key_prefix = idempotency_key or f"{reservation_id}:{step_name or operation_type}"
            fail_attempt = max(step_order, attempts_made)
            fail_key = f"{key_prefix}:{fail_attempt}"
            is_to = category is AIErrorCategory.TIMEOUT or isinstance(err, TimeoutError)
            status_val: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = (
                "TIMEOUT"
                if is_to
                else (
                    "RATE_LIMITED"
                    if (
                        category is AIErrorCategory.QUOTA
                        or "429" in str(err)
                        or "quota" in str(err).lower()
                    )
                    else "FAILED"
                )
            )
            comp_val: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = (
                "PARTIAL" if (p_tokens > 0 or c_tokens > 0) else "UNKNOWN"
            )
            await self._safe_record_usage(
                user_id=user_id,
                action_type=operation_type,
                requested_model=model_name,
                resolved_model=resolved_model_id,
                prompt_tokens=p_tokens,
                completion_tokens=c_tokens,
                thinking_tokens=t_tokens,
                latency_ms=total_latency_ms,
                status=status_val,
                usage_completeness=comp_val,
                usage_source="GATEWAY_TELEMETRY" if comp_val == "PARTIAL" else "UNKNOWN",
                error_code=err_name,
                error_message=str(err) if err else err_name,
                attempt_no=attempts_made,
                idempotency_key=fail_key,
                reservation_id=reservation_id,
            )
            logger.warning(
                "ai_execution_failed",
                extra={
                    "operation_type": operation_type,
                    "step_name": step_name or operation_type,
                    "reservation_id": str(reservation_id),
                    "error_category": observable_category,
                    "taxonomy_category": category.value,
                    "repair_attempts": repairs_made,
                    "attempts": attempts_made,
                    "error_type": err_name,
                    "prompt_tokens": p_tokens,
                    "output_tokens": c_tokens,
                    "completion_tokens": c_tokens,
                    "thinking_tokens": t_tokens,
                    "latency_ms": total_latency_ms,
                    "timeout_granted_s": round(last_timeout_granted_s, 3),
                    "prompt_bytes": prompt_bytes,
                },
            )
            await _release_once(err_name)
            if run is not None and self._workflow_repo is not None:
                finished_at = datetime.now(UTC)
                await self._workflow_repo.add_run(run.fail(now=finished_at, error_detail=err_name))
                await self._workflow_repo.add_step(
                    WorkflowStepExecution(
                        id=generate_uuid7(),
                        workflow_run_id=run.id,
                        step_name=step_name or operation_type,
                        step_order=max(1, step_order),
                        status=WorkflowStepStatus.FAILED,
                        input_summary={
                            "operation_type": operation_type,
                            "model_name": model_name,
                            "prompt_tokens": p_tokens,
                            **prompt_audit,
                        },
                        output_payload={
                            "error": str(err) if err else err_name,
                            "error_category": category.value,
                            "observable_error_category": observable_category,
                            "repair_attempts": repairs_made,
                            "prompt_tokens": p_tokens,
                            "output_tokens": c_tokens,
                            "completion_tokens": c_tokens,
                            "thinking_tokens": t_tokens,
                            "latency_ms": total_latency_ms,
                        },
                        retry_count=max(0, attempts_made - 1),
                        started_at=started_at,
                        completed_at=finished_at,
                    )
                )

        last_error: Exception | None = None
        last_error_category: AIErrorCategory | None = None
        attempts_done = 0
        repair_attempts_done = 0
        http500_retries_used = 0
        validated_value: Any = None
        prompt_tokens = 0
        completion_tokens = 0
        thinking_tokens = 0
        resolved_model_id = model_name
        succeeded = False
        is_tool_stage = bool(tools and tool_executor is not None and max_tool_calls > 0)
        prompt_bytes = len(system_prompt.encode("utf-8")) + len(user_prompt.encode("utf-8"))
        timeout_retry_floor = self._resolve_timeout_retry_floor()

        effective_tool_call_timeout = (
            tool_call_timeout_seconds
            if tool_call_timeout_seconds is not None
            else self._tool_call_timeout_seconds
        )
        loop = asyncio.get_running_loop()
        exec_start = loop.time()
        last_timeout_granted_s = float(self._timeout_seconds)
        deadline = exec_start + self._timeout_seconds
        try:
            for attempt in range(1, self._max_retries + 2):
                attempts_done = attempt
                attempt_start = loop.time()
                try:
                    remaining_seconds = deadline - loop.time()
                    if remaining_seconds <= 0:
                        raise TimeoutError("AI execution exceeded the total timeout budget")
                    last_timeout_granted_s = remaining_seconds

                    call_kwargs: dict[str, Any] = {
                        "system_prompt": system_prompt,
                        "user_prompt": user_prompt,
                        "response_schema": response_schema,
                        "thinking_level": resolved_thinking_level,
                        "timeout_seconds": remaining_seconds,
                    }
                    if tools is not None:
                        call_kwargs["tools"] = tools
                        call_kwargs["tool_executor"] = tool_executor
                        call_kwargs["max_tool_calls"] = max_tool_calls
                        if effective_tool_call_timeout is not None:
                            call_kwargs["tool_call_timeout_seconds"] = min(
                                float(effective_tool_call_timeout), remaining_seconds
                            )

                    async def _record_duplicate(
                        latency_ms: int, answered: bool, attempt_no: int = attempt
                    ) -> None:
                        # One of the two calls was dropped; its token count is unknown.
                        await self._safe_record_usage(
                            user_id=user_id,
                            action_type=operation_type,
                            requested_model=model_name,
                            latency_ms=latency_ms,
                            status="FAILED" if answered else "TIMEOUT",
                            usage_completeness="UNKNOWN",
                            usage_source="UNKNOWN",
                            error_code="HEDGE_SUPERSEDED" if answered else "HEDGE_UNANSWERED",
                            attempt_no=max(step_order, attempt_no),
                            idempotency_key=(
                                f"{idempotency_key or f'{reservation_id}:{step_name or operation_type}'}"
                                f":{max(step_order, attempt_no)}:hedge"
                            ),
                            reservation_id=reservation_id,
                        )

                    raw_gen = await self._generate_hedged(
                        call_kwargs,
                        timeout_seconds=remaining_seconds,
                        on_duplicate=_record_duplicate,
                    )
                    payload, p_tok, c_tok, t_tok, m_id, adapter_repairs = _extract_raw_gen(
                        raw_gen, model_name, self._provider
                    )
                    prompt_tokens += p_tok
                    completion_tokens += c_tok
                    thinking_tokens += t_tok
                    resolved_model_id = m_id
                    repair_attempts_done = max(repair_attempts_done, adapter_repairs)

                    validated_value = OutputEngine.validate(payload, response_schema)
                    succeeded = True
                    last_error = None
                    last_error_category = None
                    attempt_latency_ms = max(1, int(round((loop.time() - attempt_start) * 1000)))
                    effective_attempt = max(step_order, attempt)
                    key_base = idempotency_key or f"{reservation_id}:{step_name or operation_type}"
                    attempt_key = f"{key_base}:{effective_attempt}"
                    await self._safe_record_usage(
                        user_id=user_id,
                        action_type=operation_type,
                        requested_model=model_name,
                        resolved_model=resolved_model_id,
                        prompt_tokens=p_tok,
                        completion_tokens=c_tok,
                        thinking_tokens=t_tok,
                        latency_ms=attempt_latency_ms,
                        status="SUCCESS",
                        usage_completeness="COMPLETE",
                        usage_source="GATEWAY_TELEMETRY",
                        attempt_no=effective_attempt,
                        idempotency_key=attempt_key,
                        reservation_id=reservation_id,
                    )
                    break
                except Exception as exc:
                    attempt_latency_ms = max(1, int(round((loop.time() - attempt_start) * 1000)))
                    exc_category = classify_ai_error(exc)
                    att_p_tok = 0
                    att_c_tok = 0
                    att_t_tok = 0
                    effective_attempt = max(step_order, attempt)
                    key_base = idempotency_key or f"{reservation_id}:{step_name or operation_type}"
                    if getattr(exc, "already_repaired", False):
                        repair_attempts_done = max(repair_attempts_done, 1)
                    if isinstance(exc, SchemaMismatchError):
                        att_p_tok = int(exc.prompt_tokens or 0)
                        att_t_tok = int(exc.thinking_tokens or 0)
                        att_c_tok = max(int(exc.output_tokens or 0), att_t_tok)
                        prompt_tokens += att_p_tok
                        completion_tokens += att_c_tok
                        thinking_tokens += att_t_tok
                        if exc.model_id:
                            resolved_model_id = exc.model_id

                    already_repaired = (
                        bool(getattr(exc, "already_repaired", False)) or repair_attempts_done >= 1
                    )
                    remaining_seconds = deadline - loop.time()
                    if (
                        exc_category is AIErrorCategory.SCHEMA_MISMATCH
                        and not is_tool_stage
                        and not already_repaired
                        and remaining_seconds > 2.0
                    ):
                        initial_att_key = f"{key_base}:{effective_attempt}"
                        await self._safe_record_usage(
                            user_id=user_id,
                            action_type=operation_type,
                            requested_model=model_name,
                            resolved_model=resolved_model_id,
                            prompt_tokens=att_p_tok,
                            completion_tokens=att_c_tok,
                            thinking_tokens=att_t_tok,
                            latency_ms=attempt_latency_ms,
                            status="FAILED",
                            usage_completeness="PARTIAL"
                            if (att_p_tok > 0 or att_c_tok > 0)
                            else "UNKNOWN",
                            usage_source="GATEWAY_TELEMETRY"
                            if (att_p_tok > 0 or att_c_tok > 0)
                            else "UNKNOWN",
                            error_code=type(exc).__name__,
                            error_message=str(exc),
                            attempt_no=effective_attempt,
                            idempotency_key=initial_att_key,
                            reservation_id=reservation_id,
                        )
                        concise_errors = format_concise_schema_errors(exc)
                        repair_user_prompt = (
                            f"{user_prompt}\n\n[SCHEMA_REPAIR_ERRORS]\n{concise_errors}\n"
                            "Hãy sửa lại JSON cho đúng hoàn toàn schema yêu cầu."
                        )
                        repair_kwargs: dict[str, Any] = {
                            "system_prompt": system_prompt,
                            "user_prompt": repair_user_prompt,
                            "response_schema": response_schema,
                            "thinking_level": resolved_thinking_level,
                            "timeout_seconds": remaining_seconds,
                        }
                        last_timeout_granted_s = remaining_seconds
                        repair_attempts_done = 1
                        r_p_tok = 0
                        r_c_tok = 0
                        r_t_tok = 0
                        repair_start = loop.time()
                        try:
                            repair_raw = await asyncio.wait_for(
                                self._provider.generate_structured(**repair_kwargs),
                                timeout=remaining_seconds,
                            )
                            r_payload, r_p_tok, r_c_tok, r_t_tok, r_m_id, _ = _extract_raw_gen(
                                repair_raw, model_name, self._provider
                            )
                            prompt_tokens += r_p_tok
                            completion_tokens += r_c_tok
                            thinking_tokens += r_t_tok
                            resolved_model_id = r_m_id
                            validated_value = OutputEngine.validate(r_payload, response_schema)
                            succeeded = True
                            last_error = None
                            last_error_category = None
                            repair_latency_ms = max(
                                1, int(round((loop.time() - repair_start) * 1000))
                            )
                            repair_key = f"{key_base}:{effective_attempt}:repair"
                            await self._safe_record_usage(
                                user_id=user_id,
                                action_type=operation_type,
                                requested_model=model_name,
                                resolved_model=resolved_model_id,
                                prompt_tokens=r_p_tok,
                                completion_tokens=r_c_tok,
                                thinking_tokens=r_t_tok,
                                latency_ms=repair_latency_ms,
                                status="SUCCESS",
                                usage_completeness="COMPLETE",
                                usage_source="GATEWAY_TELEMETRY",
                                attempt_no=effective_attempt,
                                idempotency_key=repair_key,
                                reservation_id=reservation_id,
                            )
                            break
                        except Exception as repair_exc:
                            repair_latency_ms = max(
                                1, int(round((loop.time() - repair_start) * 1000))
                            )
                            if isinstance(repair_exc, SchemaMismatchError):
                                r_p_tok = int(repair_exc.prompt_tokens or 0)
                                r_t_tok = int(repair_exc.thinking_tokens or 0)
                                r_c_tok = max(int(repair_exc.output_tokens or 0), r_t_tok)
                                prompt_tokens += r_p_tok
                                completion_tokens += r_c_tok
                                thinking_tokens += r_t_tok
                                if repair_exc.model_id:
                                    resolved_model_id = repair_exc.model_id
                            last_error = repair_exc
                            last_error_category = classify_ai_error(repair_exc)
                            repair_fail_key = f"{key_base}:{effective_attempt}:repair"
                            r_is_to = last_error_category is AIErrorCategory.TIMEOUT or isinstance(
                                repair_exc, TimeoutError
                            )
                            r_status: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = (
                                "TIMEOUT" if r_is_to else "FAILED"
                            )
                            r_comp: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = (
                                "PARTIAL" if (r_p_tok > 0 or r_c_tok > 0) else "UNKNOWN"
                            )
                            await self._safe_record_usage(
                                user_id=user_id,
                                action_type=operation_type,
                                requested_model=model_name,
                                resolved_model=resolved_model_id,
                                prompt_tokens=r_p_tok,
                                completion_tokens=r_c_tok,
                                thinking_tokens=r_t_tok,
                                latency_ms=repair_latency_ms,
                                status=r_status,
                                usage_completeness=r_comp,
                                usage_source="GATEWAY_TELEMETRY"
                                if r_comp == "PARTIAL"
                                else "UNKNOWN",
                                error_code=type(repair_exc).__name__,
                                error_message=str(repair_exc),
                                attempt_no=effective_attempt,
                                idempotency_key=repair_fail_key,
                                reservation_id=reservation_id,
                            )
                            break

                    last_error = exc
                    last_error_category = exc_category
                    attempt_fail_key = f"{key_base}:{effective_attempt}"
                    is_to_att = exc_category is AIErrorCategory.TIMEOUT or isinstance(
                        exc, TimeoutError
                    )
                    status_att: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = (
                        "TIMEOUT"
                        if is_to_att
                        else (
                            "RATE_LIMITED"
                            if (
                                exc_category is AIErrorCategory.QUOTA
                                or "429" in str(exc)
                                or "quota" in str(exc).lower()
                            )
                            else "FAILED"
                        )
                    )
                    comp_att: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = (
                        "PARTIAL" if (att_p_tok > 0 or att_c_tok > 0) else "UNKNOWN"
                    )
                    await self._safe_record_usage(
                        user_id=user_id,
                        action_type=operation_type,
                        requested_model=model_name,
                        resolved_model=resolved_model_id,
                        prompt_tokens=att_p_tok,
                        completion_tokens=att_c_tok,
                        thinking_tokens=att_t_tok,
                        latency_ms=attempt_latency_ms,
                        status=status_att,
                        usage_completeness=comp_att,
                        usage_source="GATEWAY_TELEMETRY" if comp_att == "PARTIAL" else "UNKNOWN",
                        error_code=type(exc).__name__,
                        error_message=str(exc),
                        attempt_no=effective_attempt,
                        idempotency_key=attempt_fail_key,
                        reservation_id=reservation_id,
                    )
                    if attempt > self._max_retries or not self._retry_predicate(exc):
                        break
                    if _is_http_500_stream_error(exc):
                        if http500_retries_used >= 1:
                            break
                        http500_retries_used += 1
                    backoff_cap = min(10.0, float(2**attempt))
                    remaining_seconds = deadline - loop.time()
                    if remaining_seconds <= 0:
                        if not isinstance(last_error, TimeoutError):
                            last_error = TimeoutError(
                                "AI execution exceeded the total timeout budget"
                            )
                        last_error_category = AIErrorCategory.TIMEOUT
                        break
                    if (
                        exc_category is AIErrorCategory.TIMEOUT
                        and remaining_seconds < timeout_retry_floor
                    ):
                        break
                    await self._sleep(min(random.uniform(0.0, backoff_cap), remaining_seconds))
        except asyncio.CancelledError:
            cancel_latency_ms = max(1, int(round((loop.time() - exec_start) * 1000)))
            key_prefix = idempotency_key or f"{reservation_id}:{step_name or operation_type}"
            cancel_key = f"{key_prefix}:cancelled"
            await self._safe_record_usage(
                user_id=user_id,
                action_type=operation_type,
                requested_model=model_name,
                resolved_model=resolved_model_id,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                thinking_tokens=thinking_tokens,
                latency_ms=cancel_latency_ms,
                status="FAILED",
                usage_completeness="PARTIAL"
                if (prompt_tokens > 0 or completion_tokens > 0)
                else "UNKNOWN",
                usage_source="GATEWAY_TELEMETRY"
                if (prompt_tokens > 0 or completion_tokens > 0)
                else "UNKNOWN",
                error_code="CANCELLED",
                error_message="Execution cancelled",
                attempt_no=attempts_done or 1,
                idempotency_key=cancel_key,
                reservation_id=reservation_id,
            )
            try:
                await asyncio.shield(_cleanup_on_cancel())
            except Exception as cleanup_exc:
                logger.warning(
                    "ai_execution_cancel_cleanup_failed for reservation %s: %s",
                    reservation_id,
                    cleanup_exc,
                )
            raise

        total_latency_ms = max(1, int(round((loop.time() - exec_start) * 1000)))
        if not succeeded:
            failure_category = last_error_category or (
                classify_ai_error(last_error) if last_error is not None else AIErrorCategory.OTHER
            )
            try:
                await asyncio.shield(
                    _cleanup_on_failure(
                        last_error,
                        attempts_done,
                        failure_category,
                        repair_attempts_done,
                        prompt_tokens,
                        max(completion_tokens, thinking_tokens),
                        thinking_tokens,
                        total_latency_ms,
                    )
                )
            except Exception as cleanup_exc:
                logger.warning(
                    "ai_execution_failure_cleanup_failed for reservation %s: %s",
                    reservation_id,
                    cleanup_exc,
                )
            if last_error is None:
                raise RuntimeError("AI execution failed without an exception")
            raise last_error

        # Post-LLM persistence effects run strictly outside the LLM retry loop (A1).
        billable_completion_tokens = max(completion_tokens, thinking_tokens)
        await _commit_once(
            p_tokens=prompt_tokens,
            c_tokens=billable_completion_tokens,
            t_tokens=thinking_tokens,
            actual_model=resolved_model_id,
        )
        logger.info(
            "ai_execution_completed",
            extra={
                "operation_type": operation_type,
                "step_name": step_name or operation_type,
                "model_id": resolved_model_id,
                "actual_model_id": resolved_model_id,
                "prompt_tokens": prompt_tokens,
                "output_tokens": billable_completion_tokens,
                "completion_tokens": billable_completion_tokens,
                "thinking_tokens": thinking_tokens,
                "attempts": attempts_done,
                "repair_attempts": repair_attempts_done,
                "reservation_id": str(reservation_id),
                "latency_ms": total_latency_ms,
                "timeout_granted_s": round(last_timeout_granted_s, 3),
                "prompt_bytes": prompt_bytes,
            },
        )
        if run is not None and self._workflow_repo is not None:
            finished_at = datetime.now(UTC)
            await self._workflow_repo.add_run(run.complete(now=finished_at))
            await self._workflow_repo.add_step(
                WorkflowStepExecution(
                    id=generate_uuid7(),
                    workflow_run_id=run.id,
                    step_name=step_name or operation_type,
                    step_order=max(1, step_order),
                    status=WorkflowStepStatus.COMPLETED,
                    input_summary={
                        "operation_type": operation_type,
                        "model_name": resolved_model_id,
                        "prompt_tokens": prompt_tokens,
                        **prompt_audit,
                    },
                    output_payload={
                        "model_id": resolved_model_id,
                        "actual_model_id": resolved_model_id,
                        "prompt_tokens": prompt_tokens,
                        "output_tokens": billable_completion_tokens,
                        "completion_tokens": billable_completion_tokens,
                        "thinking_tokens": thinking_tokens,
                        "attempts": attempts_done,
                        "repair_attempts": repair_attempts_done,
                    },
                    retry_count=max(0, attempts_done - 1),
                    started_at=started_at,
                    completed_at=finished_at,
                )
            )
        return AIExecutionResult(
            value=validated_value,
            prompt_tokens=prompt_tokens,
            completion_tokens=billable_completion_tokens,
            attempts=attempts_done,
            reservation_id=reservation_id,
            thinking_tokens=thinking_tokens,
            model_id=resolved_model_id,
            repair_attempts=repair_attempts_done,
            error_category=None,
        )

    async def execute_stream(
        self,
        *,
        user_id: UUID,
        operation_type: str,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T] | dict[str, Any] | None,
        model_name: str = "gemini-3.8-flash",
        thinking_level: str | None = None,
        on_text_chunk: Callable[[str], Awaitable[None] | None] | None = None,
        on_stream_reset: Callable[[], Awaitable[None] | None] | None = None,
        existing_reservation_id: UUID | None = None,
        commit_on_success: bool = True,
        release_on_failure: bool = True,
        manage_quota: bool | None = None,
        workflow_type: WorkflowType | None = None,
        step_name: str | None = None,
        step_order: int = 1,
        goal_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        context_snapshot: dict[str, Any] | None = None,
        prompt_template: PromptTemplate | None = None,
        idempotency_key: str | None = None,
    ) -> AIExecutionResult:
        """Streaming counterpart of `execute(...)` emitting incremental deltas via `on_text_chunk`."""
        resolved_thinking_level = (thinking_level or "").strip()
        if not resolved_thinking_level and prompt_template is not None:
            resolved_thinking_level = (prompt_template.thinking_level or "").strip()
        if not resolved_thinking_level:
            raise ValueError(
                "AI_MODEL_SELECTION_ERROR: thinking_level must be explicitly specified per stage"
            )

        effective_manage_quota = self._manage_quota if manage_quota is None else manage_quota
        effective_commit = commit_on_success and effective_manage_quota
        effective_release = release_on_failure and effective_manage_quota

        if existing_reservation_id is not None:
            reservation_id = existing_reservation_id
        elif effective_manage_quota:
            reservation_id = await self._quota.reserve_quota(
                user_id,
                operation_type=operation_type,
                ttl_seconds=max(120, int(self._timeout_seconds) + 30),
            )
        else:
            reservation_id = generate_uuid7()

        prompt_audit = (
            build_prompt_audit_metadata(prompt_template) if prompt_template is not None else {}
        )
        merged_snapshot = {**dict(context_snapshot or {}), **prompt_audit}

        started_at = datetime.now(UTC)
        run: WorkflowRun | None = None
        if self._workflow_repo is not None and workflow_type is not None:
            run = WorkflowRun(
                id=generate_uuid7(),
                user_id=user_id,
                goal_id=goal_id,
                roadmap_id=roadmap_id,
                workflow_type=workflow_type,
                current_step=step_name or operation_type,
                status=WorkflowStatus.RUNNING,
                context_snapshot=merged_snapshot,
                started_at=started_at,
            )

        reservation_finalized = False

        async def _commit_once(
            *,
            p_tokens: int,
            c_tokens: int,
            t_tokens: int,
            actual_model: str,
        ) -> None:
            nonlocal reservation_finalized
            if reservation_finalized or not effective_commit:
                return
            reservation_finalized = True
            billable_completion_tokens = max(int(c_tokens or 0), int(t_tokens or 0))
            await self._quota.commit_reservation(
                reservation_id,
                prompt_tokens=p_tokens,
                completion_tokens=billable_completion_tokens,
                model_name=actual_model,
            )

        async def _release_once(reason: str) -> None:
            nonlocal reservation_finalized
            if reservation_finalized or not effective_release:
                return
            reservation_finalized = True
            try:
                await self._quota.release_reservation(
                    reservation_id,
                    reason=reason,
                )
            except Exception as rel_exc:
                if getattr(rel_exc, "code", None) == "QUOTA_RESERVATION_NOT_FOUND" or (
                    type(rel_exc).__name__ == "QuotaReservationNotFoundError"
                ):
                    return
                raise

        async def _cleanup_on_cancel() -> None:
            await _release_once("CANCELLED")
            if run is not None and self._workflow_repo is not None:
                await self._workflow_repo.add_run(
                    run.fail(now=datetime.now(UTC), error_detail="CANCELLED")
                )

        async def _cleanup_on_failure(
            err: Exception | None,
            attempts_made: int,
            category: AIErrorCategory,
            repairs_made: int,
            p_tokens: int,
            c_tokens: int,
            t_tokens: int,
            total_latency_ms: int,
        ) -> None:
            err_name = type(err).__name__ if err else "AI_EXECUTION_FAILED"
            observable_category = resolve_observable_error_category(err, category)
            key_prefix = idempotency_key or f"{reservation_id}:{step_name or operation_type}"
            fail_attempt = max(step_order, attempts_made)
            fail_key = f"{key_prefix}:{fail_attempt}"
            is_to = category is AIErrorCategory.TIMEOUT or isinstance(err, TimeoutError)
            status_val: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = (
                "TIMEOUT"
                if is_to
                else (
                    "RATE_LIMITED"
                    if (
                        category is AIErrorCategory.QUOTA
                        or "429" in str(err)
                        or "quota" in str(err).lower()
                    )
                    else "FAILED"
                )
            )
            comp_val: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = (
                "PARTIAL" if (p_tokens > 0 or c_tokens > 0) else "UNKNOWN"
            )
            await self._safe_record_usage(
                user_id=user_id,
                action_type=operation_type,
                requested_model=model_name,
                resolved_model=resolved_model_id,
                prompt_tokens=p_tokens,
                completion_tokens=c_tokens,
                thinking_tokens=t_tokens,
                latency_ms=total_latency_ms,
                status=status_val,
                usage_completeness=comp_val,
                usage_source="GATEWAY_TELEMETRY" if comp_val == "PARTIAL" else "UNKNOWN",
                error_code=err_name,
                error_message=str(err) if err else err_name,
                attempt_no=attempts_made,
                idempotency_key=fail_key,
                reservation_id=reservation_id,
            )
            logger.warning(
                "ai_stream_execution_failed",
                extra={
                    "operation_type": operation_type,
                    "step_name": step_name or operation_type,
                    "reservation_id": str(reservation_id),
                    "error_category": observable_category,
                    "taxonomy_category": category.value,
                    "repair_attempts": repairs_made,
                    "attempts": attempts_made,
                    "error_type": err_name,
                    "prompt_tokens": p_tokens,
                    "output_tokens": c_tokens,
                    "completion_tokens": c_tokens,
                    "thinking_tokens": t_tokens,
                    "latency_ms": total_latency_ms,
                    "timeout_granted_s": round(last_timeout_granted_s, 3),
                    "prompt_bytes": prompt_bytes,
                },
            )
            await _release_once(err_name)
            if run is not None and self._workflow_repo is not None:
                finished_at = datetime.now(UTC)
                await self._workflow_repo.add_run(run.fail(now=finished_at, error_detail=err_name))
                await self._workflow_repo.add_step(
                    WorkflowStepExecution(
                        id=generate_uuid7(),
                        workflow_run_id=run.id,
                        step_name=step_name or operation_type,
                        step_order=max(1, step_order),
                        status=WorkflowStepStatus.FAILED,
                        input_summary={
                            "operation_type": operation_type,
                            "model_name": model_name,
                            "prompt_tokens": p_tokens,
                            "streaming": True,
                            **prompt_audit,
                        },
                        output_payload={
                            "error": str(err) if err else err_name,
                            "error_category": category.value,
                            "observable_error_category": observable_category,
                            "repair_attempts": repairs_made,
                            "prompt_tokens": p_tokens,
                            "output_tokens": c_tokens,
                            "completion_tokens": c_tokens,
                            "thinking_tokens": t_tokens,
                            "latency_ms": total_latency_ms,
                        },
                        retry_count=max(0, attempts_made - 1),
                        started_at=started_at,
                        completed_at=finished_at,
                    )
                )

        last_error: Exception | None = None
        last_error_category: AIErrorCategory | None = None
        attempts_done = 0
        repair_attempts_done = 0
        http500_retries_used = 0
        validated_value: Any = None
        prompt_tokens = 0
        completion_tokens = 0
        thinking_tokens = 0
        resolved_model_id = model_name
        succeeded = False
        prompt_bytes = len(system_prompt.encode("utf-8")) + len(user_prompt.encode("utf-8"))
        timeout_retry_floor = self._resolve_timeout_retry_floor()

        loop = asyncio.get_running_loop()
        exec_start = loop.time()
        last_timeout_granted_s = float(self._timeout_seconds)
        deadline = exec_start + self._timeout_seconds
        try:
            for attempt in range(1, self._max_retries + 2):
                attempts_done = attempt
                attempt_start = loop.time()
                if attempt > 1 and on_stream_reset is not None:
                    maybe_reset = on_stream_reset()
                    if inspect.isawaitable(maybe_reset):
                        await maybe_reset
                try:
                    remaining_seconds = deadline - loop.time()
                    if remaining_seconds <= 0:
                        raise TimeoutError("AI stream execution exceeded the total timeout budget")
                    last_timeout_granted_s = remaining_seconds

                    chunks: list[str] = []
                    async with asyncio.timeout(remaining_seconds):
                        async for delta in self._provider.stream_structured(
                            system_prompt=system_prompt,
                            user_prompt=user_prompt,
                            response_schema=response_schema,
                            thinking_level=resolved_thinking_level,
                            timeout_seconds=remaining_seconds,
                        ):
                            if not delta:
                                continue
                            chunks.append(delta)
                            if on_text_chunk is not None:
                                maybe_coro = on_text_chunk(delta)
                                if inspect.isawaitable(maybe_coro):
                                    await maybe_coro

                    usage_info = getattr(self._provider, "last_stream_usage", None)
                    if isinstance(usage_info, dict):
                        p_tok = int(usage_info.get("prompt_tokens") or 0)
                        t_tok = int(usage_info.get("thinking_tokens") or 0)
                        c_tok = max(int(usage_info.get("output_tokens") or 0), t_tok)
                        m_id = str(
                            usage_info.get("model_id")
                            or getattr(self._provider, "last_model_used", None)
                            or model_name
                        )
                    else:
                        p_tok, c_tok, t_tok = 0, 0, 0
                        m_id = str(getattr(self._provider, "last_model_used", None) or model_name)

                    prompt_tokens += p_tok
                    completion_tokens += c_tok
                    thinking_tokens += t_tok
                    resolved_model_id = m_id

                    raw_text = "".join(chunks)
                    try:
                        parsed = _parse_streamed_json_text(raw_text)
                        normalized = _normalize_streamed_payload(parsed, response_schema)
                        validated_value = OutputEngine.validate(normalized, response_schema)
                    except (json.JSONDecodeError, ValidationError, ValueError) as parse_exc:
                        concise_err = format_concise_schema_errors(parse_exc)
                        raise SchemaMismatchError(
                            f"AI_SCHEMA_VALIDATION_ERROR: {concise_err}",
                            already_repaired=False,
                            validation_summary=concise_err,
                            prompt_tokens=p_tok,
                            output_tokens=c_tok,
                            thinking_tokens=t_tok,
                            model_id=m_id,
                        ) from parse_exc

                    succeeded = True
                    last_error = None
                    last_error_category = None
                    attempt_latency_ms = max(1, int(round((loop.time() - attempt_start) * 1000)))
                    effective_attempt = max(step_order, attempt)
                    key_base = idempotency_key or f"{reservation_id}:{step_name or operation_type}"
                    attempt_key = f"{key_base}:{effective_attempt}"
                    await self._safe_record_usage(
                        user_id=user_id,
                        action_type=operation_type,
                        requested_model=model_name,
                        resolved_model=resolved_model_id,
                        prompt_tokens=p_tok,
                        completion_tokens=c_tok,
                        thinking_tokens=t_tok,
                        latency_ms=attempt_latency_ms,
                        status="SUCCESS",
                        usage_completeness="COMPLETE" if (p_tok > 0 or c_tok > 0) else "UNKNOWN",
                        usage_source="GATEWAY_TELEMETRY" if (p_tok > 0 or c_tok > 0) else "UNKNOWN",
                        attempt_no=effective_attempt,
                        idempotency_key=attempt_key,
                        reservation_id=reservation_id,
                    )
                    break
                except Exception as exc:
                    exc_category = classify_ai_error(exc)
                    remaining_seconds = deadline - loop.time()
                    if (
                        exc_category is AIErrorCategory.SCHEMA_MISMATCH
                        and repair_attempts_done == 0
                        and remaining_seconds > 2.0
                    ):
                        repair_attempts_done = 1
                        if on_stream_reset is not None:
                            maybe_reset = on_stream_reset()
                            if inspect.isawaitable(maybe_reset):
                                await maybe_reset
                        concise_errors = format_concise_schema_errors(exc)
                        repair_user_prompt = (
                            f"{user_prompt}\n\n[SCHEMA_REPAIR_ERRORS]\n{concise_errors}\n"
                            "Hãy sửa lại JSON cho đúng hoàn toàn schema yêu cầu."
                        )
                        last_timeout_granted_s = remaining_seconds
                        repair_start = loop.time()
                        try:
                            repair_raw = await asyncio.wait_for(
                                self._provider.generate_structured(
                                    system_prompt=system_prompt,
                                    user_prompt=repair_user_prompt,
                                    response_schema=response_schema,
                                    thinking_level=resolved_thinking_level,
                                    timeout_seconds=remaining_seconds,
                                ),
                                timeout=remaining_seconds,
                            )
                            r_payload, r_p_tok, r_c_tok, r_t_tok, r_m_id, _ = _extract_raw_gen(
                                repair_raw, model_name, self._provider
                            )
                            prompt_tokens += r_p_tok
                            completion_tokens += r_c_tok
                            thinking_tokens += r_t_tok
                            resolved_model_id = r_m_id
                            validated_value = OutputEngine.validate(r_payload, response_schema)
                            succeeded = True
                            last_error = None
                            last_error_category = None
                            repair_latency_ms = max(
                                1, int(round((loop.time() - repair_start) * 1000))
                            )
                            effective_attempt = max(step_order, attempt)
                            key_base = (
                                idempotency_key or f"{reservation_id}:{step_name or operation_type}"
                            )
                            await self._safe_record_usage(
                                user_id=user_id,
                                action_type=operation_type,
                                requested_model=model_name,
                                resolved_model=resolved_model_id,
                                prompt_tokens=r_p_tok,
                                completion_tokens=r_c_tok,
                                thinking_tokens=r_t_tok,
                                latency_ms=repair_latency_ms,
                                status="SUCCESS",
                                usage_completeness="COMPLETE",
                                usage_source="GATEWAY_TELEMETRY",
                                attempt_no=effective_attempt,
                                idempotency_key=f"{key_base}:{effective_attempt}:repair",
                                reservation_id=reservation_id,
                            )
                            break
                        except Exception as repair_exc:
                            last_error = repair_exc
                            last_error_category = classify_ai_error(repair_exc)
                            break

                    last_error = exc
                    last_error_category = exc_category
                    if attempt > self._max_retries or not self._retry_predicate(exc):
                        break
                    if _is_http_500_stream_error(exc):
                        if http500_retries_used >= 1:
                            break
                        http500_retries_used += 1
                    backoff_cap = min(10.0, float(2**attempt))
                    remaining_seconds = deadline - loop.time()
                    if remaining_seconds <= 0:
                        if not isinstance(last_error, TimeoutError):
                            last_error = TimeoutError(
                                "AI stream execution exceeded the total timeout budget"
                            )
                        last_error_category = AIErrorCategory.TIMEOUT
                        break
                    if (
                        exc_category is AIErrorCategory.TIMEOUT
                        and remaining_seconds < timeout_retry_floor
                    ):
                        break
                    await self._sleep(min(random.uniform(0.0, backoff_cap), remaining_seconds))
        except asyncio.CancelledError:
            try:
                await asyncio.shield(_cleanup_on_cancel())
            except Exception as cleanup_exc:
                logger.warning(
                    "ai_stream_cancel_cleanup_failed for reservation %s: %s",
                    reservation_id,
                    cleanup_exc,
                )
            raise

        total_latency_ms = max(1, int(round((loop.time() - exec_start) * 1000)))
        if not succeeded:
            failure_category = last_error_category or (
                classify_ai_error(last_error) if last_error is not None else AIErrorCategory.OTHER
            )
            try:
                await asyncio.shield(
                    _cleanup_on_failure(
                        last_error,
                        attempts_done,
                        failure_category,
                        repair_attempts_done,
                        prompt_tokens,
                        max(completion_tokens, thinking_tokens),
                        thinking_tokens,
                        total_latency_ms,
                    )
                )
            except Exception as cleanup_exc:
                logger.warning(
                    "ai_stream_failure_cleanup_failed for reservation %s: %s",
                    reservation_id,
                    cleanup_exc,
                )
            if last_error is None:
                raise RuntimeError("AI stream execution failed without an exception")
            raise last_error

        billable_completion_tokens = max(completion_tokens, thinking_tokens)
        await _commit_once(
            p_tokens=prompt_tokens,
            c_tokens=billable_completion_tokens,
            t_tokens=thinking_tokens,
            actual_model=resolved_model_id,
        )
        logger.info(
            "ai_stream_execution_completed",
            extra={
                "operation_type": operation_type,
                "step_name": step_name or operation_type,
                "model_id": resolved_model_id,
                "prompt_tokens": prompt_tokens,
                "output_tokens": billable_completion_tokens,
                "thinking_tokens": thinking_tokens,
                "attempts": attempts_done,
                "repair_attempts": repair_attempts_done,
                "reservation_id": str(reservation_id),
                "latency_ms": total_latency_ms,
                "timeout_granted_s": round(last_timeout_granted_s, 3),
                "prompt_bytes": prompt_bytes,
            },
        )
        if run is not None and self._workflow_repo is not None:
            finished_at = datetime.now(UTC)
            await self._workflow_repo.add_run(run.complete(now=finished_at))
            await self._workflow_repo.add_step(
                WorkflowStepExecution(
                    id=generate_uuid7(),
                    workflow_run_id=run.id,
                    step_name=step_name or operation_type,
                    step_order=max(1, step_order),
                    status=WorkflowStepStatus.COMPLETED,
                    input_summary={
                        "operation_type": operation_type,
                        "model_name": resolved_model_id,
                        "prompt_tokens": prompt_tokens,
                        "streaming": True,
                        **prompt_audit,
                    },
                    output_payload={
                        "model_id": resolved_model_id,
                        "prompt_tokens": prompt_tokens,
                        "output_tokens": billable_completion_tokens,
                        "completion_tokens": billable_completion_tokens,
                        "thinking_tokens": thinking_tokens,
                        "attempts": attempts_done,
                        "repair_attempts": repair_attempts_done,
                    },
                    retry_count=max(0, attempts_done - 1),
                    started_at=started_at,
                    completed_at=finished_at,
                )
            )
        return AIExecutionResult(
            value=validated_value,
            prompt_tokens=prompt_tokens,
            completion_tokens=billable_completion_tokens,
            attempts=attempts_done,
            reservation_id=reservation_id,
            thinking_tokens=thinking_tokens,
            model_id=resolved_model_id,
            repair_attempts=repair_attempts_done,
            error_category=None,
        )

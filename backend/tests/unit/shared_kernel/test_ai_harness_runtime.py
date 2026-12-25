import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import BaseModel, ValidationError

from src.shared_kernel.application.harness.context_engine import ContextEngine
from src.shared_kernel.application.harness.execution_manager import (
    AIExecutionManager,
    HedgeBudget,
    default_ai_retry_predicate,
)
from src.shared_kernel.application.harness.models import (
    HarnessContext,
    PromptTemplate,
    ToolResultEnvelope,
    WorkflowRun,
    WorkflowStatus,
    WorkflowStepExecution,
    WorkflowType,
)
from src.shared_kernel.application.harness.prompt_registry import PromptRegistry
from src.shared_kernel.application.harness.tool_registry import RegisteredTool, ToolRegistry
from src.shared_kernel.application.llm_port import (
    AIErrorCategory,
    LLMGenerationResult,
    LLMToolDeclarationDTO,
    SchemaMismatchError,
    classify_ai_error,
)
from src.shared_kernel.infrastructure.external_ai.circuit_breaker import (
    AIServiceUnavailableError,
    CircuitBreakingLLMProvider,
    InMemoryCircuitStateStore,
)


class _Output(BaseModel):
    answer: str


class _Provider:
    def __init__(self, outcomes: list[Exception | dict[str, Any]]) -> None:
        self.outcomes = outcomes
        self.calls = 0

    async def generate_structured(
        self, *args: object, **kwargs: object
    ) -> tuple[dict[str, Any], int, int]:
        del args, kwargs
        outcome = self.outcomes[min(self.calls, len(self.outcomes) - 1)]
        self.calls += 1
        if isinstance(outcome, Exception):
            raise outcome
        return outcome, 10, 4

    async def stream_structured(self, **kwargs: object) -> AsyncIterator[str]:
        del kwargs
        yield "{}"


class _SlowProvider(_Provider):
    async def generate_structured(
        self, *args: object, **kwargs: object
    ) -> tuple[dict[str, Any], int, int]:
        del args, kwargs
        self.calls += 1
        await asyncio.sleep(0.05)
        return {"answer": "late"}, 10, 4


class _Quota:
    def __init__(self) -> None:
        self.reservation_id = uuid4()
        self.committed = 0
        self.released: list[str] = []

    async def reserve_quota(self, user_id: UUID, **kwargs: object) -> UUID:
        del user_id, kwargs
        return self.reservation_id

    async def commit_reservation(self, reservation_id: UUID, **kwargs: object) -> None:
        assert reservation_id == self.reservation_id
        self.committed += 1

    async def release_reservation(self, reservation_id: UUID, reason: str = "RELEASED") -> None:
        assert reservation_id == self.reservation_id
        self.released.append(reason)


def _prompt(version: str) -> PromptTemplate:
    values: dict[str, Any] = {
        "prompt_id": "planning.roadmap",
        "version": version,
        "workflow_type": "PLAN_CREATION",
        "skill_id": "roadmap",
        "system_template": "Return a roadmap",
        "output_schema": {"type": "object"},
    }
    return PromptTemplate(
        **values,
        checksum=PromptRegistry.checksum_for(**values),
    )


def test_prompt_registry_is_versioned_immutable_and_checksum_bound() -> None:
    registry = PromptRegistry([_prompt("1.2.0"), _prompt("1.10.0")])
    assert registry.latest("planning.roadmap").version == "1.10.0"
    with pytest.raises(ValueError, match="already registered"):
        registry.register(_prompt("1.2.0"))
    invalid = _prompt("2.0.0")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        registry.register(replace(invalid, checksum="bad"))


def test_context_engine_rejects_raw_history_and_obeys_budget() -> None:
    engine = ContextEngine(total_token_budget=500)
    context = HarnessContext(learning={"summary": "x" * 10_000})
    result = engine.assemble(context)
    assert result.total_tokens <= 500
    assert result.truncated_layers
    with pytest.raises(ValueError, match="study_sessions"):
        engine.assemble(HarnessContext(learning={"study_sessions": []}))


@pytest.mark.asyncio
async def test_tool_registry_enforces_stage_and_standard_envelope() -> None:
    async def handler(arguments: dict[str, Any]) -> ToolResultEnvelope:
        return ToolResultEnvelope(status="success", summary="ok", data=arguments)

    declaration = LLMToolDeclarationDTO(
        name="availability.read",
        description="Read availability",
        parameters_schema={"type": "object"},
    )
    registry = ToolRegistry([RegisteredTool(declaration, frozenset({"SCHEDULE"}), handler)])
    result = await registry.dispatch(
        stage="SCHEDULE", tool_name=declaration.name, arguments={"x": 1}
    )
    assert set(result) == {"status", "summary", "data", "next_actions", "artifacts"}
    with pytest.raises(PermissionError):
        await registry.dispatch(stage="PLAN", tool_name=declaration.name, arguments={})


@pytest.mark.asyncio
async def test_execution_manager_retries_and_commits_exactly_once() -> None:
    quota = _Quota()
    provider = _Provider([TimeoutError(), {"answer": "ok"}])
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        sleep=lambda _delay: asyncio.sleep(0),
    )
    result = await manager.execute(
        user_id=uuid4(),
        operation_type="PLAN_CREATION",
        system_prompt="system",
        user_prompt="user",
        response_schema=_Output,
        model_name="mock",
        thinking_level="LOW",
    )
    assert result.attempts == 2
    assert quota.committed == 1
    assert quota.released == []


@pytest.mark.asyncio
async def test_execution_manager_releases_on_terminal_failure() -> None:
    quota = _Quota()
    manager = AIExecutionManager(
        provider=_Provider([TimeoutError("timeout")]),
        quota=quota,
        max_retries=0,
    )
    with pytest.raises(TimeoutError):
        await manager.execute(
            user_id=uuid4(),
            operation_type="PLAN_CREATION",
            system_prompt="system",
            user_prompt="user",
            response_schema=_Output,
            model_name="mock",
            thinking_level="LOW",
        )
    assert quota.committed == 0
    assert quota.released == ["TimeoutError"]


@pytest.mark.asyncio
async def test_execution_manager_enforces_one_total_timeout_across_retries() -> None:
    quota = _Quota()
    provider = _SlowProvider([{"answer": "unused"}])
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        timeout_seconds=0.02,
        max_retries=2,
        sleep=lambda _delay: asyncio.sleep(0),
    )

    with pytest.raises((TimeoutError, asyncio.TimeoutError)):
        await manager.execute(
            user_id=uuid4(),
            operation_type="GOAL_CLARIFICATION",
            system_prompt="system",
            user_prompt="user",
            response_schema=_Output,
            model_name="mock",
            thinking_level="LOW",
        )

    assert provider.calls == 1
    assert quota.committed == 0
    assert len(quota.released) == 1


@pytest.mark.asyncio
async def test_circuit_opens_then_allows_one_half_open_probe() -> None:
    state = InMemoryCircuitStateStore()
    provider = _Provider([RuntimeError("503"), {"answer": "recovered"}])
    circuit = CircuitBreakingLLMProvider(provider, state, failure_threshold=1)
    with pytest.raises(RuntimeError, match="503"):
        await circuit.generate_structured(response_schema=_Output)
    with pytest.raises(AIServiceUnavailableError):
        await circuit.generate_structured(response_schema=_Output)
    assert provider.calls == 1
    state.elapse_cooldown()
    payload, _, _ = await circuit.generate_structured(response_schema=_Output)
    assert payload == {"answer": "recovered"}
    assert state.opened is False


def test_workflow_pause_resume_is_explicit() -> None:
    now = datetime.now(UTC)
    run = WorkflowRun(
        id=uuid4(),
        user_id=uuid4(),
        workflow_type=WorkflowType.PLAN_CREATION,
        current_step="CLARIFY",
        status=WorkflowStatus.RUNNING,
        context_snapshot={},
        started_at=now,
    )
    paused = run.pause(now=now, waiting_step="WAITING_CLARIFICATION")
    resumed = paused.resume(next_step="MILESTONES", context_snapshot={"answers": 3})
    assert resumed.status is WorkflowStatus.RUNNING
    assert resumed.context_snapshot == {"answers": 3}


@pytest.mark.asyncio
async def test_execution_manager_post_llm_db_failure_does_not_retry_llm() -> None:
    """T0.3 / T1.2: Post-LLM workflow DB failure must NOT trigger a second LLM call."""
    from src.shared_kernel.application.harness.models import WorkflowStepExecution

    class _FailingWorkflowRepo:
        async def add_run(self, run: WorkflowRun) -> None:
            del run
            raise RuntimeError("Simulated DB connection drop after LLM succeeded")

        async def add_step(self, step: WorkflowStepExecution) -> None:
            del step

    quota = _Quota()
    provider = _Provider([{"answer": "ok"}, {"answer": "should_never_run"}])
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        max_retries=2,
        workflow_repo=_FailingWorkflowRepo(),  # type: ignore[arg-type]
    )

    with pytest.raises(RuntimeError, match="Simulated DB connection drop"):
        await manager.execute(
            user_id=uuid4(),
            operation_type="PLAN_CREATION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash",
            thinking_level="MEDIUM",
            workflow_type=WorkflowType.PLAN_CREATION,
            step_name="STEP_1",
        )

    assert provider.calls == 1
    assert quota.committed == 1
    assert quota.released == []


@pytest.mark.asyncio
async def test_execution_manager_cancellation_uses_shield_and_preserves_original_error() -> None:
    """T0.3 / T1.2: CancelledError triggers shielded quota release; cleanup errors preserve root exception."""
    release_finished = False

    class _SlowReleaseQuota(_Quota):
        async def release_reservation(self, reservation_id: UUID, reason: str = "RELEASED") -> None:
            nonlocal release_finished
            await asyncio.sleep(0.02)
            release_finished = True
            await super().release_reservation(reservation_id, reason=reason)

    class _HangingProvider:
        async def generate_structured(self, **kwargs: object) -> tuple[dict[str, Any], int, int]:
            del kwargs
            await asyncio.sleep(10)
            return {"answer": "never"}, 1, 1

        async def stream_structured(self, **kwargs: object) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    quota = _SlowReleaseQuota()
    manager = AIExecutionManager(provider=_HangingProvider(), quota=quota, timeout_seconds=5.0)
    task = asyncio.create_task(
        manager.execute(
            user_id=uuid4(),
            operation_type="GOAL_CLARIFICATION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash",
            thinking_level="LOW",
        )
    )
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert release_finished is True
    assert quota.released == ["CANCELLED"]

    # Cleanup failure must NOT mask the original non-retryable provider error.
    class _BrokenCleanupQuota(_Quota):
        async def release_reservation(self, reservation_id: UUID, reason: str = "RELEASED") -> None:
            del reservation_id, reason
            raise OSError("Redis down during release")

    broken_mgr = AIExecutionManager(
        provider=_Provider([PermissionError("403 Forbidden")]),
        quota=_BrokenCleanupQuota(),
        max_retries=2,
    )
    with pytest.raises(PermissionError, match="403 Forbidden"):
        await broken_mgr.execute(
            user_id=uuid4(),
            operation_type="PLAN_CREATION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash",
            thinking_level="LOW",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc",
    [
        RuntimeError("400 Bad Request: invalid schema"),
        RuntimeError("401 Unauthorized: invalid api key"),
        RuntimeError("403 Forbidden: permission denied"),
        PermissionError("denied"),
        TypeError("wrong argument type"),
        ValueError("Unsupported domain argument"),
    ],
)
async def test_execution_manager_does_not_retry_non_retryable_errors(exc: Exception) -> None:
    """T0.3 / T1.2: Non-retryable client/programming errors run strictly 1 attempt."""
    quota = _Quota()
    provider = _Provider([exc, {"answer": "unused"}])
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        max_retries=2,
        sleep=lambda _delay: asyncio.sleep(0),
    )

    with pytest.raises(type(exc)):
        await manager.execute(
            user_id=uuid4(),
            operation_type="PLAN_CREATION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash",
            thinking_level="LOW",
        )

    assert provider.calls == 1
    assert quota.committed == 0
    assert len(quota.released) == 1


@pytest.mark.asyncio
async def test_execution_manager_tracks_thinking_tokens_and_idempotent_commit_release() -> None:
    """T1.1 / T1.2: Billable output tokens + thinking_tokens tracked; repeated commit/release ignored."""
    from src.shared_kernel.application.llm_port import LLMGenerationResult

    class _RichProvider:
        async def generate_structured(self, **kwargs: object) -> LLMGenerationResult:
            del kwargs
            return LLMGenerationResult(
                payload={"answer": "verified"},
                prompt_tokens=100,
                output_tokens=70,  # e.g., 45 candidates + 25 thoughts
                thinking_tokens=25,
                model_id="gemini-3.8-flash-actual",
            )

        async def stream_structured(self, **kwargs: object) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    quota = _Quota()
    manager = AIExecutionManager(provider=_RichProvider(), quota=quota, max_retries=0)
    res = await manager.execute(
        user_id=uuid4(),
        operation_type="TASK_DECOMPOSITION",
        system_prompt="sys",
        user_prompt="usr",
        response_schema=_Output,
        model_name="gemini-3.8-flash",
        thinking_level="LOW",
    )
    assert res.prompt_tokens == 100
    assert res.output_tokens == 70
    assert res.thinking_tokens == 25
    assert res.model_id == "gemini-3.8-flash-actual"
    assert quota.committed == 1


@pytest.mark.asyncio
async def test_tool_registry_dispatch_validation_timeout_error_truncation_and_redaction() -> None:
    """T3.2: ToolRegistry enforces JSON Schema args, timeout, error envelope, payload limits, and redaction."""
    handler_calls = 0

    async def _search_handler(args: dict[str, Any]) -> ToolResultEnvelope:
        nonlocal handler_calls
        handler_calls += 1
        return ToolResultEnvelope(
            status="OK",
            summary="found",
            data={
                "items": [{"idx": i, "text": "x" * 80} for i in range(50)],
                "query": args["query"],
            },
        )

    async def _slow_handler(args: dict[str, Any]) -> ToolResultEnvelope:
        del args
        await asyncio.sleep(0.1)
        return ToolResultEnvelope(status="OK", summary="late", data={})

    async def _boom_handler(args: dict[str, Any]) -> ToolResultEnvelope:
        del args
        raise RuntimeError("boom token=secret-value")

    registry = ToolRegistry(max_items=5, max_output_bytes=1200)
    registry.register(
        RegisteredTool(
            declaration=LLMToolDeclarationDTO(
                name="search_docs",
                description="Search docs",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "minLength": 2},
                        "limit": {"type": "integer"},
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            ),
            allowed_stages=frozenset({"TASK_DECOMPOSITION"}),
            handler=_search_handler,
        )
    )
    registry.register(
        RegisteredTool(
            declaration=LLMToolDeclarationDTO(
                name="slow_tool",
                description="Slow",
                parameters_schema={"type": "object", "properties": {}},
            ),
            allowed_stages=frozenset({"TASK_DECOMPOSITION"}),
            handler=_slow_handler,
            timeout_seconds=0.01,
        )
    )
    registry.register(
        RegisteredTool(
            declaration=LLMToolDeclarationDTO(
                name="boom_tool",
                description="Boom",
                parameters_schema={"type": "object", "properties": {}},
            ),
            allowed_stages=frozenset({"TASK_DECOMPOSITION"}),
            handler=_boom_handler,
        )
    )

    # 1. Invalid args never invoke handler & return error envelope
    bad_env = await registry.dispatch(
        stage="TASK_DECOMPOSITION",
        tool_name="search_docs",
        arguments={"query": "", "extra": 1, "api_key": "sk-secret-123"},
    )
    assert bad_env["status"] == "error"
    assert handler_calls == 0
    assert "sk-secret-123" not in json.dumps(registry.audit_log[-1].sanitized_arguments)

    # 2. Valid args truncate items & bytes safely
    ok_env = await registry.dispatch(
        stage="TASK_DECOMPOSITION",
        tool_name="search_docs",
        arguments={"query": "fastapi", "limit": 10},
    )
    assert ok_env["status"] == "success"
    assert ok_env["data"]["truncated"] is True
    assert registry.audit_log[-1].truncated is True

    # 3. Tool timeout -> error envelope
    timeout_env = await registry.dispatch(
        stage="TASK_DECOMPOSITION",
        tool_name="slow_tool",
        arguments={},
    )
    assert timeout_env["status"] == "error"
    assert timeout_env["data"]["error_code"] == "TOOL_TIMEOUT"

    # 4. Tool exception -> error envelope
    boom_env = await registry.dispatch(
        stage="TASK_DECOMPOSITION",
        tool_name="boom_tool",
        arguments={},
    )
    assert boom_env["status"] == "error"
    assert boom_env["data"]["error_code"] == "TOOL_EXECUTION_ERROR"


class _RecordingWorkflowRepo:
    def __init__(self) -> None:
        self.runs: list[WorkflowRun] = []
        self.steps: list[WorkflowStepExecution] = []

    async def add_run(self, run: WorkflowRun) -> None:
        self.runs.append(run)

    async def add_step(self, step: WorkflowStepExecution) -> None:
        self.steps.append(step)


def _make_validation_error() -> ValidationError:
    try:
        _Output.model_validate({})
    except ValidationError as exc:
        return exc
    raise AssertionError("Expected ValidationError")


def test_classify_ai_error_taxonomy_covers_all_six_categories() -> None:
    """classify_ai_error classifies every exception type into the canonical 6 categories."""

    class _QuotaError(RuntimeError):
        code = "QUOTA_EXCEEDED"

    class _ValidationGateError(RuntimeError):
        code = "VALIDATION_GATE"

    assert (
        classify_ai_error(SchemaMismatchError("bad", already_repaired=False))
        is AIErrorCategory.SCHEMA_MISMATCH
    )
    assert classify_ai_error(_make_validation_error()) is AIErrorCategory.SCHEMA_MISMATCH
    assert classify_ai_error(json.JSONDecodeError("bad", "x", 0)) is AIErrorCategory.SCHEMA_MISMATCH
    assert (
        classify_ai_error(ValueError("AI_SCHEMA_VALIDATION_ERROR: missing key"))
        is AIErrorCategory.SCHEMA_MISMATCH
    )

    assert classify_ai_error(TimeoutError("timed out")) is AIErrorCategory.TIMEOUT
    assert classify_ai_error(TimeoutError()) is AIErrorCategory.TIMEOUT

    assert (
        classify_ai_error(RuntimeError("429 RESOURCE_EXHAUSTED")) is AIErrorCategory.GATEWAY_ERROR
    )
    assert (
        classify_ai_error(RuntimeError("500 INTERNAL: Stream interrupted"))
        is AIErrorCategory.GATEWAY_ERROR
    )
    assert (
        classify_ai_error(RuntimeError("503 Service Unavailable")) is AIErrorCategory.GATEWAY_ERROR
    )
    assert classify_ai_error(RuntimeError("401 Unauthorized")) is AIErrorCategory.GATEWAY_ERROR
    assert classify_ai_error(RuntimeError("403 Forbidden")) is AIErrorCategory.GATEWAY_ERROR
    assert classify_ai_error(ConnectionError("reset")) is AIErrorCategory.GATEWAY_ERROR

    assert classify_ai_error(_ValidationGateError("gate failed")) is AIErrorCategory.VALIDATION_GATE
    assert classify_ai_error(_QuotaError("no credits")) is AIErrorCategory.QUOTA

    assert classify_ai_error(TypeError("bad type")) is AIErrorCategory.OTHER
    assert classify_ai_error(PermissionError("local permission denied")) is AIErrorCategory.OTHER
    assert classify_ai_error(RuntimeError("unexpected internal bug")) is AIErrorCategory.OTHER


def test_default_ai_retry_predicate_excludes_schema_mismatch_and_non_retryable() -> None:
    """default_ai_retry_predicate retries only TIMEOUT and transient GATEWAY_ERROR (no blind SCHEMA_MISMATCH retry)."""

    class _QuotaError(RuntimeError):
        code = "QUOTA_EXCEEDED"

    class _ValidationGateError(RuntimeError):
        code = "VALIDATION_GATE"

    # Must NOT retry
    assert default_ai_retry_predicate(_make_validation_error()) is False
    assert default_ai_retry_predicate(json.JSONDecodeError("bad", "x", 0)) is False
    assert default_ai_retry_predicate(SchemaMismatchError("bad")) is False
    assert default_ai_retry_predicate(ValueError("AI_SCHEMA_VALIDATION_ERROR: bad")) is False
    assert default_ai_retry_predicate(RuntimeError("400 Bad Request")) is False
    assert default_ai_retry_predicate(RuntimeError("401 Unauthorized")) is False
    assert default_ai_retry_predicate(RuntimeError("403 Forbidden")) is False
    assert default_ai_retry_predicate(_QuotaError("quota")) is False
    assert default_ai_retry_predicate(_ValidationGateError("gate")) is False
    assert default_ai_retry_predicate(TypeError("wrong")) is False
    assert default_ai_retry_predicate(PermissionError("denied")) is False

    class ExhaustedPoolError(RuntimeError):
        code = 503

    assert not default_ai_retry_predicate(
        ExhaustedPoolError("Token error: All accounts failed or unhealthy.")
    )

    # MUST retry
    assert default_ai_retry_predicate(TimeoutError("timeout")) is True
    assert default_ai_retry_predicate(RuntimeError("429 RESOURCE_EXHAUSTED")) is True
    assert default_ai_retry_predicate(RuntimeError("500 INTERNAL: Stream interrupted")) is True
    assert default_ai_retry_predicate(RuntimeError("503 Service Unavailable")) is True


@pytest.mark.asyncio
async def test_execution_manager_non_tool_one_shot_repair_succeeds_and_accumulates_tokens() -> None:
    """Non-tool SCHEMA_MISMATCH triggers exactly 1 targeted repair with [SCHEMA_REPAIR_ERRORS] and accumulates tokens."""
    seen_user_prompts: list[str] = []

    class _RepairableProvider:
        def __init__(self) -> None:
            self.calls = 0

        async def generate_structured(self, **kwargs: Any) -> LLMGenerationResult:
            seen_user_prompts.append(str(kwargs.get("user_prompt", "")))
            self.calls += 1
            if self.calls == 1:
                return LLMGenerationResult(
                    payload={"wrong_key": 123},
                    prompt_tokens=20,
                    output_tokens=10,
                    thinking_tokens=4,
                    model_id="gemini-3.8-flash",
                )
            return LLMGenerationResult(
                payload={"answer": "repaired"},
                prompt_tokens=30,
                output_tokens=15,
                thinking_tokens=2,
                model_id="gemini-3.8-flash",
            )

        async def stream_structured(self, **kwargs: object) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    quota = _Quota()
    wf_repo = _RecordingWorkflowRepo()
    provider = _RepairableProvider()
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        max_retries=2,
        timeout_seconds=10.0,
        workflow_repo=wf_repo,  # type: ignore[arg-type]
    )

    res = await manager.execute(
        user_id=uuid4(),
        operation_type="PLAN_CREATION",
        system_prompt="sys",
        user_prompt="original user prompt",
        response_schema=_Output,
        model_name="gemini-3.8-flash",
        thinking_level="MEDIUM",
        workflow_type=WorkflowType.PLAN_CREATION,
    )

    assert provider.calls == 2
    assert len(seen_user_prompts) == 2
    assert "[SCHEMA_REPAIR_ERRORS]" in seen_user_prompts[1]
    assert res.value == _Output(answer="repaired")
    assert res.repair_attempts == 1
    assert res.error_category is None
    assert res.prompt_tokens == 50
    assert res.completion_tokens == 25
    assert res.thinking_tokens == 6
    assert quota.committed == 1
    assert quota.released == []
    assert wf_repo.steps[-1].output_payload["repair_attempts"] == 1


@pytest.mark.asyncio
async def test_execution_manager_non_tool_repair_failure_records_taxonomy_and_releases_quota() -> (
    None
):
    """When 1-shot repair still fails schema validation, no blind retry runs, taxonomy is recorded, and quota is released."""

    class _AlwaysBadSchemaProvider:
        def __init__(self) -> None:
            self.calls = 0

        async def generate_structured(self, **kwargs: Any) -> LLMGenerationResult:
            del kwargs
            self.calls += 1
            return LLMGenerationResult(
                payload={"bad": True},
                prompt_tokens=10,
                output_tokens=5,
                model_id="gemini-3.8-flash",
            )

        async def stream_structured(self, **kwargs: object) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    quota = _Quota()
    wf_repo = _RecordingWorkflowRepo()
    provider = _AlwaysBadSchemaProvider()
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        max_retries=2,
        timeout_seconds=10.0,
        workflow_repo=wf_repo,  # type: ignore[arg-type]
    )

    with pytest.raises(ValueError, match="AI_SCHEMA_VALIDATION_ERROR"):
        await manager.execute(
            user_id=uuid4(),
            operation_type="PLAN_CREATION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash",
            thinking_level="MEDIUM",
            workflow_type=WorkflowType.PLAN_CREATION,
        )

    assert provider.calls == 2  # 1 initial + 1 repair (NO blind retries!)
    assert quota.committed == 0
    assert len(quota.released) == 1
    assert wf_repo.steps[-1].output_payload["error_category"] == "SCHEMA_MISMATCH"
    assert wf_repo.steps[-1].output_payload["repair_attempts"] == 1


@pytest.mark.asyncio
async def test_execution_manager_skips_repair_when_already_repaired_in_adapter() -> None:
    """When adapter raises SchemaMismatchError(already_repaired=True), manager performs 0 extra repair calls."""
    quota = _Quota()
    wf_repo = _RecordingWorkflowRepo()
    provider = _Provider(
        [
            SchemaMismatchError(
                "AI_SCHEMA_VALIDATION_ERROR: missing milestones",
                already_repaired=True,
                validation_summary="milestones: Field required",
            )
        ]
    )
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        max_retries=2,
        timeout_seconds=10.0,
        workflow_repo=wf_repo,  # type: ignore[arg-type]
    )

    with pytest.raises(SchemaMismatchError):
        await manager.execute(
            user_id=uuid4(),
            operation_type="TASK_DECOMPOSITION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash",
            thinking_level="LOW",
            workflow_type=WorkflowType.SCHEDULE_GENERATION,
        )

    assert provider.calls == 1
    assert quota.committed == 0
    assert len(quota.released) == 1
    assert wf_repo.steps[-1].output_payload["error_category"] == "SCHEMA_MISMATCH"
    assert wf_repo.steps[-1].output_payload["repair_attempts"] == 1


@pytest.mark.asyncio
async def test_execution_manager_limits_http500_stream_interrupted_retry_to_one() -> None:
    """HTTP 500 Stream interrupted is retried at most 1 time even when max_retries=2."""
    quota = _Quota()
    provider = _Provider(
        [
            RuntimeError("500 INTERNAL: Stream interrupted"),
            RuntimeError("500 INTERNAL: Stream interrupted"),
            {"answer": "should_not_be_reached"},
        ]
    )
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        max_retries=2,
        timeout_seconds=10.0,
        sleep=lambda _delay: asyncio.sleep(0),
    )

    with pytest.raises(RuntimeError, match="Stream interrupted"):
        await manager.execute(
            user_id=uuid4(),
            operation_type="PLAN_CREATION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash",
            thinking_level="LOW",
        )

    assert provider.calls == 2  # 1 initial + 1 retry
    assert quota.committed == 0
    assert len(quota.released) == 1


@pytest.mark.asyncio
async def test_execution_manager_passes_remaining_timeouts_and_logs_thinking_tokens(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """AIExecutionManager forwards remaining timeout_seconds, commits thinking_tokens, and logs/persists them."""
    import logging

    from src.shared_kernel.application.llm_port import LLMGenerationResult, LLMToolDeclarationDTO

    seen_timeouts: list[tuple[float | None, float | None]] = []

    class _RecordingTimeoutProvider:
        def __init__(self) -> None:
            self.calls = 0

        async def generate_structured(
            self,
            *,
            system_prompt: str = "",
            user_prompt: str = "",
            response_schema: Any = None,
            tools: Any = None,
            tool_executor: Any = None,
            max_tool_calls: int = 2,
            thinking_level: str | None = None,
            timeout_seconds: float | None = None,
            tool_call_timeout_seconds: float | None = None,
        ) -> LLMGenerationResult:
            del system_prompt, user_prompt, response_schema, tools, tool_executor, max_tool_calls
            del thinking_level
            seen_timeouts.append((timeout_seconds, tool_call_timeout_seconds))
            self.calls += 1
            await asyncio.sleep(0.02)
            if self.calls == 1:
                # Simulate SchemaMismatchError to verify repair call gets smaller remaining timeout
                return LLMGenerationResult(
                    payload={"wrong": 1},
                    prompt_tokens=15,
                    output_tokens=12,
                    thinking_tokens=4,
                    model_id="gemini-3.8-flash-medium",
                )
            # Even if a broken provider returns output_tokens < thinking_tokens, manager commits >= thinking_tokens
            return LLMGenerationResult(
                payload={"answer": "ok"},
                prompt_tokens=20,
                output_tokens=10,
                thinking_tokens=18,
                model_id="gemini-3.8-flash-medium",
            )

        async def stream_structured(self, **kwargs: object) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    class _TrackingQuota(_Quota):
        def __init__(self) -> None:
            super().__init__()
            self.committed_kwargs: list[dict[str, Any]] = []

        async def commit_reservation(self, reservation_id: UUID, **kwargs: object) -> None:
            self.committed_kwargs.append(dict(kwargs))
            await super().commit_reservation(reservation_id, **kwargs)

    quota = _TrackingQuota()
    wf_repo = _RecordingWorkflowRepo()
    provider = _RecordingTimeoutProvider()
    manager = AIExecutionManager(
        provider=provider,  # type: ignore[arg-type]
        quota=quota,
        timeout_seconds=12.0,
        tool_call_timeout_seconds=5.0,
        max_retries=1,
        workflow_repo=wf_repo,  # type: ignore[arg-type]
    )

    with caplog.at_level(
        logging.INFO, logger="src.shared_kernel.application.harness.execution_manager"
    ):
        res = await manager.execute(
            user_id=uuid4(),
            operation_type="PLAN_CREATION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash-medium",
            thinking_level="MEDIUM",
            workflow_type=WorkflowType.PLAN_CREATION,
            step_name="STEP_TEST",
        )

    assert len(seen_timeouts) == 2
    assert seen_timeouts[0][0] is not None and 11.5 <= seen_timeouts[0][0] <= 12.0
    assert seen_timeouts[1][0] is not None and seen_timeouts[1][0] < seen_timeouts[0][0]
    assert res.thinking_tokens == 22  # 4 + 18
    assert res.completion_tokens == 30  # 12 + max(10, 18)
    assert quota.committed_kwargs[0]["completion_tokens"] == 30
    step_out = wf_repo.steps[-1].output_payload
    assert step_out["prompt_tokens"] == 35
    assert step_out["output_tokens"] == 30
    assert step_out["completion_tokens"] == 30
    assert step_out["thinking_tokens"] == 22
    completed_logs = [rec for rec in caplog.records if rec.msg == "ai_execution_completed"]
    assert len(completed_logs) == 1
    assert getattr(completed_logs[0], "thinking_tokens", None) == 22
    assert getattr(completed_logs[0], "actual_model_id", None) == "gemini-3.8-flash-medium"

    # Also verify tool_call_timeout_seconds is passed when tools are present
    seen_timeouts.clear()
    tool_decl = LLMToolDeclarationDTO(name="t", description="d", parameters_schema={})
    await manager.execute(
        user_id=uuid4(),
        operation_type="TASK_DECOMPOSITION",
        system_prompt="sys",
        user_prompt="usr",
        response_schema=_Output,
        tools=[tool_decl],
        tool_executor=lambda _n, _a: asyncio.sleep(0, result={}),
        max_tool_calls=1,
        model_name="gemini-3.8-flash-medium",
        thinking_level="MEDIUM",
    )
    assert seen_timeouts[0][1] == 5.0


@pytest.mark.asyncio
async def test_execution_manager_requires_explicit_thinking_level_or_prompt_template() -> None:
    """AIExecutionManager fails fast without reserving quota if thinking_level is missing everywhere."""

    class _TrackingProvider:
        def __init__(self) -> None:
            self.seen_levels: list[str | None] = []

        async def generate_structured(self, **kwargs: Any) -> LLMGenerationResult:
            self.seen_levels.append(kwargs.get("thinking_level"))
            return LLMGenerationResult(
                payload={"answer": "ok"},
                prompt_tokens=5,
                output_tokens=5,
                model_id="gemini-3.8-flash-high",
            )

        async def stream_structured(self, **kwargs: object) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    class _CheckingQuota(_Quota):
        def __init__(self) -> None:
            super().__init__()
            self.reserved = 0

        async def reserve_quota(self, user_id: UUID, **kwargs: object) -> UUID:
            self.reserved += 1
            return await super().reserve_quota(user_id, **kwargs)

    quota = _CheckingQuota()
    provider = _TrackingProvider()
    manager = AIExecutionManager(provider=provider, quota=quota, max_retries=0)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="AI_MODEL_SELECTION_ERROR"):
        await manager.execute(
            user_id=uuid4(),
            operation_type="PLAN_CREATION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            thinking_level=None,
            prompt_template=_prompt("1.0.0"),
        )
    assert quota.reserved == 0
    assert provider.seen_levels == []

    # Resolves from prompt_template.thinking_level when present
    tpl_with_level = replace(_prompt("1.0.0"), thinking_level="HIGH")
    res = await manager.execute(
        user_id=uuid4(),
        operation_type="PLAN_CREATION",
        system_prompt="sys",
        user_prompt="usr",
        response_schema=_Output,
        thinking_level="",
        prompt_template=tpl_with_level,
    )
    assert res.value == _Output(answer="ok")
    assert provider.seen_levels == ["HIGH"]
    assert quota.reserved == 1
    assert quota.committed == 1


@pytest.mark.asyncio
async def test_execution_manager_records_positive_latency_ms_on_success_and_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Stage 1: AIExecutionManager records latency_ms > 0 on both success and failure/timeout (execute & execute_stream)."""
    import logging

    from src.shared_kernel.application.llm_port import (
        LocalQueueTimeoutError,
        UpstreamRequestTimeoutError,
    )

    class _UsageRecordingQuota(_Quota):
        def __init__(self) -> None:
            super().__init__()
            self.usage_records: list[dict[str, Any]] = []

        async def record_attempt_usage(self, **kwargs: Any) -> None:
            self.usage_records.append(dict(kwargs))

    class _DelayedProvider:
        def __init__(self, outcome: Exception | dict[str, Any]) -> None:
            self._outcome = outcome

        async def generate_structured(self, **kwargs: Any) -> LLMGenerationResult:
            del kwargs
            await asyncio.sleep(0.01)
            if isinstance(self._outcome, Exception):
                raise self._outcome
            return LLMGenerationResult(
                payload=self._outcome,
                prompt_tokens=12,
                output_tokens=8,
                model_id="gemini-3.8-flash-low",
            )

        async def stream_structured(self, **kwargs: Any) -> AsyncIterator[str]:
            del kwargs
            await asyncio.sleep(0.01)
            if isinstance(self._outcome, Exception):
                raise self._outcome
            yield '{"answer": "streamed"}'

    # 1. Success path (execute)
    quota_ok = _UsageRecordingQuota()
    mgr_ok = AIExecutionManager(
        provider=_DelayedProvider({"answer": "ok"}),  # type: ignore[arg-type]
        quota=quota_ok,
        max_retries=0,
        timeout_seconds=10.0,
    )
    with caplog.at_level(
        logging.INFO, logger="src.shared_kernel.application.harness.execution_manager"
    ):
        await mgr_ok.execute(
            user_id=uuid4(),
            operation_type="TASK_DECOMPOSITION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="gemini-3.8-flash-low",
            thinking_level="LOW",
        )
    assert len(quota_ok.usage_records) == 1
    assert quota_ok.usage_records[0]["status"] == "SUCCESS"
    assert quota_ok.usage_records[0]["latency_ms"] >= 1
    completed_logs = [r for r in caplog.records if r.msg == "ai_execution_completed"]
    assert completed_logs
    assert getattr(completed_logs[-1], "latency_ms", 0) >= 1
    assert getattr(completed_logs[-1], "prompt_bytes", 0) == len(b"sys") + len(b"usr")
    assert getattr(completed_logs[-1], "timeout_granted_s", 0.0) > 0.0

    # 2. Failure/timeout path (execute) preserves LocalQueueTimeoutError category
    quota_fail = _UsageRecordingQuota()
    mgr_fail = AIExecutionManager(
        provider=_DelayedProvider(LocalQueueTimeoutError("queue full")),  # type: ignore[arg-type]
        quota=quota_fail,
        max_retries=0,
        timeout_seconds=10.0,
    )
    caplog.clear()
    with caplog.at_level(
        logging.WARNING, logger="src.shared_kernel.application.harness.execution_manager"
    ):
        with pytest.raises(LocalQueueTimeoutError):
            await mgr_fail.execute(
                user_id=uuid4(),
                operation_type="TASK_DECOMPOSITION",
                system_prompt="sys",
                user_prompt="usr",
                response_schema=_Output,
                model_name="gemini-3.8-flash-low",
                thinking_level="LOW",
            )
    assert len(quota_fail.usage_records) >= 1
    assert all(rec["latency_ms"] >= 1 for rec in quota_fail.usage_records)
    assert all(rec["status"] == "TIMEOUT" for rec in quota_fail.usage_records)
    failed_logs = [r for r in caplog.records if r.msg == "ai_execution_failed"]
    assert len(failed_logs) == 1
    assert getattr(failed_logs[0], "error_category", None) == "LOCAL_QUEUE_TIMEOUT"
    assert getattr(failed_logs[0], "latency_ms", 0) >= 1

    # 3. Streaming success + failure/timeout paths
    quota_stream_ok = _UsageRecordingQuota()
    mgr_stream_ok = AIExecutionManager(
        provider=_DelayedProvider({"answer": "streamed"}),  # type: ignore[arg-type]
        quota=quota_stream_ok,
        max_retries=0,
        timeout_seconds=10.0,
    )
    await mgr_stream_ok.execute_stream(
        user_id=uuid4(),
        operation_type="MILESTONE_GENERATION",
        system_prompt="sys",
        user_prompt="usr",
        response_schema=_Output,
        model_name="gemini-3.8-flash-low",
        thinking_level="LOW",
    )
    assert len(quota_stream_ok.usage_records) == 1
    assert quota_stream_ok.usage_records[0]["latency_ms"] >= 1

    quota_stream_fail = _UsageRecordingQuota()
    mgr_stream_fail = AIExecutionManager(
        provider=_DelayedProvider(UpstreamRequestTimeoutError("upstream hung")),  # type: ignore[arg-type]
        quota=quota_stream_fail,
        max_retries=0,
        timeout_seconds=10.0,
    )
    caplog.clear()
    with caplog.at_level(
        logging.WARNING, logger="src.shared_kernel.application.harness.execution_manager"
    ):
        with pytest.raises(UpstreamRequestTimeoutError):
            await mgr_stream_fail.execute_stream(
                user_id=uuid4(),
                operation_type="MILESTONE_GENERATION",
                system_prompt="sys",
                user_prompt="usr",
                response_schema=_Output,
                model_name="gemini-3.8-flash-low",
                thinking_level="LOW",
            )
    assert len(quota_stream_fail.usage_records) == 1
    assert quota_stream_fail.usage_records[0]["latency_ms"] >= 1
    assert quota_stream_fail.usage_records[0]["status"] == "TIMEOUT"
    stream_failed_logs = [r for r in caplog.records if r.msg == "ai_stream_execution_failed"]
    assert len(stream_failed_logs) == 1
    assert getattr(stream_failed_logs[0], "error_category", None) == "UPSTREAM_REQUEST_TIMEOUT"
    assert getattr(stream_failed_logs[0], "latency_ms", 0) >= 1


@pytest.mark.asyncio
async def test_execution_manager_skips_timeout_retry_when_remaining_below_floor() -> None:
    """Stage 1: TIMEOUT is not retried when remaining budget falls below min_retry_remaining_seconds."""
    quota = _Quota()
    provider = _Provider([TimeoutError("slow upstream"), {"answer": "should_not_run"}])
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        timeout_seconds=2.0,
        max_retries=2,
        min_retry_remaining_seconds=5.0,
        sleep=lambda _delay: asyncio.sleep(0),
    )

    with pytest.raises(TimeoutError):
        await manager.execute(
            user_id=uuid4(),
            operation_type="TASK_DECOMPOSITION",
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            model_name="mock",
            thinking_level="LOW",
        )

    assert provider.calls == 1
    assert quota.committed == 0
    assert len(quota.released) == 1


@pytest.mark.asyncio
async def test_litellm_adapter_non_streaming_ttft_unavailable_and_timeout_category_distinction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Stage 1: Non-streaming reports ttft_ms=None/unavailable_non_streaming; queue vs upstream timeout categories are distinct."""
    from types import SimpleNamespace

    import structlog.testing
    from google import genai

    from src.shared_kernel.application.llm_port import (
        LocalQueueTimeoutError,
        UpstreamRequestTimeoutError,
    )
    from src.shared_kernel.infrastructure.external_ai.litellm_adapter import (
        LiteLLMAdapter,
        clear_google_genai_client_cache,
    )

    clear_google_genai_client_cache()

    class _FakeUpstreamHeaderModels:
        async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
            del model, contents, config
            await asyncio.sleep(0.01)
            return SimpleNamespace(
                model_version="gemini-3.8-flash-low-001",
                provider_ttft_ms=12.5,
                connect_ms=3.2,
                usage_metadata=SimpleNamespace(
                    prompt_token_count=10,
                    candidates_token_count=10,
                    thoughts_token_count=0,
                ),
                text='{"answer": "ok"}',
            )

    monkeypatch.delenv("RUNNING_IN_DOCKER", raising=False)
    monkeypatch.setattr(
        genai,
        "Client",
        lambda **kwargs: SimpleNamespace(aio=SimpleNamespace(models=_FakeUpstreamHeaderModels())),
    )

    adapter = LiteLLMAdapter()
    adapter._settings = SimpleNamespace(  # type: ignore[assignment]
        llm_provider="gemini",
        llm_thinking_control="model_suffix",
        llm_model="gemini-3.8-flash-medium",
        llm_model_low="gemini-3.8-flash-low",
        llm_model_medium="gemini-3.8-flash-medium",
        llm_model_high="gemini-3.8-flash-high",
        llm_api_key="real-test-key",
        llm_base_url="http://127.0.0.1:8045",
        llm_thinking_level="LOW",
        llm_schema_enforced_by_gateway=False,
        ai_hard_timeout_seconds=60.0,
        ai_max_concurrent_llm_requests=1,
    )

    # A. Upstream exposes provider_ttft_ms + connect_ms -> upstream_header
    with structlog.testing.capture_logs() as cap_logs:
        res = await adapter.generate_structured(
            system_prompt="sys",
            user_prompt="usr",
            response_schema=_Output,
            thinking_level="LOW",
        )
    assert res.ttft_ms == 12.5
    assert res.ttft_source == "upstream_header"
    assert res.connect_ms == 3.2
    assert res.connect_source == "upstream_header"
    telemetry = [e for e in cap_logs if e.get("event") == "llm_latency_telemetry"]
    assert len(telemetry) == 1
    assert telemetry[0]["ttft_source"] == "upstream_header"
    assert telemetry[0]["connect_source"] == "upstream_header"

    # B. Upstream hangs -> UpstreamRequestTimeoutError + telemetry log with outcome=timeout
    clear_google_genai_client_cache()

    class _SlowUpstreamModels:
        async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
            del model, contents, config
            await asyncio.sleep(0.2)
            return SimpleNamespace(text='{"answer": "late"}')

    monkeypatch.setattr(
        genai,
        "Client",
        lambda **kwargs: SimpleNamespace(aio=SimpleNamespace(models=_SlowUpstreamModels())),
    )

    with structlog.testing.capture_logs() as cap_logs_up:
        with pytest.raises(UpstreamRequestTimeoutError) as up_exc:
            await adapter.generate_structured(
                system_prompt="sys",
                user_prompt="usr",
                response_schema=_Output,
                thinking_level="LOW",
                timeout_seconds=0.03,
            )
    assert isinstance(up_exc.value, TimeoutError)
    assert up_exc.value.error_category == "UPSTREAM_REQUEST_TIMEOUT"
    up_telemetry = [e for e in cap_logs_up if e.get("event") == "llm_latency_telemetry"]
    assert len(up_telemetry) == 1
    assert up_telemetry[0]["outcome"] == "timeout"
    assert up_telemetry[0]["error_category"] == "UPSTREAM_REQUEST_TIMEOUT"
    assert up_telemetry[0]["request_elapsed_ms"] > 0.0

    # C. Semaphore saturated -> LocalQueueTimeoutError + telemetry log with LOCAL_QUEUE_TIMEOUT
    loop = asyncio.get_running_loop()
    sem = adapter._get_outbound_semaphore(loop)
    await sem.acquire()
    try:
        with structlog.testing.capture_logs() as cap_logs_q:
            with pytest.raises(LocalQueueTimeoutError) as q_exc:
                await adapter.generate_structured(
                    system_prompt="sys",
                    user_prompt="usr",
                    response_schema=_Output,
                    thinking_level="LOW",
                    timeout_seconds=0.03,
                )
    finally:
        sem.release()

    assert isinstance(q_exc.value, TimeoutError)
    assert q_exc.value.error_category == "LOCAL_QUEUE_TIMEOUT"
    q_telemetry = [e for e in cap_logs_q if e.get("event") == "llm_latency_telemetry"]
    assert len(q_telemetry) == 1
    assert q_telemetry[0]["outcome"] == "timeout"
    assert q_telemetry[0]["error_category"] == "LOCAL_QUEUE_TIMEOUT"
    assert q_telemetry[0]["queue_wait_ms"] > 0.0


def test_stage1_config_defaults_and_validators() -> None:
    from src.shared_kernel.config import Settings

    cfg = Settings(_env_file=None)  # type: ignore[call-arg]
    assert cfg.ai_sse_pipeline_timeout_seconds == 60.0
    assert cfg.ai_task_decomposer_timeout_seconds == 36.0
    assert cfg.ai_prefetch_budget_seconds == 8.0
    assert cfg.ai_grounded_min_remaining_to_dispatch_seconds == 2.0
    assert cfg.ai_grounded_resource_per_query_timeout_seconds == 3.5
    assert cfg.ai_grounded_resource_max_calls_per_job == 20
    assert cfg.ai_grounded_resource_max_concurrency == 6
    assert cfg.ai_grounded_circuit_failure_threshold == 3
    assert cfg.ai_grounded_circuit_open_seconds == 60
    assert cfg.ai_min_wave_llm_budget_seconds == 20.0
    assert cfg.ai_max_tasks_per_subjob == 10
    assert cfg.ai_max_milestone_minutes_per_subjob == 900
    assert cfg.ai_decomposer_prompt_resource_cap == 10
    assert cfg.ai_grounded_cache_ttl_seconds == 86_400

    with pytest.raises(ValueError, match="ai_prefetch_budget_seconds"):
        Settings(_env_file=None, ai_prefetch_budget_seconds=0.0)  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="ai_grounded_resource_max_calls_per_job"):
        Settings(_env_file=None, ai_grounded_resource_max_calls_per_job=0)  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="ai_max_tasks_per_subjob"):
        Settings(_env_file=None, ai_max_tasks_per_subjob=0)  # type: ignore[call-arg]


class _StallingProvider(_Provider):
    """The first `stalled` calls never answer; later ones answer at once."""

    def __init__(self, stalled: int) -> None:
        super().__init__([])
        self.stalled = stalled
        self.cancelled = 0

    async def generate_structured(
        self, *args: object, **kwargs: object
    ) -> tuple[dict[str, Any], int, int]:
        del args, kwargs
        self.calls += 1
        if self.calls <= self.stalled:
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                self.cancelled += 1
                raise
        return {"answer": "ok"}, 10, 4


class _UsageQuota(_Quota):
    def __init__(self) -> None:
        super().__init__()
        self.usage: list[dict[str, Any]] = []

    async def record_attempt_usage(self, **kwargs: Any) -> None:
        self.usage.append(kwargs)


async def _run_hedged(
    provider: _Provider, quota: _Quota, budget: HedgeBudget, *, hedge_after: float = 0.05
) -> Any:
    manager = AIExecutionManager(
        provider=provider,
        quota=quota,
        timeout_seconds=0.4,
        max_retries=1,
        sleep=lambda _delay: asyncio.sleep(0),
        hedge_after_seconds=hedge_after,
        hedge_budget=budget,
    )
    return await manager.execute(
        user_id=uuid4(),
        operation_type="TASK_DECOMPOSITION",
        system_prompt="sys",
        user_prompt="usr",
        response_schema=_Output,
        model_name="mock",
        thinking_level="LOW",
    )


@pytest.mark.asyncio
async def test_stalled_call_is_rescued_by_one_duplicate() -> None:
    """P21, UAT round 1: one hung call used the whole budget, so the retry never ran."""
    provider, quota = _StallingProvider(stalled=1), _UsageQuota()
    result = await _run_hedged(provider, quota, HedgeBudget(1))

    assert result.value.answer == "ok"
    assert (provider.calls, provider.cancelled) == (2, 1)
    assert quota.committed == 1
    assert [(u["status"], u["error_code"]) for u in quota.usage] == [
        ("FAILED", "HEDGE_SUPERSEDED"),
        ("SUCCESS", None),
    ]
    assert len({u["idempotency_key"] for u in quota.usage}) == 2


@pytest.mark.asyncio
async def test_hedging_stops_when_the_job_budget_is_spent() -> None:
    provider, quota = _StallingProvider(stalled=9), _UsageQuota()
    with pytest.raises(TimeoutError):
        await _run_hedged(provider, quota, HedgeBudget(0))
    assert (provider.calls, provider.cancelled) == (1, 1)


@pytest.mark.asyncio
async def test_two_stalled_calls_still_time_out_and_release_quota() -> None:
    provider, quota = _StallingProvider(stalled=9), _UsageQuota()
    with pytest.raises(TimeoutError):
        await _run_hedged(provider, quota, HedgeBudget(4))
    assert (provider.calls, provider.cancelled) == (2, 2)
    assert quota.committed == 0
    assert len(quota.released) == 1


@pytest.mark.asyncio
async def test_fast_answers_and_fast_errors_are_not_duplicated() -> None:
    fast = _Provider([{"answer": "ok"}])
    await _run_hedged(fast, _UsageQuota(), HedgeBudget(4))
    assert fast.calls == 1

    rejected = _Provider([PermissionError("no access")])
    with pytest.raises(PermissionError):
        await _run_hedged(rejected, _UsageQuota(), HedgeBudget(4))
    assert rejected.calls == 1

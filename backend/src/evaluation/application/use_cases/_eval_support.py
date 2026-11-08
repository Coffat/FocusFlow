"""Shared helpers for Evaluation AI use cases (Prove Mode, periodic reviews)."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from src.shared_kernel.application.harness.models import (
    WorkflowRun,
    WorkflowStatus,
    WorkflowStepExecution,
    WorkflowStepStatus,
    WorkflowType,
)
from src.shared_kernel.application.harness.workflow_port import WorkflowRepositoryPort
from src.shared_kernel.application.llm_port import SchemaMismatchError
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.domain.base import generate_uuid7

# Exceptions an AI execution may raise that must degrade gracefully instead of failing a request.
AI_RECOVERABLE_ERRORS: tuple[type[Exception], ...] = (
    TimeoutError,
    ValidationError,
    json.JSONDecodeError,
    PermissionError,
    ValueError,
    RuntimeError,
    OSError,
)


def classify_ai_failure_reason(exc: Exception, prefix: str) -> str:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return f"{prefix}_TIMEOUT"
    if isinstance(exc, (ValidationError, json.JSONDecodeError, SchemaMismatchError)):
        return f"{prefix}_SCHEMA_ERROR"
    if isinstance(exc, PermissionError):
        return f"{prefix}_PERMISSION_ERROR"
    return f"{prefix}_EXECUTION_ERROR"


async def close_read_transaction(uow: AsyncUnitOfWork) -> None:
    close_fn = getattr(uow, "close", None)
    if callable(close_fn):
        await close_fn()
        return
    rollback_fn = getattr(uow, "rollback", None)
    if callable(rollback_fn):
        await rollback_fn()


async def record_eval_workflow(
    workflow_repo: WorkflowRepositoryPort | None,
    *,
    user_id: UUID,
    workflow_type: WorkflowType,
    step_name: str,
    roadmap_id: UUID | None = None,
    input_summary: dict[str, Any] | None = None,
    output_payload: dict[str, Any] | None = None,
    step_status: WorkflowStepStatus = WorkflowStepStatus.COMPLETED,
    error_detail: str | None = None,
) -> None:
    if workflow_repo is None:
        return
    now = datetime.now(UTC)
    run = WorkflowRun(
        id=generate_uuid7(),
        user_id=user_id,
        roadmap_id=roadmap_id,
        workflow_type=workflow_type,
        current_step=step_name,
        status=(
            WorkflowStatus.FAILED
            if step_status is WorkflowStepStatus.FAILED
            else WorkflowStatus.COMPLETED
        ),
        context_snapshot=dict(input_summary or {}),
        error_detail=error_detail,
        started_at=now,
        completed_at=now,
    )
    await workflow_repo.add_run(run)
    await workflow_repo.add_step(
        WorkflowStepExecution(
            id=generate_uuid7(),
            workflow_run_id=run.id,
            step_name=step_name,
            step_order=1,
            status=step_status,
            input_summary=dict(input_summary or {}),
            output_payload=dict(output_payload or {}),
            retry_count=0,
            started_at=now,
            completed_at=now,
        )
    )

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM, ProcessedEventORM
from src.shared_kernel.infrastructure.workflow.models import (
    WorkflowRunORM,
    WorkflowStepExecutionORM,
)

_CLARIFICATION_KEYS: frozenset[str] = frozenset(
    {
        "clarification_answers",
        "clarification_context",
        "raw_answers",
        "raw_input",
        "user_input",
        "prompt_text",
        "user_prompt",
        "goal_description",
        "raw_description",
    }
)


def scrub_clarification_mapping(data: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Recursively scrub free-text clarification/prompt keys from a JSON dict."""
    changed = False
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if key in _CLARIFICATION_KEYS:
            if value not in (None, "", [], {}):
                changed = True
            continue
        if isinstance(value, dict):
            nested, nested_changed = scrub_clarification_mapping(value)
            cleaned[key] = nested
            changed = changed or nested_changed
        else:
            cleaned[key] = value
    return cleaned, changed


async def scrub_workflow_data_for_user(session: AsyncSession, user_id: UUID) -> int:
    """Anonymize workflow run & step payloads for a deleted account (PDPL)."""
    run_ids_stmt = select(WorkflowRunORM.id).where(WorkflowRunORM.user_id == user_id)
    run_ids = list((await session.execute(run_ids_stmt)).scalars().all())
    if not run_ids:
        return 0
    await session.execute(
        update(WorkflowStepExecutionORM)
        .where(WorkflowStepExecutionORM.workflow_run_id.in_(run_ids))
        .values(input_summary={}, output_payload={})
    )
    await session.execute(
        update(WorkflowRunORM)
        .where(WorkflowRunORM.user_id == user_id)
        .values(context_snapshot={}, error_detail=None)
    )
    await session.flush()
    return len(run_ids)


async def purge_expired_workflow_runs(
    session: AsyncSession, *, cutoff: datetime, batch_size: int = 500
) -> int:
    """Delete expired workflow_step_executions then workflow_runs in FK-safe batches."""
    run_ids_stmt = (
        select(WorkflowRunORM.id)
        .where(WorkflowRunORM.updated_at < cutoff)
        .order_by(WorkflowRunORM.updated_at.asc())
        .limit(max(1, min(batch_size, 2000)))
    )
    run_ids = list((await session.execute(run_ids_stmt)).scalars().all())
    if not run_ids:
        return 0
    await session.execute(
        delete(WorkflowStepExecutionORM).where(
            WorkflowStepExecutionORM.workflow_run_id.in_(run_ids)
        )
    )
    await session.execute(delete(WorkflowRunORM).where(WorkflowRunORM.id.in_(run_ids)))
    await session.flush()
    return len(run_ids)


async def scrub_expired_workflow_clarifications(
    session: AsyncSession, *, cutoff: datetime, batch_size: int = 200
) -> int:
    """Strip raw clarification text from workflow runs older than cutoff."""
    stmt = (
        select(WorkflowRunORM)
        .where(WorkflowRunORM.created_at < cutoff)
        .order_by(WorkflowRunORM.created_at.asc())
        .limit(max(1, min(batch_size, 1000)))
    )
    rows = list((await session.execute(stmt)).scalars().all())
    scrubbed = 0
    for row in rows:
        if isinstance(row.context_snapshot, dict) and row.context_snapshot:
            cleaned, changed = scrub_clarification_mapping(row.context_snapshot)
            if changed:
                row.context_snapshot = cleaned
                scrubbed += 1
    if scrubbed:
        await session.flush()
    return scrubbed


async def purge_expired_processed_outbox_events(
    session: AsyncSession, *, cutoff: datetime, batch_size: int = 500
) -> int:
    """Delete PUBLISHED outbox_events (and cascading processed_events) older than cutoff."""
    event_ids_stmt = (
        select(OutboxEventORM.id)
        .where(
            OutboxEventORM.status == "PUBLISHED",
            OutboxEventORM.published_at.is_not(None),
            OutboxEventORM.published_at < cutoff,
        )
        .order_by(OutboxEventORM.published_at.asc())
        .limit(max(1, min(batch_size, 2000)))
    )
    event_ids = list((await session.execute(event_ids_stmt)).scalars().all())
    if not event_ids:
        return 0
    await session.execute(
        delete(ProcessedEventORM).where(ProcessedEventORM.event_id.in_(event_ids))
    )
    await session.execute(delete(OutboxEventORM).where(OutboxEventORM.id.in_(event_ids)))
    await session.flush()
    return len(event_ids)

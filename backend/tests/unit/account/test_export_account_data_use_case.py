from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from src.account.application.use_cases.profile.export_account_data_use_case import (
    ExportAccountDataUseCase,
)


def _build(user: object | None) -> tuple[ExportAccountDataUseCase, AsyncMock, MagicMock]:
    user_repo = AsyncMock()
    user_repo.find_by_id.return_value = user
    profile_repo = AsyncMock()
    profile_repo.get_by_user_id.return_value = None
    memory_repo = AsyncMock()
    memory_repo.list_active.return_value = []
    availability_repo = AsyncMock()
    availability_repo.get_by_user_id.return_value = None
    planning = AsyncMock()
    planning.get_user_roadmaps_context.return_value = []
    dashboard = AsyncMock()
    dashboard.get_analytics_summary.return_value = SimpleNamespace(
        total_focused_hours=0.0,
        weekly_study_hours=0.0,
        task_completion_rate=0.0,
        plan_adherence_rate=0.0,
        completed_tasks_count=0,
        total_tasks_count=0,
        active_streak_days=0,
        average_focus_score=0.0,
    )
    dashboard.get_user_export_sessions.return_value = (0, [])
    dashboard.get_user_export_tasks.return_value = (0, [])
    audit_repo = AsyncMock()
    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=None)
    uow.commit = AsyncMock()
    use_case = ExportAccountDataUseCase(
        user_repo=user_repo,
        learner_profile_repo=profile_repo,
        learner_memory_repo=memory_repo,
        availability_repo=availability_repo,
        planning_bridge=planning,
        execution_dashboard_port=dashboard,
        uow=uow,
        audit_log_repo=audit_repo,
    )
    return use_case, audit_repo, uow


def _user() -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        email="export@focusflow.vn",
        full_name="Export Learner",
        timezone="UTC",
        role="LEARNER",
        tier="FREE",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_export_writes_audit_row_without_pii() -> None:
    user = _user()
    use_case, audit_repo, uow = _build(user)

    await use_case.execute(user.id)

    audit_repo.append.assert_awaited_once()
    row = audit_repo.append.await_args.kwargs
    assert row["action"] == "USER_DATA_EXPORTED"
    assert row["actor_user_id"] == row["target_user_id"] == user.id
    assert user.email not in str(row)
    assert user.full_name not in str(row)
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_export_returns_no_data_when_audit_fails() -> None:
    user = _user()
    use_case, audit_repo, uow = _build(user)
    audit_repo.append.side_effect = RuntimeError("audit store down")

    with pytest.raises(RuntimeError, match="audit store down"):
        await use_case.execute(user.id)

    uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_export_of_unknown_user_is_not_audited() -> None:
    use_case, audit_repo, _uow = _build(None)

    with pytest.raises(ValueError, match="User not found"):
        await use_case.execute(uuid4())

    audit_repo.append.assert_not_awaited()

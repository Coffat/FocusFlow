from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from src.planning.infrastructure.adapters.grounded_resource_discovery import (
    NoOpGroundedResourceDiscoveryAdapter,
)
from src.planning.presentation.deps import get_grounded_resource_discovery


@pytest.mark.asyncio
async def test_h1_taskiq_schedule_proposal_wires_real_grounded_resource_discovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """H1: Taskiq execute_ai_roadmap_generation passes real GroundedResourceDiscoveryPort, not Depends/None."""
    from contextlib import asynccontextmanager

    from uuid6 import uuid7

    from src.planning.application.services.learning_resource_discovery import (
        GroundedResourceDiscoveryPort,
    )
    from src.planning.presentation import tasks as planning_tasks
    from src.shared_kernel.infrastructure.worker import broker as broker_mod

    captured_kwargs: dict[str, Any] = {}

    class _FakeProposalUC:
        async def execute(self, **kwargs: Any) -> None:
            captured_kwargs["execute_args"] = kwargs

    def _spy_get_proposal_uc(**kwargs: Any) -> _FakeProposalUC:
        captured_kwargs["factory_kwargs"] = kwargs
        return _FakeProposalUC()

    @asynccontextmanager
    async def _fake_session_factory() -> Any:
        yield SimpleNamespace(rollback=AsyncMock())

    custom_discovery = NoOpGroundedResourceDiscoveryAdapter()
    monkeypatch.setattr(planning_tasks, "async_session_factory", _fake_session_factory)
    monkeypatch.setattr(
        planning_tasks,
        "get_execute_schedule_proposal_generation_use_case",
        _spy_get_proposal_uc,
    )
    # Stub lightweight session-based builders so no real DB session is needed
    for fn_name in (
        "get_planning_uow",
        "get_planning_quota_facade",
        "get_goal_repository",
        "get_roadmap_repository",
        "get_milestone_repository",
        "get_knowledge_base_repository",
        "get_planning_learner_memory_port",
        "get_knowledge_source_repository",
        "get_planning_workflow_repository",
        "get_schedule_proposal_repository",
        "get_planning_availability_query_port",
        "get_planning_learner_profile_port",
        "get_planning_execution_sync_port",
        "get_planning_user_query_port",
        "get_schedule_block_repository",
        "get_planning_calendar_connection_query_port",
    ):
        monkeypatch.setattr(
            planning_tasks, fn_name, lambda _s, _n=fn_name: SimpleNamespace(name=_n)
        )

    monkeypatch.setattr(
        broker_mod,
        "_dependency_overrides_provider",
        lambda: {get_grounded_resource_discovery: lambda: custom_discovery},
    )
    await planning_tasks.execute_ai_roadmap_generation(
        job_id=str(uuid7()),
        reservation_id=str(uuid7()),
        user_id=str(uuid7()),
        roadmap_id=str(uuid7()),
        job_type="SCHEDULE_PROPOSAL_GEN",
    )

    wired = captured_kwargs["factory_kwargs"]["grounded_resource_discovery"]
    assert wired is custom_discovery
    assert isinstance(wired, GroundedResourceDiscoveryPort)

    # Also verify without override: resolves default GroundedResourceDiscoveryPort (never Depends/None)
    monkeypatch.setattr(broker_mod, "_dependency_overrides_provider", lambda: {})
    await planning_tasks.execute_ai_roadmap_generation(
        job_id=str(uuid7()),
        reservation_id=str(uuid7()),
        user_id=str(uuid7()),
        roadmap_id=str(uuid7()),
        job_type="SCHEDULE_PROPOSAL_GEN",
    )
    default_wired = captured_kwargs["factory_kwargs"]["grounded_resource_discovery"]
    assert default_wired is not None
    assert isinstance(default_wired, GroundedResourceDiscoveryPort)

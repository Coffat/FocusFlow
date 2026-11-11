"""PostgreSQL E2E: failed Prove Mode -> REVISION_INSERT DRAFT -> learner Apply (UC-20 v2).

Guards the outcome-level contract: remediation is concrete (block in a free slot, content from the
graded mistakes), never auto-applied, never replaces the learner's full-schedule draft, and survives
as a protected REVISION task/block once applied.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select
from uuid6 import uuid7

from src.account.infrastructure.orm.availability_orm import AvailabilityORM, AvailabilitySlotORM
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import get_current_learner_id
from src.evaluation.infrastructure.orm.milestone_proof_orm import MilestoneProofORM
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.main import app
from src.planning.infrastructure.orm.planning_orm import (
    GoalORM,
    MilestoneORM,
    OfficialScheduleORM,
    RoadmapORM,
    ScheduleBlockORM,
    ScheduleProposalORM,
)
from src.shared_kernel.infrastructure.database.session import async_session_factory


@dataclass(frozen=True)
class _Seed:
    user_id: UUID
    roadmap_id: UUID
    milestone_id: UUID
    failed_proof_id: UUID
    passed_proof_id: UUID


@pytest.fixture
async def seeded() -> AsyncGenerator[_Seed, None]:
    user_id, goal_id, roadmap_id, milestone_id = uuid7(), uuid7(), uuid7(), uuid7()
    failed_proof_id, passed_proof_id = uuid7(), uuid7()
    now = datetime.now(UTC)
    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=f"revision_{user_id.hex}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Revision Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await session.flush()
        avail_id = uuid7()
        session.add(
            AvailabilityORM(
                id=avail_id,
                user_id=user_id,
                mode="MODE_B",
                calendar_integration_mode="NONE",
                min_session_minutes=15,
                daily_quotas={},
            )
        )
        await session.flush()
        session.add_all(
            [
                AvailabilitySlotORM(
                    id=uuid7(),
                    availability_id=avail_id,
                    day_of_week=dow,
                    slot_type="FIXED",
                    start_time=time(19, 0),
                    end_time=time(21, 0),
                    end_day_offset=0,
                    is_active=True,
                )
                for dow in range(7)
            ]
        )
        session.add(
            GoalORM(
                id=goal_id,
                user_id=user_id,
                title="AsyncIO",
                raw_description="Học asyncio",
                status="ACTIVE",
                prior_knowledge_level="BEGINNER",
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        session.add(
            RoadmapORM(
                id=roadmap_id,
                user_id=user_id,
                goal_id=goal_id,
                title="AsyncIO Roadmap",
                status="ACTIVE",
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        session.add(
            MilestoneORM(
                id=milestone_id,
                roadmap_id=roadmap_id,
                sequence_order=1,
                title="Event loop",
                learning_outcomes=["Giải thích event loop"],
                required_concepts=["event-loop"],
                status="IN_PROGRESS",
                created_at=now,
                updated_at=now,
            )
        )
        session.add(OfficialScheduleORM(id=uuid7(), roadmap_id=roadmap_id, activated_at=now))
        await session.flush()
        common = {
            "milestone_id": milestone_id,
            "user_id": user_id,
            "questions": [{"id": "q1", "prompt": "Q1"}],
            "question_meta": [
                {
                    "id": "q1",
                    "role": "CONCEPTUAL",
                    "concept_keys": ["event-loop"],
                    "assessment_focus": "Một thread, coroutine nhường quyền khi await",
                }
            ],
            "created_at": now,
            "submitted_at": now,
            "graded_at": now,
        }
        session.add_all(
            [
                MilestoneProofORM(
                    id=failed_proof_id,
                    status="NEEDS_REVIEW",
                    score=30,
                    question_scores=[{"question_id": "q1", "points": 12, "max_points": 40}],
                    mistake_taxonomy_json=[
                        {"question_id": "q1", "category": "CONCEPT_MISCONCEPTION"}
                    ],
                    corrective_action="Ôn lại mô hình đơn luồng.",
                    **common,
                ),
                MilestoneProofORM(id=passed_proof_id, status="PASSED", score=90, **common),
            ]
        )
        await session.commit()

    app.dependency_overrides[get_current_learner_id] = lambda: user_id
    try:
        yield _Seed(user_id, roadmap_id, milestone_id, failed_proof_id, passed_proof_id)
    finally:
        app.dependency_overrides.pop(get_current_learner_id, None)
        async with async_session_factory() as session:
            await session.execute(delete(UserORM).where(UserORM.id == user_id))
            await session.commit()


@pytest.mark.asyncio
async def test_failed_proof_to_revision_draft_to_applied_protected_block(seeded: _Seed) -> None:
    base = f"/api/v1/roadmaps/{seeded.roadmap_id}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # A passed proof is not remediable.
        not_needed = await client.post(
            f"{base}/revision-proposals", json={"proof_id": str(seeded.passed_proof_id)}
        )
        assert not_needed.status_code == 409, not_needed.text
        assert not_needed.json()["code"] == "PROOF_NOT_REMEDIABLE"

        # Foreign / unknown proof -> 404 (IDOR).
        unknown = await client.post(f"{base}/revision-proposals", json={"proof_id": str(uuid7())})
        assert unknown.status_code == 404

        created = await client.post(
            f"{base}/revision-proposals", json={"proof_id": str(seeded.failed_proof_id)}
        )
        assert created.status_code == 201, created.text
        body = created.json()
        proposal_id = body["id"]
        assert body["status"] == "DRAFT"
        data = body["proposal_data"]
        assert data["apply_mode"] == "INCREMENTAL"
        (block,) = data["schedule_blocks"]
        (task,) = data["tasks"]
        assert block["block_type"] == "REVISION"
        assert block["scheduled_duration_minutes"] == 20
        assert task["title"].startswith("Ôn tập bù: Event loop")
        assert "Viết lại định nghĩa" in task["description"]  # CONCEPT_MISCONCEPTION advice
        start = datetime.fromisoformat(block["scheduled_start"])
        local_hour = (start + timedelta(hours=7)).hour
        assert 19 <= local_hour < 21  # inside the learner's availability window

        # Nothing written to the official schedule before Apply (BUSR-02).
        async with async_session_factory() as session:
            assert (
                await session.execute(
                    select(TaskORM).where(TaskORM.roadmap_id == seeded.roadmap_id)
                )
            ).first() is None

        # The revision draft does not occupy the roadmap's "current" full-schedule draft slot.
        current = await client.get(f"{base}/proposals/current")
        assert current.status_code in (200, 404)
        if current.status_code == 200 and current.json():
            assert current.json().get("id") != proposal_id

        applied = await client.post(f"{base}/proposals/{proposal_id}/apply", json={})
        assert applied.status_code == 200, applied.text
        assert applied.json()["inserted_tasks_count"] == 1
        assert applied.json()["replaced_tasks_count"] == 0

        again = await client.post(f"{base}/proposals/{proposal_id}/apply", json={})
        assert again.status_code == 200
        assert again.json()["inserted_tasks_count"] == 0

    async with async_session_factory() as session:
        task_row = (
            await session.execute(select(TaskORM).where(TaskORM.roadmap_id == seeded.roadmap_id))
        ).scalar_one()
        assert task_row.task_kind == "REVISION"
        assert task_row.milestone_id == seeded.milestone_id
        block_row = (
            await session.execute(
                select(ScheduleBlockORM).where(ScheduleBlockORM.roadmap_id == seeded.roadmap_id)
            )
        ).scalar_one()
        assert block_row.block_type == "REVISION"
        assert block_row.is_protected is True
        assert block_row.block_date >= date.today() - timedelta(days=1)
        proposal_row = await session.get(ScheduleProposalORM, UUID(proposal_id))
        assert proposal_row is not None and proposal_row.status == "APPLIED"

"""What-if, Reset Ritual and micro-stepping against a real PostgreSQL schema."""

from __future__ import annotations

from collections import Counter
from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, select, update
from uuid6 import uuid7

from src.account.infrastructure.orm.availability_orm import AvailabilityORM, AvailabilitySlotORM
from src.account.infrastructure.orm.user_orm import (
    AIQuotaORM,
    AIUsageLogORM,
    LearnerProfileORM,
    UserORM,
)
from src.account.presentation.deps import get_current_learner_id
from src.execution.infrastructure.orm.task_orm import TaskDependencyORM, TaskORM
from src.execution.presentation.deps import get_execution_llm_provider
from src.main import app
from src.planning.infrastructure.orm.planning_orm import RoadmapORM, ScheduleBlockORM
from src.planning.presentation.deps import get_llm_provider
from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM
from src.shared_kernel.infrastructure.sse import default_in_memory_sse_job_store
from tests.helpers.llm_stubs import StubLLMAdapter

CONFIRM = {
    "confirm_warnings": True,
    "confirm_partial_schedule": True,
    "confirm_soft_overflow": True,
}
GENTLE_RESCOPE: dict[str, Any] = {
    "ramp_up_load_percent": 100,
    "session_minutes": 30,
    "deferred_milestone_orders": [2],
    "plan_title": "Quay lại thật nhẹ nhàng",
    "rationale": "Bạn đã nghỉ một thời gian, nên tuần đầu chỉ cần những buổi học ngắn.",
}


@pytest.fixture
async def learner() -> AsyncGenerator[UUID, None]:
    user_id = uuid7()
    now = datetime.now(UTC)
    default_in_memory_sse_job_store.clear()
    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=f"scenario_{user_id.hex}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Scenario Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await session.flush()
        availability_id = uuid7()
        session.add_all(
            [
                AIQuotaORM(
                    id=uuid7(),
                    user_id=user_id,
                    free_credits_remaining=10,
                    paid_credits_remaining=0,
                    used_calls=0,
                    reserved_calls=0,
                    tokens_consumed=0,
                    cycle_start=now,
                    cycle_end=now + timedelta(days=30),
                ),
                LearnerProfileORM(
                    id=uuid7(),
                    user_id=user_id,
                    opt_session_minutes=60,
                    estimation_bias_beta=1.0,
                    is_cold_start=False,
                ),
                AvailabilityORM(
                    id=availability_id,
                    user_id=user_id,
                    mode="MODE_B",
                    calendar_integration_mode="NONE",
                    min_session_minutes=30,
                    daily_quotas={},
                ),
            ]
        )
        await session.flush()
        session.add_all(
            AvailabilitySlotORM(
                id=uuid7(),
                availability_id=availability_id,
                day_of_week=day,
                slot_type="FIXED",
                start_time=time(19, 0),
                end_time=time(21, 0),
                end_day_offset=0,
                is_active=True,
            )
            for day in range(7)
        )
        await session.commit()

    app.dependency_overrides.clear()
    app.dependency_overrides[get_current_learner_id] = lambda: user_id
    try:
        yield user_id
    finally:
        app.dependency_overrides.clear()
        default_in_memory_sse_job_store.clear()
        async with async_session_factory() as session:
            await session.execute(
                delete(OutboxEventORM).where(OutboxEventORM.aggregate_id == user_id)
            )
            await session.execute(delete(UserORM).where(UserORM.id == user_id))
            await session.commit()


def _llm(*responses: dict[str, Any]) -> None:
    for dependency in (get_llm_provider, get_execution_llm_provider):
        app.dependency_overrides[dependency] = lambda: StubLLMAdapter(
            canned_responses=list(responses)
        )


def _milestone(order: int, concept: str, dependencies: list[int]) -> dict[str, Any]:
    return {
        "sequence_order": order,
        "title": f"Chặng {order}",
        "description": f"Nội dung chặng {order}",
        "learning_outcomes": [f"Làm được phần {order}"],
        "completion_criteria": "Pass bài thực hành",
        "estimated_effort_minutes": 180,
        "required_concepts": [concept],
        "unverified_concepts": [],
        "dependencies": dependencies,
    }


async def _active_roadmap(client: AsyncClient) -> UUID:
    today = datetime.now(UTC).date()
    created = await client.post(
        "/api/v1/roadmaps",
        json={
            "title": "Lộ trình thử kịch bản",
            "start_date": today.isoformat(),
            "target_date": (today + timedelta(days=60)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    roadmap_id = UUID(created.json()["id"])

    concepts = ("py-syntax-variables", "py-control-flow-functions")
    _llm(
        {
            "milestones": [_milestone(1, concepts[0], []), _milestone(2, concepts[1], [1])],
            "scope_summary": "FULL_SCOPE",
            "deferred_scope": [],
        }
    )
    job = await client.post(f"/api/v1/roadmaps/{roadmap_id}/milestones/generate-jobs")
    assert "event: completed" in (await client.get(job.json()["stream_url"])).text
    approved = await client.post(f"/api/v1/roadmaps/{roadmap_id}/milestones/approve")
    assert approved.status_code == 200, approved.text
    milestones = sorted(approved.json()["milestones"], key=lambda m: m["sequence_order"])

    ids = [str(uuid7()) for _ in range(6)]
    _llm(
        {
            "tasks": [
                {
                    "task_id": task_id,
                    "milestone_id": milestones[index // 3]["id"],
                    "title": f"Bài {index + 1}",
                    "description": f"Thực hành bài {index + 1}",
                    "learning_objective": f"Hiểu bài {index + 1}",
                    "completion_criteria": "Pass bài tập",
                    "covered_outcome_ids": [f"M{index // 3 + 1}-O1"],
                    "concept_ids": [concepts[index // 3]],
                    "estimated_minutes": 60,
                }
                for index, task_id in enumerate(ids)
            ],
            "dependencies": [
                {"predecessor_id": a, "successor_id": b, "is_mandatory": True}
                for a, b in zip(ids, ids[1:], strict=False)
            ],
        }
    )
    job = await client.post(f"/api/v1/roadmaps/{roadmap_id}/proposals/generate-jobs")
    stream = await client.get(job.json()["stream_url"])
    assert "event: completed" in stream.text, stream.text
    draft = (await client.get(f"/api/v1/roadmaps/{roadmap_id}/proposals/current")).json()
    await _apply(client, roadmap_id, draft["id"])
    return roadmap_id


async def _apply(client: AsyncClient, roadmap_id: UUID, proposal_id: str) -> None:
    applied = await client.post(
        f"/api/v1/roadmaps/{roadmap_id}/proposals/{proposal_id}/apply", json=CONFIRM
    )
    assert applied.status_code == 200, applied.text


async def _open_tasks(roadmap_id: UUID) -> list[TaskORM]:
    async with async_session_factory() as session:
        rows = await session.execute(
            select(TaskORM)
            .where(TaskORM.roadmap_id == roadmap_id, TaskORM.status == "TODO")
            .order_by(TaskORM.scheduled_start)
        )
        return list(rows.scalars())


async def _credits(user_id: UUID) -> tuple[int, int]:
    async with async_session_factory() as session:
        quota = (
            await session.execute(select(AIQuotaORM).where(AIQuotaORM.user_id == user_id))
        ).scalar_one()
        return quota.free_credits_remaining, quota.reserved_calls


def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_what_if_leaves_the_schedule_alone_until_apply(learner: UUID) -> None:
    async with _client() as client:
        roadmap_id = await _active_roadmap(client)
        before = {t.id: t.scheduled_start for t in await _open_tasks(roadmap_id)}
        credits = await _credits(learner)
        new_target = datetime.now(UTC).date() + timedelta(days=45)

        simulated = await client.post(
            f"/api/v1/roadmaps/{roadmap_id}/what-if-simulations",
            json={"daily_minutes": 30, "target_date": new_target.isoformat()},
        )
        assert simulated.status_code == 201, simulated.text
        summary = simulated.json()["diff_summary"]["what_if"]
        assert summary["daily_minutes"] == 30
        per_day: Counter[str] = Counter()
        for block in simulated.json()["schedule_blocks"]:
            per_day[block["block_date"]] += block["scheduled_duration_minutes"]
        assert max(per_day.values()) <= 30
        assert len(per_day) == summary["study_days_count"]
        assert {t.id: t.scheduled_start for t in await _open_tasks(roadmap_id)} == before
        assert await _credits(learner) == credits

        await _apply(client, roadmap_id, simulated.json()["id"])
        async with async_session_factory() as session:
            last_day = await session.scalar(
                select(func.max(ScheduleBlockORM.block_date)).where(
                    ScheduleBlockORM.roadmap_id == roadmap_id,
                    ScheduleBlockORM.status == "PLANNED",
                )
            )
        assert last_day == date.fromisoformat(summary["projected_end_date"])
        detail = (await client.get(f"/api/v1/roadmaps/{roadmap_id}")).json()
        assert detail["target_date"] == new_target.isoformat()


@pytest.mark.asyncio
async def test_reset_ritual_restarts_a_dormant_roadmap_for_one_credit(learner: UUID) -> None:
    async with _client() as client:
        roadmap_id = await _active_roadmap(client)
        body = {"strategy": "RESCOPE", "disruption_category": "PLAN_OVERLOAD"}
        url = f"/api/v1/roadmaps/{roadmap_id}/reset-ritual-jobs"
        early = await client.post(url, json=body, headers={"Idempotency-Key": str(uuid7())})
        assert early.json()["code"] == "ROADMAP_NOT_DORMANT"

        long_ago = datetime.now(UTC) - timedelta(days=20)
        async with async_session_factory() as session:
            await session.execute(
                update(RoadmapORM)
                .where(RoadmapORM.id == roadmap_id)
                .values(created_at=long_ago, start_date=long_ago.date())
            )
            await session.commit()
        detail = (await client.get(f"/api/v1/roadmaps/{roadmap_id}")).json()
        assert detail["is_dormant"] is True
        assert detail["idle_days"] >= 19

        free, _ = await _credits(learner)
        _llm(GENTLE_RESCOPE)
        job = await client.post(url, json=body, headers={"Idempotency-Key": str(uuid7())})
        assert job.status_code == 202, job.text
        stream = await client.get(job.json()["stream_url"])
        assert "event: completed" in stream.text, stream.text
        assert await _credits(learner) == (free - 1, 0)

        async with async_session_factory() as session:
            logged = await session.scalars(
                select(AIUsageLogORM.action_type).where(AIUsageLogORM.user_id == learner)
            )
            assert "RESET_RITUAL" in logged.all()

        draft = (await client.get(f"/api/v1/roadmaps/{roadmap_id}/proposals/current")).json()
        facts = draft["diff_summary"]["reset"]
        assert [m["title"] for m in facts["deferred_milestones"]] == ["Chặng 2"]
        await _apply(client, roadmap_id, draft["id"])

        tasks = await _open_tasks(roadmap_id)
        assert len(tasks) == 6  # deferred work is kept, not deleted
        assert sum(t.scheduled_date is None for t in tasks) == 3
        detail = (await client.get(f"/api/v1/roadmaps/{roadmap_id}")).json()
        assert detail["reset_ritual_count"] == 1
        assert detail["is_dormant"] is False


@pytest.mark.asyncio
async def test_micro_steps_split_a_task_and_keep_the_learning_order(learner: UUID) -> None:
    async with _client() as client:
        roadmap_id = await _active_roadmap(client)
        first, second, third, *_ = await _open_tasks(roadmap_id)
        free, _ = await _credits(learner)
        steps = [
            {"title": "Đọc ví dụ mẫu", "description": "Ghi lại 3 ý.", "estimated_minutes": 15},
            {"title": "Viết bản đầu tiên", "description": "Chạy được.", "estimated_minutes": 25},
        ]
        _llm({"steps": steps, "rationale": "Bắt đầu bằng phần dễ nhất."})
        suggested = await client.post(f"/api/v1/tasks/{second.id}/micro-step-suggestions")
        assert suggested.status_code == 200, suggested.text
        assert suggested.json()["remaining_minutes"] == 20
        assert await _credits(learner) == (free - 1, 0)
        assert len(await _open_tasks(roadmap_id)) == 6  # a suggestion saves nothing

        split = await client.post(f"/api/v1/tasks/{second.id}/micro-steps", json={"steps": steps})
        assert split.status_code == 201, split.text
        step_ids = [UUID(s["id"]) for s in split.json()["steps"]]
        assert split.json()["original_task"]["estimated_minutes"] == 20

        async with async_session_factory() as session:
            rows = await session.execute(
                select(TaskDependencyORM.predecessor_id, TaskDependencyORM.successor_id).where(
                    TaskDependencyORM.roadmap_id == roadmap_id
                )
            )
            pairs = {(a, b) for a, b in rows}
            total = await session.scalar(
                select(func.sum(TaskORM.estimated_minutes)).where(
                    TaskORM.roadmap_id == roadmap_id, TaskORM.status == "TODO"
                )
            )
        chain = [first.id, *step_ids, second.id, third.id]
        assert set(zip(chain, chain[1:], strict=False)) <= pairs
        assert (first.id, second.id) not in pairs
        assert total == 360

        again = await client.post(f"/api/v1/tasks/{second.id}/micro-steps", json={"steps": steps})
        assert again.status_code in (409, 422)

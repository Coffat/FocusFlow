"""Race giữa `AvailabilityUpdatedEvent` giao trễ và bản nháp được tạo sau lần đổi giờ rảnh."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from uuid6 import uuid7

from src.account.infrastructure.orm.availability_orm import AvailabilityORM, AvailabilitySlotORM
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import get_current_learner_id
from src.main import app
from src.planning.infrastructure.orm.planning_orm import ScheduleProposalORM
from src.planning.presentation.tasks import consume_availability_updated_event
from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM


@pytest.fixture
async def learner_id() -> AsyncGenerator[UUID, None]:
    user_id = uuid7()
    availability_id = uuid7()
    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=f"avail_race_{user_id.hex}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Availability Race Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await session.flush()
        session.add(
            AvailabilityORM(
                id=availability_id,
                user_id=user_id,
                mode="MODE_B",
                calendar_integration_mode="NONE",
                min_session_minutes=30,
                daily_quotas={"monday": {"enabled": True, "quota_hours": 2.0}},
            )
        )
        await session.flush()
        session.add(
            AvailabilitySlotORM(
                id=uuid7(),
                availability_id=availability_id,
                day_of_week=0,
                slot_type="FIXED",
                start_time=time(19, 0),
                end_time=time(21, 0),
                end_day_offset=0,
                is_active=True,
            )
        )
        await session.commit()

    app.dependency_overrides.clear()
    app.dependency_overrides[get_current_learner_id] = lambda: user_id
    try:
        yield user_id
    finally:
        app.dependency_overrides.clear()
        async with async_session_factory() as session:
            await session.execute(
                delete(OutboxEventORM).where(OutboxEventORM.aggregate_id == user_id)
            )
            await session.execute(delete(UserORM).where(UserORM.id == user_id))
            await session.commit()


async def _create_manual_draft(client: AsyncClient) -> tuple[str, str]:
    today = datetime.now(UTC).date()
    monday: date = today + timedelta(days=7 - today.weekday())
    created = await client.post(
        "/api/v1/roadmaps",
        json={
            "title": "Availability race",
            "description": "Bản nháp tạo quanh thời điểm đổi giờ rảnh",
            "start_date": monday.isoformat(),
            "target_date": (monday + timedelta(days=14)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    roadmap_id = created.json()["id"]
    milestone_id = str(uuid7())
    draft = await client.post(
        f"/api/v1/roadmaps/{roadmap_id}/proposals/manual",
        json={
            "milestones": [
                {
                    "milestone_id": milestone_id,
                    "sequence_order": 1,
                    "title": "M1",
                    "description": "M1",
                }
            ],
            "tasks": [
                {
                    "task_id": str(uuid7()),
                    "milestone_id": milestone_id,
                    "title": "Task 1",
                    "estimated_minutes": 60,
                    "scheduled_date": monday.isoformat(),
                    "scheduled_start": f"{monday.isoformat()}T19:00:00+07:00",
                    "scheduled_end": f"{monday.isoformat()}T20:00:00+07:00",
                }
            ],
            "dependencies": [],
        },
    )
    assert draft.status_code == 201, draft.text
    return roadmap_id, draft.json()["id"]


async def _seed_published_event(user_id: UUID, occurred_at: datetime) -> UUID:
    event_id = uuid7()
    async with async_session_factory() as session:
        session.add(
            OutboxEventORM(
                id=event_id,
                aggregate_type="AvailabilityProfile",
                aggregate_id=user_id,
                event_type="AvailabilityUpdatedEvent",
                payload={
                    "user_id": str(user_id),
                    "availability_mode": "MODE_B",
                    "occurred_at": str(occurred_at),
                },
                status="PUBLISHED",
                published_at=datetime.now(UTC),
            )
        )
        await session.commit()
    return event_id


async def _proposal_status(proposal_id: str) -> str:
    async with async_session_factory() as session:
        row = await session.get(ScheduleProposalORM, UUID(proposal_id))
        assert row is not None
        return row.status


@pytest.mark.asyncio
async def test_late_availability_event_keeps_newer_draft_applicable(learner_id: UUID) -> None:
    occurred_at = datetime.now(UTC)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        roadmap_id, proposal_id = await _create_manual_draft(client)
        event_id = await _seed_published_event(learner_id, occurred_at)

        refreshed = await consume_availability_updated_event(
            event_id=str(event_id),
            user_id=str(learner_id),
            occurred_at=str(occurred_at),
        )
        assert refreshed == 1
        assert await _proposal_status(proposal_id) == "DRAFT"

        applied = await client.post(
            f"/api/v1/roadmaps/{roadmap_id}/proposals/{proposal_id}/apply",
            json={"confirm_soft_overflow": False},
        )
        assert applied.status_code == 200, applied.text


@pytest.mark.asyncio
@pytest.mark.parametrize("legacy_message", [False, True])
async def test_availability_event_still_discards_older_draft(
    learner_id: UUID, legacy_message: bool
) -> None:
    """Message cũ trong hàng đợi không có `occurred_at` vẫn giữ hành vi hủy toàn bộ."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        _, proposal_id = await _create_manual_draft(client)
    occurred_at = datetime.now(UTC)
    event_id = await _seed_published_event(learner_id, occurred_at)

    message = {"event_id": str(event_id), "user_id": str(learner_id)}
    if not legacy_message:
        message["occurred_at"] = str(occurred_at)
    assert await consume_availability_updated_event(**message) == 1
    assert await _proposal_status(proposal_id) == "DISCARDED"
    assert await consume_availability_updated_event(**message) == 0

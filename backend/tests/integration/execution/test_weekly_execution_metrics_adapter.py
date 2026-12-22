"""DB integration tests for WeeklyExecutionMetricsAdapter (task_type_breakdown & WoW metrics)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from sqlalchemy import delete
from uuid6 import uuid7

from src.account.infrastructure.orm import UserORM
from src.execution.infrastructure.adapters.weekly_execution_metrics_adapter import (
    WeeklyExecutionMetricsAdapter,
)
from src.execution.infrastructure.orm.session_orm import StudySessionORM
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.planning.infrastructure.orm.planning_orm import (
    GoalORM,
    MilestoneORM,
    RoadmapORM,
    ScheduleProposalORM,
)
from src.shared_kernel.infrastructure.database.session import async_session_factory


@pytest.mark.asyncio
async def test_weekly_execution_metrics_adapter_computes_task_type_breakdown_and_wow() -> None:
    """Verify real SQL aggregation for task_type_breakdown, previous_week_completed_minutes, and delta."""
    user_id: UUID = uuid7()
    period_start = date(2026, 11, 9)
    period_end = date(2026, 11, 15)

    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=f"weekly_metrics_{user_id.hex[:8]}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Weekly Metrics Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        goal = GoalORM(
            user_id=user_id,
            title="Python Backend",
            raw_description="FastAPI + SQLAlchemy",
            target_date=date(2026, 12, 31),
            status="ACTIVE",
        )
        session.add(goal)
        await session.flush()

        roadmap = RoadmapORM(
            user_id=user_id,
            goal_id=goal.id,
            title="Python Roadmap",
            status="ACTIVE",
            start_date=date(2026, 11, 1),
            target_date=date(2026, 12, 31),
        )
        session.add(roadmap)
        await session.flush()

        milestone = MilestoneORM(
            roadmap_id=roadmap.id,
            sequence_order=1,
            title="M1",
            status="IN_PROGRESS",
        )
        session.add(milestone)
        await session.flush()

        t1_id = uuid7()
        t2_id = uuid7()
        t3_id = uuid7()
        t4_id = uuid7()

        session.add(
            ScheduleProposalORM(
                roadmap_id=roadmap.id,
                user_id=user_id,
                status="APPLIED",
                applied_at=datetime(2026, 11, 2, 8, 0, tzinfo=UTC),
                proposal_data={
                    "tasks": [
                        {"task_id": str(t1_id), "title": "Read Asyncio", "task_type": "THEORY"},
                        {"task_id": str(t2_id), "title": "Build API", "task_type": "PRACTICE"},
                        {"task_id": str(t3_id), "title": "Quiz Review", "task_type": "REVIEW"},
                        {"task_id": str(t4_id), "title": "Capstone", "task_type": "PROJECT"},
                    ]
                },
            )
        )

        session.add_all(
            [
                TaskORM(
                    id=t1_id,
                    roadmap_id=roadmap.id,
                    milestone_id=milestone.id,
                    title="Read Asyncio",
                    estimated_minutes=45,
                    status="COMPLETED",
                    scheduled_date=date(2026, 11, 10),
                    completed_at=datetime(2026, 11, 10, 10, 0, tzinfo=UTC),
                ),
                TaskORM(
                    id=t2_id,
                    roadmap_id=roadmap.id,
                    milestone_id=milestone.id,
                    title="Build API",
                    estimated_minutes=90,
                    status="COMPLETED",
                    scheduled_date=date(2026, 11, 11),
                    completed_at=datetime(2026, 11, 11, 10, 0, tzinfo=UTC),
                ),
                TaskORM(
                    id=t3_id,
                    roadmap_id=roadmap.id,
                    milestone_id=milestone.id,
                    title="Quiz Review",
                    estimated_minutes=30,
                    status="COMPLETED",
                    scheduled_date=date(2026, 11, 12),
                    completed_at=datetime(2026, 11, 12, 10, 0, tzinfo=UTC),
                ),
                TaskORM(
                    id=t4_id,
                    roadmap_id=roadmap.id,
                    milestone_id=milestone.id,
                    title="Capstone",
                    estimated_minutes=120,
                    status="TODO",
                    scheduled_date=date(2026, 11, 14),
                    completed_at=None,
                ),
            ]
        )

        # Previous 7 days (2026-11-02 .. 2026-11-08): 120 completed minutes
        session.add(
            StudySessionORM(
                user_id=user_id,
                roadmap_id=roadmap.id,
                started_at=datetime(2026, 11, 5, 9, 0, tzinfo=UTC),
                ended_at=datetime(2026, 11, 5, 11, 0, tzinfo=UTC),
                planned_minutes=120,
                actual_minutes=120,
                status="COMPLETED",
                last_heartbeat_at=datetime(2026, 11, 5, 11, 0, tzinfo=UTC),
            )
        )
        # Current period (2026-11-09 .. 2026-11-15): 150 completed minutes -> +25.0% WoW
        session.add(
            StudySessionORM(
                user_id=user_id,
                roadmap_id=roadmap.id,
                started_at=datetime(2026, 11, 11, 9, 0, tzinfo=UTC),
                ended_at=datetime(2026, 11, 11, 11, 30, tzinfo=UTC),
                planned_minutes=150,
                actual_minutes=150,
                status="COMPLETED",
                last_heartbeat_at=datetime(2026, 11, 11, 11, 30, tzinfo=UTC),
            )
        )
        await session.commit()

    try:
        async with async_session_factory() as session:
            adapter = WeeklyExecutionMetricsAdapter(session)
            dto = await adapter.get_roadmap_period_metrics(
                user_id=user_id,
                roadmap_id=roadmap.id,
                period_start=period_start,
                period_end=period_end,
            )

            assert dto.completed_minutes == 150
            assert dto.previous_week_completed_minutes == 120
            assert dto.week_over_week_delta_pct == 25.0
            assert dto.completed_tasks_count == 3
            assert dto.planned_tasks_count == 4
            assert dto.overdue_tasks_count == 1
            assert dto.task_type_breakdown == {
                "THEORY": {"completed_tasks_count": 1, "completed_minutes": 45},
                "PRACTICE": {"completed_tasks_count": 1, "completed_minutes": 90},
                "REVIEW": {"completed_tasks_count": 1, "completed_minutes": 30},
                "PROJECT": {"completed_tasks_count": 0, "completed_minutes": 0},
            }
    finally:
        async with async_session_factory() as session:
            await session.execute(delete(UserORM).where(UserORM.id == user_id))
            await session.commit()


def test_previous_period_start_handles_calendar_months_and_weeks() -> None:
    from src.execution.infrastructure.adapters.weekly_execution_metrics_adapter import (
        _is_full_calendar_month,
        _previous_period_start,
    )

    # Full calendar months: exact previous calendar month start (not fixed period_days subtraction)
    assert _is_full_calendar_month(date(2026, 3, 1), date(2026, 3, 31)) is True
    assert _previous_period_start(date(2026, 3, 1), date(2026, 3, 31)) == date(2026, 2, 1)
    assert _previous_period_start(date(2024, 3, 1), date(2024, 3, 31)) == date(2024, 2, 1)
    assert _previous_period_start(date(2027, 1, 1), date(2027, 1, 31)) == date(2026, 12, 1)
    assert _previous_period_start(date(2026, 11, 1), date(2026, 11, 30)) == date(2026, 10, 1)

    # 7-day week starting on day 1 is NOT a full calendar month
    assert _is_full_calendar_month(date(2026, 11, 1), date(2026, 11, 7)) is False
    assert _previous_period_start(date(2026, 11, 1), date(2026, 11, 7)) == date(2026, 10, 25)


@pytest.mark.asyncio
async def test_weekly_execution_metrics_adapter_in_progress_overdue_and_calendar_month_prev() -> (
    None
):
    """In-progress period must not count today/future tasks as overdue; full calendar month compares exact previous month."""
    user_id: UUID = uuid7()
    # March 2026 (31 days); simulated today is March 15 10:00 ICT (03:00 UTC)
    period_start = date(2026, 3, 1)
    period_end = date(2026, 3, 31)
    simulated_now = datetime(2026, 3, 15, 3, 0, tzinfo=UTC)

    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=f"inprogress_metrics_{user_id.hex[:8]}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="In-Progress Metrics Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        goal = GoalORM(
            user_id=user_id,
            title="Calendar Month Math",
            raw_description="Verify exact prev month and in-progress overdue",
            target_date=date(2026, 5, 1),
            status="ACTIVE",
        )
        session.add(goal)
        await session.flush()

        roadmap = RoadmapORM(
            user_id=user_id,
            goal_id=goal.id,
            title="Month Math Roadmap",
            status="ACTIVE",
            start_date=date(2026, 1, 1),
            target_date=date(2026, 5, 1),
        )
        session.add(roadmap)
        await session.flush()

        milestone = MilestoneORM(
            roadmap_id=roadmap.id,
            sequence_order=1,
            title="M1",
            status="IN_PROGRESS",
        )
        session.add(milestone)
        await session.flush()

        session.add_all(
            [
                # Completed on March 10
                TaskORM(
                    roadmap_id=roadmap.id,
                    milestone_id=milestone.id,
                    title="Done past",
                    estimated_minutes=60,
                    status="COMPLETED",
                    scheduled_date=date(2026, 3, 10),
                    completed_at=datetime(2026, 3, 10, 5, 0, tzinfo=UTC),
                ),
                # Open on March 12 (< today March 15) -> OVERDUE
                TaskORM(
                    roadmap_id=roadmap.id,
                    milestone_id=milestone.id,
                    title="Missed past",
                    estimated_minutes=60,
                    status="TODO",
                    scheduled_date=date(2026, 3, 12),
                ),
                # Open on March 15 (== today) -> NOT overdue
                TaskORM(
                    roadmap_id=roadmap.id,
                    milestone_id=milestone.id,
                    title="Due today",
                    estimated_minutes=60,
                    status="IN_PROGRESS",
                    scheduled_date=date(2026, 3, 15),
                ),
                # Open on March 20 (> today) -> NOT overdue
                TaskORM(
                    roadmap_id=roadmap.id,
                    milestone_id=milestone.id,
                    title="Future task",
                    estimated_minutes=60,
                    status="TODO",
                    scheduled_date=date(2026, 3, 20),
                ),
            ]
        )

        # Jan 30 session (within 31 days before Mar 1, but OUTSIDE Feb 1..28!) -> must NOT be counted
        session.add(
            StudySessionORM(
                user_id=user_id,
                roadmap_id=roadmap.id,
                started_at=datetime(2026, 1, 30, 5, 0, tzinfo=UTC),
                ended_at=datetime(2026, 1, 30, 6, 40, tzinfo=UTC),
                planned_minutes=100,
                actual_minutes=100,
                status="COMPLETED",
                last_heartbeat_at=datetime(2026, 1, 30, 6, 40, tzinfo=UTC),
            )
        )
        # Feb 10 session (inside exact previous calendar month Feb 1..28): 100 mins
        session.add(
            StudySessionORM(
                user_id=user_id,
                roadmap_id=roadmap.id,
                started_at=datetime(2026, 2, 10, 5, 0, tzinfo=UTC),
                ended_at=datetime(2026, 2, 10, 6, 40, tzinfo=UTC),
                planned_minutes=100,
                actual_minutes=100,
                status="COMPLETED",
                last_heartbeat_at=datetime(2026, 2, 10, 6, 40, tzinfo=UTC),
            )
        )
        # March 10 session: 150 mins -> +50.0% vs Feb (100 mins), NOT -25% vs Jan30+Feb (200 mins)
        session.add(
            StudySessionORM(
                user_id=user_id,
                roadmap_id=roadmap.id,
                started_at=datetime(2026, 3, 10, 5, 0, tzinfo=UTC),
                ended_at=datetime(2026, 3, 10, 7, 30, tzinfo=UTC),
                planned_minutes=150,
                actual_minutes=150,
                status="COMPLETED",
                last_heartbeat_at=datetime(2026, 3, 10, 7, 30, tzinfo=UTC),
            )
        )
        await session.commit()

    try:
        async with async_session_factory() as session:
            adapter = WeeklyExecutionMetricsAdapter(session)
            dto = await adapter.get_roadmap_period_metrics(
                user_id=user_id,
                roadmap_id=roadmap.id,
                period_start=period_start,
                period_end=period_end,
                now=simulated_now,
            )

            assert dto.planned_tasks_count == 4
            assert dto.completed_tasks_count == 1
            # Only March 12 is strictly < March 15; March 15 (today) and March 20 (future) are excluded
            assert dto.overdue_tasks_count == 1
            # Adherence over 3 tasks due up to March 15 (March 10, 12, 15) = 1/3 = 33.3%
            assert dto.adherence_rate_pct == 33.3
            # Previous calendar month is Feb 1..28 (100 mins), excluding Jan 30 (100 mins)
            assert dto.previous_week_completed_minutes == 100
            assert dto.completed_minutes == 150
            assert dto.week_over_week_delta_pct == 50.0
    finally:
        async with async_session_factory() as session:
            await session.execute(delete(UserORM).where(UserORM.id == user_id))
            await session.commit()

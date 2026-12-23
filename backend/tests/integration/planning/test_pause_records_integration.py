from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import delete, select
from uuid6 import uuid7

import src.account.infrastructure.orm  # noqa: F401
import src.account.infrastructure.repositories.billing_catalog_repository  # noqa: F401
import src.evaluation.infrastructure.orm  # noqa: F401
import src.execution.infrastructure.orm  # noqa: F401
import src.planning.infrastructure.orm  # noqa: F401
import src.shared_kernel.infrastructure.audit.models  # noqa: F401
import src.shared_kernel.infrastructure.external_ai.provider_config_repository  # noqa: F401
import src.shared_kernel.infrastructure.outbox.models  # noqa: F401
import src.shared_kernel.infrastructure.workflow.models  # noqa: F401
from src.account.infrastructure.orm.availability_orm import AvailabilityORM
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.public_api import create_availability_query_port, create_user_query_port
from src.evaluation.infrastructure.adapters.pause_record_adapter import PauseRecordAdapter
from src.evaluation.infrastructure.orm.pause_record_orm import PauseRecordORM
from src.evaluation.infrastructure.orm.schedule_change_log_orm import ScheduleChangeLogORM
from src.evaluation.public_api import (
    PauseRecordDTO,
    PauseRecordPort,
    create_domino_shift_engine,
    create_pause_record_port,
    create_schedule_change_log_port,
)
from src.execution.infrastructure.orm.task_orm import TaskDependencyORM, TaskORM
from src.execution.public_api import create_execution_schedule_sync_port
from src.planning.application.use_cases.roadmap_management_use_cases import (
    PauseRoadmapUseCase,
    ResumeRoadmapUseCase,
)
from src.planning.domain.exceptions.planning_exceptions import (
    InvalidRoadmapStateTransitionError,
)
from src.planning.infrastructure.orm.planning_orm import (
    GoalORM,
    MilestoneORM,
    OfficialScheduleORM,
    RoadmapORM,
    ScheduleBlockORM,
)
from src.planning.infrastructure.repositories.planning_repositories import (
    SqlAlchemyGoalRepository,
    SqlAlchemyOfficialScheduleRepository,
    SqlAlchemyRoadmapRepository,
)
from src.planning.infrastructure.repositories.schedule_block_repository import (
    SqlAlchemyScheduleBlockRepository,
)
from src.shared_kernel.infrastructure.database.session import Base, async_session_factory
from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork


async def _seed_active_roadmap() -> tuple[UUID, UUID, UUID]:
    user_id = uuid7()
    goal_id = uuid7()
    roadmap_id = uuid7()
    now = datetime.now(UTC)
    start_d = now.date()
    target_d = start_d + timedelta(days=30)

    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=f"pause_test_{user_id.hex}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Pause Test Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await session.flush()
        session.add(
            GoalORM(
                id=goal_id,
                user_id=user_id,
                title="Master System Design",
                target_date=target_d,
                status="ACTIVE",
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
                title="System Design Roadmap",
                status="ACTIVE",
                start_date=start_d,
                target_date=target_d,
                created_at=now,
                updated_at=now,
            )
        )
        await session.commit()

    return user_id, goal_id, roadmap_id


async def _cleanup_user(user_id: UUID) -> None:
    async with async_session_factory() as session:
        await session.execute(delete(UserORM).where(UserORM.id == user_id))
        await session.commit()


def test_base_metadata_registers_all_40_application_tables() -> None:
    """Migration 0026_pdpl_compliance registers all 40 application tables."""
    tables = set(Base.metadata.tables.keys())
    assert "pause_records" in tables
    assert "notifications" in tables
    assert "ai_provider_configs" in tables
    assert "audit_logs" in tables
    assert "user_consents" in tables
    assert len(tables) == 40, f"Expected 40 application tables in Base.metadata, got {len(tables)}"


@pytest.mark.asyncio
async def test_pause_and_resume_lifecycle_writes_and_completes_pause_record() -> None:
    user_id, _, roadmap_id = await _seed_active_roadmap()
    pause_time = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
    resume_time = datetime(2026, 5, 4, 10, 0, tzinfo=UTC)

    try:
        async with async_session_factory() as session:
            pause_uc = PauseRoadmapUseCase(
                roadmap_repo=SqlAlchemyRoadmapRepository(session),
                schedule_repo=SqlAlchemyOfficialScheduleRepository(session),
                uow=SqlAlchemyUnitOfWork(session),
                pause_record_port=create_pause_record_port(session),
            )
            paused = await pause_uc.execute(
                user_id=user_id,
                roadmap_id=roadmap_id,
                now=pause_time,
            )
            assert paused.status.value == "PAUSED"

        async with async_session_factory() as session:
            rows = list(
                (
                    await session.execute(
                        select(PauseRecordORM).where(PauseRecordORM.roadmap_id == roadmap_id)
                    )
                )
                .scalars()
                .all()
            )
            assert len(rows) == 1
            assert rows[0].status == "ACTIVE"
            assert rows[0].pause_start_date == date(2026, 5, 1)
            assert rows[0].pause_end_date == date(2026, 5, 1)
            assert rows[0].shifted_days == 1

        async with async_session_factory() as session:
            resume_uc = ResumeRoadmapUseCase(
                goal_repo=SqlAlchemyGoalRepository(session),
                roadmap_repo=SqlAlchemyRoadmapRepository(session),
                schedule_repo=SqlAlchemyOfficialScheduleRepository(session),
                uow=SqlAlchemyUnitOfWork(session),
                pause_record_port=create_pause_record_port(session),
            )
            resumed = await resume_uc.execute(
                user_id=user_id,
                roadmap_id=roadmap_id,
                now=resume_time,
            )
            assert resumed.status.value == "ACTIVE"

        async with async_session_factory() as session:
            rows = list(
                (
                    await session.execute(
                        select(PauseRecordORM).where(PauseRecordORM.roadmap_id == roadmap_id)
                    )
                )
                .scalars()
                .all()
            )
            assert len(rows) == 1
            assert rows[0].status == "COMPLETED"
            assert rows[0].pause_start_date == date(2026, 5, 1)
            assert rows[0].shifted_days == 3
            assert rows[0].pause_end_date == date(2026, 5, 3)
    finally:
        await _cleanup_user(user_id)


@pytest.mark.asyncio
async def test_concurrent_pause_calls_never_create_duplicate_active_pause_records() -> None:
    user_id, _, roadmap_id = await _seed_active_roadmap()
    now = datetime(2026, 5, 10, 8, 0, tzinfo=UTC)

    async def _attempt_pause() -> str:
        async with async_session_factory() as session:
            uc = PauseRoadmapUseCase(
                roadmap_repo=SqlAlchemyRoadmapRepository(session),
                schedule_repo=SqlAlchemyOfficialScheduleRepository(session),
                uow=SqlAlchemyUnitOfWork(session),
                pause_record_port=PauseRecordAdapter(session),
            )
            try:
                await uc.execute(user_id=user_id, roadmap_id=roadmap_id, now=now)
                return "ok"
            except Exception as exc:
                return f"err:{type(exc).__name__}"

    try:
        outcomes = await asyncio.gather(_attempt_pause(), _attempt_pause(), _attempt_pause())
        assert outcomes.count("ok") == 1

        async with async_session_factory() as session:
            active_rows = list(
                (
                    await session.execute(
                        select(PauseRecordORM).where(
                            PauseRecordORM.roadmap_id == roadmap_id,
                            PauseRecordORM.status == "ACTIVE",
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(active_rows) == 1
    finally:
        await _cleanup_user(user_id)


@pytest.mark.asyncio
async def test_pause_transaction_rollback_leaves_zero_orphan_pause_records() -> None:
    user_id, _, roadmap_id = await _seed_active_roadmap()
    now = datetime(2026, 5, 12, 8, 0, tzinfo=UTC)

    class _FailingChangeLogPort:
        async def log_schedule_change(self, **kwargs: object) -> object:
            raise RuntimeError("simulated change log failure")

        async def record_change_log(self, **kwargs: object) -> object:
            raise RuntimeError("simulated change log failure")

    try:
        async with async_session_factory() as session:
            pause_port: PauseRecordPort = create_pause_record_port(session)
            uc = PauseRoadmapUseCase(
                roadmap_repo=SqlAlchemyRoadmapRepository(session),
                schedule_repo=SqlAlchemyOfficialScheduleRepository(session),
                uow=SqlAlchemyUnitOfWork(session),
                schedule_change_log_port=_FailingChangeLogPort(),  # type: ignore[arg-type]
                pause_record_port=pause_port,
            )
            with pytest.raises(RuntimeError, match="simulated change log failure"):
                await uc.execute(user_id=user_id, roadmap_id=roadmap_id, now=now)

        async with async_session_factory() as session:
            rows = list(
                (
                    await session.execute(
                        select(PauseRecordORM).where(PauseRecordORM.roadmap_id == roadmap_id)
                    )
                )
                .scalars()
                .all()
            )
            assert rows == []
            roadmap_row = await session.get(RoadmapORM, roadmap_id)
            assert roadmap_row is not None
            assert roadmap_row.status == "ACTIVE"
            assert isinstance(
                PauseRecordDTO(
                    id=uuid7(),
                    roadmap_id=roadmap_id,
                    pause_start_date=now.date(),
                    pause_end_date=now.date(),
                    shifted_days=1,
                    reason=None,
                    status="ACTIVE",
                ),
                PauseRecordDTO,
            )
    finally:
        await _cleanup_user(user_id)


@pytest.mark.asyncio
async def test_domino_shift_end_to_end_postgres_pause_early_resume_double_resume_and_late_resume() -> (
    None
):
    """End-to-end PostgreSQL verification of UC-22 Domino Shift across tasks, blocks, pause_records, and change logs."""
    user_id = uuid7()
    goal_id = uuid7()
    roadmap_id = uuid7()
    milestone_id = uuid7()
    schedule_id = uuid7()
    t_overdue_id = uuid7()
    t1_id = uuid7()
    t2_id = uuid7()
    b_overdue_id = uuid7()
    b1_id = uuid7()
    b2_id = uuid7()

    # 2026-06-05 is Friday; 2026-06-06 Saturday; 2026-06-07 Sunday (DISABLED!); 2026-06-08 Monday
    overdue_date = date(2026, 6, 3)  # Wed (< pause_start_date)
    fri = date(2026, 6, 5)
    sat = date(2026, 6, 6)
    orig_target = date(2026, 6, 30)
    pause_now = datetime(2026, 6, 5, 2, 0, tzinfo=UTC)  # 09:00 +07 Fri

    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=f"domino_e2e_{user_id.hex}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Domino E2E Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await session.flush()
        session.add(
            AvailabilityORM(
                id=uuid7(),
                user_id=user_id,
                mode="MODE_A",
                calendar_integration_mode="NONE",
                min_session_minutes=30,
                daily_quotas={
                    "monday": {"enabled": True, "quota_hours": 1.0},
                    "tuesday": {"enabled": True, "quota_hours": 1.0},
                    "wednesday": {"enabled": True, "quota_hours": 1.0},
                    "thursday": {"enabled": True, "quota_hours": 1.0},
                    "friday": {"enabled": True, "quota_hours": 1.0},
                    "saturday": {"enabled": True, "quota_hours": 1.0},
                    "sunday": {"enabled": False, "quota_hours": 0.0},
                },
            )
        )
        session.add(
            GoalORM(
                id=goal_id,
                user_id=user_id,
                title="Domino E2E Goal",
                target_date=orig_target,
                status="ACTIVE",
                created_at=pause_now,
                updated_at=pause_now,
            )
        )
        await session.flush()
        session.add(
            RoadmapORM(
                id=roadmap_id,
                user_id=user_id,
                goal_id=goal_id,
                title="Domino E2E Roadmap",
                status="ACTIVE",
                start_date=overdue_date,
                target_date=orig_target,
                created_at=pause_now,
                updated_at=pause_now,
            )
        )
        await session.flush()
        session.add(
            MilestoneORM(
                id=milestone_id,
                roadmap_id=roadmap_id,
                sequence_order=1,
                title="M1",
                status="APPROVED",
                created_at=pause_now,
                updated_at=pause_now,
            )
        )
        session.add(
            OfficialScheduleORM(
                id=schedule_id,
                roadmap_id=roadmap_id,
                total_sessions=3,
                total_planned_minutes=180,
                daily_workload_cap_minutes=60,
                activated_at=pause_now,
                created_at=pause_now,
                updated_at=pause_now,
            )
        )
        await session.flush()

        ov_s = datetime(2026, 6, 3, 12, 0, tzinfo=UTC)
        ov_e = datetime(2026, 6, 3, 13, 0, tzinfo=UTC)
        t1_s = datetime(2026, 6, 5, 12, 0, tzinfo=UTC)
        t1_e = datetime(2026, 6, 5, 13, 0, tzinfo=UTC)
        t2_s = datetime(2026, 6, 6, 12, 0, tzinfo=UTC)
        t2_e = datetime(2026, 6, 6, 13, 0, tzinfo=UTC)

        session.add_all(
            [
                TaskORM(
                    id=t_overdue_id,
                    roadmap_id=roadmap_id,
                    milestone_id=milestone_id,
                    title="Pre-pause Overdue Task",
                    estimated_minutes=60,
                    scheduled_date=overdue_date,
                    scheduled_start=ov_s,
                    scheduled_end=ov_e,
                    status="TODO",
                    reschedule_count=0,
                    created_at=pause_now,
                    updated_at=pause_now,
                ),
                TaskORM(
                    id=t1_id,
                    roadmap_id=roadmap_id,
                    milestone_id=milestone_id,
                    title="Task 1 Friday",
                    estimated_minutes=60,
                    scheduled_date=fri,
                    scheduled_start=t1_s,
                    scheduled_end=t1_e,
                    status="TODO",
                    reschedule_count=0,
                    created_at=pause_now,
                    updated_at=pause_now,
                ),
                TaskORM(
                    id=t2_id,
                    roadmap_id=roadmap_id,
                    milestone_id=milestone_id,
                    title="Task 2 Saturday",
                    estimated_minutes=60,
                    scheduled_date=sat,
                    scheduled_start=t2_s,
                    scheduled_end=t2_e,
                    status="TODO",
                    reschedule_count=0,
                    created_at=pause_now,
                    updated_at=pause_now,
                ),
            ]
        )
        await session.flush()
        session.add(
            TaskDependencyORM(
                id=uuid7(),
                roadmap_id=roadmap_id,
                predecessor_id=t1_id,
                successor_id=t2_id,
                is_mandatory=True,
                created_at=pause_now,
            )
        )
        session.add_all(
            [
                ScheduleBlockORM(
                    id=b_overdue_id,
                    roadmap_id=roadmap_id,
                    official_schedule_id=schedule_id,
                    task_id=t_overdue_id,
                    sequence_in_task=1,
                    block_date=overdue_date,
                    start_time=ov_s,
                    end_time=ov_e,
                    scheduled_duration_minutes=60,
                    status="PLANNED",
                    sync_status="SYNCED",
                    created_at=pause_now,
                    updated_at=pause_now,
                ),
                ScheduleBlockORM(
                    id=b1_id,
                    roadmap_id=roadmap_id,
                    official_schedule_id=schedule_id,
                    task_id=t1_id,
                    sequence_in_task=1,
                    block_date=fri,
                    start_time=t1_s,
                    end_time=t1_e,
                    scheduled_duration_minutes=60,
                    status="PLANNED",
                    sync_status="SYNCED",
                    created_at=pause_now,
                    updated_at=pause_now,
                ),
                ScheduleBlockORM(
                    id=b2_id,
                    roadmap_id=roadmap_id,
                    official_schedule_id=schedule_id,
                    task_id=t2_id,
                    sequence_in_task=1,
                    block_date=sat,
                    start_time=t2_s,
                    end_time=t2_e,
                    scheduled_duration_minutes=60,
                    status="PLANNED",
                    sync_status="SYNCED",
                    created_at=pause_now,
                    updated_at=pause_now,
                ),
            ]
        )
        await session.commit()

    def _build_pause_uc(session: object) -> PauseRoadmapUseCase:
        return PauseRoadmapUseCase(
            roadmap_repo=SqlAlchemyRoadmapRepository(session),  # type: ignore[arg-type]
            schedule_repo=SqlAlchemyOfficialScheduleRepository(session),  # type: ignore[arg-type]
            uow=SqlAlchemyUnitOfWork(session),  # type: ignore[arg-type]
            schedule_change_log_port=create_schedule_change_log_port(session),
            pause_record_port=create_pause_record_port(session),
            user_query_port=create_user_query_port(session),
            execution_sync_port=create_execution_schedule_sync_port(session),
            block_repo=SqlAlchemyScheduleBlockRepository(session),  # type: ignore[arg-type]
            availability_query_port=create_availability_query_port(session),
            domino_shift_engine=create_domino_shift_engine(),
        )

    def _build_resume_uc(session: object) -> ResumeRoadmapUseCase:
        return ResumeRoadmapUseCase(
            goal_repo=SqlAlchemyGoalRepository(session),  # type: ignore[arg-type]
            roadmap_repo=SqlAlchemyRoadmapRepository(session),  # type: ignore[arg-type]
            schedule_repo=SqlAlchemyOfficialScheduleRepository(session),  # type: ignore[arg-type]
            uow=SqlAlchemyUnitOfWork(session),  # type: ignore[arg-type]
            execution_sync_port=create_execution_schedule_sync_port(session),
            block_repo=SqlAlchemyScheduleBlockRepository(session),  # type: ignore[arg-type]
            user_query_port=create_user_query_port(session),
            schedule_change_log_port=create_schedule_change_log_port(session),
            pause_record_port=create_pause_record_port(session),
            availability_query_port=create_availability_query_port(session),
            domino_shift_engine=create_domino_shift_engine(),
        )

    try:
        # 1. Pause Fri Jun 5 .. Sat Jun 6 -> Sunday Jun 7 is disabled -> T1 moves to Mon Jun 8, T2 to Tue Jun 9
        async with async_session_factory() as session:
            pause_res = await _build_pause_uc(session).execute_with_summary(
                user_id=user_id,
                roadmap_id=roadmap_id,
                pause_start_date=fri,
                pause_end_date=sat,
                reason="Nghỉ cuối tuần đi công tác",
                now=pause_now,
            )
            assert pause_res.roadmap.status.value == "PAUSED"
            assert pause_res.roadmap.target_date == orig_target
            assert pause_res.summary.affected_tasks_count == 2
            assert pause_res.summary.affected_blocks_count == 2
            assert pause_res.summary.total_shifted_minutes == 120

        async with async_session_factory() as session:
            t_ov = await session.get(TaskORM, t_overdue_id)
            t1 = await session.get(TaskORM, t1_id)
            t2 = await session.get(TaskORM, t2_id)
            b1 = await session.get(ScheduleBlockORM, b1_id)
            b2 = await session.get(ScheduleBlockORM, b2_id)
            rm_row = await session.get(RoadmapORM, roadmap_id)
            goal_row = await session.get(GoalORM, goal_id)
            logs = list(
                (
                    await session.execute(
                        select(ScheduleChangeLogORM)
                        .where(ScheduleChangeLogORM.roadmap_id == roadmap_id)
                        .order_by(ScheduleChangeLogORM.created_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            assert t_ov is not None and t_ov.scheduled_date == overdue_date
            assert t_ov.reschedule_count == 0
            assert t1 is not None and t1.scheduled_date == date(2026, 6, 8)
            assert t1.reschedule_count == 0
            assert t2 is not None and t2.scheduled_date == date(2026, 6, 9)
            assert t2.reschedule_count == 0
            assert b1 is not None and b1.block_date == date(2026, 6, 8)
            assert b2 is not None and b2.block_date == date(2026, 6, 9)
            assert rm_row is not None and rm_row.target_date == orig_target
            assert goal_row is not None and goal_row.target_date == orig_target
            assert len(logs) == 1
            assert logs[0].trigger_type == "DOMINO_SHIFT"
            assert logs[0].counts_toward_budget is False
            assert logs[0].total_shifted_minutes == 120
            assert logs[0].affected_tasks_count == 2

        # 2. Same-day Early Resume on Fri Jun 5 -> pause_records.status == 'CANCELLED', pulls T1/T2 back to Fri/Sat
        same_day_resume = datetime(2026, 6, 5, 5, 0, tzinfo=UTC)  # 12:00 +07 Fri
        async with async_session_factory() as session:
            early_res = await _build_resume_uc(session).execute_with_summary(
                user_id=user_id,
                roadmap_id=roadmap_id,
                now=same_day_resume,
            )
            assert early_res.roadmap.status.value == "ACTIVE"
            assert early_res.summary.mode == "EARLY_RESUME"

        async with async_session_factory() as session:
            pauses = list(
                (
                    await session.execute(
                        select(PauseRecordORM).where(PauseRecordORM.roadmap_id == roadmap_id)
                    )
                )
                .scalars()
                .all()
            )
            assert len(pauses) == 1
            assert pauses[0].status == "CANCELLED"
            t1 = await session.get(TaskORM, t1_id)
            t2 = await session.get(TaskORM, t2_id)
            assert t1 is not None and t1.scheduled_date == fri and t1.reschedule_count == 0
            assert t2 is not None and t2.scheduled_date == sat and t2.reschedule_count == 0

        # 3. Double Resume on already-ACTIVE roadmap -> InvalidRoadmapStateTransitionError (422)
        async with async_session_factory() as session:
            with pytest.raises(InvalidRoadmapStateTransitionError):
                await _build_resume_uc(session).execute(
                    user_id=user_id,
                    roadmap_id=roadmap_id,
                    now=same_day_resume,
                )

        # 4. Pause Fri Jun 5 (1 day) then Late Resume on Wed Jun 10 -> COMPLETED, shifted_days=5, T1->Jun 10, T2->Jun 11
        async with async_session_factory() as session:
            await _build_pause_uc(session).execute_with_summary(
                user_id=user_id,
                roadmap_id=roadmap_id,
                pause_start_date=fri,
                pause_end_date=fri,
                now=same_day_resume,
            )

        late_resume_now = datetime(2026, 6, 10, 3, 0, tzinfo=UTC)  # 10:00 +07 Wed Jun 10
        async with async_session_factory() as session:
            late_res = await _build_resume_uc(session).execute_with_summary(
                user_id=user_id,
                roadmap_id=roadmap_id,
                now=late_resume_now,
            )
            assert late_res.roadmap.status.value == "ACTIVE"
            assert late_res.summary.mode == "LATE_RESUME"

        async with async_session_factory() as session:
            pauses = list(
                (
                    await session.execute(
                        select(PauseRecordORM)
                        .where(PauseRecordORM.roadmap_id == roadmap_id)
                        .order_by(PauseRecordORM.created_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            assert len(pauses) == 2
            assert pauses[1].status == "COMPLETED"
            assert pauses[1].pause_start_date == fri
            assert pauses[1].pause_end_date == date(2026, 6, 9)
            assert pauses[1].shifted_days == 5

            t_ov = await session.get(TaskORM, t_overdue_id)
            t1 = await session.get(TaskORM, t1_id)
            t2 = await session.get(TaskORM, t2_id)
            assert t_ov is not None and t_ov.scheduled_date == overdue_date
            assert t1 is not None and t1.scheduled_date == date(2026, 6, 10)
            assert t2 is not None and t2.scheduled_date == date(2026, 6, 11)
            assert t1.reschedule_count == 0 and t2.reschedule_count == 0
    finally:
        await _cleanup_user(user_id)

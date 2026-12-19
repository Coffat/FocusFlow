import logging
from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.public_api import create_user_query_port
from src.execution.infrastructure.orm.session_orm import SessionTaskORM, StudySessionORM
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.execution.public_api import (
    NotificationServicePort,
    OverdueTaskAlertEvent,
    StudySessionAbandonedEvent,
)
from src.planning.public_api import (
    TaskStalledThresholdReachedEvent,
    create_planning_execution_bridge,
)
from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM
from src.shared_kernel.infrastructure.outbox.relay import register_outbox_handler
from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository
from src.shared_kernel.infrastructure.worker.broker import broker
from src.shared_kernel.logging import correlation_id_ctx

logger = logging.getLogger("focusflow.execution.tasks")


class DefaultNotificationService:
    """Default adapter logging overdue alerts (asynchronous email dispatch handled via Outbox)."""

    async def send_overdue_alert(
        self,
        *,
        user_id: UUID,
        email: str,
        overdue_task_titles: list[str],
        remaining_reschedule_budget: int,
    ) -> None:
        if not email:
            logger.info("No email registered for user %s; skipping overdue alert email", user_id)
            return
        logger.info(
            "Overdue alert: %d tasks, budget remaining %d",
            len(overdue_task_titles),
            remaining_reschedule_budget,
        )


@broker.task(schedule=[{"cron": "* * * * *"}])
async def sweep_abandoned_study_sessions(
    *,
    session_factory: Any = None,
    now: datetime | None = None,
) -> int:
    """Sweep IN_PROGRESS study sessions without heartbeat for >5 minutes (ASR-05, OS-01)."""
    current_time = now or datetime.now(UTC)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=UTC)
    cutoff = current_time - timedelta(minutes=5)

    session_maker = session_factory or async_session_factory
    async with session_maker() as session:
        async with session.begin():
            stmt = select(StudySessionORM).where(
                StudySessionORM.status == "IN_PROGRESS",
                StudySessionORM.last_heartbeat_at < cutoff,
            )
            bind = session.bind
            if bind is not None and getattr(bind.dialect, "name", "") == "postgresql":
                stmt = stmt.with_for_update(skip_locked=True)

            result = await session.execute(stmt)
            abandoned_sessions = list(result.scalars().all())
            swept_count = 0

            for s in abandoned_sessions:
                # Rule OS-01:
                # 1. Minimum Viable Session (MVS): actual_minutes >= 10
                # 2. Standard Session: actual_minutes >= 0.5 * planned_minutes
                # 3. Or at least one session task completed
                st_rows: list[SessionTaskORM] = []
                try:
                    st_stmt = select(SessionTaskORM).where(SessionTaskORM.session_id == s.id)
                    st_rows = list((await session.execute(st_stmt)).scalars().all())
                except Exception:
                    st_rows = []

                has_completed_task = any(st.status_after_session == "COMPLETED" for st in st_rows)

                is_partial = False
                if s.session_mode == "MVS" and s.actual_minutes >= 10:
                    is_partial = True
                elif s.actual_minutes >= (0.5 * s.planned_minutes):
                    is_partial = True
                elif has_completed_task:
                    is_partial = True

                new_status = "PARTIAL_COMPLETED" if is_partial else "CANCELLED"
                end_time = (
                    s.last_heartbeat_at if s.last_heartbeat_at >= s.started_at else s.started_at
                )

                s.status = new_status
                s.ended_at = end_time
                s.pending_takeaway = True
                s.updated_at = current_time

                incomplete_task_ids: list[UUID] = []
                for st in st_rows:
                    if st.status_after_session != "COMPLETED":
                        st.status_after_session = "TODO"
                        st.updated_at = current_time
                        incomplete_task_ids.append(st.task_id)

                if incomplete_task_ids:
                    task_stmt = (
                        select(TaskORM)
                        .where(TaskORM.id.in_(incomplete_task_ids))
                        .order_by(TaskORM.id)
                    )
                    if bind is not None and getattr(bind.dialect, "name", "") == "postgresql":
                        task_stmt = task_stmt.with_for_update()
                    task_rows = list((await session.execute(task_stmt)).scalars().all())
                    planning_bridge = create_planning_execution_bridge(session)
                    for task_row in task_rows:
                        if task_row.status in ("TODO", "IN_PROGRESS"):
                            task_row.status = "TODO"
                            task_row.scheduled_date = None
                            task_row.scheduled_start = None
                            task_row.scheduled_end = None
                            task_row.official_schedule_id = None
                            task_row.updated_at = current_time
                            await planning_bridge.sync_task_lifecycle_to_blocks(
                                task_id=task_row.id,
                                roadmap_id=task_row.roadmap_id,
                                new_status="TODO",
                                scheduled_date=None,
                                scheduled_start=None,
                                scheduled_end=None,
                                estimated_minutes=task_row.estimated_minutes,
                                now=current_time,
                            )

                recovered_seconds = int(s.actual_minutes) * 60
                event = StudySessionAbandonedEvent(
                    aggregate_id=s.id,
                    aggregate_type="StudySession",
                    user_id=s.user_id,
                    session_id=s.id,
                    recovered_duration_seconds=recovered_seconds,
                )
                corr_id = correlation_id_ctx.get()
                outbox_entry = OutboxEventORM(
                    id=event.event_id,
                    aggregate_type=event.aggregate_type,
                    aggregate_id=event.aggregate_id,
                    event_type=event.event_type,
                    payload=event.to_payload(),
                    correlation_id=corr_id,
                )
                session.add(outbox_entry)
                swept_count += 1
                logger.info(
                    "Swept abandoned study session %s (user=%s) -> %s, actual_minutes=%d",
                    s.id,
                    s.user_id,
                    new_status,
                    s.actual_minutes,
                )

            return swept_count


# Quarter-hour ticks cover UTC offsets such as +05:30 and +05:45.
@broker.task(schedule=[{"cron": "5,20,35,50 * * * *"}])
async def sweep_overdue_tasks_and_anti_loop(
    *,
    session_factory: Any = None,
    now: datetime | None = None,
    notification_service: NotificationServicePort | None = None,
) -> int:
    """Sweep overdue tasks, enforce anti-loop circuit breaker (reschedule_count >= 3 -> /isStalled),
    and emit OverdueTaskAlertEvent via Transactional Outbox without mutating scheduled_date
    (UC-25, BUSR-23, FR-ADAPT-001, FR-ADAPT-003)."""
    current_time = now or datetime.now(UTC)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=UTC)
    latest_local_date = current_time.astimezone(ZoneInfo("Pacific/Kiritimati")).date()

    _ = notification_service
    session_maker = session_factory or async_session_factory

    async with session_maker() as session:
        async with session.begin():
            stmt = (
                select(TaskORM)
                .where(
                    TaskORM.scheduled_date < latest_local_date,
                    TaskORM.status.in_(("TODO", "IN_PROGRESS")),
                )
                .order_by(TaskORM.scheduled_date.asc(), TaskORM.id.asc())
            )
            bind = session.bind
            if bind is not None and getattr(bind.dialect, "name", "") == "postgresql":
                stmt = stmt.with_for_update(skip_locked=True)

            res = await session.execute(stmt)
            overdue_tasks = list(res.scalars().all())
            if not overdue_tasks:
                return 0

            # INVARIANT: NEVER mutate Task.scheduled_date.
            roadmap_ids = list({task.roadmap_id for task in overdue_tasks})
            planning_bridge = create_planning_execution_bridge(session)
            roadmaps_by_id = await planning_bridge.get_roadmaps_context_by_ids(roadmap_ids)
            user_ids = list(
                {
                    roadmap.user_id
                    for roadmap in roadmaps_by_id.values()
                    if roadmap.status == "ACTIVE"
                }
            )
            if not user_ids:
                return 0

            user_query = create_user_query_port(session)
            user_snapshots = await user_query.get_users_by_ids(user_ids)
            local_times: dict[UUID, datetime] = {}
            for user_id, snapshot in user_snapshots.items():
                try:
                    timezone = ZoneInfo(snapshot.timezone or "UTC")
                except ZoneInfoNotFoundError:
                    timezone = ZoneInfo("UTC")
                local_clock = current_time.astimezone(timezone)
                if now is not None or (local_clock.hour == 0 and 5 <= local_clock.minute < 20):
                    local_times[user_id] = local_clock

            user_tasks: dict[UUID, list[TaskORM]] = defaultdict(list)
            for task in overdue_tasks:
                roadmap = roadmaps_by_id.get(task.roadmap_id)
                if roadmap is None or roadmap.status != "ACTIVE":
                    continue
                local_now = local_times.get(roadmap.user_id)
                if local_now is None or task.scheduled_date is None:
                    continue
                if task.scheduled_date >= local_now.date():
                    continue
                scheduled_end = task.scheduled_end
                if scheduled_end is not None:
                    if scheduled_end.tzinfo is None:
                        scheduled_end = scheduled_end.replace(tzinfo=UTC)
                    if scheduled_end > current_time:
                        continue
                user_tasks[roadmap.user_id].append(task)

            if not user_tasks:
                return 0

            corr_id = correlation_id_ctx.get()
            roadmaps_by_monday: dict[date, set[UUID]] = defaultdict(set)
            users_by_day_start: dict[datetime, list[UUID]] = defaultdict(list)
            for user_id, tasks in user_tasks.items():
                local_now = local_times[user_id]
                today = local_now.date()
                monday = today - timedelta(days=today.weekday())
                roadmaps_by_monday[monday].update(task.roadmap_id for task in tasks)
                day_start = datetime.combine(today, time.min, tzinfo=local_now.tzinfo)
                users_by_day_start[day_start.astimezone(UTC)].append(user_id)

            for monday, active_roadmap_ids in roadmaps_by_monday.items():
                ids = list(active_roadmap_ids)
                reset_count = await planning_bridge.reset_weekly_reschedule_budgets(
                    roadmap_ids=ids,
                    current_monday=monday,
                    now=current_time,
                )
                if reset_count > 0:
                    roadmaps_by_id.update(await planning_bridge.get_roadmaps_context_by_ids(ids))

            already_notified_user_ids: set[UUID] = set()
            for day_start, day_user_ids in users_by_day_start.items():
                alert_rows = await session.execute(
                    select(OutboxEventORM.aggregate_id).where(
                        OutboxEventORM.aggregate_type == "User",
                        OutboxEventORM.event_type == "OverdueTaskAlertEvent",
                        OutboxEventORM.aggregate_id.in_(day_user_ids),
                        OutboxEventORM.created_at >= day_start,
                    )
                )
                for row in alert_rows.all():
                    uid = row[0] if isinstance(row, (tuple, list)) else row.aggregate_id
                    already_notified_user_ids.add(uid)

            for user_id, tasks in user_tasks.items():
                if user_id in already_notified_user_ids:
                    logger.info(
                        "Overdue alert already emitted today for user %s; skipping duplicate alert",
                        user_id,
                    )
                    continue

                for task in tasks:
                    if task.reschedule_count >= 3:
                        stalled_event = TaskStalledThresholdReachedEvent(
                            aggregate_id=task.id,
                            aggregate_type="Task",
                            user_id=user_id,
                            task_id=task.id,
                        )
                        session.add(
                            OutboxEventORM(
                                id=stalled_event.event_id,
                                aggregate_type=stalled_event.aggregate_type,
                                aggregate_id=stalled_event.aggregate_id,
                                event_type=stalled_event.event_type,
                                payload=stalled_event.to_payload(),
                                correlation_id=corr_id,
                                created_at=current_time,
                            )
                        )

                email = user_snapshots[user_id].email or ""
                # Find minimum remaining reschedule budget among user's active roadmaps
                min_remaining = 3
                for t in tasks:
                    rm = roadmaps_by_id.get(t.roadmap_id)
                    if rm:
                        budget_val = getattr(rm, "weekly_reschedule_budget", 3)
                        used_val = getattr(rm, "weekly_reschedule_used", 0)
                        rem = max(0, int(budget_val) - int(used_val))
                        min_remaining = min(min_remaining, rem)

                titles = [t.title for t in tasks]
                # INVARIANT: Do NOT send email synchronously before DB commit!
                # Emit OverdueTaskAlertEvent into outbox_events in the same transactional unit of work.
                alert_event = OverdueTaskAlertEvent(
                    aggregate_type="User",
                    aggregate_id=user_id,
                    user_id=user_id,
                    email=email,
                    overdue_task_titles=titles,
                    remaining_reschedule_budget=min_remaining,
                    alert_date=local_times[user_id].date().isoformat(),
                )
                outbox_entry = OutboxEventORM(
                    id=alert_event.event_id,
                    aggregate_type=alert_event.aggregate_type,
                    aggregate_id=alert_event.aggregate_id,
                    event_type=alert_event.event_type,
                    payload=alert_event.to_payload(),
                    correlation_id=corr_id,
                    created_at=current_time,
                )
                session.add(outbox_entry)
                already_notified_user_ids.add(user_id)
                logger.info(
                    "Emitted OverdueTaskAlertEvent to outbox for user %s (%d overdue tasks)",
                    user_id,
                    len(titles),
                )

            return sum(map(len, user_tasks.values()))


async def deduct_overdue_reschedule_budget(
    roadmap_id: UUID,
    *,
    session: AsyncSession,
    now: datetime | None = None,
) -> int:
    """Deduct 1 from weekly_reschedule_budget when overdue reschedule is initiated (UC-23, ADR-010).

    Delegates to PlanningExecutionBridgePort to preserve bounded context isolation.
    """
    current_time = now or datetime.now(UTC)
    bridge = create_planning_execution_bridge(session)
    return await bridge.deduct_overdue_reschedule_budget(
        roadmap_id=roadmap_id,
        now=current_time,
    )


# ---------------------------------------------------------------------------
# Prove Mode (UC-20): verify the milestone's Key Takeaways once a proof is graded.
# ---------------------------------------------------------------------------


def _parse_alignment(raw: Any) -> dict[str, str]:
    return {str(k): str(v) for k, v in raw.items()} if isinstance(raw, dict) else {}


async def _run_milestone_proof_graded(
    session: AsyncSession, event_id: UUID, payload: dict[str, Any]
) -> int:
    from src.execution.presentation.deps import (
        get_execution_outbox_repository,
        get_execution_uow,
        get_handle_milestone_proof_graded_event_use_case,
        get_study_session_repository,
    )

    raw_uid, raw_mid = payload.get("user_id"), payload.get("milestone_id")
    if not raw_uid or not raw_mid:
        return 0
    uc = get_handle_milestone_proof_graded_event_use_case(
        study_session_repo=get_study_session_repository(session),
        outbox_repo=get_execution_outbox_repository(session),
        uow=get_execution_uow(session),
    )
    return await uc.execute(
        event_id=event_id,
        user_id=UUID(str(raw_uid)),
        milestone_id=UUID(str(raw_mid)),
        passed=bool(payload.get("passed")),
        takeaway_alignment=_parse_alignment(payload.get("takeaway_alignment")),
    )


@broker.task
async def consume_milestone_proof_graded_event(event_id: str, payload: dict[str, Any]) -> int:
    async with async_session_factory() as session:
        return await _run_milestone_proof_graded(session, UUID(event_id), payload)


async def _handle_milestone_proof_graded_outbox_event(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    await consume_milestone_proof_graded_event.kiq(event_id=str(event_id), payload=dict(payload))


register_outbox_handler(
    "MilestoneProofGraded",
    "execution.milestone_proof_graded_dispatch",
    _handle_milestone_proof_graded_outbox_event,
)


@broker.task(schedule=[{"cron": "* * * * *"}])
async def poll_execution_outbox_events(batch_size: int = 50) -> int:
    """Fallback poller for Execution outbox consumers (idempotent via processed_events)."""
    from sqlalchemy import delete as sa_delete
    from sqlalchemy import update as sa_update

    from src.execution.application.use_cases.account_deleted_consumer import (
        HandleAccountDeletedExecutionUseCase,
    )
    from src.execution.application.use_cases.milestone_proof_graded_consumer import (
        HandleMilestoneProofGradedEventUseCase,
    )
    from src.execution.infrastructure.orm.session_orm import StudyNoteORM
    from src.execution.presentation.deps import get_execution_uow

    processed = 0
    async with async_session_factory() as session:
        outbox_repo = SqlAlchemyOutboxRepository(session)
        events = await outbox_repo.list_unprocessed_events(
            event_type=HandleMilestoneProofGradedEventUseCase.EVENT_TYPE,
            consumer_name=HandleMilestoneProofGradedEventUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        for ev in events:
            await _run_milestone_proof_graded(session, ev.id, dict(ev.payload or {}))
            processed += 1

        deleted_events = await outbox_repo.list_unprocessed_events(
            event_type=HandleAccountDeletedExecutionUseCase.EVENT_TYPE,
            consumer_name=HandleAccountDeletedExecutionUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        if deleted_events:

            async def _purge_user_notes(uid: UUID) -> int:
                note_res = await session.execute(
                    sa_delete(StudyNoteORM).where(StudyNoteORM.user_id == uid)
                )
                session_ids = list(
                    (
                        await session.execute(
                            select(StudySessionORM.id).where(StudySessionORM.user_id == uid)
                        )
                    )
                    .scalars()
                    .all()
                )
                if session_ids:
                    await session.execute(
                        sa_update(SessionTaskORM)
                        .where(SessionTaskORM.session_id.in_(session_ids))
                        .values(notes=None)
                    )
                await session.flush()
                return int(getattr(note_res, "rowcount", 0) or 0)

            deleted_uc = HandleAccountDeletedExecutionUseCase(
                outbox_repo=outbox_repo,
                uow=get_execution_uow(session),
                purge_user_notes=_purge_user_notes,
            )
            for ev in deleted_events:
                raw_uid = (ev.payload or {}).get("user_id")
                if not raw_uid:
                    continue
                await deleted_uc.execute(event_id=ev.id, user_id=UUID(str(raw_uid)))
                processed += 1
    return processed

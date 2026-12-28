import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.outbox.relay import register_outbox_handler
from src.shared_kernel.infrastructure.worker.broker import broker

logger = logging.getLogger("focusflow.account.tasks")

_PAYMENT_STATUS_LABELS: dict[str, str] = {
    "FAILED": "thất bại",
    "CANCELLED": "đã bị hủy",
    "EXPIRED": "đã hết hạn",
}


def _plan_label_from_code(plan_code: str | None) -> str:
    return (
        "Premium Hàng Năm"
        if (plan_code or "").upper() == "PREMIUM_YEARLY"
        else "Premium Hàng Tháng"
    )


def _payment_status_label(status: str | None) -> str:
    return _PAYMENT_STATUS_LABELS.get((status or "").strip().upper(), "chưa hoàn tất")


def _format_datetime_for_user(raw_iso: str | None, timezone_name: str | None) -> str:
    tz_key = (timezone_name or "Asia/Ho_Chi_Minh").strip() or "Asia/Ho_Chi_Minh"
    try:
        tz = ZoneInfo(tz_key)
    except ZoneInfoNotFoundError:
        tz_key = "Asia/Ho_Chi_Minh"
        tz = ZoneInfo(tz_key)

    if not raw_iso:
        return f"{datetime.now(UTC).astimezone(tz).strftime('%d/%m/%Y %H:%M')} ({tz_key})"

    try:
        parsed = datetime.fromisoformat(raw_iso.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return f"{parsed.astimezone(tz).strftime('%d/%m/%Y %H:%M')} ({tz_key})"
    except ValueError:
        return raw_iso


@broker.task(schedule=[{"cron": "* * * * *"}])
async def sweep_expired_ai_quota_reservations(
    session_factory: Any = None,
    now: datetime | None = None,
) -> int:
    """Sweep RESERVED AI quota locks older than expires_at and refund credits (ADR-003)."""
    from src.account.presentation.deps import build_expire_stale_quota_reservations_use_case

    session_maker = session_factory or async_session_factory
    async with session_maker() as session:
        use_case = build_expire_stale_quota_reservations_use_case(session)
        expired_count = await use_case.execute(now=now)

    if expired_count > 0:
        logger.info("Swept %d expired AI quota reservation(s)", expired_count)
    return expired_count


@broker.task
async def aggregate_learner_srl_profile(
    user_id: str,
    event_id: str | None = None,
    session_factory: Any = None,
) -> bool:
    """Recalculate LearnerProfile SRL metrics upon StudySessionCompletedEvent (BE-MOCK-02)."""
    from src.account.application.use_cases.profile.aggregate_srl_profile_use_case import (
        AggregateSrlProfileUseCase,
    )
    from src.account.infrastructure.repositories.learner_profile_repository import (
        SqlAlchemyLearnerProfileRepository,
    )
    from src.account.infrastructure.repositories.user_repository import (
        SqlAlchemyUserRepository,
    )
    from src.execution.public_api import create_execution_dashboard_query_port
    from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork
    from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository

    handler_name = "account.aggregate_learner_srl_profile_worker"
    parsed_user_id = UUID(user_id)
    parsed_event_id = UUID(event_id) if event_id else None
    session_maker = session_factory or async_session_factory

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            if await outbox_repo.is_event_processed(parsed_event_id, handler_name):
                logger.info(
                    "SRL profile aggregation already processed for event_id=%s; skipping duplicate",
                    parsed_event_id,
                )
                return False

    async with session_maker() as session:
        use_case = AggregateSrlProfileUseCase(
            user_repo=SqlAlchemyUserRepository(session),
            learner_profile_repo=SqlAlchemyLearnerProfileRepository(session),
            execution_dashboard_port=create_execution_dashboard_query_port(session),
            uow=SqlAlchemyUnitOfWork(session),
        )
        await use_case.execute(parsed_user_id)

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            await outbox_repo.mark_event_processed(parsed_event_id, handler_name)
            await session.commit()

    return True


@broker.task
async def send_otp_email_task(to_email: str, otp_code: str, purpose: str) -> None:
    """Dispatches OTP verification email asynchronously via Taskiq worker."""
    from src.account.infrastructure.email.email_service import EmailService

    await EmailService.send_otp_email(to_email=to_email, otp_code=otp_code, purpose=purpose)


async def dispatch_otp_email(to_email: str, otp_code: str, purpose: str) -> None:
    """Dispatches OTP email via Taskiq with immediate direct fallback if worker unavailable."""
    from src.account.infrastructure.email.email_service import EmailService

    try:
        await send_otp_email_task.kiq(to_email=to_email, otp_code=otp_code, purpose=purpose)
    except Exception as exc:
        logger.warning(
            "Taskiq worker dispatch failed (%s); falling back to direct email delivery", exc
        )
        await EmailService.send_otp_email(to_email=to_email, otp_code=otp_code, purpose=purpose)


@broker.task
async def send_welcome_email_task(to_email: str, full_name: str) -> None:
    """Dispatches branded welcome email asynchronously via Taskiq worker."""
    from src.account.infrastructure.email.email_service import EmailService

    await EmailService.send_welcome_email(
        to_email=to_email,
        full_name=full_name,
        raise_on_error=True,
    )


async def dispatch_welcome_email(to_email: str, full_name: str) -> None:
    """Dispatches welcome email via Taskiq with non-blocking direct fallback."""
    from src.account.infrastructure.email.email_service import EmailService

    try:
        await send_welcome_email_task.kiq(to_email=to_email, full_name=full_name)
    except Exception as exc:
        logger.warning(
            "Taskiq welcome email dispatch failed (%s); falling back to direct email delivery",
            type(exc).__name__,
        )
        await EmailService.send_welcome_email(
            to_email=to_email,
            full_name=full_name,
            raise_on_error=False,
        )


@broker.task
async def send_password_changed_email_task(
    to_email: str,
    full_name: str,
    changed_at_display: str,
) -> None:
    """Dispatches security confirmation email after password change/reset via Taskiq worker."""
    from src.account.infrastructure.email.email_service import EmailService

    await EmailService.send_password_changed_email(
        to_email=to_email,
        full_name=full_name,
        changed_at_display=changed_at_display,
        raise_on_error=True,
    )


async def dispatch_password_changed_email(
    to_email: str,
    full_name: str,
    changed_at_display: str,
) -> None:
    """Dispatches password-changed email via Taskiq with non-blocking direct fallback."""
    from src.account.infrastructure.email.email_service import EmailService

    try:
        await send_password_changed_email_task.kiq(
            to_email=to_email,
            full_name=full_name,
            changed_at_display=changed_at_display,
        )
    except Exception as exc:
        logger.warning(
            "Taskiq password-changed email dispatch failed (%s); falling back to direct delivery",
            type(exc).__name__,
        )
        await EmailService.send_password_changed_email(
            to_email=to_email,
            full_name=full_name,
            changed_at_display=changed_at_display,
            raise_on_error=False,
        )


@broker.task
async def send_payment_success_email_task(
    user_id: str,
    plan_code: str = "PREMIUM_MONTHLY",
    transaction_id: str | None = None,
    premium_expires_at: str | None = None,
    event_id: str | None = None,
    session_factory: Any = None,
    raise_on_error: bool = True,
) -> bool:
    """Idempotently dispatches Premium payment receipt email via Taskiq worker."""
    from src.account.application.use_cases.billing import PLAN_PRICING_VND
    from src.account.infrastructure.email.email_service import EmailService
    from src.account.infrastructure.repositories.payment_transaction_repository import (
        SqlAlchemyPaymentTransactionRepository,
    )
    from src.account.infrastructure.repositories.user_repository import (
        SqlAlchemyUserRepository,
    )
    from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository

    handler_name = "account.user_upgraded_email_worker"
    parsed_user_id = UUID(user_id)
    parsed_event_id = UUID(event_id) if event_id else None
    session_maker = session_factory or async_session_factory

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            if await outbox_repo.is_event_processed(parsed_event_id, handler_name):
                logger.info(
                    "Payment success email already processed for event_id=%s; skipping duplicate",
                    parsed_event_id,
                )
                return False

    async with session_maker() as session:
        user = await SqlAlchemyUserRepository(session).find_by_id(parsed_user_id)
        if user is None:
            logger.info(
                "Skipping payment success email for non-existent user_id=%s",
                parsed_user_id,
            )
            return False

        amount_vnd = PLAN_PRICING_VND.get(plan_code, 99_000)
        transaction_ref = transaction_id or "N/A"
        if transaction_id:
            try:
                txn = await SqlAlchemyPaymentTransactionRepository(session).find_by_id(
                    UUID(transaction_id)
                )
                if txn is not None:
                    amount_vnd = txn.amount_vnd
                    transaction_ref = txn.transaction_ref
            except ValueError:
                pass

        to_email = user.email
        full_name = user.full_name
        user_timezone = getattr(user, "timezone", None)

    await EmailService.send_payment_success_email(
        to_email=to_email,
        full_name=full_name,
        plan_label=_plan_label_from_code(plan_code),
        amount_vnd=amount_vnd,
        transaction_ref=transaction_ref,
        expires_at_display=_format_datetime_for_user(premium_expires_at, user_timezone),
        raise_on_error=raise_on_error,
    )

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            await outbox_repo.mark_event_processed(parsed_event_id, handler_name)
            await session.commit()

    return True


async def dispatch_payment_success_email(
    *,
    user_id: str,
    plan_code: str,
    transaction_id: str | None = None,
    premium_expires_at: str | None = None,
    event_id: str | None = None,
) -> None:
    """Dispatches payment success email via Taskiq with direct fallback if worker unavailable."""
    try:
        await send_payment_success_email_task.kiq(
            user_id=user_id,
            plan_code=plan_code,
            transaction_id=transaction_id,
            premium_expires_at=premium_expires_at,
            event_id=event_id,
        )
    except Exception as exc:
        logger.warning(
            "Taskiq payment success email dispatch failed (%s); falling back to direct delivery",
            type(exc).__name__,
        )
        await send_payment_success_email_task(
            user_id=user_id,
            plan_code=plan_code,
            transaction_id=transaction_id,
            premium_expires_at=premium_expires_at,
            event_id=event_id,
            raise_on_error=False,
        )


@broker.task
async def send_payment_failed_email_task(
    user_id: str,
    transaction_ref: str,
    plan_code: str = "PREMIUM_MONTHLY",
    amount_vnd: int = 99_000,
    status: str = "FAILED",
    failure_reason: str | None = None,
    event_id: str | None = None,
    session_factory: Any = None,
    raise_on_error: bool = True,
) -> bool:
    """Idempotently dispatches payment failed/cancelled/expired email via Taskiq worker."""
    from src.account.infrastructure.email.email_service import EmailService
    from src.account.infrastructure.repositories.user_repository import (
        SqlAlchemyUserRepository,
    )
    from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository

    handler_name = "account.payment_failed_email_worker"
    parsed_user_id = UUID(user_id)
    parsed_event_id = UUID(event_id) if event_id else None
    session_maker = session_factory or async_session_factory

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            if await outbox_repo.is_event_processed(parsed_event_id, handler_name):
                logger.info(
                    "Payment failed email already processed for event_id=%s; skipping duplicate",
                    parsed_event_id,
                )
                return False

    async with session_maker() as session:
        user = await SqlAlchemyUserRepository(session).find_by_id(parsed_user_id)
        if user is None:
            logger.info(
                "Skipping payment failed email for non-existent user_id=%s",
                parsed_user_id,
            )
            return False
        to_email = user.email
        full_name = user.full_name

    await EmailService.send_payment_failed_email(
        to_email=to_email,
        full_name=full_name,
        plan_label=_plan_label_from_code(plan_code),
        amount_vnd=amount_vnd,
        transaction_ref=transaction_ref,
        failure_reason=failure_reason,
        status_label=_payment_status_label(status),
        raise_on_error=raise_on_error,
    )

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            await outbox_repo.mark_event_processed(parsed_event_id, handler_name)
            await session.commit()

    return True


async def dispatch_payment_failed_email(
    *,
    user_id: str,
    transaction_ref: str,
    plan_code: str,
    amount_vnd: int,
    status: str,
    failure_reason: str | None = None,
    event_id: str | None = None,
) -> None:
    """Dispatches payment failed email via Taskiq with direct fallback if worker unavailable."""
    try:
        await send_payment_failed_email_task.kiq(
            user_id=user_id,
            transaction_ref=transaction_ref,
            plan_code=plan_code,
            amount_vnd=amount_vnd,
            status=status,
            failure_reason=failure_reason,
            event_id=event_id,
        )
    except Exception as exc:
        logger.warning(
            "Taskiq payment failed email dispatch failed (%s); falling back to direct delivery",
            type(exc).__name__,
        )
        await send_payment_failed_email_task(
            user_id=user_id,
            transaction_ref=transaction_ref,
            plan_code=plan_code,
            amount_vnd=amount_vnd,
            status=status,
            failure_reason=failure_reason,
            event_id=event_id,
            raise_on_error=False,
        )


@broker.task
async def send_subscription_downgraded_email_task(
    user_id: str,
    expired_at: str | None = None,
    max_active_roadmaps: int = 3,
    event_id: str | None = None,
    session_factory: Any = None,
    raise_on_error: bool = True,
) -> bool:
    """Idempotently dispatches subscription downgraded email via Taskiq worker."""
    from src.account.infrastructure.email.email_service import EmailService
    from src.account.infrastructure.repositories.user_repository import (
        SqlAlchemyUserRepository,
    )
    from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository

    handler_name = "account.user_downgraded_email_worker"
    parsed_user_id = UUID(user_id)
    parsed_event_id = UUID(event_id) if event_id else None
    session_maker = session_factory or async_session_factory

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            if await outbox_repo.is_event_processed(parsed_event_id, handler_name):
                logger.info(
                    "Subscription downgraded email already processed for event_id=%s; skipping duplicate",
                    parsed_event_id,
                )
                return False

    async with session_maker() as session:
        user = await SqlAlchemyUserRepository(session).find_by_id(parsed_user_id)
        if user is None:
            logger.info(
                "Skipping subscription downgraded email for non-existent user_id=%s",
                parsed_user_id,
            )
            return False
        to_email = user.email
        full_name = user.full_name
        user_timezone = getattr(user, "timezone", None)

    await EmailService.send_subscription_downgraded_email(
        to_email=to_email,
        full_name=full_name,
        expired_at_display=_format_datetime_for_user(expired_at, user_timezone),
        max_active_roadmaps=max_active_roadmaps,
        raise_on_error=raise_on_error,
    )

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            await outbox_repo.mark_event_processed(parsed_event_id, handler_name)
            await session.commit()

    return True


async def dispatch_subscription_downgraded_email(
    *,
    user_id: str,
    expired_at: str | None = None,
    max_active_roadmaps: int = 3,
    event_id: str | None = None,
) -> None:
    """Dispatches subscription downgraded email via Taskiq with direct fallback."""
    try:
        await send_subscription_downgraded_email_task.kiq(
            user_id=user_id,
            expired_at=expired_at,
            max_active_roadmaps=max_active_roadmaps,
            event_id=event_id,
        )
    except Exception as exc:
        logger.warning(
            "Taskiq subscription downgraded email dispatch failed (%s); falling back to direct delivery",
            type(exc).__name__,
        )
        await send_subscription_downgraded_email_task(
            user_id=user_id,
            expired_at=expired_at,
            max_active_roadmaps=max_active_roadmaps,
            event_id=event_id,
            raise_on_error=False,
        )


@broker.task
async def sync_schedule_blocks_to_google(schedule_id: str, user_id: str) -> None:
    """Outbound sync worker: syncs ScheduleBlock entities to Google Calendar (UC-17)."""
    from src.account.presentation.deps import (
        get_account_uow,
        get_calendar_connection_repository,
        get_calendar_provider,
        get_schedule_block_sync_port_dep,
        get_sync_schedule_blocks_use_case,
    )

    async with async_session_factory() as session:
        repo = get_calendar_connection_repository(session)
        provider = get_calendar_provider()
        block_port = get_schedule_block_sync_port_dep(session)
        uow = get_account_uow(session)
        uc = get_sync_schedule_blocks_use_case(
            repo=repo,
            provider=provider,
            block_port=block_port,
            uow=uow,
        )
        await uc.execute(schedule_id=UUID(schedule_id), user_id=UUID(user_id))


@broker.task
async def process_google_calendar_webhook(channel_id: str) -> None:
    """Inbound sync worker: processes Google Calendar push notifications (UC-17)."""
    from src.account.presentation.deps import (
        get_account_uow,
        get_calendar_connection_repository,
        get_calendar_provider,
        get_notification_repository,
        get_process_google_calendar_webhook_use_case,
        get_schedule_block_sync_port_dep,
    )

    async with async_session_factory() as session:
        repo = get_calendar_connection_repository(session)
        provider = get_calendar_provider()
        block_port = get_schedule_block_sync_port_dep(session)
        uow = get_account_uow(session)
        uc = get_process_google_calendar_webhook_use_case(
            repo=repo,
            provider=provider,
            block_port=block_port,
            uow=uow,
            notification_repo=get_notification_repository(session),
        )
        await uc.execute(channel_id=channel_id)


@broker.task(schedule=[{"cron": "0 * * * *"}])
async def renew_expiring_calendar_webhooks() -> int:
    """Cron sweeper: renews webhook watch channels expiring within 24 hours (UC-17)."""
    from src.account.presentation.deps import (
        get_account_uow,
        get_calendar_connection_repository,
        get_calendar_provider,
        get_notification_repository,
        get_renew_expiring_calendar_webhooks_use_case,
    )

    async with async_session_factory() as session:
        repo = get_calendar_connection_repository(session)
        provider = get_calendar_provider()
        uow = get_account_uow(session)
        uc = get_renew_expiring_calendar_webhooks_use_case(
            repo=repo,
            provider=provider,
            uow=uow,
            notification_repo=get_notification_repository(session),
        )
        return await uc.execute()


@broker.task(schedule=[{"cron": "0 */6 * * *"}])
async def reconcile_calendar_connections() -> int:
    """Cron sweeper: runs every 6 hours to reconcile active connections and catch missed events (UC-17)."""
    from src.account.presentation.deps import (
        get_account_uow,
        get_calendar_connection_repository,
        get_calendar_provider,
        get_notification_repository,
        get_process_google_calendar_webhook_use_case,
        get_reconcile_calendar_connections_use_case,
        get_renew_expiring_calendar_webhooks_use_case,
        get_schedule_block_sync_port_dep,
    )

    async with async_session_factory() as session:
        repo = get_calendar_connection_repository(session)
        provider = get_calendar_provider()
        notification_repo = get_notification_repository(session)
        uow = get_account_uow(session)
        uc = get_reconcile_calendar_connections_use_case(
            repo=repo,
            process_webhook_uc=get_process_google_calendar_webhook_use_case(
                repo=repo,
                provider=provider,
                block_port=get_schedule_block_sync_port_dep(session),
                notification_repo=notification_repo,
                uow=uow,
            ),
            renew_webhooks_uc=get_renew_expiring_calendar_webhooks_use_case(
                repo=repo,
                provider=provider,
                notification_repo=notification_repo,
                uow=uow,
            ),
            uow=uow,
        )
        return await uc.execute()


@broker.task
async def send_overdue_task_alert_email_task(
    email: str,
    overdue_task_titles: list[str],
    remaining_reschedule_budget: int,
    event_id: str | None = None,
    session_factory: Any = None,
) -> None:
    """Dispatches overdue tasks warning email asynchronously via Taskiq worker (UC-25, BUSR-23)."""
    from src.account.infrastructure.email.email_service import EmailService
    from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository

    handler_name = "account.overdue_task_alert_email_worker"
    parsed_event_id = UUID(event_id) if event_id else None
    session_maker = session_factory or async_session_factory

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            if await outbox_repo.is_event_processed(parsed_event_id, handler_name):
                logger.info(
                    "Overdue alert email already processed for event_id=%s; skipping duplicate",
                    parsed_event_id,
                )
                return

    await EmailService.send_overdue_alert_email(
        to_email=email,
        overdue_task_titles=overdue_task_titles,
        remaining_reschedule_budget=remaining_reschedule_budget,
        raise_on_error=True,
    )

    if parsed_event_id is not None:
        async with session_maker() as session:
            outbox_repo = SqlAlchemyOutboxRepository(session)
            await outbox_repo.mark_event_processed(parsed_event_id, handler_name)
            await session.commit()


async def _handle_overdue_task_alert_event(event_id: UUID, payload: dict[str, Any]) -> None:
    email = str(payload.get("email") or "").strip()
    if not email:
        return
    raw_titles = payload.get("overdue_task_titles")
    titles = [str(t) for t in raw_titles] if isinstance(raw_titles, list) else []
    budget = int(payload.get("remaining_reschedule_budget", 0))
    await send_overdue_task_alert_email_task.kiq(
        email=email,
        overdue_task_titles=titles,
        remaining_reschedule_budget=budget,
        event_id=str(event_id),
    )


async def _handle_official_schedule_applied_event(event_id: UUID, payload: dict[str, Any]) -> None:
    _ = event_id
    schedule_id = payload.get("schedule_id")
    user_id = payload.get("user_id")
    if schedule_id and user_id:
        await sync_schedule_blocks_to_google.kiq(
            schedule_id=str(schedule_id),
            user_id=str(user_id),
        )


async def _handle_study_session_completed_event(event_id: UUID, payload: dict[str, Any]) -> None:
    user_id = payload.get("user_id")
    if user_id:
        await aggregate_learner_srl_profile.kiq(
            user_id=str(user_id),
            event_id=str(event_id),
        )


async def _persist_notification_from_outbox(
    *,
    user_id: UUID,
    event_id: UUID,
    notification_type: str,
    title: str,
    content: str,
    resource_url: str | None = None,
    session_factory: Any = None,
) -> None:
    from src.account.application.use_cases.notifications import PersistNotificationUseCase
    from src.account.infrastructure.repositories.notification_repository import (
        SqlAlchemyNotificationRepository,
    )
    from src.account.infrastructure.repositories.user_repository import (
        SqlAlchemyUserRepository,
    )
    from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork

    session_maker = session_factory or async_session_factory
    async with session_maker() as session:
        if await SqlAlchemyUserRepository(session).find_by_id(user_id) is None:
            logger.info(
                "Skipping notification persistence for non-existent user_id=%s event_id=%s",
                user_id,
                event_id,
            )
            return
        use_case = PersistNotificationUseCase(
            notification_repo=SqlAlchemyNotificationRepository(session),
            uow=SqlAlchemyUnitOfWork(session),
        )
        await use_case.execute(
            user_id=user_id,
            event_id=event_id,
            notification_type=notification_type,
            title=title,
            content=content,
            resource_url=resource_url,
        )


async def _handle_persist_overdue_task_notification(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    raw_user_id = payload.get("user_id")
    if not raw_user_id:
        return
    raw_titles = payload.get("overdue_task_titles")
    titles = [str(t) for t in raw_titles] if isinstance(raw_titles, list) else []
    if titles:
        preview = ", ".join(titles[:3])
        extra = f" và {len(titles) - 3} nhiệm vụ khác" if len(titles) > 3 else ""
        content = f"Bạn có {len(titles)} nhiệm vụ quá hạn cần xử lý: {preview}{extra}."
    else:
        content = "Bạn có nhiệm vụ học tập đã quá hạn cần xem xét và điều chỉnh."
    await _persist_notification_from_outbox(
        user_id=UUID(str(raw_user_id)),
        event_id=event_id,
        notification_type="OVERDUE_TASK",
        title="Nhiệm vụ quá hạn cần xử lý",
        content=content,
        resource_url="/tasks",
    )


async def _handle_persist_schedule_applied_notification(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    raw_user_id = payload.get("user_id")
    if not raw_user_id:
        return
    await _persist_notification_from_outbox(
        user_id=UUID(str(raw_user_id)),
        event_id=event_id,
        notification_type="SCHEDULE_APPLIED",
        title="Lịch học chính thức đã được kích hoạt",
        content="Lịch học chính thức mới của bạn đã được áp dụng và sẵn sàng thực thi.",
        resource_url="/schedule",
    )


async def _handle_persist_session_completed_notification(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    raw_user_id = payload.get("user_id")
    if not raw_user_id:
        return
    raw_secs = payload.get("actual_duration_seconds")
    minutes = max(1, int(raw_secs) // 60) if isinstance(raw_secs, (int, float)) else 0
    content = (
        f"Chúc mừng! Bạn vừa hoàn thành phiên học tập kéo dài {minutes} phút."
        if minutes > 0
        else "Chúc mừng! Bạn vừa hoàn thành một phiên học tập mới."
    )
    await _persist_notification_from_outbox(
        user_id=UUID(str(raw_user_id)),
        event_id=event_id,
        notification_type="SESSION_COMPLETED",
        title="Hoàn thành phiên học tập",
        content=content,
        resource_url="/analytics",
    )


@broker.task(schedule=[{"cron": "*/5 * * * *"}])
async def sweep_expired_pending_payments(
    session_factory: Any = None,
    now: datetime | None = None,
    limit: int = 200,
) -> int:
    """Cron sweeper: transition overdue PENDING payment transactions to EXPIRED (UC-ACC-08)."""
    from src.account.application.use_cases.billing_lifecycle import ExpirePendingPaymentsUseCase
    from src.account.infrastructure.repositories.payment_transaction_repository import (
        SqlAlchemyPaymentTransactionRepository,
    )
    from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork
    from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository

    session_maker = session_factory or async_session_factory
    async with session_maker() as session:
        use_case = ExpirePendingPaymentsUseCase(
            payment_repo=SqlAlchemyPaymentTransactionRepository(session),
            outbox_repo=SqlAlchemyOutboxRepository(session),
            uow=SqlAlchemyUnitOfWork(session),
        )
        expired_count = await use_case.execute(now=now, limit=limit)
    if expired_count > 0:
        logger.info("Expired %d overdue PENDING payment transaction(s)", expired_count)
    return expired_count


@broker.task(schedule=[{"cron": "0 0 1 * *"}])
async def reset_monthly_ai_quotas(
    session_factory: Any = None,
    now: datetime | None = None,
    limit: int = 500,
) -> int:
    """Monthly cron: reset AI quota used_calls=0 on the 1st of each month (UC-ACC-09)."""
    from src.account.application.use_cases.billing_lifecycle import ResetMonthlyAIQuotaUseCase
    from src.account.infrastructure.repositories.user_repository import (
        SqlAlchemyUserRepository,
    )
    from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork

    session_maker = session_factory or async_session_factory
    async with session_maker() as session:
        use_case = ResetMonthlyAIQuotaUseCase(
            user_repo=SqlAlchemyUserRepository(session),
            uow=SqlAlchemyUnitOfWork(session),
        )
        reset_count = await use_case.execute(now=now, limit=limit)
    if reset_count > 0:
        logger.info("Reset monthly AI quota for %d user(s)", reset_count)
    return reset_count


@broker.task(schedule=[{"cron": "10 0 * * *"}])
async def downgrade_expired_premium_users(
    session_factory: Any = None,
    now: datetime | None = None,
    limit: int = 100,
) -> int:
    """Daily cron: downgrade expired PREMIUM users -> FREE and emit outbox event (UC-ACC-10)."""
    from src.account.application.use_cases.billing_lifecycle import (
        DowngradeExpiredPremiumUsersUseCase,
    )
    from src.account.infrastructure.repositories.user_repository import (
        SqlAlchemyUserRepository,
    )
    from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork
    from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository

    session_maker = session_factory or async_session_factory
    async with session_maker() as session:
        use_case = DowngradeExpiredPremiumUsersUseCase(
            user_repo=SqlAlchemyUserRepository(session),
            outbox_repo=SqlAlchemyOutboxRepository(session),
            uow=SqlAlchemyUnitOfWork(session),
        )
        downgraded_count = await use_case.execute(now=now, limit=limit)
    if downgraded_count > 0:
        logger.info("Downgraded %d expired PREMIUM user(s) to FREE", downgraded_count)
    return downgraded_count


async def _handle_user_upgraded_to_premium_notification(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    raw_user_id = payload.get("user_id")
    if not raw_user_id:
        return
    plan_code = str(payload.get("plan_code") or "PREMIUM_MONTHLY")
    plan_label = "Premium Hàng Năm" if plan_code == "PREMIUM_YEARLY" else "Premium Hàng Tháng"
    raw_expires = payload.get("premium_expires_at")
    expiry_suffix = f" (hiệu lực đến {str(raw_expires)[:10]})" if raw_expires else ""
    await _persist_notification_from_outbox(
        user_id=UUID(str(raw_user_id)),
        event_id=event_id,
        notification_type="BILLING_UPGRADED",
        title="Nâng cấp gói Premium thành công",
        content=(
            f"Gói {plan_label} của bạn đã được kích hoạt{expiry_suffix}. "
            "Hạn mức AI hàng tháng đã tăng lên 300 lượt và hỗ trợ tối đa 15 lộ trình hoạt động."
        ),
        resource_url="/settings",
    )


async def _handle_user_downgraded_to_free_notification(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    raw_user_id = payload.get("user_id")
    if not raw_user_id:
        return
    max_active = int(payload.get("max_active_roadmaps") or 3)
    await _persist_notification_from_outbox(
        user_id=UUID(str(raw_user_id)),
        event_id=event_id,
        notification_type="BILLING_DOWNGRADED",
        title="Gói Premium đã hết hạn",
        content=(
            f"Gói Premium của bạn đã hết hạn và tài khoản đã chuyển về gói Miễn phí "
            f"(30 lượt AI/tháng, ưu tiên các lộ trình có hạn hoàn thành gần nhất, tối đa {max_active} lộ trình hoạt động). "
            "Bạn có thể gia hạn bất cứ lúc nào để mở khóa lại toàn bộ lộ trình."
        ),
        resource_url="/settings",
    )


async def _handle_user_upgraded_email_event(event_id: UUID, payload: dict[str, Any]) -> None:
    raw_user_id = payload.get("user_id")
    if not raw_user_id:
        return
    plan_code = str(payload.get("plan_code") or "PREMIUM_MONTHLY")
    raw_txn_id = payload.get("transaction_id")
    raw_expires = payload.get("premium_expires_at")
    await dispatch_payment_success_email(
        user_id=str(raw_user_id),
        plan_code=plan_code,
        transaction_id=str(raw_txn_id) if raw_txn_id else None,
        premium_expires_at=str(raw_expires) if raw_expires else None,
        event_id=str(event_id),
    )


async def _handle_payment_failed_email_event(event_id: UUID, payload: dict[str, Any]) -> None:
    raw_user_id = payload.get("user_id")
    if not raw_user_id:
        return
    transaction_ref = str(payload.get("transaction_ref") or "N/A")
    plan_code = str(payload.get("plan_code") or "PREMIUM_MONTHLY")
    raw_amount = payload.get("amount_vnd")
    amount_vnd = int(raw_amount) if isinstance(raw_amount, (int, float)) else 99_000
    status = str(payload.get("status") or "FAILED")
    raw_reason = payload.get("failure_reason")
    failure_reason = str(raw_reason) if raw_reason else None
    await dispatch_payment_failed_email(
        user_id=str(raw_user_id),
        transaction_ref=transaction_ref,
        plan_code=plan_code,
        amount_vnd=amount_vnd,
        status=status,
        failure_reason=failure_reason,
        event_id=str(event_id),
    )


async def _handle_user_downgraded_email_event(event_id: UUID, payload: dict[str, Any]) -> None:
    raw_user_id = payload.get("user_id")
    if not raw_user_id:
        return
    raw_expired = payload.get("expired_at")
    max_active = int(payload.get("max_active_roadmaps") or 3)
    await dispatch_subscription_downgraded_email(
        user_id=str(raw_user_id),
        expired_at=str(raw_expired) if raw_expired else None,
        max_active_roadmaps=max_active,
        event_id=str(event_id),
    )


register_outbox_handler(
    "OverdueTaskAlertEvent",
    "account.overdue_task_alert_email",
    _handle_overdue_task_alert_event,
)
register_outbox_handler(
    "OverdueTaskAlertEvent",
    "account.persist_overdue_task_notification",
    _handle_persist_overdue_task_notification,
)
register_outbox_handler(
    "OfficialScheduleAppliedEvent",
    "account.sync_schedule_blocks_to_google",
    _handle_official_schedule_applied_event,
)
register_outbox_handler(
    "OfficialScheduleAppliedEvent",
    "account.persist_schedule_applied_notification",
    _handle_persist_schedule_applied_notification,
)
register_outbox_handler(
    "StudySessionCompletedEvent",
    "account.aggregate_learner_srl_profile",
    _handle_study_session_completed_event,
)
register_outbox_handler(
    "StudySessionCompletedEvent",
    "account.persist_session_completed_notification",
    _handle_persist_session_completed_notification,
)
register_outbox_handler(
    "UserUpgradedToPremiumEvent",
    "account.user_upgraded_notification",
    _handle_user_upgraded_to_premium_notification,
)
register_outbox_handler(
    "UserUpgradedToPremiumEvent",
    "account.user_upgraded_email",
    _handle_user_upgraded_email_event,
)
register_outbox_handler(
    "PaymentFailedEvent",
    "account.payment_failed_email",
    _handle_payment_failed_email_event,
)
register_outbox_handler(
    "UserDowngradedToFreeEvent",
    "account.user_downgraded_notification",
    _handle_user_downgraded_to_free_notification,
)
register_outbox_handler(
    "UserDowngradedToFreeEvent",
    "account.user_downgraded_email",
    _handle_user_downgraded_email_event,
)


@broker.task(schedule=[{"cron": "30 2 * * *"}])
async def sweep_expired_pdpl_data(
    *,
    session_factory: Any = None,
    now: datetime | None = None,
    batch_size: int = 500,
) -> dict[str, int]:
    """Daily 02:30 UTC PDPL data retention sweeper (notifications, logs, workflows, outbox)."""
    from datetime import timedelta

    from sqlalchemy import delete, select

    from src.account.infrastructure.orm.notification_orm import NotificationORM
    from src.account.infrastructure.orm.user_orm import AIUsageLogORM
    from src.shared_kernel.config import get_settings
    from src.shared_kernel.infrastructure.workflow.retention import (
        purge_expired_processed_outbox_events,
        purge_expired_workflow_runs,
        scrub_expired_workflow_clarifications,
    )

    settings = get_settings()
    effective_now = now or datetime.now(UTC)
    if effective_now.tzinfo is None:
        effective_now = effective_now.replace(tzinfo=UTC)

    notif_cutoff = effective_now - timedelta(days=settings.retention_notifications_days)
    wf_cutoff = effective_now - timedelta(days=settings.retention_workflow_runs_days)
    clarif_cutoff = effective_now - timedelta(days=settings.retention_clarification_days)
    outbox_cutoff = effective_now - timedelta(days=settings.retention_outbox_processed_days)
    ai_log_cutoff = effective_now - timedelta(days=settings.retention_ai_usage_logs_days)

    session_maker = session_factory or async_session_factory
    summary: dict[str, int] = {
        "notifications_deleted": 0,
        "ai_usage_logs_deleted": 0,
        "workflow_runs_deleted": 0,
        "workflow_clarifications_scrubbed": 0,
        "outbox_events_deleted": 0,
    }

    async with session_maker() as session:
        async with session.begin():
            notif_ids = list(
                (
                    await session.execute(
                        select(NotificationORM.id)
                        .where(NotificationORM.created_at < notif_cutoff)
                        .order_by(NotificationORM.created_at.asc())
                        .limit(max(1, min(batch_size, 2000)))
                    )
                )
                .scalars()
                .all()
            )
            if notif_ids:
                await session.execute(
                    delete(NotificationORM).where(NotificationORM.id.in_(notif_ids))
                )
                summary["notifications_deleted"] = len(notif_ids)

            ai_log_ids = list(
                (
                    await session.execute(
                        select(AIUsageLogORM.id)
                        .where(AIUsageLogORM.created_at < ai_log_cutoff)
                        .order_by(AIUsageLogORM.created_at.asc())
                        .limit(max(1, min(batch_size, 2000)))
                    )
                )
                .scalars()
                .all()
            )
            if ai_log_ids:
                await session.execute(delete(AIUsageLogORM).where(AIUsageLogORM.id.in_(ai_log_ids)))
                summary["ai_usage_logs_deleted"] = len(ai_log_ids)

            summary["workflow_runs_deleted"] = await purge_expired_workflow_runs(
                session, cutoff=wf_cutoff, batch_size=batch_size
            )
            summary[
                "workflow_clarifications_scrubbed"
            ] = await scrub_expired_workflow_clarifications(
                session, cutoff=clarif_cutoff, batch_size=batch_size
            )
            summary["outbox_events_deleted"] = await purge_expired_processed_outbox_events(
                session, cutoff=outbox_cutoff, batch_size=batch_size
            )

    logger.info("pdpl_retention_sweeper_completed summary=%s", summary)
    return summary

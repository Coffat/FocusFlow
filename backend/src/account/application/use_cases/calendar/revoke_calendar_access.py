from uuid import uuid5

from src.account.application.ports.calendar_connection_repository_port import (
    CalendarConnectionRepositoryPort,
)
from src.account.application.ports.notification_repository_port import (
    NotificationRepositoryPort,
)
from src.account.domain.models.calendar_connection import CalendarConnection


async def revoke_calendar_access(
    connection: CalendarConnection,
    repository: CalendarConnectionRepositoryPort,
    notification_repo: NotificationRepositoryPort,
) -> None:
    """Mark a connection REVOKED and tell the learner (FR-CALENDAR-002). The caller commits."""
    # Keyed on the channel so concurrent sweeps notify once and a later reconnect notifies again.
    event_id = uuid5(connection.id, f"calendar-revoked:{connection.channel_id}")
    connection.mark_revoked(reason="Google Calendar access was revoked")
    await repository.save(connection)
    await notification_repo.create_idempotent(
        user_id=connection.user_id,
        notification_type="CALENDAR_REVOKED",
        title="Mất kết nối Google Calendar",
        content=(
            "FocusFlow không còn quyền truy cập Google Calendar của bạn. "
            "Lịch vẫn được lập theo thời gian rảnh đã cấu hình; hãy kết nối lại để tính lịch bận."
        ),
        event_id=event_id,
        resource_url="/settings",
    )

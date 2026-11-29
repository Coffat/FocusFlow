from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.application.ports.calendar_connection_repository_port import (
    CalendarConnectionRepositoryPort,
)
from src.account.domain.models.availability import parse_time_str
from src.account.domain.ports.calendar_provider_port import CalendarProviderPort
from src.account.infrastructure.adapters.google_calendar_adapter import GoogleCalendarAdapter
from src.account.infrastructure.orm.availability_orm import (
    AvailabilityORM,
    AvailabilitySlotORM,
)
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.infrastructure.repositories.availability_repository import INT_TO_DAY
from src.account.infrastructure.repositories.calendar_connection_repository import (
    SqlAlchemyCalendarConnectionRepository,
)
from src.account.public_api import (
    ExternalCalendarBusyBlockDTO,
    WeeklyAvailabilityQueryPort,
    WeeklyAvailabilitySnapshotDTO,
    WeeklyAvailabilityWindowDTO,
)
from src.shared_kernel.config import get_settings
from src.shared_kernel.infrastructure.security.encryption import decrypt_token

_PROVIDER_SOURCE_MAP: dict[str, str] = {
    "GOOGLE": "GOOGLE_CALENDAR",
    "OUTLOOK": "OUTLOOK_CALENDAR",
    "LOCAL_MOCK": "LOCAL_MOCK_CALENDAR",
}


def _resolve_timezone(tz_name: str | None) -> tuple[str, ZoneInfo]:
    candidate = (tz_name or "Asia/Ho_Chi_Minh").strip() or "Asia/Ho_Chi_Minh"
    try:
        return candidate, ZoneInfo(candidate)
    except ZoneInfoNotFoundError:
        return "Asia/Ho_Chi_Minh", ZoneInfo("Asia/Ho_Chi_Minh")


def _slot_duration_minutes(start: time, end: time, end_day_offset: int) -> int:
    start_m = start.hour * 60 + start.minute
    end_m = end.hour * 60 + end.minute + (end_day_offset * 1440)
    return max(0, end_m - start_m)


class SqlAlchemyWeeklyAvailabilityQueryAdapter(WeeklyAvailabilityQueryPort):
    """Read-only adapter returning weekly availability windows and external busy blocks."""

    def __init__(
        self,
        session: AsyncSession,
        calendar_repo: CalendarConnectionRepositoryPort | None = None,
        calendar_provider: CalendarProviderPort | None = None,
    ) -> None:
        self._session = session
        self._calendar_repo = calendar_repo or SqlAlchemyCalendarConnectionRepository(session)
        self._calendar_provider = calendar_provider

    async def _load_user_timezone(self, user_id: UUID) -> tuple[str, ZoneInfo]:
        tz_row = (
            await self._session.execute(select(UserORM.timezone).where(UserORM.id == user_id))
        ).scalar_one_or_none()
        return _resolve_timezone(tz_row)

    def _resolve_calendar_provider(self, provider: str) -> CalendarProviderPort | None:
        if self._calendar_provider is not None:
            return self._calendar_provider
        if provider.upper() != "GOOGLE":
            return None
        settings = get_settings()
        provider_name = settings.calendar_provider.strip().lower()
        if provider_name not in ("google", "google_calendar"):
            return None
        if not settings.google_client_id.strip() or not settings.google_client_secret.strip():
            return None
        return GoogleCalendarAdapter(settings=settings)

    async def _load_external_busy_blocks(
        self,
        *,
        user_id: UUID,
        week_start: date,
        week_end: date,
        user_tz: ZoneInfo,
    ) -> tuple[ExternalCalendarBusyBlockDTO, ...]:
        if week_end < week_start:
            return ()

        connections = await self._calendar_repo.get_by_user_id(user_id)
        active_connections = [
            conn for conn in connections if conn.is_active and conn.oauth_refresh_token_encrypted
        ]
        if not active_connections:
            return ()

        time_min = datetime.combine(week_start, time.min, tzinfo=user_tz).astimezone(UTC)
        time_max = datetime.combine(
            week_end + timedelta(days=1), time.min, tzinfo=user_tz
        ).astimezone(UTC)

        busy_blocks: list[ExternalCalendarBusyBlockDTO] = []
        encryption_key = get_settings().calendar_encryption_key

        for conn in active_connections:
            provider_client = self._resolve_calendar_provider(conn.provider)
            if provider_client is None:
                continue
            try:
                refresh_token = decrypt_token(
                    conn.oauth_refresh_token_encrypted,
                    key=encryption_key,
                )
                calendar_ids = conn.source_calendars_json or ["primary"]
                intervals = await provider_client.get_free_busy_intervals(
                    refresh_token=refresh_token,
                    calendar_ids=calendar_ids,
                    time_min=time_min,
                    time_max=time_max,
                )
                source = _PROVIDER_SOURCE_MAP.get(conn.provider.upper(), conn.provider.upper())
                for interval in intervals:
                    if interval.end_time <= interval.start_time:
                        continue
                    busy_blocks.append(
                        ExternalCalendarBusyBlockDTO(
                            start_at=interval.start_time,
                            end_at=interval.end_time,
                            summary="Busy",
                            source=source,
                        )
                    )
            except Exception:
                # Degrade gracefully when external calendar cannot be queried or decrypted.
                continue

        busy_blocks.sort(key=lambda b: (b.start_at, b.end_at))
        return tuple(busy_blocks)

    async def get_weekly_availability_snapshot(
        self,
        user_id: UUID,
        week_start: date,
        week_end: date,
    ) -> WeeklyAvailabilitySnapshotDTO:
        tz_name, user_tz = await self._load_user_timezone(user_id)
        external_busy_blocks = await self._load_external_busy_blocks(
            user_id=user_id,
            week_start=week_start,
            week_end=week_end,
            user_tz=user_tz,
        )

        avail_orm = (
            await self._session.execute(
                select(AvailabilityORM).where(AvailabilityORM.user_id == user_id)
            )
        ).scalar_one_or_none()

        if avail_orm is None:
            return WeeklyAvailabilitySnapshotDTO(
                user_id=user_id,
                week_start=week_start,
                week_end=week_end,
                availability_mode=None,
                daily_capacity_minutes=None,
                daily_capacity_by_day={},
                windows=(),
                external_busy_blocks=external_busy_blocks,
                timezone=tz_name,
            )

        mode_raw = avail_orm.mode.strip().upper()
        availability_mode: Literal["MODE_A", "MODE_B"] = (
            "MODE_B" if mode_raw == "MODE_B" else "MODE_A"
        )
        target_slot_type = "FIXED" if availability_mode == "MODE_B" else "ALLOWED"

        slots_res = await self._session.execute(
            select(AvailabilitySlotORM)
            .where(AvailabilitySlotORM.availability_id == avail_orm.id)
            .order_by(AvailabilitySlotORM.day_of_week.asc(), AvailabilitySlotORM.start_time.asc())
        )
        all_slots = list(slots_res.scalars().all())

        daily_quotas: dict[str, Any] = dict(avail_orm.daily_quotas or {})
        daily_capacity_by_day: dict[str, int] = {}
        windows: list[WeeklyAvailabilityWindowDTO] = []

        for day_num in range(7):
            day_name = INT_TO_DAY[day_num]
            day_cfg: dict[str, Any] = dict(daily_quotas.get(day_name) or {})
            enabled = bool(day_cfg.get("enabled", True))
            if not enabled:
                daily_capacity_by_day[day_name] = 0
                continue

            day_slots = [
                slot
                for slot in all_slots
                if slot.day_of_week == day_num
                and slot.slot_type == target_slot_type
                and slot.is_active
            ]

            if availability_mode == "MODE_B":
                day_minutes = sum(
                    _slot_duration_minutes(s.start_time, s.end_time, s.end_day_offset)
                    for s in day_slots
                )
                daily_capacity_by_day[day_name] = day_minutes
                for slot in day_slots:
                    windows.append(
                        WeeklyAvailabilityWindowDTO(
                            day_of_week=day_num,
                            day_name=day_name,
                            start_time=slot.start_time,
                            end_time=slot.end_time,
                            energy_level=slot.energy_level or "MEDIUM",
                            end_day_offset=slot.end_day_offset,
                            slot_type=slot.slot_type,
                        )
                    )
            else:
                quota_hours = float(day_cfg.get("quota_hours", 2.0))
                daily_capacity_by_day[day_name] = max(0, int(round(quota_hours * 60)))
                if day_slots:
                    for slot in day_slots:
                        windows.append(
                            WeeklyAvailabilityWindowDTO(
                                day_of_week=day_num,
                                day_name=day_name,
                                start_time=slot.start_time,
                                end_time=slot.end_time,
                                energy_level=slot.energy_level or "MEDIUM",
                                end_day_offset=slot.end_day_offset,
                                slot_type=slot.slot_type,
                            )
                        )
                else:
                    window_cfg: dict[str, Any] = dict(day_cfg.get("allowed_window") or {})
                    start_t = parse_time_str(str(window_cfg.get("start", "07:00")))
                    end_t = parse_time_str(str(window_cfg.get("end", "23:00")))
                    windows.append(
                        WeeklyAvailabilityWindowDTO(
                            day_of_week=day_num,
                            day_name=day_name,
                            start_time=start_t,
                            end_time=end_t,
                            energy_level="MEDIUM",
                            end_day_offset=0,
                            slot_type="ALLOWED",
                        )
                    )

        enabled_caps = [mins for mins in daily_capacity_by_day.values() if mins > 0]
        daily_capacity_minutes = max(enabled_caps) if enabled_caps else 0

        return WeeklyAvailabilitySnapshotDTO(
            user_id=user_id,
            week_start=week_start,
            week_end=week_end,
            availability_mode=availability_mode,
            daily_capacity_minutes=daily_capacity_minutes,
            daily_capacity_by_day=daily_capacity_by_day,
            windows=tuple(windows),
            external_busy_blocks=external_busy_blocks,
            timezone=tz_name,
        )

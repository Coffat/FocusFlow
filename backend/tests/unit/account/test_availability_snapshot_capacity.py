"""DEF-T08: quỹ phút tuần gửi sang Planning phải tính từ tổng giờ chưa làm tròn."""

from typing import cast

import pytest

from src.account.application.ports.availability_repository_port import AvailabilityRepositoryPort
from src.account.domain.models.availability import (
    AvailabilityMode,
    AvailabilityProfile,
    DaySchedule,
    TimeSlot,
    WeeklySchedule,
)
from src.account.infrastructure.adapters.availability_query_adapter import (
    SqlAlchemyAvailabilityQueryAdapter,
)
from src.shared_kernel.domain.base import generate_uuid7


class _SingleProfileRepository:
    def __init__(self, profile: AvailabilityProfile) -> None:
        self._profile = profile

    async def get_by_user_id(self, _user_id: object) -> AvailabilityProfile:
        return self._profile


@pytest.mark.parametrize(
    ("mode", "day", "expected_minutes"),
    [
        (AvailabilityMode.MODE_A, DaySchedule(enabled=True, quota_hours=2.25), 135),
        (AvailabilityMode.MODE_A, DaySchedule(enabled=True, quota_hours=1.15), 69),
        (
            AvailabilityMode.MODE_B,
            DaySchedule(
                enabled=True, quota_hours=0, time_slots=(TimeSlot.from_str("19:00", "20:10"),)
            ),
            70,
        ),
    ],
)
async def test_weekly_capacity_is_not_derived_from_rounded_hours(
    mode: AvailabilityMode, day: DaySchedule, expected_minutes: int
) -> None:
    user_id = generate_uuid7()
    profile = AvailabilityProfile.create_default(user_id)
    profile.mode = mode
    profile.weekly_schedule = WeeklySchedule(days={"monday": day})
    adapter = SqlAlchemyAvailabilityQueryAdapter(
        cast(AvailabilityRepositoryPort, _SingleProfileRepository(profile))
    )

    snapshot = await adapter.get_active_availability(user_id)

    assert snapshot is not None
    assert snapshot.weekly_capacity_minutes == expected_minutes

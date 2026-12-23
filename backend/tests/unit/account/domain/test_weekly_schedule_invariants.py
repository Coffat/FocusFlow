import pytest

from src.account.domain.exceptions.availability import (
    InsufficientWeeklyAvailabilityException,
    OverlappingTimeSlotsException,
)
from src.account.domain.models.availability import (
    AvailabilityMode,
    AvailabilityProfile,
    DaySchedule,
    TimeSlot,
    WeeklySchedule,
)
from src.shared_kernel.domain.base import generate_uuid7


def test_tc_ws_01_default_schedule_16_hours_valid() -> None:
    user_id = generate_uuid7()
    profile = AvailabilityProfile.create_default(user_id)
    assert profile.mode == AvailabilityMode.MODE_A
    total_hours = profile.weekly_schedule.calculate_total_weekly_hours(AvailabilityMode.MODE_A)
    assert total_hours == 16.0
    # Invariants pass without error
    profile.weekly_schedule.validate_invariants(AvailabilityMode.MODE_A)


def test_tc_ws_02_total_below_1_hour_raises() -> None:
    days = {
        "monday": DaySchedule(enabled=True, quota_hours=0.5),
        "tuesday": DaySchedule(enabled=False, quota_hours=0.0),
        "wednesday": DaySchedule(enabled=False, quota_hours=0.0),
        "thursday": DaySchedule(enabled=False, quota_hours=0.0),
        "friday": DaySchedule(enabled=False, quota_hours=0.0),
        "saturday": DaySchedule(enabled=False, quota_hours=0.0),
        "sunday": DaySchedule(enabled=False, quota_hours=0.0),
    }
    sched = WeeklySchedule(days=days)
    with pytest.raises(InsufficientWeeklyAvailabilityException) as exc_info:
        sched.validate_invariants(AvailabilityMode.MODE_A)
    assert exc_info.value.code == "INSUFFICIENT_WEEKLY_AVAILABILITY"
    assert exc_info.value.details["total_hours"] == 0.5
    assert exc_info.value.details["min_required"] == 1.0


@pytest.mark.parametrize(
    ("mode", "day"),
    [
        (AvailabilityMode.MODE_A, DaySchedule(enabled=True, quota_hours=0.99)),
        (
            AvailabilityMode.MODE_B,
            DaySchedule(
                enabled=True, quota_hours=0, time_slots=(TimeSlot.from_str("19:00", "19:59"),)
            ),
        ),
    ],
)
def test_weekly_minimum_is_checked_before_rounding(
    mode: AvailabilityMode, day: DaySchedule
) -> None:
    """DEF-T07: tổng tuần ngay dưới 1 giờ không được làm tròn thành hợp lệ."""
    with pytest.raises(InsufficientWeeklyAvailabilityException) as exc_info:
        WeeklySchedule(days={"monday": day}).validate_invariants(mode)
    assert exc_info.value.details["total_hours"] < 1.0


def test_tc_ws_03_mode_b_calculation_and_validation() -> None:
    days = {
        "monday": DaySchedule(
            enabled=True,
            quota_hours=2.0,
            time_slots=(TimeSlot.from_str("19:00", "21:00"),),
        ),
        "tuesday": DaySchedule(
            enabled=True,
            quota_hours=1.5,
            time_slots=(TimeSlot.from_str("20:00", "21:30"),),
        ),
        "wednesday": DaySchedule(enabled=False, quota_hours=0.0, time_slots=()),
        "thursday": DaySchedule(enabled=False, quota_hours=0.0, time_slots=()),
        "friday": DaySchedule(enabled=False, quota_hours=0.0, time_slots=()),
        "saturday": DaySchedule(enabled=False, quota_hours=0.0, time_slots=()),
        "sunday": DaySchedule(enabled=False, quota_hours=0.0, time_slots=()),
    }
    sched = WeeklySchedule(days=days)
    # Monday = 2.0h, Tuesday = 1.5h -> total = 3.5h
    assert sched.calculate_total_weekly_hours(AvailabilityMode.MODE_B) == 3.5
    sched.validate_invariants(AvailabilityMode.MODE_B)


@pytest.mark.parametrize(("first_day", "next_day"), [("monday", "tuesday"), ("sunday", "monday")])
@pytest.mark.parametrize("next_start", ["01:00", "02:00"])
def test_mode_b_checks_overnight_overlap_across_days(
    first_day: str, next_day: str, next_start: str
) -> None:
    schedule = WeeklySchedule(
        days={
            next_day: DaySchedule(True, 0, (TimeSlot.from_str(next_start, "03:00"),)),
            first_day: DaySchedule(True, 0, (TimeSlot.from_str("23:00", "02:00", 1),)),
        }
    )

    if next_start == "01:00":
        with pytest.raises(OverlappingTimeSlotsException):
            schedule.validate_invariants(AvailabilityMode.MODE_B)
    else:
        schedule.validate_invariants(AvailabilityMode.MODE_B)

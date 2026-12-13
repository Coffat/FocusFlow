"""White-box basis-path tests for ``HybridAvailabilityRuleEngine.validate_daily_ceiling``.

Control-flow graph (Chương 6, Hình/Bảng kiểm thử hộp trắng):

    D1: ``not day_schedule or not day_schedule.enabled``  (compound: C1a missing, C1b disabled)
    D2: ``total_minutes > 0``                              (only reached when D1 is True)
    D3: ``total_minutes > ceiling_minutes``                (only reached when D1 is False)

Cyclomatic complexity V(G) = 3 predicates + 1 = 4 independent paths:

    WB-P1  D1=T → D2=T  → invalid, overflow = total
    WB-P2  D1=T → D2=F  → valid
    WB-P3  D1=F → D3=T  → invalid, overflow = total − ceiling
    WB-P4  D1=F → D3=F  → valid, overflow = 0

Extra cases give condition coverage for D1 (C1a vs C1b), boundary values around the
ceiling for D3 (ceiling, ceiling+1) and the fractional-hour truncation ``int(quota*60)``.
"""

from __future__ import annotations

import pytest

from src.account.domain.models.availability import (
    AvailabilityMode,
    AvailabilityProfile,
    DaySchedule,
    TimeSlot,
    WeeklySchedule,
)
from src.account.domain.services.hybrid_availability_rule_engine import (
    HybridAvailabilityRuleEngine,
)
from src.shared_kernel.domain.base import generate_uuid7

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _profile(monday_quota: float = 2.0) -> AvailabilityProfile:
    days = {d: DaySchedule(enabled=False, quota_hours=0.0, time_slots=()) for d in DAYS}
    days["monday"] = DaySchedule(
        enabled=True,
        quota_hours=monday_quota,
        time_slots=(TimeSlot.from_str("19:00", "21:00"),),
    )
    return AvailabilityProfile(
        user_id=generate_uuid7(),
        mode=AvailabilityMode.MODE_A,
        weekly_schedule=WeeklySchedule(days=days),
    )


def test_wb_p1_disabled_day_with_work_is_invalid() -> None:
    res = HybridAvailabilityRuleEngine.validate_daily_ceiling(_profile(), "tuesday", 45)
    assert res.is_valid is False
    assert res.overflow_minutes == 45
    assert "tuesday" in res.violation_reasons[0]


def test_wb_p1b_missing_day_with_work_is_invalid() -> None:
    """Condition coverage for D1: C1a (schedule missing) true, independent of C1b."""
    res = HybridAvailabilityRuleEngine.validate_daily_ceiling(_profile(), "holiday", 30)
    assert res.is_valid is False
    assert res.overflow_minutes == 30


def test_wb_p2_disabled_day_without_work_is_valid() -> None:
    res = HybridAvailabilityRuleEngine.validate_daily_ceiling(_profile(), "sunday", 0)
    assert res.is_valid is True


def test_wb_p3_enabled_day_over_ceiling_reports_overflow() -> None:
    res = HybridAvailabilityRuleEngine.validate_daily_ceiling(_profile(2.0), "monday", 150)
    assert res.is_valid is False
    assert res.overflow_minutes == 30


def test_wb_p4_enabled_day_within_ceiling_is_valid() -> None:
    res = HybridAvailabilityRuleEngine.validate_daily_ceiling(_profile(2.0), "monday", 90)
    assert res.is_valid is True
    assert res.overflow_minutes == 0


@pytest.mark.parametrize(
    ("quota_hours", "total", "valid", "overflow"),
    [
        (2.0, 120, True, 0),  # D3 boundary: total == ceiling
        (2.0, 121, False, 1),  # D3 boundary: ceiling + 1
        (1.5, 90, True, 0),  # fractional quota → 90-minute ceiling
        (1.01, 61, False, 1),  # int(60.6) = 60 → truncation, not rounding
    ],
)
def test_wb_d3_boundaries(quota_hours: float, total: int, valid: bool, overflow: int) -> None:
    res = HybridAvailabilityRuleEngine.validate_daily_ceiling(
        _profile(quota_hours), "monday", total
    )
    assert res.is_valid is valid
    assert res.overflow_minutes == overflow


def test_wb_day_name_is_case_insensitive() -> None:
    res = HybridAvailabilityRuleEngine.validate_daily_ceiling(_profile(2.0), "MONDAY", 121)
    assert res.is_valid is False
    assert res.overflow_minutes == 1

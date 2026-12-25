"""EXP-19 (24/12/2026) D02: a hyphenated "Stress-Test" title was cut across two days."""

from datetime import date
from typing import Any

import pytest

from src.planning.domain.services.spatio_temporal_engine import (
    NonSplittableTaskClassifier,
    SpatioTemporalRuleEngine,
)
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)

D02_TITLE = "Stress-Test & Benchmark Resilient Proxy Middleware Under Load"


def _slot(day: str, end: str) -> AvailabilitySlotDTO:
    return AvailabilitySlotDTO(
        day_of_week=day, start_time="19:00", end_time=end, end_day_offset=0, is_active=True
    )


def _block_dates(title: str) -> set[str]:
    # Monday offers 60 minutes, Tuesday 90: a splittable 90-minute task starts on Monday.
    task: dict[str, Any] = {
        "task_id": "t1",
        "title": title,
        "task_type": "REVIEW",
        "estimated_minutes": 90,
    }
    result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
        [task],
        AvailabilityConfigurationDTO(
            mode="MODE_B",
            timezone="Asia/Ho_Chi_Minh",
            daily_quota_minutes={},
            default_daily_quota_minutes=0,
            availability_slots=[_slot("monday", "20:00"), _slot("tuesday", "20:30")],
            disabled_weekdays=[],
        ),
        start_date=date(2026, 11, 2),
        target_date=date(2026, 11, 3),
    )
    return {str(b["block_date"])[:10] for b in result.schedule_blocks}


def test_hyphenated_stress_test_is_scheduled_in_one_sitting() -> None:
    assert _block_dates(D02_TITLE) == {"2026-11-03"}


def test_ordinary_task_may_still_span_two_days() -> None:
    assert _block_dates("Refactor the proxy middleware") == {"2026-11-02", "2026-11-03"}


@pytest.mark.parametrize(
    "title",
    [
        D02_TITLE,
        "Load-Testing the Proxy at 2000 RPS",
        "JLPT N3 Mock-Test 1",
        "Full-Test số 3",
        "Timed-Exam: System Design",
        "Benchmark-Test the Raft cluster",
    ],
)
def test_hyphenated_titles_are_non_splittable(title: str) -> None:
    assert NonSplittableTaskClassifier.classify({"title": title}) == (True, "DETERMINISTIC_RULE")


@pytest.mark.parametrize(
    "title",
    [
        "Final CIS Benchmark Audit with kube-bench (>= 90%)",
        "Run Baseline CIS Benchmark Audit with kube-bench",
    ],
)
def test_cis_benchmark_standard_stays_splittable(title: str) -> None:
    assert NonSplittableTaskClassifier.is_non_splittable({"title": title}) is False

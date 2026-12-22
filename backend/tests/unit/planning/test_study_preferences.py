from datetime import date

from src.evaluation.public_api import DominoSlotSearchRequestDTO, create_domino_shift_engine
from src.planning.application.services.domino_shift_orchestrator import to_domino_availability
from src.planning.domain.services.spatio_temporal_engine import SpatioTemporalRuleEngine
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)
from src.shared_kernel.domain.study_preferences import StudyPreferences, StudyWindow

MONDAY = date(2026, 12, 21)


def test_priority_and_energy_in_new_schedule() -> None:
    config = AvailabilityConfigurationDTO(
        mode="MODE_B",
        availability_slots=(
            AvailabilitySlotDTO(0, "08:00", "09:00"),
            AvailabilitySlotDTO(0, "19:00", "20:00"),
        ),
        preferences=StudyPreferences(
            (StudyWindow(0, 480, 540, "LOW"), StudyWindow(0, 1140, 1200, "HIGH")), ("MORNING",)
        ),
    )
    result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
        [
            {"task_id": "light", "estimated_minutes": 60, "priority_rank": 2},
            {"task_id": "important", "estimated_minutes": 60, "priority_rank": 1},
        ],
        config,
        start_date=MONDAY,
        target_date=MONDAY,
        soft_pacing_v2_enabled=False,
    )
    starts = {t["task_id"]: str(t["scheduled_start"])[11:16] for t in result.tasks}
    assert starts == {"important": "19:00", "light": "08:00"}


def test_shift_uses_habit_inside_allowed_window_and_falls_back_when_too_short() -> None:
    for end, expected in [(1200, 18), (1110, 8)]:
        config = AvailabilityConfigurationDTO(
            preferences=StudyPreferences((StudyWindow(0, 480, end),), ("EVENING",)),
        )
        slot = create_domino_shift_engine().find_earliest_slot(
            DominoSlotSearchRequestDTO(
                earliest_date=MONDAY,
                duration_minutes=60,
                availability=to_domino_availability(config),
                horizon_days=0,
            )
        )
        assert slot and slot.start_time.hour == expected


def test_preferred_evening_must_not_strand_a_successor() -> None:
    config = AvailabilityConfigurationDTO(
        mode="MODE_B",
        availability_slots=(
            AvailabilitySlotDTO(0, "08:00", "09:00"),
            AvailabilitySlotDTO(0, "19:00", "20:00"),
        ),
        preferences=StudyPreferences(
            (StudyWindow(0, 480, 540, "LOW"), StudyWindow(0, 1140, 1200, "HIGH")), ("EVENING",)
        ),
    )
    result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
        [{"task_id": "a", "estimated_minutes": 60}, {"task_id": "b", "estimated_minutes": 60}],
        config,
        start_date=MONDAY,
        target_date=MONDAY,
        dependencies=[{"predecessor_id": "a", "successor_id": "b"}],
        soft_pacing_v2_enabled=False,
    )
    assert [str(t["scheduled_start"])[11:16] for t in result.tasks] == ["08:00", "19:00"]


def test_unchanged_windows_retain_energy_when_saving_availability() -> None:
    from dataclasses import replace
    from uuid import uuid4

    from src.account.application.use_cases.availability.mappers import (
        from_weekly_schedule_dto,
        to_weekly_schedule_dto,
    )
    from src.account.domain.models.availability import AllowedWindow, AvailabilityProfile

    profile = AvailabilityProfile.create_default(uuid4())
    week = profile.weekly_schedule
    day = week.days["monday"]
    week.days["monday"] = replace(
        day,
        allowed_window=AllowedWindow("08:00", "10:00", "HIGH"),
        additional_allowed_windows=(AllowedWindow("19:00", "21:00", "LOW"),),
        time_slots=tuple(replace(slot, energy_level="HIGH") for slot in day.time_slots),
    )
    saved = from_weekly_schedule_dto(to_weekly_schedule_dto(week), existing_profile=profile)
    assert saved.days["monday"] == week.days["monday"]


def test_domino_retries_chronologically_to_keep_dependent_work_on_time() -> None:
    from datetime import UTC, datetime
    from uuid import uuid4

    from src.evaluation.public_api import (
        DominoDependencyInputDTO,
        DominoShiftRequestDTO,
        DominoTaskInputDTO,
    )

    pause = date(2026, 12, 20)
    tasks = tuple(
        DominoTaskInputDTO(
            uuid4(),
            str(hour),
            "TODO",
            pause,
            datetime(2026, 12, 20, hour, tzinfo=UTC),
            datetime(2026, 12, 20, hour + 1, tzinfo=UTC),
            60,
        )
        for hour in (8, 9)
    )
    config = AvailabilityConfigurationDTO(
        preferences=StudyPreferences(
            (StudyWindow(0, 480, 540, "LOW"), StudyWindow(0, 1140, 1200, "HIGH")), ("EVENING",)
        ),
    )
    result = create_domino_shift_engine().compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=pause,
            pause_end_date=pause,
            current_local_date=pause,
            target_date=MONDAY,
            tasks=tasks,
            blocks=(),
            dependencies=(DominoDependencyInputDTO(tasks[0].task_id, tasks[1].task_id),),
            availability=to_domino_availability(config),
        )
    )
    assert result.status == "VALID"
    assert result.projected_end_date == MONDAY
    assert not result.deadline_exceeded

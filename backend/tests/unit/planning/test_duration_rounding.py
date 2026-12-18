from __future__ import annotations

from datetime import date, time

import pytest

from src.planning.domain.services.spatio_temporal_engine import (
    AI_DURATION_STEP_MINUTES,
    SpatioTemporalRuleEngine,
    _choose_slot_chunk,
    _round_ai_effort_to_5m,
)
from src.planning.domain.services.validation_types import (
    AI_BLOCK_MAX_MINUTES,
    AI_BLOCK_MIN_MINUTES,
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)


def _mode_b_availability(
    start: time = time(19, 0),
    end: time = time(22, 0),
) -> AvailabilityConfigurationDTO:
    return AvailabilityConfigurationDTO(
        mode="MODE_B",
        timezone="Asia/Ho_Chi_Minh",
        availability_slots=(
            AvailabilitySlotDTO("monday", start, end, is_active=True),
            AvailabilitySlotDTO("tuesday", start, end, is_active=True),
            AvailabilitySlotDTO("wednesday", start, end, is_active=True),
            AvailabilitySlotDTO("thursday", start, end, is_active=True),
            AvailabilitySlotDTO("friday", start, end, is_active=True),
            AvailabilitySlotDTO("saturday", start, end, is_active=True),
            AvailabilitySlotDTO("sunday", start, end, is_active=True),
        ),
    )


class TestRoundAiEffortTo5m:
    @pytest.mark.parametrize(
        ("raw_minutes", "beta", "expected"),
        [
            # Reported beta=1.02 regressions: none of 61, 76, 82, 87, 92
            (60, 1.02, 60),
            (75, 1.02, 75),
            (80, 1.02, 80),
            (85, 1.02, 85),
            (90, 1.02, 90),
            # Stronger positive bias beta=1.15
            (60, 1.15, 70),
            (75, 1.15, 85),
            (80, 1.15, 90),
            (90, 1.15, 105),
            # High bias beta=1.5 (preserves existing 60*1.5=90 and clamps 90*1.5=135 -> 120)
            (60, 1.5, 90),
            (90, 1.5, 120),
            # Downward bias beta=0.75 (half-up 90*0.75=67.5 -> 70; clamps 35*0.75=26.25 -> 30)
            (60, 0.75, 45),
            (75, 0.75, 55),
            (90, 0.75, 70),
            (35, 0.75, 30),
            # Odd raw LLM estimates with beta=1.0
            (61, 1.0, 60),
            (77, 1.0, 75),
            (43, 1.0, 45),
            # Deterministic half-up midpoints
            (62.5, 1.0, 65),
            (57.5, 1.0, 60),
        ],
    )
    def test_rounding_and_clamping(self, raw_minutes: float, beta: float, expected: int) -> None:
        result = _round_ai_effort_to_5m(raw_minutes * beta)
        assert result == expected
        assert result % AI_DURATION_STEP_MINUTES == 0
        assert AI_BLOCK_MIN_MINUTES <= result <= AI_BLOCK_MAX_MINUTES


class TestHardSolverV2DurationRounding:
    def test_beta_1_02_reported_regression_all_multiples_of_5(self) -> None:
        tasks = [
            {"task_id": f"t{i}", "milestone_id": "m1", "title": f"Task {i}", "estimated_minutes": m}
            for i, m in enumerate((60, 75, 80, 85, 90), start=1)
        ]
        result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
            tasks,
            availability=_mode_b_availability(),
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            preferred_session_minutes=90,
            estimation_bias_beta=1.02,
        )
        assert not result.unscheduled_diagnostics
        scheduled_efforts = [t["estimated_minutes"] for t in result.tasks]
        assert scheduled_efforts == [60, 75, 80, 85, 90]
        for effort in scheduled_efforts:
            assert effort % 5 == 0
            assert effort not in {61, 76, 82, 87, 92}
        assert result.schedule_blocks
        for blk in result.schedule_blocks:
            assert blk["scheduled_duration_minutes"] % 5 == 0

    @pytest.mark.parametrize(
        ("beta", "raw_efforts", "expected_efforts"),
        [
            (1.15, [60, 75, 80, 90], [70, 85, 90, 105]),
            (1.5, [60, 90], [90, 120]),
            (0.75, [35, 60, 75, 90], [30, 45, 55, 70]),
        ],
    )
    def test_stronger_bias_scaled_rounded_and_clamped(
        self,
        beta: float,
        raw_efforts: list[int],
        expected_efforts: list[int],
    ) -> None:
        tasks = [
            {"task_id": f"t{i}", "milestone_id": "m1", "title": f"Task {i}", "estimated_minutes": m}
            for i, m in enumerate(raw_efforts, start=1)
        ]
        result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
            tasks,
            availability=_mode_b_availability(),
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            preferred_session_minutes=120,
            estimation_bias_beta=beta,
        )
        assert not result.unscheduled_diagnostics
        got = [t["estimated_minutes"] for t in result.tasks]
        assert got == expected_efforts
        assert all(AI_BLOCK_MIN_MINUTES <= m <= AI_BLOCK_MAX_MINUTES and m % 5 == 0 for m in got)
        assert all(b["scheduled_duration_minutes"] % 5 == 0 for b in result.schedule_blocks)

    def test_odd_llm_raw_effort_normalized_when_beta_is_1(self) -> None:
        tasks = [
            {"task_id": "t1", "milestone_id": "m1", "title": "Task 1", "estimated_minutes": 61},
            {"task_id": "t2", "milestone_id": "m1", "title": "Task 2", "estimated_minutes": 77},
            {"task_id": "t3", "milestone_id": "m1", "title": "Task 3", "estimated_minutes": 43},
        ]
        result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
            tasks,
            availability=_mode_b_availability(),
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            preferred_session_minutes=90,
            estimation_bias_beta=1.0,
        )
        assert not result.unscheduled_diagnostics
        assert [t["estimated_minutes"] for t in result.tasks] == [60, 75, 45]
        assert all(b["scheduled_duration_minutes"] % 5 == 0 for b in result.schedule_blocks)

    def test_pinned_task_with_pinned_schedule_blocks_preserves_legacy_odd_duration(self) -> None:
        availability = _mode_b_availability(start=time(19, 0), end=time(22, 0))
        tasks = [
            {
                "task_id": "t_pinned",
                "milestone_id": "m1",
                "title": "Legacy Pinned Task",
                "estimated_minutes": 61,
                "scheduled_date": "2026-11-02",
                "scheduled_start": "2026-11-02T19:00:00+07:00",
                "scheduled_end": "2026-11-02T20:01:00+07:00",
                "pinned_schedule_blocks": [
                    {
                        "sequence_in_task": 1,
                        "block_date": "2026-11-02",
                        "scheduled_start": "2026-11-02T19:00:00+07:00",
                        "scheduled_end": "2026-11-02T20:01:00+07:00",
                        "scheduled_duration_minutes": 61,
                        "is_protected": True,
                    }
                ],
            },
            {
                "task_id": "t_unpinned_1",
                "milestone_id": "m1",
                "title": "Unpinned Odd 1",
                "estimated_minutes": 61,
            },
            {
                "task_id": "t_unpinned_2",
                "milestone_id": "m1",
                "title": "Unpinned Odd 2",
                "estimated_minutes": 77,
            },
        ]
        result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
            tasks,
            availability=availability,
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            preferred_session_minutes=90,
            estimation_bias_beta=1.0,
            soft_pacing_v2_enabled=True,
        )
        assert not result.unscheduled_diagnostics
        by_id = {t["task_id"]: t for t in result.tasks}
        assert by_id["t_pinned"]["estimated_minutes"] == 61
        assert by_id["t_unpinned_1"]["estimated_minutes"] == 60
        assert by_id["t_unpinned_2"]["estimated_minutes"] == 75

        pinned_blocks = [b for b in result.schedule_blocks if b["task_id"] == "t_pinned"]
        assert len(pinned_blocks) == 1
        assert pinned_blocks[0]["scheduled_duration_minutes"] == 61
        unpinned_blocks = [b for b in result.schedule_blocks if b["task_id"] != "t_pinned"]
        assert unpinned_blocks
        assert all(b["scheduled_duration_minutes"] % 5 == 0 for b in unpinned_blocks)

        # Explicitly verify Phase 2 candidate validation has no EFFORT_MUTATION or BLOCK_EFFORT_MISMATCH
        errors = SpatioTemporalRuleEngine._validate_phase2_candidate(
            cand_tasks=result.tasks,
            cand_blocks=result.schedule_blocks,
            availability=availability,
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            dependencies=None,
            existing_tasks=None,
            effective_efforts=[61, 60, 75],
            classifications=[
                (False, "DEFAULT_SPLITTABLE"),
                (False, "DEFAULT_SPLITTABLE"),
                (False, "DEFAULT_SPLITTABLE"),
            ],
            hard_split_tasks=0,
            hard_extra_spans=0,
        )
        assert errors == []

    def test_prescheduled_task_without_pinned_blocks_preserves_61m_without_invalid_block(
        self,
    ) -> None:
        availability = _mode_b_availability(start=time(19, 0), end=time(22, 0))
        tasks = [
            {
                "task_id": "t_pre",
                "milestone_id": "m1",
                "title": "Pre-scheduled Legacy Task",
                "estimated_minutes": 61,
                "scheduled_date": "2026-11-02",
                "scheduled_start": "2026-11-02T19:00:00+07:00",
                "scheduled_end": "2026-11-02T20:01:00+07:00",
            },
            {
                "task_id": "t_new",
                "milestone_id": "m1",
                "title": "New Unscheduled Task",
                "estimated_minutes": 61,
            },
        ]
        result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
            tasks,
            availability=availability,
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            preferred_session_minutes=90,
            estimation_bias_beta=1.0,
            soft_pacing_v2_enabled=True,
        )
        assert not result.unscheduled_diagnostics
        by_id = {t["task_id"]: t for t in result.tasks}
        assert by_id["t_pre"]["estimated_minutes"] == 61
        assert by_id["t_new"]["estimated_minutes"] == 60

        pre_blocks = [b for b in result.schedule_blocks if b["task_id"] == "t_pre"]
        assert len(pre_blocks) == 1
        assert pre_blocks[0]["scheduled_duration_minutes"] == 61

        # Explicitly verify no INVALID_BLOCK / EFFORT_MUTATION / BLOCK_EFFORT_MISMATCH
        errors = SpatioTemporalRuleEngine._validate_phase2_candidate(
            cand_tasks=result.tasks,
            cand_blocks=result.schedule_blocks,
            availability=availability,
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            dependencies=None,
            existing_tasks=None,
            effective_efforts=[61, 60],
            classifications=[
                (False, "DEFAULT_SPLITTABLE"),
                (False, "DEFAULT_SPLITTABLE"),
            ],
            hard_split_tasks=0,
            hard_extra_spans=0,
        )
        assert errors == []


class TestChooseSlotChunk5mPreference:
    def test_prefers_5m_multiple_over_non_5m_in_odd_window(self) -> None:
        # 73m window, 120m task, pref=60: 43m leaves 30m tail, but 40m is a clean 5m multiple
        # leaving a 33m tail (>=30m) and 80m task remainder (>=30m).
        chunk = _choose_slot_chunk(
            rem_effort=120,
            window_width=73,
            preferred_session_minutes=60,
            allow_slot_sliver=False,
        )
        assert chunk == 40

        # 63m window, 90m task, pref=60: 30m leaves 33m tail and 60m remainder (vs 33m/57m).
        chunk_63 = _choose_slot_chunk(
            rem_effort=90,
            window_width=63,
            preferred_session_minutes=60,
            allow_slot_sliver=False,
        )
        assert chunk_63 == 30

        # Odd preferred_session_minutes=57 still picks 55m when chunking (cannot whole-fit).
        chunk_pref_odd = _choose_slot_chunk(
            rem_effort=150,
            window_width=120,
            preferred_session_minutes=57,
            allow_slot_sliver=False,
        )
        assert chunk_pref_odd == 55

    def test_falls_back_to_1m_step_only_when_odd_slot_strictly_requires_it(self) -> None:
        # 58m window cannot leave a >=30m tail for any chunk >=30m, so only exact fit 58m works.
        chunk = _choose_slot_chunk(
            rem_effort=120,
            window_width=58,
            preferred_session_minutes=60,
            allow_slot_sliver=False,
        )
        assert chunk == 58

        # Expand-to-hard-cap pass (Step 2) also falls back to 58m when pref_cap=45 < 58.
        chunk_expand = _choose_slot_chunk(
            rem_effort=120,
            window_width=58,
            preferred_session_minutes=45,
            allow_slot_sliver=False,
        )
        assert chunk_expand == 58

        # Odd slot where 30m fails tail check (tail=2m) and only 32m fits both constraints.
        chunk_32 = _choose_slot_chunk(
            rem_effort=62,
            window_width=32,
            preferred_session_minutes=45,
            allow_slot_sliver=False,
        )
        assert chunk_32 == 32

        # Fallback allow_slot_sliver pass (Step 3) also prefers 5m multiples.
        chunk_sliver = _choose_slot_chunk(
            rem_effort=150,
            window_width=55,
            preferred_session_minutes=47,
            max_chunk=50,
            allow_slot_sliver=True,
        )
        assert chunk_sliver == 45

    def test_odd_external_event_slot_does_not_cause_infeasibility(self) -> None:
        # Single 58m slot on Monday + 90m slot on Tuesday can still schedule a 120m task (58 + 62).
        availability = AvailabilityConfigurationDTO(
            mode="MODE_B",
            timezone="Asia/Ho_Chi_Minh",
            availability_slots=(
                AvailabilitySlotDTO("monday", time(19, 2), time(20, 0), is_active=True),
                AvailabilitySlotDTO("tuesday", time(19, 0), time(20, 30), is_active=True),
            ),
        )
        result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
            [
                {
                    "task_id": "t1",
                    "milestone_id": "m1",
                    "title": "Deep Study",
                    "estimated_minutes": 120,
                }
            ],
            availability=availability,
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 3),
            preferred_session_minutes=60,
            estimation_bias_beta=1.0,
        )
        assert not result.unscheduled_diagnostics
        assert sum(b["scheduled_duration_minutes"] for b in result.schedule_blocks) == 120


class TestLegacyAllocateTaskSessionsRounding:
    def test_legacy_path_rounds_beta_and_splits_in_5m_multiples(self) -> None:
        tasks = [
            {"task_id": "t1", "milestone_id": "m1", "title": "T1", "estimated_minutes": 75},
            {"task_id": "t2", "milestone_id": "m1", "title": "T2", "estimated_minutes": 90},
            {"task_id": "t3", "milestone_id": "m1", "title": "T3", "estimated_minutes": 61},
        ]
        # beta=1.02 -> efforts become [75, 90, 60]; with pref=60, 75 splits to [40, 35] and 90 to [45, 45].
        scheduled, blocks = SpatioTemporalRuleEngine.allocate_task_sessions(
            tasks,
            availability=_mode_b_availability(),
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            preferred_session_minutes=60,
            estimation_bias_beta=1.02,
            hard_solver_v2_enabled=False,
        )
        assert [t["estimated_minutes"] for t in scheduled] == [75, 90, 60]
        by_task: dict[str, list[int]] = {}
        for blk in blocks:
            by_task.setdefault(blk["task_id"], []).append(blk["scheduled_duration_minutes"])
        assert by_task["t1"] == [40, 35]
        assert by_task["t2"] == [45, 45]
        assert by_task["t3"] == [60]
        assert all(blk["scheduled_duration_minutes"] % 5 == 0 for blk in blocks)

    def test_legacy_path_falls_back_when_odd_session_limit_forbids_5m_split(self) -> None:
        # 75m with 38m session_limit: 5m split [40, 35] would exceed 38m, so fallback to [38, 37].
        availability = AvailabilityConfigurationDTO(
            mode="MODE_A",
            timezone="Asia/Ho_Chi_Minh",
            default_daily_quota_minutes=38,
        )
        scheduled, blocks = SpatioTemporalRuleEngine.allocate_task_sessions(
            [{"task_id": "t1", "milestone_id": "m1", "title": "Odd Cap", "estimated_minutes": 75}],
            availability=availability,
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 10),
            preferred_session_minutes=38,
            estimation_bias_beta=1.0,
            hard_solver_v2_enabled=False,
        )
        assert scheduled[0]["estimated_minutes"] == 75
        assert [b["scheduled_duration_minutes"] for b in blocks] == [38, 37]

    def test_legacy_path_preserves_pinned_odd_duration(self) -> None:
        tasks = [
            {
                "task_id": "t_pinned",
                "milestone_id": "m1",
                "title": "Pinned Legacy",
                "estimated_minutes": 61,
                "scheduled_date": "2026-11-02",
            },
            {
                "task_id": "t_unpinned",
                "milestone_id": "m1",
                "title": "Unpinned Odd",
                "estimated_minutes": 61,
            },
        ]
        scheduled, _ = SpatioTemporalRuleEngine.allocate_task_sessions(
            tasks,
            availability=_mode_b_availability(),
            start_date=date(2026, 11, 2),
            target_date=date(2026, 11, 15),
            preferred_session_minutes=90,
            estimation_bias_beta=1.0,
            hard_solver_v2_enabled=False,
        )
        by_id = {t["task_id"]: t for t in scheduled}
        assert by_id["t_pinned"]["estimated_minutes"] == 61
        assert by_id["t_unpinned"]["estimated_minutes"] == 60

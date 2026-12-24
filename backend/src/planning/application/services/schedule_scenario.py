"""Assumptions a full deterministic re-plan runs under (What-if UC-PLAN-06, Reset Ritual UC-24).

A scenario only shapes one DRAFT. It never writes the learner's availability; a new target date
reaches the roadmap only when the learner applies the draft.
"""

import copy
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any
from uuid import UUID

from src.execution.public_api import ExistingScheduledTaskDTO
from src.planning.domain.models.roadmap import Roadmap
from src.planning.domain.models.schedule import ScheduleProposal
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    parse_iso_date,
)

TARGET_DATE_OVERRIDE_KEY = "target_date_override"


@dataclass(frozen=True, slots=True)
class ScenarioOutcome:
    """What the solver produced, for the summary shown next to the draft."""

    roadmap_tasks: Sequence[ExistingScheduledTaskDTO]
    schedule_blocks: Sequence[dict[str, Any]]
    unscheduled_count: int
    fits_current_availability: bool
    load_relaxed: bool
    availability_mode: str
    today: date
    timezone: str


@dataclass(frozen=True, slots=True)
class ScheduleScenario:
    summary_key: str
    summarize: Callable[[ScenarioOutcome], dict[str, Any]]
    target_date: date | None = None
    # Study minutes on every free day, replacing the learner's quota (Mode A) or capping it (B).
    daily_minutes: int | None = None
    # Hard daily limit for the first days of a restart.
    limit_minutes: int | None = None
    limit_until: date | None = None
    # Share of the usual daily cap until `load_until`; dropped when it leaves no room.
    load_percent: int = 100
    load_until: date | None = None
    session_minutes: int | None = None
    deferred_task_ids: frozenset[UUID] = field(default_factory=frozenset)
    deferred_reason: str = ""

    @property
    def packs_early(self) -> bool:
        """A given pace answers "when would I finish", so nothing is spread out on purpose."""
        return self.daily_minutes is not None or self.limit_minutes is not None

    def shape(self, availability: AvailabilityConfigurationDTO) -> AvailabilityConfigurationDTO:
        shaped = replace(
            availability,
            daily_minutes_limit=self.limit_minutes,
            daily_minutes_limit_until=self.limit_until,
            daily_load_percent=self.load_percent,
            light_load_until=self.load_until,
        )
        if self.daily_minutes is None:
            return shaped
        # The scenario is the new weekly pace, so the old commitment must not cap it.
        shaped = replace(shaped, weekly_commitment_minutes=None)
        if availability.mode.upper() in ("MODE_B", "FIXED_SLOTS", "SLOTS"):
            return replace(
                shaped, daily_minutes_limit=self.daily_minutes, daily_minutes_limit_until=None
            )
        return replace(
            shaped,
            default_daily_quota_minutes=(
                self.daily_minutes if availability.default_daily_quota_minutes > 0 else 0
            ),
            daily_quota_minutes={
                day: self.daily_minutes if minutes > 0 else 0
                for day, minutes in availability.daily_quota_minutes.items()
            },
        )


def target_date_override(proposal: ScheduleProposal) -> date | None:
    return parse_iso_date(proposal.proposal_data.get(TARGET_DATE_OVERRIDE_KEY))


def with_target_date(roadmap: Roadmap, target_date: date | None) -> Roadmap:
    """A copy to validate against; the caller's roadmap stays untouched."""
    if target_date is None:
        return roadmap
    scenario_roadmap = copy.copy(roadmap)
    scenario_roadmap.target_date = target_date
    return scenario_roadmap

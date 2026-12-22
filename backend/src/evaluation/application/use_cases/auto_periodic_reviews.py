"""Scheduled automatic Weekly & Monthly SRL Reviews (UC-21).

Runs periodically via Taskiq cron to generate Weekly/Monthly reviews for eligible learners
with active roadmaps, strictly enforcing:
- Per-learner IANA timezone trigger windows (Mon–Tue for WEEKLY; day 1–2 for MONTHLY).
- Account eligibility (not deleted, not locked, not processing_restricted, analytics consent enabled).
- Idempotency (skip if a review already exists for the target period without calling LLM or quota).
- Dormant roadmap protection (skip roadmaps with zero activity in the target period).
- Real 2-phase AI quota enforcement (RESERVE -> COMMIT | RELEASE) via the underlying
  GenerateWeeklyReviewUseCase / GenerateMonthlyReviewUseCase.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal, Protocol
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import structlog

from src.account.public_api import QuotaExceededError, UserQueryPort, UserSnapshotDTO
from src.evaluation.application.dtos.intelligence import (
    GenerateMonthlyReviewRequestDTO,
    GenerateWeeklyReviewRequestDTO,
    WeeklyReviewResponseDTO,
)
from src.evaluation.application.ports.intelligence_repository_port import (
    DuplicateWeeklyReviewConflictError,
    EvaluationIntelligenceRepositoryPort,
)
from src.execution.public_api import WeeklyExecutionMetricsQueryPort
from src.planning.public_api import PlanningReadQueryPort

logger = structlog.get_logger("focusflow.evaluation.auto_periodic_reviews")

ReviewCycle = Literal["WEEKLY", "MONTHLY"]


class WeeklyReviewGeneratorPort(Protocol):
    """Port matching `GenerateWeeklyReviewUseCase.execute`."""

    async def execute(
        self,
        user_id: UUID,
        request: GenerateWeeklyReviewRequestDTO,
    ) -> WeeklyReviewResponseDTO: ...


class MonthlyReviewGeneratorPort(Protocol):
    """Port matching `GenerateMonthlyReviewUseCase.execute`."""

    async def execute(
        self,
        user_id: UUID,
        request: GenerateMonthlyReviewRequestDTO,
    ) -> WeeklyReviewResponseDTO: ...


@dataclass(frozen=True, slots=True)
class AutoPeriodicReviewBatchResult:
    """Aggregate summary returned by a scheduled periodic review sweep (zero PII)."""

    cycle: ReviewCycle
    scanned: int = 0
    generated: int = 0
    skipped_window: int = 0
    skipped_existing: int = 0
    skipped_inactive: int = 0
    skipped_quota_exhausted: int = 0
    skipped_ineligible: int = 0
    failed: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "cycle": self.cycle,
            "scanned": self.scanned,
            "generated": self.generated,
            "skipped_window": self.skipped_window,
            "skipped_existing": self.skipped_existing,
            "skipped_inactive": self.skipped_inactive,
            "skipped_quota_exhausted": self.skipped_quota_exhausted,
            "skipped_ineligible": self.skipped_ineligible,
            "failed": self.failed,
        }


def _resolve_user_timezone(raw_tz: str | None) -> tuple[ZoneInfo, str]:
    candidate = (raw_tz or "").strip()
    if candidate:
        try:
            return ZoneInfo(candidate), candidate
        except (ZoneInfoNotFoundError, ValueError):
            pass
    return ZoneInfo("UTC"), "UTC"


def _is_user_eligible(user: UserSnapshotDTO | None) -> bool:
    if user is None:
        return False
    if user.deleted_at is not None:
        return False
    if user.is_locked:
        return False
    if user.processing_restricted:
        return False
    return bool(user.analytics_consent_enabled)


def _compute_target_period(
    cycle: ReviewCycle,
    local_now: datetime,
) -> tuple[bool, date, date]:
    """Return `(is_in_trigger_window, period_start, period_end)` in the learner's local timezone."""
    local_today = local_now.date()
    if cycle == "WEEKLY":
        current_week_monday = local_today - timedelta(days=local_today.weekday())
        period_start = current_week_monday - timedelta(days=7)
        period_end = current_week_monday - timedelta(days=1)
        # Mon 01:00+ local time (let Sunday late-night sessions settle) through Tue 23:59 (48h resilience).
        in_window = (
            local_today.weekday() == 0 and local_now.hour >= 1
        ) or local_today.weekday() == 1
        return in_window, period_start, period_end

    first_of_current_month = local_today.replace(day=1)
    period_end = first_of_current_month - timedelta(days=1)
    period_start = period_end.replace(day=1)
    # Day 1 01:00+ local time through Day 2 23:59 (48h resilience).
    in_window = (local_today.day == 1 and local_now.hour >= 1) or local_today.day == 2
    return in_window, period_start, period_end


class RunScheduledPeriodicReviewsUseCase:
    """Batch use case for cron-triggered Weekly and Monthly SRL reviews."""

    def __init__(
        self,
        *,
        planning_read_port: PlanningReadQueryPort,
        user_query_port: UserQueryPort,
        intelligence_repo: EvaluationIntelligenceRepositoryPort,
        weekly_metrics_port: WeeklyExecutionMetricsQueryPort,
        weekly_review_generator: WeeklyReviewGeneratorPort | None = None,
        monthly_review_generator: MonthlyReviewGeneratorPort | None = None,
    ) -> None:
        self._planning_read_port = planning_read_port
        self._user_query_port = user_query_port
        self._intelligence_repo = intelligence_repo
        self._weekly_metrics_port = weekly_metrics_port
        self._weekly_review_generator = weekly_review_generator
        self._monthly_review_generator = monthly_review_generator

    async def execute(
        self,
        *,
        cycle: ReviewCycle,
        now: datetime | None = None,
    ) -> AutoPeriodicReviewBatchResult:
        if cycle not in ("WEEKLY", "MONTHLY"):
            raise ValueError(f"Unsupported review cycle: {cycle}")

        if cycle == "WEEKLY" and self._weekly_review_generator is None:
            raise RuntimeError("weekly_review_generator is required for WEEKLY cycle")
        if cycle == "MONTHLY" and self._monthly_review_generator is None:
            raise RuntimeError("monthly_review_generator is required for MONTHLY cycle")

        current_time = now if now is not None else datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        targets = await self._planning_read_port.list_active_roadmap_targets()
        if not targets:
            return AutoPeriodicReviewBatchResult(cycle=cycle)

        unique_user_ids = list(dict.fromkeys(t.user_id for t in targets))
        users_by_id = await self._user_query_port.get_users_by_ids(unique_user_ids)

        scanned = 0
        generated = 0
        skipped_window = 0
        skipped_existing = 0
        skipped_inactive = 0
        skipped_quota_exhausted = 0
        skipped_ineligible = 0
        failed = 0

        for target in targets:
            scanned += 1
            user = users_by_id.get(target.user_id)
            if not _is_user_eligible(user):
                skipped_ineligible += 1
                continue
            assert user is not None

            user_tz, tz_name = _resolve_user_timezone(user.timezone)
            local_now = current_time.astimezone(user_tz)
            in_window, period_start, period_end = _compute_target_period(cycle, local_now)
            if not in_window:
                skipped_window += 1
                continue

            try:
                existing = await self._intelligence_repo.get_weekly_review_for_period(
                    target.roadmap_id,
                    period_start,
                    period_end,
                    cycle=cycle,
                )
                if existing is not None:
                    skipped_existing += 1
                    continue

                metrics = await self._weekly_metrics_port.get_roadmap_period_metrics(
                    user_id=target.user_id,
                    roadmap_id=target.roadmap_id,
                    period_start=period_start,
                    period_end=period_end,
                    timezone=tz_name,
                )
                if (
                    metrics.completed_sessions_count == 0
                    and metrics.completed_tasks_count == 0
                    and metrics.planned_tasks_count == 0
                ):
                    skipped_inactive += 1
                    continue

                if cycle == "WEEKLY":
                    assert self._weekly_review_generator is not None
                    await self._weekly_review_generator.execute(
                        target.user_id,
                        GenerateWeeklyReviewRequestDTO(
                            roadmap_id=target.roadmap_id,
                            period_start=period_start,
                            period_end=period_end,
                        ),
                    )
                else:
                    assert self._monthly_review_generator is not None
                    await self._monthly_review_generator.execute(
                        target.user_id,
                        GenerateMonthlyReviewRequestDTO(
                            roadmap_id=target.roadmap_id,
                            year=period_start.year,
                            month=period_start.month,
                        ),
                    )
                generated += 1
            except QuotaExceededError:
                skipped_quota_exhausted += 1
                logger.warning(
                    "scheduled_periodic_review_quota_exhausted",
                    cycle=cycle,
                    user_id=str(target.user_id),
                    roadmap_id=str(target.roadmap_id),
                    period_start=period_start.isoformat(),
                    period_end=period_end.isoformat(),
                )
            except DuplicateWeeklyReviewConflictError:
                skipped_existing += 1
            except Exception as exc:
                failed += 1
                logger.error(
                    "scheduled_periodic_review_failed",
                    cycle=cycle,
                    user_id=str(target.user_id),
                    roadmap_id=str(target.roadmap_id),
                    period_start=period_start.isoformat(),
                    period_end=period_end.isoformat(),
                    error_type=type(exc).__name__,
                    exc_info=True,
                )

        return AutoPeriodicReviewBatchResult(
            cycle=cycle,
            scanned=scanned,
            generated=generated,
            skipped_window=skipped_window,
            skipped_existing=skipped_existing,
            skipped_inactive=skipped_inactive,
            skipped_quota_exhausted=skipped_quota_exhausted,
            skipped_ineligible=skipped_ineligible,
            failed=failed,
        )


__all__ = [
    "AutoPeriodicReviewBatchResult",
    "MonthlyReviewGeneratorPort",
    "ReviewCycle",
    "RunScheduledPeriodicReviewsUseCase",
    "WeeklyReviewGeneratorPort",
]

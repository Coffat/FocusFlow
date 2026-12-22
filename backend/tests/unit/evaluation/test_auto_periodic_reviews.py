"""Unit tests for scheduled automatic Weekly & Monthly SRL Reviews (UC-21)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from src.account.public_api import QuotaExceededError, UserSnapshotDTO
from src.evaluation.application.use_cases.auto_periodic_reviews import (
    RunScheduledPeriodicReviewsUseCase,
)
from src.evaluation.application.use_cases.periodic_review import (
    GenerateMonthlyReviewUseCase,
    GenerateWeeklyReviewUseCase,
)
from src.evaluation.domain.models.intelligence import WeeklyReview
from src.evaluation.presentation.tasks import (
    run_scheduled_monthly_reviews,
    run_scheduled_weekly_reviews,
)
from src.execution.public_api import WeeklyExecutionMetricsDTO
from src.planning.public_api import ActiveRoadmapTargetDTO
from src.shared_kernel.application.llm_port import LLMGenerationResult
from src.shared_kernel.infrastructure.worker.broker import broker


class _FakePlanningReadPort:
    def __init__(self, targets: list[ActiveRoadmapTargetDTO]) -> None:
        self._targets = list(targets)

    async def filter_existing_concept_ids(self, concept_ids: Sequence[str]) -> set[str]:
        return set(concept_ids)

    async def get_latest_applied_proposal_data(
        self, roadmap_id: UUID, *, limit: int = 3
    ) -> list[dict[str, Any]]:
        del roadmap_id, limit
        return []

    async def list_active_roadmap_targets(self) -> list[ActiveRoadmapTargetDTO]:
        return list(self._targets)


class _FakeUserQueryPort:
    def __init__(self, users: dict[UUID, UserSnapshotDTO]) -> None:
        self._users = dict(users)

    async def get_user_by_id(self, user_id: UUID) -> UserSnapshotDTO | None:
        return self._users.get(user_id)

    async def get_user_by_email(self, email: str) -> UserSnapshotDTO | None:
        for user in self._users.values():
            if user.email == email:
                return user
        return None

    async def get_users_by_ids(self, user_ids: Sequence[UUID]) -> dict[UUID, UserSnapshotDTO]:
        return {uid: self._users[uid] for uid in user_ids if uid in self._users}


class _FakeIntelligenceRepo:
    def __init__(self, existing: list[WeeklyReview] | None = None) -> None:
        self.reviews: list[WeeklyReview] = list(existing or [])

    async def get_weekly_review_for_period(
        self,
        roadmap_id: UUID,
        period_start: date,
        period_end: date,
        cycle: str = "WEEKLY",
    ) -> WeeklyReview | None:
        for review in self.reviews:
            if (
                review.roadmap_id == roadmap_id
                and review.period_start == period_start
                and review.period_end == period_end
                and review.review_cycle == cycle
            ):
                return review
        return None

    async def create_weekly_review(self, **kw: Any) -> WeeklyReview:
        review = WeeklyReview(
            roadmap_id=kw["roadmap_id"],
            user_id=kw["user_id"],
            period_start=kw["period_start"],
            period_end=kw["period_end"],
            quantitative_summary={},
            strengths_feedback="",
            bottlenecks_feedback="",
            action_recommendations="",
            user_reflection_payload=kw["reflection"],
            review_cycle=kw.get("cycle", "WEEKLY"),
        )
        self.reviews.append(review)
        return review

    async def save_weekly_review(self, review: WeeklyReview, *, model_used: str = "") -> None:
        del review, model_used


class _FakeOwnershipPort:
    async def get_milestone(self, milestone_id: UUID) -> Any:
        del milestone_id
        return None

    async def roadmap_belongs_to(self, roadmap_id: UUID, user_id: UUID) -> bool:
        del roadmap_id, user_id
        return True


class _FakeUoW:
    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def close(self) -> None:
        return None


class _FakeMetricsPort:
    def __init__(
        self,
        by_roadmap: dict[UUID, WeeklyExecutionMetricsDTO],
        default: WeeklyExecutionMetricsDTO | None = None,
    ) -> None:
        self._by_roadmap = dict(by_roadmap)
        self._default = default or WeeklyExecutionMetricsDTO()
        self.calls: list[dict[str, Any]] = []

    async def get_roadmap_period_metrics(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        period_start: date,
        period_end: date,
        timezone: str | None = None,
    ) -> WeeklyExecutionMetricsDTO:
        self.calls.append(
            {
                "user_id": user_id,
                "roadmap_id": roadmap_id,
                "period_start": period_start,
                "period_end": period_end,
                "timezone": timezone,
            }
        )
        return self._by_roadmap.get(roadmap_id, self._default)


class _FakeQuotaPort:
    """In-memory 2-phase quota tracker (RESERVE -> COMMIT | RELEASE)."""

    def __init__(self, credits_by_user: dict[UUID, int]) -> None:
        self.remaining: dict[UUID, int] = dict(credits_by_user)
        self.reservations: dict[UUID, tuple[UUID, int]] = {}
        self.committed: list[UUID] = []
        self.released: list[UUID] = []

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "WEEKLY_REVIEW_SRL",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID:
        del operation_type, ttl_seconds
        avail = self.remaining.get(user_id, 0)
        if avail < cost:
            raise QuotaExceededError("Hạn ngạch AI đã hết.")
        self.remaining[user_id] = avail - cost
        res_id = uuid4()
        self.reservations[res_id] = (user_id, cost)
        return res_id

    async def commit_reservation(
        self,
        reservation_id: UUID,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "",
    ) -> None:
        del prompt_tokens, completion_tokens, model_name
        self.committed.append(reservation_id)

    async def release_reservation(
        self,
        reservation_id: UUID,
        reason: str = "RELEASED",
    ) -> None:
        del reason
        entry = self.reservations.pop(reservation_id, None)
        if entry is not None:
            uid, cost = entry
            self.remaining[uid] = self.remaining.get(uid, 0) + cost
        self.released.append(reservation_id)

    async def record_attempt_usage(self, **kwargs: Any) -> Any:
        del kwargs
        return None


class _SpyLLMProvider:
    def __init__(self) -> None:
        self.calls: int = 0

    async def generate_structured(self, **kwargs: Any) -> LLMGenerationResult:
        del kwargs
        self.calls += 1
        return LLMGenerationResult(
            payload={
                "strengths_feedback": "Bạn đã hoàn thành 3 phiên học với 120 phút đều đặn trong kỳ.",
                "bottlenecks_feedback": "Cần tiếp tục duy trì lịch học ổn định để tránh dồn nhiệm vụ.",
                "action_recommendations": "Duy trì tối thiểu 3 phiên học trong kỳ tiếp theo.",
                "action_items": ["Ghi chú takeaway ngắn sau mỗi phiên học"],
            },
            prompt_tokens=100,
            output_tokens=60,
            model_id="test-llm",
        )

    async def stream_structured(self, **kwargs: Any) -> AsyncIterator[str]:
        del kwargs
        yield "{}"


def _make_user(
    user_id: UUID,
    *,
    timezone: str = "UTC",
    is_locked: bool = False,
    processing_restricted: bool = False,
    analytics_consent_enabled: bool = True,
    deleted_at: datetime | None = None,
) -> UserSnapshotDTO:
    return UserSnapshotDTO(
        id=user_id,
        email=f"u-{user_id.hex[:6]}@example.com",
        full_name="Test Learner",
        role="LEARNER",
        tier="FREE",
        is_locked=is_locked,
        timezone=timezone,
        analytics_consent_enabled=analytics_consent_enabled,
        processing_restricted=processing_restricted,
        deleted_at=deleted_at,
    )


def _active_metrics() -> WeeklyExecutionMetricsDTO:
    return WeeklyExecutionMetricsDTO(
        completed_minutes=120,
        planned_minutes=180,
        completed_sessions_count=3,
        completed_tasks_count=2,
        planned_tasks_count=4,
        overdue_tasks_count=0,
        adherence_rate_pct=66.7,
    )


def _build_use_case(
    *,
    targets: list[ActiveRoadmapTargetDTO],
    users: dict[UUID, UserSnapshotDTO],
    repo: _FakeIntelligenceRepo,
    metrics: _FakeMetricsPort,
    quota: _FakeQuotaPort,
    llm: _SpyLLMProvider,
) -> RunScheduledPeriodicReviewsUseCase:
    weekly_uc = GenerateWeeklyReviewUseCase(
        repo,  # type: ignore[arg-type]
        _FakeOwnershipPort(),  # type: ignore[arg-type]
        _FakeUoW(),  # type: ignore[arg-type]
        execution_metrics_port=metrics,  # type: ignore[arg-type]
        llm_provider=llm,  # type: ignore[arg-type]
        quota_port=quota,  # type: ignore[arg-type]
    )
    monthly_uc = GenerateMonthlyReviewUseCase(
        repo,  # type: ignore[arg-type]
        _FakeOwnershipPort(),  # type: ignore[arg-type]
        _FakeUoW(),  # type: ignore[arg-type]
        execution_metrics_port=metrics,  # type: ignore[arg-type]
        llm_provider=llm,  # type: ignore[arg-type]
        quota_port=quota,  # type: ignore[arg-type]
    )
    return RunScheduledPeriodicReviewsUseCase(
        planning_read_port=_FakePlanningReadPort(targets),
        user_query_port=_FakeUserQueryPort(users),
        intelligence_repo=repo,  # type: ignore[arg-type]
        weekly_metrics_port=metrics,  # type: ignore[arg-type]
        weekly_review_generator=weekly_uc,
        monthly_review_generator=monthly_uc,
    )


@pytest.mark.asyncio
async def test_weekly_cron_triggers_timezone_aware_and_deducts_quota() -> None:
    """Sunday 18:15 UTC is Monday 01:15 in Asia/Ho_Chi_Minh (triggers) but Sunday in UTC (skips)."""
    vn_user, utc_user = uuid4(), uuid4()
    vn_roadmap, utc_roadmap = uuid4(), uuid4()

    repo = _FakeIntelligenceRepo()
    metrics = _FakeMetricsPort({vn_roadmap: _active_metrics(), utc_roadmap: _active_metrics()})
    quota = _FakeQuotaPort({vn_user: 5, utc_user: 5})
    llm = _SpyLLMProvider()

    uc = _build_use_case(
        targets=[
            ActiveRoadmapTargetDTO(roadmap_id=vn_roadmap, user_id=vn_user),
            ActiveRoadmapTargetDTO(roadmap_id=utc_roadmap, user_id=utc_user),
        ],
        users={
            vn_user: _make_user(vn_user, timezone="Asia/Ho_Chi_Minh"),
            utc_user: _make_user(utc_user, timezone="UTC"),
        },
        repo=repo,
        metrics=metrics,
        quota=quota,
        llm=llm,
    )

    # Sunday 2026-12-20 18:15 UTC -> Monday 2026-12-21 01:15 Asia/Ho_Chi_Minh
    now = datetime(2026, 12, 20, 18, 15, tzinfo=UTC)
    res = await uc.execute(cycle="WEEKLY", now=now)

    assert res.cycle == "WEEKLY"
    assert res.scanned == 2
    assert res.generated == 1
    assert res.skipped_window == 1
    assert res.failed == 0
    assert llm.calls == 1
    assert quota.remaining[vn_user] == 4  # 1 credit deducted & committed
    assert quota.remaining[utc_user] == 5  # untouched
    assert len(quota.committed) == 1
    assert len(repo.reviews) == 1
    assert repo.reviews[0].roadmap_id == vn_roadmap
    assert repo.reviews[0].review_cycle == "WEEKLY"
    assert repo.reviews[0].period_start == date(2026, 12, 14)
    assert repo.reviews[0].period_end == date(2026, 12, 20)


@pytest.mark.asyncio
async def test_weekly_cron_skips_outside_window_and_monday_settling_hour() -> None:
    """Skips Wed–Sun and Monday 00:00–00:59 local time; triggers on Tuesday resilience window."""
    user_id, roadmap_id = uuid4(), uuid4()
    repo = _FakeIntelligenceRepo()
    metrics = _FakeMetricsPort({roadmap_id: _active_metrics()})
    quota = _FakeQuotaPort({user_id: 5})
    llm = _SpyLLMProvider()

    uc = _build_use_case(
        targets=[ActiveRoadmapTargetDTO(roadmap_id=roadmap_id, user_id=user_id)],
        users={user_id: _make_user(user_id, timezone="UTC")},
        repo=repo,
        metrics=metrics,
        quota=quota,
        llm=llm,
    )

    # Monday 00:15 UTC -> inside settling hour (< 01:00)
    res_settling = await uc.execute(cycle="WEEKLY", now=datetime(2026, 12, 21, 0, 15, tzinfo=UTC))
    assert res_settling.skipped_window == 1
    assert res_settling.generated == 0

    # Wednesday 2026-12-23 10:15 UTC -> outside Mon–Tue window
    res_wed = await uc.execute(cycle="WEEKLY", now=datetime(2026, 12, 23, 10, 15, tzinfo=UTC))
    assert res_wed.skipped_window == 1
    assert res_wed.generated == 0
    assert llm.calls == 0
    assert quota.remaining[user_id] == 5

    # Tuesday 2026-12-22 00:15 UTC -> 48h resilience window triggers for previous Mon–Sun!
    res_tue = await uc.execute(cycle="WEEKLY", now=datetime(2026, 12, 22, 0, 15, tzinfo=UTC))
    assert res_tue.generated == 1
    assert res_tue.skipped_window == 0
    assert repo.reviews[0].period_start == date(2026, 12, 14)
    assert repo.reviews[0].period_end == date(2026, 12, 20)
    assert quota.remaining[user_id] == 4


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("trigger_now", "expected_start", "expected_end"),
    [
        # Jan 1 -> Dec 1..31 of previous year
        (datetime(2027, 1, 1, 1, 35, tzinfo=UTC), date(2026, 12, 1), date(2026, 12, 31)),
        # Mar 1 non-leap year -> Feb 1..28
        (datetime(2026, 3, 1, 2, 35, tzinfo=UTC), date(2026, 2, 1), date(2026, 2, 28)),
        # Mar 2 leap year -> Feb 1..29
        (datetime(2028, 3, 2, 0, 35, tzinfo=UTC), date(2028, 2, 1), date(2028, 2, 29)),
    ],
)
async def test_monthly_cron_triggers_previous_calendar_month_and_deducts_quota(
    trigger_now: datetime,
    expected_start: date,
    expected_end: date,
) -> None:
    user_id, roadmap_id = uuid4(), uuid4()
    repo = _FakeIntelligenceRepo()
    metrics = _FakeMetricsPort({roadmap_id: _active_metrics()})
    quota = _FakeQuotaPort({user_id: 3})
    llm = _SpyLLMProvider()

    uc = _build_use_case(
        targets=[ActiveRoadmapTargetDTO(roadmap_id=roadmap_id, user_id=user_id)],
        users={user_id: _make_user(user_id, timezone="UTC")},
        repo=repo,
        metrics=metrics,
        quota=quota,
        llm=llm,
    )

    res = await uc.execute(cycle="MONTHLY", now=trigger_now)

    assert res.cycle == "MONTHLY"
    assert res.generated == 1
    assert res.failed == 0
    assert llm.calls == 1
    assert quota.remaining[user_id] == 2
    assert len(repo.reviews) == 1
    assert repo.reviews[0].review_cycle == "MONTHLY"
    assert repo.reviews[0].period_start == expected_start
    assert repo.reviews[0].period_end == expected_end


@pytest.mark.asyncio
async def test_idempotency_skips_existing_review_without_calling_llm_or_quota() -> None:
    user_id, roadmap_id = uuid4(), uuid4()
    existing_review = WeeklyReview(
        roadmap_id=roadmap_id,
        user_id=user_id,
        period_start=date(2026, 12, 14),
        period_end=date(2026, 12, 20),
        quantitative_summary={},
        strengths_feedback="ok",
        bottlenecks_feedback="ok",
        action_recommendations="ok",
        user_reflection_payload={},
        review_cycle="WEEKLY",
    )
    repo = _FakeIntelligenceRepo(existing=[existing_review])
    metrics = _FakeMetricsPort({roadmap_id: _active_metrics()})
    quota = _FakeQuotaPort({user_id: 5})
    llm = _SpyLLMProvider()

    uc = _build_use_case(
        targets=[ActiveRoadmapTargetDTO(roadmap_id=roadmap_id, user_id=user_id)],
        users={user_id: _make_user(user_id, timezone="UTC")},
        repo=repo,
        metrics=metrics,
        quota=quota,
        llm=llm,
    )

    res = await uc.execute(cycle="WEEKLY", now=datetime(2026, 12, 21, 5, 15, tzinfo=UTC))
    assert res.scanned == 1
    assert res.generated == 0
    assert res.skipped_existing == 1
    assert llm.calls == 0
    assert quota.remaining[user_id] == 5
    assert len(quota.committed) == 0


@pytest.mark.asyncio
async def test_dormant_roadmap_skipped_without_consuming_quota() -> None:
    user_id, roadmap_id = uuid4(), uuid4()
    repo = _FakeIntelligenceRepo()
    metrics = _FakeMetricsPort(
        {
            roadmap_id: WeeklyExecutionMetricsDTO(
                completed_sessions_count=0,
                completed_tasks_count=0,
                planned_tasks_count=0,
            )
        }
    )
    quota = _FakeQuotaPort({user_id: 5})
    llm = _SpyLLMProvider()

    uc = _build_use_case(
        targets=[ActiveRoadmapTargetDTO(roadmap_id=roadmap_id, user_id=user_id)],
        users={user_id: _make_user(user_id, timezone="UTC")},
        repo=repo,
        metrics=metrics,
        quota=quota,
        llm=llm,
    )

    res = await uc.execute(cycle="WEEKLY", now=datetime(2026, 12, 21, 5, 15, tzinfo=UTC))
    assert res.scanned == 1
    assert res.generated == 0
    assert res.skipped_inactive == 1
    assert llm.calls == 0
    assert quota.remaining[user_id] == 5
    assert len(repo.reviews) == 0


@pytest.mark.asyncio
async def test_quota_exhausted_skips_user_and_continues_batch() -> None:
    poor_user, rich_user = uuid4(), uuid4()
    poor_roadmap, rich_roadmap = uuid4(), uuid4()

    repo = _FakeIntelligenceRepo()
    metrics = _FakeMetricsPort({poor_roadmap: _active_metrics(), rich_roadmap: _active_metrics()})
    quota = _FakeQuotaPort({poor_user: 0, rich_user: 2})
    llm = _SpyLLMProvider()

    uc = _build_use_case(
        targets=[
            ActiveRoadmapTargetDTO(roadmap_id=poor_roadmap, user_id=poor_user),
            ActiveRoadmapTargetDTO(roadmap_id=rich_roadmap, user_id=rich_user),
        ],
        users={
            poor_user: _make_user(poor_user, timezone="UTC"),
            rich_user: _make_user(rich_user, timezone="UTC"),
        },
        repo=repo,
        metrics=metrics,
        quota=quota,
        llm=llm,
    )

    res = await uc.execute(cycle="WEEKLY", now=datetime(2026, 12, 21, 6, 15, tzinfo=UTC))
    assert res.scanned == 2
    assert res.skipped_quota_exhausted == 1
    assert res.generated == 1
    assert res.failed == 0
    assert llm.calls == 1
    assert quota.remaining[poor_user] == 0
    assert quota.remaining[rich_user] == 1
    assert len(repo.reviews) == 1
    assert repo.reviews[0].roadmap_id == rich_roadmap


@pytest.mark.asyncio
async def test_ineligible_users_are_skipped() -> None:
    deleted_uid, locked_uid, restricted_uid, no_consent_uid, missing_uid, ok_uid = (
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
    )
    roadmaps = [uuid4() for _ in range(6)]
    targets = [
        ActiveRoadmapTargetDTO(roadmap_id=roadmaps[0], user_id=deleted_uid),
        ActiveRoadmapTargetDTO(roadmap_id=roadmaps[1], user_id=locked_uid),
        ActiveRoadmapTargetDTO(roadmap_id=roadmaps[2], user_id=restricted_uid),
        ActiveRoadmapTargetDTO(roadmap_id=roadmaps[3], user_id=no_consent_uid),
        ActiveRoadmapTargetDTO(roadmap_id=roadmaps[4], user_id=missing_uid),
        ActiveRoadmapTargetDTO(roadmap_id=roadmaps[5], user_id=ok_uid),
    ]
    users = {
        deleted_uid: _make_user(deleted_uid, deleted_at=datetime(2026, 12, 1, tzinfo=UTC)),
        locked_uid: _make_user(locked_uid, is_locked=True),
        restricted_uid: _make_user(restricted_uid, processing_restricted=True),
        no_consent_uid: _make_user(no_consent_uid, analytics_consent_enabled=False),
        ok_uid: _make_user(ok_uid, timezone="Invalid/ZoneName"),  # falls back cleanly to UTC
    }
    repo = _FakeIntelligenceRepo()
    metrics = _FakeMetricsPort({rid: _active_metrics() for rid in roadmaps})
    quota = _FakeQuotaPort(
        {
            uid: 5
            for uid in [
                deleted_uid,
                locked_uid,
                restricted_uid,
                no_consent_uid,
                missing_uid,
                ok_uid,
            ]
        }
    )
    llm = _SpyLLMProvider()

    uc = _build_use_case(
        targets=targets,
        users=users,
        repo=repo,
        metrics=metrics,
        quota=quota,
        llm=llm,
    )

    res = await uc.execute(cycle="WEEKLY", now=datetime(2026, 12, 21, 5, 15, tzinfo=UTC))
    assert res.scanned == 6
    assert res.skipped_ineligible == 5
    assert res.generated == 1
    assert res.failed == 0
    assert len(repo.reviews) == 1
    assert repo.reviews[0].roadmap_id == roadmaps[5]
    assert quota.remaining[ok_uid] == 4


@pytest.mark.asyncio
async def test_unexpected_error_is_isolated_per_roadmap() -> None:
    bad_user, good_user = uuid4(), uuid4()
    bad_rm, good_rm = uuid4(), uuid4()

    class _FlakyGenerator:
        async def execute(self, user_id: UUID, request: Any) -> Any:
            if request.roadmap_id == bad_rm:
                raise RuntimeError("transient db error")
            return {"ok": True, "user_id": user_id}

    repo = _FakeIntelligenceRepo()
    metrics = _FakeMetricsPort({bad_rm: _active_metrics(), good_rm: _active_metrics()})
    uc = RunScheduledPeriodicReviewsUseCase(
        planning_read_port=_FakePlanningReadPort(
            [
                ActiveRoadmapTargetDTO(roadmap_id=bad_rm, user_id=bad_user),
                ActiveRoadmapTargetDTO(roadmap_id=good_rm, user_id=good_user),
            ]
        ),
        user_query_port=_FakeUserQueryPort(
            {
                bad_user: _make_user(bad_user, timezone="UTC"),
                good_user: _make_user(good_user, timezone="UTC"),
            }
        ),
        intelligence_repo=repo,  # type: ignore[arg-type]
        weekly_metrics_port=metrics,  # type: ignore[arg-type]
        weekly_review_generator=_FlakyGenerator(),  # type: ignore[arg-type]
    )

    res = await uc.execute(cycle="WEEKLY", now=datetime(2026, 12, 21, 5, 15, tzinfo=UTC))
    assert res.scanned == 2
    assert res.failed == 1
    assert res.generated == 1


def test_taskiq_broker_registers_weekly_and_monthly_review_cron_schedules() -> None:
    weekly_schedule = run_scheduled_weekly_reviews.labels.get("schedule")
    monthly_schedule = run_scheduled_monthly_reviews.labels.get("schedule")

    assert weekly_schedule == [{"cron": "15 * * * *"}]
    assert monthly_schedule == [{"cron": "35 * * * *"}]

    registered_names = set(broker.get_all_tasks().keys())
    assert run_scheduled_weekly_reviews.task_name in registered_names
    assert run_scheduled_monthly_reviews.task_name in registered_names

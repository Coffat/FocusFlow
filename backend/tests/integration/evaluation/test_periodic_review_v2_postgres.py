"""PostgreSQL E2E for Weekly v2 + Monthly reviews (UC-21): SQL scoping and the follow-up loop."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime
from uuid import UUID

import httpx
import pytest
from httpx import ASGITransport
from sqlalchemy import delete
from uuid6 import uuid7

from src.account.infrastructure.orm.user_orm import UserORM
from src.account.infrastructure.security.jwt_token_provider import JwtTokenProvider
from src.evaluation.infrastructure.orm.milestone_proof_orm import MilestoneProofORM
from src.evaluation.presentation.deps import get_evaluation_llm_provider
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.main import app
from src.planning.infrastructure.orm.planning_orm import GoalORM, MilestoneORM, RoadmapORM
from src.shared_kernel.infrastructure.database.session import async_session_factory

W1_START, W1_END = date(2026, 11, 2), date(2026, 11, 8)
W2_START, W2_END = date(2026, 11, 9), date(2026, 11, 15)


@pytest.fixture
async def seeded() -> AsyncGenerator[tuple[UUID, UUID], None]:
    user_id, goal_id, roadmap_id, milestone_id = uuid7(), uuid7(), uuid7(), uuid7()
    other_milestone_roadmap = uuid7()
    now = datetime.now(UTC)
    async with async_session_factory() as s:
        s.add(
            UserORM(
                id=user_id,
                email=f"review_v2_{user_id.hex}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Review Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await s.flush()
        s.add(
            GoalORM(
                id=goal_id,
                user_id=user_id,
                title="SQL",
                raw_description="SQL",
                status="ACTIVE",
                prior_knowledge_level="BEGINNER",
                created_at=now,
                updated_at=now,
            )
        )
        await s.flush()
        for rid in (roadmap_id, other_milestone_roadmap):
            s.add(
                RoadmapORM(
                    id=rid,
                    user_id=user_id,
                    goal_id=goal_id,
                    title="R",
                    status="ACTIVE",
                    created_at=now,
                    updated_at=now,
                )
            )
        await s.flush()
        other_ms = uuid7()
        s.add_all(
            [
                MilestoneORM(
                    id=milestone_id,
                    roadmap_id=roadmap_id,
                    sequence_order=1,
                    title="Join",
                    required_concepts=["sql-join"],
                    status="IN_PROGRESS",
                    created_at=now,
                    updated_at=now,
                ),
                MilestoneORM(
                    id=other_ms,
                    roadmap_id=other_milestone_roadmap,
                    sequence_order=1,
                    title="Other",
                    status="IN_PROGRESS",
                    created_at=now,
                    updated_at=now,
                ),
            ]
        )
        await s.flush()
        # W1: two tasks due, one done; one older backlog task still open.
        s.add_all(
            [
                TaskORM(
                    id=uuid7(),
                    roadmap_id=roadmap_id,
                    milestone_id=milestone_id,
                    title="T1",
                    estimated_minutes=60,
                    scheduled_date=W1_START,
                    status="COMPLETED",
                    completed_at=datetime(2026, 11, 3, 5, tzinfo=UTC),
                    created_at=now,
                    updated_at=now,
                ),
                TaskORM(
                    id=uuid7(),
                    roadmap_id=roadmap_id,
                    milestone_id=milestone_id,
                    title="T2",
                    estimated_minutes=60,
                    scheduled_date=date(2026, 11, 4),
                    status="TODO",
                    created_at=now,
                    updated_at=now,
                ),
                TaskORM(
                    id=uuid7(),
                    roadmap_id=roadmap_id,
                    milestone_id=milestone_id,
                    title="Old",
                    estimated_minutes=30,
                    scheduled_date=date(2026, 10, 20),
                    status="TODO",
                    created_at=now,
                    updated_at=now,
                ),
            ]
        )
        # Proofs: one in-period on this roadmap, one on ANOTHER roadmap, one long ago.
        common = {"user_id": user_id, "questions": [], "confidence": 0.8}
        s.add_all(
            [
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=milestone_id,
                    status="NEEDS_REVIEW",
                    score=40,
                    graded_at=datetime(2026, 11, 4, 3, tzinfo=UTC),
                    submitted_at=datetime(2026, 11, 4, 3, tzinfo=UTC),
                    **common,
                ),
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=other_ms,
                    status="PASSED",
                    score=95,
                    graded_at=datetime(2026, 11, 4, 3, tzinfo=UTC),
                    submitted_at=datetime(2026, 11, 4, 3, tzinfo=UTC),
                    **common,
                ),
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=milestone_id,
                    status="PASSED",
                    score=90,
                    graded_at=datetime(2026, 9, 1, 3, tzinfo=UTC),
                    submitted_at=datetime(2026, 9, 1, 3, tzinfo=UTC),
                    **common,
                ),
            ]
        )
        await s.commit()
    app.dependency_overrides[get_evaluation_llm_provider] = lambda: None
    try:
        yield user_id, roadmap_id
    finally:
        app.dependency_overrides.pop(get_evaluation_llm_provider, None)
        async with async_session_factory() as s:
            await s.execute(delete(MilestoneProofORM).where(MilestoneProofORM.user_id == user_id))
            await s.execute(delete(UserORM).where(UserORM.id == user_id))
            await s.commit()


def _headers(user_id: UUID) -> dict[str, str]:
    token = JwtTokenProvider.create_access_token(
        user_id=user_id, email=f"review_v2_{user_id.hex}@focusflow.vn", role="LEARNER", tier="FREE"
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_weekly_scoping_followup_loop_and_monthly_review(seeded: tuple[UUID, UUID]) -> None:
    user_id, roadmap_id = seeded
    h = _headers(user_id)
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        w1 = await c.post(
            "/api/v1/evaluation/weekly-reviews/generate-jobs",
            headers=h,
            json={
                "roadmap_id": str(roadmap_id),
                "period_start": W1_START.isoformat(),
                "period_end": W1_END.isoformat(),
                "reflection": {},
            },
        )
        assert w1.status_code == 202, w1.text
        s1 = w1.json()["quantitative_summary"]
        assert s1["scope"] == "ROADMAP"
        assert s1["overdue_tasks_count"] == 1  # T2 due in W1
        assert s1["backlog_overdue_tasks_count"] == 1  # "Old" is pre-period debt, reported apart
        assert (
            s1["proofs_count"] == 1 and s1["proofs_needs_review_count"] == 1
        )  # only this roadmap, this week
        # No study session logged this week -> the first commitment is to actually practise.
        assert s1["insights"]["main_bottleneck"] == "NO_PRACTICE"
        assert w1.json()["action_items"][0]["metric_key"] == "completed_sessions_count"

        w2 = await c.post(
            "/api/v1/evaluation/weekly-reviews/generate-jobs",
            headers=h,
            json={
                "roadmap_id": str(roadmap_id),
                "period_start": W2_START.isoformat(),
                "period_end": W2_END.isoformat(),
                "reflection": {},
            },
        )
        assert w2.status_code == 202, w2.text
        followup = w2.json()["action_followup"]
        assert followup and followup[0]["metric_key"] == "completed_sessions_count"
        assert followup[0]["status"] == "AUTO_MISSED"  # still no sessions in W2

        month = await c.post(
            "/api/v1/evaluation/monthly-reviews/generate-jobs",
            headers=h,
            json={"roadmap_id": str(roadmap_id), "year": 2026, "month": 11},
        )
        assert month.status_code == 202, month.text
        body = month.json()
        assert body["review_cycle"] == "MONTHLY"
        assert body["quantitative_summary"]["weekly_reviews_count"] == 2

        again = await c.post(
            "/api/v1/evaluation/monthly-reviews/generate-jobs",
            headers=h,
            json={"roadmap_id": str(roadmap_id), "year": 2026, "month": 11},
        )
        assert again.status_code == 202 and again.json()["id"] == body["id"]  # idempotent per month

        listed = await c.get(
            f"/api/v1/evaluation/monthly-reviews?roadmap_id={roadmap_id}", headers=h
        )
        assert [r["id"] for r in listed.json()] == [body["id"]]
        weekly = await c.get(
            f"/api/v1/evaluation/weekly-reviews?roadmap_id={roadmap_id}", headers=h
        )
        assert len(weekly.json()) == 2  # monthly never leaks into the weekly history


@pytest.mark.asyncio
async def test_get_proof_metrics_respects_user_timezone() -> None:
    """Proof graded at 01:30 +07:00 on Nov 2 (Nov 1 18:30 UTC) must fall inside Nov 2..Nov 8 ICT."""
    from src.evaluation.infrastructure.repositories.intelligence_repository import (
        SqlAlchemyEvaluationIntelligenceRepository,
    )

    user_id, goal_id, roadmap_id, milestone_id = uuid7(), uuid7(), uuid7(), uuid7()
    now = datetime.now(UTC)
    async with async_session_factory() as s:
        s.add(
            UserORM(
                id=user_id,
                email=f"proof_tz_{user_id.hex}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Proof TZ Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await s.flush()
        s.add(
            GoalORM(
                id=goal_id,
                user_id=user_id,
                title="TZ Proof",
                raw_description="TZ Proof",
                status="ACTIVE",
                prior_knowledge_level="BEGINNER",
                created_at=now,
                updated_at=now,
            )
        )
        await s.flush()
        s.add(
            RoadmapORM(
                id=roadmap_id,
                user_id=user_id,
                goal_id=goal_id,
                title="TZ Roadmap",
                status="ACTIVE",
                created_at=now,
                updated_at=now,
            )
        )
        await s.flush()
        s.add(
            MilestoneORM(
                id=milestone_id,
                roadmap_id=roadmap_id,
                sequence_order=1,
                title="M1",
                status="IN_PROGRESS",
                created_at=now,
                updated_at=now,
            )
        )
        await s.flush()
        # 2026-11-01T18:30:00Z == 2026-11-02 01:30:00 +07:00
        s.add(
            MilestoneProofORM(
                id=uuid7(),
                milestone_id=milestone_id,
                user_id=user_id,
                questions=[],
                status="PASSED",
                score=88,
                confidence=0.85,
                graded_at=datetime(2026, 11, 1, 18, 30, tzinfo=UTC),
                submitted_at=datetime(2026, 11, 1, 18, 30, tzinfo=UTC),
            )
        )
        await s.commit()

    try:
        async with async_session_factory() as s:
            repo = SqlAlchemyEvaluationIntelligenceRepository(s)
            ict_metrics = await repo.get_proof_metrics(
                user_id,
                milestone_ids=[milestone_id],
                period_start=date(2026, 11, 2),
                period_end=date(2026, 11, 8),
            )
            assert ict_metrics["proofs_count"] == 1
            assert ict_metrics["proofs_passed_count"] == 1
            assert ict_metrics["avg_proof_score"] == 88.0

            utc_metrics = await repo.get_proof_metrics(
                user_id,
                milestone_ids=[milestone_id],
                period_start=date(2026, 11, 2),
                period_end=date(2026, 11, 8),
                user_timezone="UTC",
            )
            assert utc_metrics["proofs_count"] == 0
    finally:
        async with async_session_factory() as s:
            await s.execute(delete(MilestoneProofORM).where(MilestoneProofORM.user_id == user_id))
            await s.execute(delete(UserORM).where(UserORM.id == user_id))
            await s.commit()

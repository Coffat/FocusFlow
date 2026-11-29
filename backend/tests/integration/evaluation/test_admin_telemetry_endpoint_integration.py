from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import httpx
import jwt
import pytest
import structlog.testing
from httpx import ASGITransport
from sqlalchemy import delete
from uuid6 import uuid7

from src.account.infrastructure.orm.learner_memory_orm import LearnerConceptMasteryORM
from src.account.infrastructure.orm.user_orm import UserORM
from src.evaluation.infrastructure.orm.milestone_proof_orm import MilestoneProofORM
from src.evaluation.infrastructure.orm.schedule_change_log_orm import ScheduleChangeLogORM
from src.evaluation.presentation.tasks import emit_daily_ai_quality_telemetry_snapshot
from src.execution.infrastructure.orm.session_orm import StudySessionORM
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.main import app
from src.planning.infrastructure.orm.planning_orm import (
    GoalORM,
    MilestoneORM,
    RoadmapORM,
    ScheduleProposalORM,
)
from src.shared_kernel.config import get_settings
from src.shared_kernel.infrastructure.database.session import async_session_factory


def _make_access_token(user_id: UUID) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


async def _cleanup_users(*user_ids: UUID) -> None:
    async with async_session_factory() as session:
        await session.execute(delete(UserORM).where(UserORM.id.in_(list(user_ids))))
        await session.commit()


@pytest.mark.asyncio
async def test_admin_telemetry_endpoint_rbac_filtering_and_daily_snapshot_cron() -> None:
    admin_id = uuid7()
    locked_admin_id = uuid7()
    learner_a = uuid7()
    learner_b = uuid7()
    goal_a = uuid7()
    goal_b = uuid7()
    roadmap_a_recent = uuid7()
    roadmap_a_old = uuid7()
    roadmap_b = uuid7()
    milestone_a = uuid7()
    milestone_b = uuid7()
    task_a1 = uuid7()
    task_a2 = uuid7()
    task_b1 = uuid7()

    now = datetime.now(UTC)
    recent = now - timedelta(days=2)
    old = now - timedelta(days=60)

    admin_email = f"admin_telemetry_{admin_id.hex}@focusflow.vn"
    locked_admin_email = f"locked_admin_telemetry_{locked_admin_id.hex}@focusflow.vn"
    learner_a_email = f"learner_a_telemetry_{learner_a.hex}@focusflow.vn"
    learner_b_email = f"learner_b_telemetry_{learner_b.hex}@focusflow.vn"

    async with async_session_factory() as session:
        session.add_all(
            [
                UserORM(
                    id=admin_id,
                    email=admin_email,
                    password_hash="argon2id$mockhash",
                    full_name="Telemetry Admin",
                    timezone="Asia/Ho_Chi_Minh",
                    role="ADMIN",
                    tier="FREE",
                    is_locked=False,
                ),
                UserORM(
                    id=locked_admin_id,
                    email=locked_admin_email,
                    password_hash="argon2id$mockhash",
                    full_name="Locked Telemetry Admin",
                    timezone="Asia/Ho_Chi_Minh",
                    role="ADMIN",
                    tier="FREE",
                    is_locked=True,
                ),
                UserORM(
                    id=learner_a,
                    email=learner_a_email,
                    password_hash="argon2id$mockhash",
                    full_name="Telemetry Learner Alpha",
                    timezone="Asia/Ho_Chi_Minh",
                    role="LEARNER",
                    tier="FREE",
                    is_locked=False,
                ),
                UserORM(
                    id=learner_b,
                    email=learner_b_email,
                    password_hash="argon2id$mockhash",
                    full_name="Telemetry Learner Beta",
                    timezone="Asia/Ho_Chi_Minh",
                    role="LEARNER",
                    tier="FREE",
                    is_locked=False,
                ),
            ]
        )
        await session.flush()

        session.add_all(
            [
                GoalORM(
                    id=goal_a,
                    user_id=learner_a,
                    title="Distributed Databases",
                    raw_description="Study storage engines",
                    status="ACTIVE",
                    prior_knowledge_level="INTERMEDIATE",
                    created_at=old,
                    updated_at=recent,
                ),
                GoalORM(
                    id=goal_b,
                    user_id=learner_b,
                    title="Rust Systems",
                    raw_description="Learn async Rust",
                    status="ACTIVE",
                    prior_knowledge_level="BEGINNER",
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )
        await session.flush()

        session.add_all(
            [
                RoadmapORM(
                    id=roadmap_a_recent,
                    user_id=learner_a,
                    goal_id=goal_a,
                    title="Storage Engine Core",
                    status="ACTIVE",
                    created_at=recent,
                    updated_at=recent,
                ),
                RoadmapORM(
                    id=roadmap_a_old,
                    user_id=learner_a,
                    goal_id=goal_a,
                    title="Old Archived Plan",
                    status="PAUSED",
                    created_at=old,
                    updated_at=old,
                ),
                RoadmapORM(
                    id=roadmap_b,
                    user_id=learner_b,
                    goal_id=goal_b,
                    title="Async Rust Roadmap",
                    status="ACTIVE",
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )
        await session.flush()

        session.add_all(
            [
                MilestoneORM(
                    id=milestone_a,
                    roadmap_id=roadmap_a_recent,
                    sequence_order=1,
                    title="B-Tree & WAL",
                    status="IN_PROGRESS",
                    created_at=recent,
                    updated_at=recent,
                ),
                MilestoneORM(
                    id=milestone_b,
                    roadmap_id=roadmap_b,
                    sequence_order=1,
                    title="Tokio Runtime",
                    status="IN_PROGRESS",
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )
        await session.flush()

        # Proposals:
        # Learner A recent: 1 APPLIED (user_edit_count=2), 1 DISCARDED (user_edit_count=0)
        # Learner A old (60d ago): 1 DISCARDED (user_edit_count=1)
        # Learner B recent: 1 APPLIED (user_edit_count=0)
        session.add_all(
            [
                ScheduleProposalORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a_recent,
                    user_id=learner_a,
                    proposal_data={"blocks": []},
                    original_proposal_data={"blocks": []},
                    user_edit_count=2,
                    status="APPLIED",
                    applied_at=recent,
                    created_at=recent,
                    updated_at=recent,
                ),
                ScheduleProposalORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a_recent,
                    user_id=learner_a,
                    proposal_data={"blocks": []},
                    original_proposal_data={"blocks": []},
                    user_edit_count=0,
                    status="DISCARDED",
                    created_at=recent + timedelta(hours=1),
                    updated_at=recent + timedelta(hours=1),
                ),
                ScheduleProposalORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a_old,
                    user_id=learner_a,
                    proposal_data={"blocks": []},
                    original_proposal_data={"blocks": []},
                    user_edit_count=1,
                    status="DISCARDED",
                    created_at=old,
                    updated_at=old,
                ),
                ScheduleProposalORM(
                    id=uuid7(),
                    roadmap_id=roadmap_b,
                    user_id=learner_b,
                    proposal_data={"blocks": []},
                    original_proposal_data={"blocks": []},
                    user_edit_count=0,
                    status="APPLIED",
                    applied_at=recent,
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )

        # Tasks:
        # Learner A recent: 1 COMPLETED, 1 CANCELLED
        # Learner B recent: 1 COMPLETED
        session.add_all(
            [
                TaskORM(
                    id=task_a1,
                    roadmap_id=roadmap_a_recent,
                    milestone_id=milestone_a,
                    title="Implement WAL append",
                    estimated_minutes=60,
                    status="COMPLETED",
                    completed_at=recent + timedelta(hours=2),
                    reschedule_count=1,
                    created_at=recent,
                    updated_at=recent,
                ),
                TaskORM(
                    id=task_a2,
                    roadmap_id=roadmap_a_recent,
                    milestone_id=milestone_a,
                    title="Optional B-Tree split benchmark",
                    estimated_minutes=45,
                    status="CANCELLED",
                    completed_at=None,
                    reschedule_count=0,
                    created_at=recent,
                    updated_at=recent,
                ),
                TaskORM(
                    id=task_b1,
                    roadmap_id=roadmap_b,
                    milestone_id=milestone_b,
                    title="Build Tokio echo server",
                    estimated_minutes=60,
                    status="COMPLETED",
                    completed_at=recent + timedelta(hours=3),
                    reschedule_count=0,
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )
        await session.flush()

        # Sessions:
        # Learner A recent: 1 COMPLETED (60/60 -> 1.0), 1 PARTIAL_COMPLETED (30/60 -> 0.5)
        # Learner B recent: 1 COMPLETED (60/60 -> 1.0)
        session.add_all(
            [
                StudySessionORM(
                    id=uuid7(),
                    user_id=learner_a,
                    roadmap_id=roadmap_a_recent,
                    started_at=recent,
                    ended_at=recent + timedelta(minutes=60),
                    planned_minutes=60,
                    actual_minutes=60,
                    status="COMPLETED",
                    last_heartbeat_at=recent + timedelta(minutes=60),
                    created_at=recent,
                    updated_at=recent,
                ),
                StudySessionORM(
                    id=uuid7(),
                    user_id=learner_a,
                    roadmap_id=roadmap_a_recent,
                    started_at=recent + timedelta(hours=2),
                    ended_at=recent + timedelta(hours=2, minutes=30),
                    planned_minutes=60,
                    actual_minutes=30,
                    status="PARTIAL_COMPLETED",
                    last_heartbeat_at=recent + timedelta(hours=2, minutes=30),
                    created_at=recent + timedelta(hours=2),
                    updated_at=recent + timedelta(hours=2),
                ),
                StudySessionORM(
                    id=uuid7(),
                    user_id=learner_b,
                    roadmap_id=roadmap_b,
                    started_at=recent,
                    ended_at=recent + timedelta(minutes=60),
                    planned_minutes=60,
                    actual_minutes=60,
                    status="COMPLETED",
                    last_heartbeat_at=recent + timedelta(minutes=60),
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )

        # ScheduleChangeLog: 1 MANUAL_EDIT on task_a1
        session.add(
            ScheduleChangeLogORM(
                id=uuid7(),
                roadmap_id=roadmap_a_recent,
                task_id=task_a1,
                trigger_type="MANUAL_EDIT",
                affected_tasks_count=1,
                total_shifted_minutes=30,
                diff_payload={"field": "scheduled_start"},
                created_at=recent,
            )
        )

        # MilestoneProofs:
        # Learner A / milestone_a: score 50 (conf 0.85 -> illusion) then score 80 (conf 0.80) -> delta +30
        # Learner B / milestone_b: score 90 (conf 0.90)
        session.add_all(
            [
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=milestone_a,
                    user_id=learner_a,
                    status="NEEDS_REVIEW",
                    questions=[],
                    answers=[],
                    score=50,
                    confidence=Decimal("0.8500"),
                    created_at=recent,
                    submitted_at=recent + timedelta(hours=1),
                ),
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=milestone_a,
                    user_id=learner_a,
                    status="PASSED",
                    questions=[],
                    answers=[],
                    score=80,
                    confidence=Decimal("0.8000"),
                    created_at=recent + timedelta(hours=4),
                    submitted_at=recent + timedelta(hours=5),
                ),
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=milestone_b,
                    user_id=learner_b,
                    status="PASSED",
                    questions=[],
                    answers=[],
                    score=90,
                    confidence=Decimal("0.9000"),
                    created_at=recent,
                    submitted_at=recent + timedelta(hours=2),
                ),
            ]
        )

        # Concept masteries:
        # Learner A: 0.70 (recent), Learner B: 0.90 (recent)
        session.add_all(
            [
                LearnerConceptMasteryORM(
                    id=uuid7(),
                    user_id=learner_a,
                    concept_key=f"milestone:{milestone_a}",
                    mastery_score=Decimal("0.7000"),
                    evidence_count=2,
                    last_evidence_type="PROVE_MODE",
                    updated_at=recent,
                ),
                LearnerConceptMasteryORM(
                    id=uuid7(),
                    user_id=learner_b,
                    concept_key=f"milestone:{milestone_b}",
                    mastery_score=Decimal("0.9000"),
                    evidence_count=1,
                    last_evidence_type="PROVE_MODE",
                    updated_at=recent,
                ),
            ]
        )
        await session.commit()

    admin_token = _make_access_token(admin_id)
    locked_admin_token = _make_access_token(locked_admin_id)
    learner_token = _make_access_token(learner_a)

    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # 1. Unauthenticated -> 401
            unauth_resp = await client.get("/api/v1/admin/telemetry/ai-quality")
            assert unauth_resp.status_code == 401

            # 2. LEARNER -> 403 Forbidden
            learner_resp = await client.get(
                "/api/v1/admin/telemetry/ai-quality",
                cookies={"access_token": learner_token},
            )
            assert learner_resp.status_code == 403

            # 2b. Locked ADMIN -> 403 Forbidden
            locked_admin_resp = await client.get(
                "/api/v1/admin/telemetry/ai-quality",
                cookies={"access_token": locked_admin_token},
            )
            assert locked_admin_resp.status_code == 403

            # 3. ADMIN system-wide (window_days=30): aggregates both learner_a and learner_b, excludes 60d-old proposal
            sys_30d_resp = await client.get(
                "/api/v1/admin/telemetry/ai-quality",
                params={"window_days": 30},
                cookies={"access_token": admin_token},
            )
            assert sys_30d_resp.status_code == 200
            sys_30d = sys_30d_resp.json()
            assert sys_30d["scope"] == "SYSTEM"
            assert sys_30d["user_id"] is None
            assert sys_30d["window_days"] == 30
            assert sys_30d["active_users_count"] >= 2
            assert sys_30d["total_roadmaps_count"] >= 2
            assert sys_30d["total_proposals"] >= 3
            assert sys_30d["applied_proposals"] >= 2
            assert sys_30d["apply_rate"] is not None
            assert sys_30d["task_completion_rate"] is not None
            assert sys_30d["session_completion_rate"] is not None
            assert sys_30d["mastery_delta"] is not None
            assert sys_30d["mean_concept_mastery"] is not None
            assert sys_30d["proof_attempts_count"] >= 3
            assert sys_30d["concept_masteries_count"] >= 2

            # 4. ADMIN filtered to learner_a with window_days=7 vs all_time=true
            user_a_7d_resp = await client.get(
                "/api/v1/admin/telemetry/ai-quality",
                params={"window_days": 7, "user_id": str(learner_a)},
                cookies={"access_token": admin_token},
            )
            assert user_a_7d_resp.status_code == 200
            user_a_7d = user_a_7d_resp.json()
            assert user_a_7d["scope"] == "USER"
            assert user_a_7d["user_id"] == str(learner_a)
            assert user_a_7d["window_days"] == 7
            assert user_a_7d["active_users_count"] == 1
            assert user_a_7d["total_roadmaps_count"] == 1
            assert user_a_7d["total_proposals"] == 2
            assert user_a_7d["applied_proposals"] == 1
            assert user_a_7d["discarded_proposals"] == 1
            assert user_a_7d["apply_rate"] == pytest.approx(0.5)
            assert user_a_7d["proposal_edit_rate"] == pytest.approx(0.5)
            assert user_a_7d["avg_proposal_edits"] == pytest.approx(1.0)
            assert user_a_7d["task_cancel_rate"] == pytest.approx(0.5)
            assert user_a_7d["task_manual_edit_rate"] == pytest.approx(0.5)
            assert user_a_7d["task_completion_rate"] == pytest.approx(1.0)
            assert user_a_7d["session_completion_rate"] == pytest.approx(0.5)
            assert user_a_7d["session_early_stop_rate"] == pytest.approx(0.5)
            assert user_a_7d["mean_actual_to_planned_ratio"] == pytest.approx(0.75)
            assert user_a_7d["mastery_delta"] == pytest.approx(30.0)
            assert user_a_7d["milestones_with_repeat_proofs"] == 1
            assert user_a_7d["mean_concept_mastery"] == pytest.approx(0.70)
            # errors: |0.85 - 0.50| = 0.35, |0.80 - 0.80| = 0.0 -> mean = 0.175
            assert user_a_7d["mean_calibration_error"] == pytest.approx(0.175)
            assert user_a_7d["illusion_of_competence_rate"] == pytest.approx(0.5)
            assert user_a_7d["proof_attempts_count"] == 2
            assert user_a_7d["concept_masteries_count"] == 1
            assert user_a_7d["insufficient_data_signals"] == []

            # all_time=true includes learner_a's 60-day-old discarded proposal & archived roadmap
            user_a_all_resp = await client.get(
                "/api/v1/admin/telemetry/ai-quality",
                params={"all_time": "true", "user_id": str(learner_a)},
                cookies={"access_token": admin_token},
            )
            assert user_a_all_resp.status_code == 200
            user_a_all = user_a_all_resp.json()
            assert user_a_all["window_days"] is None
            assert user_a_all["total_roadmaps_count"] == 2
            assert user_a_all["total_proposals"] == 3
            assert user_a_all["applied_proposals"] == 1
            assert user_a_all["discarded_proposals"] == 2
            assert user_a_all["apply_rate"] == pytest.approx(1 / 3)

            # 5. Direct Taskiq daily snapshot task emits structured JSON logs with ZERO PII
            with structlog.testing.capture_logs() as captured:
                result = await emit_daily_ai_quality_telemetry_snapshot(now=now)

            assert set(result["windows"].keys()) == {7, 30}
            snapshot_events = [
                entry
                for entry in captured
                if entry.get("event") == "ai_quality_telemetry_daily_snapshot"
            ]
            assert len(snapshot_events) == 2
            assert {entry["window_days"] for entry in snapshot_events} == {7, 30}

            serialized_logs = json.dumps(snapshot_events, default=str)
            for forbidden_pii in (
                admin_email,
                learner_a_email,
                learner_b_email,
                str(admin_id),
                str(learner_a),
                str(learner_b),
                str(roadmap_a_recent),
                str(roadmap_b),
                "Telemetry Learner Alpha",
                "Telemetry Learner Beta",
            ):
                assert forbidden_pii not in serialized_logs
            for entry in snapshot_events:
                assert "user_id" not in entry
                assert "email" not in entry
                assert "roadmap_id" not in entry
    finally:
        await _cleanup_users(admin_id, locked_admin_id, learner_a, learner_b)

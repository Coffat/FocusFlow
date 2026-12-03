from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import delete
from uuid6 import uuid7

from src.account.infrastructure.orm.learner_memory_orm import LearnerConceptMasteryORM
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.public_api import create_learner_memory_query_port
from src.evaluation.application.use_cases.quality_telemetry import (
    ComputeUserSignalQualityTelemetryUseCase,
)
from src.evaluation.infrastructure.orm.milestone_proof_orm import MilestoneProofORM
from src.evaluation.infrastructure.orm.schedule_change_log_orm import ScheduleChangeLogORM
from src.evaluation.infrastructure.repositories.quality_telemetry_repository import (
    SqlAlchemyEvaluationQualityTelemetryRepository,
)
from src.execution.infrastructure.orm.session_orm import StudySessionORM
from src.execution.infrastructure.orm.task_orm import TaskORM
from src.execution.public_api import create_execution_quality_telemetry_port
from src.planning.infrastructure.orm.planning_orm import (
    GoalORM,
    MilestoneORM,
    RoadmapORM,
    ScheduleProposalORM,
)
from src.planning.public_api import create_planning_quality_telemetry_port
from src.shared_kernel.infrastructure.database.session import async_session_factory


async def _cleanup_users(*user_ids: UUID) -> None:
    async with async_session_factory() as session:
        await session.execute(delete(UserORM).where(UserORM.id.in_(list(user_ids))))
        await session.commit()


@pytest.mark.asyncio
async def test_user_signal_quality_telemetry_end_to_end_and_idor() -> None:
    user_a = uuid7()
    user_b = uuid7()
    goal_a = uuid7()
    goal_b = uuid7()
    roadmap_a1 = uuid7()
    roadmap_a2 = uuid7()
    roadmap_b = uuid7()
    milestone_a1 = uuid7()
    milestone_a2 = uuid7()
    milestone_b = uuid7()
    task_a1_1 = uuid7()
    task_a1_2 = uuid7()
    task_a1_3 = uuid7()
    task_a1_4 = uuid7()
    task_a2_1 = uuid7()
    task_b_1 = uuid7()

    now = datetime(2026, 4, 20, 12, 0, tzinfo=UTC)
    recent = now - timedelta(days=2)
    old = now - timedelta(days=45)

    async with async_session_factory() as session:
        session.add_all(
            [
                UserORM(
                    id=user_a,
                    email=f"telemetry_a_{user_a.hex}@focusflow.vn",
                    password_hash="argon2id$mockhash",
                    full_name="Telemetry Learner A",
                    timezone="Asia/Ho_Chi_Minh",
                    role="LEARNER",
                    tier="FREE",
                    is_locked=False,
                ),
                UserORM(
                    id=user_b,
                    email=f"telemetry_b_{user_b.hex}@focusflow.vn",
                    password_hash="argon2id$mockhash",
                    full_name="Telemetry Learner B",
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
                    user_id=user_a,
                    title="Systems Architecture",
                    raw_description="Learn distributed systems",
                    status="ACTIVE",
                    prior_knowledge_level="INTERMEDIATE",
                    created_at=old,
                    updated_at=old,
                ),
                GoalORM(
                    id=goal_b,
                    user_id=user_b,
                    title="Python Basics",
                    raw_description="Learn Python fundamentals",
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
                    id=roadmap_a1,
                    user_id=user_a,
                    goal_id=goal_a,
                    title="Distributed Systems Core",
                    status="ACTIVE",
                    created_at=old,
                    updated_at=recent,
                ),
                RoadmapORM(
                    id=roadmap_a2,
                    user_id=user_a,
                    goal_id=goal_a,
                    title="Old Archived Roadmap",
                    status="PAUSED",
                    created_at=old,
                    updated_at=old,
                ),
                RoadmapORM(
                    id=roadmap_b,
                    user_id=user_b,
                    goal_id=goal_b,
                    title="User B Roadmap",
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
                    id=milestone_a1,
                    roadmap_id=roadmap_a1,
                    sequence_order=1,
                    title="Consensus & Raft",
                    status="IN_PROGRESS",
                    created_at=recent,
                    updated_at=recent,
                ),
                MilestoneORM(
                    id=milestone_a2,
                    roadmap_id=roadmap_a2,
                    sequence_order=1,
                    title="Legacy Milestone",
                    status="COMPLETED",
                    created_at=old,
                    updated_at=old,
                ),
                MilestoneORM(
                    id=milestone_b,
                    roadmap_id=roadmap_b,
                    sequence_order=1,
                    title="User B Milestone",
                    status="IN_PROGRESS",
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )
        await session.flush()

        # Proposals:
        # Roadmap A1 (recent): 2 APPLIED (1 edited: 2 edits), 1 DISCARDED (edited: 1 edit) -> 3 total, apply_rate=2/3
        # Roadmap A2 (old): 1 DISCARDED (0 edits)
        # Roadmap B (recent): 1 APPLIED (0 edits)
        session.add_all(
            [
                ScheduleProposalORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a1,
                    user_id=user_a,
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
                    roadmap_id=roadmap_a1,
                    user_id=user_a,
                    proposal_data={"blocks": []},
                    original_proposal_data={"blocks": []},
                    user_edit_count=0,
                    status="APPLIED",
                    applied_at=recent + timedelta(hours=2),
                    created_at=recent + timedelta(hours=1),
                    updated_at=recent + timedelta(hours=2),
                ),
                ScheduleProposalORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a1,
                    user_id=user_a,
                    proposal_data={"blocks": []},
                    original_proposal_data={"blocks": []},
                    user_edit_count=1,
                    status="DISCARDED",
                    created_at=recent + timedelta(hours=3),
                    updated_at=recent + timedelta(hours=3),
                ),
                ScheduleProposalORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a2,
                    user_id=user_a,
                    proposal_data={"blocks": []},
                    original_proposal_data={"blocks": []},
                    user_edit_count=0,
                    status="DISCARDED",
                    created_at=old,
                    updated_at=old,
                ),
                ScheduleProposalORM(
                    id=uuid7(),
                    roadmap_id=roadmap_b,
                    user_id=user_b,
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
        # Roadmap A1 (recent): 4 tasks -> 2 COMPLETED, 1 CANCELLED, 1 TODO (1 rescheduled)
        # Roadmap A2 (old): 1 COMPLETED task
        # Roadmap B (recent): 1 TODO task
        session.add_all(
            [
                TaskORM(
                    id=task_a1_1,
                    roadmap_id=roadmap_a1,
                    milestone_id=milestone_a1,
                    title="Read Raft paper",
                    estimated_minutes=60,
                    status="COMPLETED",
                    completed_at=recent + timedelta(hours=4),
                    reschedule_count=1,
                    created_at=recent,
                    updated_at=recent,
                ),
                TaskORM(
                    id=task_a1_2,
                    roadmap_id=roadmap_a1,
                    milestone_id=milestone_a1,
                    title="Implement leader election",
                    estimated_minutes=90,
                    status="COMPLETED",
                    completed_at=recent + timedelta(hours=5),
                    reschedule_count=0,
                    created_at=recent,
                    updated_at=recent,
                ),
                TaskORM(
                    id=task_a1_3,
                    roadmap_id=roadmap_a1,
                    milestone_id=milestone_a1,
                    title="Optional benchmark",
                    estimated_minutes=45,
                    status="CANCELLED",
                    completed_at=None,
                    reschedule_count=0,
                    created_at=recent,
                    updated_at=recent,
                ),
                TaskORM(
                    id=task_a1_4,
                    roadmap_id=roadmap_a1,
                    milestone_id=milestone_a1,
                    title="Log compaction exercise",
                    estimated_minutes=60,
                    status="TODO",
                    completed_at=None,
                    reschedule_count=0,
                    created_at=recent,
                    updated_at=recent,
                ),
                TaskORM(
                    id=task_a2_1,
                    roadmap_id=roadmap_a2,
                    milestone_id=milestone_a2,
                    title="Old task",
                    estimated_minutes=30,
                    status="COMPLETED",
                    completed_at=old + timedelta(hours=1),
                    reschedule_count=0,
                    created_at=old,
                    updated_at=old,
                ),
                TaskORM(
                    id=task_b_1,
                    roadmap_id=roadmap_b,
                    milestone_id=milestone_b,
                    title="User B task",
                    estimated_minutes=30,
                    status="TODO",
                    completed_at=None,
                    reschedule_count=0,
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )
        await session.flush()

        # Sessions:
        # Roadmap A1 (recent):
        #   - COMPLETED: planned=60, actual=60 (ratio 1.0)
        #   - PARTIAL_COMPLETED: planned=60, actual=30 (ratio 0.5)
        #   - CANCELLED: planned=45, actual=0 (excluded from ratio)
        #   -> mean_actual_to_planned_ratio = 0.75, completion_rate = 1/3, early_stop = 2/3
        # Roadmap B (recent):
        #   - COMPLETED: planned=30, actual=30
        session.add_all(
            [
                StudySessionORM(
                    id=uuid7(),
                    user_id=user_a,
                    roadmap_id=roadmap_a1,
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
                    user_id=user_a,
                    roadmap_id=roadmap_a1,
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
                    user_id=user_a,
                    roadmap_id=roadmap_a1,
                    started_at=recent + timedelta(hours=4),
                    ended_at=recent + timedelta(hours=4, minutes=5),
                    planned_minutes=45,
                    actual_minutes=0,
                    status="CANCELLED",
                    last_heartbeat_at=recent + timedelta(hours=4, minutes=5),
                    created_at=recent + timedelta(hours=4),
                    updated_at=recent + timedelta(hours=4),
                ),
                StudySessionORM(
                    id=uuid7(),
                    user_id=user_b,
                    roadmap_id=roadmap_b,
                    started_at=recent,
                    ended_at=recent + timedelta(minutes=30),
                    planned_minutes=30,
                    actual_minutes=30,
                    status="COMPLETED",
                    last_heartbeat_at=recent + timedelta(minutes=30),
                    created_at=recent,
                    updated_at=recent,
                ),
            ]
        )

        # ScheduleChangeLogs:
        # Roadmap A1: 2 MANUAL_EDIT logs on task_a1_1 (same task -> 1 unique task!) + 1 AI_REPLAN (ignored)
        #             + 1 MANUAL_EDIT with task_id=None (counted as event, not unique task)
        session.add_all(
            [
                ScheduleChangeLogORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a1,
                    task_id=task_a1_1,
                    trigger_type="MANUAL_EDIT",
                    affected_tasks_count=1,
                    total_shifted_minutes=30,
                    diff_payload={"field": "scheduled_start"},
                    created_at=recent,
                ),
                ScheduleChangeLogORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a1,
                    task_id=task_a1_1,
                    trigger_type="MANUAL_EDIT",
                    affected_tasks_count=1,
                    total_shifted_minutes=15,
                    diff_payload={"field": "scheduled_start"},
                    created_at=recent + timedelta(minutes=10),
                ),
                ScheduleChangeLogORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a1,
                    task_id=None,
                    trigger_type="MANUAL_EDIT",
                    affected_tasks_count=1,
                    total_shifted_minutes=0,
                    diff_payload={},
                    created_at=recent + timedelta(minutes=20),
                ),
                ScheduleChangeLogORM(
                    id=uuid7(),
                    roadmap_id=roadmap_a1,
                    task_id=task_a1_2,
                    trigger_type="AI_REPLAN",
                    affected_tasks_count=1,
                    total_shifted_minutes=60,
                    diff_payload={},
                    created_at=recent + timedelta(minutes=30),
                ),
            ]
        )

        # MilestoneProofs:
        # User A / milestone_a1 (recent): attempt 1 (score=50, conf=0.85 -> illusion!), attempt 2 (score=85, conf=0.80)
        # User A / milestone_a2 (old): single attempt (score=90, conf=0.90)
        # User B / milestone_b (recent): single attempt (score=70, conf=0.70)
        session.add_all(
            [
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=milestone_a1,
                    user_id=user_a,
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
                    milestone_id=milestone_a1,
                    user_id=user_a,
                    status="PASSED",
                    questions=[],
                    answers=[],
                    score=85,
                    confidence=Decimal("0.8000"),
                    created_at=recent + timedelta(hours=5),
                    submitted_at=recent + timedelta(hours=6),
                ),
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=milestone_a2,
                    user_id=user_a,
                    status="PASSED",
                    questions=[],
                    answers=[],
                    score=90,
                    confidence=Decimal("0.9000"),
                    created_at=old,
                    submitted_at=old + timedelta(hours=1),
                ),
                MilestoneProofORM(
                    id=uuid7(),
                    milestone_id=milestone_b,
                    user_id=user_b,
                    status="PASSED",
                    questions=[],
                    answers=[],
                    score=70,
                    confidence=Decimal("0.7000"),
                    created_at=recent,
                    submitted_at=recent + timedelta(hours=1),
                ),
            ]
        )

        # Concept masteries:
        # User A: 0.60 and 0.90 -> mean 0.75
        # User B: 0.40
        session.add_all(
            [
                LearnerConceptMasteryORM(
                    id=uuid7(),
                    user_id=user_a,
                    concept_key=f"milestone:{milestone_a1}",
                    mastery_score=Decimal("0.6000"),
                    evidence_count=2,
                    last_evidence_type="PROVE_MODE",
                    updated_at=recent,
                ),
                LearnerConceptMasteryORM(
                    id=uuid7(),
                    user_id=user_a,
                    concept_key="concept:raft-consensus",
                    mastery_score=Decimal("0.9000"),
                    evidence_count=3,
                    last_evidence_type="PROVE_MODE",
                    updated_at=recent,
                ),
                LearnerConceptMasteryORM(
                    id=uuid7(),
                    user_id=user_b,
                    concept_key=f"milestone:{milestone_b}",
                    mastery_score=Decimal("0.4000"),
                    evidence_count=1,
                    last_evidence_type="PROVE_MODE",
                    updated_at=recent,
                ),
            ]
        )
        await session.commit()

    try:
        async with async_session_factory() as session:
            use_case = ComputeUserSignalQualityTelemetryUseCase(
                planning_telemetry_port=create_planning_quality_telemetry_port(session),
                execution_telemetry_port=create_execution_quality_telemetry_port(session),
                evaluation_telemetry_repo=SqlAlchemyEvaluationQualityTelemetryRepository(session),
                learner_memory_port=create_learner_memory_query_port(session),
                clock=lambda: now,
            )

            # 1. User A scoped to roadmap_a1
            report_a1 = await use_case.execute(user_a, roadmap_id=roadmap_a1)
            assert report_a1.total_proposals == 3
            assert report_a1.applied_proposals == 2
            assert report_a1.discarded_proposals == 1
            assert report_a1.apply_rate == pytest.approx(2 / 3)
            assert report_a1.proposal_edit_rate == pytest.approx(2 / 3)
            assert report_a1.avg_proposal_edits == pytest.approx(3 / 3)
            assert report_a1.task_cancel_rate == pytest.approx(1 / 4)
            assert report_a1.task_manual_edit_rate == pytest.approx(1 / 4)
            assert report_a1.task_completion_rate == pytest.approx(2 / 3)
            assert report_a1.session_completion_rate == pytest.approx(1 / 3)
            assert report_a1.session_early_stop_rate == pytest.approx(2 / 3)
            assert report_a1.mean_actual_to_planned_ratio == pytest.approx(0.75)
            assert report_a1.mastery_delta == pytest.approx(35.0)
            assert report_a1.milestones_with_repeat_proofs == 1
            assert report_a1.mean_concept_mastery == pytest.approx(0.75)
            # errors: |0.85 - 0.50| = 0.35, |0.80 - 0.85| = 0.05 -> mean = 0.20
            assert report_a1.mean_calibration_error == pytest.approx(0.20)
            assert report_a1.illusion_of_competence_rate == pytest.approx(0.5)
            assert report_a1.insufficient_data_signals == ()

            # 2. User A across ALL roadmaps vs 7-day window (excludes old roadmap_a2 records)
            report_a_all = await use_case.execute(user_a)
            assert (
                report_a_all.total_proposals == 4
            )  # includes old discarded proposal on roadmap_a2
            assert report_a_all.discarded_proposals == 2
            assert report_a_all.apply_rate == pytest.approx(2 / 4)

            report_a_7d = await use_case.execute(user_a, window_days=7)
            assert report_a_7d.total_proposals == 3
            assert report_a_7d.apply_rate == pytest.approx(2 / 3)

            # 3. IDOR check: User B querying User A's roadmap_a1 MUST leak zero data
            idor_report = await use_case.execute(user_b, roadmap_id=roadmap_a1)
            assert idor_report.total_proposals == 0
            assert idor_report.applied_proposals == 0
            assert idor_report.discarded_proposals == 0
            assert idor_report.apply_rate is None
            assert idor_report.proposal_edit_rate is None
            assert idor_report.task_cancel_rate is None
            assert idor_report.task_manual_edit_rate is None
            assert idor_report.task_completion_rate is None
            assert idor_report.session_completion_rate is None
            assert idor_report.mean_actual_to_planned_ratio is None
            assert idor_report.mastery_delta is None
            assert idor_report.milestones_with_repeat_proofs == 0
            assert idor_report.mean_concept_mastery is None
            assert idor_report.mean_calibration_error is None
            assert idor_report.illusion_of_competence_rate is None
            assert len(idor_report.insufficient_data_signals) == 13

            # 4. User B querying own data sees ONLY User B's rows
            report_b = await use_case.execute(user_b)
            assert report_b.total_proposals == 1
            assert report_b.apply_rate == pytest.approx(1.0)
            assert report_b.mean_concept_mastery == pytest.approx(0.40)
            assert report_b.mastery_delta is None
            assert "mastery_delta" in report_b.insufficient_data_signals
    finally:
        await _cleanup_users(user_a, user_b)

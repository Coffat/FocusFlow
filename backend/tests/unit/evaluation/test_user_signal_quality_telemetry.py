from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from uuid6 import uuid7

from src.account.public_api import (
    ConceptMasterySnapshotDTO,
    LearnerMemoryItemSnapshotDTO,
    LearnerMemoryQueryPort,
)
from src.evaluation.application.dtos.quality_telemetry import (
    EvaluationQualitySignalsDTO,
    ProofAttemptSampleDTO,
)
from src.evaluation.application.ports.quality_telemetry_repository_port import (
    EvaluationQualityTelemetryRepositoryPort,
)
from src.evaluation.application.use_cases.quality_telemetry import (
    AdminTelemetryForbiddenError,
    ComputeAdminAIQualityTelemetryUseCase,
    ComputeUserSignalQualityTelemetryUseCase,
)
from src.execution.public_api import (
    ExecutionQualitySignalsDTO,
    ExecutionQualityTelemetryPort,
)
from src.planning.public_api import (
    PlanningQualityTelemetryPort,
    ProposalQualitySignalsDTO,
    SystemProposalQualitySignalsDTO,
)


class _FakePlanningTelemetryPort(PlanningQualityTelemetryPort):
    def __init__(
        self,
        signals: ProposalQualitySignalsDTO,
        system_signals: SystemProposalQualitySignalsDTO | None = None,
    ) -> None:
        self._signals = signals
        self._system_signals = system_signals or SystemProposalQualitySignalsDTO(
            total_proposals=signals.total_proposals,
            applied_proposals=signals.applied_proposals,
            discarded_proposals=signals.discarded_proposals,
            draft_proposals=signals.draft_proposals,
            edited_proposals=signals.edited_proposals,
            total_user_edits=signals.total_user_edits,
            active_users_count=1 if signals.roadmap_ids else 0,
            total_roadmaps_count=len(signals.roadmap_ids),
            roadmap_ids=signals.roadmap_ids,
        )
        self.calls: list[tuple[UUID, UUID | None, datetime | None]] = []
        self.system_calls: list[tuple[UUID | None, UUID | None, datetime | None]] = []

    async def get_proposal_quality_signals(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ProposalQualitySignalsDTO:
        self.calls.append((user_id, roadmap_id, since))
        return self._signals

    async def get_system_proposal_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> SystemProposalQualitySignalsDTO:
        self.system_calls.append((user_id, roadmap_id, since))
        return self._system_signals


class _FakeExecutionTelemetryPort(ExecutionQualityTelemetryPort):
    def __init__(self, signals: ExecutionQualitySignalsDTO) -> None:
        self._signals = signals
        self.calls: list[tuple[UUID, UUID | None, datetime | None]] = []
        self.system_calls: list[tuple[UUID | None, UUID | None, datetime | None]] = []

    async def get_execution_quality_signals(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ExecutionQualitySignalsDTO:
        self.calls.append((user_id, roadmap_id, since))
        return self._signals

    async def get_system_execution_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ExecutionQualitySignalsDTO:
        self.system_calls.append((user_id, roadmap_id, since))
        return self._signals


class _FakeEvaluationTelemetryRepo(EvaluationQualityTelemetryRepositoryPort):
    def __init__(self, signals: EvaluationQualitySignalsDTO) -> None:
        self._signals = signals
        self.calls: list[tuple[UUID, tuple[UUID, ...], UUID | None, datetime | None]] = []
        self.system_calls: list[
            tuple[UUID | None, UUID | None, tuple[UUID, ...], datetime | None]
        ] = []

    async def get_evaluation_quality_signals(
        self,
        *,
        user_id: UUID,
        roadmap_ids: Sequence[UUID],
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> EvaluationQualitySignalsDTO:
        self.calls.append((user_id, tuple(roadmap_ids), roadmap_id, since))
        return self._signals

    async def get_system_evaluation_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        roadmap_ids: Sequence[UUID] = (),
        since: datetime | None = None,
    ) -> EvaluationQualitySignalsDTO:
        self.system_calls.append((user_id, roadmap_id, tuple(roadmap_ids), since))
        return self._signals


class _FakeLearnerMemoryPort(LearnerMemoryQueryPort):
    def __init__(self, masteries: list[ConceptMasterySnapshotDTO]) -> None:
        self._masteries = masteries
        self.mastery_calls: list[UUID] = []
        self.system_mastery_calls: list[tuple[UUID | None, datetime | None]] = []

    async def list_active_memory_items(
        self,
        user_id: UUID,
        limit: int = 20,
    ) -> list[LearnerMemoryItemSnapshotDTO]:
        del user_id, limit
        return []

    async def list_concept_masteries(
        self,
        user_id: UUID,
        concept_ids: list[str] | None = None,
    ) -> list[ConceptMasterySnapshotDTO]:
        del concept_ids
        self.mastery_calls.append(user_id)
        return list(self._masteries)

    async def list_system_concept_masteries(
        self,
        *,
        user_id: UUID | None = None,
        since: datetime | None = None,
    ) -> list[ConceptMasterySnapshotDTO]:
        self.system_mastery_calls.append((user_id, since))
        if user_id is not None:
            return [m for m in self._masteries if m.user_id == user_id]
        return list(self._masteries)

    async def upsert_memory_and_mastery_feedback(
        self,
        user_id: UUID,
        *,
        memories: list[dict[str, Any]] | None = None,
        masteries: list[dict[str, Any]] | None = None,
    ) -> None:
        del user_id, memories, masteries


@pytest.mark.asyncio
async def test_compute_user_signal_quality_telemetry_full_signals() -> None:
    user_id = uuid7()
    roadmap_id = uuid7()
    m1 = uuid7()
    m2 = uuid7()
    t0 = datetime(2026, 4, 1, 9, 0, tzinfo=UTC)

    planning_port = _FakePlanningTelemetryPort(
        ProposalQualitySignalsDTO(
            total_proposals=5,
            applied_proposals=3,
            discarded_proposals=1,
            draft_proposals=1,
            edited_proposals=2,
            total_user_edits=6,
            roadmap_ids=(roadmap_id,),
        )
    )
    execution_port = _FakeExecutionTelemetryPort(
        ExecutionQualitySignalsDTO(
            total_tasks=10,
            completed_tasks=6,
            cancelled_tasks=2,
            rescheduled_tasks=3,
            total_sessions=6,
            completed_sessions=3,
            partial_sessions=1,
            cancelled_sessions=1,
            mean_actual_to_planned_ratio=0.875,
        )
    )
    evaluation_repo = _FakeEvaluationTelemetryRepo(
        EvaluationQualitySignalsDTO(
            manual_edit_events=5,
            unique_manually_edited_tasks=3,
            proof_attempts=(
                ProofAttemptSampleDTO(
                    milestone_id=m1,
                    score=50,
                    confidence=0.85,  # illusion of competence (conf >= 0.80, score < 60), err = 0.35
                    submitted_at=t0,
                ),
                ProofAttemptSampleDTO(
                    milestone_id=m1,
                    score=80,
                    confidence=0.75,  # err = 0.05
                    submitted_at=t0 + timedelta(days=2),
                ),
                ProofAttemptSampleDTO(
                    milestone_id=m2,
                    score=70,
                    confidence=0.70,  # err = 0.00
                    submitted_at=t0 + timedelta(days=1),
                ),
                ProofAttemptSampleDTO(
                    milestone_id=m2,
                    score=90,
                    confidence=0.90,  # err = 0.00
                    submitted_at=t0 + timedelta(days=3),
                ),
            ),
        )
    )
    learner_memory_port = _FakeLearnerMemoryPort(
        [
            ConceptMasterySnapshotDTO(
                user_id=user_id,
                concept_id="c1",
                mastery_score=0.60,
                status="IN_PROGRESS",
                evidence_count=2,
            ),
            ConceptMasterySnapshotDTO(
                user_id=user_id,
                concept_id="c2",
                mastery_score=0.90,
                status="MASTERED",
                evidence_count=3,
            ),
        ]
    )

    use_case = ComputeUserSignalQualityTelemetryUseCase(
        planning_telemetry_port=planning_port,
        execution_telemetry_port=execution_port,
        evaluation_telemetry_repo=evaluation_repo,
        learner_memory_port=learner_memory_port,
        clock=lambda: t0 + timedelta(days=7),
    )

    report = await use_case.execute(user_id, roadmap_id=roadmap_id, window_days=14)

    assert report.user_id == user_id
    assert report.roadmap_id == roadmap_id
    assert report.window_days == 14

    # Signal 1 — Apply Rate: 3 / (3 + 1) = 0.75
    assert report.apply_rate == pytest.approx(0.75)
    assert report.total_proposals == 5
    assert report.applied_proposals == 3
    assert report.discarded_proposals == 1

    # Signal 2 — Proposal & Task Edit/Cancel Rate
    assert report.proposal_edit_rate == pytest.approx(2 / 5)
    assert report.avg_proposal_edits == pytest.approx(6 / 5)
    assert report.task_cancel_rate == pytest.approx(2 / 10)
    assert report.task_manual_edit_rate == pytest.approx(3 / 10)

    # Signal 3 — Completion & Adherence Rate
    # non-cancelled tasks = 10 - 2 = 8; completed = 6 -> 0.75
    assert report.task_completion_rate == pytest.approx(6 / 8)
    # finished sessions = 3 + 1 + 1 = 5; completed = 3 -> 0.60; early_stop = (1+1)/5 = 0.40
    assert report.session_completion_rate == pytest.approx(3 / 5)
    assert report.session_early_stop_rate == pytest.approx(2 / 5)
    assert report.mean_actual_to_planned_ratio == pytest.approx(0.875)

    # Signal 4 — Mastery & Calibration
    # m1 delta = +30, m2 delta = +20 -> mean = +25.0
    assert report.mastery_delta == pytest.approx(25.0)
    assert report.milestones_with_repeat_proofs == 2
    assert report.mean_concept_mastery == pytest.approx(0.75)
    # errors: 0.35, 0.05, 0.0, 0.0 -> mean = 0.10
    assert report.mean_calibration_error == pytest.approx(0.10)
    # illusion: 1 of 4 -> 0.25
    assert report.illusion_of_competence_rate == pytest.approx(0.25)
    assert report.insufficient_data_signals == ()

    expected_since = (t0 + timedelta(days=7)) - timedelta(days=14)
    assert planning_port.calls == [(user_id, roadmap_id, expected_since)]
    assert execution_port.calls == [(user_id, roadmap_id, expected_since)]
    assert evaluation_repo.calls == [(user_id, (roadmap_id,), roadmap_id, expected_since)]


@pytest.mark.asyncio
async def test_compute_user_signal_quality_telemetry_cold_start_returns_none_and_flags() -> None:
    user_id = uuid7()
    use_case = ComputeUserSignalQualityTelemetryUseCase(
        planning_telemetry_port=_FakePlanningTelemetryPort(ProposalQualitySignalsDTO()),
        execution_telemetry_port=_FakeExecutionTelemetryPort(ExecutionQualitySignalsDTO()),
        evaluation_telemetry_repo=_FakeEvaluationTelemetryRepo(EvaluationQualitySignalsDTO()),
        learner_memory_port=_FakeLearnerMemoryPort([]),
    )

    report = await use_case.execute(user_id)

    assert report.apply_rate is None
    assert report.proposal_edit_rate is None
    assert report.avg_proposal_edits is None
    assert report.task_cancel_rate is None
    assert report.task_manual_edit_rate is None
    assert report.task_completion_rate is None
    assert report.session_completion_rate is None
    assert report.session_early_stop_rate is None
    assert report.mean_actual_to_planned_ratio is None
    assert report.mastery_delta is None
    assert report.milestones_with_repeat_proofs == 0
    assert report.mean_concept_mastery is None
    assert report.mean_calibration_error is None
    assert report.illusion_of_competence_rate is None
    assert set(report.insufficient_data_signals) == {
        "apply_rate",
        "proposal_edit_rate",
        "avg_proposal_edits",
        "task_cancel_rate",
        "task_manual_edit_rate",
        "task_completion_rate",
        "session_completion_rate",
        "session_early_stop_rate",
        "mean_actual_to_planned_ratio",
        "mastery_delta",
        "mean_concept_mastery",
        "mean_calibration_error",
        "illusion_of_competence_rate",
    }


@pytest.mark.asyncio
async def test_mastery_delta_sorting_negative_delta_and_calibration_boundaries() -> None:
    user_id = uuid7()
    roadmap_id = uuid7()
    m_regress = uuid7()
    m_single = uuid7()
    t0 = datetime(2026, 4, 10, 12, 0, tzinfo=UTC)

    # Provide unsorted timestamps to confirm chronological ordering by submitted_at.
    attempts = (
        ProofAttemptSampleDTO(
            milestone_id=m_regress,
            score=55,
            confidence=0.80,  # boundary: conf == 0.80 and score < 60 -> illusion!
            submitted_at=t0 + timedelta(days=5),
        ),
        ProofAttemptSampleDTO(
            milestone_id=m_regress,
            score=75,
            confidence=0.80,  # score >= 60 -> NOT illusion
            submitted_at=t0,
        ),
        ProofAttemptSampleDTO(
            milestone_id=m_regress,
            score=60,
            confidence=0.80,  # boundary: score == 60 -> NOT illusion (strictly < 60)
            submitted_at=t0 + timedelta(days=2),
        ),
        ProofAttemptSampleDTO(
            milestone_id=m_single,
            score=40,
            confidence=0.79,  # boundary: conf < 0.80 -> NOT illusion
            submitted_at=t0 + timedelta(days=1),
        ),
        ProofAttemptSampleDTO(
            milestone_id=m_single,
            score=95,
            confidence=None,  # excluded from calibration/illusion denominator, still counts for repeat delta!
            submitted_at=t0 + timedelta(days=4),
        ),
    )

    use_case = ComputeUserSignalQualityTelemetryUseCase(
        planning_telemetry_port=_FakePlanningTelemetryPort(
            ProposalQualitySignalsDTO(
                total_proposals=2,
                applied_proposals=0,
                discarded_proposals=0,
                draft_proposals=2,
                edited_proposals=0,
                total_user_edits=0,
                roadmap_ids=(roadmap_id,),
            )
        ),
        execution_telemetry_port=_FakeExecutionTelemetryPort(
            ExecutionQualitySignalsDTO(
                total_tasks=2,
                completed_tasks=0,
                cancelled_tasks=2,  # 0 non-cancelled tasks -> task_completion_rate is None
                total_sessions=1,  # 1 IN_PROGRESS session -> 0 finished sessions -> None
            )
        ),
        evaluation_telemetry_repo=_FakeEvaluationTelemetryRepo(
            EvaluationQualitySignalsDTO(
                manual_edit_events=10,
                unique_manually_edited_tasks=5,  # > total_tasks -> clamped to 1.0
                proof_attempts=attempts,
            )
        ),
        learner_memory_port=_FakeLearnerMemoryPort([]),
    )

    report = await use_case.execute(user_id, now=t0)

    # Draft-only fallback: applied / total_proposals = 0.0 (not None)
    assert report.apply_rate == pytest.approx(0.0)
    assert "apply_rate" not in report.insufficient_data_signals

    # Clamped manual edit rate to [0.0, 1.0]
    assert report.task_manual_edit_rate == pytest.approx(1.0)
    assert report.task_cancel_rate == pytest.approx(1.0)
    assert report.task_completion_rate is None
    assert "task_completion_rate" in report.insufficient_data_signals
    assert report.session_completion_rate is None
    assert report.session_early_stop_rate is None

    # m_regress: first=75 (t0), last=55 (t0+5d) -> delta = -20
    # m_single: first=40 (t0+1d), last=95 (t0+4d) -> delta = +55
    # mean delta = (-20 + 55) / 2 = +17.5
    assert report.milestones_with_repeat_proofs == 2
    assert report.mastery_delta == pytest.approx(17.5)

    # Calibrated attempts = 4 (confidence != None):
    # (0.80, 55) -> err=0.25, illusion=True
    # (0.80, 75) -> err=0.05, illusion=False
    # (0.80, 60) -> err=0.20, illusion=False
    # (0.79, 40) -> err=0.39, illusion=False
    assert report.mean_calibration_error == pytest.approx((0.25 + 0.05 + 0.20 + 0.39) / 4)
    assert report.illusion_of_competence_rate == pytest.approx(1 / 4)


@pytest.mark.asyncio
async def test_foreign_roadmap_skips_mastery_and_invalid_window_raises() -> None:
    user_id = uuid7()
    foreign_roadmap_id = uuid7()
    memory_port = _FakeLearnerMemoryPort(
        [
            ConceptMasterySnapshotDTO(
                user_id=user_id,
                concept_id="c1",
                mastery_score=0.95,
                status="MASTERED",
                evidence_count=5,
            )
        ]
    )
    use_case = ComputeUserSignalQualityTelemetryUseCase(
        planning_telemetry_port=_FakePlanningTelemetryPort(ProposalQualitySignalsDTO()),
        execution_telemetry_port=_FakeExecutionTelemetryPort(ExecutionQualitySignalsDTO()),
        evaluation_telemetry_repo=_FakeEvaluationTelemetryRepo(EvaluationQualitySignalsDTO()),
        learner_memory_port=memory_port,
    )

    report = await use_case.execute(user_id, roadmap_id=foreign_roadmap_id)
    assert report.mean_concept_mastery is None
    assert memory_port.mastery_calls == []

    with pytest.raises(ValueError, match="window_days"):
        await use_case.execute(user_id, window_days=0)


@pytest.mark.asyncio
async def test_admin_quality_telemetry_rejects_non_admin_role() -> None:
    use_case = ComputeAdminAIQualityTelemetryUseCase(
        planning_telemetry_port=_FakePlanningTelemetryPort(ProposalQualitySignalsDTO()),
        execution_telemetry_port=_FakeExecutionTelemetryPort(ExecutionQualitySignalsDTO()),
        evaluation_telemetry_repo=_FakeEvaluationTelemetryRepo(EvaluationQualitySignalsDTO()),
        learner_memory_port=_FakeLearnerMemoryPort([]),
    )

    with pytest.raises(AdminTelemetryForbiddenError) as exc_info:
        await use_case.execute(actor_role="LEARNER")
    assert exc_info.value.code == "ADMIN_ROLE_REQUIRED"

    with pytest.raises(AdminTelemetryForbiddenError):
        await use_case.execute(actor_role="")

    with pytest.raises(ValueError, match="window_days"):
        await use_case.execute(actor_role="ADMIN", window_days=0)


@pytest.mark.asyncio
async def test_admin_quality_telemetry_system_wide_and_all_time() -> None:
    user_a = uuid7()
    user_b = uuid7()
    roadmap_a = uuid7()
    roadmap_b = uuid7()
    m1 = uuid7()
    m2 = uuid7()
    now = datetime(2026, 4, 20, 12, 0, tzinfo=UTC)

    planning_port = _FakePlanningTelemetryPort(
        ProposalQualitySignalsDTO(),
        system_signals=SystemProposalQualitySignalsDTO(
            total_proposals=8,
            applied_proposals=6,
            discarded_proposals=2,
            draft_proposals=0,
            edited_proposals=4,
            total_user_edits=10,
            active_users_count=2,
            total_roadmaps_count=2,
            roadmap_ids=(roadmap_a, roadmap_b),
        ),
    )
    execution_port = _FakeExecutionTelemetryPort(
        ExecutionQualitySignalsDTO(
            total_tasks=20,
            completed_tasks=14,
            cancelled_tasks=2,
            rescheduled_tasks=3,
            total_sessions=10,
            completed_sessions=7,
            partial_sessions=2,
            cancelled_sessions=1,
            mean_actual_to_planned_ratio=0.92,
        )
    )
    evaluation_repo = _FakeEvaluationTelemetryRepo(
        EvaluationQualitySignalsDTO(
            manual_edit_events=7,
            unique_manually_edited_tasks=4,
            proof_attempts=(
                ProofAttemptSampleDTO(
                    milestone_id=m1,
                    user_id=user_a,
                    score=45,
                    confidence=0.85,  # illusion, err=0.40
                    submitted_at=now - timedelta(days=5),
                ),
                ProofAttemptSampleDTO(
                    milestone_id=m1,
                    user_id=user_a,
                    score=85,
                    confidence=0.80,  # err=0.05
                    submitted_at=now - timedelta(days=2),
                ),
                ProofAttemptSampleDTO(
                    milestone_id=m2,
                    user_id=user_b,
                    score=70,
                    confidence=0.70,  # err=0.00
                    submitted_at=now - timedelta(days=3),
                ),
            ),
        )
    )
    memory_port = _FakeLearnerMemoryPort(
        [
            ConceptMasterySnapshotDTO(
                user_id=user_a,
                concept_id="c1",
                mastery_score=0.80,
                status="MASTERED",
                evidence_count=3,
            ),
            ConceptMasterySnapshotDTO(
                user_id=user_b,
                concept_id="c2",
                mastery_score=0.60,
                status="DEVELOPING",
                evidence_count=1,
            ),
        ]
    )

    use_case = ComputeAdminAIQualityTelemetryUseCase(
        planning_telemetry_port=planning_port,
        execution_telemetry_port=execution_port,
        evaluation_telemetry_repo=evaluation_repo,
        learner_memory_port=memory_port,
        clock=lambda: now,
    )

    report = await use_case.execute(actor_role="ADMIN", window_days=30)
    assert report.scope == "SYSTEM"
    assert report.user_id is None
    assert report.roadmap_id is None
    assert report.window_days == 30
    assert report.generated_at == now
    assert report.active_users_count == 2
    assert report.total_roadmaps_count == 2
    assert report.apply_rate == pytest.approx(6 / 8)
    assert report.proposal_edit_rate == pytest.approx(4 / 8)
    assert report.avg_proposal_edits == pytest.approx(10 / 8)
    assert report.task_cancel_rate == pytest.approx(2 / 20)
    assert report.task_manual_edit_rate == pytest.approx(4 / 20)
    assert report.task_completion_rate == pytest.approx(14 / 18)
    assert report.session_completion_rate == pytest.approx(7 / 10)
    assert report.session_early_stop_rate == pytest.approx(3 / 10)
    assert report.mean_actual_to_planned_ratio == pytest.approx(0.92)
    assert report.mastery_delta == pytest.approx(40.0)
    assert report.milestones_with_repeat_proofs == 1
    assert report.mean_concept_mastery == pytest.approx(0.70)
    assert report.mean_calibration_error == pytest.approx((0.40 + 0.05 + 0.00) / 3)
    assert report.illusion_of_competence_rate == pytest.approx(1 / 3)
    assert report.proof_attempts_count == 3
    assert report.concept_masteries_count == 2
    assert report.insufficient_data_signals == ()

    expected_since = now - timedelta(days=30)
    assert planning_port.system_calls == [(None, None, expected_since)]
    assert execution_port.system_calls == [(None, None, expected_since)]
    assert evaluation_repo.system_calls == [(None, None, (roadmap_a, roadmap_b), expected_since)]
    assert memory_port.system_mastery_calls == [(None, expected_since)]

    # All-time mode passes since=None and USER scope sets scope="USER"
    report_all_time = await use_case.execute(
        actor_role="admin",
        window_days=None,
        user_id=user_a,
    )
    assert report_all_time.scope == "USER"
    assert report_all_time.user_id == user_a
    assert report_all_time.window_days is None
    assert report_all_time.concept_masteries_count == 1
    assert report_all_time.mean_concept_mastery == pytest.approx(0.80)
    assert planning_port.system_calls[-1] == (user_a, None, None)
    assert memory_port.system_mastery_calls[-1] == (user_a, None)


@pytest.mark.asyncio
async def test_admin_quality_telemetry_cold_start_flags_all_missing_signals() -> None:
    now = datetime(2026, 4, 20, 12, 0, tzinfo=UTC)
    use_case = ComputeAdminAIQualityTelemetryUseCase(
        planning_telemetry_port=_FakePlanningTelemetryPort(ProposalQualitySignalsDTO()),
        execution_telemetry_port=_FakeExecutionTelemetryPort(ExecutionQualitySignalsDTO()),
        evaluation_telemetry_repo=_FakeEvaluationTelemetryRepo(EvaluationQualitySignalsDTO()),
        learner_memory_port=_FakeLearnerMemoryPort([]),
        clock=lambda: now,
    )

    report = await use_case.execute(actor_role="ADMIN", window_days=7)
    assert report.scope == "SYSTEM"
    assert report.active_users_count == 0
    assert report.total_roadmaps_count == 0
    assert report.proof_attempts_count == 0
    assert report.concept_masteries_count == 0
    assert report.apply_rate is None
    assert len(report.insufficient_data_signals) == 13
    assert report.ai_call_summary.total_calls == 0
    assert report.ai_call_summary.cost_completeness_status == "COMPLETE"


@pytest.mark.asyncio
async def test_admin_quality_telemetry_includes_ai_call_summary_for_window_and_all_time() -> None:
    from src.account.public_api import AICallSummarySnapshotDTO

    class _FakeAIUsagePort:
        def __init__(self) -> None:
            self.calls: list[tuple[UUID | None, UUID | None, datetime | None]] = []

        async def get_ai_call_summary(
            self,
            *,
            user_id: UUID | None = None,
            roadmap_id: UUID | None = None,
            since: datetime | None = None,
        ) -> AICallSummarySnapshotDTO:
            self.calls.append((user_id, roadmap_id, since))
            return AICallSummarySnapshotDTO(
                total_calls=12,
                success_calls=10,
                failed_calls=1,
                timeout_calls=1,
                rate_limited_calls=0,
                prompt_tokens=12_000,
                completion_tokens=3_000,
                estimated_cost_usd=0.045,
                unpriced_calls=1,
                incomplete_cost_calls=2,
                cost_completeness_status="INCOMPLETE_LOWER_BOUND",
            )

    now = datetime(2026, 4, 20, 12, 0, tzinfo=UTC)
    ai_usage_port = _FakeAIUsagePort()
    use_case = ComputeAdminAIQualityTelemetryUseCase(
        planning_telemetry_port=_FakePlanningTelemetryPort(ProposalQualitySignalsDTO()),
        execution_telemetry_port=_FakeExecutionTelemetryPort(ExecutionQualitySignalsDTO()),
        evaluation_telemetry_repo=_FakeEvaluationTelemetryRepo(EvaluationQualitySignalsDTO()),
        learner_memory_port=_FakeLearnerMemoryPort([]),
        ai_usage_port=ai_usage_port,
        clock=lambda: now,
    )

    uid = uuid7()
    rid = uuid7()
    report = await use_case.execute(actor_role="ADMIN", window_days=30, user_id=uid, roadmap_id=rid)
    assert report.ai_call_summary.total_calls == 12
    assert report.ai_call_summary.estimated_cost_usd == pytest.approx(0.045)
    assert report.ai_call_summary.cost_completeness_status == "INCOMPLETE_LOWER_BOUND"
    assert ai_usage_port.calls[-1] == (uid, rid, now - timedelta(days=30))

    await use_case.execute(actor_role="ADMIN", window_days=None)
    assert ai_usage_port.calls[-1] == (None, None, None)

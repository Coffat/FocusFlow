"""Prove Mode v2 end-to-end flow at use-case level (UC-20), with in-memory ports."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from src.evaluation.application.dtos.intelligence import SubmitProofRequestDTO
from src.evaluation.application.use_cases.prove_mode import (
    GenerateMilestoneProofUseCase,
    SubmitMilestoneProofUseCase,
)
from src.evaluation.domain.exceptions import ProveAttemptBlockedError
from src.evaluation.domain.models.intelligence import MilestoneProof
from src.evaluation.domain.services.prove_mode_policy import ProvePolicyConfig
from src.execution.application.use_cases.milestone_proof_graded_consumer import (
    HandleMilestoneProofGradedEventUseCase as ExecutionProofConsumer,
)
from src.execution.domain.models.study_session import (
    AlignmentFlag,
    NoteType,
    StudyNote,
    VerificationStatus,
)
from src.execution.public_api import (
    MilestoneEvidenceDTO,
    MilestoneTaskEvidenceDTO,
    TakeawayEvidenceDTO,
)
from src.planning.application.use_cases.milestone_proof_graded_consumer import (
    HandleMilestoneProofGradedEventUseCase as PlanningProofConsumer,
)
from src.planning.application.use_cases.milestone_proof_opened_consumer import (
    HandleMilestoneProofOpenedEventUseCase as PlanningProofOpenedConsumer,
)
from src.planning.domain.models.milestone import Milestone, MilestoneProofStatus
from src.planning.public_api import MilestoneOwnershipDTO
from src.shared_kernel.application.llm_port import LLMGenerationResult

NOW = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
CONFIG = ProvePolicyConfig(retake_cooldown=timedelta(hours=24))
ANSWER = "Event loop chạy coroutine theo lượt; await nhường quyền cho task khác chạy."


class _Repo:
    def __init__(self) -> None:
        self.proofs: dict[UUID, MilestoneProof] = {}

    async def create_proof(self, **kw: Any) -> MilestoneProof:
        p = MilestoneProof(
            milestone_id=kw["milestone_id"],
            user_id=kw["user_id"],
            status="READY",
            questions=kw["questions"],
            attempt_no=kw.get("attempt_no", 1),
            question_meta=list(kw.get("question_meta") or []),
            takeaway_alignment=list(kw.get("takeaway_alignment") or []),
            grounding_snapshot=dict(kw.get("grounding_snapshot") or {}),
            created_at=NOW,
        )
        self.proofs[p.id] = p
        return p

    async def list_milestone_attempts(self, mid: UUID, uid: UUID) -> list[MilestoneProof]:
        return [p for p in self.proofs.values() if p.milestone_id == mid and p.user_id == uid]

    async def get_owned_proof(self, pid: UUID, uid: UUID) -> MilestoneProof | None:
        p = self.proofs.get(pid)
        return p if p is not None and p.user_id == uid else None

    async def save_proof(self, proof: MilestoneProof) -> None:
        self.proofs[proof.id] = proof


class _Ownership:
    def __init__(self, dto: MilestoneOwnershipDTO) -> None:
        self.dto = dto

    async def get_milestone(self, mid: UUID) -> MilestoneOwnershipDTO | None:
        return self.dto if mid == self.dto.milestone_id else None

    async def roadmap_belongs_to(self, rid: UUID, uid: UUID) -> bool:
        return rid == self.dto.roadmap_id and uid == self.dto.user_id


class _Evidence:
    def __init__(self, evidence: MilestoneEvidenceDTO) -> None:
        self.evidence = evidence

    async def get_milestone_evidence(self, **kw: Any) -> MilestoneEvidenceDTO:
        del kw
        return self.evidence


class _UoW:
    commits = 0

    async def commit(self) -> None:
        self.commits += 1

    async def close(self) -> None:
        return None

    async def __aenter__(self) -> _UoW:
        return self

    async def __aexit__(self, *a: Any) -> None:
        return None


class _Outbox:
    def __init__(self) -> None:
        self.events: list[Any] = []
        self.processed: set[tuple[UUID, str]] = set()

    async def add_events(self, events: list[Any]) -> None:
        self.events.extend(events)

    async def is_event_processed(self, event_id: UUID, consumer: str) -> bool:
        return (event_id, consumer) in self.processed

    async def mark_event_processed(self, event_id: UUID, consumer: str) -> None:
        self.processed.add((event_id, consumer))


class _ScriptedLLM:
    def __init__(self, payloads: list[dict[str, Any]]) -> None:
        self.payloads = payloads
        self.prompts: list[str] = []

    async def generate_structured(self, **kw: Any) -> LLMGenerationResult:
        self.prompts.append(str(kw.get("user_prompt", "")))
        return LLMGenerationResult(
            payload=self.payloads.pop(0), prompt_tokens=1, output_tokens=1, model_id="scripted"
        )

    async def stream_structured(self, **kw: Any) -> AsyncIterator[str]:
        del kw
        yield "{}"


def _setup(
    task_status: str = "COMPLETED",
) -> tuple[MilestoneOwnershipDTO, MilestoneEvidenceDTO, UUID]:
    user_id, roadmap_id, milestone_id = uuid4(), uuid4(), uuid4()
    dto = MilestoneOwnershipDTO(
        milestone_id=milestone_id,
        roadmap_id=roadmap_id,
        user_id=user_id,
        title="AsyncIO",
        learning_outcomes=("Giải thích event loop", "Tránh block loop"),
        required_concepts=("event-loop", "blocking-io"),
    )
    note_id = uuid4()
    evidence = MilestoneEvidenceDTO(
        milestone_id=milestone_id,
        tasks=(
            MilestoneTaskEvidenceDTO(
                task_id=uuid4(),
                title="Event loop",
                status=task_status,
                task_kind="LEARNING",
                takeaways=(
                    TakeawayEvidenceDTO(
                        note_id=note_id,
                        content="await giống như tạo thread mới",
                        self_confidence=5,
                        alignment_flag="UNCHECKED",
                        created_at=NOW,
                    ),
                ),
            ),
        ),
    )
    return dto, evidence, note_id


def _questions_payload() -> dict[str, Any]:
    return {
        "questions": [
            {
                "id": "q1",
                "role": "CONCEPTUAL",
                "prompt": "Vì sao await không tạo thread mới?",
                "concept_keys": ["event-loop", "invented-key"],
                "assessment_focus": "coroutine nhường quyền trên một thread",
            },
            {
                "id": "q2",
                "role": "EXAMPLE",
                "prompt": "Ví dụ một lời gọi làm block event loop?",
                "concept_keys": ["blocking-io"],
                "assessment_focus": "time.sleep / IO đồng bộ",
            },
            {
                "id": "q3",
                "role": "APPLICATION",
                "prompt": "Thiết kế tải song song 10 URL.",
                "concept_keys": ["event-loop"],
                "assessment_focus": "gather / TaskGroup",
            },
        ],
        "takeaway_alignment": [
            {"ref": "t1", "flag": "CONTRADICTORY"},
            {"ref": "t9", "flag": "ALIGNED"},
        ],
    }


@pytest.mark.asyncio
async def test_generate_blocked_until_tasks_completed() -> None:
    dto, evidence, _ = _setup(task_status="TODO")
    uc = GenerateMilestoneProofUseCase(
        _Repo(),  # type: ignore[arg-type]
        _Ownership(dto),
        _UoW(),  # type: ignore[arg-type]
        evidence_port=_Evidence(evidence),
        llm_provider=_ScriptedLLM([]),  # type: ignore[arg-type]
        policy_config=CONFIG,
        clock=lambda: NOW,
    )
    with pytest.raises(ProveAttemptBlockedError) as exc:
        await uc.execute(dto.user_id, dto.milestone_id)
    assert exc.value.code == "MILESTONE_TASKS_INCOMPLETE"
    assert exc.value.incomplete_task_titles == ("Event loop",)


@pytest.mark.asyncio
async def test_full_flow_grounded_generation_grading_event_and_cooldown() -> None:
    dto, evidence, note_id = _setup()
    repo, outbox = _Repo(), _Outbox()
    llm = _ScriptedLLM(
        [
            _questions_payload(),
            {
                "question_grades": [
                    {
                        "question_id": "q1",
                        "points": 12,
                        "is_addressed": True,
                        "mistake_category": "CONCEPT_MISCONCEPTION",
                        "evidence": "Nhầm với thread.",
                    },
                    {"question_id": "q2", "points": 25, "is_addressed": True, "evidence": "Đúng."},
                ],
                "corrective_action": "Ôn lại mô hình đơn luồng của event loop.",
            },
        ]
    )
    opened_outbox = _Outbox()
    gen = GenerateMilestoneProofUseCase(
        repo,  # type: ignore[arg-type]
        _Ownership(dto),
        _UoW(),  # type: ignore[arg-type]
        evidence_port=_Evidence(evidence),
        llm_provider=llm,  # type: ignore[arg-type]
        outbox_repo=opened_outbox,  # type: ignore[arg-type]
        policy_config=CONFIG,
        clock=lambda: NOW,
    )
    generated = await gen.execute(dto.user_id, dto.milestone_id)
    assert [e.event_type for e in opened_outbox.events] == ["MilestoneProofOpened"]

    # Takeaway was sent (untrusted, opaque ref) and grounding is server-side only.
    assert '<learner_takeaway ref="t1"' in llm.prompts[0]
    assert all("assessment_focus" not in q for q in generated.questions)
    proof = repo.proofs[generated.proof_id]
    assert proof.question_meta[0]["concept_keys"] == ["event-loop"]  # invented key dropped
    assert proof.takeaway_alignment == [{"note_id": str(note_id), "flag": "CONTRADICTORY"}]

    # Re-generating while the attempt is open resumes it: no new LLM call, same proof.
    again = await gen.execute(dto.user_id, dto.milestone_id)
    assert again.proof_id == generated.proof_id

    sub = SubmitMilestoneProofUseCase(
        repo,  # type: ignore[arg-type]
        _UoW(),  # type: ignore[arg-type]
        ownership=_Ownership(dto),
        llm_provider=llm,  # type: ignore[arg-type]
        outbox_repo=outbox,  # type: ignore[arg-type]
        policy_config=CONFIG,
        clock=lambda: NOW,
    )
    res = await sub.execute(
        dto.user_id,
        dto.milestone_id,
        generated.proof_id,
        SubmitProofRequestDTO(
            answers=[
                {"question_id": "q1", "answer": ANSWER},
                {"question_id": "q2", "answer": ANSWER},
                {"question_id": "q3", "answer": ""},
            ],
            confidence=0.9,
        ),
    )
    # Ground truth reached the grader; skipped q3 scored 0 without being sent.
    assert "<milestone_ground_truth>" in llm.prompts[1]
    assert "Giải thích event loop" in llm.prompts[1]
    assert "question_id=q3" not in llm.prompts[1]
    assert res.score == 37 and res.status == "NEEDS_REVIEW"
    assert res.mistake_summary == ["CONCEPT_MISCONCEPTION"]  # skipped q3 is not a diagnosis
    assert res.next_attempt_allowed_at == NOW + timedelta(hours=24)
    assert res.remediation_available is True

    (event,) = outbox.events
    payload = event.to_payload()
    assert payload["passed"] is False and payload["score"] == 37
    assert payload["takeaway_alignment"] == {str(note_id): "CONTRADICTORY"}

    # Cooldown blocks an immediate retake.
    with pytest.raises(ProveAttemptBlockedError) as exc:
        await gen.execute(dto.user_id, dto.milestone_id)
    assert exc.value.code == "PROVE_COOLDOWN_ACTIVE"


# --- Consumers --------------------------------------------------------------------------


class _NoteRepo:
    def __init__(self, notes: list[StudyNote]) -> None:
        self.notes = {n.id: n for n in notes}
        self.saved: list[StudyNote] = []

    async def list_takeaways_for_milestone(self, uid: UUID, mid: UUID) -> list[StudyNote]:
        del mid
        return [n for n in self.notes.values() if n.user_id == uid]

    async def upsert_study_note(self, note: StudyNote) -> StudyNote:
        self.saved.append(note)
        return note


@pytest.mark.asyncio
async def test_execution_consumer_verifies_takeaways_and_flags_contradictions_idempotently() -> (
    None
):
    user_id = uuid4()
    good = StudyNote(user_id=user_id, note_type=NoteType.TAKEAWAY, content="ok")
    fake = StudyNote(user_id=user_id, note_type=NoteType.TAKEAWAY, content="sai")
    repo, outbox = _NoteRepo([good, fake]), _Outbox()
    uc = ExecutionProofConsumer(
        study_session_repo=repo,  # type: ignore[arg-type]
        outbox_repo=outbox,  # type: ignore[arg-type]
        uow=_UoW(),  # type: ignore[arg-type]
    )
    event_id = uuid4()
    changed = await uc.execute(
        event_id=event_id,
        user_id=user_id,
        milestone_id=uuid4(),
        passed=True,
        takeaway_alignment={str(fake.id): "CONTRADICTORY", str(good.id): "ALIGNED"},
        now=NOW,
    )
    assert changed == 2
    assert good.verification_status is VerificationStatus.VERIFIED
    assert fake.verification_status is VerificationStatus.FLAGGED_SHALLOW
    assert fake.alignment_flag is AlignmentFlag.CONTRADICTORY
    assert (
        await uc.execute(event_id=event_id, user_id=user_id, milestone_id=uuid4(), passed=True) == 0
    )


class _MilestoneRepo:
    def __init__(self, milestone: Milestone) -> None:
        self.milestone = milestone
        self.saved = 0

    async def get_by_id(self, mid: UUID) -> Milestone | None:
        return self.milestone if mid == self.milestone.id else None

    async def save_proof_status(self, milestone: Milestone) -> None:
        del milestone
        self.saved += 1


class _RoadmapRepo:
    def __init__(self, owner: UUID) -> None:
        self.owner = owner

    async def get_by_id_for_user(self, rid: UUID, uid: UUID) -> object | None:
        del rid
        return object() if uid == self.owner else None


@pytest.mark.asyncio
async def test_planning_consumer_records_verdict_and_never_downgrades_proven() -> None:
    owner = uuid4()
    milestone = Milestone(title="AsyncIO")
    repo = _MilestoneRepo(milestone)
    uc = PlanningProofConsumer(
        milestone_repo=repo,  # type: ignore[arg-type]
        roadmap_repo=_RoadmapRepo(owner),  # type: ignore[arg-type]
        outbox_repo=_Outbox(),  # type: ignore[arg-type]
        uow=_UoW(),  # type: ignore[arg-type]
    )
    # Another user's event is ignored (IDOR defense in depth).
    assert not await uc.execute(
        event_id=uuid4(), user_id=uuid4(), milestone_id=milestone.id, passed=True
    )
    assert await uc.execute(
        event_id=uuid4(), user_id=owner, milestone_id=milestone.id, passed=False
    )
    assert milestone.proof_status is MilestoneProofStatus.NEEDS_REVIEW
    assert await uc.execute(event_id=uuid4(), user_id=owner, milestone_id=milestone.id, passed=True)
    assert milestone.proof_status is MilestoneProofStatus.PROVEN
    assert not await uc.execute(
        event_id=uuid4(), user_id=owner, milestone_id=milestone.id, passed=False
    )
    assert milestone.proof_status is MilestoneProofStatus.PROVEN
    assert repo.saved == 2


@pytest.mark.asyncio
async def test_opened_attempt_is_pending_review_until_graded_and_ignores_stale_events() -> None:
    owner = uuid4()
    milestone = Milestone(title="AsyncIO")
    repo = _MilestoneRepo(milestone)
    uc = PlanningProofOpenedConsumer(
        milestone_repo=repo,  # type: ignore[arg-type]
        roadmap_repo=_RoadmapRepo(owner),  # type: ignore[arg-type]
        outbox_repo=_Outbox(),  # type: ignore[arg-type]
        uow=_UoW(),  # type: ignore[arg-type]
    )

    async def opened(user_id: UUID, at: datetime) -> bool:
        return await uc.execute(
            event_id=uuid4(), user_id=user_id, milestone_id=milestone.id, opened_at=at, now=at
        )

    assert not await opened(uuid4(), NOW)
    assert await opened(owner, NOW)
    assert milestone.proof_status is MilestoneProofStatus.PENDING_REVIEW

    graded_at = NOW + timedelta(minutes=5)
    assert milestone.record_proof_result(passed=False, now=graded_at)
    assert not await opened(owner, NOW)  # late delivery of the attempt that was just graded
    assert milestone.proof_status is MilestoneProofStatus.NEEDS_REVIEW

    assert await opened(owner, NOW + timedelta(hours=25))
    assert milestone.record_proof_result(passed=True, now=NOW + timedelta(hours=26))
    assert not await opened(owner, NOW + timedelta(hours=27))
    assert milestone.proof_status is MilestoneProofStatus.PROVEN


@pytest.mark.asyncio
async def test_due_reviews_filtered_to_owned_roadmap_concepts() -> None:
    from src.account.public_api import ConceptMasterySnapshotDTO
    from src.evaluation.application.use_cases.prove_mode import ListDueConceptReviewsUseCase
    from src.planning.public_api import MilestoneExecutionContextDTO

    user_id, roadmap_a, roadmap_b, ms_a, ms_b = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()

    def _snap(key: str) -> ConceptMasterySnapshotDTO:
        return ConceptMasterySnapshotDTO(
            user_id=user_id,
            concept_id=key,
            mastery_score=0.6,
            status="DEVELOPING",
            evidence_count=2,
            mastery_level="DEVELOPING",
            next_review_at=NOW - timedelta(hours=1),
        )

    class _Memory:
        async def list_due_concept_reviews(self, uid: UUID, **kw: Any) -> list[Any]:
            del kw
            return [_snap("event-loop"), _snap("sql-join")] if uid == user_id else []

    class _Bridge:
        async def get_user_roadmaps_context(
            self, uid: UUID, roadmap_id: UUID | None = None
        ) -> list[Any]:
            del uid
            ids = [roadmap_id] if roadmap_id else [roadmap_a, roadmap_b]
            return [SimpleNamespace(roadmap_id=rid) for rid in ids]

        async def get_milestones_context(self, ids: list[UUID]) -> dict[UUID, Any]:
            all_ms = {
                ms_a: MilestoneExecutionContextDTO(
                    milestone_id=ms_a,
                    roadmap_id=roadmap_a,
                    sequence_order=1,
                    title="A",
                    required_concepts=("event-loop",),
                ),
                ms_b: MilestoneExecutionContextDTO(
                    milestone_id=ms_b,
                    roadmap_id=roadmap_b,
                    sequence_order=1,
                    title="B",
                    required_concepts=("sql-join",),
                ),
            }
            return {k: v for k, v in all_ms.items() if v.roadmap_id in ids}

    class _Own:
        async def roadmap_belongs_to(self, rid: UUID, uid: UUID) -> bool:
            return uid == user_id and rid in (roadmap_a, roadmap_b)

    uc = ListDueConceptReviewsUseCase(
        _Memory(),  # type: ignore[arg-type]
        planning_bridge=_Bridge(),  # type: ignore[arg-type]
        ownership=_Own(),  # type: ignore[arg-type]
        clock=lambda: NOW,
    )
    only_a = await uc.execute(user_id, roadmap_id=roadmap_a)
    assert [d.concept_key for d in only_a] == ["event-loop"]
    assert only_a[0].roadmap_id == roadmap_a
    everything = await uc.execute(user_id)
    assert {d.roadmap_id for d in everything} == {roadmap_a, roadmap_b}

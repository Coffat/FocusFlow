"""Prove Mode v2 use cases (SRS UC-20).

Flow: Generate (grounded in milestone ground truth + learner Key Takeaways, Blind-Spot Probing)
→ Submit (per-question grading against ground truth, deterministic verdict) → per-concept Skill
Mastery with spaced repetition → `MilestoneProofGraded` outbox event (planning `proof_status`,
execution takeaway verification) → optional learner-applied remedial REVISION proposal (planning).

The LLM only produces questions and per-question rubric grades. Every decision that matters for the
learner (can they start, what counts as answered, total score, pass/fail, cooldown, which concepts
received evidence) is made by the pure policies in `evaluation.domain.services.prove_mode_policy`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import structlog
from pydantic import BaseModel

from src.account.public_api import LearnerMemoryQueryPort
from src.evaluation.application.dtos.intelligence import (
    ConceptMasteryChangeDTO,
    DueConceptReviewDTO,
    GenerateProofResponseDTO,
    LatestMilestoneProofResponseDTO,
    MilestoneProofResponseDTO,
    ProveGradingLLMOutput,
    ProveQuestionFeedbackDTO,
    ProveQuestionsLLMOutput,
    SubmitProofRequestDTO,
)
from src.evaluation.application.ports.intelligence_repository_port import (
    EvaluationIntelligenceRepositoryPort,
)
from src.evaluation.application.prompts import (
    PROVE_MODE_GRADER_PROMPT,
    PROVE_QUESTION_GENERATOR_PROMPT,
    ProveGradingItem,
    ProveTakeawayInput,
    build_evaluation_prompt_registry,
    build_prove_grader_prompt,
    build_prove_question_prompt,
)
from src.evaluation.application.use_cases._eval_support import (
    AI_RECOVERABLE_ERRORS,
    classify_ai_failure_reason,
    close_read_transaction,
    record_eval_workflow,
)
from src.evaluation.domain.events import (
    MilestoneProofGradedEvent,
    MilestoneProofOpenedEvent,
)
from src.evaluation.domain.exceptions import (
    EvaluationResourceNotFoundError,
    ProofAlreadyGradedError,
    ProveAttemptBlockedError,
    ProveGradingUnavailableError,
)
from src.evaluation.domain.models.intelligence import MilestoneProof
from src.evaluation.domain.services import sanitize_technical_jargon
from src.evaluation.domain.services.prove_mode_policy import (
    DEFAULT_ROLE_BY_QUESTION_ID,
    ProveAttemptPolicy,
    ProvePolicyConfig,
    ProveQuestionRole,
    ProveScoringPolicy,
    ProveTaskState,
    ProveVerdict,
    RawQuestionGrade,
    parse_question_specs,
)
from src.execution.public_api import MilestoneEvidenceDTO, MilestoneEvidenceQueryPort
from src.planning.public_api import (
    MilestoneOwnershipDTO,
    MilestoneOwnershipQueryPort,
    PlanningExecutionBridgePort,
)
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.harness.execution_manager import AIExecutionManager, AIQuotaPort
from src.shared_kernel.application.harness.models import WorkflowStepStatus, WorkflowType
from src.shared_kernel.application.harness.output_language import (
    is_vietnamese_content,
    localized_instruction,
)
from src.shared_kernel.application.harness.prompt_registry import build_prompt_audit_metadata
from src.shared_kernel.application.harness.workflow_port import WorkflowRepositoryPort
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.base import utc_now

logger = structlog.get_logger(__name__)

_MAX_TAKEAWAYS_IN_PROMPT = 12
_VALID_ALIGNMENT_FLAGS = frozenset({"ALIGNED", "SUPERFICIAL", "OFF_TOPIC", "CONTRADICTORY"})

Clock = Callable[[], datetime]


def prove_policy_config_from_settings() -> ProvePolicyConfig:
    settings = get_settings()
    return ProvePolicyConfig(
        pass_threshold=int(settings.prove_pass_threshold),
        retake_cooldown=timedelta(hours=float(settings.prove_retake_cooldown_hours)),
    )


def _public_questions(questions: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Strip server-only grading metadata before anything reaches the client."""
    public: list[dict[str, Any]] = []
    for idx, q in enumerate(questions):
        qid = str(q.get("id") or f"q{idx + 1}")
        item: dict[str, Any] = {"id": qid, "prompt": str(q.get("prompt") or "")}
        role = q.get("role")
        if role:
            item["role"] = str(role)
        public.append(item)
    return public


def _milestone_concepts(milestone: MilestoneOwnershipDTO) -> tuple[str, ...]:
    seen: dict[str, None] = {}
    for raw in (*milestone.required_concepts, *milestone.unverified_concepts):
        key = str(raw or "").strip()
        if key and not key.startswith("milestone:"):
            seen.setdefault(key, None)
    return tuple(seen)


def _default_questions(milestone: MilestoneOwnershipDTO) -> list[dict[str, Any]]:
    """Deterministic fallback still grounded in the milestone's own outcomes."""
    outcomes = [o for o in milestone.learning_outcomes if o.strip()]
    focus = "; ".join(outcomes[:3]) or (milestone.completion_criteria or milestone.title)
    concepts = list(_milestone_concepts(milestone))[:3]
    if is_vietnamese_content(milestone.title, milestone.description or ""):
        conceptual = f"Giải thích ý chính của {milestone.title} bằng lời của bạn."
        example = "Nêu một lỗi thường gặp với nội dung này và cách bạn phát hiện, khắc phục nó."
        application = "Áp dụng kiến thức này để giải quyết một tình huống mới mà bạn tự đặt ra."
    else:
        conceptual = f"Explain the main idea of {milestone.title} in your own words."
        example = "Describe a common mistake with this topic and how you would detect and fix it."
        application = "Apply this knowledge to solve a new situation that you define yourself."
    return [
        {
            "id": "q1",
            "role": ProveQuestionRole.CONCEPTUAL.value,
            "prompt": conceptual,
            "concept_keys": concepts,
            "assessment_focus": focus,
        },
        {
            "id": "q2",
            "role": ProveQuestionRole.EXAMPLE.value,
            "prompt": example,
            "concept_keys": concepts,
            "assessment_focus": focus,
        },
        {
            "id": "q3",
            "role": ProveQuestionRole.APPLICATION.value,
            "prompt": application,
            "concept_keys": concepts,
            "assessment_focus": focus,
        },
    ]


@dataclass(frozen=True, slots=True)
class _TakeawayRefs:
    inputs: tuple[ProveTakeawayInput, ...]
    note_id_by_ref: Mapping[str, UUID]


def _takeaway_refs(evidence: MilestoneEvidenceDTO | None) -> _TakeawayRefs:
    if evidence is None:
        return _TakeawayRefs(inputs=(), note_id_by_ref={})
    inputs: list[ProveTakeawayInput] = []
    note_ids: dict[str, UUID] = {}
    for task in evidence.active_tasks:
        for tk in task.takeaways:
            if len(inputs) >= _MAX_TAKEAWAYS_IN_PROMPT:
                break
            ref = f"t{len(inputs) + 1}"
            inputs.append(
                ProveTakeawayInput(
                    ref=ref,
                    task_title=task.title,
                    content=tk.content,
                    self_confidence=tk.self_confidence,
                )
            )
            note_ids[ref] = tk.note_id
    return _TakeawayRefs(inputs=tuple(inputs), note_id_by_ref=note_ids)


def _parse_generated_questions(
    payload: ProveQuestionsLLMOutput, allowed_concepts: Sequence[str]
) -> list[dict[str, Any]] | None:
    allowed = set(allowed_concepts)
    parsed: list[dict[str, Any]] = []
    for idx, item in enumerate(payload.questions):
        prompt = item.prompt.strip()
        if not prompt:
            return None
        qid = f"q{idx + 1}"
        role = item.role or DEFAULT_ROLE_BY_QUESTION_ID[qid].value
        parsed.append(
            {
                "id": qid,
                "role": role,
                "prompt": prompt,
                "concept_keys": [k for k in dict.fromkeys(item.concept_keys) if k in allowed],
                "assessment_focus": item.assessment_focus.strip(),
            }
        )
    return parsed if len(parsed) == 3 else None


def _to_feedback(verdict_grades: Sequence[Mapping[str, Any]]) -> list[ProveQuestionFeedbackDTO]:
    return [ProveQuestionFeedbackDTO.model_validate(item) for item in verdict_grades]


def _remediation_available(proof: MilestoneProof) -> bool:
    return proof.status == "NEEDS_REVIEW" and proof.score is not None


class GenerateMilestoneProofUseCase:
    def __init__(
        self,
        repository: EvaluationIntelligenceRepositoryPort,
        ownership: MilestoneOwnershipQueryPort,
        uow: AsyncUnitOfWork,
        *,
        evidence_port: MilestoneEvidenceQueryPort | None = None,
        learner_memory_port: LearnerMemoryQueryPort | None = None,
        workflow_repo: WorkflowRepositoryPort | None = None,
        llm_provider: LLMProviderPort | None = None,
        quota_port: AIQuotaPort | None = None,
        outbox_repo: OutboxRepositoryPort | None = None,
        policy_config: ProvePolicyConfig | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._ownership = ownership
        self._uow = uow
        self._evidence_port = evidence_port
        self._learner_memory_port = learner_memory_port
        self._workflow_repo = workflow_repo
        self._llm_provider = llm_provider
        self._quota_port = quota_port
        self._outbox_repo = outbox_repo
        self._attempt_policy = ProveAttemptPolicy(
            policy_config or prove_policy_config_from_settings()
        )
        self._clock = clock

    async def execute(self, user_id: UUID, milestone_id: UUID) -> GenerateProofResponseDTO:
        milestone = await self._ownership.get_milestone(milestone_id)
        if milestone is None or milestone.user_id != user_id:
            await close_read_transaction(self._uow)
            raise EvaluationResourceNotFoundError

        evidence: MilestoneEvidenceDTO | None = None
        if self._evidence_port is not None:
            evidence = await self._evidence_port.get_milestone_evidence(
                user_id=user_id, milestone_id=milestone_id
            )
        list_attempts = getattr(self._repository, "list_milestone_attempts", None)
        attempts: list[MilestoneProof] = (
            list(await list_attempts(milestone_id, user_id)) if callable(list_attempts) else []
        )

        # Without an evidence port (legacy wiring) completion cannot be verified; production wiring
        # always provides one, so the task-completion precondition is enforced there.
        tasks = (
            [ProveTaskState(title=t.title, status=t.status) for t in evidence.tasks]
            if evidence is not None
            else [ProveTaskState(title=milestone.title, status="COMPLETED")]
        )
        decision = self._attempt_policy.decide(tasks=tasks, attempts=attempts, now=self._clock())
        if not decision.allowed:
            await close_read_transaction(self._uow)
            assert decision.block_reason is not None
            raise ProveAttemptBlockedError(
                decision.block_reason.value,
                retry_at=decision.retry_at,
                incomplete_task_titles=decision.incomplete_task_titles,
            )
        if decision.resume_proof is not None:
            await close_read_transaction(self._uow)
            resumed = decision.resume_proof
            return GenerateProofResponseDTO(
                proof_id=resumed.id,
                status=resumed.status,
                questions=_public_questions(resumed.questions),
            )

        refs = _takeaway_refs(evidence)
        concepts = _milestone_concepts(milestone)
        task_titles = (
            tuple(t.title for t in evidence.active_tasks)
            if evidence is not None
            else milestone.task_titles
        )

        # Close read transaction / release DB connection strictly BEFORE the external LLM call.
        await close_read_transaction(self._uow)

        questions = _default_questions(milestone)
        alignment: list[dict[str, Any]] = []
        model_used = "deterministic-rule-v2"
        llm_recorded = False
        fallback_reason_code: str | None = None
        prompt_tpl = build_evaluation_prompt_registry().latest(
            PROVE_QUESTION_GENERATOR_PROMPT.prompt_id
        )
        prompt_audit = build_prompt_audit_metadata(prompt_tpl)

        if self._llm_provider is not None:
            try:
                manager = AIExecutionManager(
                    provider=self._llm_provider,
                    quota=self._quota_port,
                    manage_quota=self._quota_port is not None,
                    max_retries=1,
                    timeout_seconds=float(get_settings().ai_prove_question_timeout_seconds),
                    workflow_repo=self._workflow_repo,
                )
                exec_res = await manager.execute(
                    user_id=user_id,
                    operation_type="PROVE_MODE_GENERATION",
                    system_prompt=localized_instruction(
                        prompt_tpl.system_template, milestone.title, milestone.description or ""
                    ),
                    user_prompt=build_prove_question_prompt(
                        milestone_title=milestone.title,
                        description=milestone.description,
                        learning_outcomes=milestone.learning_outcomes,
                        completion_criteria=milestone.completion_criteria,
                        required_concepts=milestone.required_concepts,
                        unverified_concepts=milestone.unverified_concepts,
                        task_titles=task_titles,
                        takeaways=refs.inputs,
                        previous_questions=decision.previous_questions,
                    ),
                    response_schema=ProveQuestionsLLMOutput,
                    thinking_level=PROVE_QUESTION_GENERATOR_PROMPT.thinking_level,
                    workflow_type=WorkflowType.CONTINUOUS_LEARNING,
                    step_name="PROVE_MODE_GENERATION",
                    context_snapshot={
                        "milestone_id": str(milestone_id),
                        "attempt_no": decision.attempt_no,
                        "takeaway_count": len(refs.inputs),
                    },
                    prompt_template=prompt_tpl,
                )
                payload = (
                    exec_res.value
                    if isinstance(exec_res.value, ProveQuestionsLLMOutput)
                    else ProveQuestionsLLMOutput.model_validate(
                        exec_res.value.model_dump()
                        if isinstance(exec_res.value, BaseModel)
                        else exec_res.value
                    )
                )
                parsed = _parse_generated_questions(payload, concepts)
                if parsed is not None:
                    questions = parsed
                    model_used = str(exec_res.model_id or "llm")
                    llm_recorded = True
                    alignment = [
                        {"note_id": str(refs.note_id_by_ref[a.ref]), "flag": a.flag}
                        for a in payload.takeaway_alignment
                        if a.ref in refs.note_id_by_ref and a.flag in _VALID_ALIGNMENT_FLAGS
                    ]
                else:
                    fallback_reason_code = "PROVE_QUESTION_GEN_INVALID_PAYLOAD"
            except AI_RECOVERABLE_ERRORS as exc:
                fallback_reason_code = classify_ai_failure_reason(exc, "PROVE_QUESTION_GEN")
                logger.warning(
                    "prove_question_generation_fallback",
                    milestone_id=str(milestone_id),
                    reason_code=fallback_reason_code,
                    error_type=type(exc).__name__,
                )
        else:
            fallback_reason_code = "PROVE_QUESTION_GEN_NO_PROVIDER"

        proof = await self._repository.create_proof(
            milestone_id=milestone_id,
            user_id=user_id,
            questions=_public_questions(questions),
            attempt_no=decision.attempt_no,
            question_meta=questions,
            takeaway_alignment=alignment,
            grounding_snapshot={
                "prompt_id": prompt_tpl.prompt_id,
                "prompt_version": prompt_tpl.version,
                "model_used": model_used,
                "fallback_reason_code": fallback_reason_code,
                "learning_outcomes_count": len(milestone.learning_outcomes),
                "concepts": list(concepts),
                "takeaway_note_ids": [str(v) for v in refs.note_id_by_ref.values()],
            },
        )
        if not llm_recorded:
            await record_eval_workflow(
                self._workflow_repo,
                user_id=user_id,
                workflow_type=WorkflowType.CONTINUOUS_LEARNING,
                step_name="PROVE_MODE_GENERATION",
                input_summary={"milestone_id": str(milestone_id), **prompt_audit},
                output_payload={
                    "proof_id": str(proof.id),
                    "question_count": len(questions),
                    "model_used": model_used,
                    "fallback_reason_code": fallback_reason_code,
                    "prompt_tokens": 0,
                    "output_tokens": 0,
                    "completion_tokens": 0,
                    "thinking_tokens": 0,
                },
            )
        if self._outbox_repo is not None:
            await self._outbox_repo.add_events(
                [
                    MilestoneProofOpenedEvent(
                        aggregate_id=proof.id,
                        user_id=user_id,
                        milestone_id=milestone_id,
                        proof_id=proof.id,
                        opened_at=self._clock(),
                    )
                ]
            )
        await self._uow.commit()
        return GenerateProofResponseDTO(
            proof_id=proof.id, status=proof.status, questions=_public_questions(questions)
        )


def _answers_by_question(answers: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    result: dict[str, str] = {}
    for idx, ans in enumerate(answers):
        qid = str(ans.get("question_id") or ans.get("id") or f"q{idx + 1}")
        result[qid] = str(ans.get("answer") or "")
    return result


def _question_feedback_payload(verdict: ProveVerdict) -> list[dict[str, Any]]:
    return [
        {
            "question_id": g.question_id,
            "role": g.role.value,
            "points": g.points,
            "max_points": g.max_points,
            "answered": g.answered,
            "is_addressed": g.is_addressed,
            "mistake_category": g.mistake_category.value if g.mistake_category else None,
            "evidence": g.evidence,
        }
        for g in verdict.question_grades
    ]


class SubmitMilestoneProofUseCase:
    def __init__(
        self,
        repository: EvaluationIntelligenceRepositoryPort,
        uow: AsyncUnitOfWork,
        *,
        ownership: MilestoneOwnershipQueryPort | None = None,
        learner_memory_port: LearnerMemoryQueryPort | None = None,
        workflow_repo: WorkflowRepositoryPort | None = None,
        llm_provider: LLMProviderPort | None = None,
        quota_port: AIQuotaPort | None = None,
        outbox_repo: OutboxRepositoryPort | None = None,
        policy_config: ProvePolicyConfig | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._ownership = ownership
        self._learner_memory_port = learner_memory_port
        self._workflow_repo = workflow_repo
        self._llm_provider = llm_provider
        self._quota_port = quota_port
        self._outbox_repo = outbox_repo
        config = policy_config or prove_policy_config_from_settings()
        self._scoring = ProveScoringPolicy(config)
        self._attempts = ProveAttemptPolicy(config)
        self._clock = clock

    async def _load_milestone(
        self, milestone_id: UUID, user_id: UUID
    ) -> MilestoneOwnershipDTO | None:
        if self._ownership is None:
            return None
        get_for_user = getattr(self._ownership, "get_milestone_for_user", None)
        if callable(get_for_user):
            found: MilestoneOwnershipDTO | None = await get_for_user(milestone_id, user_id)
            return found
        candidate = await self._ownership.get_milestone(milestone_id)
        if candidate is not None and candidate.user_id == user_id:
            return candidate
        return None

    async def _record_grader_failure(
        self,
        *,
        user_id: UUID,
        proof: MilestoneProof,
        milestone_id: UUID,
        reason: str,
        audit: dict[str, Any],
    ) -> None:
        await record_eval_workflow(
            self._workflow_repo,
            user_id=user_id,
            workflow_type=WorkflowType.CONTINUOUS_LEARNING,
            step_name="PROVE_MODE_ASSESSMENT",
            input_summary={"milestone_id": str(milestone_id), "proof_id": str(proof.id), **audit},
            output_payload={
                "status": proof.status,
                "score": None,
                "is_verified": False,
                "calibration_error": None,
                "model_used": "unavailable",
                "fallback_reason_code": reason,
                "prompt_tokens": 0,
                "output_tokens": 0,
                "completion_tokens": 0,
                "thinking_tokens": 0,
            },
            step_status=WorkflowStepStatus.FAILED,
            error_detail=reason,
        )
        await self._uow.commit()

    async def execute(
        self,
        user_id: UUID,
        milestone_id: UUID,
        proof_id: UUID,
        request: SubmitProofRequestDTO,
    ) -> MilestoneProofResponseDTO:
        proof = await self._repository.get_owned_proof(proof_id, user_id)
        if proof is None or proof.milestone_id != milestone_id:
            await close_read_transaction(self._uow)
            raise EvaluationResourceNotFoundError

        # Idempotency / status guard: never overwrite an already-graded proof or double-charge quota.
        if proof.is_graded or proof.status == "PASSED":
            await close_read_transaction(self._uow)
            raise ProofAlreadyGradedError

        answers = _answers_by_question(request.answers)
        if not any(text.strip() for text in answers.values()):
            await close_read_transaction(self._uow)
            raise ValueError("Vui lòng trả lời ít nhất một câu hỏi trước khi nộp bài.")

        milestone = await self._load_milestone(milestone_id, user_id)
        specs = parse_question_specs(proof.question_meta or proof.questions)
        prompts_by_id = {
            str(q.get("id") or f"q{i + 1}"): str(q.get("prompt") or "")
            for i, q in enumerate(proof.questions)
        }
        focus_by_id = {
            str(q.get("id") or f"q{i + 1}"): str(q.get("assessment_focus") or "")
            for i, q in enumerate(proof.question_meta)
        }
        await close_read_transaction(self._uow)

        grader_tpl = build_evaluation_prompt_registry().latest(PROVE_MODE_GRADER_PROMPT.prompt_id)
        grader_audit = build_prompt_audit_metadata(grader_tpl)
        if self._llm_provider is None:
            await self._record_grader_failure(
                user_id=user_id,
                proof=proof,
                milestone_id=milestone_id,
                reason="PROVE_GRADER_UNAVAILABLE",
                audit=grader_audit,
            )
            raise ProveGradingUnavailableError(reason_code="PROVE_GRADER_UNAVAILABLE")

        answered = [s for s in specs if self._scoring.is_answered(answers.get(s.question_id))]
        raw_grades: dict[str, RawQuestionGrade] = {}
        corrective_action: str | None = None
        model_used = "deterministic-unanswered"
        if answered:
            items = [
                ProveGradingItem(
                    question_id=s.question_id,
                    role=s.role.value,
                    question_prompt=prompts_by_id.get(s.question_id, ""),
                    assessment_focus=focus_by_id.get(s.question_id, ""),
                    answer=answers[s.question_id],
                )
                for s in answered
            ]
            try:
                manager = AIExecutionManager(
                    provider=self._llm_provider,
                    quota=self._quota_port,
                    manage_quota=self._quota_port is not None,
                    max_retries=1,
                    timeout_seconds=float(get_settings().ai_prove_grader_timeout_seconds),
                    workflow_repo=self._workflow_repo,
                )
                exec_res = await manager.execute(
                    user_id=user_id,
                    operation_type="PROVE_MODE_ASSESSMENT",
                    system_prompt=localized_instruction(
                        grader_tpl.system_template,
                        milestone.title if milestone else "",
                        (milestone.description if milestone else "") or "",
                    ),
                    user_prompt=build_prove_grader_prompt(
                        items,
                        milestone_title=milestone.title if milestone else "",
                        learning_outcomes=milestone.learning_outcomes if milestone else (),
                        completion_criteria=milestone.completion_criteria if milestone else None,
                        concepts=_milestone_concepts(milestone) if milestone else (),
                    ),
                    response_schema=ProveGradingLLMOutput,
                    thinking_level=PROVE_MODE_GRADER_PROMPT.thinking_level,
                    workflow_type=WorkflowType.CONTINUOUS_LEARNING,
                    step_name="PROVE_MODE_ASSESSMENT",
                    context_snapshot={"milestone_id": str(milestone_id), "proof_id": str(proof.id)},
                    prompt_template=grader_tpl,
                )
                raw_value = exec_res.value
                graded = (
                    raw_value
                    if isinstance(raw_value, ProveGradingLLMOutput)
                    else ProveGradingLLMOutput.model_validate(
                        raw_value.model_dump() if isinstance(raw_value, BaseModel) else raw_value
                    )
                )
            except AI_RECOVERABLE_ERRORS as exc:
                # Never conflate a technical grading failure with a low score: the proof stays
                # READY (ungraded), mastery is untouched and quota was released by the manager.
                reason = classify_ai_failure_reason(exc, "PROVE_GRADER")
                logger.warning(
                    "prove_grader_unavailable",
                    proof_id=str(proof_id),
                    milestone_id=str(milestone_id),
                    reason_code=reason,
                    error_type=type(exc).__name__,
                )
                await self._record_grader_failure(
                    user_id=user_id,
                    proof=proof,
                    milestone_id=milestone_id,
                    reason=reason,
                    audit=grader_audit,
                )
                raise ProveGradingUnavailableError(reason_code=reason) from exc
            raw_grades = {
                g.question_id: RawQuestionGrade(
                    points=g.points,
                    is_addressed=g.is_addressed,
                    mistake_category=None if g.mistake_category == "NONE" else g.mistake_category,
                    evidence=sanitize_technical_jargon(g.evidence),
                )
                for g in graded.question_grades
            }
            cleaned_action = sanitize_technical_jargon((graded.corrective_action or "").strip())
            corrective_action = cleaned_action or None
            model_used = str(exec_res.model_id or "llm")

        vietnamese = milestone is None or is_vietnamese_content(
            milestone.title, milestone.description or ""
        )
        verdict = self._scoring.grade(
            specs=specs,
            answers=answers,
            raw_grades=raw_grades,
            vietnamese=vietnamese,
        )
        now = self._clock()
        feedback = _question_feedback_payload(verdict)

        proof.answers = list(request.answers)
        proof.confidence = float(request.confidence)
        proof.score = verdict.total_score
        proof.status = verdict.status.value
        proof.submitted_at = now
        proof.graded_at = now
        proof.question_scores = feedback
        proof.answer_evidence = [
            {
                "question_id": g.question_id,
                "evidence": g.evidence or ("Không có nhận xét." if vietnamese else "No feedback."),
                "is_addressed": g.is_addressed,
            }
            for g in verdict.question_grades
        ]
        proof.mistake_taxonomy = [
            {"question_id": g.question_id, "category": g.mistake_category.value}
            for g in verdict.question_grades
            if g.mistake_category is not None
        ]
        if verdict.passed:
            proof.corrective_action = None
            proof.next_attempt_allowed_at = None
        else:
            proof.corrective_action = corrective_action or (
                "Ôn lại các ý chưa đạt ở từng câu, tạo buổi ôn tập bù rồi thử lại bài kiểm tra kiến thức."
                if vietnamese
                else "Review the points you missed, schedule a remediation session, then retake the check."
            )
            proof.next_attempt_allowed_at = self._attempts.cooldown_until(now)
        await self._repository.save_proof(proof)

        calibration_error = round(float(request.confidence) - verdict.total_score / 100.0, 4)
        mastery_changes = await self._record_learner_evidence(
            user_id=user_id,
            milestone_id=milestone_id,
            milestone=milestone,
            proof=proof,
            verdict=verdict,
            calibration_error=calibration_error,
            model_used=model_used,
        )

        if self._outbox_repo is not None:
            await self._outbox_repo.add_events(
                [
                    MilestoneProofGradedEvent(
                        aggregate_id=proof.id,
                        user_id=user_id,
                        milestone_id=milestone_id,
                        roadmap_id=milestone.roadmap_id if milestone else None,
                        proof_id=proof.id,
                        passed=verdict.passed,
                        score=verdict.total_score,
                        attempt_no=proof.attempt_no,
                        mistake_categories=tuple(m.value for m in verdict.mistake_categories),
                        takeaway_alignment=tuple(
                            (str(a.get("note_id")), str(a.get("flag")))
                            for a in proof.takeaway_alignment
                            if a.get("note_id") and a.get("flag")
                        ),
                    )
                ]
            )
        await self._uow.commit()

        return MilestoneProofResponseDTO(
            id=proof.id,
            milestone_id=proof.milestone_id,
            status=proof.status,
            score=verdict.total_score,
            confidence=request.confidence,
            corrective_action=proof.corrective_action,
            is_verified=True,
            calibration_error=calibration_error,
            answer_evidence=proof.answer_evidence,
            attempt_no=proof.attempt_no,
            question_feedback=_to_feedback(feedback),
            mistake_summary=[m.value for m in verdict.mistake_categories],
            next_attempt_allowed_at=proof.next_attempt_allowed_at,
            remediation_available=_remediation_available(proof),
            concept_mastery_changes=mastery_changes,
        )

    async def _record_learner_evidence(
        self,
        *,
        user_id: UUID,
        milestone_id: UUID,
        milestone: MilestoneOwnershipDTO | None,
        proof: MilestoneProof,
        verdict: ProveVerdict,
        calibration_error: float,
        model_used: str,
    ) -> list[ConceptMasteryChangeDTO]:
        if self._learner_memory_port is None:
            return []
        threshold = self._scoring.config.pass_threshold / 100.0
        mistakes_by_concept: dict[str, list[str]] = {}
        for g in verdict.question_grades:
            if g.mistake_category is None:
                continue
            for key in g.concept_keys:
                mistakes_by_concept.setdefault(key, []).append(g.mistake_category.value)

        # Only concepts actually tested by a question receive evidence: untested concepts must not
        # inherit a score they were never examined on.
        changes = [
            ConceptMasteryChangeDTO(concept_key=key, evidence_score=score)
            for key, score in verdict.concept_scores.items()
        ]
        masteries: list[dict[str, Any]] = [
            {
                "concept_key": f"milestone:{milestone_id}",
                "mastery_score": round(verdict.total_score / 100.0, 4),
                "last_evidence_type": "PROVE_MODE",
                "passed": verdict.passed,
                "mistake_categories": [m.value for m in verdict.mistake_categories],
            },
            *(
                {
                    "concept_key": change.concept_key,
                    "mastery_score": change.evidence_score,
                    "last_evidence_type": "PROVE_MODE",
                    "passed": change.evidence_score >= threshold,
                    "mistake_categories": mistakes_by_concept.get(change.concept_key, []),
                }
                for change in changes
            ),
        ]
        title = milestone.title.strip() if milestone else ""
        tested = list(verdict.concept_scores)
        confidence_pct = round(float(proof.confidence or 0) * 100)
        label = f"cột mốc '{title}'" if title else "cột mốc học tập"
        status_vi = "đạt" if verdict.passed else "cần ôn tập thêm"
        await self._learner_memory_port.upsert_memory_and_mastery_feedback(
            user_id,
            memories=[
                {
                    "memory_key": f"prove_mode:milestone:{milestone_id}",
                    "category": "KNOWLEDGE",
                    "epistemic_level": "OBSERVED",
                    "confidence": 0.9,
                    "value": {
                        "summary": (
                            f"Kiểm tra kiến thức {label}: {status_vi} "
                            f"(điểm {verdict.total_score}%, tự tin {confidence_pct}%, "
                            f"lần thử {proof.attempt_no})."
                        ),
                        "source_workflow": "PROVE_MODE",
                        "proof_id": str(proof.id),
                        "milestone_id": str(milestone_id),
                        "roadmap_id": str(milestone.roadmap_id) if milestone else None,
                        "score": verdict.total_score,
                        "attempt_no": proof.attempt_no,
                        "confidence": round(float(proof.confidence or 0), 4),
                        "confidence_pct": confidence_pct,
                        "calibration_error": calibration_error,
                        "model_used": model_used,
                        "milestone_title": title,
                        "required_concepts": tested,
                        "mistake_categories": [m.value for m in verdict.mistake_categories],
                        "corrective_action": proof.corrective_action,
                    },
                    "evidence": [{"proof_id": str(proof.id), "score": verdict.total_score}],
                }
            ],
            masteries=masteries,
        )
        return changes


class GetLatestMilestoneProofUseCase:
    def __init__(
        self,
        repository: EvaluationIntelligenceRepositoryPort,
        ownership: MilestoneOwnershipQueryPort,
    ) -> None:
        self._repository = repository
        self._ownership = ownership

    async def execute(
        self, user_id: UUID, milestone_id: UUID
    ) -> LatestMilestoneProofResponseDTO | None:
        milestone = await self._ownership.get_milestone(milestone_id)
        if milestone is None or milestone.user_id != user_id:
            raise EvaluationResourceNotFoundError
        proof = await self._repository.get_latest_milestone_proof(milestone_id, user_id)
        if proof is None:
            return None
        is_verified = proof.is_graded
        calibration_error: float | None = None
        if is_verified and proof.confidence is not None and proof.score is not None:
            calibration_error = round(float(proof.confidence) - (float(proof.score) / 100.0), 4)
        return LatestMilestoneProofResponseDTO(
            id=proof.id,
            milestone_id=proof.milestone_id,
            status=proof.status,
            score=proof.score,
            confidence=proof.confidence,
            corrective_action=proof.corrective_action,
            is_verified=is_verified,
            calibration_error=calibration_error,
            questions=_public_questions(proof.questions),
            answer_evidence=list(proof.answer_evidence),
            created_at=proof.created_at,
            updated_at=proof.graded_at or proof.submitted_at or proof.created_at,
            attempt_no=proof.attempt_no,
            question_feedback=_to_feedback(proof.question_scores),
            mistake_summary=list(
                dict.fromkeys(
                    str(m.get("category")) for m in proof.mistake_taxonomy if m.get("category")
                )
            ),
            next_attempt_allowed_at=proof.next_attempt_allowed_at,
            remediation_available=_remediation_available(proof),
        )


class ListDueConceptReviewsUseCase:
    """Concepts due for spaced review, optionally limited to one owned roadmap's concepts."""

    def __init__(
        self,
        learner_memory_port: LearnerMemoryQueryPort,
        *,
        planning_bridge: PlanningExecutionBridgePort | None = None,
        ownership: MilestoneOwnershipQueryPort | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self._memory = learner_memory_port
        self._bridge = planning_bridge
        self._ownership = ownership
        self._clock = clock

    async def execute(
        self, user_id: UUID, *, roadmap_id: UUID | None = None, limit: int = 20
    ) -> list[DueConceptReviewDTO]:
        due = await self._memory.list_due_concept_reviews(user_id, now=self._clock(), limit=100)
        roadmap_by_key: dict[str, UUID] = {}
        if roadmap_id is not None and self._ownership is not None:
            if not await self._ownership.roadmap_belongs_to(roadmap_id, user_id):
                raise EvaluationResourceNotFoundError
        if self._bridge is not None:
            contexts = await self._bridge.get_user_roadmaps_context(user_id, roadmap_id=roadmap_id)
            roadmap_ids = [c.roadmap_id for c in contexts]
            if roadmap_ids:
                for ms in (await self._bridge.get_milestones_context(roadmap_ids)).values():
                    for key in ms.concept_keys:
                        roadmap_by_key.setdefault(key, ms.roadmap_id)
        items = [
            DueConceptReviewDTO(
                concept_key=m.concept_id,
                concept_name=m.concept_name,
                mastery_level=m.mastery_level,
                mastery_score=m.mastery_score,
                next_review_at=m.next_review_at,
                review_interval_days=m.review_interval_days,
                mistake_pattern_summary=dict(m.mistake_pattern_summary),
                roadmap_id=roadmap_by_key.get(m.concept_id),
            )
            for m in due
            if roadmap_id is None or roadmap_by_key.get(m.concept_id) == roadmap_id
        ]
        return items[: max(1, min(int(limit), 100))]


__all__ = [
    "ListDueConceptReviewsUseCase",
    "GenerateMilestoneProofUseCase",
    "GetLatestMilestoneProofUseCase",
    "SubmitMilestoneProofUseCase",
    "prove_policy_config_from_settings",
]

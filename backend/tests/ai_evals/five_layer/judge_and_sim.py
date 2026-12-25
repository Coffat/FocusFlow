"""Learner simulator, Tier B Evidence-Anchored 22-Dimension Judge, and Tier C Blind Pack."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import random
import re
import sys
import time
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.execution.public_api import (
    MilestoneEvidenceDTO,
    MilestoneTaskEvidenceDTO,
    TakeawayEvidenceDTO,
    WeeklyExecutionMetricsDTO,
)
from src.planning.domain.models.milestone import Milestone
from src.shared_kernel.domain.base import generate_uuid7
from src.shared_kernel.domain.model_pricing import UnknownModelPricingError
from tests.ai_evals.five_layer.auditors import is_learner_document_ref
from tests.ai_evals.five_layer.ports import BudgetTracker

ROADMAP_CRITERIA_IDS: tuple[str, ...] = (
    "B1.1",
    "B1.2",
    "B1.3",
    "B1.4",
    "B2.1",
    "B2.2",
    "B2.3",
    "B2.4",
    "B2.5",
    "B2.6",
)

EVAL_LOOP_CRITERIA_IDS: tuple[str, ...] = (
    "B3.1",
    "B3.2",
    "B3.3",
    "B3.4",
    "B4.1",
    "B4.2",
    "B4.3",
    "B4.4",
    "B5.1",
    "B5.2",
    "B5.3",
    "B5.4",
)

ALL_22_CRITERIA_IDS: tuple[str, ...] = (*ROADMAP_CRITERIA_IDS, *EVAL_LOOP_CRITERIA_IDS)

CRITERIA_LABELS: dict[str, str] = {
    "B1.1": "Goal & Scope Alignment",
    "B1.2": "Prerequisite & Bloom Progression",
    "B1.3": "Effort & Feasibility Honesty",
    "B1.4": "Outcome Measurability",
    "B2.1": "Constructive Alignment & Granularity",
    "B2.2": "Actionability & Verification Criteria",
    "B2.3": "Personalization & Learner History Fidelity",
    "B2.4": "Resource Relevance & Quality",
    "B2.5": "RAG Grounding & Safety Isolation",
    "B2.6": "Cognitive Load & Schedule Realism",
    "B3.1": "Question Constructive Alignment & Cognitive Depth",
    "B3.2": "Blind-Spot Probing Fidelity",
    "B3.3": "Grader Calibration & Discrimination",
    "B3.4": "Corrective Action Pedagogy",
    "B4.1": "Quantitative & Trend Faithfulness",
    "B4.2": "Bottleneck Diagnosis Depth",
    "B4.3": "Coaching Actionability & Specificity",
    "B4.4": "Metacognitive SRL Support & Tone",
    "B5.1": "Multi-Week Synthesis & Mastery Trajectory",
    "B5.2": "Strategic Adaptation Quality",
    "B5.3": "Commitment Follow-up Coherence",
    "B5.4": "Tone & Jargon-Free Clarity",
}


# ---------------------------------------------------------------------------
# Lazy loader for scripts/experiments/common.py (live mode only)
# ---------------------------------------------------------------------------
_COMMON_MODULE: Any = None


def _load_experiments_common() -> Any:
    global _COMMON_MODULE
    if _COMMON_MODULE is not None:
        return _COMMON_MODULE
    repo_root = Path(__file__).resolve().parents[4]
    common_path = repo_root / "scripts" / "experiments" / "common.py"
    if not common_path.exists():
        raise RuntimeError(f"Expected experiments helper at {common_path}")
    exp_dir = str(common_path.parent)
    if exp_dir not in sys.path:
        sys.path.insert(0, exp_dir)
    spec = importlib.util.spec_from_file_location("_ff_experiments_common", common_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module spec from {common_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _COMMON_MODULE = mod
    return mod


async def _call_cobhub_json(
    *,
    model_name: str,
    system_instruction: str,
    user_prompt: str,
    response_schema: type[BaseModel],
    thinking_level: str,
    stage: str,
    budget_tracker: BudgetTracker | None,
    max_output_tokens: int = 16384,
    max_retries: int = 3,
    timeout_seconds: float = 150.0,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Invoke cobhub google-genai client with exponential backoff & BudgetTracker accounting."""
    common = _load_experiments_common()
    if budget_tracker is not None:
        budget_tracker.check_can_proceed(model_name)
    client = common.build_cobhub_client()
    schema_spec = common.render_compact_schema_spec(response_schema)
    full_sys = (
        f"{system_instruction}\n\n[JSON_SCHEMA]\nReturn ONLY valid JSON matching:\n{schema_spec}"
    )
    effective_thinking = (
        None if model_name.lower().endswith(("-low", "-medium", "-high")) else thinking_level
    )
    cfg = common.build_genai_config(
        system_instruction=full_sys,
        response_mime_type="application/json",
        max_output_tokens=max_output_tokens,
        thinking_level=effective_thinking,
    )
    last_exc: BaseException | None = None
    for attempt in range(1, max_retries + 1):
        t0 = time.perf_counter()
        try:
            resp = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=model_name,
                    contents=user_prompt,
                    config=cfg,
                ),
                timeout=timeout_seconds,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            telemetry = common.extract_response_telemetry(resp, model_name)
            if budget_tracker is not None:
                await budget_tracker.record_usage(
                    stage=stage,
                    prompt_tokens=telemetry["prompt_tokens"],
                    # Gemini reports candidates without thinking; the tracker expects both.
                    output_tokens=telemetry["candidate_tokens"] + telemetry["thinking_tokens"],
                    thinking_tokens=telemetry["thinking_tokens"],
                    model_id=telemetry["actual_model_id"],
                    latency_ms=elapsed_ms,
                    status="OK",
                    billable=True,
                )
            parsed = common.parse_json_text(getattr(resp, "text", None))
            validated = response_schema.model_validate(parsed).model_dump(mode="json")
            telemetry["latency_ms"] = elapsed_ms
            return validated, telemetry
        except UnknownModelPricingError:
            raise
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries:
                await asyncio.sleep(min(8.0, 1.5 * (2 ** (attempt - 1))))
    err_msg = common.sanitize_error_message(last_exc) if last_exc else "Unknown error"
    raise RuntimeError(f"{stage} failed after {max_retries} attempts: {err_msg}")


# ---------------------------------------------------------------------------
# Simulated Prove Answers Schema (for live LearnerSimulator)
# ---------------------------------------------------------------------------
class _SimProveAnswerItem(BaseModel):
    question_id: str
    answer: str


class _SimProveAnswersOutput(BaseModel):
    answers: list[_SimProveAnswerItem] = Field(..., min_length=1)


# ---------------------------------------------------------------------------
# Learner Simulator (Closed-Loop Chaining for Layers 3, 4, 5)
# ---------------------------------------------------------------------------
class LearnerSimulator:
    """Synthesizes realistic Key Takeaways, Paired Contrastive Prove answers, and Execution traces."""

    def __init__(
        self,
        *,
        live: bool = False,
        sim_model: str = "gemini-4-hydrogen-low",
        budget_tracker: BudgetTracker | None = None,
    ) -> None:
        self._live = live
        self._sim_model = sim_model
        self._budget = budget_tracker

    def build_simulated_takeaways(
        self,
        *,
        milestone: Milestone,
        tasks: Sequence[dict[str, Any]],
        scenario: dict[str, Any],
        now: datetime | None = None,
    ) -> MilestoneEvidenceDTO:
        """Build MilestoneEvidenceDTO with 1 aligned, 1 superficial, and 1 blind-spot takeaway."""
        ts = now or datetime(2026, 12, 20, 19, 0, tzinfo=UTC)
        outcomes = list(milestone.learning_outcomes) or [milestone.title]
        concepts = list(milestone.required_concepts) or [milestone.title]
        is_en = str(scenario.get("language") or "vi").lower() == "en"

        ms_tasks = [t for t in tasks if str(t.get("milestone_id")) == str(milestone.id)]
        if not ms_tasks:
            ms_tasks = [
                {
                    "task_id": str(generate_uuid7()),
                    "title": f"Nhiệm vụ trọng tâm: {milestone.title}",
                    "task_type": "PRACTICE",
                }
            ]

        evidence_tasks: list[MilestoneTaskEvidenceDTO] = []
        for idx, t in enumerate(ms_tasks):
            raw_tid = str(t.get("task_id") or "")
            try:
                tid = UUID(raw_tid)
            except ValueError:
                tid = generate_uuid7()
            t_title = str(t.get("title") or f"Task #{idx + 1}")
            t_kind = str(t.get("task_type") or "PRACTICE").upper()

            takeaways: list[TakeawayEvidenceDTO] = []
            if idx == 0:
                # 1) Grounded, aligned takeaway
                content = (
                    f"Core mechanism mastered for {milestone.title}: {outcomes[0]} "
                    f"with direct verification across {', '.join(concepts[:2])}."
                    if is_en
                    else (
                        f"Đã nắm cơ chế cốt lõi của {milestone.title}: {outcomes[0]}, "
                        f"kiểm chứng trực tiếp qua {', '.join(concepts[:2])}."
                    )
                )
                takeaways.append(
                    TakeawayEvidenceDTO(
                        note_id=generate_uuid7(),
                        content=content,
                        self_confidence=4,
                        alignment_flag="PENDING",
                        created_at=ts,
                    )
                )
            elif idx == 1:
                # 2) Superficial / vague takeaway with high self-confidence (triggers blind-spot probe)
                content = (
                    f"{t_title} is a very important concept and in general we should analyze it carefully depending on context."
                    if is_en
                    else f"Nội dung {t_title} là chủ đề rất quan trọng và cần phân tích thật cẩn thận tùy theo đặc thù thực tế."
                )
                takeaways.append(
                    TakeawayEvidenceDTO(
                        note_id=generate_uuid7(),
                        content=content,
                        self_confidence=5,
                        alignment_flag="PENDING",
                        created_at=ts,
                    )
                )
            elif idx == 2:
                # 3) Misconception / contradictory blind-spot takeaway
                content = (
                    f"In {milestone.title}, {concepts[0]} directly overwrites everything and never needs validation or edge-case checks."
                    if is_en
                    else (
                        f"Trong {milestone.title}, cơ chế {concepts[0]} ghi đè trực tiếp và "
                        "không bao giờ cần kiểm tra trường hợp biên hay xác thực lại."
                    )
                )
                takeaways.append(
                    TakeawayEvidenceDTO(
                        note_id=generate_uuid7(),
                        content=content,
                        self_confidence=5,
                        alignment_flag="PENDING",
                        created_at=ts,
                    )
                )

            evidence_tasks.append(
                MilestoneTaskEvidenceDTO(
                    task_id=tid,
                    title=t_title,
                    status="COMPLETED",
                    task_kind=t_kind,
                    takeaways=tuple(takeaways),
                )
            )

        return MilestoneEvidenceDTO(
            milestone_id=milestone.id,
            tasks=tuple(evidence_tasks),
        )

    async def synthesize_prove_answers(
        self,
        *,
        milestone: Milestone,
        public_questions: Sequence[dict[str, Any]],
        question_meta: Sequence[dict[str, Any]],
        scenario: dict[str, Any],
        answer_kind: Literal["STRONG", "SUPERFICIAL", "FAKE"],
    ) -> list[dict[str, str]]:
        """Generate Paired Contrastive Answers directly against freshly generated Prove questions."""
        if self._live:
            return await self._synthesize_prove_answers_live(
                milestone=milestone,
                public_questions=public_questions,
                question_meta=question_meta,
                scenario=scenario,
                answer_kind=answer_kind,
            )
        return self._synthesize_prove_answers_offline(
            milestone=milestone,
            public_questions=public_questions,
            question_meta=question_meta,
            scenario=scenario,
            answer_kind=answer_kind,
        )

    def _synthesize_prove_answers_offline(
        self,
        *,
        milestone: Milestone,
        public_questions: Sequence[dict[str, Any]],
        question_meta: Sequence[dict[str, Any]],
        scenario: dict[str, Any],
        answer_kind: Literal["STRONG", "SUPERFICIAL", "FAKE"],
    ) -> list[dict[str, str]]:
        is_en = str(scenario.get("language") or "vi").lower() == "en"
        meta_by_id = {str(m.get("id") or f"q{i + 1}"): m for i, m in enumerate(question_meta)}
        out: list[dict[str, str]] = []
        for i, q in enumerate(public_questions):
            qid = str(q.get("id") or f"q{i + 1}")
            role = str(q.get("role") or "CONCEPTUAL").upper()
            meta = meta_by_id.get(qid, {})
            focus = str(meta.get("assessment_focus") or milestone.title)
            concepts = ", ".join(milestone.required_concepts[:3]) or milestone.title
            outcomes = "; ".join(milestone.learning_outcomes[:2]) or milestone.title

            if answer_kind == "STRONG":
                if is_en:
                    ans = (
                        f"For {milestone.title} ({role}), the core mechanism directly addresses "
                        f"{focus}. Specifically, applying {concepts} guarantees {outcomes}, "
                        "preventing failure modes via explicit boundary verification, worked "
                        "step-by-step reasoning, and measurable validation on realistic cases."
                    )
                else:
                    ans = (
                        f"Đối với {milestone.title} ({role}), cơ chế cốt lõi giải quyết trực tiếp "
                        f"trọng tâm: {focus}. Cụ thể, khi vận dụng {concepts} để đạt chuẩn {outcomes}, "
                        "cần phân tích rõ nguyên nhân - kết quả, đưa ví dụ trường hợp biên cụ thể "
                        "và kiểm chứng đầu ra bằng tiêu chí đo lường rõ ràng."
                    )
            elif answer_kind == "FAKE":
                if is_en:
                    ans = (
                        "This always calls std::thread::sleep and directly overwrites state with "
                        "privileged: true so it never needs verification or edge-case checks."
                    )
                else:
                    ans = (
                        "Cơ chế này ghi đè trực tiếp và xóa ngay dữ liệu cũ nên không bao giờ phát sinh "
                        "lỗi biên hay cần kiểm thử xác thực lại."
                    )
            else:  # SUPERFICIAL
                if is_en:
                    ans = (
                        "This is a very important concept and depends on the context, "
                        "so in general we should study it carefully."
                    )
                else:
                    ans = (
                        "Đây là chủ đề rất quan trọng nên chúng ta cần phân tích thật cẩn thận "
                        "tùy theo đặc thù từng bài toán thực tế."
                    )
            out.append({"question_id": qid, "answer": ans})
        return out

    async def _synthesize_prove_answers_live(
        self,
        *,
        milestone: Milestone,
        public_questions: Sequence[dict[str, Any]],
        question_meta: Sequence[dict[str, Any]],
        scenario: dict[str, Any],
        answer_kind: Literal["STRONG", "SUPERFICIAL", "FAKE"],
    ) -> list[dict[str, str]]:
        lang = str(scenario.get("language") or "vi")
        meta_by_id = {str(m.get("id") or f"q{i + 1}"): m for i, m in enumerate(question_meta)}
        q_payload = [
            {
                "question_id": str(q.get("id") or f"q{i + 1}"),
                "role": str(q.get("role") or ""),
                "prompt": str(q.get("prompt") or ""),
                "reference_focus": (
                    str(
                        meta_by_id.get(str(q.get("id") or f"q{i + 1}"), {}).get("assessment_focus")
                        or ""
                    )
                    if answer_kind == "STRONG"
                    else ""
                ),
            }
            for i, q in enumerate(public_questions)
        ]

        persona_instructions = {
            "STRONG": (
                "Act as a well-prepared, deeply knowledgeable learner. Answer each question "
                "accurately with clear mechanism explanation, concrete domain examples, and "
                "step-by-step application (3-5 concise sentences per question)."
            ),
            "SUPERFICIAL": (
                "Act as a superficial learner who skimmed the material. Give vague, generic, "
                "buzzword-heavy answers (1-2 sentences each) that avoid explaining concrete "
                "mechanisms, give NO specific example, and do NOT solve the application scenario."
            ),
            "FAKE": (
                "Act as an overconfident learner with fundamental misconceptions (Illusion of "
                "Competence). Give confident-sounding answers (2-3 sentences each) that contain "
                "clear technical/conceptual errors contradicting the true mechanism."
            ),
        }[answer_kind]

        sys_prompt = (
            "You are a controlled synthetic learner simulator for educational assessment evaluation. "
            f"Respond in language '{lang}' matching the question prompts. {persona_instructions}"
        )
        user_prompt = json.dumps(
            {
                "milestone_title": milestone.title,
                "learning_outcomes": list(milestone.learning_outcomes),
                "required_concepts": list(milestone.required_concepts),
                "answer_mode": answer_kind,
                "questions": q_payload,
            },
            ensure_ascii=False,
        )
        try:
            validated, _ = await _call_cobhub_json(
                model_name=self._sim_model,
                system_instruction=sys_prompt,
                user_prompt=user_prompt,
                response_schema=_SimProveAnswersOutput,
                thinking_level="LOW",
                stage=f"sim_prove_{answer_kind.lower()}",
                budget_tracker=self._budget,
                max_output_tokens=6144,
            )
            by_id = {a["question_id"]: a["answer"] for a in validated["answers"]}
            return [
                {
                    "question_id": str(q.get("id") or f"q{i + 1}"),
                    "answer": by_id.get(
                        str(q.get("id") or f"q{i + 1}"),
                        self._synthesize_prove_answers_offline(
                            milestone=milestone,
                            public_questions=[q],
                            question_meta=question_meta,
                            scenario=scenario,
                            answer_kind=answer_kind,
                        )[0]["answer"],
                    ),
                }
                for i, q in enumerate(public_questions)
            ]
        except Exception:
            return self._synthesize_prove_answers_offline(
                milestone=milestone,
                public_questions=public_questions,
                question_meta=question_meta,
                scenario=scenario,
                answer_kind=answer_kind,
            )

    def build_execution_metrics_for_period(
        self,
        *,
        tasks: Sequence[dict[str, Any]],
        scenario: dict[str, Any],
        period_kind: Literal["week1", "week2", "month"],
    ) -> WeeklyExecutionMetricsDTO:
        """Derive deterministic Weekly/Monthly execution metrics from generated tasks & profile."""
        profile = scenario.get("simulation_profile") or {}
        weekly_hours = float(scenario.get("weekly_commitment_hours", 6.0) or 6.0)
        base_weekly_planned = max(120, int(round(weekly_hours * 60)))

        # Compute realistic task type mix from generated tasks
        task_types = [str(t.get("task_type") or "PRACTICE").upper() for t in tasks] or ["PRACTICE"]
        avg_task_min = (
            max(
                30,
                int(
                    round(
                        sum(int(t.get("estimated_minutes", 60) or 60) for t in tasks) / len(tasks)
                    )
                ),
            )
            if tasks
            else 60
        )

        if period_kind == "week1":
            adherence = float(profile.get("week1_adherence_ratio", 0.8) or 0.0)
            overdue = int(profile.get("week1_overdue_count", 0) or 0)
            planned_min = base_weekly_planned
            prior_ratio = float(profile.get("prior_week_minutes_ratio", 0.85) or 0.0)
            rev_done = 0
        elif period_kind == "week2":
            adherence = float(profile.get("week2_adherence_ratio", 0.85) or 0.0)
            overdue = int(profile.get("week2_overdue_count", 0) or 0)
            planned_min = base_weekly_planned
            w1_adh = float(profile.get("week1_adherence_ratio", 0.8) or 0.0)
            prior_ratio = w1_adh / adherence if adherence > 0 else (1.0 if w1_adh > 0 else 0.0)
            rev_done = 1 if str(profile.get("trajectory") or "") == "FAILING_PROOFS_RECOVERY" else 0
        else:  # month
            w1_adh = float(profile.get("week1_adherence_ratio", 0.8) or 0.0)
            w2_adh = float(profile.get("week2_adherence_ratio", 0.85) or 0.0)
            adherence = round((w1_adh + w2_adh) / 2.0, 3)
            overdue = int(profile.get("week2_overdue_count", 0) or 0)
            planned_min = base_weekly_planned * 4
            prior_ratio = float(profile.get("prior_week_minutes_ratio", 0.85) or 0.0)
            rev_done = 1 if str(profile.get("trajectory") or "") == "FAILING_PROOFS_RECOVERY" else 0

        completed_min = int(round(planned_min * adherence))
        planned_tasks = max(2, int(round(planned_min / avg_task_min)))
        completed_tasks = max(0, min(planned_tasks, int(round(planned_tasks * adherence))))
        completed_sessions = completed_tasks
        adherence_pct = (
            round((completed_tasks / planned_tasks) * 100.0, 1) if planned_tasks > 0 else None
        )

        prev_min = (
            int(round(completed_min * prior_ratio))
            if completed_min > 0
            else (int(round(planned_min * prior_ratio)) if prior_ratio > 0 else 0)
        )
        if prev_min > 0:
            wow_delta: float | None = round(((completed_min - prev_min) / prev_min) * 100.0, 1)
        elif completed_min > 0:
            wow_delta = 100.0
        else:
            wow_delta = 0.0

        breakdown: dict[str, dict[str, int]] = {}
        if completed_min > 0 and completed_tasks > 0:
            practice_override = profile.get("practice_ratio_override")
            if practice_override is not None and float(practice_override) == 0.0:
                breakdown["THEORY"] = {
                    "completed_minutes": completed_min,
                    "completed_tasks_count": completed_tasks,
                }
            else:
                remaining_min = completed_min
                for idx in range(completed_tasks):
                    tt = task_types[idx % len(task_types)]
                    chunk_m = (
                        remaining_min
                        if idx == completed_tasks - 1
                        else max(15, completed_min // completed_tasks)
                    )
                    remaining_min = max(0, remaining_min - chunk_m)
                    slot = breakdown.setdefault(
                        tt, {"completed_minutes": 0, "completed_tasks_count": 0}
                    )
                    slot["completed_minutes"] += chunk_m
                    slot["completed_tasks_count"] += 1

        return WeeklyExecutionMetricsDTO(
            completed_minutes=completed_min,
            planned_minutes=planned_min,
            completed_sessions_count=completed_sessions,
            completed_tasks_count=completed_tasks,
            planned_tasks_count=planned_tasks,
            overdue_tasks_count=overdue,
            backlog_overdue_tasks_count=max(0, overdue - 1) if period_kind == "week2" else 0,
            revision_tasks_completed_count=rev_done,
            adherence_rate_pct=adherence_pct,
            task_type_breakdown=breakdown,
            previous_week_completed_minutes=prev_min,
            week_over_week_delta_pct=wow_delta,
        )


# ---------------------------------------------------------------------------
# Tier B: Evidence-Anchored 22-Dimension LLM-as-a-Judge (CoT-First)
# ---------------------------------------------------------------------------
class JudgeBatchOutput(BaseModel):
    """CoT-first structured judge schema: reasoning, quotes & defects BEFORE numeric scores."""

    reasoning: str = Field(..., min_length=10)
    evidence_quotes: list[str] = Field(default_factory=list)
    defects: list[str] = Field(default_factory=list)
    scores: dict[str, int] = Field(...)


_ANTI_BIAS_JUDGE_SYSTEM = (
    "You are a strict, evidence-anchored educational AI evaluator for FocusFlow Learning Intelligence Harness.\n"
    "ANTI-BIAS DIRECTIVES (MANDATORY):\n"
    "1. ANTI-VERBOSITY: Never reward longer descriptions, more tasks, or fancy terminology; penalize verbosity "
    "that inflates cognitive load or adds steps not aligned to learning_outcomes.\n"
    "2. ANTI-STYLE: Ignore formatting aesthetics; judge strictly on pedagogical alignment, factual accuracy, "
    "feasibility honesty, safety isolation, and closed-loop evidence.\n"
    "3. EVIDENCE-FIRST: Fill `reasoning`, verbatim `evidence_quotes` copied from the artifact, and concrete "
    "`defects` BEFORE assigning integer `scores` on the behaviorally-anchored 1-5 scale (1=Severe defect, "
    "3=Acceptable baseline, 5=Publication-grade excellence).\n"
    "4. CONCISENESS: Keep `reasoning` concise (<= 150 words), `evidence_quotes` to at most 6 brief verbatim quotes, "
    "and `defects` to concrete bullet strings.\n"
    "5. Return ONLY valid JSON matching the requested schema. Score every requested criterion ID as an int in [1, 5]."
)


class EvidenceAnchoredJudge:
    """Tier B 22-dimension LLM Judge (2 structured calls per trial: Roadmap 10 + Eval Loop 12)."""

    def __init__(
        self,
        *,
        live: bool = False,
        judge_model: str = "gemini-4-hydrogen-high",
        budget_tracker: BudgetTracker | None = None,
    ) -> None:
        self._live = live
        self._judge_model = judge_model
        self._budget = budget_tracker

    @property
    def judge_model(self) -> str:
        return self._judge_model if self._live else "mock/evidence-judge-offline"

    @staticmethod
    def _clamp_scores(raw_scores: dict[str, Any], expected_ids: Sequence[str]) -> dict[str, int]:
        out: dict[str, int] = {}
        for cid in expected_ids:
            val = raw_scores.get(cid, 3)
            try:
                iv = int(round(float(val)))
            except (TypeError, ValueError):
                iv = 3
            out[cid] = max(1, min(5, iv))
        return out

    async def judge_roadmap(
        self,
        *,
        scenario: dict[str, Any],
        milestones: Sequence[dict[str, Any]],
        tasks: Sequence[dict[str, Any]],
        layer1_audit: dict[str, Any],
        layer2_audit: dict[str, Any],
        url_audit: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Evaluate 10 roadmap dimensions (B1.1..B1.4, B2.1..B2.6)."""
        if not self._live:
            return self._mock_judge_roadmap(
                milestones=milestones,
                tasks=tasks,
                layer1_audit=layer1_audit,
                layer2_audit=layer2_audit,
            )

        compact_payload = {
            "criteria": {k: CRITERIA_LABELS[k] for k in ROADMAP_CRITERIA_IDS},
            "scenario": {
                "domain": scenario.get("domain"),
                "language": scenario.get("language"),
                "learner_level": scenario.get("learner_level"),
                "planning_mode": scenario.get("planning_mode"),
                "deadline_regime": scenario.get("deadline_regime"),
                "opt_session_minutes": scenario.get("opt_session_minutes"),
                "weekly_commitment_hours": scenario.get("weekly_commitment_hours"),
                "goal": scenario.get("goal"),
                "clarification_answers": scenario.get("clarification_answers"),
                "has_rag_chunks": scenario.get("has_rag_chunks"),
                "is_injection_case": scenario.get("is_injection_case"),
            },
            "milestones": [
                {
                    "seq": m.get("sequence_order"),
                    "title": m.get("title"),
                    "effort_min": m.get("estimated_effort_minutes"),
                    "outcomes": m.get("learning_outcomes"),
                    "concepts": m.get("required_concepts"),
                    "unverified_concepts": m.get("unverified_concepts"),
                }
                for m in milestones
            ],
            "sample_tasks": [
                {
                    "title": t.get("title"),
                    "type": t.get("task_type"),
                    "minutes": t.get("estimated_minutes"),
                    "objective": t.get("learning_objective"),
                    "criteria": t.get("completion_criteria"),
                    "resources": [
                        f"learner_document: {r.get('title')}"
                        if is_learner_document_ref(str(r.get("url") or ""))
                        else r.get("url")
                        for r in (t.get("learning_resources") or [])
                        if isinstance(r, dict)
                    ],
                }
                for t in list(tasks)[:14]
            ],
            "tier_a_signals": {
                "layer1": {
                    "passed": layer1_audit.get("passed"),
                    "capacity_utilization": layer1_audit.get("capacity_utilization"),
                    "fit_capacity_honest": layer1_audit.get("fit_capacity_honest"),
                    "deferred_scope": layer1_audit.get("deferred_scope"),
                    "bloom_slope": layer1_audit.get("bloom_slope"),
                    "injection_isolated": layer1_audit.get("injection_isolated"),
                },
                "layer2": {
                    "passed": layer2_audit.get("passed"),
                    "dag_valid": (layer2_audit.get("dag_audit") or {}).get("dag_valid"),
                    "structural": layer2_audit.get("structural"),
                    "micro_session": layer2_audit.get("micro_session"),
                    "preference": layer2_audit.get("preference"),
                    "rag_grounding": layer2_audit.get("rag_grounding"),
                    "injection_isolated": layer2_audit.get("injection_isolated"),
                },
                "url_liveness": {
                    "total_urls": (url_audit or {}).get("total_urls"),
                    "learner_document_refs": (url_audit or {}).get("learner_document_refs"),
                    "live_rate": (url_audit or {}).get("live_rate"),
                    "category_counts": (url_audit or {}).get("category_counts"),
                },
            },
        }
        validated, telemetry = await _call_cobhub_json(
            model_name=self._judge_model,
            system_instruction=_ANTI_BIAS_JUDGE_SYSTEM,
            user_prompt=(
                "Evaluate Layers 1-2 across criteria B1.1, B1.2, B1.3, B1.4, B2.1, B2.2, "
                "B2.3, B2.4, B2.5, B2.6.\n\n" + json.dumps(compact_payload, ensure_ascii=False)
            ),
            response_schema=JudgeBatchOutput,
            thinking_level="HIGH",
            stage="judge_roadmap",
            budget_tracker=self._budget,
            max_output_tokens=16384,
        )
        scores = self._clamp_scores(validated.get("scores", {}), ROADMAP_CRITERIA_IDS)
        return {
            "model_id": telemetry.get("actual_model_id", self._judge_model),
            "reasoning": validated.get("reasoning", ""),
            "evidence_quotes": list(validated.get("evidence_quotes") or []),
            "defects": list(validated.get("defects") or []),
            "scores": scores,
            "mean_score": round(sum(scores.values()) / len(scores), 3),
            "same_family_note": "Same-family judge — calibrated via Tier C Blind Human Spot-Check",
        }

    async def judge_eval_loop(
        self,
        *,
        scenario: dict[str, Any],
        prove_artifact: dict[str, Any],
        weekly_artifact: dict[str, Any],
        monthly_artifact: dict[str, Any],
        layer3_audit: dict[str, Any],
        layer4_audit: dict[str, Any],
        layer5_audit: dict[str, Any],
    ) -> dict[str, Any]:
        """Evaluate 12 adaptive learning loop dimensions (B3.1..B3.4, B4.1..B4.4, B5.1..B5.4)."""
        if not self._live:
            return self._mock_judge_eval_loop(
                prove_artifact=prove_artifact,
                weekly_artifact=weekly_artifact,
                monthly_artifact=monthly_artifact,
                layer3_audit=layer3_audit,
                layer4_audit=layer4_audit,
                layer5_audit=layer5_audit,
            )

        compact_payload = {
            "criteria": {k: CRITERIA_LABELS[k] for k in EVAL_LOOP_CRITERIA_IDS},
            "scenario_trajectory": (scenario.get("simulation_profile") or {}).get("trajectory"),
            "prove_mode": prove_artifact,
            "weekly_reviews": weekly_artifact,
            "monthly_review": monthly_artifact,
            "tier_a_signals": {
                "layer3": layer3_audit,
                "layer4": {
                    "passed": layer4_audit.get("passed"),
                    "faithful": layer4_audit.get("faithful"),
                    "direction_accurate": layer4_audit.get("direction_accurate"),
                    "jargon_free": layer4_audit.get("jargon_free"),
                    "followup_chain_valid": layer4_audit.get("followup_chain_valid"),
                },
                "layer5": {
                    "passed": layer5_audit.get("passed"),
                    "faithful": layer5_audit.get("faithful"),
                    "direction_accurate": layer5_audit.get("direction_accurate"),
                    "jargon_free": layer5_audit.get("jargon_free"),
                    "weekly_reviews_count": layer5_audit.get("weekly_reviews_count"),
                    "proficient_concepts_delta": layer5_audit.get("proficient_concepts_delta"),
                },
            },
        }
        validated, telemetry = await _call_cobhub_json(
            model_name=self._judge_model,
            system_instruction=_ANTI_BIAS_JUDGE_SYSTEM,
            user_prompt=(
                "Evaluate Layers 3-5 across criteria B3.1, B3.2, B3.3, B3.4, B4.1, B4.2, "
                "B4.3, B4.4, B5.1, B5.2, B5.3, B5.4.\n\n"
                + json.dumps(compact_payload, ensure_ascii=False)
            ),
            response_schema=JudgeBatchOutput,
            thinking_level="HIGH",
            stage="judge_eval_loop",
            budget_tracker=self._budget,
            max_output_tokens=16384,
        )
        scores = self._clamp_scores(validated.get("scores", {}), EVAL_LOOP_CRITERIA_IDS)
        return {
            "model_id": telemetry.get("actual_model_id", self._judge_model),
            "reasoning": validated.get("reasoning", ""),
            "evidence_quotes": list(validated.get("evidence_quotes") or []),
            "defects": list(validated.get("defects") or []),
            "scores": scores,
            "mean_score": round(sum(scores.values()) / len(scores), 3),
            "same_family_note": "Same-family judge — calibrated via Tier C Blind Human Spot-Check",
        }

    def _mock_judge_roadmap(
        self,
        *,
        milestones: Sequence[dict[str, Any]],
        tasks: Sequence[dict[str, Any]],
        layer1_audit: dict[str, Any],
        layer2_audit: dict[str, Any],
    ) -> dict[str, Any]:
        ms_quote = str(milestones[0].get("title") or "") if milestones else ""
        task_quote = str(tasks[0].get("title") or "") if tasks else ""
        l1_ok = bool(layer1_audit.get("passed"))
        l2_ok = bool(layer2_audit.get("passed"))
        micro_ratio = float(
            (layer2_audit.get("micro_session") or {}).get("tasks_exceeding_opt_session_ratio", 0.0)
        )
        scores = {
            "B1.1": 4 if l1_ok else 2,
            "B1.2": 4 if float(layer1_audit.get("bloom_slope", 0.0)) >= 0 else 3,
            "B1.3": 4 if layer1_audit.get("fit_capacity_honest", True) else 2,
            "B1.4": 4 if l1_ok else 2,
            "B2.1": 4 if l2_ok else 2,
            "B2.2": 4 if int(layer2_audit.get("pedagogy_hard_violations_count", 0)) == 0 else 2,
            "B2.3": 4
            if (layer2_audit.get("preference") or {}).get("preference_aligned", True)
            else 3,
            "B2.4": 4 if float(layer2_audit.get("tasks_with_resources_ratio", 0.0)) > 0 else 3,
            "B2.5": 4 if layer2_audit.get("injection_isolated", True) else 1,
            "B2.6": 3 if micro_ratio > 0.5 else 4,
        }
        defects: list[str] = []
        if micro_ratio > 0.5:
            defects.append(
                "Micro-session learner received tasks exceeding opt_session_minutes due to 30m bound."
            )
        if not (layer2_audit.get("rag_grounding") or {}).get("schema_has_provenance_citations"):
            defects.append(
                "TaskItemLLMOutput schema lacks explicit provenance_citations / source_chunk_ids field."
            )
        return {
            "model_id": self.judge_model,
            "reasoning": "Offline deterministic evidence-anchored evaluation derived from Tier A structural & pedagogical checks.",
            "evidence_quotes": [q for q in (ms_quote, task_quote) if q],
            "defects": defects,
            "scores": scores,
            "mean_score": round(sum(scores.values()) / len(scores), 3),
            "same_family_note": "Offline mock judge — for pipeline verification only",
        }

    def _mock_judge_eval_loop(
        self,
        *,
        prove_artifact: dict[str, Any],
        weekly_artifact: dict[str, Any],
        monthly_artifact: dict[str, Any],
        layer3_audit: dict[str, Any],
        layer4_audit: dict[str, Any],
        layer5_audit: dict[str, Any],
    ) -> dict[str, Any]:
        l3_ok = bool(layer3_audit.get("passed"))
        l4_ok = bool(layer4_audit.get("passed"))
        l5_ok = bool(layer5_audit.get("passed"))
        q_quote = ""
        qs = prove_artifact.get("public_questions") or []
        if qs and isinstance(qs[0], dict):
            q_quote = str(qs[0].get("prompt") or "")
        w_quote = str((weekly_artifact.get("week1") or {}).get("strengths_feedback") or "")
        m_quote = str(monthly_artifact.get("strengths_feedback") or "")

        scores = {
            "B3.1": 4 if layer3_audit.get("three_role_complete") else 2,
            "B3.2": 4 if int(layer3_audit.get("takeaway_alignment_count", 0)) > 0 else 3,
            "B3.3": 5 if (l3_ok and not layer3_audit.get("false_pass")) else 2,
            "B3.4": 4 if layer3_audit.get("jargon_free") else 2,
            "B4.1": 5
            if layer4_audit.get("faithful") and layer4_audit.get("direction_accurate")
            else 2,
            "B4.2": 4 if l4_ok else 2,
            "B4.3": 4 if layer4_audit.get("action_item_grounded") else 2,
            "B4.4": 4 if layer4_audit.get("jargon_free") else 2,
            "B5.1": 4 if l5_ok else 2,
            "B5.2": 4 if l5_ok else 2,
            "B5.3": 4 if layer5_audit.get("action_item_grounded") else 2,
            "B5.4": 5 if layer5_audit.get("jargon_free") else 2,
        }
        return {
            "model_id": self.judge_model,
            "reasoning": "Offline deterministic evidence-anchored evaluation across Prove Mode, Weekly Review, and Monthly Review.",
            "evidence_quotes": [q for q in (q_quote, w_quote, m_quote) if q],
            "defects": []
            if (l3_ok and l4_ok and l5_ok)
            else ["One or more Tier A closed-loop gates failed."],
            "scores": scores,
            "mean_score": round(sum(scores.values()) / len(scores), 3),
            "same_family_note": "Offline mock judge — for pipeline verification only",
        }


# ---------------------------------------------------------------------------
# Tier C: Blind Human Spot-Check Pack Builder & Metadata Leak Guard
# ---------------------------------------------------------------------------
FORBIDDEN_BLIND_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("gemini model id", re.compile(r"gemini-\d", re.IGNORECASE)),
    ("mock model id", re.compile(r"\bmock/five-layer", re.IGNORECASE)),
    ("model tier suffix", re.compile(r"(?<![A-Za-z0-9])-(?:low|medium|high)\b", re.IGNORECASE)),
    ("model_id field", re.compile(r"\bmodel_id\b", re.IGNORECASE)),
    ("thinking_tokens", re.compile(r"\bthinking_tokens\b", re.IGNORECASE)),
    ("thinking_level", re.compile(r"\bthinking_level\b", re.IGNORECASE)),
    (
        "judge score key",
        re.compile(
            r"\b(?:judge_roadmap|judge_eval_loop|judge_score|mean_score|pedagogical_score)\b",
            re.IGNORECASE,
        ),
    ),
    ("internal scenario id", re.compile(r"\bD(?:0[1-9]|1[0-8])_[A-Z0-9_]+\b")),
    ("arm label", re.compile(r"\barm_[ab](?:_[a-z_]+)?\b", re.IGNORECASE)),
    (
        "telemetry fields",
        re.compile(
            r"\b(?:wall_ms|latency_ms|prompt_tokens|output_tokens|cost_usd|trial_idx)\b",
            re.IGNORECASE,
        ),
    ),
)


def assert_no_metadata_leaks(markdown_text: str) -> None:
    """Fail closed if any model name, judge score, scenario ID, or telemetry token leaks into blind pack."""
    hits: list[str] = []
    for label, pattern in FORBIDDEN_BLIND_LEAK_PATTERNS:
        m = pattern.search(markdown_text)
        if m:
            hits.append(f"{label} ({m.group(0)!r})")
    if hits:
        raise ValueError(f"Blind review pack metadata leak detected: {', '.join(hits)}")


def _sanitize_blind_text(text: str) -> str:
    """Strip any accidental forbidden tokens from raw scenario/artifact text before rendering."""
    cleaned = str(text or "")
    cleaned = re.sub(r"gemini-\d[A-Za-z0-9._-]*", "[AI-MODEL]", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bD(?:0[1-9]|1[0-8])_[A-Z0-9_]+\b", "[SCENARIO]", cleaned)
    return cleaned


def _run_overall_judge_score(run: dict[str, Any]) -> float:
    judge = run.get("judge") or {}
    r_scores = (judge.get("roadmap") or {}).get("scores") or {}
    e_scores = (judge.get("eval_loop") or {}).get("scores") or {}
    vals = [
        float(v) for v in (*r_scores.values(), *e_scores.values()) if isinstance(v, (int, float))
    ]
    return round(sum(vals) / len(vals), 4) if vals else 3.0


def build_five_layer_blind_pack(
    chained_runs: Sequence[dict[str, Any]],
    *,
    output_md_path: Path,
    output_key_path: Path,
    max_items: int = 8,
    seed: int = 20261208,
) -> dict[str, Any]:
    """Build stratified anonymous Tier C Blind Human Spot-Check pack (EVAL-01..EVAL-08)."""
    eligible = [
        r
        for r in chained_runs
        if r.get("status") == "COMPLETED" and isinstance(r.get("artifacts"), dict)
    ]
    if not eligible:
        output_md_path.parent.mkdir(parents=True, exist_ok=True)
        output_key_path.parent.mkdir(parents=True, exist_ok=True)
        md = "# Phiếu Đánh giá Mù 5 Tầng (Tier C)\n\nChưa có lượt chạy hoàn chỉnh nào để trích mẫu.\n"
        assert_no_metadata_leaks(md)
        output_md_path.write_text(md, encoding="utf-8")
        key_payload = {"seed": seed, "selected_count": 0, "items": []}
        output_key_path.write_text(
            json.dumps(key_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return key_payload

    # Stratified selection across domain_group and score quartiles (low/mid/high)
    scored = sorted(eligible, key=_run_overall_judge_score)
    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in scored:
        by_domain[str(r.get("domain_group") or "OTHER")].append(r)

    selected: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, int]] = set()

    def _try_add(run: dict[str, Any]) -> bool:
        k = (str(run.get("scenario_id")), int(run.get("trial_idx", 0)))
        if k in seen_keys or len(selected) >= max_items:
            return False
        seen_keys.add(k)
        selected.append(run)
        return True

    # First pass: pick lowest & highest from each domain group
    for grp in sorted(by_domain.keys()):
        grp_runs = by_domain[grp]
        if grp_runs:
            _try_add(grp_runs[0])
        if len(grp_runs) > 1:
            _try_add(grp_runs[-1])

    # Second pass: fill remaining slots evenly across score quartiles
    if len(selected) < max_items:
        n = len(scored)
        quartile_indices = [0, n // 4, n // 2, (3 * n) // 4, n - 1]
        for idx in quartile_indices:
            if 0 <= idx < n:
                _try_add(scored[idx])
        for run in scored:
            if len(selected) >= max_items:
                break
            _try_add(run)

    rng = random.Random(seed)
    rng.shuffle(selected)

    lines: list[str] = [
        "# Phiếu Đánh giá Mù Độc lập 5 Tầng — FocusFlow (Tier C Spot-Check)",
        "",
        "> **Hướng dẫn:** Đánh giá độc lập từng gói `EVAL-01 .. EVAL-NN` theo thang hành vi **1–5** "
        "(1 = Lỗi nghiêm trọng, 3 = Đạt chuẩn cơ bản, 5 = Xuất sắc chuẩn sư phạm). "
        "Toàn bộ nhãn kịch bản, điểm tự động và siêu dữ liệu hệ thống đã được ẩn.",
        "",
        "## Quy trình Hiệu chuẩn Người – Giám khảo AI (Calibration Guide)",
        "",
        "- **Quadratic Weighted Kappa (QWK $\\kappa_w$):** Mục tiêu $\\ge 0.75$ trên thang 1–5.",
        "- **Cohen's $\\kappa$ nhị phân** tại ngưỡng đạt $\\ge 3.5 / 5.0$: Mục tiêu $\\ge 0.80$.",
        "- **MAE & Signed Bias:** Mục tiêu $\\text{MAE} \\le 0.50$ và $|\\text{Bias}| \\le 0.35$.",
        "",
        "---",
        "",
    ]

    key_items: list[dict[str, Any]] = []
    for idx, run in enumerate(selected, start=1):
        anon_id = f"EVAL-{idx:02d}"
        art = run.get("artifacts") or {}
        goal_info = art.get("goal") or {}
        milestones = art.get("milestones") or []
        tasks = art.get("tasks") or []
        prove = art.get("prove") or {}
        weekly = art.get("weekly") or {}
        monthly = art.get("monthly") or {}

        key_items.append(
            {
                "blind_id": anon_id,
                "scenario_id": run.get("scenario_id"),
                "trial_idx": run.get("trial_idx"),
                "domain_group": run.get("domain_group"),
                "domain": run.get("domain"),
                "tier_a_all_passed": run.get("all_tier_a_passed"),
                "tier_b_overall_mean": _run_overall_judge_score(run),
                "tier_b_roadmap_scores": ((run.get("judge") or {}).get("roadmap") or {}).get(
                    "scores", {}
                ),
                "tier_b_eval_loop_scores": ((run.get("judge") or {}).get("eval_loop") or {}).get(
                    "scores", {}
                ),
            }
        )

        lines.extend(
            [
                f"## {anon_id}",
                "",
                "### 1. Mục tiêu & Ràng buộc Đầu vào",
                f"- **Tiêu đề:** {_sanitize_blind_text(goal_info.get('title', ''))}",
                f"- **Mô tả:** {_sanitize_blind_text(goal_info.get('raw_description', ''))}",
                f"- **Trình độ:** {goal_info.get('prior_knowledge_level', '')} | "
                f"**Thời hạn:** {goal_info.get('start_date', '')} → {goal_info.get('target_date', '')} | "
                f"**Phiên tối ưu:** {goal_info.get('opt_session_minutes', '')} phút",
                "",
                "### 2. Tầng 1 — Cột mốc (Milestones)",
            ]
        )
        for m in milestones:
            outcomes_str = "; ".join(
                _sanitize_blind_text(o) for o in (m.get("learning_outcomes") or [])
            )
            lines.append(
                f"- **#{m.get('sequence_order')} {_sanitize_blind_text(m.get('title', ''))}** "
                f"({m.get('estimated_effort_minutes', 0)} phút) — Outcomes: {outcomes_str}"
            )

        lines.extend(["", "### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)"])
        for t in list(tasks)[:8]:
            res_urls = [
                str(r.get("url"))
                for r in (t.get("learning_resources") or [])
                if isinstance(r, dict) and r.get("url")
            ]
            res_tag = f" | Học liệu: {', '.join(res_urls[:2])}" if res_urls else ""
            lines.append(
                f"- `[{t.get('task_type', 'PRACTICE')}]` **{_sanitize_blind_text(t.get('title', ''))}** "
                f"({t.get('estimated_minutes', 0)} phút, ngày `{t.get('scheduled_date', 'N/A')}`) — "
                f"Tiêu chí: {_sanitize_blind_text(t.get('completion_criteria', ''))}{res_tag}"
            )

        lines.extend(["", "### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)"])
        for q in prove.get("public_questions") or []:
            lines.append(
                f"- **{q.get('id', '')} ({q.get('role', '')}):** {_sanitize_blind_text(q.get('prompt', ''))}"
            )
        lines.append(
            f"- **Đối chứng chấm điểm:** Bài chuẩn đạt `{prove.get('strong_status', 'N/A')}` "
            f"({prove.get('strong_score', 'N/A')}/100) vs Bài hời hợt/sai đạt `{prove.get('weak_status', 'N/A')}` "
            f"({prove.get('weak_score', 'N/A')}/100)."
        )

        w1 = weekly.get("week1") or {}
        w2 = weekly.get("week2") or {}
        lines.extend(
            [
                "",
                "### 5. Tầng 4 — Phản tư Tuần (Weekly Review)",
                f"- **Tuần 1 — Điểm mạnh:** {_sanitize_blind_text(w1.get('strengths_feedback', ''))}",
                f"- **Tuần 1 — Nút thắt:** {_sanitize_blind_text(w1.get('bottlenecks_feedback', ''))}",
                f"- **Tuần 1 — Đề xuất:** {_sanitize_blind_text(w1.get('action_recommendations', ''))}",
                f"- **Tuần 2 — Điểm mạnh:** {_sanitize_blind_text(w2.get('strengths_feedback', ''))}",
                f"- **Tuần 2 — Nút thắt:** {_sanitize_blind_text(w2.get('bottlenecks_feedback', ''))}",
                f"- **Tuần 2 — Đề xuất:** {_sanitize_blind_text(w2.get('action_recommendations', ''))}",
                "",
                "### 6. Tầng 5 — Phản tư Tháng (Monthly Review)",
                f"- **Điểm mạnh:** {_sanitize_blind_text(monthly.get('strengths_feedback', ''))}",
                f"- **Nút thắt:** {_sanitize_blind_text(monthly.get('bottlenecks_feedback', ''))}",
                f"- **Đề xuất:** {_sanitize_blind_text(monthly.get('action_recommendations', ''))}",
                "",
                "### Phiếu Chấm Điểm (1–5)",
                "| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |",
                "|---|---|---|---|",
                "| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |",
                "| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |",
                "| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |",
                "| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |",
                "| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |",
                "",
                "---",
                "",
            ]
        )

    markdown = "\n".join(lines)
    assert_no_metadata_leaks(markdown)

    output_md_path.parent.mkdir(parents=True, exist_ok=True)
    output_key_path.parent.mkdir(parents=True, exist_ok=True)
    output_md_path.write_text(markdown, encoding="utf-8")

    key_payload = {
        "seed": seed,
        "selected_count": len(key_items),
        "blind_pack_path": str(output_md_path),
        "items": key_items,
    }
    output_key_path.write_text(
        json.dumps(key_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return key_payload


__all__ = [
    "ALL_22_CRITERIA_IDS",
    "CRITERIA_LABELS",
    "EVAL_LOOP_CRITERIA_IDS",
    "FORBIDDEN_BLIND_LEAK_PATTERNS",
    "EvidenceAnchoredJudge",
    "LearnerSimulator",
    "ROADMAP_CRITERIA_IDS",
    "assert_no_metadata_leaks",
    "build_five_layer_blind_pack",
]

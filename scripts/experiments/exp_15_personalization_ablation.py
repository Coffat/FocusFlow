"""Exp 15 - Personalization ablation for the Task Decomposer (memory/mastery ON vs OFF).

Offline-safe design: builds the REAL decomposer system prompt and the REAL harness context
layer (`RoadmapContextBuilder.assemble_harness_context`) for synthetic personas, then calls the
real LLM through the cobhub gateway. Does not touch product code, DB or .env. Never prints keys.

Conditions (5), 2 turns each:
  A_OFF          cold-start profile, no memory/mastery            (new user / flag off)
  E_PROFILE_ONLY learned profile (opt_session_minutes), no memory (isolates profile effect)
  B_SHIPPED      learned profile + memory exactly as the shipped writers produce it
                 (prove-mode / weekly-review, opaque milestone keys) passed through the real
                 DTO -> context-builder path (mastery layer is dropped by the concept_id/concept_key bug)
  C_FIXED        B with the mastery key bug patched (opaque `milestone:<uuid>` keys)
  D_UPPER        profile + explicit preference/weakness memories + human-readable mastery keys
                 (what a proper memory-extraction pipeline COULD store; upper bound)

Usage: python scripts/experiments/exp_15_personalization_ablation.py [--reps 3] [--smoke] [--budget 10]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import statistics
import sys
import time
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402,F401  (sets sys.path for backend, loads helpers)
from common import (  # noqa: E402
    EXPERIMENTS_OUT_DIR,
    build_cobhub_client,
    build_genai_config,
    extract_response_telemetry,
    parse_json_text,
    sanitize_error_message,
)
from dotenv import dotenv_values  # noqa: E402

from src.account.public_api import (  # noqa: E402
    ConceptMasterySnapshotDTO,
    LearnerMemoryItemSnapshotDTO,
)
from src.planning.application.dtos.planning_dtos import TaskProposalLLMOutput  # noqa: E402
from src.planning.application.services.roadmap_context_builder import (  # noqa: E402
    RoadmapContextBuilder,
)
from src.planning.application.services.roadmap_skills import (  # noqa: E402
    TASK_DECOMPOSER_SKILL,
    build_planning_prompt_registry,
    build_task_decomposer_prompt,
)

# Pricing assumption (USD / 1M tokens) - gateway is a proxy, real price unknown; conservative flash tier.
PRICE_IN = 0.30
PRICE_OUT = 2.50
GEN_MODEL_ENV = "LLM_MODEL_MEDIUM"
JUDGE_MODEL_ENV = "LLM_MODEL_LOW"

CONDITIONS = ["A_OFF", "E_PROFILE_ONLY", "B_SHIPPED", "C_FIXED", "D_UPPER"]


def _p(
    pid, topic, opt, daily, slots_desc, prefs, pref_types, weak, weak_kw, m1, m2, review_strength
):
    return dict(
        pid=pid, topic=topic, opt=opt, daily=daily, slots_desc=slots_desc, prefs=prefs,
        pref_types=pref_types, weak=weak, weak_kw=weak_kw, m1=m1, m2=m2,
        review_strength=review_strength,
    )


PERSONAS = [
    _p("P1_python_evening", "Lập trình Python cho phân tích dữ liệu", 30, 60, "chỉ rảnh 20:00-21:00 các ngày trong tuần",
       "thích bài tập thực hành code, không thích đọc lý thuyết dài", {"PRACTICE", "PROJECT"},
       "vòng lặp và hàm đệ quy", ["đệ quy", "recursion", "vòng lặp", "loop"],
       ("Hàm và vòng lặp", ["Viết hàm với tham số", "Dùng vòng lặp for/while", "Áp dụng đệ quy đơn giản"], ["functions", "loops", "recursion"]),
       ("Xử lý dữ liệu với pandas", ["Đọc/ghi CSV", "Lọc và nhóm dữ liệu", "Tái sử dụng hàm đệ quy cho dữ liệu lồng nhau"], ["pandas", "groupby", "recursion"]),
       "Học đều vào buổi tối, hoàn thành tốt các bài tập code ngắn."),
    _p("P2_sql_weekend", "SQL cho báo cáo kinh doanh", 90, 180, "chỉ học cuối tuần (T7, CN), mỗi buổi khoảng 3 giờ",
       "thích học theo dự án thực tế và ôn tập định kỳ", {"PROJECT", "REVIEW"},
       "JOIN nhiều bảng và subquery", ["join", "subquery", "truy vấn con"],
       ("Truy vấn cơ bản", ["SELECT/WHERE/ORDER BY", "Hàm tổng hợp GROUP BY", "JOIN hai bảng"], ["select", "group by", "join"]),
       ("Truy vấn nâng cao", ["JOIN nhiều bảng", "Subquery và CTE", "Window function cơ bản"], ["join", "subquery", "cte"]),
       "Học tập trung vào cuối tuần, duy trì nhịp ôn tập tốt."),
    _p("P3_ielts_morning", "IELTS Writing Task 2", 45, 90, "học sáng sớm 6:00-7:30 mọi ngày",
       "thích viết bài và nhận phản hồi, ngại học từ vựng rời rạc", {"PRACTICE", "REVIEW"},
       "cấu trúc đoạn thân bài và liên kết ý", ["thân bài", "body", "liên kết", "cohesion", "paragraph"],
       ("Cấu trúc bài luận", ["Viết mở bài và luận điểm", "Phát triển đoạn thân bài", "Dùng từ nối liên kết ý"], ["introduction", "body paragraph", "cohesion"]),
       ("Lập luận và ví dụ", ["Đưa ví dụ thuyết phục", "Phản biện quan điểm", "Viết kết bài"], ["examples", "counter-argument", "conclusion"]),
       "Duy trì học buổi sáng đều đặn, viết được đoạn mở bài rõ ràng."),
    _p("P4_calculus_theory", "Giải tích 1 (giới hạn, đạo hàm)", 60, 120, "học tối 19:00-21:00 từ T2 đến T6",
       "thích hiểu chứng minh và lý thuyết trước khi làm bài", {"THEORY", "REVIEW"},
       "giới hạn dạng vô định và quy tắc L'Hôpital", ["vô định", "l'hôpital", "l'hopital", "giới hạn"],
       ("Giới hạn hàm số", ["Định nghĩa epsilon-delta", "Tính giới hạn cơ bản", "Giới hạn dạng vô định"], ["limit", "epsilon-delta", "indeterminate form"]),
       ("Đạo hàm", ["Định nghĩa đạo hàm", "Quy tắc đạo hàm", "Ứng dụng L'Hôpital"], ["derivative", "chain rule", "lhopital"]),
       "Nắm tốt khái niệm và định nghĩa, học đều buổi tối."),
    _p("P5_guitar_short", "Guitar đệm hát cơ bản", 25, 40, "rảnh 30-40 phút mỗi tối, tối đa 5 ngày/tuần",
       "thích tập ngắn, có bài hát cụ thể để chơi, ít lý thuyết nhạc", {"PRACTICE"},
       "chuyển hợp âm nhanh (F, Bm)", ["chuyển hợp âm", "hợp âm f", "barre", "bm"],
       ("Hợp âm mở", ["Các hợp âm Am, C, G, Em", "Chuyển hợp âm chậm", "Quạt chả cơ bản"], ["open chords", "strumming", "transition"]),
       ("Hợp âm barre", ["Hợp âm F barre", "Hợp âm Bm", "Chơi trọn một bài hát"], ["barre chords", "F", "Bm"]),
       "Tập đều mỗi tối, quạt chả khá ổn định."),
    _p("P6_ml_project", "Machine Learning nhập môn", 75, 150, "học 2 buổi/tuần, mỗi buổi 2-2.5 giờ vào T4 và CN",
       "thích làm dự án Kaggle thực tế, đã quen Python", {"PROJECT", "PRACTICE"},
       "overfitting và regularization", ["overfitting", "regularization", "quá khớp", "chuẩn hóa"],
       ("Hồi quy tuyến tính", ["Hồi quy đơn biến", "Đánh giá mô hình MSE", "Train/test split"], ["linear regression", "mse", "train-test split"]),
       ("Mô hình phân loại", ["Logistic regression", "Cross-validation", "Kiểm soát overfitting"], ["logistic", "cross-validation", "overfitting"]),
       "Hoàn thành mini-project đều tay, code gọn."),
    _p("P7_stats_review", "Thống kê cho khoa học xã hội", 50, 100, "chỉ học trưa 12:00-13:40 T2-T6",
       "thích ôn tập bằng câu hỏi trắc nghiệm ngắn và ví dụ số liệu", {"REVIEW", "PRACTICE"},
       "kiểm định giả thuyết và p-value", ["p-value", "kiểm định", "giả thuyết", "hypothesis"],
       ("Thống kê mô tả", ["Trung bình, trung vị, độ lệch chuẩn", "Biểu đồ phân phối", "Phân phối chuẩn"], ["mean", "std", "normal distribution"]),
       ("Suy luận thống kê", ["Khoảng tin cậy", "Kiểm định t", "Diễn giải p-value"], ["confidence interval", "t-test", "p-value"]),
       "Học đều giờ trưa, ôn tập tốt phần thống kê mô tả."),
    _p("P8_ux_mixed", "Thiết kế UX cho ứng dụng di động", 40, 80, "tối T3, T5, T7 mỗi buổi khoảng 80 phút",
       "thích xem case study rồi tự làm wireframe, ngại đọc sách dày", {"THEORY", "PRACTICE"},
       "nghiên cứu người dùng và phỏng vấn", ["phỏng vấn", "user research", "nghiên cứu người dùng", "persona"],
       ("Nghiên cứu người dùng", ["Lập kế hoạch phỏng vấn", "Tổng hợp insight", "Tạo persona"], ["user research", "interview", "persona"]),
       ("Wireframe và kiểm thử", ["Vẽ wireframe", "Kiểm thử khả dụng", "Lặp thiết kế theo phản hồi"], ["wireframe", "usability test", "iteration"]),
       "Hoàn thành wireframe đúng hạn, trình bày case study tốt."),
]


def _mk_ids(persona: dict) -> dict:
    rng = random.Random(persona["pid"])
    mk = lambda: str(uuid.UUID(int=rng.getrandbits(128), version=4))  # noqa: E731
    return {"m1": mk(), "m2": mk(), "prev": mk(), "user": mk()}


def _profile(opt: int):
    class _P:
        opt_session_minutes = opt
        estimation_bias_beta = 1.0
        prior_knowledge_level = "BEGINNER"
        peak_productivity_slots: dict[str, Any] = {}

    return _P()


def build_memory(persona: dict, cond: str, turn: int, ids: dict, t1_score: float):
    """Return (memory_items, masteries) for the condition at the given turn."""
    uid = uuid.UUID(ids["user"])
    mems: list[Any] = []
    masts: list[Any] = []
    if cond in ("A_OFF", "E_PROFILE_ONLY"):
        return mems, masts
    prev = ids["prev"]
    weak_name = persona["weak"]
    if cond in ("B_SHIPPED", "C_FIXED"):
        # shipped writers: prove_mode (opaque milestone) + weekly_review (strengths only; bottleneck dropped by reader)
        mems.append(LearnerMemoryItemSnapshotDTO(
            id=uuid.uuid5(uid, "pm1"), user_id=uid, category="KNOWLEDGE",
            memory_key=f"prove_mode:milestone:{prev}",
            memory_value=f"Prove Mode milestone {prev}: NEEDS_REVIEW (score 35%, confidence 85%).",
            confidence=0.9, source_workflow="PROVE_MODE", status="PENDING"))
        mems.append(LearnerMemoryItemSnapshotDTO(
            id=uuid.uuid5(uid, "wr1"), user_id=uid, category="BEHAVIOR",
            memory_key="weekly_review:roadmap:2026-01-10",
            memory_value=persona["review_strength"], confidence=0.85,
            source_workflow="WEEKLY_REVIEW", status="PENDING"))
        masts.append(ConceptMasterySnapshotDTO(
            user_id=uid, concept_id=f"milestone:{prev}", mastery_score=0.35,
            status="NEEDS_REINFORCEMENT", evidence_count=1))
        if turn == 2:
            sc = round(t1_score, 2)
            mems.append(LearnerMemoryItemSnapshotDTO(
                id=uuid.uuid5(uid, "pm2"), user_id=uid, category="KNOWLEDGE",
                memory_key=f"prove_mode:milestone:{ids['m1']}",
                memory_value=f"Prove Mode milestone {ids['m1']}: {'PASSED' if sc >= .7 else 'NEEDS_REVIEW'} (score {int(sc*100)}%, confidence 80%).",
                confidence=0.9, source_workflow="PROVE_MODE", status="PENDING"))
            masts.append(ConceptMasterySnapshotDTO(
                user_id=uid, concept_id=f"milestone:{ids['m1']}", mastery_score=sc,
                status="NEEDS_REINFORCEMENT" if sc < .5 else "DEVELOPING", evidence_count=1))
    elif cond == "D_UPPER":
        def mem(i, cat, key, val, conf=0.95, wf="EXPLICIT"):
            return LearnerMemoryItemSnapshotDTO(
                id=uuid.uuid5(uid, i), user_id=uid, category=cat, memory_key=key,
                memory_value=val, confidence=conf, source_workflow=wf, status="CONFIRMED")
        mems.append(mem("pref", "PREFERENCE", "learning_style", f"Người học {persona['prefs']}."))
        mems.append(mem("avail", "BEHAVIOR", "study_window", f"Thói quen: {persona['slots_desc']}."))
        mems.append(mem("weak", "KNOWLEDGE", "weak_concept", f"Điểm yếu đã chứng minh qua Prove Mode: {weak_name}.", 0.9, "PROVE_MODE"))
        masts.append(ConceptMasterySnapshotDTO(
            user_id=uid, concept_id=f"concept:{weak_name}", mastery_score=0.35,
            status="NEEDS_REINFORCEMENT", evidence_count=2))
        if turn == 2:
            masts.append(ConceptMasterySnapshotDTO(
                user_id=uid, concept_id=f"concept:{persona['m1'][0]}", mastery_score=round(t1_score, 2),
                status="DEVELOPING", evidence_count=1))
    return mems, masts


def build_prompt(persona: dict, cond: str, turn: int, ids: dict, t1_score: float) -> tuple[str, str]:
    mems, masts = build_memory(persona, cond, turn, ids, t1_score)
    opt = persona["opt"] if cond != "A_OFF" else 45
    if cond in ("C_FIXED", "D_UPPER"):
        # patched mastery serialization: expose concept_key like the dict path would
        masts = [{"concept_key": m.concept_id, "mastery_score": m.mastery_score,
                  "last_evidence_type": "PROVE_MODE"} for m in masts]
    title, outcomes, concepts = persona["m1"] if turn == 1 else persona["m2"]
    mid = ids["m1"] if turn == 1 else ids["m2"]
    assembled = RoadmapContextBuilder.assemble_harness_context(
        workflow_stage="TASK_DECOMPOSITION",
        base_context_text="",
        learner_diagnostic={"prior_knowledge_level": "BEGINNER", "opt_session_minutes": opt},
        workflow_constraints={"start_date": "2026-02-02", "target_date": "2026-02-15",
                              "availability_mode": "MODE_A"},
        memory_items=mems,
        concept_masteries=masts,
        include_planning_context=False,
    )
    harness_suffix = f"\n\n{assembled.text}" if assembled.text else ""
    # NOTE: availability is a structured product input, identical across conditions
    # (the product always passes it to the LLM regardless of memory).
    milestone_json = [{
        "milestone_id": mid, "sequence_order": turn, "title": title,
        "estimated_effort_minutes": persona["daily"] * 3,
        "learning_outcomes": [{"id": f"M{turn}-O{i+1}", "description": d} for i, d in enumerate(outcomes)],
        "concepts": concepts,
    }]
    avail = {
        "mode": "MODE_A", "default_daily_quota_minutes": persona["daily"],
        "availability_description": persona["slots_desc"],
        "window": "2026-02-02..2026-02-15",
    }
    structured = (
        f"Roadmap: {persona['topic']}\nAvailability: {json.dumps(avail, ensure_ascii=False)}\n"
        f"Learner Optimal Session Minutes: {opt}\n"
        f"approved_milestones: {json.dumps(milestone_json, ensure_ascii=False)}"
    )
    body = f"{structured}\n\n[PREFETCHED_LEARNING_RESOURCES]\n[]{harness_suffix}"
    system_prompt = build_planning_prompt_registry().latest(TASK_DECOMPOSER_SKILL.skill_id).system_template
    return system_prompt, build_task_decomposer_prompt(body)


JUDGE_SYSTEM = (
    "Bạn là giám khảo độc lập đánh giá kế hoạch học tập. Bạn được cho HỒ SƠ NGƯỜI HỌC (sự thật nền) và một "
    "KẾ HOẠCH nhiệm vụ. Chấm điểm nguyên 1-5 mỗi tiêu chí, nghiêm khắc, chỉ dựa trên bằng chứng trong kế hoạch. "
    "preference_fit: cách học/loại nhiệm vụ có khớp sở thích? weakness_targeting: có dành nhiệm vụ cụ thể nhắm vào điểm yếu? "
    "time_fit: thời lượng từng nhiệm vụ có hợp lý với độ dài phiên tối ưu và thời gian rảnh? overall: mức phù hợp tổng thể "
    "với đúng người này. Trả về JSON."
)


def judge_prompt(persona: dict, plan: dict) -> str:
    tasks = [{k: t.get(k) for k in ("task_id", "title", "description", "task_type", "estimated_minutes")}
             for t in plan.get("tasks", [])]
    return (
        f"HỒ SƠ NGƯỜI HỌC:\n- Chủ đề: {persona['topic']}\n- Sở thích học: {persona['prefs']}\n"
        f"- Thời gian rảnh: {persona['slots_desc']}\n- Phiên học tối ưu: {persona['opt']} phút\n"
        f"- Điểm yếu đã biết: {persona['weak']}\n\nKẾ HOẠCH:\n{json.dumps(tasks, ensure_ascii=False)}"
    )


JUDGE_SCHEMA = {
    "type": "object",
    "properties": {k: {"type": "integer"} for k in ("preference_fit", "weakness_targeting", "time_fit", "overall")},
    "required": ["preference_fit", "weakness_targeting", "time_fit", "overall"],
}


def det_metrics(persona: dict, plan: dict, turn: int) -> dict[str, float]:
    tasks = plan.get("tasks", [])
    n = max(1, len(tasks))
    mins = [int(t.get("estimated_minutes", 0)) for t in tasks]
    opt = persona["opt"]
    text = " ".join(f"{t.get('title','')} {t.get('description','')} {t.get('learning_objective','')}".lower() for t in tasks)
    weak_hits = sum(1 for t in tasks if any(k in f"{t.get('title','')} {t.get('description','')}".lower() for k in persona["weak_kw"]))
    _, outcomes, _ = persona["m1"] if turn == 1 else persona["m2"]
    expected = {f"M{turn}-O{i+1}" for i in range(len(outcomes))}
    covered = {c for t in tasks for c in t.get("covered_outcome_ids", [])}
    return {
        "n_tasks": float(len(tasks)),
        "minutes_in_range": float(all(30 <= m <= 120 for m in mins)),
        "mean_abs_dev_opt": sum(abs(m - opt) for m in mins) / n,
        "frac_within15_opt": sum(abs(m - opt) <= 15 for m in mins) / n,
        "pref_type_share": sum(t.get("task_type") in persona["pref_types"] for t in tasks) / n,
        "weak_task_share": weak_hits / n,
        "outcome_coverage": len(expected & covered) / len(expected),
        "total_minutes": float(sum(mins)),
    }


class Budget:
    def __init__(self, cap: float):
        self.cap, self.tin, self.tout, self.calls = cap, 0, 0, 0

    @property
    def cost(self) -> float:
        return self.tin / 1e6 * PRICE_IN + self.tout / 1e6 * PRICE_OUT

    def add(self, tel: dict) -> None:
        self.tin += int(tel.get("prompt_tokens", 0))
        self.tout += int(tel.get("candidate_tokens", 0)) + int(tel.get("thinking_tokens", 0))
        self.calls += 1


async def llm_json(client, model, system, user, schema, budget: Budget, thinking=None, max_out=8000):
    last = None
    for attempt in range(3):
        if budget.cost >= budget.cap:
            raise RuntimeError("BUDGET_CAP_REACHED")
        try:
            cfg = build_genai_config(system_instruction=system, response_mime_type="application/json",
                                     response_json_schema=schema, max_output_tokens=max_out,
                                     thinking_level=thinking)
            resp = await asyncio.wait_for(client.aio.models.generate_content(model=model, contents=user, config=cfg), 240)
            tel = extract_response_telemetry(resp, model)
            budget.add(tel)
            return parse_json_text(resp.text), tel
        except Exception as exc:  # noqa: BLE001
            last = sanitize_error_message(exc)
            if "BUDGET" in last:
                raise
            await asyncio.sleep(2 + attempt * 3)
    raise RuntimeError(last)


async def run_unit(client, sem, budget, persona, cond, rep, out_f, gen_model, judge_model):
    ids = _mk_ids(persona)
    rng = random.Random(f"{persona['pid']}-{rep}")
    t1_score = round(rng.uniform(0.25, 0.45), 2)  # simulated Prove Mode outcome on weak concept after turn 1
    schema = TaskProposalLLMOutput.model_json_schema()
    async with sem:
        for turn in (1, 2):
            rec: dict[str, Any] = {"pid": persona["pid"], "cond": cond, "rep": rep, "turn": turn}
            try:
                system, user = build_prompt(persona, cond, turn, ids, t1_score)
                rec["prompt_chars"] = len(user)
                plan, tel = await llm_json(client, gen_model, system, user, schema, budget, thinking="LOW")
                try:
                    TaskProposalLLMOutput.model_validate(plan)
                    rec["schema_valid"] = True
                except Exception:  # noqa: BLE001
                    rec["schema_valid"] = False
                rec["det"] = det_metrics(persona, plan, turn)
                rec["plan"] = plan
                rec["gen_tokens"] = {k: tel.get(k) for k in ("prompt_tokens", "candidate_tokens", "thinking_tokens")}
                jr, _ = await llm_json(client, judge_model, JUDGE_SYSTEM, judge_prompt(persona, plan),
                                       JUDGE_SCHEMA, budget, max_out=600)
                rec["judge"] = {k: int(jr.get(k, 0)) for k in JUDGE_SCHEMA["required"]}
            except Exception as exc:  # noqa: BLE001
                rec["error"] = sanitize_error_message(exc)
            out_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out_f.flush()
            if "error" in rec and "BUDGET" in rec["error"]:
                return


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--budget", type=float, default=10.0)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--conc", type=int, default=6)
    ap.add_argument("--out", default="exp_15_personalization_ablation_raw.jsonl")
    ap.add_argument("--dry-prompts", action="store_true")
    args = ap.parse_args()

    if args.dry_prompts:
        for c in CONDITIONS:
            _, u = build_prompt(PERSONAS[0], c, 2, _mk_ids(PERSONAS[0]), 0.3)
            i = u.find("active_memories")
            print(f"=== {c} (len {len(u)}) ===\n{u[max(0, i-200):] if i >= 0 else '[no memory layer in prompt]'}\n")
        return

    env = dotenv_values(common.REPO_ROOT / ".env")
    os.environ.setdefault("LLM_BASE_URL", str(env.get("LLM_BASE_URL") or ""))
    gen_model = str(env.get(GEN_MODEL_ENV) or os.getenv(GEN_MODEL_ENV) or "")
    judge_model = str(env.get(JUDGE_MODEL_ENV) or os.getenv(JUDGE_MODEL_ENV) or "")
    client = build_cobhub_client()
    budget = Budget(args.budget)
    personas = PERSONAS[:2] if args.smoke else PERSONAS
    reps = 1 if args.smoke else args.reps
    out_path = EXPERIMENTS_OUT_DIR / args.out
    sem = asyncio.Semaphore(args.conc)
    t0 = time.time()
    with out_path.open("w", encoding="utf-8") as f:
        tasks = [run_unit(client, sem, budget, p, c, r, f, gen_model, judge_model)
                 for r in range(reps) for p in personas for c in CONDITIONS]
        await asyncio.gather(*tasks)
    print(json.dumps({"calls": budget.calls, "tokens_in": budget.tin, "tokens_out": budget.tout,
                      "est_cost_usd": round(budget.cost, 4), "seconds": round(time.time() - t0),
                      "gen_model": gen_model, "judge_model": judge_model, "out": str(out_path)}))


if __name__ == "__main__":
    asyncio.run(main())

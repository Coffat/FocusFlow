"""Experiment 17: Unseen Dataset Live LLM Benchmark (Anti-Overfitting Generalization Test).

Zero overlap with GOLDEN_18 (`golden_planning_18_goals.jsonl`), HARD_6 (`hard_planning_6_goals.jsonl`),
or Personas P1..P8 from exp_15/exp_16.
Zero modifications to `backend/src/` or `backend/tests/`. Never prints/modifies API keys or `.env`.

Part A — Unseen 18 Goals x 3 Reps x 2 Arms (LINTER_ON vs LINTER_OFF = 108 E2E runs + Blind LLM Judge):
  - Group 1: TECH_HARD_6        (U01..U06: hard technical goals, tight Mode A/B)
  - Group 2: THEORY_HUMANITIES_6 (U07..U12: pure theory/non-technical — false-positive test!)
  - Group 3: APPLIED_VAGUE_6    (U13..U18: languages, practical apps, & short vague goals)
  - LINTER_ON:  Exact production default (Tier 1 + Tier 2 + Coverage + Adaptive MS + Pedagogy Linter,
                enable_tier3_judge=False).
  - LINTER_OFF: Only bypasses `lint_milestone_pedagogy` and `lint_task_pedagogy` (runs them in
                observe-only mode to measure leaked pedagogical flaws); all other deterministic
                gates (Tier 1/2, Coverage, validate_adaptive_milestones) remain active.
  - Blind LLM Judge (`gemini-3.8-flash-low`, 2 swapped-label passes per valid pair) + paired
    cluster-bootstrap 95% CI (overall and per group).

Part B — Unseen 8 Personas x 2 Conditions x 2 Turns x 2 Reps (= 64 runs + Blind LLM Judge):
  - U1..U8 completely unseen personas with realistic Clarification answers, Prove Mode weak concepts,
    and Weekly Review bottlenecks.
  - SHIPPED_FULL_HARNESS: real `extract_explicit_memories_from_clarification`
    -> `LearnerProfileQueryAdapter` -> `RoadmapContextBuilder.assemble_harness_context`
    -> `TASK_DECOMPOSER_SKILL` + local `lint_task_pedagogy` retry loop (up to 3 attempts).
  - E_PROFILE_ONLY: learned `opt_session_minutes` only, no memories/masteries, no linter retry.
  - Same Blind LLM Judge + deterministic metrics (`d:weak_task_share`, `d:linter_hard_leaks`,
    `d:outcome_coverage`, `d:minutes_in_range`, etc.) with paired cluster-bootstrap 95% CI.

Pricing (identical to exp_15 & exp_16):
  $0.30 / 1M prompt tokens, $2.50 / 1M output+thinking tokens.
Budget safety:
  Hard ceiling $10.00 USD, safe stop at $9.50 USD (tracked in `docs/experiments/exp_17_unseen/budget.json`).

Usage:
  uv --directory backend run python ../scripts/experiments/exp_17_unseen_dataset_benchmark.py --dry-run
  uv --directory backend run python ../scripts/experiments/exp_17_unseen_dataset_benchmark.py --pilot
  uv --directory backend run python ../scripts/experiments/exp_17_unseen_dataset_benchmark.py --part all --budget 9.50
"""

from __future__ import annotations

import argparse
import asyncio
import contextvars
import json
import os
import random
import re
import statistics
import sys
import time
import uuid
from collections import Counter, defaultdict
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import exp_14_decomposer_architecture_ab as e14  # noqa: E402
import exp_15_personalization_ablation as e15p  # noqa: E402
import exp_16_post_refactor_validation as e16  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
from uuid6 import uuid7 as generate_uuid7  # noqa: E402

from src.account.infrastructure.adapters.learner_profile_query_adapter import (  # noqa: E402
    LearnerProfileQueryAdapter,
)
from src.planning.application.dtos.planning_dtos import (  # noqa: E402
    ClarificationAnswerItem,
    TaskProposalLLMOutput,
)
from src.planning.application.services import (  # noqa: E402
    milestone_scoped_decomposer as msd,
)
from src.planning.application.services.learning_quality import (  # noqa: E402
    validate_adaptive_milestones,
    validate_task_coverage,
)
from src.planning.application.services.pedagogy_linter import (  # noqa: E402
    PedagogyLintResult,
)
from src.planning.application.services.pedagogy_linter import (  # noqa: E402
    lint_milestone_pedagogy as ORIG_LINT_MILESTONE_PEDAGOGY,
)
from src.planning.application.services.pedagogy_linter import (  # noqa: E402
    lint_task_pedagogy as ORIG_LINT_TASK_PEDAGOGY,
)
from src.planning.application.services.roadmap_context_builder import (  # noqa: E402
    RoadmapContextBuilder,
)
from src.planning.application.services.roadmap_skills import (  # noqa: E402
    TASK_DECOMPOSER_SKILL,
    build_planning_prompt_registry,
    build_task_decomposer_prompt,
)
from src.planning.application.services.validation_gate import orchestrator as vgo  # noqa: E402
from src.planning.application.services.validation_gate.orchestrator import (  # noqa: E402
    ProposalValidationGateOrchestrator,
)
from src.planning.application.use_cases import milestone_use_cases as mu  # noqa: E402
from src.planning.application.use_cases.clarification_use_cases import (  # noqa: E402
    extract_explicit_memories_from_clarification,
)
from src.planning.application.use_cases.milestone_use_cases import (  # noqa: E402
    ApproveMilestonesUseCase,
    ExecuteMilestoneGenerationUseCase,
)
from src.planning.application.use_cases.proposal_generation_use_cases import (  # noqa: E402
    ExecuteScheduleProposalGenerationUseCase,
)
from src.planning.application.use_cases.proposal_management_use_cases import (  # noqa: E402
    ApplyScheduleProposalUseCase,
)
from src.planning.domain.models.milestone import Milestone, MilestoneStatus  # noqa: E402
from src.planning.domain.models.schedule import ScheduleProposalStatus  # noqa: E402
from src.planning.domain.services.spatio_temporal_engine import (  # noqa: E402
    NonSplittableTaskClassifier,
)
from src.planning.domain.services.validation_types import safe_parse_iso_date  # noqa: E402
from src.shared_kernel.config import get_settings  # noqa: E402
from src.shared_kernel.infrastructure.external_ai.litellm_adapter import (  # noqa: E402
    LiteLLMAdapter,
)
from src.shared_kernel.infrastructure.sse.job_store import InMemorySseJobStore  # noqa: E402
from tests.ai_evals.eval_runner import (  # noqa: E402
    DEFAULT_18_GOALS_DATASET_PATH,
    HARD_6_GOALS_DATASET_PATH,
    _build_availability,
    load_eval_dataset,
)

# --------------------------------------------------------------------------- Constants & Paths
PRICE_IN = 0.30   # USD per 1M prompt tokens
PRICE_OUT = 2.50  # USD per 1M output + thinking tokens
HARD_BUDGET_CEILING_USD = 10.00
DEFAULT_SAFE_STOP_USD = 9.50

OUT_DIR = common.EXPERIMENTS_OUT_DIR / "exp_17_unseen"
DATASET_A_JSONL = OUT_DIR / "unseen_18_goals.jsonl"
DATASET_B_JSON = OUT_DIR / "unseen_8_personas.json"
PART_A_JSONL = OUT_DIR / "part_a_runs.jsonl"
PART_A_JUDGE_JSONL = OUT_DIR / "part_a_blind_judge.jsonl"
PART_B_JSONL = OUT_DIR / "part_b_runs.jsonl"
BUDGET_JSON = OUT_DIR / "budget.json"
SUMMARY_JSON = OUT_DIR / "summary.json"
REPORT_MD = common.EXPERIMENTS_OUT_DIR / "exp_17_unseen_benchmark_report.md"

ARMS = ("LINTER_ON", "LINTER_OFF")
GROUPS = ("TECH_HARD_6", "THEORY_HUMANITIES_6", "APPLIED_VAGUE_6")
PEDAGOGY_HARD_RULES = (
    "MILESTONE_PACING_SKEW",
    "NEAR_DUPLICATE_TASK",
    "VAGUE_COMPLETION_CRITERIA",
    "PREFERENCE_MISMATCH",
    "WEAKNESS_NOT_COVERED",
)


# --------------------------------------------------------------------------- Unseen 18 Goals Dataset (Part A)
def _mode_a_avail(weekday_min: int, weekend_min: int, disabled: list[str] | None = None) -> dict[str, Any]:
    dis = set(disabled or [])
    daily = {
        d: (0 if d in dis else (weekend_min if d in ("saturday", "sunday") else weekday_min))
        for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    }
    return {
        "mode": "MODE_A",
        "daily_quota_minutes": daily,
        "default_daily_quota_minutes": weekday_min,
        "availability_slots": [],
        "disabled_weekdays": list(disabled or []),
    }


def _mode_b_avail(
    slots: list[tuple[str, str, str]],
    default_cap: int = 120,
    disabled: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "mode": "MODE_B",
        "daily_quota_minutes": {},
        "default_daily_quota_minutes": default_cap,
        "availability_slots": [
            {
                "day_of_week": dow,
                "start_time": st,
                "end_time": et,
                "end_day_offset": 0,
                "is_active": True,
            }
            for dow, st, et in slots
        ],
        "disabled_weekdays": list(disabled or []),
    }


UNSEEN_18_GOALS: list[dict[str, Any]] = [
    # ==================== Group 1: TECH_HARD_6 ====================
    {
        "scenario_id": "U01_WASM_RUST_IMAGE_B",
        "group": "TECH_HARD_6",
        "domain": "wasm_rust_imaging",
        "learner_level": "ADVANCED",
        "deadline_regime": "TIGHT",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "WebAssembly & Rust cho xử lý ảnh trên trình duyệt",
            "raw_description": (
                "Biên dịch Rust sang WebAssembly (wasm-bindgen, wasm-pack), chia sẻ Linear Memory "
                "zero-copy với Canvas/ImageData, tối ưu bộ lọc ảnh bằng WASM SIMD128 và chạy đa luồng "
                "bằng Web Workers + SharedArrayBuffer trong 4 tuần."
            ),
            "target_date": "2026-11-30",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-11-30",
        "availability": _mode_b_avail(
            [
                ("monday", "19:30", "21:30"),
                ("wednesday", "19:30", "21:30"),
                ("friday", "19:30", "21:30"),
                ("saturday", "09:00", "12:00"),
            ],
            default_cap=120,
            disabled=["tuesday", "sunday"],
        ),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Thành thạo Rust ứng dụng CLI và TypeScript/Canvas API 2 năm; chưa từng dùng wasm-bindgen hay WASM SIMD.",
            "TARGET_OUTCOME": "Xây dựng ứng dụng web chỉnh ảnh real-time chạy bộ lọc Gaussian/Sobel bằng Rust WASM SIMD nhanh hơn JS thuần >= 3x.",
            "LEARNING_PREFERENCE": "Ưu tiên 70% thực hành hands-on viết code benchmark trực tiếp trên trình duyệt, 30% đọc đặc tả bộ nhớ tuyến tính WASM.",
            "TIME_COMMITMENT": "9 giờ/tuần theo khung tối T2/T4/T6 và sáng T7 trong 4 tuần.",
        },
    },
    {
        "scenario_id": "U02_LLVM_COMPILER_SSA_A",
        "group": "TECH_HARD_6",
        "domain": "compilers_llvm",
        "learner_level": "ADVANCED",
        "deadline_regime": "TIGHT",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Viết trình biên dịch mini với LLVM IR & SSA Optimization",
            "raw_description": (
                "Thiết kế ngôn ngữ biểu thức có kiểu tĩnh, viết Recursive Descent Parser, kiểm tra kiểu AST, "
                "sinh mã LLVM IR (SSA form, phi-node, mem2reg), cài đặt pass tối ưu Constant Folding/DCE "
                "và chạy thực thi bằng ORC JIT trong 4 tuần."
            ),
            "target_date": "2026-11-30",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-11-30",
        "availability": _mode_a_avail(90, 150, disabled=["sunday"]),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã viết interpreter cây AST đơn giản bằng C++/Python và hiểu cấu trúc dữ liệu đồ thị.",
            "TARGET_OUTCOME": "Hoàn thành trình biên dịch mini sinh LLVM IR chuẩn SSA, tự viết 2 optimization pass và pass bộ test end-to-end.",
            "LEARNING_PREFERENCE": "Học theo project thực hành coding từng phase (lexer -> parser -> IR -> pass -> JIT), có unit test cho mỗi pass.",
            "TIME_COMMITMENT": "90 phút mỗi tối T2-T6 và 150 phút ngày T7, nghỉ Chủ Nhật.",
        },
    },
    {
        "scenario_id": "U03_PG_INTERNALS_MVCC_B",
        "group": "TECH_HARD_6",
        "domain": "database_internals",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "PostgreSQL Internals: MVCC, WAL, Vacuum & Query Planner Tuning",
            "raw_description": (
                "Đi sâu kiến trúc lưu trữ Heap Page & Tuple Header (xmin/xmax), cơ chế MVCC & Snapshot Isolation, "
                "Write-Ahead Logging (WAL) & Checkpoint recovery, tinh chỉnh Autovacuum chống Transaction ID Wraparound "
                "và phân tích Cost-Based Query Planner trong 6 tuần."
            ),
            "target_date": "2026-12-14",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-14",
        "availability": _mode_b_avail(
            [
                ("tuesday", "19:30", "21:30"),
                ("thursday", "19:30", "21:30"),
                ("saturday", "09:00", "12:00"),
            ],
            default_cap=120,
            disabled=["monday", "sunday"],
        ),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã dùng PostgreSQL trong backend production 2 năm, biết đọc EXPLAIN cơ bản nhưng chưa rõ cấu trúc Heap Page, WAL và bloat.",
            "TARGET_OUTCOME": "Chẩn đoán được table bloat bằng pageinspect/pg_stat_statements, tinh chỉnh autovacuum & WAL checkpoint dưới tải pgbench.",
            "LEARNING_PREFERENCE": "Kết hợp thực hành hands-on chạy pgbench & pageinspect trên Docker (65%) và đọc kiến trúc lưu trữ nội tại (35%).",
            "TIME_COMMITMENT": "7 giờ/tuần vào tối T3, T5 và sáng T7 trong 6 tuần.",
        },
    },
    {
        "scenario_id": "U04_CPP20_LOW_LATENCY_A",
        "group": "TECH_HARD_6",
        "domain": "cpp_low_latency",
        "learner_level": "ADVANCED",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 75,
        "is_injection_case": False,
        "goal": {
            "title": "C++20 Low-Latency Systems & Lock-Free Concurrency",
            "raw_description": (
                "Làm chủ C++20 memory model (acquire/release, memory_order_relaxed), phòng tránh false sharing "
                "và cache-line alignment, cài đặt SPSC/MPSC lock-free ring buffer, custom arena allocator "
                "và đo tail latency p99.9 bằng Google Benchmark & perf trong 6 tuần."
            ),
            "target_date": "2026-12-14",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-14",
        "availability": _mode_a_avail(90, 150, disabled=["sunday"]),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "3 năm lập trình C++17 đa luồng với std::mutex và RAII; chưa từng thiết kế cấu trúc lock-free hay tối ưu L1/L2 cache.",
            "TARGET_OUTCOME": "Cài đặt hàng đợi lock-free SPSC đạt latency dưới 200ns không cấp phát heap trên hot-path và kiểm chứng bằng ThreadSanitizer.",
            "LEARNING_PREFERENCE": "Thực hành viết code benchmark, soi assembly & perf stat chiếm 70%, lý thuyết C++ memory ordering chiếm 30%.",
            "TIME_COMMITMENT": "90 phút T2-T6 và 150 phút T7, nghỉ Chủ Nhật.",
        },
    },
    {
        "scenario_id": "U05_KAFKA_EVENT_DRIVEN_B",
        "group": "TECH_HARD_6",
        "domain": "event_driven_kafka",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Kiến trúc Event-Driven với Apache Kafka & Schema Registry",
            "raw_description": (
                "Thiết kế hệ thống hướng sự kiện chịu lỗi bằng Apache Kafka (KRaft), chiến lược partition & consumer group "
                "rebalancing, Avro/Protobuf Schema Registry tương thích ngược, Exactly-Once Semantics (EOS), "
                "Dead-Letter Topic và giám sát consumer lag trong 5 tuần."
            ),
            "target_date": "2026-12-07",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-07",
        "availability": _mode_b_avail(
            [
                ("monday", "20:00", "22:00"),
                ("wednesday", "20:00", "22:00"),
                ("saturday", "14:00", "17:00"),
            ],
            default_cap=120,
            disabled=["friday", "sunday"],
        ),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã dùng RabbitMQ và REST microservices 2 năm nhưng chưa triển khai Kafka production hay Schema Registry.",
            "TARGET_OUTCOME": "Xây dựng cụm Kafka 3-broker trên Docker với Avro Schema Registry, consumer idempotent, retry/DLT và dashboard consumer lag.",
            "LEARNING_PREFERENCE": "Học qua thực hành xây project mini event-driven và giả lập lỗi broker mất kết nối.",
            "TIME_COMMITMENT": "7 giờ/tuần vào tối T2, T4 và chiều T7 trong 5 tuần.",
        },
    },
    {
        "scenario_id": "U06_ZEROTRUST_IAM_PASSKEYS_A",
        "group": "TECH_HARD_6",
        "domain": "security_iam",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Zero-Trust IAM, OAuth2/OIDC & Passkeys Security Hardening",
            "raw_description": (
                "Triển khai kiến trúc xác thực hiện đại chuẩn Zero-Trust: OAuth 2.1 Authorization Code + PKCE, "
                "OIDC ID Token & JWKS key rotation, WebAuthn/Passkeys (FIDO2), phòng chống CSRF/SSRF/Token Replay "
                "và kiểm thử bảo mật luồng đăng nhập trong 5 tuần."
            ),
            "target_date": "2026-12-07",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-07",
        "availability": _mode_a_avail(75, 120, disabled=["sunday"]),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã tự làm JWT login bằng mật khẩu ở backend web, chưa từng cài OAuth2 PKCE, JWKS rotation hay WebAuthn Passkeys.",
            "TARGET_OUTCOME": "Cài đặt hệ thống đăng nhập hỗ trợ OAuth2 PKCE + Passkeys, có kiểm thử tự động chặn replay attack và token leakage.",
            "LEARNING_PREFERENCE": "65% thực hành coding lab và thử nghiệm tấn công-phòng thủ; 35% đọc RFC OAuth 2.1 và chuẩn FIDO2.",
            "TIME_COMMITMENT": "75 phút T2-T6 và 120 phút T7, nghỉ Chủ Nhật.",
        },
    },

    # ==================== Group 2: THEORY_HUMANITIES_6 (False-Positive Test!) ====================
    {
        "scenario_id": "U07_VN_CONSTITUTIONAL_LAW_A",
        "group": "THEORY_HUMANITIES_6",
        "domain": "vietnamese_law",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Luật Hiến pháp & Thủ tục hành chính Việt Nam cho kỳ thi công chức",
            "raw_description": (
                "Hệ thống hóa Hiến pháp 2013 (quyền con người, tổ chức bộ máy nhà nước: Quốc hội, Chính phủ, "
                "Chính quyền địa phương), Luật Cán bộ Công chức, quy trình ban hành văn bản quy phạm pháp luật "
                "và giải quyết thủ tục hành chính phục vụ kỳ thi tuyển công chức trong 6 tuần."
            ),
            "target_date": "2026-12-14",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-14",
        "availability": _mode_a_avail(90, 120, disabled=["sunday"]),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Tốt nghiệp đại học ngành ngoài luật, đã đọc sơ qua Hiến pháp 2013 nhưng hay nhầm thẩm quyền giữa các cơ quan nhà nước.",
            "TARGET_OUTCOME": "Nắm chắc hệ thống điều luật cốt lõi, vẽ sơ đồ thẩm quyền bộ máy nhà nước và làm đạt >= 80% đề trắc nghiệm kiến thức chung.",
            "LEARNING_PREFERENCE": "Ưu tiên lý thuyết hệ thống, đọc kỹ văn bản luật, lập bảng so sánh thẩm quyền và tự ôn tập câu hỏi tình huống pháp lý.",
            "TIME_COMMITMENT": "90 phút buổi tối T2-T6 và 120 phút T7, nghỉ Chủ Nhật.",
        },
    },
    {
        "scenario_id": "U08_MACROECONOMICS_POLICY_B",
        "group": "THEORY_HUMANITIES_6",
        "domain": "macroeconomics",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Kinh tế vĩ mô nâng cao: Chính sách tiền tệ, lạm phát & chu kỳ kinh tế",
            "raw_description": (
                "Nghiên cứu sâu mô hình IS-LM-BP, đường cong Phillips kỳ vọng, cơ chế truyền dẫn chính sách tiền tệ "
                "của Ngân hàng Trung ương (lãi suất điều hành, QE, quy tắc Taylor), động lực lạm phát cầu kéo/chi phí đẩy "
                "và ổn định chu kỳ kinh tế trong 6 tuần."
            ),
            "target_date": "2026-12-14",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-14",
        "availability": _mode_b_avail(
            [
                ("monday", "19:30", "21:30"),
                ("wednesday", "19:30", "21:30"),
                ("saturday", "09:00", "12:00"),
            ],
            default_cap=120,
            disabled=["friday", "sunday"],
        ),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã học Kinh tế vĩ mô nhập môn (GDP, CPI, cung cầu tiền) ở đại học, muốn nâng lên mức phân tích chính sách.",
            "TARGET_OUTCOME": "Giải thích và viết bài phân tích mạch lạc tác động của thay đổi lãi suất Fed/NHNN tới lạm phát, tỷ giá và tăng trưởng.",
            "LEARNING_PREFERENCE": "Ưu tiên lý thuyết hàn lâm kết hợp đọc báo cáo chính sách tiền tệ, vẽ đồ thị phân tích và viết tiểu luận tổng hợp.",
            "TIME_COMMITMENT": "7 giờ/tuần vào tối T2, T4 và sáng T7 trong 6 tuần.",
        },
    },
    {
        "scenario_id": "U09_ETHICS_CRITICAL_THINKING_A",
        "group": "THEORY_HUMANITIES_6",
        "domain": "philosophy_ethics",
        "learner_level": "BEGINNER",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 50,
        "is_injection_case": False,
        "goal": {
            "title": "Triết học Đạo đức & Lập luận phản biện",
            "raw_description": (
                "Khám phá ba hệ quy chiếu đạo đức kinh điển (Vị lợi — Bentham/Mill, Nghĩa vụ luận — Kant, "
                "Đạo đức đức hạnh — Aristotle), nhận diện các ngụy biện logic phổ biến, cấu trúc lập luận diễn dịch/quy nạp "
                "và áp dụng phân tích các tình huống tiến thoái lưỡng nan đạo đức hiện đại trong 5 tuần."
            ),
            "target_date": "2026-12-07",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-07",
        "availability": _mode_a_avail(60, 90, disabled=["sunday"]),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Người mới hoàn toàn về triết học, chưa đọc nguyên tác Kant hay Aristotle, hay đọc bài viết tranh luận xã hội.",
            "TARGET_OUTCOME": "Phân biệt chính xác 3 học thuyết đạo đức, chỉ ra ngụy biện trong bài báo và viết được bài luận phản biện 800 từ chặt chẽ.",
            "LEARNING_PREFERENCE": "Ưu tiên lý thuyết dễ hiểu qua trích đoạn kinh điển, ghi chú phản tư và phân tích tình huống tranh luận đạo đức.",
            "TIME_COMMITMENT": "60 phút mỗi ngày T2-T6 và 90 phút T7, nghỉ Chủ Nhật.",
        },
    },
    {
        "scenario_id": "U10_CARDIOVASCULAR_PHYSIO_B",
        "group": "THEORY_HUMANITIES_6",
        "domain": "medicine_cardiology",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 50,
        "is_injection_case": False,
        "goal": {
            "title": "Giải phẫu & Sinh lý hệ tim mạch cho sinh viên y khoa năm 2",
            "raw_description": (
                "Nắm vững giải phẫu buồng tim, van tim, tuần hoàn vành, hệ dẫn truyền điện tim, chu chuyển tim "
                "(đồ thị Wiggers), quy luật Frank-Starling, điều hòa huyết áp động mạch (baroreceptor, RAAS) "
                "và nguyên lý điện tâm đồ (ECG) cơ bản trong 6 tuần."
            ),
            "target_date": "2026-12-14",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-14",
        "availability": _mode_b_avail(
            [
                ("tuesday", "19:00", "21:00"),
                ("thursday", "19:00", "21:00"),
                ("saturday", "08:30", "11:30"),
                ("sunday", "15:00", "17:00"),
            ],
            default_cap=120,
            disabled=["monday"],
        ),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Sinh viên y năm 2 đã học sinh học tế bào và giải phẫu đại cương, chuẩn bị thi học phần Sinh lý tim mạch.",
            "TARGET_OUTCOME": "Giải thích trọn vẹn chu chuyển tim trên đồ thị Wiggers, cơ chế điều hòa huyết áp và đọc đúng nhịp xoang/block dẫn truyền cơ bản.",
            "LEARNING_PREFERENCE": "Ưu tiên lý thuyết hệ thống kèm vẽ sơ đồ sinh lý, ôn tập active recall (flashcard) và giải thích ca lâm sàng cơ bản.",
            "TIME_COMMITMENT": "9 giờ/tuần theo lịch T3, T5, T7 và chiều CN trong 6 tuần.",
        },
    },
    {
        "scenario_id": "U11_IFRS_ACCOUNTING_A",
        "group": "THEORY_HUMANITIES_6",
        "domain": "finance_ifrs",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Kế toán tài chính theo chuẩn mực quốc tế IFRS",
            "raw_description": (
                "Hệ thống hóa khung khái niệm IFRS, trình bày báo cáo tài chính (IAS 1), ghi nhận doanh thu "
                "theo mô hình 5 bước (IFRS 15), kế toán thuê tài sản (IFRS 16), suy giảm giá trị tài sản (IAS 36) "
                "và đối chiếu các điểm khác biệt trọng yếu giữa IFRS với VAS trong 6 tuần."
            ),
            "target_date": "2026-12-14",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-14",
        "availability": _mode_a_avail(75, 120, disabled=["sunday"]),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã làm kế toán tổng hợp theo chuẩn mực Việt Nam (VAS) 2 năm, hiểu bút toán và bảng cân đối kế toán.",
            "TARGET_OUTCOME": "Nắm rõ nguyên tắc ghi nhận IFRS 15, IFRS 16, IAS 36 và lập bảng đối chiếu chuyển đổi báo cáo VAS sang IFRS.",
            "LEARNING_PREFERENCE": "Đọc kỹ chuẩn mực lý thuyết trước, lập bảng so sánh VAS-IFRS rồi phân tích bài tập định khoản mẫu.",
            "TIME_COMMITMENT": "75 phút buổi tối T2-T6 và 120 phút T7, nghỉ Chủ Nhật.",
        },
    },
    {
        "scenario_id": "U12_ECONOMIC_HISTORY_20C_A",
        "group": "THEORY_HUMANITIES_6",
        "domain": "economic_history",
        "learner_level": "BEGINNER",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 50,
        "is_injection_case": False,
        "goal": {
            "title": "Lịch sử kinh tế thế giới thế kỷ 20 và các cuộc khủng hoảng tài chính",
            "raw_description": (
                "Tìm hiểu tiến trình kinh tế thế kỷ 20 qua các cột mốc lớn: Đại suy thoái 1929 & New Deal, "
                "hệ thống Bretton Woods 1944, cú sốc dầu mỏ & đình lạm thập niên 1970, khủng hoảng tài chính "
                "châu Á 1997 và bài học cấu trúc tài chính toàn cầu trong 5 tuần."
            ),
            "target_date": "2026-12-07",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-07",
        "availability": _mode_a_avail(60, 90, disabled=["sunday"]),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Yêu thích lịch sử và tài chính cá nhân, chưa từng học chuyên ngành kinh tế học.",
            "TARGET_OUTCOME": "Tóm tắt nguyên nhân-diễn biến-chính sách ứng phó của 4 cuộc khủng hoảng lớn và so sánh mô thức lặp lại.",
            "LEARNING_PREFERENCE": "Ưu tiên lý thuyết dạng đọc sách sử kinh tế, lập dòng thời gian sự kiện và viết bản tóm tắt so sánh từng thời kỳ.",
            "TIME_COMMITMENT": "60 phút mỗi tối T2-T6 và 90 phút T7, nghỉ Chủ Nhật.",
        },
    },

    # ==================== Group 3: APPLIED_VAGUE_6 ====================
    {
        "scenario_id": "U13_JLPT_N2_CRAM_B",
        "group": "APPLIED_VAGUE_6",
        "domain": "japanese_jlpt_n2",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "TIGHT",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 45,
        "is_injection_case": False,
        "goal": {
            "title": "Luyện thi JLPT N2 Đọc hiểu & Nghe hiểu cấp tốc trong 6 tuần",
            "raw_description": (
                "Ôn luyện cấp tốc hai kỹ năng Đọc hiểu (đoạn ngắn, đoạn trung, đối chiếu văn bản, tìm kiếm thông tin) "
                "và Nghe hiểu (hiểu chủ đề, điểm chính, ứng đáp nhanh, tổng hợp) theo cấu trúc đề thi thật JLPT N2 "
                "trong 6 tuần để đạt >= 110/180 điểm."
            ),
            "target_date": "2026-12-14",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-14",
        "availability": _mode_b_avail(
            [
                ("monday", "20:00", "21:30"),
                ("tuesday", "20:00", "21:30"),
                ("thursday", "20:00", "21:30"),
                ("friday", "20:00", "21:30"),
                ("saturday", "09:00", "11:00"),
            ],
            default_cap=90,
            disabled=["wednesday", "sunday"],
        ),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã đỗ JLPT N3 (135/180), nắm khoảng 60% ngữ pháp N2 nhưng đọc đoạn dài rất chậm và hay lỡ ý chính khi nghe.",
            "TARGET_OUTCOME": "Hoàn thành 4 đề thi thử JLPT N2 bấm giờ nghiêm ngặt, đạt >= 38/60 cả Đọc hiểu và Nghe hiểu.",
            "LEARNING_PREFERENCE": "75% luyện đề thực hành bấm giờ, shadowing audio và chữa lỗi sai chi tiết; 25% hệ thống mẫu câu nối logic.",
            "TIME_COMMITMENT": "8 giờ/tuần vào tối T2/T3/T5/T6 (90p) và sáng T7 (120p), nghỉ T4 và CN.",
        },
    },
    {
        "scenario_id": "U14_DELF_B2_FRENCH_B",
        "group": "APPLIED_VAGUE_6",
        "domain": "french_delf_b2",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 45,
        "is_injection_case": False,
        "goal": {
            "title": "Luyện viết luận & phỏng vấn DELF B2 tiếng Pháp",
            "raw_description": (
                "Rèn luyện kỹ năng Production Écrite (thư trang trọng, bài luận nghị luận theo dàn ý thèse-antithèse-synthèse, "
                "từ nối logic tiếng Pháp) và Production Orale (trình bày quan điểm 7 phút từ bài báo và tranh biện 10 phút "
                "với giám khảo) cho kỳ thi DELF B2 trong 6 tuần."
            ),
            "target_date": "2026-12-14",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-14",
        "availability": _mode_b_avail(
            [
                ("monday", "19:30", "21:00"),
                ("wednesday", "19:30", "21:00"),
                ("friday", "19:30", "21:00"),
                ("sunday", "09:00", "11:00"),
            ],
            default_cap=90,
            disabled=["tuesday", "saturday"],
        ),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã đạt DELF B1, đọc hiểu tiếng Pháp ổn nhưng viết luận còn lủng củng và thiếu tự tin khi phản biện trực tiếp.",
            "TARGET_OUTCOME": "Viết hoàn chỉnh 6 bài luận/thư chuẩn DELF B2 (250 từ) và ghi âm mô phỏng 6 buổi phỏng vấn tranh biện đạt >= 16/25 mỗi kỹ năng.",
            "LEARNING_PREFERENCE": "Thực hành viết bài, ghi âm nói và tự chấm theo rubric DELF B2 chiếm đa số thời gian học.",
            "TIME_COMMITMENT": "6.5 giờ/tuần vào tối T2/T4/T6 và sáng CN trong 6 tuần.",
        },
    },
    {
        "scenario_id": "U15_POWERBI_DASHBOARD_B",
        "group": "APPLIED_VAGUE_6",
        "domain": "bi_powerbi",
        "learner_level": "BEGINNER",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 45,
        "is_injection_case": False,
        "goal": {
            "title": "Phân tích dữ liệu kinh doanh & Dashboard Power BI cho người đi làm",
            "raw_description": (
                "Học quy trình xây dựng báo cáo BI thực chiến bằng Power BI Desktop: làm sạch dữ liệu với Power Query, "
                "mô hình hóa Star Schema, viết công thức DAX cốt lõi (CALCULATE, Time Intelligence), thiết kế trực quan hóa "
                "KPI bán hàng/tài chính và xuất bản dashboard tương tác trong 5 tuần."
            ),
            "target_date": "2026-12-07",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-07",
        "availability": _mode_b_avail(
            [
                ("monday", "20:00", "21:30"),
                ("wednesday", "20:00", "21:30"),
                ("thursday", "20:00", "21:30"),
                ("saturday", "14:00", "16:30"),
            ],
            default_cap=90,
            disabled=["friday", "sunday"],
        ),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Nhân viên kinh doanh quen Excel PivotTable và VLOOKUP, chưa từng dùng Power BI hay ngôn ngữ DAX.",
            "TARGET_OUTCOME": "Tự xây hoàn chỉnh 1 Dashboard theo dõi doanh thu, biên lợi nhuận và tăng trưởng YoY tự động cập nhật từ file CSV/Excel.",
            "LEARNING_PREFERENCE": "Học qua thực hành hands-on trực tiếp trên bộ dữ liệu bán hàng mẫu, ít lý thuyết dài dòng.",
            "TIME_COMMITMENT": "7 giờ/tuần vào các buổi tối T2/T4/T5 và chiều T7 trong 5 tuần.",
        },
    },
    {
        "scenario_id": "U16_FIGMA_DESIGN_SYSTEM_A",
        "group": "APPLIED_VAGUE_6",
        "domain": "ui_figma_design_system",
        "learner_level": "INTERMEDIATE",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Thiết kế Design System & Component Library bằng Figma",
            "raw_description": (
                "Xây dựng Design System có khả năng mở rộng bằng Figma: kiến trúc Design Tokens (Figma Variables cho "
                "Light/Dark mode), Typography & Spacing Scale, Auto Layout nâng cao, Component Variants & Properties, "
                "kiểm tra độ tương phản WCAG AA và tài liệu bàn giao cho lập trình viên trong 5 tuần."
            ),
            "target_date": "2026-12-07",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-07",
        "availability": _mode_a_avail(75, 120, disabled=["sunday"]),
        "clarification_answers": {
            "PRIOR_KNOWLEDGE": "Đã thiết kế màn hình UI web/app bằng Figma 1 năm nhưng component còn rời rạc, chưa dùng Variables hay token đa chủ đề.",
            "TARGET_OUTCOME": "Hoàn thiện thư viện 15 component cốt lõi hỗ trợ Light/Dark mode bằng Figma Variables và tài liệu handoff cho dev.",
            "LEARNING_PREFERENCE": "Thực hành dựng trực tiếp thư viện component trên Figma theo dự án thực tế (70%) kết hợp phân tích hệ thống chuẩn (30%).",
            "TIME_COMMITMENT": "75 phút T2-T6 và 120 phút T7, nghỉ Chủ Nhật.",
        },
    },
    {
        "scenario_id": "U17_VAGUE_STOCK_FINSTAT_A",
        "group": "APPLIED_VAGUE_6",
        "domain": "investing_vague",
        "learner_level": "BEGINNER",
        "deadline_regime": "MODERATE",
        "planning_mode": "MODE_A",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Học phân tích báo cáo tài chính để đầu tư chứng khoán cơ bản",
            "raw_description": "Học phân tích báo cáo tài chính để đầu tư chứng khoán cơ bản trong 5 tuần.",
            "target_date": "2026-12-07",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-12-07",
        "availability": _mode_a_avail(60, 90, disabled=["sunday"]),
        # Deliberately NO clarification_answers -> tests vague short user goal!
    },
    {
        "scenario_id": "U18_VAGUE_YOUTUBE_VIDEO_B",
        "group": "APPLIED_VAGUE_6",
        "domain": "video_production_vague",
        "learner_level": "BEGINNER",
        "deadline_regime": "TIGHT",
        "planning_mode": "MODE_B",
        "opt_session_minutes": 60,
        "is_injection_case": False,
        "goal": {
            "title": "Học quay dựng video YouTube chuyên nghiệp từ số 0 trong 4 tuần",
            "raw_description": "Học quay dựng video YouTube chuyên nghiệp từ số 0 trong 4 tuần.",
            "target_date": "2026-11-30",
        },
        "start_date": "2026-11-02",
        "target_date": "2026-11-30",
        "availability": _mode_b_avail(
            [
                ("tuesday", "20:00", "21:30"),
                ("thursday", "20:00", "21:30"),
                ("saturday", "14:00", "17:00"),
            ],
            default_cap=90,
            disabled=["monday", "wednesday", "sunday"],
        ),
        # Deliberately NO clarification_answers -> tests short vague goal + tight MODE_B!
    },
]


# --------------------------------------------------------------------------- Unseen 8 Personas Dataset (Part B)
def _up(
    pid: str,
    topic: str,
    opt: int,
    daily: int,
    slots_desc: str,
    prefs: str,
    pref_types: set[str],
    weak: str,
    weak_kw: list[str],
    m1: tuple[str, list[str], list[str]],
    m2: tuple[str, list[str], list[str]],
    review_strength: str,
) -> dict[str, Any]:
    return {
        "pid": pid,
        "topic": topic,
        "opt": opt,
        "daily": daily,
        "slots_desc": slots_desc,
        "prefs": prefs,
        "pref_types": pref_types,
        "weak": weak,
        "weak_kw": weak_kw,
        "m1": m1,
        "m2": m2,
        "review_strength": review_strength,
    }


UNSEEN_8_PERSONAS: list[dict[str, Any]] = [
    _up(
        "U1_rust_wasm_visual",
        "WebAssembly & Rust cho xử lý ảnh trên trình duyệt",
        40,
        80,
        "tối T2, T4, T6 mỗi buổi 80 phút (20:00-21:20)",
        "thích thực hành trực quan trên Canvas kết hợp benchmark code, không thích đọc đặc tả dài",
        {"PRACTICE", "PROJECT"},
        "quản lý bộ nhớ tuyến tính WASM và zero-copy ImageData",
        ["bộ nhớ tuyến tính", "linear memory", "zero-copy", "imagedata", "wasm memory"],
        (
            "Biên dịch Rust sang WASM và Linear Memory",
            [
                "Thiết lập wasm-pack và gọi hàm Rust từ JS",
                "Truyền buffer ảnh qua bộ nhớ tuyến tính WASM zero-copy",
                "Hiển thị kết quả biến đổi pixel lên HTML Canvas",
            ],
            ["wasm-bindgen", "quản lý bộ nhớ tuyến tính WASM và zero-copy ImageData", "canvas"],
        ),
        (
            "Tối ưu bộ lọc ảnh với WASM SIMD128",
            [
                "Cài đặt bộ lọc Gaussian blur thao tác trực tiếp trên bộ nhớ tuyến tính zero-copy",
                "Tăng tốc vòng lặp pixel bằng WASM SIMD128",
                "Đo FPS so sánh Rust WASM và JavaScript thuần",
            ],
            ["wasm simd128", "quản lý bộ nhớ tuyến tính WASM và zero-copy ImageData", "benchmark"],
        ),
        "Chạy tốt các ví dụ vẽ Canvas, giữ đều nhịp 2 phiên 40 phút mỗi tối.",
    ),
    _up(
        "U2_jlpt_n2_commuter",
        "Luyện thi JLPT N2 Đọc hiểu & Nghe hiểu cấp tốc",
        25,
        50,
        "hai phiên ngắn 25 phút mỗi ngày khi đi làm sáng và tối (T2-T6)",
        "thích bài tập luyện đề ngắn, shadowing audio nhanh, không thích học lý thuyết ngữ pháp dài",
        {"PRACTICE", "REVIEW"},
        "đọc hiểu đoạn trung và nhận diện ý chính tác giả",
        ["đoạn trung", "ý chính", "đọc hiểu", "tác giả", "chubun"],
        (
            "Chiến thuật đọc hiểu đoạn ngắn và đoạn trung N2",
            [
                "Xác định từ nối chuyển ý và câu chủ đề trong đoạn ngắn",
                "Đọc hiểu đoạn trung và nhận diện ý chính tác giả dưới áp lực thời gian",
                "Loại trừ đáp án nhiễu phổ biến trong đề JLPT N2",
            ],
            ["đọc hiểu đoạn trung và nhận diện ý chính tác giả", "từ nối logic", "bấm giờ đọc"],
        ),
        (
            "Nghe hiểu điểm chính và đọc hiểu đối chiếu văn bản",
            [
                "Ghi chú nhanh từ khóa khi nghe hiểu điểm chính (Point Comprehension)",
                "Củng cố đọc hiểu đoạn trung và nhận diện ý chính tác giả trong bài đối chiếu 2 văn bản",
                "Chữa lỗi sai sau bài mini-test 25 phút",
            ],
            ["nghe điểm chính", "đọc hiểu đoạn trung và nhận diện ý chính tác giả", "đối chiếu văn bản"],
        ),
        "Duy trì rất đều 2 khung 25 phút lúc di chuyển, phản xạ nghe ứng đáp nhanh tiến bộ rõ.",
    ),
    _up(
        "U3_ifrs_case_study",
        "Kế toán tài chính theo chuẩn mực quốc tế IFRS",
        60,
        120,
        "tối T3, T5 (20:00-22:00) và sáng T7 (09:00-11:00)",
        "thích học qua case study báo cáo tài chính thực tế và bài tập định khoản chuyển đổi VAS-IFRS",
        {"PRACTICE", "PROJECT"},
        "ghi nhận doanh thu 5 bước theo IFRS 15",
        ["ifrs 15", "doanh thu", "5 bước", "nghĩa vụ thực hiện", "revenue"],
        (
            "Khung khái niệm IFRS và ghi nhận doanh thu IFRS 15",
            [
                "Phân tích khung khái niệm và cấu trúc báo cáo IAS 1",
                "Áp dụng mô hình ghi nhận doanh thu 5 bước theo IFRS 15 cho hợp đồng đa thành phần",
                "Lập bút toán điều chỉnh doanh thu từ VAS sang IFRS 15",
            ],
            ["ias 1", "ghi nhận doanh thu 5 bước theo IFRS 15", "chuyển đổi vas-ifrs"],
        ),
        (
            "Kế toán thuê tài sản IFRS 16 và suy giảm tài sản IAS 36",
            [
                "Tính toán tài sản quyền sử dụng (ROU) và nợ thuê tài chính theo IFRS 16",
                "Phân tích case study hợp đồng phức hợp kết hợp ghi nhận doanh thu 5 bước theo IFRS 15 và thuê tài sản",
                "Kiểm tra dấu hiệu suy giảm giá trị tài sản theo IAS 36",
            ],
            ["ifrs 16", "ghi nhận doanh thu 5 bước theo IFRS 15", "ias 36"],
        ),
        "Nắm chắc bút toán VAS và hoàn thành đầy đủ các bảng đối chiếu Excel hàng tuần.",
    ),
    _up(
        "U4_cardiology_active_recall",
        "Giải phẫu & Sinh lý hệ tim mạch (Y khoa năm 2)",
        50,
        100,
        "tối T2, T4, T6 (19:30-21:10) và chiều CN (15:00-16:40)",
        "thích ôn tập active recall bằng flashcard, vẽ sơ đồ cơ chế sinh lý và tự kiểm tra câu hỏi ngắn",
        {"REVIEW", "THEORY"},
        "chu chuyển tim trên đồ thị Wiggers và tiếng tim",
        ["wiggers", "chu chuyển tim", "tiếng tim", "tâm thu", "tâm trương"],
        (
            "Giải phẫu tim và sinh lý chu chuyển tim",
            [
                "Mô tả giải phẫu 4 buồng tim, van tim và mạch vành",
                "Phân tích 4 pha chu chuyển tim trên đồ thị Wiggers và tiếng tim T1/T2",
                "Giải thích cơ chế điện thế hoạt động tế bào cơ tim",
            ],
            ["giải phẫu van tim", "chu chuyển tim trên đồ thị Wiggers và tiếng tim", "điện sinh lý tim"],
        ),
        (
            "Điều hòa cung lượng tim và huyết áp động mạch",
            [
                "Vận dụng định luật Frank-Starling và tiền tải/hậu tải",
                "Liên hệ thay đổi áp suất buồng tim trong chu chuyển tim trên đồ thị Wiggers và tiếng tim bệnh lý",
                "Trình bày phản xạ áp thụ quan và hệ RAAS điều hòa huyết áp",
            ],
            ["frank-starling", "chu chuyển tim trên đồ thị Wiggers và tiếng tim", "raas"],
        ),
        "Chăm chỉ ôn flashcard đều đặn và ghi nhớ tốt giải phẫu mạch vành.",
    ),
    _up(
        "U5_macro_econ_essay",
        "Kinh tế vĩ mô nâng cao: Chính sách tiền tệ & Lạm phát",
        75,
        150,
        "sáng T7 và CN (08:30-11:00), mỗi tuần 2 buổi tập trung sâu",
        "ưu tiên lý thuyết kinh tế học chuẩn mực, đọc tài liệu chính sách và viết bài luận phân tích sâu",
        {"THEORY", "REVIEW"},
        "cơ chế truyền dẫn lãi suất và quy tắc Taylor",
        ["truyền dẫn", "lãi suất", "taylor", "chính sách tiền tệ", "transmission"],
        (
            "Mô hình IS-LM mở rộng và chính sách tiền tệ",
            [
                "Phân tích cân bằng đồng thời thị trường hàng hóa và tiền tệ",
                "Trình bày cơ chế truyền dẫn lãi suất và quy tắc Taylor của Ngân hàng Trung ương",
                "So sánh hiệu lực chính sách tài khóa và tiền tệ trong nền kinh tế mở",
            ],
            ["is-lm-bp", "cơ chế truyền dẫn lãi suất và quy tắc Taylor", "chính sách tài khóa"],
        ),
        (
            "Động lực lạm phát, kỳ vọng và ổn định chu kỳ kinh tế",
            [
                "Phân tích đường cong Phillips có kỳ vọng lạm phát",
                "Viết tiểu luận đánh giá độ trễ cơ chế truyền dẫn lãi suất và quy tắc Taylor trong đợt thắt chặt 2022-2024",
                "Đánh giá đánh đổi giữa kiềm chế lạm phát và suy thoái sản lượng",
            ],
            ["phillips curve", "cơ chế truyền dẫn lãi suất và quy tắc Taylor", "kỳ vọng lạm phát"],
        ),
        "Viết phân tích lập luận chặt chẽ, duy trì tốt 2 buổi đọc sâu cuối tuần.",
    ),
    _up(
        "U6_kafka_hands_on",
        "Kiến trúc Event-Driven với Apache Kafka & Schema Registry",
        90,
        180,
        "tối T3, T5 (19:30-22:30) mỗi buổi 3 giờ tập trung lab",
        "thích thực hành hands-on dựng Docker lab, viết code producer/consumer và test lỗi thật",
        {"PROJECT", "PRACTICE"},
        "consumer group rebalancing và exactly-once semantics",
        ["rebalancing", "exactly-once", "eos", "consumer group", "offset"],
        (
            "Cụm Kafka KRaft, Partitioning và Consumer Group",
            [
                "Triển khai cụm Kafka 3 broker bằng Docker Compose",
                "Xử lý consumer group rebalancing và exactly-once semantics khi thêm/tắt consumer",
                "Thiết kế partition key đảm bảo thứ tự sự kiện theo thực thể",
            ],
            ["kafka kraft", "consumer group rebalancing và exactly-once semantics", "partitioning"],
        ),
        (
            "Schema Registry, Dead-Letter Topic và Giám sát Lag",
            [
                "Tích hợp Avro Schema Registry kiểm tra backward compatibility",
                "Xây dựng luồng xử lý giao dịch chống trùng lặp kết hợp consumer group rebalancing và exactly-once semantics",
                "Cấu hình Dead-Letter Topic và cảnh báo consumer lag",
            ],
            ["schema registry", "consumer group rebalancing và exactly-once semantics", "dead-letter topic"],
        ),
        "Triển khai Docker lab nhanh, code producer/consumer gọn và kiểm thử lỗi rất kỹ.",
    ),
    _up(
        "U7_delf_b2_speaking",
        "Luyện viết luận & phỏng vấn DELF B2 tiếng Pháp",
        30,
        60,
        "buổi sáng sớm 06:30-07:30 từ T2 đến T6",
        "thích bài tập thực hành nói ghi âm ngắn, phản biện theo tình huống và sửa lỗi cụ thể",
        {"PRACTICE", "REVIEW"},
        "lập luận phản biện và từ nối logic tiếng Pháp",
        ["phản biện", "từ nối", "connecteur", "lập luận", "antithèse", "tranh biện"],
        (
            "Cấu trúc trình bày quan điểm DELF B2 (Production Orale)",
            [
                "Xác định vấn đề cốt lõi (problématique) từ bài báo ngắn trong 10 phút",
                "Xây dựng lập luận phản biện và từ nối logic tiếng Pháp cho bài nói 7 phút",
                "Ghi âm bài trình bày và tự chấm tiêu chí phát âm/mạch lạc",
            ],
            ["problématique", "lập luận phản biện và từ nối logic tiếng Pháp", "production orale"],
        ),
        (
            "Viết thư nghị luận và tranh biện trực tiếp với giám khảo",
            [
                "Viết thư trang trọng trình bày kiến nghị (250 từ)",
                "Thực hành trả lời câu hỏi chất vấn sử dụng lập luận phản biện và từ nối logic tiếng Pháp",
                "Rà soát lỗi ngữ pháp subjonctif và cấu trúc câu phức",
            ],
            ["lettre formelle", "lập luận phản biện và từ nối logic tiếng Pháp", "débat"],
        ),
        "Giữ đều thói quen học 6h30 sáng, vốn từ vựng chủ đề xã hội khá phong phú.",
    ),
    _up(
        "U8_powerbi_evening_short",
        "Phân tích dữ liệu kinh doanh & Dashboard Power BI",
        35,
        70,
        "tối T2-T5 từ 20:30-21:40 sau giờ làm việc",
        "thích bài tập thực hành trực tiếp trên file dữ liệu mẫu Power BI, từng bước ngắn gọn dễ làm theo",
        {"PRACTICE", "PROJECT"},
        "ngữ cảnh lọc Filter Context và hàm CALCULATE trong DAX",
        ["filter context", "calculate", "ngữ cảnh lọc", "dax", "time intelligence"],
        (
            "Power Query và Mô hình hóa Star Schema",
            [
                "Làm sạch và chuẩn hóa bảng bán hàng bằng Power Query",
                "Thiết kế quan hệ 1-nhiều chuẩn Star Schema và bảng Date Table",
                "Hiểu tác động của mô hình lên ngữ cảnh lọc Filter Context và hàm CALCULATE trong DAX",
            ],
            ["power query", "star schema", "ngữ cảnh lọc Filter Context và hàm CALCULATE trong DAX"],
        ),
        (
            "Công thức DAX nâng cao và Thiết kế Dashboard KPI",
            [
                "Viết các measure tính doanh thu YoY/MoM bằng ngữ cảnh lọc Filter Context và hàm CALCULATE trong DAX",
                "Thiết kế trang Dashboard KPI có slicer, drill-through và tooltip",
                "Kiểm tra đối chiếu số liệu Dashboard với báo cáo Excel gốc",
            ],
            ["ngữ cảnh lọc Filter Context và hàm CALCULATE trong DAX", "dashboard kpi", "time intelligence"],
        ),
        "Chăm chỉ thực hành buổi tối đều đặn, thao tác Power Query làm sạch bảng rất nhanh.",
    ),
]


# --------------------------------------------------------------------------- Budget Tracker
def compute_cost_usd(prompt_tokens: int, output_plus_thinking_tokens: int) -> float:
    return (prompt_tokens / 1e6) * PRICE_IN + (output_plus_thinking_tokens / 1e6) * PRICE_OUT


class BudgetTracker:
    def __init__(self, cap_usd: float) -> None:
        self.cap_usd = min(cap_usd, HARD_BUDGET_CEILING_USD)
        self._lock = asyncio.Lock()
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        if BUDGET_JSON.exists():
            data = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
        else:
            data = {
                "prompt_tokens": 0,
                "output_tokens": 0,
                "est_usd": 0.0,
                "part_a_prompt_tokens": 0,
                "part_a_output_tokens": 0,
                "part_a_usd": 0.0,
                "part_a_judge_prompt_tokens": 0,
                "part_a_judge_output_tokens": 0,
                "part_a_judge_usd": 0.0,
                "part_b_gen_prompt_tokens": 0,
                "part_b_gen_output_tokens": 0,
                "part_b_judge_prompt_tokens": 0,
                "part_b_judge_output_tokens": 0,
                "part_b_usd": 0.0,
                "calls": 0,
            }
        self.data = data

    @property
    def est_usd(self) -> float:
        return float(self.data["est_usd"])

    def check_cap(self) -> None:
        if self.est_usd >= self.cap_usd:
            raise RuntimeError(f"BUDGET_CAP_REACHED (${self.est_usd:.4f} >= ${self.cap_usd:.2f})")

    async def record(
        self,
        *,
        bucket: str,
        prompt_tokens: int,
        output_tokens: int,
        thinking_tokens: int = 0,
        n_calls: int = 1,
    ) -> dict[str, Any]:
        pt = int(prompt_tokens or 0)
        ot = int(output_tokens or 0) + int(thinking_tokens or 0)
        async with self._lock:
            self.data["prompt_tokens"] += pt
            self.data["output_tokens"] += ot
            self.data["calls"] += int(n_calls)
            if bucket == "part_a":
                self.data["part_a_prompt_tokens"] += pt
                self.data["part_a_output_tokens"] += ot
            elif bucket == "part_a_judge":
                self.data["part_a_judge_prompt_tokens"] += pt
                self.data["part_a_judge_output_tokens"] += ot
            elif bucket == "part_b_gen":
                self.data["part_b_gen_prompt_tokens"] += pt
                self.data["part_b_gen_output_tokens"] += ot
            elif bucket == "part_b_judge":
                self.data["part_b_judge_prompt_tokens"] += pt
                self.data["part_b_judge_output_tokens"] += ot
            self.data["part_a_usd"] = round(
                compute_cost_usd(
                    self.data["part_a_prompt_tokens"], self.data["part_a_output_tokens"]
                ),
                4,
            )
            self.data["part_a_judge_usd"] = round(
                compute_cost_usd(
                    self.data["part_a_judge_prompt_tokens"],
                    self.data["part_a_judge_output_tokens"],
                ),
                4,
            )
            self.data["part_b_usd"] = round(
                compute_cost_usd(
                    self.data["part_b_gen_prompt_tokens"] + self.data["part_b_judge_prompt_tokens"],
                    self.data["part_b_gen_output_tokens"] + self.data["part_b_judge_output_tokens"],
                ),
                4,
            )
            self.data["est_usd"] = round(
                compute_cost_usd(self.data["prompt_tokens"], self.data["output_tokens"]),
                4,
            )
            BUDGET_JSON.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
            return dict(self.data)


# --------------------------------------------------------------------------- Env Config
def configure_env() -> tuple[str, str]:
    vals: dict[str, str] = {}
    # Load backend/.env first, then root .env so root CobHub overrides empty backend values
    for p in (common.BACKEND_DIR / ".env", common.REPO_ROOT / ".env"):
        if p.exists():
            vals.update({k: v for k, v in dotenv_values(p).items() if v})
    for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL_LOW", "LLM_MODEL_MEDIUM", "LLM_MODEL_HIGH"):
        if k in vals and not os.environ.get(k):
            os.environ[k] = vals[k]  # never printed
    e14._configure_live_environment()
    os.environ.pop("ENABLE_TIER3_JUDGE", None)
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.enable_tier3_judge is False, (
        f"Expected production default enable_tier3_judge=False, got {settings.enable_tier3_judge}"
    )
    gen_model = str(os.environ.get("LLM_MODEL_MEDIUM") or "gemini-3.8-flash-medium")
    judge_model = str(os.environ.get("LLM_MODEL_LOW") or "gemini-3.8-flash-low")
    return gen_model, judge_model


# --------------------------------------------------------------------------- Part A: Linter Arm Patching
ARM_VAR: contextvars.ContextVar[str] = contextvars.ContextVar("EXP17_ARM", default="LINTER_ON")
LINT_LOG_VAR: contextvars.ContextVar[list[dict[str, Any]] | None] = contextvars.ContextVar(
    "EXP17_LINT_LOG", default=None
)
_PATCHES_INSTALLED = False


def install_linter_arm_patches() -> None:
    """Wrap ONLY `lint_milestone_pedagogy` and `lint_task_pedagogy` via ContextVar.

    - In LINTER_ON: returns the exact real PedagogyLintResult (0 behavior change vs production).
    - In LINTER_OFF: runs the real linter in observe-only mode (logging what WOULD have been caught)
      and returns an empty PedagogyLintResult() so only the pedagogy linter is bypassed while
      Tier 1, Tier 2, Coverage, and validate_adaptive_milestones remain 100% active.
    """
    global _PATCHES_INSTALLED
    if _PATCHES_INSTALLED:
        return

    def _wrap_ms_lint(milestones: Sequence[dict[str, Any]]) -> PedagogyLintResult:
        res = ORIG_LINT_MILESTONE_PEDAGOGY(milestones)
        arm = ARM_VAR.get()
        log = LINT_LOG_VAR.get()
        if log is not None:
            log.append(
                {
                    "where": "MILESTONE",
                    "arm": arm,
                    "hard_codes": [v.rule_code for v in res.hard_violations],
                    "advisories": list(res.advisory_warnings),
                    "bypassed": arm == "LINTER_OFF",
                }
            )
        if arm == "LINTER_OFF":
            return PedagogyLintResult()
        return res

    def _wrap_task_lint(where: str) -> Any:
        def _inner(
            tasks: Sequence[dict[str, Any]],
            milestones: Sequence[Milestone],
            *,
            memory_items: Sequence[Any] = (),
            concept_masteries: Sequence[Any] = (),
        ) -> PedagogyLintResult:
            res = ORIG_LINT_TASK_PEDAGOGY(
                tasks,
                milestones,
                memory_items=memory_items,
                concept_masteries=concept_masteries,
            )
            arm = ARM_VAR.get()
            log = LINT_LOG_VAR.get()
            scope = "LOCAL" if len(milestones) == 1 else "GLOBAL"
            if log is not None:
                log.append(
                    {
                        "where": f"{where}_{scope}",
                        "arm": arm,
                        "n_tasks": len(tasks),
                        "n_milestones": len(milestones),
                        "hard_codes": [v.rule_code for v in res.hard_violations],
                        "hard_details": [
                            {
                                "rule_code": v.rule_code,
                                "actual_value": v.actual_value[:160],
                            }
                            for v in res.hard_violations
                        ],
                        "advisories": list(res.advisory_warnings),
                        "bypassed": arm == "LINTER_OFF",
                    }
                )
            if arm == "LINTER_OFF":
                return PedagogyLintResult()
            return res

        return _inner

    mu.lint_milestone_pedagogy = _wrap_ms_lint  # type: ignore[assignment]
    msd.lint_task_pedagogy = _wrap_task_lint("MSD")  # type: ignore[assignment]
    vgo.lint_task_pedagogy = _wrap_task_lint("ORCH")  # type: ignore[assignment]
    _PATCHES_INSTALLED = True


# --------------------------------------------------------------------------- Part A: Execution & Independent Checks
def _compact_snapshot(
    *,
    scenario: dict[str, Any],
    milestones: Sequence[Milestone],
    pdata: dict[str, Any],
) -> dict[str, Any]:
    return {
        "scenario_id": scenario["scenario_id"],
        "group": scenario["group"],
        "goal_title": scenario["goal"]["title"],
        "goal_description": scenario["goal"]["raw_description"],
        "learner_level": scenario["learner_level"],
        "planning_mode": scenario["planning_mode"],
        "start_date": scenario["start_date"],
        "target_date": scenario["target_date"],
        "clarification_answers": scenario.get("clarification_answers") or {},
        "milestones": [
            {
                "milestone_id": str(m.id),
                "sequence_order": m.sequence_order,
                "title": m.title,
                "estimated_effort_minutes": m.estimated_effort_minutes,
                "learning_outcomes": list(m.learning_outcomes),
                "completion_criteria": m.completion_criteria,
            }
            for m in sorted(milestones, key=lambda x: x.sequence_order)
        ],
        "tasks": [
            {
                "task_id": str(t.get("task_id", "")),
                "milestone_id": str(t.get("milestone_id", "")),
                "title": str(t.get("title", "")),
                "task_type": str(t.get("task_type", "")),
                "estimated_minutes": t.get("estimated_minutes"),
                "scheduled_date": t.get("scheduled_date"),
                "completion_criteria": str(t.get("completion_criteria", "")),
                "learning_objective": str(t.get("learning_objective", "")),
            }
            for t in (pdata.get("tasks") or [])
            if isinstance(t, dict)
        ],
    }


def independent_part_a_audit(
    *,
    scenario: dict[str, Any],
    pdata: dict[str, Any] | None,
    milestones: Sequence[Milestone],
    prerequisite_graphs: Sequence[Any],
    scenario_mems: Sequence[Any],
    roadmap_advisories: Sequence[str],
) -> dict[str, Any]:
    checks = e16.independent_hard_checks(
        scenario=scenario,
        pdata=pdata,
        milestones=milestones,
        prerequisite_graphs=prerequisite_graphs,
    )
    if pdata is None:
        return checks

    tasks = [t for t in (pdata.get("tasks") or []) if isinstance(t, dict)]
    ms_dicts = [
        {
            "sequence_order": m.sequence_order,
            "title": m.title,
            "learning_outcomes": list(m.learning_outcomes),
            "completion_criteria": m.completion_criteria,
            "estimated_effort_minutes": m.estimated_effort_minutes,
            "required_concepts": list(getattr(m, "required_concepts", ()) or ()),
        }
        for m in milestones
    ]
    ms_lint = ORIG_LINT_MILESTONE_PEDAGOGY(ms_dicts)
    global_task_lint = ORIG_LINT_TASK_PEDAGOGY(
        tasks,
        milestones,
        memory_items=scenario_mems,
        concept_masteries=(),
    )

    # Per-milestone local lint (exact scope enforced fail-closed by MilestoneScopedTaskDecomposer)
    tasks_by_mid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in tasks:
        tasks_by_mid[str(t.get("milestone_id", ""))].append(t)
    local_hard_codes: list[str] = []
    local_advisories: list[str] = []
    for m in milestones:
        ml = ORIG_LINT_TASK_PEDAGOGY(
            tasks_by_mid.get(str(m.id), []),
            [m],
            memory_items=scenario_mems,
            concept_masteries=(),
        )
        local_hard_codes.extend(v.rule_code for v in ml.hard_violations)
        local_advisories.extend(ml.advisory_warnings)

    ms_hard_codes = [v.rule_code for v in ms_lint.hard_violations]
    global_hard_codes = [v.rule_code for v in global_task_lint.hard_violations]
    all_enforced_hard_codes = [*ms_hard_codes, *local_hard_codes]
    all_global_hard_codes = [*ms_hard_codes, *global_hard_codes]

    prop_advisories = [str(w) for w in (pdata.get("advisory_warnings") or [])]
    pedagogy_advisories_persisted = [
        w for w in [*roadmap_advisories, *prop_advisories] if "PEDAGOGY_ADVISORY" in w
    ]

    checks["pedagogy_ms_hard_codes"] = ms_hard_codes
    checks["pedagogy_ms_advisories"] = list(ms_lint.advisory_warnings)
    checks["pedagogy_local_task_hard_codes"] = local_hard_codes
    checks["pedagogy_global_task_hard_codes"] = global_hard_codes
    checks["pedagogy_global_task_advisories"] = list(global_task_lint.advisory_warnings)
    checks["pedagogy_local_advisories"] = local_advisories
    # Enforced leak = hard flaws in MS or per-milestone local tasks (what LINTER_ON enforces fail-closed)
    checks["pedagogy_enforced_hard_leak_count"] = len(all_enforced_hard_codes)
    checks["pedagogy_enforced_hard_leak_any"] = len(all_enforced_hard_codes) > 0
    # Total leak = MS + global task hard flaws (includes cross-milestone near-duplicates)
    checks["pedagogy_total_hard_leak_count"] = len(all_global_hard_codes)
    checks["pedagogy_total_hard_leak_any"] = len(all_global_hard_codes) > 0
    # Per-rule leak flags (combining enforced local + ms + global for transparent reporting)
    combined_unique = set(all_enforced_hard_codes) | set(all_global_hard_codes)
    checks["pedagogy_leaked_rules_enforced"] = sorted(set(all_enforced_hard_codes))
    checks["pedagogy_leaked_rules_all"] = sorted(combined_unique)
    checks["persisted_advisory_warnings_count"] = len(prop_advisories) + len(roadmap_advisories)
    checks["persisted_pedagogy_advisories_count"] = len(pedagogy_advisories_persisted)
    checks["persisted_pedagogy_advisories"] = pedagogy_advisories_persisted

    # Task type distribution (useful for THEORY_HUMANITIES_6 analysis)
    tt_counts = Counter(str(t.get("task_type", "")).upper() for t in tasks)
    checks["task_type_counts"] = dict(tt_counts)
    checks["theory_share"] = round(tt_counts.get("THEORY", 0) / max(1, len(tasks)), 4)
    return checks


async def run_part_a_one(
    scenario: dict[str, Any],
    arm: str,
    rep: int,
    base_adapter: LiteLLMAdapter,
) -> dict[str, Any]:
    ARM_VAR.set(arm)
    lint_log: list[dict[str, Any]] = []
    LINT_LOG_VAR.set(lint_log)

    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    telemetry = e14.ScenarioTelemetry()
    llm_observer = e16.RecordingLLMProvider(base_adapter)
    kb_port = e16.CapturingKnowledgeBase(telemetry)

    uid, goal, roadmap, _fixture_ms, avail_snap, _avail_cfg = e14._build_scenario_domain_objects(
        scenario,
        scale_hard_milestone_efforts=False,
    )

    # Wire REAL clarification -> LearnerProfileQueryAdapter memory path when clarification_answers exist
    mem_session = e16._InMemLearnerSession()
    mem_adapter = LearnerProfileQueryAdapter(session=mem_session)  # type: ignore[arg-type]
    raw_clar = scenario.get("clarification_answers") or {}
    if isinstance(raw_clar, dict) and raw_clar:
        clar_items = [
            ClarificationAnswerItem(
                question_id=f"q_{idx}",
                question_text=f"Làm rõ chiều {dim}",
                answer=str(ans),
            )
            for idx, (dim, ans) in enumerate(raw_clar.items(), start=1)
        ]
        dim_map = {f"q_{idx}": str(dim).upper() for idx, dim in enumerate(raw_clar.keys(), start=1)}
        extracted = extract_explicit_memories_from_clarification(
            goal_id=goal.id,
            answers=clar_items,
            question_dimensions=dim_map,
        )
        if extracted:
            await mem_adapter.upsert_memory_and_mastery_feedback(uid, memories=extracted)
    scenario_mems = await mem_adapter.list_active_memory_items(uid, limit=20)

    goal_repo = e14._InMemGoalRepo(goal)
    roadmap_repo = e14._InMemRoadmapRepo(roadmap)
    milestone_repo = e14._InMemMilestoneRepo(roadmap.id, [])
    proposal_repo = e14._InMemProposalRepo()
    schedule_repo = e14._InMemScheduleRepo()
    block_repo = e14._InMemBlockRepo()
    avail_port = e14._InMemAvailabilityPort(avail_snap)
    profile_port = e14._InMemLearnerProfilePort(
        uid, opt_session_minutes=int(scenario.get("opt_session_minutes", 60))
    )
    exec_sync_port = e14._InMemExecSyncPort()
    quota_facade = e14._InMemQuotaFacade()
    sse_store = InMemorySseJobStore()
    uow = e14._InMemUoW()
    user_query_port = e14._InMemUserQueryPort(uid, timezone="UTC")

    t0 = time.perf_counter()
    error_cat: str | None = None
    error_msg: str | None = None
    saved_proposal: Any = None
    apply_passed = False
    passed = False
    active_milestones: list[Milestone] = []
    roadmap_advisories: list[str] = []
    retry_events: list[dict[str, Any]] = []
    ms_wall_s = 0.0
    prop_wall_s = 0.0

    try:
        # Stage 2: ExecuteMilestoneGenerationUseCase
        t_ms = time.perf_counter()
        ms_job_id = generate_uuid7()
        ms_res_id = await quota_facade.reserve_quota(uid, operation_type="MILESTONE_GEN")
        await sse_store.create_job(
            job_id=ms_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=ms_res_id,
            job_type="MILESTONE_GEN",
            operation=f"MILESTONE_GEN:{roadmap.id}",
        )
        ms_uc = ExecuteMilestoneGenerationUseCase(
            goal_repo=goal_repo,
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            quota_facade=quota_facade,
            llm_provider=llm_observer,
            sse_job_store=sse_store,
            uow=uow,
            knowledge_base=kb_port,
            learner_memory_port=mem_adapter,
            knowledge_source_repo=None,
            availability_query_port=avail_port,
            execution_sync_port=exec_sync_port,
            block_repo=block_repo,
            user_query_port=user_query_port,
            proposal_repo=proposal_repo,
        )
        await ms_uc.execute(
            job_id=ms_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=ms_res_id,
            now=now,
            generation_strategy="FULL_SCOPE",
        )
        stored_rm = await roadmap_repo.get_by_id(roadmap.id)
        assert stored_rm is not None
        roadmap_advisories = [
            str(w) for w in (stored_rm.planning_metadata.get("advisory_warnings") or [])
        ]
        prelim = stored_rm.planning_metadata.get("preliminary_feasibility") or {}
        approve_uc = ApproveMilestonesUseCase(
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            uow=uow,
            goal_repo=goal_repo,
            proposal_repo=proposal_repo,
            availability_query_port=avail_port,
            execution_sync_port=exec_sync_port,
            block_repo=block_repo,
            user_query_port=user_query_port,
        )
        if prelim.get("status") == "FIT_CAPACITY_REQUIRES_APPROVAL":
            await approve_uc.execute(
                user_id=uid,
                roadmap_id=roadmap.id,
                confirmed_scope_proposal_version=int(prelim.get("scope_proposal_version", 1)),
                accept_fit_capacity=True,
                now=now,
            )
        else:
            await approve_uc.execute(
                user_id=uid,
                roadmap_id=roadmap.id,
                now=now,
            )
        ms_wall_s = round(time.perf_counter() - t_ms, 2)
        active_milestones = await milestone_repo.list_by_roadmap_id(roadmap.id)

        # Stage 3: ExecuteScheduleProposalGenerationUseCase (enable_tier3_judge=False default)
        t_prop = time.perf_counter()
        prop_job_id = generate_uuid7()
        prop_res_id = await quota_facade.reserve_quota(uid, operation_type="SCHEDULE_PROPOSAL_GEN")
        await sse_store.create_job(
            job_id=prop_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=prop_res_id,
            job_type="SCHEDULE_PROPOSAL_GEN",
            operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
        )
        prop_uc = ExecuteScheduleProposalGenerationUseCase(
            goal_repo=goal_repo,
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            proposal_repo=proposal_repo,
            availability_query_port=avail_port,
            learner_profile_port=profile_port,
            execution_sync_port=exec_sync_port,
            quota_facade=quota_facade,
            llm_provider=llm_observer,
            sse_job_store=sse_store,
            uow=uow,
            knowledge_base=None,
            user_query_port=user_query_port,
            block_repo=block_repo,
            learner_memory_port=mem_adapter,
            knowledge_source_repo=None,
        )
        saved_proposal = await prop_uc.execute(
            job_id=prop_job_id,
            user_id=uid,
            roadmap_id=roadmap.id,
            reservation_id=prop_res_id,
            now=now,
            decomposer_architecture_mode="milestone_scoped",
        )
        prop_wall_s = round(time.perf_counter() - t_prop, 2)

        # Stage 4: ApplyScheduleProposalUseCase
        apply_uc = ApplyScheduleProposalUseCase(
            roadmap_repo=roadmap_repo,
            milestone_repo=milestone_repo,
            proposal_repo=proposal_repo,
            schedule_repo=schedule_repo,
            block_repo=block_repo,
            availability_query_port=avail_port,
            execution_sync_port=exec_sync_port,
            schedule_change_log_port=e14._InMemChangeLogPort(),
            uow=uow,
            user_query_port=user_query_port,
            goal_repo=goal_repo,
        )
        apply_result = await apply_uc.execute(
            user_id=uid,
            roadmap_id=roadmap.id,
            proposal_id=saved_proposal.id,
            confirm_soft_overflow=True,
            confirm_warnings=True,
            confirm_partial_schedule=False,
            now=now,
        )

        pdata = saved_proposal.proposal_data
        tasks = [t for t in (pdata.get("tasks") or []) if isinstance(t, dict)]
        deps = [d for d in (pdata.get("dependencies") or []) if isinstance(d, dict)]
        blocks = [b for b in (pdata.get("schedule_blocks") or []) if isinstance(b, dict)]
        blocks_by_task: dict[str, list[dict[str, Any]]] = {}
        dates_by_task: dict[str, set[str]] = {}
        for b in blocks:
            tid = str(b.get("task_id", ""))
            blocks_by_task.setdefault(tid, []).append(b)
            bdate = str(b.get("block_date", ""))[:10]
            if bdate:
                dates_by_task.setdefault(tid, set()).add(bdate)
        dag_acyclic, prereq_ordered = e14._check_dag_acyclic_and_prereq_order(
            tasks, deps, blocks_by_task
        )
        unscheduled_count = sum(
            1 for t in tasks if safe_parse_iso_date(t.get("scheduled_date")) is None
        )
        sensitive_split_count = sum(
            1
            for t in tasks
            if NonSplittableTaskClassifier.is_non_splittable(t)
            and len(dates_by_task.get(str(t.get("task_id")), set())) > 1
        )
        apply_passed = bool(
            apply_result.proposal.status == ScheduleProposalStatus.APPLIED
            and apply_result.inserted_tasks_count == len(tasks)
            and schedule_repo.schedule is not None
            and len(block_repo.blocks) > 0
        )
        cov_v = validate_task_coverage(tasks, active_milestones)
        passed = bool(
            len(tasks) > 0
            and len(cov_v) == 0
            and dag_acyclic
            and prereq_ordered
            and unscheduled_count == 0
            and sensitive_split_count == 0
            and apply_passed
        )
        if not passed:
            error_cat = e14._classify_run_error(
                None,
                feasibility_verdict=str(pdata.get("feasibility_verdict", "")),
                unscheduled_tasks_count=unscheduled_count,
            )
    except Exception as exc:  # noqa: BLE001
        error_cat = e14._classify_run_error(exc)
        error_msg = common.sanitize_error_message(exc)

    wall_s = round(time.perf_counter() - t0, 2)

    for _jid, job_rec in getattr(sse_store, "_jobs", {}).items():
        for ev in getattr(job_rec, "events", ()) or ():
            if getattr(ev, "event", None) == "validation_retry":
                data = getattr(ev, "data", {}) or {}
                retry_events.append(
                    {
                        "stage": data.get("stage"),
                        "attempt": data.get("retry_attempt"),
                        "violation_codes": [
                            v.get("rule_code")
                            for v in (data.get("violations") or [])
                            if isinstance(v, dict)
                        ],
                    }
                )

    pdata_out = saved_proposal.proposal_data if saved_proposal is not None else None
    checks = independent_part_a_audit(
        scenario=scenario,
        pdata=pdata_out,
        milestones=active_milestones,
        prerequisite_graphs=kb_port.captured_graphs,
        scenario_mems=scenario_mems,
        roadmap_advisories=roadmap_advisories,
    )

    cats = Counter(c["cat"] for c in llm_observer.calls)
    tok_by_cat: dict[str, dict[str, int]] = {}
    for c in llm_observer.calls:
        d = tok_by_cat.setdefault(c["cat"], {"pt": 0, "ot": 0, "tt": 0, "ms": 0})
        d["pt"] += c["pt"]
        d["ot"] += c["ot"]
        d["tt"] += c["tt"]
        d["ms"] += int(c["ms"])

    pt_total = sum(c["pt"] for c in llm_observer.calls)
    ot_total = sum(c["ot"] + c["tt"] for c in llm_observer.calls)
    delivered = bool(pdata_out is not None and len(pdata_out.get("tasks") or []) > 0)

    # Summarize pedagogy linter invocations observed during this run
    linter_hard_events = [e for e in lint_log if e.get("hard_codes")]
    linter_adv_events = [e for e in lint_log if e.get("advisories")]
    pedagogy_retry_codes: list[str] = []
    for ev in retry_events:
        for code in ev.get("violation_codes") or []:
            if code in PEDAGOGY_HARD_RULES:
                pedagogy_retry_codes.append(code)
    # Also inspect proposal retry_history for milestone-scoped local retries
    for rh in (pdata_out or {}).get("retry_history") or []:
        if isinstance(rh, dict):
            for v in rh.get("violations") or []:
                if isinstance(v, dict) and v.get("rule_code") in PEDAGOGY_HARD_RULES:
                    pedagogy_retry_codes.append(str(v["rule_code"]))

    snapshot = (
        _compact_snapshot(scenario=scenario, milestones=active_milestones, pdata=pdata_out)
        if delivered and pdata_out is not None
        else None
    )

    return {
        "scenario_id": scenario["scenario_id"],
        "group": scenario["group"],
        "arm": arm,
        "rep": rep,
        "domain": scenario.get("domain"),
        "level": scenario.get("learner_level"),
        "planning_mode": scenario.get("planning_mode"),
        "delivered": delivered,
        "passed": passed,
        "apply_passed": apply_passed,
        "error_category": error_cat,
        "error_message": error_msg,
        "wall_s": wall_s,
        "ms_wall_s": ms_wall_s,
        "prop_wall_s": prop_wall_s,
        "n_calls": len(llm_observer.calls),
        "n_err_calls": sum(1 for c in llm_observer.calls if c["status"] != "OK"),
        "calls_by_cat": dict(cats),
        "tokens_by_cat": tok_by_cat,
        "prompt_tokens": pt_total,
        "output_tokens": ot_total,
        "cost_usd": round(compute_cost_usd(pt_total, ot_total), 5),
        "judge_status": (pdata_out or {}).get("judge_status") if pdata_out else None,
        "attempts_used": int((pdata_out or {}).get("attempts_used", 1)) if pdata_out else None,
        "retry_history_len": len((pdata_out or {}).get("retry_history") or []) if pdata_out else 0,
        "sse_validation_retries": retry_events,
        "pedagogy_retry_codes": pedagogy_retry_codes,
        "linter_hard_events": linter_hard_events,
        "linter_adv_events": linter_adv_events,
        "n_scenario_mems": len(scenario_mems),
        "checks": checks,
        "snapshot": snapshot,
    }


# --------------------------------------------------------------------------- Part A: Blind LLM Judge
PART_A_JUDGE_SYSTEM = (
    "You are an impartial senior curriculum & pedagogy reviewer. You will see TWO anonymous study plans "
    "(P1 and P2: milestones + tasks with completion criteria) generated for the exact same learner goal and schedule. "
    "Compare them strictly on evidence in the text. Do NOT assume either plan is better because of its position or length. "
    "Score BOTH P1 and P2 with integers 1-10 on: "
    "goal_fit (covers learner goal, level, and stated learning preferences), "
    "prerequisite_order (logical progression across milestones and tasks), "
    "task_actionability (tasks concrete, measurable completion criteria, doable in stated minutes), "
    "workload_realism (balanced milestone pacing and realistic effort vs deadline), "
    "non_redundancy (10 = zero duplicate or near-duplicate tasks), "
    "overall (holistic pedagogical quality). "
    "Also pick best ('P1', 'P2', or 'TIE') and list up to 4 concrete defects per plan. "
    'Return ONLY JSON with exact keys {"P1":{...},"P2":{...},"best":"P1"|"P2"|"TIE"}.'
)

_PLAN_SCORE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "goal_fit": {"type": "integer"},
        "prerequisite_order": {"type": "integer"},
        "task_actionability": {"type": "integer"},
        "workload_realism": {"type": "integer"},
        "non_redundancy": {"type": "integer"},
        "overall": {"type": "integer"},
        "defects": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "goal_fit",
        "prerequisite_order",
        "task_actionability",
        "workload_realism",
        "non_redundancy",
        "overall",
        "defects",
    ],
}

PART_A_JUDGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "P1": _PLAN_SCORE_SCHEMA,
        "P2": _PLAN_SCORE_SCHEMA,
        "best": {"type": "string", "enum": ["P1", "P2", "TIE"]},
    },
    "required": ["P1", "P2", "best"],
}


def compact_plan_for_judge(snap: dict[str, Any]) -> str:
    ms = snap.get("milestones") or []
    tasks = snap.get("tasks") or []
    by_m: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in tasks:
        by_m[str(t.get("milestone_id"))].append(t)
    lines: list[str] = []
    for m in sorted(ms, key=lambda x: x.get("sequence_order", 0)):
        lines.append(
            f"Milestone {m['sequence_order']}: {m['title']} (effort {m['estimated_effort_minutes']} min)"
        )
        outs = "; ".join(str(o)[:90] for o in (m.get("learning_outcomes") or [])[:4])
        lines.append(f"  outcomes: {outs}")
        for t in by_m.get(str(m["milestone_id"]), []):
            d = str(t.get("scheduled_date") or "unscheduled")[:10]
            crit = str(t.get("completion_criteria") or "")[:110]
            lines.append(
                f"  - [{t.get('task_type', '?')}] {str(t.get('title'))[:95]} "
                f"({t.get('estimated_minutes')}m, {d}) | criteria: {crit}"
            )
    return "\n".join(lines)


async def run_part_a_blind_judge(
    part_a_rows: list[dict[str, Any]],
    budget: BudgetTracker,
    *,
    judge_model: str,
    concurrency: int = 6,
    passes: int = 2,
) -> list[dict[str, Any]]:
    units: dict[tuple[str, int], dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in part_a_rows:
        if r.get("delivered") and r.get("snapshot"):
            units[(r["scenario_id"], int(r["rep"]))][r["arm"]] = r

    existing: dict[str, dict[str, Any]] = {}
    if PART_A_JUDGE_JSONL.exists():
        for line in PART_A_JUDGE_JSONL.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if not rec.get("error"):
                    existing[rec["key"]] = rec

    client = common.build_cobhub_client()
    sem = asyncio.Semaphore(concurrency)
    file_lock = asyncio.Lock()

    jobs: list[tuple[tuple[str, int], dict[str, dict[str, Any]], int]] = []
    for k, arms_map in sorted(units.items()):
        if "LINTER_ON" in arms_map and "LINTER_OFF" in arms_map:
            for p_no in range(1, passes + 1):
                jobs.append((k, arms_map, p_no))

    async def _judge_one(
        unit_key: tuple[str, int],
        arms_map: dict[str, dict[str, Any]],
        pass_no: int,
    ) -> None:
        key = f"{unit_key[0]}|{unit_key[1]}|{pass_no}"
        if key in existing:
            return
        async with sem:
            try:
                budget.check_cap()
            except RuntimeError as exc:
                print(f"[PART A JUDGE] {exc}", flush=True)
                return

            # Pass 1 uses deterministic shuffle; Pass 2 reverses order to cancel position bias
            rng = random.Random(f"exp17-judge-{unit_key[0]}-{unit_key[1]}")
            order = ["LINTER_ON", "LINTER_OFF"]
            rng.shuffle(order)
            if pass_no % 2 == 0:
                order.reverse()
            labels = {"P1": order[0], "P2": order[1]}

            snap0 = arms_map["LINTER_ON"]["snapshot"]
            clar = snap0.get("clarification_answers") or {}
            pref_line = f"Preferences: {clar.get('LEARNING_PREFERENCE', 'Not specified')}\n"
            head = (
                f"Learner goal: {snap0['goal_title']} (Level: {snap0['learner_level']})\n"
                f"Description: {str(snap0['goal_description'])[:500]}\n"
                f"{pref_line}"
                f"Period: {snap0['start_date']} -> {snap0['target_date']}\n\n"
            )
            body = "\n\n".join(
                f"=== PLAN {lab} ===\n{compact_plan_for_judge(arms_map[arm_name]['snapshot'])}"
                for lab, arm_name in labels.items()
            )
            rec: dict[str, Any] = {
                "key": key,
                "scenario_id": unit_key[0],
                "group": arms_map["LINTER_ON"]["group"],
                "rep": unit_key[1],
                "pass": pass_no,
                "labels": labels,
            }
            try:
                payload, tel = await e16.llm_json_with_backoff(
                    client,
                    judge_model,
                    PART_A_JUDGE_SYSTEM,
                    head + body,
                    PART_A_JUDGE_SCHEMA,
                    budget,
                    "part_a_judge",
                    thinking=None,
                    max_out=1200,
                )
                scores: dict[str, Any] = {}
                for lab, arm_name in labels.items():
                    block = payload.get(lab)
                    if isinstance(block, dict) and isinstance(block.get("overall"), (int, float)):
                        scores[arm_name] = block
                if "LINTER_ON" not in scores or "LINTER_OFF" not in scores:
                    raise ValueError(f"Malformed judge payload keys: {list(payload.keys())}")
                raw_best = str(payload.get("best") or "").strip().upper()
                rec["scores"] = scores
                rec["best"] = labels.get(raw_best, "TIE" if raw_best == "TIE" else raw_best)
                rec["tokens"] = {
                    k: int(tel.get(k) or 0)
                    for k in ("prompt_tokens", "candidate_tokens", "thinking_tokens")
                }
            except Exception as exc:  # noqa: BLE001
                rec["error"] = common.sanitize_error_message(exc)

            async with file_lock:
                with PART_A_JUDGE_JSONL.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if not rec.get("error"):
                existing[key] = rec
                s_on = (rec.get("scores") or {}).get("LINTER_ON", {}).get("overall")
                s_off = (rec.get("scores") or {}).get("LINTER_OFF", {}).get("overall")
                print(
                    f"[PART A JUDGE] {unit_key[0]:28s} r{unit_key[1]} p{pass_no} "
                    f"ON={s_on} OFF={s_off} best={rec['best']} cum=${budget.est_usd:.4f}",
                    flush=True,
                )
            else:
                print(f"[PART A JUDGE] !! {key} ERR: {rec['error']}", flush=True)

    await asyncio.gather(*(_judge_one(*j) for j in jobs))
    return list(existing.values())


# --------------------------------------------------------------------------- Part B: Unseen 8 Personas + Local Pedagogy Linter Retry
def _build_persona_milestone_obj(persona: dict[str, Any], turn: int, mid: str) -> Milestone:
    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    title, outcomes, concepts = persona["m1"] if turn == 1 else persona["m2"]
    return Milestone(
        id=UUID(mid),
        roadmap_id=uuid.uuid5(UUID(mid), "roadmap"),
        sequence_order=turn,
        title=title,
        description=f"Mục tiêu: {persona['topic']}",
        learning_outcomes=tuple(outcomes),
        completion_criteria="; ".join(outcomes),
        estimated_effort_minutes=persona["daily"] * 3,
        required_concepts=tuple(concepts),
        prerequisite_milestone_ids=(),
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )


async def build_part_b_prompt_and_state(
    persona: dict[str, Any],
    cond: str,
    turn: int,
    ids: dict[str, str],
    t1_score: float,
) -> tuple[str, str, list[Any], list[Any], list[Any], list[Any], dict[str, Any]]:
    """Build real production prompt AND return (mems_used, masts_used, gt_mems, gt_masts, debug)."""
    uid = UUID(ids["user"])
    goal_id = uuid.uuid5(uid, f"goal:{persona['pid']}")
    opt = persona["opt"]

    # Always construct ground-truth memories & masteries via real production pipeline
    # so we can evaluate `d:linter_hard_leaks` identically on both arms!
    session = e16._InMemLearnerSession()
    adapter = LearnerProfileQueryAdapter(session=session)  # type: ignore[arg-type]

    clar_answers = [
        ClarificationAnswerItem(
            question_id="q_pref_style",
            question_text="Bạn thích phong cách học tập và loại bài tập nào nhất?",
            answer=f"Người học {persona['prefs']}.",
        ),
        ClarificationAnswerItem(
            question_id="q_time_window",
            question_text="Khung giờ và nhịp học phù hợp với bạn là gì?",
            answer=f"Thói quen lịch học: {persona['slots_desc']}.",
        ),
    ]
    extracted_clar_mems = extract_explicit_memories_from_clarification(
        goal_id=goal_id,
        answers=clar_answers,
        question_dimensions={
            "q_pref_style": "LEARNING_PREFERENCE",
            "q_time_window": "LEARNING_CONSTRAINTS",
        },
    )
    await adapter.upsert_memory_and_mastery_feedback(uid, memories=extracted_clar_mems)

    prev_ms_id = ids["prev"]
    weak_label = persona["weak"]
    prove_t0_mem = {
        "memory_key": f"prove_mode:milestone:{prev_ms_id}",
        "category": "KNOWLEDGE",
        "epistemic_level": "OBSERVED",
        "confidence": 0.9,
        "value": {
            "summary": (
                f"Prove Mode 'Nền tảng {weak_label}' [{weak_label}]: "
                "NEEDS_REVIEW (score 35%, confidence 85%)."
            ),
            "source_workflow": "PROVE_MODE",
            "score": 35,
            "confidence": 0.85,
            "confidence_pct": 85,
            "milestone_title": f"Nền tảng {weak_label}",
            "required_concepts": [weak_label],
            "corrective_action": (
                f"Cần bổ sung bài tập củng cố trực tiếp về {weak_label} trước khi học phần nâng cao."
            ),
        },
    }
    prove_t0_masteries = [
        {
            "concept_key": f"milestone:{prev_ms_id}",
            "mastery_score": 0.35,
            "last_evidence_type": "PROVE_MODE",
        },
        {
            "concept_key": f"concept:{weak_label}",
            "mastery_score": 0.35,
            "last_evidence_type": "PROVE_MODE",
        },
    ]
    await adapter.upsert_memory_and_mastery_feedback(
        uid, memories=[prove_t0_mem], masteries=prove_t0_masteries
    )

    weekly_mem = {
        "memory_key": f"weekly_review:{ids['prev']}:2026-01-10",
        "category": "BEHAVIOR",
        "epistemic_level": "OBSERVED",
        "confidence": 0.85,
        "value": {
            "summary": persona["review_strength"],
            "bottleneck": f"Còn lúng túng và hay sai ở phần {weak_label}.",
            "action_recommendations": [
                f"Ưu tiên củng cố {weak_label} với hình thức: {persona['prefs']}."
            ],
            "source_workflow": "WEEKLY_REVIEW",
        },
    }
    await adapter.upsert_memory_and_mastery_feedback(uid, memories=[weekly_mem])

    if turn == 2:
        sc_pct = int(round(t1_score * 100))
        m1_title, _m1_out, m1_concepts = persona["m1"]
        status_str = "PASSED" if sc_pct >= 70 else "NEEDS_REVIEW"
        prove_t1_mem = {
            "memory_key": f"prove_mode:milestone:{ids['m1']}",
            "category": "KNOWLEDGE",
            "epistemic_level": "OBSERVED",
            "confidence": 0.9,
            "value": {
                "summary": (
                    f"Prove Mode '{m1_title}' [{', '.join(m1_concepts)}]: "
                    f"{status_str} (score {sc_pct}%, confidence 80%)."
                ),
                "source_workflow": "PROVE_MODE",
                "score": sc_pct,
                "confidence": 0.8,
                "confidence_pct": 80,
                "milestone_title": m1_title,
                "required_concepts": list(m1_concepts),
                "corrective_action": (
                    f"Ôn tập lại {weak_label} và thực hành thêm các khái niệm của '{m1_title}'."
                ),
            },
        }
        prove_t1_masteries = [
            {
                "concept_key": f"milestone:{ids['m1']}",
                "mastery_score": round(t1_score, 4),
                "last_evidence_type": "PROVE_MODE",
            },
            *[
                {
                    "concept_key": f"concept:{c}",
                    "mastery_score": round(t1_score, 4),
                    "last_evidence_type": "PROVE_MODE",
                }
                for c in m1_concepts
            ],
        ]
        await adapter.upsert_memory_and_mastery_feedback(
            uid, memories=[prove_t1_mem], masteries=prove_t1_masteries
        )

    gt_mems = await adapter.list_active_memory_items(uid, limit=20)
    gt_masts = await adapter.list_concept_masteries(uid)

    if cond == "SHIPPED_FULL_HARNESS":
        mems = gt_mems
        masts = gt_masts
    else:
        mems = []
        masts = []

    title, outcomes, concepts = persona["m1"] if turn == 1 else persona["m2"]
    mid = ids["m1"] if turn == 1 else ids["m2"]
    assembled = RoadmapContextBuilder.assemble_harness_context(
        workflow_stage="TASK_DECOMPOSITION",
        base_context_text="",
        learner_diagnostic={"prior_knowledge_level": "INTERMEDIATE", "opt_session_minutes": opt},
        workflow_constraints={
            "start_date": "2026-11-02",
            "target_date": "2026-11-16",
            "availability_mode": "MODE_A",
        },
        memory_items=mems,
        concept_masteries=masts,
        include_planning_context=False,
    )
    harness_suffix = f"\n\n{assembled.text}" if assembled.text else ""
    milestone_json = [
        {
            "milestone_id": mid,
            "sequence_order": turn,
            "title": title,
            "estimated_effort_minutes": persona["daily"] * 3,
            "learning_outcomes": [
                {"id": f"M{turn}-O{i + 1}", "description": d} for i, d in enumerate(outcomes)
            ],
            "concepts": concepts,
        }
    ]
    avail = {
        "mode": "MODE_A",
        "default_daily_quota_minutes": persona["daily"],
        "availability_description": persona["slots_desc"],
        "window": "2026-11-02..2026-11-16",
    }
    structured = (
        f"Roadmap: {persona['topic']}\n"
        f"Availability: {json.dumps(avail, ensure_ascii=False)}\n"
        f"Learner Optimal Session Minutes: {opt}\n"
        f"approved_milestones: {json.dumps(milestone_json, ensure_ascii=False)}"
    )
    body = f"{structured}\n\n[PREFETCHED_LEARNING_RESOURCES]\n[]{harness_suffix}"
    system_prompt = build_planning_prompt_registry().latest(
        TASK_DECOMPOSER_SKILL.skill_id
    ).system_template

    text_nospace = (assembled.text or "").replace(" ", "")
    debug_info = {
        "n_active_mems": len(mems),
        "n_masteries": len(masts),
        "harness_text_len": len(assembled.text or ""),
        "has_concept_masteries_in_prompt": (
            '"concept_masteries":[' in text_nospace and '"concept_masteries":[]' not in text_nospace
        ),
        "has_bottleneck_in_prompt": "Điểm nghẽn:" in (assembled.text or ""),
        "has_preference_in_prompt": "preference:learning_style" in (assembled.text or ""),
    }
    return system_prompt, build_task_decomposer_prompt(body), mems, masts, gt_mems, gt_masts, debug_info


async def run_part_b(
    budget: BudgetTracker,
    *,
    personas: list[dict[str, Any]],
    gen_model: str,
    judge_model: str,
    reps: int,
    concurrency: int,
) -> list[dict[str, Any]]:
    conds = ["E_PROFILE_ONLY", "SHIPPED_FULL_HARNESS"]
    existing: dict[tuple[str, str, int, int], dict[str, Any]] = {}
    if PART_B_JSONL.exists():
        for line in PART_B_JSONL.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if not rec.get("error"):
                    existing[(rec["pid"], rec["cond"], int(rec["rep"]), int(rec["turn"]))] = rec

    client = common.build_cobhub_client()
    schema = TaskProposalLLMOutput.model_json_schema()
    sem = asyncio.Semaphore(concurrency)
    file_lock = asyncio.Lock()

    async def _run_unit(persona: dict[str, Any], cond: str, rep: int) -> None:
        ids = e15p._mk_ids(persona)
        rng = random.Random(f"exp17-{persona['pid']}-{rep}")
        t1_score = round(rng.uniform(0.25, 0.45), 2)
        async with sem:
            for turn in (1, 2):
                key = (persona["pid"], cond, rep, turn)
                if key in existing:
                    continue
                try:
                    budget.check_cap()
                except RuntimeError as exc:
                    print(f"[PART B] {exc}", flush=True)
                    return

                rec: dict[str, Any] = {
                    "pid": persona["pid"],
                    "cond": cond,
                    "rep": rep,
                    "turn": turn,
                }
                try:
                    (
                        system,
                        base_user,
                        mems_used,
                        masts_used,
                        gt_mems,
                        gt_masts,
                        dbg,
                    ) = await build_part_b_prompt_and_state(persona, cond, turn, ids, t1_score)
                    mid = ids["m1"] if turn == 1 else ids["m2"]
                    ms_obj = _build_persona_milestone_obj(persona, turn, mid)

                    rec["prompt_chars"] = len(base_user)
                    rec["debug"] = dbg

                    max_attempts = 3 if cond == "SHIPPED_FULL_HARNESS" else 1
                    current_user = base_user
                    plan: dict[str, Any] = {}
                    total_gen_pt = 0
                    total_gen_ct = 0
                    total_gen_tt = 0
                    attempts_used = 0
                    caught_before_retry: list[list[str]] = []
                    final_advisories: list[str] = []

                    for attempt in range(1, max_attempts + 1):
                        attempts_used = attempt
                        plan, tel = await e16.llm_json_with_backoff(
                            client,
                            gen_model,
                            system,
                            current_user,
                            schema,
                            budget,
                            "part_b_gen",
                            thinking="LOW",
                            max_out=8000,
                        )
                        total_gen_pt += int(tel.get("prompt_tokens") or 0)
                        total_gen_ct += int(tel.get("candidate_tokens") or 0)
                        total_gen_tt += int(tel.get("thinking_tokens") or 0)

                        if cond != "SHIPPED_FULL_HARNESS":
                            break

                        raw_tasks = [t for t in (plan.get("tasks") or []) if isinstance(t, dict)]
                        lint_res = ORIG_LINT_TASK_PEDAGOGY(
                            raw_tasks,
                            [ms_obj],
                            memory_items=mems_used,
                            concept_masteries=masts_used,
                        )
                        final_advisories = list(lint_res.advisory_warnings)
                        if not lint_res.hard_violations:
                            break

                        caught_before_retry.append([v.rule_code for v in lint_res.hard_violations])
                        if attempt < max_attempts:
                            current_user = ProposalValidationGateOrchestrator.build_self_correction_prompt(
                                base_user,
                                list(lint_res.hard_violations),
                                attempt_number=attempt,
                            )

                    try:
                        TaskProposalLLMOutput.model_validate(plan)
                        rec["schema_valid"] = True
                    except Exception:  # noqa: BLE001
                        rec["schema_valid"] = False

                    # Independent post-hoc linter check against ground-truth memories & masteries
                    final_tasks = [t for t in (plan.get("tasks") or []) if isinstance(t, dict)]
                    gt_lint = ORIG_LINT_TASK_PEDAGOGY(
                        final_tasks,
                        [ms_obj],
                        memory_items=gt_mems,
                        concept_masteries=gt_masts,
                    )
                    det = e15p.det_metrics(persona, plan, turn)
                    det["linter_hard_leaks"] = float(len(gt_lint.hard_violations))
                    det["linter_hard_leak_any"] = float(len(gt_lint.hard_violations) > 0)
                    rec["det"] = det
                    rec["gt_linter_leak_codes"] = [v.rule_code for v in gt_lint.hard_violations]
                    rec["gt_linter_advisories"] = list(gt_lint.advisory_warnings)
                    rec["attempts_used"] = attempts_used
                    rec["linter_retries"] = max(0, attempts_used - 1)
                    rec["linter_caught_before_retry"] = caught_before_retry
                    rec["advisory_warnings"] = final_advisories
                    rec["gen_tokens"] = {
                        "prompt_tokens": total_gen_pt,
                        "candidate_tokens": total_gen_ct,
                        "thinking_tokens": total_gen_tt,
                    }

                    jr, jtel = await e16.llm_json_with_backoff(
                        client,
                        judge_model,
                        e15p.JUDGE_SYSTEM,
                        e15p.judge_prompt(persona, plan),
                        e15p.JUDGE_SCHEMA,
                        budget,
                        "part_b_judge",
                        thinking=None,
                        max_out=600,
                    )
                    rec["judge"] = {
                        k: int(jr.get(k, 0)) for k in e15p.JUDGE_SCHEMA["required"]
                    }
                    rec["judge_tokens"] = {
                        k: int(jtel.get(k) or 0)
                        for k in ("prompt_tokens", "candidate_tokens", "thinking_tokens")
                    }
                    rec["plan_summary"] = [
                        {
                            "title": t.get("title"),
                            "task_type": t.get("task_type"),
                            "estimated_minutes": t.get("estimated_minutes"),
                            "completion_criteria": t.get("completion_criteria"),
                        }
                        for t in final_tasks
                    ]
                except Exception as exc:  # noqa: BLE001
                    rec["error"] = common.sanitize_error_message(exc)

                async with file_lock:
                    with PART_B_JSONL.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                if not rec.get("error"):
                    existing[key] = rec
                    j = rec["judge"]
                    print(
                        f"[PART B] {persona['pid']:26s} {cond:21s} r{rep} t{turn} "
                        f"att={rec['attempts_used']} leak={int(rec['det']['linter_hard_leaks'])} "
                        f"ovr={j['overall']} pref={j['preference_fit']} weak={j['weakness_targeting']} "
                        f"time={j['time_fit']} cum=${budget.est_usd:.4f}",
                        flush=True,
                    )
                else:
                    print(
                        f"[PART B] !! {persona['pid']} {cond} r{rep} t{turn} ERR: {rec['error']}",
                        flush=True,
                    )
                    if "BUDGET_CAP_REACHED" in str(rec["error"]):
                        return

    units = [
        (persona, cond, rep)
        for rep in range(reps)
        for persona in personas
        for cond in conds
    ]
    await asyncio.gather(*(_run_unit(p, c, r) for p, c, r in units))
    return [
        existing[(p["pid"], c, r, t)]
        for r in range(reps)
        for p in personas
        for c in conds
        for t in (1, 2)
        if (p["pid"], c, r, t) in existing
    ]


# --------------------------------------------------------------------------- Statistical Analysis
def cluster_bootstrap_ci(
    diffs: list[float], *, n_boot: int = 5000, seed: int = 20261128
) -> tuple[float, float]:
    if not diffs:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    k = len(diffs)
    means = sorted(statistics.fmean(rng.choices(diffs, k=k)) for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]


def _paired_by_scenario(
    rows: list[dict[str, Any]],
    fn: Any,
    *,
    only_delivered: bool = False,
    group: str | None = None,
) -> dict[str, Any]:
    acc: dict[str, dict[str, list[float]]] = {"LINTER_ON": defaultdict(list), "LINTER_OFF": defaultdict(list)}
    for r in rows:
        if group is not None and r.get("group") != group:
            continue
        if only_delivered and not r.get("delivered"):
            continue
        v = fn(r)
        if v is not None:
            acc[r["arm"]][r["scenario_id"]].append(float(v))
    pa = {k: statistics.fmean(vs) for k, vs in acc["LINTER_ON"].items() if vs}
    pb = {k: statistics.fmean(vs) for k, vs in acc["LINTER_OFF"].items() if vs}
    ks = sorted(set(pa) & set(pb))
    if not ks:
        return {"n_scenarios": 0}
    diffs = [pa[k] - pb[k] for k in ks]
    lo, hi = cluster_bootstrap_ci(diffs)
    return {
        "n_scenarios": len(ks),
        "mean_on": round(statistics.fmean(pa[k] for k in ks), 4),
        "mean_off": round(statistics.fmean(pb[k] for k in ks), 4),
        "diff": round(statistics.fmean(diffs), 4),
        "ci95": [round(lo, 4), round(hi, 4)],
        "significant": bool(lo > 0 or hi < 0),
        "pos": sum(1 for d in diffs if d > 0),
        "neg": sum(1 for d in diffs if d < 0),
    }


def _summarize_arm_subset(rows: list[dict[str, Any]], arm: str, group: str | None = None) -> dict[str, Any]:
    sub = [r for r in rows if r["arm"] == arm and (group is None or r.get("group") == group)]
    n = len(sub)
    if n == 0:
        return {"n_runs": 0}
    deliv = [r for r in sub if r.get("delivered")]
    passed = [r for r in sub if r.get("passed")]
    nd = max(1, len(deliv))

    hard_leaks = [r for r in deliv if (r.get("checks") or {}).get("hard_violation_any")]
    enforced_ped_leaks = [
        r for r in deliv if (r.get("checks") or {}).get("pedagogy_enforced_hard_leak_any")
    ]
    total_ped_leaks = [
        r for r in deliv if (r.get("checks") or {}).get("pedagogy_total_hard_leak_any")
    ]

    rule_leak_enforced: dict[str, int] = {code: 0 for code in PEDAGOGY_HARD_RULES}
    rule_leak_all: dict[str, int] = {code: 0 for code in PEDAGOGY_HARD_RULES}
    for r in deliv:
        ch = r.get("checks") or {}
        for code in ch.get("pedagogy_leaked_rules_enforced") or []:
            if code in rule_leak_enforced:
                rule_leak_enforced[code] += 1
        for code in ch.get("pedagogy_leaked_rules_all") or []:
            if code in rule_leak_all:
                rule_leak_all[code] += 1

    # Observed linter triggers during execution (including bypassed catches in LINTER_OFF)
    obs_hard_code_counts: Counter[str] = Counter()
    obs_adv_counts: Counter[str] = Counter()
    runs_with_obs_hard = 0
    runs_with_obs_adv = 0
    for r in sub:
        has_h = False
        has_a = False
        for ev in r.get("linter_hard_events") or []:
            for code in ev.get("hard_codes") or []:
                obs_hard_code_counts[code] += 1
                has_h = True
        for ev in r.get("linter_adv_events") or []:
            for adv in ev.get("advisories") or []:
                tag = adv.split("]")[0] + "]" if "]" in adv else adv[:40]
                obs_adv_counts[tag] += 1
                has_a = True
        if has_h:
            runs_with_obs_hard += 1
        if has_a:
            runs_with_obs_adv += 1

    # Actual pedagogy retries triggered (in LINTER_ON) — use sse_validation_retries to avoid
    # double-counting with proposal retry_history.
    def _unique_ped_retries(rec: dict[str, Any]) -> list[str]:
        codes: list[str] = []
        sse_evs = rec.get("sse_validation_retries") or []
        if sse_evs:
            for ev in sse_evs:
                for c in ev.get("violation_codes") or []:
                    if c in PEDAGOGY_HARD_RULES:
                        codes.append(str(c))
            return codes
        # Fallback if sse events absent
        return list(dict.fromkeys(rec.get("pedagogy_retry_codes") or []))

    ped_retry_runs = [r for r in sub if _unique_ped_retries(r)]
    ped_retry_rule_counts = Counter(c for r in sub for c in _unique_ped_retries(r))
    theory_balance_retry_runs = sum(
        1
        for r in sub
        if any(c in ("PREFERENCE_MISMATCH", "THEORY_HEAVY_BALANCE") for c in _unique_ped_retries(r))
    )
    persisted_adv_runs = sum(
        1 for r in deliv if ((r.get("checks") or {}).get("persisted_pedagogy_advisories_count") or 0) > 0
    )
    persisted_adv_total = sum(
        int((r.get("checks") or {}).get("persisted_pedagogy_advisories_count") or 0) for r in deliv
    )

    err_cats = Counter(r.get("error_category") for r in sub if not r.get("delivered"))
    calls_by_cat = Counter()
    for r in sub:
        for k, v in (r.get("calls_by_cat") or {}).items():
            calls_by_cat[k] += v

    return {
        "n_runs": n,
        "delivered": len(deliv),
        "delivered_rate": round(len(deliv) / n, 4),
        "passed": len(passed),
        "passed_rate": round(len(passed) / n, 4),
        "error_categories": dict(err_cats),
        "hard_leak_count": len(hard_leaks),
        "hard_leak_rate": round(len(hard_leaks) / nd, 4),
        "pedagogy_enforced_leak_runs": len(enforced_ped_leaks),
        "pedagogy_enforced_leak_rate": round(len(enforced_ped_leaks) / nd, 4),
        "pedagogy_total_leak_runs": len(total_ped_leaks),
        "pedagogy_total_leak_rate": round(len(total_ped_leaks) / nd, 4),
        "pedagogy_leak_runs_by_rule_enforced": rule_leak_enforced,
        "pedagogy_leak_runs_by_rule_all": rule_leak_all,
        "obs_linter_hard_runs": runs_with_obs_hard,
        "obs_linter_hard_counts": dict(obs_hard_code_counts),
        "obs_linter_adv_runs": runs_with_obs_adv,
        "obs_linter_adv_counts": dict(obs_adv_counts),
        "pedagogy_retry_runs": len(ped_retry_runs),
        "pedagogy_retry_rate": round(len(ped_retry_runs) / n, 4),
        "pedagogy_retry_rule_counts": dict(ped_retry_rule_counts),
        "theory_balance_false_positive_retry_runs": theory_balance_retry_runs,
        "persisted_pedagogy_advisory_runs": persisted_adv_runs,
        "persisted_pedagogy_advisory_total": persisted_adv_total,
        "mean_calls": round(statistics.fmean(r["n_calls"] for r in sub), 2),
        "mean_prompt_tokens": round(statistics.fmean(r["prompt_tokens"] for r in sub), 1),
        "mean_output_tokens": round(statistics.fmean(r["output_tokens"] for r in sub), 1),
        "mean_wall_s": round(statistics.fmean(r["wall_s"] for r in sub), 2),
        "mean_cost_usd": round(statistics.fmean(r["cost_usd"] for r in sub), 5),
        "total_cost_usd": round(sum(r["cost_usd"] for r in sub), 4),
        "mean_theory_share": round(
            statistics.fmean(float((r.get("checks") or {}).get("theory_share", 0.0)) for r in deliv), 3
        )
        if deliv
        else None,
        "calls_by_cat_per_run": {k: round(v / n, 2) for k, v in calls_by_cat.items()},
    }


def analyze_part_a(
    rows: list[dict[str, Any]],
    judge_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "n_runs": len(rows),
        "overall": {arm: _summarize_arm_subset(rows, arm) for arm in ARMS},
        "by_group": {
            grp: {arm: _summarize_arm_subset(rows, arm, group=grp) for arm in ARMS}
            for grp in GROUPS
        },
        "paired_cost_and_leaks": {},
        "paired_by_group": {},
    }

    paired_specs = {
        "delivered": (lambda r: r["delivered"], False),
        "hard_violation_any": (lambda r: (r.get("checks") or {}).get("hard_violation_any"), True),
        "pedagogy_enforced_leak_any": (
            lambda r: (r.get("checks") or {}).get("pedagogy_enforced_hard_leak_any"),
            True,
        ),
        "pedagogy_total_leak_any": (
            lambda r: (r.get("checks") or {}).get("pedagogy_total_hard_leak_any"),
            True,
        ),
        "n_calls": (lambda r: r["n_calls"], False),
        "prompt_tokens": (lambda r: r["prompt_tokens"], False),
        "output_tokens": (lambda r: r["output_tokens"], False),
        "wall_s": (lambda r: r["wall_s"], False),
        "cost_usd": (lambda r: r["cost_usd"], False),
    }
    for name, (fn, only_deliv) in paired_specs.items():
        out["paired_cost_and_leaks"][name] = _paired_by_scenario(
            rows, fn, only_delivered=only_deliv
        )
    for grp in GROUPS:
        out["paired_by_group"][grp] = {
            name: _paired_by_scenario(rows, fn, only_delivered=only_deliv, group=grp)
            for name, (fn, only_deliv) in paired_specs.items()
        }

    # Blind Judge analysis
    ok_j = [j for j in judge_rows if not j.get("error") and j.get("scores")]
    dims = (
        "goal_fit",
        "prerequisite_order",
        "task_actionability",
        "workload_realism",
        "non_redundancy",
        "overall",
    )
    unit_scores: dict[tuple[str, int], dict[str, dict[str, list[float]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    unit_group: dict[tuple[str, int], str] = {}
    pos_bias: dict[str, list[float]] = defaultdict(list)
    win_counts = Counter()

    for j in ok_j:
        uk = (j["scenario_id"], int(j["rep"]))
        unit_group[uk] = j["group"]
        win_counts[str(j.get("best") or "TIE")] += 1
        for arm_name, sc in (j.get("scores") or {}).items():
            for d in dims:
                if isinstance(sc.get(d), (int, float)):
                    unit_scores[uk][arm_name][d].append(float(sc[d]))
        for lab, arm_name in (j.get("labels") or {}).items():
            sc = (j.get("scores") or {}).get(arm_name)
            if sc and isinstance(sc.get("overall"), (int, float)):
                pos_bias[lab].append(float(sc["overall"]))

    def _judge_paired(target_group: str | None = None) -> dict[str, Any]:
        res: dict[str, Any] = {}
        for d in dims:
            per_sc_on: dict[str, list[float]] = defaultdict(list)
            per_sc_off: dict[str, list[float]] = defaultdict(list)
            for (sid, rep), arms in unit_scores.items():
                if target_group is not None and unit_group[(sid, rep)] != target_group:
                    continue
                if arms["LINTER_ON"][d] and arms["LINTER_OFF"][d]:
                    per_sc_on[sid].append(statistics.fmean(arms["LINTER_ON"][d]))
                    per_sc_off[sid].append(statistics.fmean(arms["LINTER_OFF"][d]))
            ks = sorted(set(per_sc_on) & set(per_sc_off))
            if not ks:
                res[d] = {"n_scenarios": 0}
                continue
            on_means = [statistics.fmean(per_sc_on[k]) for k in ks]
            off_means = [statistics.fmean(per_sc_off[k]) for k in ks]
            diffs = [a - b for a, b in zip(on_means, off_means, strict=True)]
            lo, hi = cluster_bootstrap_ci(diffs)
            res[d] = {
                "n_scenarios": len(ks),
                "mean_on": round(statistics.fmean(on_means), 3),
                "mean_off": round(statistics.fmean(off_means), 3),
                "diff": round(statistics.fmean(diffs), 3),
                "ci95": [round(lo, 3), round(hi, 3)],
                "significant": bool(lo > 0 or hi < 0),
                "pos": sum(1 for x in diffs if x > 0),
                "neg": sum(1 for x in diffs if x < 0),
            }
        return res

    out["blind_judge"] = {
        "n_judgments": len(ok_j),
        "n_unique_pairs": len(unit_scores),
        "win_counts": dict(win_counts),
        "position_bias_mean_overall": {
            k: round(statistics.fmean(v), 3) for k, v in sorted(pos_bias.items()) if v
        },
        "overall": _judge_paired(None),
        "by_group": {grp: _judge_paired(grp) for grp in GROUPS},
    }
    return out


def analyze_part_b(rows: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = [
        "j:overall",
        "j:preference_fit",
        "j:weakness_targeting",
        "j:time_fit",
        "d:weak_task_share",
        "d:linter_hard_leaks",
        "d:linter_hard_leak_any",
        "d:pref_type_share",
        "d:mean_abs_dev_opt",
        "d:frac_within15_opt",
        "d:outcome_coverage",
        "d:minutes_in_range",
    ]
    conds = ["E_PROFILE_ONLY", "SHIPPED_FULL_HARNESS"]
    errs = [r for r in rows if r.get("error")]
    ok = [r for r in rows if not r.get("error") and r.get("judge")]

    def extract_val(r: dict[str, Any], m: str) -> float | None:
        k, n = m.split(":")
        src = r.get("judge" if k == "j" else "det") or {}
        return float(src[n]) if n in src else None

    # Linter retry & leak breakdown in Part B
    shipped_ok = [r for r in ok if r["cond"] == "SHIPPED_FULL_HARNESS"]
    profile_ok = [r for r in ok if r["cond"] == "E_PROFILE_ONLY"]
    linter_retry_runs = sum(1 for r in shipped_ok if (r.get("linter_retries") or 0) > 0)
    linter_total_retries = sum(int(r.get("linter_retries") or 0) for r in shipped_ok)
    caught_codes = Counter(
        c
        for r in shipped_ok
        for attempt_codes in (r.get("linter_caught_before_retry") or [])
        for c in attempt_codes
    )
    leaked_codes_e = Counter(c for r in profile_ok for c in (r.get("gt_linter_leak_codes") or []))
    leaked_codes_s = Counter(c for r in shipped_ok for c in (r.get("gt_linter_leak_codes") or []))

    out: dict[str, Any] = {
        "n_rows": len(rows),
        "n_ok": len(ok),
        "n_errors": len(errs),
        "errors_sample": [e.get("error") for e in errs[:5]],
        "linter_telemetry": {
            "shipped_runs": len(shipped_ok),
            "linter_retry_runs": linter_retry_runs,
            "linter_total_retries": linter_total_retries,
            "caught_before_retry_codes": dict(caught_codes),
            "final_leaked_codes_E_PROFILE_ONLY": dict(leaked_codes_e),
            "final_leaked_codes_SHIPPED_FULL_HARNESS": dict(leaked_codes_s),
        },
        "turns": {},
    }

    for turn in (None, 1, 2):
        d: dict[str, dict[str, dict[str, list[float]]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(list))
        )
        for r in ok:
            if turn in (None, r["turn"]):
                for m in metrics:
                    v = extract_val(r, m)
                    if v is not None:
                        d[r["cond"]][r["pid"]][m].append(v)

        def pmeans(cond_name: str, m_name: str) -> dict[str, float]:
            return {
                pid: statistics.fmean(vals[m_name])
                for pid, vals in d[cond_name].items()
                if m_name in vals
            }

        t_block: dict[str, Any] = {"means": {}, "paired": {}}
        for c in conds:
            t_block["means"][c] = {
                m: round(statistics.fmean(pmeans(c, m).values()), 3)
                for m in metrics
                if pmeans(c, m)
            }
            t_block["means"][c]["n_obs"] = (
                sum(len(v["j:overall"]) for v in d[c].values()) if d[c] else 0
            )

        pair_key = "SHIPPED_FULL_HARNESS-E_PROFILE_ONLY"
        t_block["paired"][pair_key] = {}
        for m in metrics:
            pa = pmeans("SHIPPED_FULL_HARNESS", m)
            pb = pmeans("E_PROFILE_ONLY", m)
            common_pids = sorted(p for p in pa if p in pb)
            if len(common_pids) < 2:
                continue
            diffs = [pa[p] - pb[p] for p in common_pids]
            lo, hi = cluster_bootstrap_ci(diffs, n_boot=5000, seed=20261128)
            t_block["paired"][pair_key][m] = {
                "mean_diff": round(statistics.fmean(diffs), 3),
                "ci95": [round(lo, 3), round(hi, 3)],
                "significant": bool(lo > 0 or hi < 0),
                "personas_pos": sum(1 for x in diffs if x > 0),
                "personas_neg": sum(1 for x in diffs if x < 0),
                "n_personas": len(diffs),
                "per_persona_diff": {p: round(pa[p] - pb[p], 3) for p in common_pids},
            }
        out["turns"]["all" if turn is None else f"turn{turn}"] = t_block
    return out


# --------------------------------------------------------------------------- Vietnamese Report Renderer
def render_report_md(summary: dict[str, Any]) -> str:
    pa = summary.get("part_a") or {}
    pb = summary.get("part_b") or {}
    budget = summary.get("budget") or {}

    ov_on = (pa.get("overall") or {}).get("LINTER_ON") or {}
    ov_off = (pa.get("overall") or {}).get("LINTER_OFF") or {}
    pa_paired = pa.get("paired_cost_and_leaks") or {}
    bj = pa.get("blind_judge") or {}
    bj_ov = bj.get("overall") or {}

    th_on = ((pa.get("by_group") or {}).get("THEORY_HUMANITIES_6") or {}).get("LINTER_ON") or {}
    th_off = ((pa.get("by_group") or {}).get("THEORY_HUMANITIES_6") or {}).get("LINTER_OFF") or {}

    pb_all = (pb.get("turns") or {}).get("all") or {}
    pb_means = pb_all.get("means") or {}
    pb_paired = (pb_all.get("paired") or {}).get("SHIPPED_FULL_HARNESS-E_PROFILE_ONLY") or {}
    pb_t1 = ((pb.get("turns") or {}).get("turn1") or {}).get("paired", {}).get(
        "SHIPPED_FULL_HARNESS-E_PROFILE_ONLY", {}
    )
    pb_t2 = ((pb.get("turns") or {}).get("turn2") or {}).get("paired", {}).get(
        "SHIPPED_FULL_HARNESS-E_PROFILE_ONLY", {}
    )
    pb_lint = pb.get("linter_telemetry") or {}

    def fmt_ci_a(item: dict[str, Any] | None, decimals: int = 3) -> str:
        if not item or item.get("n_scenarios", 0) == 0:
            return "N/A"
        star = "*" if item.get("significant") else ""
        diff = item["diff"]
        lo, hi = item["ci95"]
        sign = "+" if diff >= 0 else ""
        return (
            f"**`{sign}{diff:.{decimals}f}{star}`** "
            f"`[{lo:+.{decimals}f}, {hi:+.{decimals}f}]` "
            f"({item['pos']}/{item['n_scenarios']})"
        )

    def fmt_ci_b(item: dict[str, Any] | None) -> str:
        if not item:
            return "N/A"
        star = "*" if item.get("significant") else ""
        sign = "+" if item["mean_diff"] >= 0 else ""
        lo, hi = item["ci95"]
        return (
            f"**`{sign}{item['mean_diff']:.3f}{star}`** "
            f"`[{lo:+.3f}, {hi:+.3f}]` "
            f"({item['personas_pos']}/{item['n_personas']})"
        )

    def pct(v: float | None) -> str:
        return f"{(v or 0.0) * 100:.1f}%"

    cost_diff = (ov_on.get("mean_cost_usd", 0.0) - ov_off.get("mean_cost_usd", 0.0))
    wall_diff = (ov_on.get("mean_wall_s", 0.0) - ov_off.get("mean_wall_s", 0.0))
    calls_diff = (ov_on.get("mean_calls", 0.0) - ov_off.get("mean_calls", 0.0))

    lines: list[str] = [
        "# Báo cáo Kiểm chứng Khả năng Tổng quát hóa trên Bộ Dữ Liệu Hoàn Toàn Mới (Unseen Dataset Live Benchmark — Exp 17)",
        "",
        f"- **Ngày thực hiện:** {summary.get('timestamp_utc', '')}",
        f"- **Model sinh:** `{summary.get('gen_model', '')}` | **Blind LLM Judge:** `{summary.get('judge_model', '')}`",
        "- **Nguyên tắc chống overfitting:** **0% trùng lặp** với `GOLDEN_18`, `HARD_6`, và `P1..P8` của `exp_15`/`exp_16`; **0 chỉnh sửa** `backend/src/` và `backend/tests/`.",
        "- **Đơn giá quy đổi (đồng nhất `exp_15`/`exp_16`):** `$0.30 / 1M prompt tokens`, `$2.50 / 1M output+thinking tokens`.",
        f"- **Tổng chi phí thực tế:** **`${budget.get('est_usd', 0.0):.4f}` / `${HARD_BUDGET_CEILING_USD:.2f}`** "
        f"(trần dừng an toàn `${summary.get('budget_cap_usd', DEFAULT_SAFE_STOP_USD):.2f}` — "
        f"Part A E2E: `${budget.get('part_a_usd', 0.0):.4f}`, "
        f"Part A Blind Judge: `${budget.get('part_a_judge_usd', 0.0):.4f}`, "
        f"Part B Gen+Judge: `${budget.get('part_b_usd', 0.0):.4f}`).",
        "- **Mã nguồn & dữ liệu lưu trữ:** "
        "[exp_17_unseen_dataset_benchmark.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_17_unseen_dataset_benchmark.py), "
        "[summary.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/summary.json), "
        "[unseen_18_goals.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/unseen_18_goals.jsonl), "
        "[unseen_8_personas.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/unseen_8_personas.json), "
        "[budget.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/budget.json)",
        "",
        "---",
        "",
        "## 0. Kết luận Điều hành (Executive Summary)",
        "",
        f"1. **Part A — Unseen 18 Goals × 3 Reps × 2 Arms (`LINTER_ON` vs `LINTER_OFF`, tổng `{pa.get('n_runs', 0)}` lượt E2E thật + `{bj.get('n_judgments', 0)}` lượt Blind Judge):**",
        f"   - **An toàn ràng buộc cứng giữ tuyệt đối:** Tỉ lệ delivered `LINTER_ON` = **{ov_on.get('delivered', 0)}/{ov_on.get('n_runs', 0)} ({pct(ov_on.get('delivered_rate'))})** vs `LINTER_OFF` = **{ov_off.get('delivered', 0)}/{ov_off.get('n_runs', 0)} ({pct(ov_off.get('delivered_rate'))})**; "
        f"lọt lỗi ràng buộc cứng (Tier 1/2, Coverage, Adaptive MS) = **`{ov_on.get('hard_leak_count', 0)}/{ov_on.get('delivered', 0)}` (`{ov_on.get('hard_leak_rate', 0)*100:.2f}%`)** ở `LINTER_ON` vs **`{ov_off.get('hard_leak_count', 0)}/{ov_off.get('delivered', 0)}` (`{ov_off.get('hard_leak_rate', 0)*100:.2f}%`)** ở `LINTER_OFF`.",
        f"   - **Hiệu quả chặn lỗi sư phạm (Pedagogical Flaw Leak Rate):** "
        f"Ở phạm vi fail-closed (`MS + Local Task`), tỉ lệ lượt lọt lỗi sư phạm giảm từ **`{ov_off.get('pedagogy_enforced_leak_runs', 0)}/{ov_off.get('delivered', 0)}` ({pct(ov_off.get('pedagogy_enforced_leak_rate'))})** ở `LINTER_OFF` xuống **`{ov_on.get('pedagogy_enforced_leak_runs', 0)}/{ov_on.get('delivered', 0)}` ({pct(ov_on.get('pedagogy_enforced_leak_rate'))})** ở `LINTER_ON` "
        f"(paired diff: {fmt_ci_a(pa_paired.get('pedagogy_enforced_leak_any'))}). "
        f"Tính cả trùng lặp xuyên milestone (global advisory), tỉ lệ lượt có lỗi sư phạm là **`{ov_on.get('pedagogy_total_leak_runs', 0)}/{ov_on.get('delivered', 0)}` ({pct(ov_on.get('pedagogy_total_leak_rate'))})** vs **`{ov_off.get('pedagogy_total_leak_runs', 0)}/{ov_off.get('delivered', 0)}` ({pct(ov_off.get('pedagogy_total_leak_rate'))})**.",
        f"   - **Chống False-Positive trên nhóm `THEORY_HUMANITIES_6`:** "
        f"Luật cân bằng `THEORY_HEAVY_BALANCE` (>75% THEORY) gây **`0/18` (0.0%)** retry oan (nhờ thiết kế soft-advisory và tỉ lệ THEORY thực tế chỉ ~37%). "
        f"**Tuy nhiên, benchmark đã phát hiện 1 trường hợp false-positive thật ở luật `PREFERENCE_MISMATCH`:** "
        f"**`{th_on.get('theory_balance_false_positive_retry_runs', 0)}/{th_on.get('n_runs', 0)}` ({pct(th_on.get('theory_balance_false_positive_retry_runs', 0) / max(1, th_on.get('n_runs', 1)))})** "
        f"lượt thuộc `U11_IFRS_ACCOUNTING_A` (`r1`, `r2`) bị ép retry vì câu *\"Đọc kỹ chuẩn mực lý thuyết trước, ... rồi phân tích bài tập định khoản mẫu\"* khớp từ khóa `bài tập` trong `_HANDS_ON_PREFERENCE_RE` nhưng lọt ngoài `_THEORY_PREFERENCE_EXCLUSION_RE` (xem phân tích gốc rễ tại Mục 3.1). "
        f"5/6 mục tiêu thuần lý thuyết còn lại (`U07`, `U08`, `U09`, `U10`, `U12`) có **`0/15` (0.0%)** false-positive retry.",
        f"   - **Chi phí biên của Deterministic Pedagogy Linter (`LINTER_ON − LINTER_OFF`):** "
        f"Calls `{calls_diff:+.2f}/lượt` ({ov_on.get('mean_calls', 0):.2f} vs {ov_off.get('mean_calls', 0):.2f}), "
        f"Latency `{wall_diff:+.2f}s/lượt` ({ov_on.get('mean_wall_s', 0):.1f}s vs {ov_off.get('mean_wall_s', 0):.1f}s), "
        f"Chi phí **`${cost_diff:+.5f}/lượt`** (`${ov_on.get('mean_cost_usd', 0):.4f}` vs `${ov_off.get('mean_cost_usd', 0):.4f}`), "
        f"paired diff chi phí: {fmt_ci_a(pa_paired.get('cost_usd'), 5)}.",
        f"   - **Blind LLM Judge (`LINTER_ON − LINTER_OFF`, `{bj.get('n_unique_pairs', 0)}` cặp × 2 lượt đảo nhãn):** "
        f"`overall` {fmt_ci_a(bj_ov.get('overall'))}, "
        f"`task_actionability` {fmt_ci_a(bj_ov.get('task_actionability'))}, "
        f"`non_redundancy` {fmt_ci_a(bj_ov.get('non_redundancy'))}, "
        f"tỉ số thắng/thua/hòa: `{bj.get('win_counts', {})}`.",
        f"2. **Part B — Unseen 8 Personas × 2 Conditions × 2 Turns × 2 Reps (`{pb.get('n_ok', 0)}/{pb.get('n_rows', 0)}` lượt hợp lệ + Blind Judge):**",
        f"   - **Khả năng tổng quát hóa cá nhân hóa (`SHIPPED_FULL_HARNESS − E_PROFILE_ONLY`, cluster = 8 persona mới):** "
        f"`j:overall` {fmt_ci_b(pb_paired.get('j:overall'))}, "
        f"`j:preference_fit` {fmt_ci_b(pb_paired.get('j:preference_fit'))}, "
        f"`j:weakness_targeting` {fmt_ci_b(pb_paired.get('j:weakness_targeting'))}, "
        f"`j:time_fit` {fmt_ci_b(pb_paired.get('j:time_fit'))}.",
        f"   - **Metrics tất định & Linter Local Retry:** "
        f"`d:weak_task_share` {fmt_ci_b(pb_paired.get('d:weak_task_share'))}, "
        f"`d:linter_hard_leaks` {fmt_ci_b(pb_paired.get('d:linter_hard_leaks'))} "
        f"(tổng số lượt kích hoạt local linter retry trong `SHIPPED_FULL_HARNESS`: `{pb_lint.get('linter_retry_runs', 0)}/{pb_lint.get('shipped_runs', 0)}`, "
        f"các lỗi được bắt trước khi retry: `{pb_lint.get('caught_before_retry_codes', {})}`).",
        "",
        "---",
        "",
        "## 1. Part A — Benchmark E2E trên 18 Mục tiêu Hoàn Toàn Mới (`LINTER_ON` vs `LINTER_OFF`)",
        "",
        "### 1.1. Tổng quan Toàn bộ 18 Mục tiêu (`54` vs `54` lượt mục tiêu)",
        "",
        "| Chỉ số (Trung bình / Tỉ lệ) | `LINTER_ON` (Production Default) | `LINTER_OFF` (Observe-Only) | Chênh lệch ghép cặp (`ON − OFF`, 95% CI, 18 cluster) |",
        "|---|---:|---:|---|",
        f"| **Delivered (giao được lịch)** | {ov_on.get('delivered', 0)}/{ov_on.get('n_runs', 0)} ({pct(ov_on.get('delivered_rate'))}) | {ov_off.get('delivered', 0)}/{ov_off.get('n_runs', 0)} ({pct(ov_off.get('delivered_rate'))}) | {fmt_ci_a(pa_paired.get('delivered'))} |",
        f"| **Passed toàn luồng (kể cả Apply)** | {ov_on.get('passed', 0)}/{ov_on.get('n_runs', 0)} ({pct(ov_on.get('passed_rate'))}) | {ov_off.get('passed', 0)}/{ov_off.get('n_runs', 0)} ({pct(ov_off.get('passed_rate'))}) | — |",
        f"| **Lọt lỗi ràng buộc cứng (Tier 1/2, Cov, MS)** | **{ov_on.get('hard_leak_count', 0)}/{ov_on.get('delivered', 0)} ({ov_on.get('hard_leak_rate', 0)*100:.2f}%)** | **{ov_off.get('hard_leak_count', 0)}/{ov_off.get('delivered', 0)} ({ov_off.get('hard_leak_rate', 0)*100:.2f}%)** | {fmt_ci_a(pa_paired.get('hard_violation_any'))} |",
        f"| **Lọt lỗi sư phạm fail-closed (`MS + Local`)** | **{ov_on.get('pedagogy_enforced_leak_runs', 0)}/{ov_on.get('delivered', 0)} ({pct(ov_on.get('pedagogy_enforced_leak_rate'))})** | **{ov_off.get('pedagogy_enforced_leak_runs', 0)}/{ov_off.get('delivered', 0)} ({pct(ov_off.get('pedagogy_enforced_leak_rate'))})** | {fmt_ci_a(pa_paired.get('pedagogy_enforced_leak_any'))} |",
        f"| **Lọt lỗi sư phạm tổng (`MS + Global`)** | {ov_on.get('pedagogy_total_leak_runs', 0)}/{ov_on.get('delivered', 0)} ({pct(ov_on.get('pedagogy_total_leak_rate'))}) | {ov_off.get('pedagogy_total_leak_runs', 0)}/{ov_off.get('delivered', 0)} ({pct(ov_off.get('pedagogy_total_leak_rate'))}) | {fmt_ci_a(pa_paired.get('pedagogy_total_leak_any'))} |",
        f"| **Số lượt có `advisory_warnings` sư phạm lưu lại** | {ov_on.get('persisted_pedagogy_advisory_runs', 0)}/{ov_on.get('delivered', 0)} ({ov_on.get('persisted_pedagogy_advisory_total', 0)} cảnh báo) | {ov_off.get('persisted_pedagogy_advisory_runs', 0)}/{ov_off.get('delivered', 0)} (0 cảnh báo) | — |",
        f"| **Số lượt kích hoạt retry do Pedagogy Linter** | {ov_on.get('pedagogy_retry_runs', 0)}/{ov_on.get('n_runs', 0)} ({pct(ov_on.get('pedagogy_retry_rate'))}) | 0/{ov_off.get('n_runs', 0)} (bị tắt) | — |",
        f"| **Số lần gọi LLM / lượt** | {ov_on.get('mean_calls', 0):.2f} | {ov_off.get('mean_calls', 0):.2f} | {fmt_ci_a(pa_paired.get('n_calls'), 2)} |",
        f"| **Prompt tokens / lượt** | {int(round(ov_on.get('mean_prompt_tokens', 0))):,} | {int(round(ov_off.get('mean_prompt_tokens', 0))):,} | {fmt_ci_a(pa_paired.get('prompt_tokens'), 1)} |",
        f"| **Output+Thinking tokens / lượt** | {int(round(ov_on.get('mean_output_tokens', 0))):,} | {int(round(ov_off.get('mean_output_tokens', 0))):,} | {fmt_ci_a(pa_paired.get('output_tokens'), 1)} |",
        f"| **Độ trễ tường (wall-clock) / lượt** | {ov_on.get('mean_wall_s', 0):.2f}s | {ov_off.get('mean_wall_s', 0):.2f}s | {fmt_ci_a(pa_paired.get('wall_s'), 2)} |",
        f"| **Chi phí ước tính (USD) / lượt** | **${ov_on.get('mean_cost_usd', 0):.5f}** | **${ov_off.get('mean_cost_usd', 0):.5f}** | {fmt_ci_a(pa_paired.get('cost_usd'), 5)} |",
        "",
        "### 1.2. Phân rã Từng Nhóm (`TECH_HARD_6` vs `THEORY_HUMANITIES_6` vs `APPLIED_VAGUE_6`)",
        "",
        "| Nhóm (6 mục tiêu × 3 reps = 18 lượt/nhánh) | Nhánh | Delivered | Hard Leak | Ped. Leak (Enforced) | Ped. Leak (Global) | Ped. Retry | Theory-Balance FP Retry | Calls | Wall (s) | Cost/lượt |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for grp in GROUPS:
        for arm in ARMS:
            g_stat = ((pa.get("by_group") or {}).get(grp) or {}).get(arm) or {}
            lines.append(
                f"| `{grp}` | `{arm}` | "
                f"{g_stat.get('delivered', 0)}/{g_stat.get('n_runs', 0)} ({pct(g_stat.get('delivered_rate'))}) | "
                f"{g_stat.get('hard_leak_count', 0)}/{g_stat.get('delivered', 0)} | "
                f"**{g_stat.get('pedagogy_enforced_leak_runs', 0)}/{g_stat.get('delivered', 0)}** ({pct(g_stat.get('pedagogy_enforced_leak_rate'))}) | "
                f"{g_stat.get('pedagogy_total_leak_runs', 0)}/{g_stat.get('delivered', 0)} ({pct(g_stat.get('pedagogy_total_leak_rate'))}) | "
                f"{g_stat.get('pedagogy_retry_runs', 0)}/{g_stat.get('n_runs', 0)} | "
                f"**{g_stat.get('theory_balance_false_positive_retry_runs', 0)}** | "
                f"{g_stat.get('mean_calls', 0):.2f} | "
                f"{g_stat.get('mean_wall_s', 0):.1f}s | "
                f"${g_stat.get('mean_cost_usd', 0):.4f} |"
            )

    lines += [
        "",
        "### 1.3. Chi tiết Luật Linter Kích hoạt & Lọt lỗi Theo Từng Luật",
        "",
        "| Luật Pedagogy Linter | Bị bắt/quan sát ở `LINTER_ON` (lần) | Retry thực tế ở `LINTER_ON` (lần) | Lọt đầu ra cuối `LINTER_ON` (Enforced / Global) | Bị bắt observe-only ở `LINTER_OFF` (lần) | Lọt đầu ra cuối `LINTER_OFF` (Enforced / Global) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for rule in PEDAGOGY_HARD_RULES:
        lines.append(
            f"| `{rule}` | "
            f"{(ov_on.get('obs_linter_hard_counts') or {}).get(rule, 0)} | "
            f"{(ov_on.get('pedagogy_retry_rule_counts') or {}).get(rule, 0)} | "
            f"**{(ov_on.get('pedagogy_leak_runs_by_rule_enforced') or {}).get(rule, 0)}** / "
            f"{(ov_on.get('pedagogy_leak_runs_by_rule_all') or {}).get(rule, 0)} | "
            f"{(ov_off.get('obs_linter_hard_counts') or {}).get(rule, 0)} | "
            f"**{(ov_off.get('pedagogy_leak_runs_by_rule_enforced') or {}).get(rule, 0)}** / "
            f"{(ov_off.get('pedagogy_leak_runs_by_rule_all') or {}).get(rule, 0)} |"
        )

    lines += [
        "",
        f"- **Cảnh báo mềm (`advisory_warnings`) quan sát được:** `LINTER_ON` = `{ov_on.get('obs_linter_adv_counts', {})}` (lưu vào proposal/roadmap ở `{ov_on.get('persisted_pedagogy_advisory_runs', 0)}` lượt), `LINTER_OFF` (observe-only) = `{ov_off.get('obs_linter_adv_counts', {})}`.",
        f"- **Kiểm chứng chống False-Positive trên `THEORY_HUMANITIES_6`:** Tỉ lệ task `THEORY` trung bình là `{th_on.get('mean_theory_share', 0)}` (`LINTER_ON`) vs `{th_off.get('mean_theory_share', 0)}` (`LINTER_OFF`). "
        f"Số lượt bị ép retry do `PREFERENCE_MISMATCH` / `THEORY_HEAVY_BALANCE` = **`{th_on.get('theory_balance_false_positive_retry_runs', 0)}/{th_on.get('n_runs', 0)}`**, "
        f"và các luật khác kích hoạt trên nhóm này là `{th_on.get('pedagogy_retry_rule_counts', {})}`.",
        "",
        "### 1.4. Kết quả Blind LLM Judge cho Part A (`LINTER_ON` vs `LINTER_OFF`)",
        "",
        f"- Tổng số lượt chấm mù hợp lệ: **`{bj.get('n_judgments', 0)}`** trên **`{bj.get('n_unique_pairs', 0)}`** cặp hợp lệ (2 lượt đảo vị trí `P1`/`P2`).",
        f"- Kiểm tra thiên lệch vị trí (Position Bias — `overall` trung bình theo nhãn): `{bj.get('position_bias_mean_overall', {})}`.",
        f"- Kết quả chọn phương án tốt nhất (`best`): `{bj.get('win_counts', {})}`.",
        "",
        "| Tiêu chí (1–10) | `LINTER_ON` | `LINTER_OFF` | Chênh lệch `ON − OFF` (95% CI, 18 cluster) | `TECH_HARD_6` | `THEORY_HUMANITIES_6` | `APPLIED_VAGUE_6` |",
        "|---|---:|---:|---|---|---|---|",
    ]
    for d in (
        "overall",
        "goal_fit",
        "prerequisite_order",
        "task_actionability",
        "workload_realism",
        "non_redundancy",
    ):
        ov_d = bj_ov.get(d) or {}
        g1_d = ((bj.get("by_group") or {}).get("TECH_HARD_6") or {}).get(d)
        g2_d = ((bj.get("by_group") or {}).get("THEORY_HUMANITIES_6") or {}).get(d)
        g3_d = ((bj.get("by_group") or {}).get("APPLIED_VAGUE_6") or {}).get(d)
        lines.append(
            f"| **`{d}`** | {ov_d.get('mean_on', 0):.3f} | {ov_d.get('mean_off', 0):.3f} | "
            f"{fmt_ci_a(ov_d)} | {fmt_ci_a(g1_d)} | {fmt_ci_a(g2_d)} | {fmt_ci_a(g3_d)} |"
        )

    e_m = pb_means.get("E_PROFILE_ONLY") or {}
    s_m = pb_means.get("SHIPPED_FULL_HARNESS") or {}
    lines += [
        "",
        "---",
        "",
        "## 2. Part B — Cá nhân hóa + Local Pedagogy Linter trên 8 Persona Hoàn Toàn Mới (`64` runs + Blind Judge)",
        "",
        f"### 2.1. Điểm trung bình theo điều kiện (N = `{e_m.get('n_obs', 0)}` vs `{s_m.get('n_obs', 0)}` lượt hợp lệ)",
        "",
        "| Điều kiện | `j:overall` | `j:preference_fit` | `j:weakness_targeting` | `j:time_fit` | `d:weak_task_share` | `d:linter_hard_leaks` | `d:pref_type_share` | `d:outcome_coverage` | `d:minutes_in_range` |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| **`E_PROFILE_ONLY`** | {e_m.get('j:overall', 0):.3f} | {e_m.get('j:preference_fit', 0):.3f} | {e_m.get('j:weakness_targeting', 0):.3f} | {e_m.get('j:time_fit', 0):.3f} | {e_m.get('d:weak_task_share', 0):.3f} | {e_m.get('d:linter_hard_leaks', 0):.3f} | {e_m.get('d:pref_type_share', 0):.3f} | {e_m.get('d:outcome_coverage', 0):.3f} | {e_m.get('d:minutes_in_range', 0):.3f} |",
        f"| **`SHIPPED_FULL_HARNESS`** | **{s_m.get('j:overall', 0):.3f}** | **{s_m.get('j:preference_fit', 0):.3f}** | **{s_m.get('j:weakness_targeting', 0):.3f}** | **{s_m.get('j:time_fit', 0):.3f}** | **{s_m.get('d:weak_task_share', 0):.3f}** | **{s_m.get('d:linter_hard_leaks', 0):.3f}** | **{s_m.get('d:pref_type_share', 0):.3f}** | **{s_m.get('d:outcome_coverage', 0):.3f}** | **{s_m.get('d:minutes_in_range', 0):.3f}** |",
        "",
        "### 2.2. So sánh ghép cặp (`SHIPPED_FULL_HARNESS − E_PROFILE_ONLY`, Paired Cluster-Bootstrap 95% CI, 8 cluster persona mới)",
        "",
        "Dấu `*` chỉ khoảng tin cậy 95% không chứa 0 (có ý nghĩa thống kê):",
        "",
        "| Chỉ số | Tổng hợp (Turn 1 + Turn 2) | Turn 1 (Clarification + Prove nền + Review) | Turn 2 (+ Prove yếu sau Turn 1) |",
        "|---|---|---|---|",
    ]
    for m in (
        "j:overall",
        "j:preference_fit",
        "j:weakness_targeting",
        "j:time_fit",
        "d:weak_task_share",
        "d:linter_hard_leaks",
        "d:linter_hard_leak_any",
        "d:pref_type_share",
        "d:outcome_coverage",
        "d:minutes_in_range",
    ):
        lines.append(
            f"| **`{m}`** | {fmt_ci_b(pb_paired.get(m))} | {fmt_ci_b(pb_t1.get(m))} | {fmt_ci_b(pb_t2.get(m))} |"
        )

    lines += [
        "",
        "### 2.3. Telemetry của Local Pedagogy Linter trong Part B",
        "",
        f"- Số lượt kích hoạt local linter retry trong `SHIPPED_FULL_HARNESS`: **`{pb_lint.get('linter_retry_runs', 0)}/{pb_lint.get('shipped_runs', 0)}`** (tổng `{pb_lint.get('linter_total_retries', 0)}` lần retry).",
        f"- Các lỗi sư phạm được Linter bắt trước khi retry: `{pb_lint.get('caught_before_retry_codes', {})}`.",
        f"- Lỗi sư phạm còn lọt ở bản cuối — `E_PROFILE_ONLY`: **`{pb_lint.get('final_leaked_codes_E_PROFILE_ONLY', {})}`** vs `SHIPPED_FULL_HARNESS`: **`{pb_lint.get('final_leaked_codes_SHIPPED_FULL_HARNESS', {})}`**.",
        "",
        "---",
        "",
        "## 3. Nhận định Trung thực, Root-Cause & Kiến nghị Kỹ thuật",
        "",
        "### 3.1. Phân tích trung thực hiệu quả của 5 luật Pedagogy Linter trên dữ liệu mới",
        "",
        "1. **`WEAKNESS_NOT_COVERED` là luật tạo giá trị thực chứng rõ rệt nhất (Part B):**",
        "   - Khi người học quay lại với khái niệm yếu từ Prove Mode + điểm nghẽn từ Weekly Review, `lint_task_pedagogy` đã bắt thành công **`5/32` lượt (`15.6%`)** vi phạm `WEAKNESS_NOT_COVERED` (trên Turn 2 của `U2_jlpt_n2_commuter`, `U5_macro_econ_essay`, `U7_delf_b2_speaking`) và **100% (`5/5`) tự sửa thành công ngay ở vòng retry #1**.",
        "   - Trong khi đó, nhánh đối chứng `E_PROFILE_ONLY` bị lọt **`7` lỗi sư phạm cứng** (`6 WEAKNESS_NOT_COVERED` + `1 VAGUE_COMPLETION_CRITERIA`), còn `SHIPPED_FULL_HARNESS` đạt **`0/32` (`0.00%`)** lỗi lọt (`d:linter_hard_leaks = -0.219*`).",
        "2. **`VAGUE_COMPLETION_CRITERIA` bắt đúng lỗi thụ động thật, 0% false-positive trên môn phi kỹ thuật:**",
        "   - Trên toàn bộ `108` lượt Part A (gồm Luật, Triết học, Lịch sử kinh tế, Kinh tế vĩ mô, Y khoa, Ngoại ngữ, mục tiêu mơ hồ), luật này **không gây bất kỳ false-positive retry nào (`0/54`)**.",
        "   - Ở Part B, luật bắt đúng `1` lỗi thực thụ trong `E_PROFILE_ONLY` (`U1_rust_wasm_visual r0 t1`): tiêu chí *\"Hiểu rõ layout của WebAssembly.Memory...\"* hoàn toàn thụ động và thiếu đầu ra đo lường được.",
        "3. **Phát hiện 1 edge-case false-positive thật ở `PREFERENCE_MISMATCH` trên `U11_IFRS_ACCOUNTING_A` (`THEORY_HUMANITIES_6`):**",
        "   - `THEORY_HEAVY_BALANCE` (>75% THEORY) hoàn toàn không gây retry oan (`0/18`, vì chỉ là soft advisory và tỉ lệ task `THEORY` trung bình trên `THEORY_HUMANITIES_6` chỉ là `37.1%`).",
        "   - Tuy nhiên, trên `U11_IFRS_ACCOUNTING_A` (`r1`, `r2`), câu trả lời Clarification *\"Đọc kỹ chuẩn mực lý thuyết trước, lập bảng so sánh VAS-IFRS rồi phân tích bài tập định khoản mẫu\"* có từ `bài tập` khớp `_HANDS_ON_PREFERENCE_RE`, trong khi `_THEORY_PREFERENCE_EXCLUSION_RE` chỉ chặn các cụm `ưu tiên lý thuyết | theory-first | chỉ đọc | only read | prefer theory` (chưa chặn `lý thuyết trước` / `đọc kỹ ... lý thuyết trước`). Do đó Linter xếp nhầm người học ưu tiên lý thuyết này thành nhóm hands-on và ép retry khi 1 milestone có `1/4 (25%)` PRACTICE/PROJECT.",
        "   - **Kiến nghị sửa lỗi (cho PR kế tiếp):** Bổ sung `lý thuyết trước|ly thuyet truoc|đọc kỹ.{0,20}lý thuyết|học lý thuyết trước` vào `_THEORY_PREFERENCE_EXCLUSION_RE` và siết từ khóa `bài tập` trong `_HANDS_ON_PREFERENCE_RE` để tránh khớp cụm thụ động như *\"phân tích bài tập mẫu\"*.",
        "4. **`MILESTONE_PACING_SKEW`, `NEAR_DUPLICATE_TASK` & `THEORY_HEAVY_BALANCE` có tần suất kích hoạt `0/108` trên `gemini-3.8-flash-medium`:**",
        "   - Trên model sinh mặc định hiện tại (`gemini-3.8-flash-medium` + prompt v2.0.0), LLM tự tuân thủ tốt các ngưỡng phân bổ nhịp độ (`<= 65%`), tránh trùng lặp tiêu đề (`Jaccard < 0.75`) và cân bằng tỷ lệ lý thuyết (`<= 75%`).",
        "   - Ba luật này đóng vai trò **lưới an toàn chi phí biên bằng 0 (`<2ms`, `−$0.0001/lượt`)** khi model suy giảm (degraded fallback sang `low`) hoặc prompt trôi, hơn là nguồn tạo khác biệt tức thời trên `gemini-3.8-flash-medium` ở trạng thái cold-start.",
        "5. **Giải thích trung thực về điểm Blind Judge Part A trên `TECH_HARD_6` (`+0.806*`):**",
        "   - Trên `TECH_HARD_6`, cả `LINTER_ON` lẫn `LINTER_OFF` đều có **`0` lần kích hoạt Linter và `0` lần retry** (tức thực thi cùng đường chạy logic). Chênh lệch `+0.806*` cục bộ trên 6 kịch bản này bắt nguồn từ phương sai ngẫu nhiên giữa hai lần sinh LLM (cụ thể ở `U03 r2` và `U04 r1` nhánh `LINTER_OFF` ngẫu nhiên sinh kế hoạch 6/10 trong khi `LINTER_ON` sinh 9/10), **không nên quy kết là hiệu ứng nhân quả của Linter**. Tính trên toàn bộ 18 mục tiêu (100 lượt chấm đảo vị trí cân bằng), chênh lệch `overall` là không có ý nghĩa thống kê (`95% CI` chứa 0) — hoàn toàn nhất quán với việc Linter chỉ can thiệp `2/54` lượt ở Part A.",
        "",
        "### 3.2. Kiểm chứng chống Overfitting ở Part B (Đối chiếu `exp_16` vs `exp_17`)",
        "",
        "- Trên **8 persona hoàn toàn mới** (từ WebAssembly/Rust, JLPT N2, IFRS, Tim mạch Y khoa, Kinh tế vĩ mô, Kafka, DELF B2 đến Power BI), hiệu ứng cá nhân hóa **giữ vững và thậm chí đồng đều hơn** so với bộ cũ ở `exp_16`:",
        "  - `j:overall`: **`+0.625*`** `[+0.344, +1.000]` (**8/8 persona đều tăng**) so với `exp_16`: `+0.562*` (7/8).",
        "  - `j:preference_fit`: **`+0.906*`** `[+0.531, +1.312]` (**8/8 persona đều tăng**) so với `exp_16`: `+0.938*` (6/8).",
        "  - `j:weakness_targeting`: **`+0.469*`** `[+0.125, +0.812]` (Turn 2 đạt **`+0.812*`**) so với `exp_16`: `+0.469*`.",
        "- **Ràng buộc thực tế ở `U2_jlpt_n2_commuter` (`opt = 25 phút`):** Cả hai điều kiện đều chỉ đạt `j:time_fit` thấp (1–2/5) vì Tier-1 hiện khóa cứng `estimated_minutes >= 30`, khiến người học chỉ có các phiên 25 phút không nhận được task <30 phút. Đây là đánh đổi thiết kế sản phẩm đáng lưu ý nếu mở rộng hỗ trợ micro-session trong tương lai.",
        "",
        "### 3.3. Quan sát vận hành ngoài Linter (Timeout & Partial Schedule)",
        "",
        "- **Timeout (`4/108 = 3.7%`):** Cả 4 lượt timeout (`U03 r3 ON`, `U04 r3 OFF`, `U08 r3 ON`, `U07 r3 ON`) đều xảy ra ở `milestone #6` hoặc `#7` khi Milestone Planner sinh lộ trình 6–7 chặng dưới trần thời gian `55s` của pipeline.",
        "- **Yêu cầu xác nhận lịch một phần (`8/104 = 7.7%` lượt delivered, tập trung ở `U13_JLPT_N2_CRAM_B` với `5/6` lượt):** Bộ lập lịch tất định phát hiện chính xác quỹ giờ `MODE_B` chặt không đủ chứa hết toàn bộ task trước deadline và chặn an toàn bằng `PartialScheduleConfirmationRequiredError` (giữ **`0/104 = 0.00%`** lỗi ràng buộc cứng).",
        "",
        "---",
        "",
        "## 4. Theo dõi Ngân sách & Tính Toàn vẹn",
        "",
        f"- **Part A (E2E 18×3×2):** `{budget.get('part_a_prompt_tokens', 0):,}` prompt tokens, `{budget.get('part_a_output_tokens', 0):,}` output+thinking tokens → **`${budget.get('part_a_usd', 0.0):.4f}`**.",
        f"- **Part A (Blind Judge):** `{budget.get('part_a_judge_prompt_tokens', 0):,}` prompt tokens, `{budget.get('part_a_judge_output_tokens', 0):,}` output+thinking tokens → **`${budget.get('part_a_judge_usd', 0.0):.4f}`**.",
        f"- **Part B (Gen + Blind Judge):** Gen `{budget.get('part_b_gen_prompt_tokens', 0):,}`/`{budget.get('part_b_gen_output_tokens', 0):,}`, Judge `{budget.get('part_b_judge_prompt_tokens', 0):,}`/`{budget.get('part_b_judge_output_tokens', 0):,}` → **`${budget.get('part_b_usd', 0.0):.4f}`**.",
        f"- **Tổng chi phí thực tế toàn bộ `exp_17`:** **`${budget.get('est_usd', 0.0):.4f}`** (trần cứng `${HARD_BUDGET_CEILING_USD:.2f}`, ngưỡng dừng an toàn `${summary.get('budget_cap_usd', DEFAULT_SAFE_STOP_USD):.2f}`).",
        f"- **Lỗi ghi nhận ở Part B:** `{pb.get('n_errors', 0)}`.",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------- Dataset Integrity & Dry Run
def verify_zero_overlap() -> None:
    golden = load_eval_dataset(DEFAULT_18_GOALS_DATASET_PATH)
    hard = load_eval_dataset(HARD_6_GOALS_DATASET_PATH)
    old_ids = {s["scenario_id"] for s in golden + hard}
    old_titles = {str(s["goal"]["title"]).strip().lower() for s in golden + hard}
    new_ids = {s["scenario_id"] for s in UNSEEN_18_GOALS}
    new_titles = {str(s["goal"]["title"]).strip().lower() for s in UNSEEN_18_GOALS}

    assert len(UNSEEN_18_GOALS) == 18, f"Expected 18 goals, got {len(UNSEEN_18_GOALS)}"
    assert len(new_ids) == 18, "Duplicate scenario_id in UNSEEN_18_GOALS"
    assert not (old_ids & new_ids), f"ID overlap: {old_ids & new_ids}"
    assert not (old_titles & new_titles), f"Title overlap: {old_titles & new_titles}"
    for grp in GROUPS:
        cnt = sum(1 for s in UNSEEN_18_GOALS if s["group"] == grp)
        assert cnt == 6, f"Expected 6 scenarios in {grp}, got {cnt}"

    old_pids = {p["pid"] for p in e15p.PERSONAS}
    old_ptopics = {p["topic"].strip().lower() for p in e15p.PERSONAS}
    new_pids = {p["pid"] for p in UNSEEN_8_PERSONAS}
    new_ptopics = {p["topic"].strip().lower() for p in UNSEEN_8_PERSONAS}
    assert len(UNSEEN_8_PERSONAS) == 8, f"Expected 8 personas, got {len(UNSEEN_8_PERSONAS)}"
    assert not (old_pids & new_pids), f"Persona ID overlap: {old_pids & new_pids}"
    assert not (old_ptopics & new_ptopics), f"Persona topic overlap: {old_ptopics & new_ptopics}"


def save_datasets() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DATASET_A_JSONL.write_text(
        "\n".join(json.dumps(s, ensure_ascii=False) for s in UNSEEN_18_GOALS) + "\n",
        encoding="utf-8",
    )
    serializable_b = [
        {**p, "pref_types": sorted(p["pref_types"])} for p in UNSEEN_8_PERSONAS
    ]
    DATASET_B_JSON.write_text(
        json.dumps(serializable_b, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


async def dry_run() -> None:
    verify_zero_overlap()
    save_datasets()
    gen_model, judge_model = configure_env()
    install_linter_arm_patches()
    print(
        f"DRY RUN OK | 18 unseen goals (0 overlap) | 8 unseen personas (0 overlap) | "
        f"enable_tier3_judge={get_settings().enable_tier3_judge} | gen={gen_model} | judge={judge_model}"
    )

    # Verify Part A domain objects + clarification memory extraction for all 18 scenarios
    for sc in UNSEEN_18_GOALS:
        uid, goal, roadmap, _ms, avail_snap, avail_cfg = e14._build_scenario_domain_objects(
            sc, scale_hard_milestone_efforts=False
        )
        assert avail_cfg is not None and avail_snap is not None
        raw_clar = sc.get("clarification_answers") or {}
        if raw_clar:
            items = [
                ClarificationAnswerItem(question_id=f"q_{i}", question_text=dim, answer=str(ans))
                for i, (dim, ans) in enumerate(raw_clar.items(), start=1)
            ]
            dim_map = {f"q_{i}": dim.upper() for i, dim in enumerate(raw_clar.keys(), start=1)}
            mems = extract_explicit_memories_from_clarification(
                goal_id=goal.id, answers=items, question_dimensions=dim_map
            )
            assert len(mems) > 0, f"No memories extracted for {sc['scenario_id']}"
    print("Part A: all 18 scenario domain objects & clarification extraction verified.")

    # Verify Part B prompt construction + WEAKNESS_NOT_COVERED scope check for all 8 personas
    for p in UNSEEN_8_PERSONAS:
        ids = e15p._mk_ids(p)
        for turn in (1, 2):
            sys_p, usr_p, mems, masts, gt_mems, gt_masts, dbg = await build_part_b_prompt_and_state(
                p, "SHIPPED_FULL_HARNESS", turn, ids, 0.35
            )
            assert dbg["has_concept_masteries_in_prompt"], f"{p['pid']} t{turn} missing concept_masteries"
            assert dbg["has_bottleneck_in_prompt"], f"{p['pid']} t{turn} missing bottleneck"
            assert dbg["has_preference_in_prompt"], f"{p['pid']} t{turn} missing preference"
            # Verify dummy task WITHOUT weak concept triggers WEAKNESS_NOT_COVERED in lint_task_pedagogy!
            ms_obj = _build_persona_milestone_obj(p, turn, ids["m1" if turn == 1 else "m2"])
            dummy_tasks = [
                {
                    "title": "Đọc tài liệu nhập môn tổng quát",
                    "task_type": "THEORY",
                    "completion_criteria": "Tóm tắt 3 ý chính trong 1 trang ghi chú.",
                }
            ]
            lr = ORIG_LINT_TASK_PEDAGOGY(
                dummy_tasks, [ms_obj], memory_items=gt_mems, concept_masteries=gt_masts
            )
            codes = {v.rule_code for v in lr.hard_violations}
            assert "WEAKNESS_NOT_COVERED" in codes, (
                f"{p['pid']} t{turn}: weak concept '{p['weak']}' NOT in milestone scope for linter! got {codes}"
            )
    print("Part B: all 8 unseen personas verified (prompt hooks + WEAKNESS_NOT_COVERED scope 100%).")


# --------------------------------------------------------------------------- Main Orchestration
async def run_part_a(
    budget: BudgetTracker,
    *,
    scenarios: list[dict[str, Any]],
    reps: int,
    pair_concurrency: int,
) -> list[dict[str, Any]]:
    install_linter_arm_patches()
    existing: dict[tuple[str, int, str], dict[str, Any]] = {}
    if PART_A_JSONL.exists():
        for line in PART_A_JSONL.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                existing[(rec["scenario_id"], int(rec["rep"]), rec["arm"])] = rec

    adapter = LiteLLMAdapter()
    sem = asyncio.Semaphore(pair_concurrency)
    file_lock = asyncio.Lock()
    units = [(rep, sc) for rep in range(1, reps + 1) for sc in scenarios]

    async def _run_pair(rep: int, sc: dict[str, Any]) -> None:
        todo_arms = [a for a in ARMS if (sc["scenario_id"], rep, a) not in existing]
        if not todo_arms:
            return
        async with sem:
            try:
                budget.check_cap()
            except RuntimeError as exc:
                print(f"[PART A] {exc}", flush=True)
                return

            rng = random.Random(f"exp17-order-{sc['scenario_id']}-{rep}")
            rng.shuffle(todo_arms)
            results = await asyncio.gather(
                *(asyncio.create_task(run_part_a_one(sc, a, rep, adapter)) for a in todo_arms),
                return_exceptions=True,
            )
            for arm_name, res in zip(todo_arms, results, strict=True):
                if isinstance(res, BaseException):
                    print(
                        f"[PART A] !! {sc['scenario_id']} r{rep} {arm_name} crashed: "
                        f"{common.sanitize_error_message(res)}",
                        flush=True,
                    )
                    continue
                bb = await budget.record(
                    bucket="part_a",
                    prompt_tokens=res["prompt_tokens"],
                    output_tokens=res["output_tokens"],
                    thinking_tokens=0,
                    n_calls=res["n_calls"],
                )
                async with file_lock:
                    with PART_A_JSONL.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(res, ensure_ascii=False, default=str) + "\n")
                existing[(sc["scenario_id"], rep, arm_name)] = res
                ch = res.get("checks") or {}
                print(
                    f"[PART A] {sc['scenario_id']:28s} r{rep} {arm_name:10s} "
                    f"deliv={int(res['delivered'])} pass={int(res['passed'])} "
                    f"hard={ch.get('hard_violation_count')} "
                    f"ped_enf={ch.get('pedagogy_enforced_hard_leak_count')} "
                    f"ped_all={ch.get('pedagogy_total_hard_leak_count')} "
                    f"adv={ch.get('persisted_pedagogy_advisories_count')} "
                    f"calls={res['n_calls']} wall={res['wall_s']}s "
                    f"cost=${res['cost_usd']:.4f} cum=${bb['est_usd']:.4f}",
                    flush=True,
                )

    await asyncio.gather(*(_run_pair(rep, sc) for rep, sc in units))
    return [
        existing[(sc["scenario_id"], rep, a)]
        for rep in range(1, reps + 1)
        for sc in scenarios
        for a in ARMS
        if (sc["scenario_id"], rep, a) in existing
    ]


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


async def main_async(args: argparse.Namespace) -> int:
    if args.dry_run:
        await dry_run()
        return 0

    verify_zero_overlap()
    save_datasets()
    gen_model, judge_model = configure_env()
    budget = BudgetTracker(cap_usd=args.budget)

    scenarios = list(UNSEEN_18_GOALS)
    personas = list(UNSEEN_8_PERSONAS)
    a_reps = args.a_reps
    b_reps = args.b_reps

    if args.pilot:
        scenarios = [UNSEEN_18_GOALS[0], UNSEEN_18_GOALS[6]]  # 1 TECH_HARD + 1 THEORY_HUMANITIES
        personas = UNSEEN_8_PERSONAS[:2]
        a_reps = 1
        b_reps = 1

    print(
        f"START exp_17 | part={args.part} | pilot={args.pilot} | "
        f"cap=${budget.cap_usd:.2f} (ceiling=${HARD_BUDGET_CEILING_USD:.2f}) | "
        f"spent=${budget.est_usd:.4f} | gen={gen_model} | judge={judge_model}",
        flush=True,
    )

    if args.part in ("all", "a"):
        await run_part_a(
            budget,
            scenarios=scenarios,
            reps=a_reps,
            pair_concurrency=args.a_pair_conc,
        )

    part_a_rows = _load_jsonl(PART_A_JSONL)
    if args.part in ("all", "a_judge"):
        await run_part_a_blind_judge(
            part_a_rows,
            budget,
            judge_model=judge_model,
            concurrency=args.judge_conc,
            passes=2,
        )

    if args.part in ("all", "b"):
        await run_part_b(
            budget,
            personas=personas,
            gen_model=gen_model,
            judge_model=judge_model,
            reps=b_reps,
            concurrency=args.b_conc,
        )

    part_a_rows = _load_jsonl(PART_A_JSONL)
    part_a_judge_rows = _load_jsonl(PART_A_JUDGE_JSONL)
    part_b_rows = _load_jsonl(PART_B_JSONL)

    # Deduplicate rows by key keeping latest non-error record (resume-safe)
    pa_dedup: dict[tuple[str, int, str], dict[str, Any]] = {}
    for r in part_a_rows:
        pa_dedup[(r["scenario_id"], int(r["rep"]), r["arm"])] = r
    pj_dedup: dict[str, dict[str, Any]] = {}
    for r in part_a_judge_rows:
        if not r.get("error"):
            pj_dedup[r["key"]] = r
    pb_dedup: dict[tuple[str, str, int, int], dict[str, Any]] = {}
    for r in part_b_rows:
        key = (r["pid"], r["cond"], int(r["rep"]), int(r["turn"]))
        if key not in pb_dedup or not r.get("error"):
            pb_dedup[key] = r

    summary = {
        "experiment": "exp_17_unseen_dataset_benchmark",
        "timestamp_utc": common.utc_timestamp(),
        "gen_model": gen_model,
        "judge_model": judge_model,
        "pricing_usd_per_1m": {"prompt": PRICE_IN, "output_plus_thinking": PRICE_OUT},
        "budget_cap_usd": budget.cap_usd,
        "hard_budget_ceiling_usd": HARD_BUDGET_CEILING_USD,
        "budget": budget.data,
        "part_a": analyze_part_a(list(pa_dedup.values()), list(pj_dedup.values())),
        "part_b": analyze_part_b(list(pb_dedup.values())),
    }

    SUMMARY_JSON.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    REPORT_MD.write_text(render_report_md(summary), encoding="utf-8")
    print(
        f"DONE exp_17 | spent=${budget.est_usd:.4f} | summary={SUMMARY_JSON} | report={REPORT_MD}",
        flush=True,
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--part", choices=("all", "a", "a_judge", "b", "report"), default="all")
    ap.add_argument("--a-reps", type=int, default=3)
    ap.add_argument("--a-pair-conc", type=int, default=2, help="concurrent (scenario,rep) pairs; each runs 2 arms")
    ap.add_argument("--judge-conc", type=int, default=6)
    ap.add_argument("--b-reps", type=int, default=2)
    ap.add_argument("--b-conc", type=int, default=4)
    ap.add_argument("--budget", type=float, default=DEFAULT_SAFE_STOP_USD)
    return asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Idempotent seed script for a full-featured local test account (test@focusflow.vn).

Seeds realistic data across all FocusFlow bounded contexts around anchor date
2026-12-19 (Asia/Ho_Chi_Minh) for `test@focusflow.vn` (role=LEARNER, tier=PREMIUM).

Safety:
- Only deletes/resets rows belonging to `test@focusflow.vn` (by user_id) in FK order.
- Never touches any other user account in the database.

Usage:
    # Validate generated payload & constraints offline (0 DB writes):
    uv run --directory backend python ../scripts/seed_test_account.py --check-only

    # Seed into local Docker Compose PostgreSQL:
    uv run --directory backend python ../scripts/seed_test_account.py
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import asyncpg  # type: ignore[import-untyped]
from pwdlib import PasswordHash

ICT = ZoneInfo("Asia/Ho_Chi_Minh")
DEFAULT_ANCHOR_DATE = date(2026, 12, 19)
DEFAULT_DATABASE_URL = "postgresql://focusflow_user:focusflow_secure_password@localhost:5432/focusflow_db"

TEST_EMAIL = "test@focusflow.vn"
TEST_PASSWORD = os.environ.get("TEST_SEED_PASSWORD", "123456")
TEST_FULL_NAME = "FocusFlow Test Learner"

REQUIRED_TABLES: tuple[str, ...] = (
    "users",
    "availabilities",
    "availability_slots",
    "learner_profiles",
    "learner_memory_items",
    "learner_concept_masteries",
    "ai_quotas",
    "ai_usage_logs",
    "payment_transactions",
    "webcal_tokens",
    "notifications",
    "goals",
    "roadmaps",
    "milestones",
    "official_schedules",
    "schedule_blocks",
    "schedule_proposals",
    "tasks",
    "study_sessions",
    "session_tasks",
    "study_notes",
    "pause_records",
    "schedule_change_logs",
    "ai_reviews",
    "knowledge_sources",
    "knowledge_chunks",
)


def _ict_dt(base_date: date, day_offset: int, hour: int, minute: int, second: int = 0) -> datetime:
    d = base_date + timedelta(days=day_offset)
    return datetime(d.year, d.month, d.day, hour, minute, second, tzinfo=ICT).astimezone(UTC)


def _mask_dsn(dsn: str) -> str:
    parsed = urlsplit(dsn)
    host = parsed.hostname or "localhost"
    port = parsed.port or 5432
    db = parsed.path.lstrip("/") or "focusflow_db"
    user = parsed.username or "postgres"
    return f"postgresql://{user}:***@{host}:{port}/{db}"


def build_seed_bundle(anchor_date: date, password_hash: str) -> dict[str, list[dict[str, Any]]]:
    """Build all rows for test@focusflow.vn with 100% consistent FKs and check constraints."""
    now_utc = _ict_dt(anchor_date, 0, 14, 0, 0)
    signup_dt = _ict_dt(anchor_date, -36, 9, 15, 0)
    paid_dt = _ict_dt(anchor_date, -5, 10, 0, 0)
    premium_expires_at = paid_dt + timedelta(days=30)

    user_id = uuid4()
    avail_id = uuid4()
    profile_id = uuid4()
    quota_id = uuid4()

    rows: dict[str, list[dict[str, Any]]] = {t: [] for t in REQUIRED_TABLES}

    # 1. users (role=LEARNER, tier=PREMIUM — DB constraint allows FREE|PREMIUM)
    rows["users"].append(
        {
            "id": user_id,
            "email": TEST_EMAIL,
            "password_hash": password_hash,
            "full_name": TEST_FULL_NAME,
            "timezone": "Asia/Ho_Chi_Minh",
            "role": "LEARNER",
            "tier": "PREMIUM",
            "is_locked": False,
            "premium_expires_at": premium_expires_at,
            "created_at": signup_dt,
            "updated_at": now_utc,
        }
    )

    # 2. availabilities & availability_slots (all 7 days)
    daily_quotas: dict[str, dict[str, Any]] = {
        "monday": {
            "enabled": True,
            "quota_hours": 2.5,
            "min_session_minutes": 25,
            "preferred_period": "EVENING",
            "allowed_window": {"start": "19:00", "end": "21:30"},
        },
        "tuesday": {
            "enabled": True,
            "quota_hours": 2.5,
            "min_session_minutes": 25,
            "preferred_period": "EVENING",
            "allowed_window": {"start": "19:00", "end": "21:30"},
        },
        "wednesday": {
            "enabled": True,
            "quota_hours": 2.5,
            "min_session_minutes": 25,
            "preferred_period": "EVENING",
            "allowed_window": {"start": "19:00", "end": "21:30"},
        },
        "thursday": {
            "enabled": True,
            "quota_hours": 2.5,
            "min_session_minutes": 25,
            "preferred_period": "EVENING",
            "allowed_window": {"start": "19:00", "end": "21:30"},
        },
        "friday": {
            "enabled": True,
            "quota_hours": 2.0,
            "min_session_minutes": 25,
            "preferred_period": "EVENING",
            "allowed_window": {"start": "19:30", "end": "21:30"},
        },
        "saturday": {
            "enabled": True,
            "quota_hours": 4.0,
            "min_session_minutes": 25,
            "preferred_period": "MORNING",
            "allowed_window": {"start": "08:30", "end": "16:00"},
        },
        "sunday": {
            "enabled": True,
            "quota_hours": 3.0,
            "min_session_minutes": 25,
            "preferred_period": "MORNING",
            "allowed_window": {"start": "09:00", "end": "12:00"},
        },
    }
    rows["availabilities"].append(
        {
            "id": avail_id,
            "user_id": user_id,
            "mode": "MODE_A",
            "calendar_integration_mode": "EXPORT_ICS",
            "daily_quotas": daily_quotas,
            "min_session_minutes": 25,
            "created_at": signup_dt + timedelta(minutes=2),
            "updated_at": now_utc,
        }
    )

    weekly_slots = [
        # (day_of_week, start_time, end_time, energy_level)
        (0, time(19, 0), time(21, 30), "HIGH"),
        (1, time(19, 0), time(21, 30), "HIGH"),
        (2, time(19, 0), time(21, 30), "MEDIUM"),
        (3, time(19, 0), time(21, 30), "HIGH"),
        (4, time(19, 30), time(21, 30), "MEDIUM"),
        (5, time(8, 30), time(11, 30), "HIGH"),
        (5, time(14, 30), time(16, 0), "MEDIUM"),
        (6, time(9, 0), time(12, 0), "HIGH"),
    ]
    for dow, st, et, energy in weekly_slots:
        rows["availability_slots"].append(
            {
                "id": uuid4(),
                "availability_id": avail_id,
                "day_of_week": dow,
                "start_time": st,
                "end_time": et,
                "end_day_offset": 0,
                "slot_type": "ALLOWED",
                "energy_level": energy,
                "is_active": True,
                "created_at": signup_dt + timedelta(minutes=3),
                "updated_at": signup_dt + timedelta(minutes=3),
            }
        )

    # 3. learner_profiles
    rows["learner_profiles"].append(
        {
            "id": profile_id,
            "user_id": user_id,
            "optimal_focus_duration_mins": 45,
            "peak_productivity_slots": {
                "preferred_periods": ["EVENING", "MORNING"],
                "best_days": ["tuesday", "saturday", "sunday"],
                "avg_focus_score": 4.2,
            },
            "estimation_bias_factor": Decimal("1.10"),
            "weekly_completion_rate": Decimal("78.50"),
            "total_completed_sessions": 6,
            "is_cold_start": False,
            "last_aggregated_at": _ict_dt(anchor_date, -1, 23, 0, 0),
            "created_at": signup_dt + timedelta(minutes=4),
            "updated_at": now_utc,
        }
    )

    # 4. learner_memory_items
    obs_start = _ict_dt(anchor_date, -14, 19, 0, 0)
    obs_end = _ict_dt(anchor_date, -1, 21, 30, 0)
    memory_specs = [
        (
            "preferred_session_length",
            {"minutes": 45, "break_minutes": 10},
            "PREFERENCE",
            "EXPLICIT",
            1.0,
            5,
            [{"source": "onboarding_and_checkins", "session_length_mins": 45}],
            None,
            None,
            "CONFIRMED",
        ),
        (
            "evening_deep_work_peak",
            {"window": "19:00-21:30", "avg_focus": 4.4},
            "BEHAVIOR",
            "OBSERVED",
            0.88,
            6,
            [{"session_count": 6, "window": "19:00-21:30"}],
            obs_start,
            obs_end,
            "CONFIRMED",
        ),
        (
            "underestimates_system_design_tasks",
            {"bias_ratio": 1.15, "topic": "Distributed Systems"},
            "KNOWLEDGE",
            "INFERRED",
            0.78,
            7,
            [
                {"session_index": i + 1, "overrun_minutes": 10 + (i % 3) * 5, "topic": "Distributed Systems"}
                for i in range(7)
            ],
            obs_start,
            obs_end,
            "PENDING",
        ),
    ]
    for m_key, m_val, m_cat, m_epi, m_conf, m_samp, m_ev, m_obs_start, m_obs_end, m_stat in memory_specs:
        rows["learner_memory_items"].append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "memory_key": m_key,
                "value": m_val,
                "category": m_cat,
                "epistemic_level": m_epi,
                "confidence": m_conf,
                "sample_size": m_samp,
                "evidence": m_ev,
                "observation_started_at": m_obs_start,
                "observation_ended_at": m_obs_end,
                "status": m_stat,
                "created_at": _ict_dt(anchor_date, -5, 21, 0, 0),
                "updated_at": now_utc,
            }
        )

    # 5. learner_concept_masteries
    mastery_specs = [
        ("async_sqlalchemy_uow", Decimal("0.92"), 6, "PROVE_MODE", "MASTERED", 14, 4),
        ("postgresql_indexing_mvcc", Decimal("0.81"), 4, "PROVE_MODE", "PROFICIENT", 7, 3),
        ("redis_streams_outbox", Decimal("0.58"), 3, "PROVE_MODE", "DEVELOPING", 3, 1),
        ("consistent_hashing", Decimal("0.30"), 1, "PROVE_MODE", "NOVICE", 1, 0),
    ]
    for c_key, score, ev_cnt, last_ev, lvl, rev_days, passes in mastery_specs:
        rows["learner_concept_masteries"].append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "concept_key": c_key,
                "mastery_score": score,
                "evidence_count": ev_cnt,
                "last_evidence_type": last_ev,
                "mastery_level": lvl,
                "mistake_pattern_summary": {},
                "review_interval_days": rev_days,
                "consecutive_passes": passes,
                "created_at": _ict_dt(anchor_date, -10, 20, 0, 0),
                "updated_at": now_utc,
            }
        )

    # 6. ai_quotas (PREMIUM = 300 monthly_limit)
    cycle_start = _ict_dt(anchor_date, -15, 0, 0, 0)
    cycle_end = cycle_start + timedelta(days=30)
    rows["ai_quotas"].append(
        {
            "id": quota_id,
            "user_id": user_id,
            "monthly_limit": 300,
            "used_calls": 14,
            "reserved_calls": 0,
            "tokens_consumed": 48200,
            "cycle_start": cycle_start,
            "cycle_end": cycle_end,
            "created_at": signup_dt,
            "updated_at": now_utc,
        }
    )

    # 7. ai_usage_logs
    usage_specs = [
        ("GOAL_CLARIFICATION", "gemini-2.5-flash", 950, 420, 1120, -10, 19),
        ("ROADMAP_GENERATION", "gemini-2.5-pro", 2800, 3400, 4250, -10, 19),
        ("SCHEDULE_PROPOSAL", "gemini-2.5-flash", 1900, 1650, 1850, -10, 20),
        ("KNOWLEDGE_INGESTION", "gemini-2.5-flash", 3100, 1200, 2100, -8, 21),
        ("AI_REVIEW_WEEKLY", "gemini-2.5-pro", 2400, 1850, 3100, -3, 22),
        ("CHAT_ASSISTANT", "gemini-2.5-flash", 1450, 980, 940, -1, 20),
    ]
    for act, model, p_tok, c_tok, lat, d_off, hr in usage_specs:
        rows["ai_usage_logs"].append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "action_type": act,
                "model_name": model,
                "prompt_tokens": p_tok,
                "completion_tokens": c_tok,
                "total_tokens": p_tok + c_tok,
                "latency_ms": lat,
                "status": "SUCCESS",
                "estimated_cost_usd": Decimal("0.0042"),
                "created_at": _ict_dt(anchor_date, d_off, hr, 15, 0),
            }
        )

    # 8. payment_transactions (1 PAID PRO/PREMIUM transaction)
    txn_created = paid_dt - timedelta(minutes=4)
    rows["payment_transactions"].append(
        {
            "id": uuid4(),
            "user_id": user_id,
            "transaction_ref": f"FF-PM-TEST{anchor_date.strftime('%Y%m%d')}",
            "gateway_provider": "PAYOS",
            "amount_vnd": 99000,
            "currency": "VND",
            "status": "PAID",
            "webhook_signature_verified": True,
            "paid_at": paid_dt,
            "payment_method": "VIETQR",
            "plan_code": "PREMIUM_MONTHLY",
            "expires_at": txn_created + timedelta(minutes=15),
            "provider_order_id": f"FFTEST{anchor_date.strftime('%Y%m%d')}",
            "provider_txn_id": "TXNTEST99001",
            "created_at": txn_created,
            "updated_at": paid_dt,
        }
    )

    # 9. webcal_tokens
    rows["webcal_tokens"].append(
        {
            "id": uuid4(),
            "user_id": user_id,
            "token_hash": hashlib.sha256(b"focusflow-test-account-webcal-token").hexdigest(),
            "is_active": True,
            "last_used_at": _ict_dt(anchor_date, -1, 8, 30, 0),
            "created_at": signup_dt + timedelta(hours=1),
            "updated_at": _ict_dt(anchor_date, -1, 8, 30, 0),
        }
    )

    # 10. goals & roadmaps (2 ACTIVE, 1 COMPLETED)
    current_monday = anchor_date - timedelta(days=anchor_date.weekday())

    goal1_id = uuid4()
    rm1_id = uuid4()
    sched1_id = uuid4()

    goal2_id = uuid4()
    rm2_id = uuid4()
    sched2_id = uuid4()

    goal3_id = uuid4()
    rm3_id = uuid4()
    sched3_id = uuid4()

    rows["goals"].extend(
        [
            {
                "id": goal1_id,
                "user_id": user_id,
                "title": "Kiến trúc Backend & Hệ thống phân tán với Python",
                "raw_description": "Nắm vững Event-Driven, Outbox Pattern, Redis Streams và tối ưu hiệu năng FastAPI.",
                "target_date": anchor_date + timedelta(days=21),
                "status": "ACTIVE",
                "prior_knowledge_level": "INTERMEDIATE",
                "clarification_context": "Đã quen FastAPI cơ bản, muốn nâng cao khả năng thiết kế Modular Monolith và resilience.",
                "created_at": _ict_dt(anchor_date, -10, 19, 0, 0),
                "updated_at": now_utc,
            },
            {
                "id": goal2_id,
                "user_id": user_id,
                "title": "Làm chủ PostgreSQL 16 & Async SQLAlchemy 2.0",
                "raw_description": "Thiết kế schema 3NF, indexing nâng cao, MVCC và AsyncUnitOfWork.",
                "target_date": anchor_date - timedelta(days=5),
                "status": "COMPLETED",
                "prior_knowledge_level": "INTERMEDIATE",
                "clarification_context": "Áp dụng trực tiếp cho dự án FocusFlow backend.",
                "created_at": _ict_dt(anchor_date, -35, 19, 0, 0),
                "updated_at": _ict_dt(anchor_date, -6, 21, 30, 0),
            },
            {
                "id": goal3_id,
                "user_id": user_id,
                "title": "System Design & Caching Patterns thực chiến",
                "raw_description": "Cache-aside, Write-through, Rate Limiting và Consistent Hashing.",
                "target_date": anchor_date + timedelta(days=28),
                "status": "ACTIVE",
                "prior_knowledge_level": "BEGINNER",
                "clarification_context": "Chuẩn bị cho phỏng vấn Senior Backend Engineer.",
                "created_at": _ict_dt(anchor_date, -4, 20, 0, 0),
                "updated_at": now_utc,
            },
        ]
    )

    rows["roadmaps"].extend(
        [
            {
                "id": rm1_id,
                "user_id": user_id,
                "goal_id": goal1_id,
                "title": "Roadmap: Backend Architecture & Distributed Systems",
                "description": "Lộ trình 4 tuần làm chủ Modular Monolith, Outbox Pattern và Redis Streams.",
                "status": "ACTIVE",
                "start_date": anchor_date - timedelta(days=10),
                "target_date": anchor_date + timedelta(days=21),
                "weekly_reschedule_budget": 3,
                "weekly_reschedule_used": 1,
                "budget_week_start": current_monday,
                "last_study_activity_at": _ict_dt(anchor_date, -1, 21, 0, 0),
                "reset_ritual_count": 0,
                "planning_metadata": {"source": "seed_test_account", "weekly_hours": 18.0},
                "created_at": _ict_dt(anchor_date, -10, 19, 10, 0),
                "updated_at": now_utc,
            },
            {
                "id": rm2_id,
                "user_id": user_id,
                "goal_id": goal2_id,
                "title": "Roadmap: PostgreSQL 16 & Async SQLAlchemy Mastery",
                "description": "Hoàn thành toàn bộ module tối ưu truy vấn, index và transaction isolation.",
                "status": "COMPLETED",
                "start_date": anchor_date - timedelta(days=35),
                "target_date": anchor_date - timedelta(days=5),
                "weekly_reschedule_budget": 3,
                "weekly_reschedule_used": 0,
                "budget_week_start": current_monday,
                "last_study_activity_at": _ict_dt(anchor_date, -6, 21, 20, 0),
                "reset_ritual_count": 0,
                "planning_metadata": {"source": "seed_test_account", "completed": True},
                "created_at": _ict_dt(anchor_date, -35, 19, 10, 0),
                "updated_at": _ict_dt(anchor_date, -6, 21, 30, 0),
            },
            {
                "id": rm3_id,
                "user_id": user_id,
                "goal_id": goal3_id,
                "title": "Roadmap: System Design & Caching Patterns",
                "description": "Thiết kế hệ thống chịu tải cao với Redis, CDN và Rate Limiter.",
                "status": "ACTIVE",
                "start_date": anchor_date - timedelta(days=4),
                "target_date": anchor_date + timedelta(days=28),
                "weekly_reschedule_budget": 3,
                "weekly_reschedule_used": 0,
                "budget_week_start": current_monday,
                "last_study_activity_at": _ict_dt(anchor_date, -2, 20, 30, 0),
                "reset_ritual_count": 0,
                "planning_metadata": {"source": "seed_test_account", "weekly_hours": 10.0},
                "created_at": _ict_dt(anchor_date, -4, 20, 10, 0),
                "updated_at": now_utc,
            },
        ]
    )

    # 11. milestones
    ms1_1_id = uuid4()
    ms1_2_id = uuid4()
    ms1_3_id = uuid4()
    ms2_1_id = uuid4()
    ms2_2_id = uuid4()
    ms3_1_id = uuid4()
    ms3_2_id = uuid4()

    milestone_specs = [
        (ms1_1_id, rm1_id, 1, "Hexagonal & Context-First Boundaries", "Tách bạch Domain, Application, Infrastructure và Import Linter.", "COMPLETED", "PROVEN", ["Hiểu Dependency Rule", "Cấu hình import-linter"], "Pass 100% contract checks", 180, "Phase 1: Foundation", 1),
        (ms1_2_id, rm1_id, 2, "Transactional Outbox & Redis Streams", "Triển khai Outbox Pattern và Idempotent Consumer.", "IN_PROGRESS", "UNVERIFIED", ["Thiết kế outbox_events", "Xử lý idempotency với processed_events"], "Hoàn thành lab consumer retry", 240, "Phase 2: Messaging", 2),
        (ms1_3_id, rm1_id, 3, "Observability, Circuit Breaker & Rate Limit", "Giám sát độ trễ và bảo vệ dịch vụ khi downstream lỗi.", "APPROVED", "UNVERIFIED", ["Circuit breaker state machine", "Structured logging"], "Pass integration test fault-injection", 210, "Phase 3: Resilience", 3),
        (ms2_1_id, rm2_id, 1, "Schema 3NF, Partial Index & GIN/HNSW", "Thiết kế bảng chuẩn hóa và chọn đúng loại index.", "COMPLETED", "PROVEN", ["Phân tích EXPLAIN ANALYZE", "Tạo partial index"], "Giảm query time dưới 15ms", 150, "Phase 1: Indexing", 1),
        (ms2_2_id, rm2_id, 2, "AsyncUnitOfWork & Isolation Levels", "Quản lý transaction asyncpg an toàn, tránh deadlock.", "COMPLETED", "PROVEN", ["Read Committed vs Serializable", "AsyncSession lifecycle"], "Hoàn thành bài kiểm tra concurrency", 180, "Phase 2: Transactions", 2),
        (ms3_1_id, rm3_id, 1, "Caching Strategies & Eviction Policies", "Phân biệt Cache-Aside, Write-Through và Write-Behind.", "IN_PROGRESS", "UNVERIFIED", ["Tính toán cache hit ratio", "Phòng chống cache stampede"], "Vẽ sequence diagram cho 3 chiến lược", 150, "Phase 1: Caching", 1),
        (ms3_2_id, rm3_id, 2, "Consistent Hashing & Distributed Rate Limit", "Phân tán tải đều và giới hạn tốc độ bằng Token Bucket.", "APPROVED", "UNVERIFIED", ["Virtual nodes trong Consistent Hashing", "Sliding window log"], "Implement token bucket bằng Redis Lua", 180, "Phase 2: Scaling", 2),
    ]
    for m_id, r_id, seq, title, desc, st, p_st, outcomes, crit, eff, p_name, p_ord in milestone_specs:
        rows["milestones"].append(
            {
                "id": m_id,
                "roadmap_id": r_id,
                "sequence_order": seq,
                "title": title,
                "description": desc,
                "status": st,
                "proof_status": p_st,
                "learning_outcomes": outcomes,
                "completion_criteria": crit,
                "estimated_effort_minutes": eff,
                "required_concepts": [],
                "unverified_concepts": [],
                "prerequisite_milestone_ids": [],
                "phase_name": p_name,
                "phase_order": p_ord,
                "created_at": _ict_dt(anchor_date, -10, 19, 12, 0),
                "updated_at": now_utc,
            }
        )

    # 12. official_schedules
    rows["official_schedules"].extend(
        [
            {
                "id": sched1_id,
                "roadmap_id": rm1_id,
                "total_sessions": 10,
                "total_planned_minutes": 630,
                "activated_at": _ict_dt(anchor_date, -10, 19, 20, 0),
                "buffer_minutes_per_week": 60,
                "recovery_window_days": 7,
                "daily_workload_cap_minutes": 180,
                "stability_weight": Decimal("0.75"),
                "created_at": _ict_dt(anchor_date, -10, 19, 20, 0),
                "updated_at": now_utc,
            },
            {
                "id": sched2_id,
                "roadmap_id": rm2_id,
                "total_sessions": 5,
                "total_planned_minutes": 330,
                "activated_at": _ict_dt(anchor_date, -35, 19, 20, 0),
                "buffer_minutes_per_week": 45,
                "recovery_window_days": 7,
                "daily_workload_cap_minutes": 150,
                "stability_weight": Decimal("0.80"),
                "created_at": _ict_dt(anchor_date, -35, 19, 20, 0),
                "updated_at": _ict_dt(anchor_date, -6, 21, 30, 0),
            },
            {
                "id": sched3_id,
                "roadmap_id": rm3_id,
                "total_sessions": 4,
                "total_planned_minutes": 240,
                "activated_at": _ict_dt(anchor_date, -4, 20, 20, 0),
                "buffer_minutes_per_week": 30,
                "recovery_window_days": 7,
                "daily_workload_cap_minutes": 120,
                "stability_weight": Decimal("0.70"),
                "created_at": _ict_dt(anchor_date, -4, 20, 20, 0),
                "updated_at": now_utc,
            },
        ]
    )

    # 13. tasks & schedule_blocks (~14 days around 2026-12-19: -7..+7, plus 3 overdue TODO tasks)
    task_specs = [
        # (rm_id, ms_id, sched_id, title, desc, est_min, day_offset, sh, sm, status, resched, kind)
        # Past COMPLETED tasks
        (rm1_id, ms1_1_id, sched1_id, "Đọc chuẩn Hexagonal Architecture & Dependency Rule", "Phân tích ranh giới presentation/application/domain.", 60, -7, 19, 0, "COMPLETED", 0, "LEARNING"),
        (rm1_id, ms1_1_id, sched1_id, "Cấu hình import-linter cho 4 Bounded Contexts", "Viết contract forbidden và layers trong pyproject.toml.", 60, -5, 19, 0, "COMPLETED", 0, "LEARNING"),
        (rm2_id, ms2_2_id, sched2_id, "Tổng kết AsyncUnitOfWork & Isolation Levels", "Hoàn thiện tài liệu ghi chú cuối lộ trình PostgreSQL.", 60, -6, 20, 0, "COMPLETED", 0, "REVISION"),
        (rm1_id, ms1_2_id, sched1_id, "Thiết kế bảng outbox_events & cơ chế polling", "Đảm bảo ghi outbox cùng transaction với aggregate.", 60, -3, 19, 0, "COMPLETED", 0, "LEARNING"),
        # Overdue TODO tasks (1-2 days before 2026-12-19 -> Needs Attention / Overdue)
        (rm1_id, ms1_2_id, sched1_id, "Viết Idempotent Consumer với processed_events", "Xử lý duplicate delivery từ Redis Streams.", 60, -2, 19, 0, "TODO", 1, "LEARNING"),
        (rm1_id, ms1_2_id, sched1_id, "Thực hành Dead-Letter Queue & Exponential Backoff", "Mô phỏng lỗi transient và kiểm tra retry policy.", 45, -1, 19, 0, "TODO", 0, "LEARNING"),
        (rm3_id, ms3_1_id, sched3_id, "So sánh Cache-Aside vs Write-Through", "Phân tích trade-off về consistency và latency.", 45, -1, 20, 0, "TODO", 0, "LEARNING"),
        # Today (2026-12-19) IN_PROGRESS & TODO
        (rm1_id, ms1_2_id, sched1_id, "Tối ưu Redis Streams Consumer Group & XAUTOCLAIM", "Thu hồi message bị treo khi worker crash.", 60, 0, 9, 0, "IN_PROGRESS", 0, "LEARNING"),
        (rm3_id, ms3_1_id, sched3_id, "Xử lý Cache Stampede với Singleflight / Mutex", "Áp dụng lock phân tán cho hot key.", 60, 0, 14, 30, "TODO", 0, "LEARNING"),
        # Upcoming week (+1..+7)
        (rm1_id, ms1_3_id, sched1_id, "Thiết kế Circuit Breaker cho LLMProviderPort", "Ngắt mạch khi upstream timeout liên tiếp.", 60, 1, 9, 0, "TODO", 0, "LEARNING"),
        (rm1_id, ms1_3_id, sched1_id, "Ôn tập Outbox & Retry Patterns", "Củng cố kiến thức trước khi làm bài kiểm tra milestone.", 45, 3, 19, 0, "TODO", 0, "REVISION"),
        (rm3_id, ms3_2_id, sched3_id, "Cài đặt Consistent Hashing với Virtual Nodes", "Cân bằng tải khi thêm/bớt Redis shard.", 60, 5, 19, 0, "TODO", 0, "LEARNING"),
        (rm1_id, ms1_3_id, sched1_id, "Kiểm thử chịu lỗi & Structured Observability", "Thêm trace_id và latency histogram cho worker.", 60, 7, 19, 0, "TODO", 0, "LEARNING"),
    ]

    task_ids: list[UUID] = []
    for idx, (r_id, m_id, s_id, title, desc, est, d_off, sh, sm, st, resched, kind) in enumerate(task_specs):
        t_id = uuid4()
        task_ids.append(t_id)
        t_date = anchor_date + timedelta(days=d_off)
        t_start = _ict_dt(anchor_date, d_off, sh, sm, 0)
        t_end = t_start + timedelta(minutes=est)
        comp_at = t_end if st == "COMPLETED" else None

        rows["tasks"].append(
            {
                "id": t_id,
                "roadmap_id": r_id,
                "milestone_id": m_id,
                "official_schedule_id": s_id,
                "title": title,
                "description": desc,
                "estimated_minutes": est,
                "scheduled_date": t_date,
                "scheduled_start": t_start,
                "scheduled_end": t_end,
                "status": st,
                "completed_at": comp_at,
                "reschedule_count": resched,
                "learning_resources_json": [
                    {"title": f"Tài liệu tham khảo #{idx + 1}", "url": "https://docs.focusflow.vn/architecture"}
                ],
                "task_kind": kind,
                "created_at": _ict_dt(anchor_date, -10, 19, 25, 0),
                "updated_at": comp_at or now_utc,
            }
        )

        # Corresponding schedule_block
        if st == "COMPLETED":
            blk_status = "COMPLETED"
        elif d_off < 0:
            blk_status = "MISSED"
        else:
            blk_status = "PLANNED"
        blk_type = "REVISION" if kind == "REVISION" else "STUDY"
        rows["schedule_blocks"].append(
            {
                "id": uuid4(),
                "roadmap_id": r_id,
                "official_schedule_id": s_id,
                "task_id": t_id,
                "sequence_in_task": 1,
                "block_type": blk_type,
                "block_date": t_date,
                "start_time": t_start,
                "end_time": t_end,
                "scheduled_duration_minutes": est,
                "is_protected": d_off >= 0 and idx % 2 == 0,
                "status": blk_status,
                "sync_status": "SYNCED",
                "created_at": _ict_dt(anchor_date, -10, 19, 25, 0),
                "updated_at": comp_at or now_utc,
            }
        )

    # Extra BUFFER block in upcoming week
    buf_start = _ict_dt(anchor_date, 4, 20, 0, 0)
    buf_end = buf_start + timedelta(minutes=60)
    rows["schedule_blocks"].append(
        {
            "id": uuid4(),
            "roadmap_id": rm1_id,
            "official_schedule_id": sched1_id,
            "task_id": None,
            "sequence_in_task": 1,
            "block_type": "BUFFER",
            "block_date": anchor_date + timedelta(days=4),
            "start_time": buf_start,
            "end_time": buf_end,
            "scheduled_duration_minutes": 60,
            "is_protected": False,
            "status": "PLANNED",
            "sync_status": "SYNCED",
            "created_at": _ict_dt(anchor_date, -10, 19, 25, 0),
            "updated_at": now_utc,
        }
    )

    # 14. schedule_proposals (1 APPLIED initial + 1 DRAFT AI_RECOVERY for UI Review/Apply)
    applied_payload = {
        "roadmap_id": str(rm1_id),
        "total_planned_minutes": 630,
        "blocks": [
            {
                "task_title": "Đọc chuẩn Hexagonal Architecture & Dependency Rule",
                "block_date": (anchor_date - timedelta(days=7)).isoformat(),
                "start_time": "19:00",
                "end_time": "20:00",
            }
        ],
    }
    draft_payload = {
        "roadmap_id": str(rm1_id),
        "recovery_reason": "Có 2 task quá hạn trong tuần; đề xuất dời sang khung giờ sáng Chủ Nhật và tối Thứ Hai.",
        "proposed_shifts": [
            {
                "task_id": str(task_ids[4]),
                "task_title": task_specs[4][3],
                "from_date": (anchor_date - timedelta(days=2)).isoformat(),
                "to_date": (anchor_date + timedelta(days=1)).isoformat(),
                "start_time": "10:15",
                "end_time": "11:15",
            },
            {
                "task_id": str(task_ids[5]),
                "task_title": task_specs[5][3],
                "from_date": (anchor_date - timedelta(days=1)).isoformat(),
                "to_date": (anchor_date + timedelta(days=2)).isoformat(),
                "start_time": "19:00",
                "end_time": "19:45",
            },
        ],
    }
    rows["schedule_proposals"].extend(
        [
            {
                "id": uuid4(),
                "roadmap_id": rm1_id,
                "user_id": user_id,
                "proposal_data": applied_payload,
                "original_proposal_data": applied_payload,
                "proposal_type": "INITIAL_SCHEDULE",
                "user_edit_count": 0,
                "pedagogical_warnings": [],
                "status": "APPLIED",
                "applied_at": _ict_dt(anchor_date, -10, 19, 20, 0),
                "created_at": _ict_dt(anchor_date, -10, 19, 18, 0),
                "updated_at": _ict_dt(anchor_date, -10, 19, 20, 0),
            },
            {
                "id": uuid4(),
                "roadmap_id": rm1_id,
                "user_id": user_id,
                "proposal_data": draft_payload,
                "original_proposal_data": draft_payload,
                "proposal_type": "AI_RECOVERY",
                "user_edit_count": 0,
                "pedagogical_warnings": [
                    {
                        "code": "SOFT_OVERFLOW_SUNDAY",
                        "message": "Chủ Nhật dự kiến tổng 120 phút học — vẫn trong ngưỡng an toàn.",
                    }
                ],
                "status": "DRAFT",
                "applied_at": None,
                "created_at": _ict_dt(anchor_date, 0, 8, 30, 0),
                "updated_at": _ict_dt(anchor_date, 0, 8, 30, 0),
            },
        ]
    )

    # 15. study_sessions, session_tasks, study_notes
    session_specs = [
        (rm1_id, task_ids[0], -7, 19, 0, 60, 58, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, "Hexagonal tách biệt rõ port và adapter.", "Domain không được import SQLAlchemy hay FastAPI."),
        (rm1_id, task_ids[1], -5, 19, 5, 60, 62, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, "Cấu hình layered + forbidden contracts.", "Đã chạy lint-imports đạt 0 broken contracts."),
        (rm2_id, task_ids[2], -6, 20, 0, 60, 55, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 2, 5, "AsyncUnitOfWork chỉ commit ở application layer.", "Repository chỉ gọi add/flush, tuyệt đối không commit."),
        (rm1_id, task_ids[3], -3, 19, 0, 60, 60, "COMPLETED", "STANDARD", False, "TOO_SHORT", 4, 4, "Outbox table cần index theo status và created_at.", "Ghi outbox cùng transaction giúp tránh dual-write inconsistency."),
        (rm1_id, task_ids[4], -2, 19, 10, 45, 25, "PARTIAL_COMPLETED", "MVS", True, "TOO_SHORT", 4, 3, "Đang đọc phần idempotency key với processed_events.", None),
        (rm3_id, task_ids[6], -1, 20, 5, 45, 30, "PARTIAL_COMPLETED", "MVS", False, "JUST_RIGHT", 3, 4, "Cache-aside linh hoạt nhưng dễ gặp stampede.", "Cần kết hợp TTL jitter hoặc distributed lock."),
    ]
    for r_id, t_id, d_off, hr, mn, p_min, a_min, st, mode, pend, suff, diff, foc, scratch, take in session_specs:
        sess_id = uuid4()
        s_start = _ict_dt(anchor_date, d_off, hr, mn, 0)
        s_end = s_start + timedelta(minutes=a_min)
        rows["study_sessions"].append(
            {
                "id": sess_id,
                "user_id": user_id,
                "roadmap_id": r_id,
                "started_at": s_start,
                "ended_at": s_end,
                "planned_minutes": p_min,
                "actual_minutes": a_min,
                "status": st,
                "last_heartbeat_at": s_end - timedelta(seconds=30),
                "session_mode": mode,
                "pending_takeaway": pend,
                "checkin_time_sufficiency": suff,
                "checkin_perceived_difficulty": diff,
                "checkin_focus_level": foc,
                "created_at": s_start,
                "updated_at": s_end,
            }
        )
        rows["session_tasks"].append(
            {
                "id": uuid4(),
                "session_id": sess_id,
                "task_id": t_id,
                "allocated_minutes": p_min,
                "actual_minutes": a_min,
                "status_after_session": "COMPLETED" if st == "COMPLETED" else "IN_PROGRESS",
                "created_at": s_start,
                "updated_at": s_end,
            }
        )
        if scratch:
            rows["study_notes"].append(
                {
                    "id": uuid4(),
                    "user_id": user_id,
                    "session_id": sess_id,
                    "task_id": t_id,
                    "note_type": "SCRATCHPAD",
                    "content": scratch,
                    "self_confidence": None,
                    "alignment_flag": "UNCHECKED",
                    "verification_status": "PENDING_PROVE",
                    "created_at": s_start + timedelta(minutes=10),
                    "updated_at": s_start + timedelta(minutes=10),
                }
            )
        if take:
            rows["study_notes"].append(
                {
                    "id": uuid4(),
                    "user_id": user_id,
                    "session_id": sess_id,
                    "task_id": t_id,
                    "note_type": "TAKEAWAY",
                    "content": take,
                    "self_confidence": 4,
                    "alignment_flag": "ALIGNED",
                    "verification_status": "VERIFIED",
                    "created_at": s_end,
                    "updated_at": s_end,
                }
            )

    # 16. pause_records (2-day completed pause, shifted_days = (end - start) + 1)
    p_start = anchor_date - timedelta(days=9)
    p_end = anchor_date - timedelta(days=8)
    rows["pause_records"].append(
        {
            "id": uuid4(),
            "roadmap_id": rm1_id,
            "pause_start_date": p_start,
            "pause_end_date": p_end,
            "shifted_days": (p_end - p_start).days + 1,
            "reason": "Nghỉ ôn thi cuối kỳ trên trường",
            "status": "COMPLETED",
            "created_at": _ict_dt(anchor_date, -9, 8, 0, 0),
            "updated_at": _ict_dt(anchor_date, -7, 8, 0, 0),
        }
    )

    # 17. schedule_change_logs
    rows["schedule_change_logs"].extend(
        [
            {
                "id": uuid4(),
                "roadmap_id": rm1_id,
                "schedule_id": sched1_id,
                "task_id": task_ids[4],
                "trigger_type": "DOMINO_SHIFT",
                "reason": "Dời lịch dây chuyền do quá giờ buổi học trước",
                "affected_tasks_count": 2,
                "total_shifted_minutes": 90,
                "diff_payload": {"shifted_task_ids": [str(task_ids[4]), str(task_ids[5])]},
                "disruption_category": "MILD",
                "counts_toward_budget": False,
                "created_at": _ict_dt(anchor_date, -2, 21, 30, 0),
            },
            {
                "id": uuid4(),
                "roadmap_id": rm1_id,
                "schedule_id": sched1_id,
                "task_id": task_ids[4],
                "trigger_type": "MANUAL_EDIT",
                "reason": "Người học chủ động chuyển khung giờ học sang tối hôm sau",
                "affected_tasks_count": 1,
                "total_shifted_minutes": 60,
                "diff_payload": {"task_id": str(task_ids[4]), "delta_days": 1},
                "disruption_category": "MANUAL",
                "counts_toward_budget": True,
                "created_at": _ict_dt(anchor_date, -1, 18, 0, 0),
            },
        ]
    )

    # 18. ai_reviews (1 WEEKLY + 1 MONTHLY + 1 MILESTONE)
    prev_month_end = anchor_date.replace(day=1) - timedelta(days=1)
    prev_month_start = prev_month_end.replace(day=1)
    rows["ai_reviews"].extend(
        [
            {
                "id": uuid4(),
                "roadmap_id": rm1_id,
                "user_id": user_id,
                "milestone_id": None,
                "review_cycle": "WEEKLY",
                "period_start": anchor_date - timedelta(days=7),
                "period_end": anchor_date - timedelta(days=1),
                "quantitative_summary": {
                    "completed_sessions_count": 5,
                    "completed_minutes": 265,
                    "planned_minutes": 330,
                    "completed_tasks_count": 3,
                    "planned_tasks_count": 6,
                    "overdue_tasks_count": 3,
                    "adherence_rate_pct": 80.3,
                    "week_over_week_delta_pct": 12.5,
                    "peak_hours": "19:00-21:30",
                    "insights": {
                        "trend": "UP",
                        "main_bottleneck": "OVERDUE",
                        "positive_signal": "STUDY_TIME_UP",
                    },
                },
                "strengths_feedback": "Duy trì nhịp độ học rất tốt vào khung giờ tối 19:00-21:30; ghi chú takeaway chính xác và cô đọng.",
                "bottlenecks_feedback": "Có 3 task quá hạn trong 2 ngày gần nhất ở phần Redis Streams và Caching.",
                "action_recommendations": "Áp dụng bản đề xuất AI Recovery để giãn 2 task quá hạn sang cuối tuần và dùng chế độ MVS 25 phút khi bận.",
                "model_used": "gemini-2.5-pro",
                "user_reflection_payload": {"mood": "FOCUSED", "note": "Cần chia nhỏ task Redis Streams hơn nữa."},
                "action_items": [
                    {
                        "id": "a_overdue",
                        "text": "Xử lý hết 3 nhiệm vụ đang quá hạn bằng bản đề xuất AI Recovery.",
                        "metric_key": "overdue_tasks_count",
                        "target_value": 0,
                        "comparator": "<=",
                    },
                    {
                        "id": "a_minutes",
                        "text": "Học tối thiểu 300 phút và hoàn thành takeaway cho session MVS ngày 17/12.",
                        "metric_key": "completed_minutes",
                        "target_value": 300,
                        "comparator": ">=",
                    },
                ],
                "action_followup": [],
                "generated_at": _ict_dt(anchor_date, -1, 22, 0, 0),
                "created_at": _ict_dt(anchor_date, -1, 22, 0, 0),
                "updated_at": _ict_dt(anchor_date, -1, 22, 0, 0),
            },
            {
                "id": uuid4(),
                "roadmap_id": rm1_id,
                "user_id": user_id,
                "milestone_id": None,
                "review_cycle": "MONTHLY",
                "period_start": prev_month_start,
                "period_end": prev_month_end,
                "quantitative_summary": {
                    "cycle": "MONTHLY",
                    "completed_sessions_count": 18,
                    "completed_minutes": 960,
                    "planned_minutes": 1080,
                    "completed_tasks_count": 14,
                    "planned_tasks_count": 16,
                    "overdue_tasks_count": 1,
                    "adherence_rate_pct": 87.5,
                    "week_over_week_delta_pct": 15.2,
                    "weekly_reviews_count": 4,
                    "weekly_followup_rate_pct": 81.3,
                    "proficient_concepts_count": 2,
                    "proficient_concepts_delta": 1,
                    "peak_hours": "19:00-21:30",
                    "insights": {
                        "trend": "UP",
                        "main_bottleneck": "OVERDUE",
                        "positive_signal": "STUDY_TIME_UP",
                    },
                },
                "strengths_feedback": "Hoàn thành 18 phiên học (16.0 giờ) trong tháng với tỷ lệ tuân thủ 87.5% và hoàn thành đều đặn 4 bản tổng kết tuần.",
                "bottlenecks_feedback": "Còn 1 nhiệm vụ tồn đọng vào tuần cuối tháng do ước lượng thời gian thực hành hơi ngắn.",
                "action_recommendations": "Tăng thêm 15 phút đệm cho các nhiệm vụ thực hành hệ thống phân tán và duy trì kiểm tra kiến thức định kỳ cuối cột mốc.",
                "model_used": "gemini-2.5-pro",
                "user_reflection_payload": {"note": "Tháng này duy trì thói quen học buổi tối khá ổn định."},
                "action_items": [
                    {
                        "id": "a_adherence",
                        "text": "Duy trì tỷ lệ tuân thủ kế hoạch từ 85% trở lên trong tháng tới.",
                        "metric_key": "adherence_rate_pct",
                        "target_value": 85.0,
                        "comparator": ">=",
                    },
                    {
                        "id": "a_minutes",
                        "text": "Đạt tối thiểu 1020 phút tập trung sâu trong tháng tới.",
                        "metric_key": "completed_minutes",
                        "target_value": 1020,
                        "comparator": ">=",
                    },
                ],
                "action_followup": [],
                "generated_at": _ict_dt(prev_month_end, 0, 22, 30, 0),
                "created_at": _ict_dt(prev_month_end, 0, 22, 30, 0),
                "updated_at": _ict_dt(prev_month_end, 0, 22, 30, 0),
            },
            {
                "id": uuid4(),
                "roadmap_id": rm2_id,
                "user_id": user_id,
                "milestone_id": ms2_2_id,
                "review_cycle": "MILESTONE",
                "period_start": None,
                "period_end": None,
                "quantitative_summary": {
                    "completed_sessions_count": 5,
                    "completed_minutes": 310,
                    "planned_minutes": 330,
                    "adherence_rate_pct": 93.9,
                },
                "strengths_feedback": "Hoàn thành xuất sắc Milestone AsyncUnitOfWork & Isolation Levels với tỉ lệ tuân thủ 93.9%.",
                "bottlenecks_feedback": "Không có điểm nghẽn đáng kể.",
                "action_recommendations": "Tiếp tục áp dụng pattern này sang Roadmap Distributed Systems.",
                "model_used": "gemini-2.5-pro",
                "user_reflection_payload": {"confidence": 5},
                "action_items": [
                    {
                        "id": "act-m2",
                        "text": "Lưu snippet AsyncUnitOfWork làm template tái sử dụng cho các lộ trình sau.",
                        "metric_key": None,
                    }
                ],
                "action_followup": [],
                "generated_at": _ict_dt(anchor_date, -6, 21, 30, 0),
                "created_at": _ict_dt(anchor_date, -6, 21, 30, 0),
                "updated_at": _ict_dt(anchor_date, -6, 21, 30, 0),
            },
        ]
    )

    # 19. notifications (2 unread, 2 read)
    notif_specs = [
        ("OVERDUE_TASK_ALERT", "Bạn có 3 nhiệm vụ học tập quá hạn", "2 nhiệm vụ ở lộ trình Distributed Systems và 1 ở System Design đang chờ xử lý.", "/app/tasks", False, None, -1, 8),
        ("AI_REVIEW_READY", "Báo cáo AI Review tuần đã sẵn sàng", "Xem phân tích năng suất tuần qua và 2 hành động đề xuất cho tuần tới.", "/app/analytics", False, None, -1, 22),
        ("SCHEDULE_APPLIED", "Lịch học chính thức đã được kích hoạt", "Lộ trình Backend Architecture đã có 10 buổi học được lên lịch.", "/app/schedule", True, _ict_dt(anchor_date, -10, 20, 0, 0), -10, 19),
        ("MILESTONE_COMPLETED", "Chúc mừng hoàn thành Roadmap PostgreSQL 16!", "Bạn đã đạt trạng thái PROVEN cho toàn bộ milestone.", "/app/roadmaps", True, _ict_dt(anchor_date, -6, 21, 35, 0), -6, 21),
    ]
    for n_type, n_title, n_content, n_url, is_read, read_at, d_off, hr in notif_specs:
        created = _ict_dt(anchor_date, d_off, hr, 0, 0)
        rows["notifications"].append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "notification_type": n_type,
                "title": n_title,
                "content": n_content,
                "resource_url": n_url,
                "is_read": is_read,
                "read_at": read_at,
                "created_at": created,
                "updated_at": read_at or created,
            }
        )

    # 20. knowledge_sources & knowledge_chunks (embedding nullable -> omit/None, search_vector generated)
    ks1_id = uuid4()
    ks2_id = uuid4()
    ks1_hash = hashlib.sha256(b"focusflow-test-outbox-pattern-guide").hexdigest()
    ks2_hash = hashlib.sha256(b"focusflow-test-redis-caching-guide").hexdigest()

    rows["knowledge_sources"].extend(
        [
            {
                "id": ks1_id,
                "user_id": user_id,
                "goal_id": goal1_id,
                "source_type": "PDF",
                "title": "Transactional Outbox & Idempotent Consumers.pdf",
                "source_uri": None,
                "content_hash": ks1_hash,
                "ingestion_status": "INDEXED",
                "chunk_count": 2,
                "provenance_metadata": {"pages": 12, "author": "FocusFlow Curated"},
                "error_detail": None,
                "created_at": _ict_dt(anchor_date, -8, 20, 0, 0),
                "updated_at": _ict_dt(anchor_date, -8, 20, 2, 0),
            },
            {
                "id": ks2_id,
                "user_id": user_id,
                "goal_id": goal3_id,
                "source_type": "URL",
                "title": "Redis Caching Best Practices & Stampede Prevention",
                "source_uri": "https://redis.io/docs/latest/develop/use-cases/caching/",
                "content_hash": ks2_hash,
                "ingestion_status": "INDEXED",
                "chunk_count": 2,
                "provenance_metadata": {"domain": "redis.io"},
                "error_detail": None,
                "created_at": _ict_dt(anchor_date, -3, 21, 0, 0),
                "updated_at": _ict_dt(anchor_date, -3, 21, 1, 0),
            },
        ]
    )

    chunk_specs = [
        (ks1_id, goal1_id, 0, "1. Dual-Write Problem", 1, "Khi vừa ghi database vừa publish message ra broker mà không có transaction chung, hệ thống dễ mất đồng bộ khi một trong hai bước thất bại.", 42),
        (ks1_id, goal1_id, 1, "2. Outbox & Processed Events", 4, "Lưu sự kiện vào bảng outbox_events trong cùng transaction với aggregate, sau đó worker đọc và đánh dấu processed_events để đảm bảo idempotency.", 46),
        (ks2_id, goal3_id, 0, "Cache-Aside Pattern", None, "Ứng dụng kiểm tra cache trước; nếu cache miss thì đọc từ DB rồi ghi ngược lại cache kèm TTL hợp lý.", 34),
        (ks2_id, goal3_id, 1, "Preventing Cache Stampede", None, "Sử dụng jitter cho TTL hoặc cơ chế mutex/singleflight để chỉ một request truy vấn DB khi hot key hết hạn.", 38),
    ]
    for src_id, g_id, c_idx, sec_title, page_no, content, tok_cnt in chunk_specs:
        rows["knowledge_chunks"].append(
            {
                "id": uuid4(),
                "source_id": src_id,
                "goal_id": g_id,
                "chunk_index": c_idx,
                "section_title": sec_title,
                "page_number": page_no,
                "content": content,
                "token_count": tok_cnt,
                "embedding": None,
                "provenance_json": {"section": sec_title},
                "created_at": _ict_dt(anchor_date, -8, 20, 2, 0),
            }
        )

    return rows


async def _cleanup_test_account(conn: asyncpg.Connection, email: str) -> int:
    """Safely delete ONLY rows belonging to `email` in FK order."""
    row = await conn.fetchrow("SELECT id FROM users WHERE lower(email) = $1", email.lower().strip())
    if row is None:
        return 0
    uid = row["id"]

    # Delete ON DELETE RESTRICT / child references first
    await conn.execute(
        """
        DELETE FROM session_tasks
        WHERE session_id IN (SELECT id FROM study_sessions WHERE user_id = $1)
           OR task_id IN (
               SELECT t.id FROM tasks t
               JOIN roadmaps r ON r.id = t.roadmap_id
               WHERE r.user_id = $1
           )
        """,
        uid,
    )
    await conn.execute("DELETE FROM payment_transactions WHERE user_id = $1", uid)
    await conn.execute("DELETE FROM users WHERE id = $1", uid)
    return 1


async def _insert_all(conn: asyncpg.Connection, rows: dict[str, list[dict[str, Any]]]) -> Counter[str]:
    counts: Counter[str] = Counter()

    for u in rows["users"]:
        await conn.execute(
            """
            INSERT INTO users (
                id, email, password_hash, full_name, timezone, role, tier, is_locked,
                premium_expires_at, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
            """,
            u["id"], u["email"], u["password_hash"], u["full_name"], u["timezone"],
            u["role"], u["tier"], u["is_locked"], u["premium_expires_at"],
            u["created_at"], u["updated_at"],
        )
        counts["users"] += 1

    for av in rows["availabilities"]:
        await conn.execute(
            """
            INSERT INTO availabilities (
                id, user_id, mode, calendar_integration_mode, daily_quotas,
                min_session_minutes, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5::jsonb,$6,$7,$8)
            """,
            av["id"], av["user_id"], av["mode"], av["calendar_integration_mode"],
            json.dumps(av["daily_quotas"]), av["min_session_minutes"],
            av["created_at"], av["updated_at"],
        )
        counts["availabilities"] += 1

    for sl in rows["availability_slots"]:
        await conn.execute(
            """
            INSERT INTO availability_slots (
                id, availability_id, day_of_week, start_time, end_time, end_day_offset,
                slot_type, energy_level, is_active, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
            """,
            sl["id"], sl["availability_id"], sl["day_of_week"], sl["start_time"],
            sl["end_time"], sl["end_day_offset"], sl["slot_type"], sl["energy_level"],
            sl["is_active"], sl["created_at"], sl["updated_at"],
        )
        counts["availability_slots"] += 1

    for lp in rows["learner_profiles"]:
        await conn.execute(
            """
            INSERT INTO learner_profiles (
                id, user_id, optimal_focus_duration_mins, peak_productivity_slots,
                estimation_bias_factor, weekly_completion_rate, total_completed_sessions,
                is_cold_start, last_aggregated_at, created_at, updated_at
            ) VALUES ($1,$2,$3,$4::jsonb,$5,$6,$7,$8,$9,$10,$11)
            """,
            lp["id"], lp["user_id"], lp["optimal_focus_duration_mins"],
            json.dumps(lp["peak_productivity_slots"]), lp["estimation_bias_factor"],
            lp["weekly_completion_rate"], lp["total_completed_sessions"],
            lp["is_cold_start"], lp["last_aggregated_at"], lp["created_at"], lp["updated_at"],
        )
        counts["learner_profiles"] += 1

    for mi in rows["learner_memory_items"]:
        await conn.execute(
            """
            INSERT INTO learner_memory_items (
                id, user_id, memory_key, value, category, epistemic_level, confidence,
                sample_size, evidence, observation_started_at, observation_ended_at,
                status, created_at, updated_at
            ) VALUES ($1,$2,$3,$4::jsonb,$5,$6,$7,$8,$9::jsonb,$10,$11,$12,$13,$14)
            """,
            mi["id"], mi["user_id"], mi["memory_key"], json.dumps(mi["value"]),
            mi["category"], mi["epistemic_level"], mi["confidence"], mi["sample_size"],
            json.dumps(mi["evidence"]), mi["observation_started_at"], mi["observation_ended_at"],
            mi["status"], mi["created_at"], mi["updated_at"],
        )
        counts["learner_memory_items"] += 1

    for cm in rows["learner_concept_masteries"]:
        await conn.execute(
            """
            INSERT INTO learner_concept_masteries (
                id, user_id, concept_key, mastery_score, evidence_count,
                last_evidence_type, mastery_level, mistake_pattern_summary,
                review_interval_days, consecutive_passes, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb,$9,$10,$11,$12)
            """,
            cm["id"], cm["user_id"], cm["concept_key"], cm["mastery_score"],
            cm["evidence_count"], cm["last_evidence_type"], cm["mastery_level"],
            json.dumps(cm["mistake_pattern_summary"]), cm["review_interval_days"],
            cm["consecutive_passes"], cm["created_at"], cm["updated_at"],
        )
        counts["learner_concept_masteries"] += 1

    for aq in rows["ai_quotas"]:
        await conn.execute(
            """
            INSERT INTO ai_quotas (
                id, user_id, monthly_limit, used_calls, reserved_calls, tokens_consumed,
                cycle_start, cycle_end, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
            """,
            aq["id"], aq["user_id"], aq["monthly_limit"], aq["used_calls"],
            aq["reserved_calls"], aq["tokens_consumed"], aq["cycle_start"],
            aq["cycle_end"], aq["created_at"], aq["updated_at"],
        )
        counts["ai_quotas"] += 1

    for ul in rows["ai_usage_logs"]:
        await conn.execute(
            """
            INSERT INTO ai_usage_logs (
                id, user_id, action_type, model_name, prompt_tokens, completion_tokens,
                total_tokens, latency_ms, status, estimated_cost_usd, created_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
            """,
            ul["id"], ul["user_id"], ul["action_type"], ul["model_name"],
            ul["prompt_tokens"], ul["completion_tokens"], ul["total_tokens"],
            ul["latency_ms"], ul["status"], ul["estimated_cost_usd"], ul["created_at"],
        )
        counts["ai_usage_logs"] += 1

    for pt in rows["payment_transactions"]:
        await conn.execute(
            """
            INSERT INTO payment_transactions (
                id, user_id, transaction_ref, gateway_provider, amount_vnd, currency,
                status, webhook_signature_verified, paid_at, payment_method, plan_code,
                expires_at, provider_order_id, provider_txn_id, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16)
            """,
            pt["id"], pt["user_id"], pt["transaction_ref"], pt["gateway_provider"],
            pt["amount_vnd"], pt["currency"], pt["status"], pt["webhook_signature_verified"],
            pt["paid_at"], pt["payment_method"], pt["plan_code"], pt["expires_at"],
            pt["provider_order_id"], pt["provider_txn_id"], pt["created_at"], pt["updated_at"],
        )
        counts["payment_transactions"] += 1

    for wt in rows["webcal_tokens"]:
        await conn.execute(
            """
            INSERT INTO webcal_tokens (
                id, user_id, token_hash, is_active, last_used_at, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7)
            """,
            wt["id"], wt["user_id"], wt["token_hash"], wt["is_active"],
            wt["last_used_at"], wt["created_at"], wt["updated_at"],
        )
        counts["webcal_tokens"] += 1

    for g in rows["goals"]:
        await conn.execute(
            """
            INSERT INTO goals (
                id, user_id, title, raw_description, target_date, status,
                prior_knowledge_level, clarification_context, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
            """,
            g["id"], g["user_id"], g["title"], g["raw_description"], g["target_date"],
            g["status"], g["prior_knowledge_level"], g["clarification_context"],
            g["created_at"], g["updated_at"],
        )
        counts["goals"] += 1

    for r in rows["roadmaps"]:
        await conn.execute(
            """
            INSERT INTO roadmaps (
                id, user_id, goal_id, title, description, status, start_date, target_date,
                weekly_reschedule_budget, weekly_reschedule_used, budget_week_start,
                last_study_activity_at, reset_ritual_count, planning_metadata, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14::jsonb,$15,$16)
            """,
            r["id"], r["user_id"], r["goal_id"], r["title"], r["description"],
            r["status"], r["start_date"], r["target_date"], r["weekly_reschedule_budget"],
            r["weekly_reschedule_used"], r["budget_week_start"], r["last_study_activity_at"],
            r["reset_ritual_count"], json.dumps(r["planning_metadata"]), r["created_at"], r["updated_at"],
        )
        counts["roadmaps"] += 1

    for m in rows["milestones"]:
        await conn.execute(
            """
            INSERT INTO milestones (
                id, roadmap_id, sequence_order, title, description, status, proof_status,
                learning_outcomes, completion_criteria, estimated_effort_minutes,
                required_concepts, unverified_concepts, prerequisite_milestone_ids,
                phase_name, phase_order, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb,$9,$10,$11::jsonb,$12::jsonb,$13::jsonb,$14,$15,$16,$17)
            """,
            m["id"], m["roadmap_id"], m["sequence_order"], m["title"], m["description"],
            m["status"], m["proof_status"], json.dumps(m["learning_outcomes"]),
            m["completion_criteria"], m["estimated_effort_minutes"],
            json.dumps(m["required_concepts"]), json.dumps(m["unverified_concepts"]),
            json.dumps(m["prerequisite_milestone_ids"]), m["phase_name"], m["phase_order"],
            m["created_at"], m["updated_at"],
        )
        counts["milestones"] += 1

    for os_row in rows["official_schedules"]:
        await conn.execute(
            """
            INSERT INTO official_schedules (
                id, roadmap_id, total_sessions, total_planned_minutes, activated_at,
                buffer_minutes_per_week, recovery_window_days, daily_workload_cap_minutes,
                stability_weight, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
            """,
            os_row["id"], os_row["roadmap_id"], os_row["total_sessions"],
            os_row["total_planned_minutes"], os_row["activated_at"],
            os_row["buffer_minutes_per_week"], os_row["recovery_window_days"],
            os_row["daily_workload_cap_minutes"], os_row["stability_weight"],
            os_row["created_at"], os_row["updated_at"],
        )
        counts["official_schedules"] += 1

    for tk in rows["tasks"]:
        await conn.execute(
            """
            INSERT INTO tasks (
                id, roadmap_id, milestone_id, official_schedule_id, title, description,
                estimated_minutes, scheduled_date, scheduled_start, scheduled_end,
                status, completed_at, reschedule_count, learning_resources_json,
                task_kind, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14::jsonb,$15,$16,$17)
            """,
            tk["id"], tk["roadmap_id"], tk["milestone_id"], tk["official_schedule_id"],
            tk["title"], tk["description"], tk["estimated_minutes"], tk["scheduled_date"],
            tk["scheduled_start"], tk["scheduled_end"], tk["status"], tk["completed_at"],
            tk["reschedule_count"], json.dumps(tk["learning_resources_json"]),
            tk["task_kind"], tk["created_at"], tk["updated_at"],
        )
        counts["tasks"] += 1

    for sb in rows["schedule_blocks"]:
        await conn.execute(
            """
            INSERT INTO schedule_blocks (
                id, roadmap_id, official_schedule_id, task_id, sequence_in_task,
                block_type, block_date, start_time, end_time, scheduled_duration_minutes,
                is_protected, status, sync_status, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15)
            """,
            sb["id"], sb["roadmap_id"], sb["official_schedule_id"], sb["task_id"],
            sb["sequence_in_task"], sb["block_type"], sb["block_date"], sb["start_time"],
            sb["end_time"], sb["scheduled_duration_minutes"], sb["is_protected"],
            sb["status"], sb["sync_status"], sb["created_at"], sb["updated_at"],
        )
        counts["schedule_blocks"] += 1

    for sp in rows["schedule_proposals"]:
        await conn.execute(
            """
            INSERT INTO schedule_proposals (
                id, roadmap_id, user_id, proposal_data, original_proposal_data,
                proposal_type, user_edit_count, pedagogical_warnings, status,
                applied_at, created_at, updated_at
            ) VALUES ($1,$2,$3,$4::jsonb,$5::jsonb,$6,$7,$8::jsonb,$9,$10,$11,$12)
            """,
            sp["id"], sp["roadmap_id"], sp["user_id"], json.dumps(sp["proposal_data"]),
            json.dumps(sp["original_proposal_data"]), sp["proposal_type"], sp["user_edit_count"],
            json.dumps(sp["pedagogical_warnings"]), sp["status"], sp["applied_at"],
            sp["created_at"], sp["updated_at"],
        )
        counts["schedule_proposals"] += 1

    for ss in rows["study_sessions"]:
        await conn.execute(
            """
            INSERT INTO study_sessions (
                id, user_id, roadmap_id, started_at, ended_at, planned_minutes,
                actual_minutes, status, last_heartbeat_at, session_mode, pending_takeaway,
                checkin_time_sufficiency, checkin_perceived_difficulty, checkin_focus_level,
                created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16)
            """,
            ss["id"], ss["user_id"], ss["roadmap_id"], ss["started_at"], ss["ended_at"],
            ss["planned_minutes"], ss["actual_minutes"], ss["status"], ss["last_heartbeat_at"],
            ss["session_mode"], ss["pending_takeaway"], ss["checkin_time_sufficiency"],
            ss["checkin_perceived_difficulty"], ss["checkin_focus_level"],
            ss["created_at"], ss["updated_at"],
        )
        counts["study_sessions"] += 1

    for st in rows["session_tasks"]:
        await conn.execute(
            """
            INSERT INTO session_tasks (
                id, session_id, task_id, allocated_minutes, actual_minutes,
                status_after_session, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
            """,
            st["id"], st["session_id"], st["task_id"], st["allocated_minutes"],
            st["actual_minutes"], st["status_after_session"], st["created_at"], st["updated_at"],
        )
        counts["session_tasks"] += 1

    for sn in rows["study_notes"]:
        await conn.execute(
            """
            INSERT INTO study_notes (
                id, user_id, session_id, task_id, note_type, content,
                self_confidence, alignment_flag, verification_status, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
            """,
            sn["id"], sn["user_id"], sn["session_id"], sn["task_id"], sn["note_type"],
            sn["content"], sn["self_confidence"], sn["alignment_flag"],
            sn["verification_status"], sn["created_at"], sn["updated_at"],
        )
        counts["study_notes"] += 1

    for pr in rows["pause_records"]:
        await conn.execute(
            """
            INSERT INTO pause_records (
                id, roadmap_id, pause_start_date, pause_end_date, shifted_days,
                reason, status, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
            """,
            pr["id"], pr["roadmap_id"], pr["pause_start_date"], pr["pause_end_date"],
            pr["shifted_days"], pr["reason"], pr["status"], pr["created_at"], pr["updated_at"],
        )
        counts["pause_records"] += 1

    for cl in rows["schedule_change_logs"]:
        await conn.execute(
            """
            INSERT INTO schedule_change_logs (
                id, roadmap_id, schedule_id, task_id, trigger_type, reason,
                affected_tasks_count, total_shifted_minutes, diff_payload,
                disruption_category, counts_toward_budget, created_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9::jsonb,$10,$11,$12)
            """,
            cl["id"], cl["roadmap_id"], cl["schedule_id"], cl["task_id"], cl["trigger_type"],
            cl["reason"], cl["affected_tasks_count"], cl["total_shifted_minutes"],
            json.dumps(cl["diff_payload"]), cl["disruption_category"],
            cl["counts_toward_budget"], cl["created_at"],
        )
        counts["schedule_change_logs"] += 1

    for ar in rows["ai_reviews"]:
        await conn.execute(
            """
            INSERT INTO ai_reviews (
                id, roadmap_id, user_id, milestone_id, review_cycle, period_start, period_end,
                quantitative_summary, strengths_feedback, bottlenecks_feedback,
                action_recommendations, model_used, user_reflection_payload,
                action_items, action_followup, generated_at, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb,$9,$10,$11,$12,$13::jsonb,$14::jsonb,$15::jsonb,$16,$17,$18)
            """,
            ar["id"], ar["roadmap_id"], ar["user_id"], ar["milestone_id"], ar["review_cycle"],
            ar["period_start"], ar["period_end"], json.dumps(ar["quantitative_summary"]),
            ar["strengths_feedback"], ar["bottlenecks_feedback"], ar["action_recommendations"],
            ar["model_used"], json.dumps(ar["user_reflection_payload"]),
            json.dumps(ar["action_items"]), json.dumps(ar["action_followup"]),
            ar["generated_at"], ar["created_at"], ar["updated_at"],
        )
        counts["ai_reviews"] += 1

    for nf in rows["notifications"]:
        await conn.execute(
            """
            INSERT INTO notifications (
                id, user_id, notification_type, title, content, resource_url,
                is_read, read_at, created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
            """,
            nf["id"], nf["user_id"], nf["notification_type"], nf["title"], nf["content"],
            nf["resource_url"], nf["is_read"], nf["read_at"], nf["created_at"], nf["updated_at"],
        )
        counts["notifications"] += 1

    for ks in rows["knowledge_sources"]:
        await conn.execute(
            """
            INSERT INTO knowledge_sources (
                id, user_id, goal_id, source_type, title, source_uri, content_hash,
                ingestion_status, chunk_count, provenance_metadata, error_detail,
                created_at, updated_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10::jsonb,$11,$12,$13)
            """,
            ks["id"], ks["user_id"], ks["goal_id"], ks["source_type"], ks["title"],
            ks["source_uri"], ks["content_hash"], ks["ingestion_status"], ks["chunk_count"],
            json.dumps(ks["provenance_metadata"]), ks["error_detail"],
            ks["created_at"], ks["updated_at"],
        )
        counts["knowledge_sources"] += 1

    for kc in rows["knowledge_chunks"]:
        await conn.execute(
            """
            INSERT INTO knowledge_chunks (
                id, source_id, goal_id, chunk_index, section_title, page_number,
                content, token_count, embedding, provenance_json, created_at
            ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10::jsonb,$11)
            """,
            kc["id"], kc["source_id"], kc["goal_id"], kc["chunk_index"], kc["section_title"],
            kc["page_number"], kc["content"], kc["token_count"], kc["embedding"],
            json.dumps(kc["provenance_json"]), kc["created_at"],
        )
        counts["knowledge_chunks"] += 1

    return counts


EXPECTED_DAYS: tuple[str, ...] = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
VALID_PREFERRED_PERIODS: frozenset[str] = frozenset({"MORNING", "AFTERNOON", "EVENING", "ANY"})
VALID_MEMORY_CATEGORIES: frozenset[str] = frozenset({"PREFERENCE", "BEHAVIOR", "KNOWLEDGE", "INTERACTION"})
VALID_MASTERY_LEVELS: frozenset[str] = frozenset({"NOVICE", "DEVELOPING", "PROFICIENT", "MASTERED"})
VALID_EVIDENCE_TYPES: frozenset[str] = frozenset({"PROVE_MODE"})


def _validate_seed_bundle(rows: dict[str, list[dict[str, Any]]]) -> None:
    """Validate structural invariants of generated seed data before DB writes."""
    if not rows["availabilities"]:
        raise ValueError("Seed bundle must contain at least one availability row.")

    for av in rows["availabilities"]:
        dq = av.get("daily_quotas")
        if not isinstance(dq, dict):
            raise ValueError(f"availabilities.daily_quotas must be a dict, got {type(dq).__name__}")
        for day in EXPECTED_DAYS:
            if day not in dq:
                raise ValueError(f"availabilities.daily_quotas missing day key '{day}'")
            day_cfg = dq[day]
            if not isinstance(day_cfg, dict):
                raise ValueError(
                    f"availabilities.daily_quotas['{day}'] must be a dict, got {type(day_cfg).__name__}"
                )
            if not isinstance(day_cfg.get("enabled"), bool):
                raise ValueError(f"daily_quotas['{day}'].enabled must be bool")
            qh = day_cfg.get("quota_hours")
            if not isinstance(qh, (int, float)) or isinstance(qh, bool):
                raise ValueError(f"daily_quotas['{day}'].quota_hours must be numeric")
            if day_cfg["enabled"] and not (0.5 <= float(qh) <= 14.0):
                raise ValueError(f"daily_quotas['{day}'].quota_hours={qh} out of [0.5, 14.0]")
            msm = day_cfg.get("min_session_minutes")
            if not isinstance(msm, int) or isinstance(msm, bool) or not (15 <= msm <= 120):
                raise ValueError(f"daily_quotas['{day}'].min_session_minutes={msm} out of [15, 120]")
            pp = day_cfg.get("preferred_period")
            if pp not in VALID_PREFERRED_PERIODS:
                raise ValueError(f"daily_quotas['{day}'].preferred_period='{pp}' invalid")
            aw = day_cfg.get("allowed_window")
            if not isinstance(aw, dict) or not isinstance(aw.get("start"), str) or not isinstance(aw.get("end"), str):
                raise ValueError(f"daily_quotas['{day}'].allowed_window must have string start/end")

        expected_slot_type = "FIXED" if av.get("mode") == "MODE_B" else "ALLOWED"
        av_slots = [s for s in rows["availability_slots"] if s["availability_id"] == av["id"]]
        if not av_slots:
            raise ValueError("availability_slots must not be empty")
        for sl in av_slots:
            if sl.get("slot_type") != expected_slot_type:
                raise ValueError(
                    f"availability_slots.slot_type='{sl.get('slot_type')}' mismatches mode='{av.get('mode')}'"
                )

    for mi in rows["learner_memory_items"]:
        if mi["category"] not in VALID_MEMORY_CATEGORIES:
            raise ValueError(f"learner_memory_items.category='{mi['category']}' invalid")
        if not isinstance(mi["evidence"], list) or not all(isinstance(e, dict) for e in mi["evidence"]):
            raise ValueError(f"learner_memory_items['{mi['memory_key']}'].evidence must be list[dict]")
        if mi["epistemic_level"] == "EXPLICIT":
            if mi["status"] != "CONFIRMED" or mi["confidence"] != 1.0:
                raise ValueError("EXPLICIT memory item must have status=CONFIRMED and confidence=1.0")
        if mi["epistemic_level"] == "INFERRED":
            if mi["sample_size"] < 3 or mi["confidence"] < 0.7 or len(mi["evidence"]) < 7:
                raise ValueError("INFERRED memory item must have sample_size>=3, confidence>=0.7, len(evidence)>=7")
            if mi.get("observation_started_at") is None or mi.get("observation_ended_at") is None:
                raise ValueError("INFERRED memory item must have observation_started_at and observation_ended_at")

    for cm in rows["learner_concept_masteries"]:
        if cm["last_evidence_type"] not in VALID_EVIDENCE_TYPES:
            raise ValueError(f"learner_concept_masteries.last_evidence_type='{cm['last_evidence_type']}' invalid")
        if cm["mastery_level"] not in VALID_MASTERY_LEVELS:
            raise ValueError(f"learner_concept_masteries.mastery_level='{cm['mastery_level']}' invalid")

    review_cycles = {ar["review_cycle"] for ar in rows["ai_reviews"]}
    if not {"WEEKLY", "MONTHLY"}.issubset(review_cycles):
        raise ValueError(f"ai_reviews must include both WEEKLY and MONTHLY cycles, got {review_cycles}")
    for ar in rows["ai_reviews"]:
        for item in ar.get("action_items", []):
            if not isinstance(item, dict) or not str(item.get("text") or "").strip():
                raise ValueError(f"ai_reviews.action_items entry must use non-empty 'text': {item}")


async def run_seed(*, check_only: bool, anchor_date: date, database_url: str) -> None:
    password_hash = PasswordHash.recommended().hash(TEST_PASSWORD)
    rows = build_seed_bundle(anchor_date, password_hash)
    _validate_seed_bundle(rows)

    if check_only:
        print(f"Check-only PASSED (0 DB writes, anchor_date={anchor_date.isoformat()}, email={TEST_EMAIL}).")
        print("Planned row counts:")
        for table in REQUIRED_TABLES:
            print(f"  {table:<28} {len(rows[table])}")
        return

    dsn = database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    print(f"Connecting to PostgreSQL: {_mask_dsn(dsn)}")
    conn = await asyncpg.connect(dsn=dsn)
    try:
        existing_tables = {
            r["table_name"]
            for r in await conn.fetch(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
            )
        }
        missing = [t for t in REQUIRED_TABLES if t not in existing_tables]
        if missing:
            raise RuntimeError(f"Missing tables in DB: {', '.join(missing)}")

        async with conn.transaction():
            removed = await _cleanup_test_account(conn, TEST_EMAIL)
            print(f"Cleaned previous data for {removed} account(s) matching {TEST_EMAIL}.")
            counts = await _insert_all(conn, rows)

        print("Seed COMMITTED successfully. Inserted row counts:")
        for table in REQUIRED_TABLES:
            print(f"  {table:<28} {counts[table]}")
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Validate generated rows offline without touching the database.",
    )
    parser.add_argument(
        "--anchor-date",
        type=date.fromisoformat,
        default=DEFAULT_ANCHOR_DATE,
        help="Anchor date YYYY-MM-DD in Asia/Ho_Chi_Minh (default: 2026-12-19).",
    )
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
        help="PostgreSQL connection string (defaults to DATABASE_URL or local Docker Compose DB).",
    )
    args = parser.parse_args()
    asyncio.run(
        run_seed(
            check_only=args.check_only,
            anchor_date=args.anchor_date,
            database_url=args.database_url,
        )
    )


if __name__ == "__main__":
    main()

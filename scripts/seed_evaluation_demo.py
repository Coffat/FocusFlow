#!/usr/bin/env python3
"""Seed a comprehensive, idempotent demo dataset for FocusFlow's 3 evaluation flows.

Flows covered for demo account `demo.eval@focusflow.vn` (password `FocusFlow@2026`):
1. Post-session reflection (`pending_takeaway` debt + today's ready tasks + rich history).
2. Milestone Prove Mode (`PASSED`, `NEEDS_REVIEW` with Illusion of Competence, `READY` for live LLM grading).
3. Weekly Review & Analytics (2 historical weekly reviews + current-week activity ready for live generation).

Usage:
    uv run --directory backend python ../scripts/seed_evaluation_demo.py
    uv run --directory backend python ../scripts/seed_evaluation_demo.py --email custom@focusflow.vn
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import asyncpg  # type: ignore[import-untyped]
from pwdlib import PasswordHash

ICT = ZoneInfo("Asia/Ho_Chi_Minh")
UTC = ZoneInfo("UTC")

DEFAULT_EMAIL = "demo.eval@focusflow.vn"
DEFAULT_PASSWORD = "FocusFlow@2026"
DEFAULT_FULL_NAME = "Nguyễn Minh Khoa (Demo)"


@dataclass(frozen=True)
class SeedSummary:
    user_id: UUID
    email: str
    roadmap1_id: UUID
    roadmap2_id: UUID
    r1_milestones: tuple[UUID, UUID, UUID, UUID]
    r2_milestones: tuple[UUID, UUID]
    pending_session_id: UUID
    today_focus_task_id: UUID
    counts: dict[str, int]


def _ict_dt(day: date, hour: int, minute: int = 0) -> datetime:
    """Build a timezone-aware datetime in ICT and convert to UTC."""
    return datetime.combine(day, time(hour=hour, minute=minute), tzinfo=ICT).astimezone(UTC)


async def _cleanup_existing_user(conn: asyncpg.Connection, email: str) -> None:
    """Remove any existing demo user and dependent rows safely (respecting ON DELETE RESTRICT)."""
    user_id = await conn.fetchval("SELECT id FROM users WHERE lower(email) = lower($1)", email)
    if user_id is None:
        return

    # `session_tasks.task_id` references `tasks(id)` with ON DELETE RESTRICT.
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
        user_id,
    )
    await conn.execute("DELETE FROM users WHERE id = $1", user_id)


async def _seed_account(
    conn: asyncpg.Connection,
    *,
    email: str,
    password: str,
    full_name: str,
    now_utc: datetime,
) -> UUID:
    user_id = uuid4()
    password_hash = PasswordHash.recommended().hash(password)
    premium_exp = datetime(2099, 12, 31, 23, 59, 59, tzinfo=UTC)

    await conn.execute(
        """
        INSERT INTO users (
            id, email, password_hash, full_name, timezone, role, tier, is_locked,
            premium_expires_at, created_at, updated_at
        )
        VALUES ($1, $2, $3, $4, 'Asia/Ho_Chi_Minh', 'LEARNER', 'PREMIUM', FALSE, $5, $6, $6)
        """,
        user_id,
        email.lower().strip(),
        password_hash,
        full_name,
        premium_exp,
        now_utc - timedelta(days=21),
    )

    await conn.execute(
        """
        INSERT INTO ai_quotas (
            id, user_id, monthly_limit, used_calls, reserved_calls, tokens_consumed,
            cycle_start, cycle_end, created_at, updated_at
        )
        VALUES ($1, $2, 10000, 14, 0, 28500, $3, $4, $3, $3)
        """,
        uuid4(),
        user_id,
        now_utc - timedelta(days=21),
        premium_exp,
    )

    await conn.execute(
        """
        INSERT INTO learner_profiles (
            id, user_id, optimal_focus_duration_mins, peak_productivity_slots,
            estimation_bias_factor, weekly_completion_rate, total_completed_sessions,
            is_cold_start, last_aggregated_at, created_at, updated_at
        )
        VALUES ($1, $2, 45, $3::jsonb, 1.12, 78.50, 13, FALSE, $4, $4, $4)
        """,
        uuid4(),
        user_id,
        json.dumps(["MORNING", "EVENING"]),
        now_utc,
    )
    return user_id


async def _seed_roadmaps_and_tasks(
    conn: asyncpg.Connection,
    *,
    user_id: UUID,
    today: date,
    now_utc: datetime,
) -> dict[str, Any]:
    current_monday = today - timedelta(days=today.weekday())
    yesterday = today - timedelta(days=1)

    goal1_id, goal2_id = uuid4(), uuid4()
    for g_id, g_title, g_desc, g_target, g_ctx, g_created in [
        (
            goal1_id,
            "Làm chủ Backend Python Async & Hệ thống Phân tán",
            "Xây dựng kiến thức thực chiến về AsyncIO, PostgreSQL Isolation, Outbox Pattern, Redis Streams và Observability trong 4 tuần.",
            today + timedelta(days=28),
            "Đã quen FastAPI cơ bản, muốn luyện sâu concurrency, transaction isolation và độ tin cậy hướng sự kiện.",
            now_utc - timedelta(days=21),
        ),
        (
            goal2_id,
            "Tối ưu SQL Query & Execution Plan PostgreSQL",
            "Đọc hiểu EXPLAIN ANALYZE, chọn đúng chiến lược B-Tree/GIN/Covering Index và tối ưu truy vấn báo cáo lớn.",
            today + timedelta(days=21),
            "Cần xử lý các bảng > 5 triệu dòng cho báo cáo thời gian thực.",
            now_utc - timedelta(days=14),
        ),
    ]:
        await conn.execute(
            """
            INSERT INTO goals (
                id, user_id, title, raw_description, target_date, status,
                prior_knowledge_level, clarification_context, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, 'ACTIVE', 'INTERMEDIATE', $6, $7, $7)
            """,
            g_id, user_id, g_title, g_desc, g_target, g_ctx, g_created,
        )

    r1_id, r2_id = uuid4(), uuid4()
    for rm_id, g_id, rm_title, rm_desc, rm_start, rm_target, resch_used, last_act, meta, rm_created in [
        (
            r1_id,
            goal1_id,
            "Backend Python Async & Kiến trúc Hệ thống Phân tán",
            "Lộ trình 4 tuần đi từ AsyncIO/FastAPI tới PostgreSQL Locking, Outbox Pattern và Load Testing.",
            today - timedelta(days=20),
            today + timedelta(days=28),
            2,
            now_utc - timedelta(hours=2),
            {"target_weekly_hours": 8, "preferred_session_mins": 45},
            now_utc - timedelta(days=20),
        ),
        (
            r2_id,
            goal2_id,
            "SQL Query Tuning & Execution Plan Thực chiến",
            "Lộ trình 2 giai đoạn tập trung phân tích query plan, index selectivity và tối ưu join.",
            today - timedelta(days=14),
            today + timedelta(days=21),
            1,
            now_utc - timedelta(days=1),
            {"target_weekly_hours": 4, "preferred_session_mins": 45},
            now_utc - timedelta(days=14),
        ),
    ]:
        await conn.execute(
            """
            INSERT INTO roadmaps (
                id, user_id, goal_id, title, description, status, start_date, target_date,
                weekly_reschedule_budget, weekly_reschedule_used, budget_week_start,
                last_study_activity_at, reset_ritual_count, planning_metadata, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, 'ACTIVE', $6, $7, 3, $8, $9, $10, 0, $11::jsonb, $12, $10)
            """,
            rm_id, user_id, g_id, rm_title, rm_desc, rm_start, rm_target,
            resch_used, current_monday, last_act, json.dumps(meta), rm_created,
        )

    r1_m1, r1_m2, r1_m3, r1_m4 = uuid4(), uuid4(), uuid4(), uuid4()
    r2_m1, r2_m2 = uuid4(), uuid4()

    milestones_rows = [
        (
            r1_m1, r1_id, 1,
            "Tuần 1: AsyncIO, Event Loop & FastAPI Concurrency",
            "Hiểu cơ chế event loop, tránh blocking I/O và kiểm soát concurrency bằng Semaphore/TaskGroup.",
            "COMPLETED", "PROVEN",
            ["Phân biệt coroutine, Task và ThreadPoolExecutor", "Ngăn chặn sync call làm nghẽn Event Loop"],
            "Hoàn thành benchmark AsyncIO và vượt qua Prove Mode >= 70 điểm.",
            210,
            ["asyncio_event_loop", "fastapi_async_deps"],
            [],
            [],
            "Nền tảng Async", 1,
        ),
        (
            r1_m2, r1_id, 2,
            "Tuần 2: PostgreSQL Indexing, Transactions & Isolation",
            "Nắm MVCC, các mức isolation (Read Committed vs Repeatable Read vs Serializable) và Row-level Locking.",
            "COMPLETED", "NEEDS_REVIEW",
            ["Giải thích MVCC snapshot và Write Skew", "Sử dụng SELECT FOR UPDATE SKIP LOCKED đúng ngữ cảnh"],
            "Xử lý race condition thanh toán và giải thích chính xác Phantom Read.",
            225,
            ["postgres_mvcc_isolation", "btree_composite_index"],
            ["postgres_mvcc_isolation"],
            [str(r1_m1)],
            "Dữ liệu & Giao dịch", 2,
        ),
        (
            r1_m3, r1_id, 3,
            "Tuần 3: Outbox Pattern, Idempotency & Redis Streams",
            "Đảm bảo tính nhất quán giữa DB transaction và message broker bằng Outbox + Consumer lũy đẳng.",
            "IN_PROGRESS", "UNVERIFIED",
            ["Thiết kế bảng outbox_events ghi chung transaction", "Cài đặt Idempotent Consumer & Redis Streams Consumer Group"],
            "Triển khai relay worker và xử lý an toàn trường hợp gửi trùng thông điệp.",
            240,
            ["transactional_outbox", "idempotent_consumer", "redis_streams_cg"],
            ["transactional_outbox", "idempotent_consumer", "redis_streams_cg"],
            [str(r1_m2)],
            "Hướng sự kiện", 3,
        ),
        (
            r1_m4, r1_id, 4,
            "Tuần 4: Observability, Rate Limiting & Load Testing",
            "Thiết lập structured logging, OpenTelemetry trace và Token Bucket rate limiter.",
            "PENDING", "UNVERIFIED",
            ["Đọc biểu đồ p95/p99 latency dưới tải cao", "Áp dụng Sliding Window & Token Bucket trên Redis"],
            "Đạt SLA p95 < 120ms với 500 RPS trong bài kiểm thử Locust.",
            180,
            ["structured_tracing", "token_bucket_rate_limit"],
            ["structured_tracing", "token_bucket_rate_limit"],
            [str(r1_m3)],
            "Vận hành & Độ bền", 4,
        ),
        (
            r2_m1, r2_id, 1,
            "Giai đoạn 1: Phân tích EXPLAIN ANALYZE & Scan Types",
            "Đọc Buffers, Seq Scan vs Index Scan vs Bitmap Heap Scan trong PostgreSQL 16.",
            "COMPLETED", "PROVEN",
            ["Đọc đúng Actual Time, Rows Removed by Filter và Shared Hit/Read"],
            "Giảm chi phí query báo cáo xuống dưới 20ms.",
            150,
            ["explain_analyze_buffers"],
            [],
            [],
            "Chẩn đoán Query", 1,
        ),
        (
            r2_m2, r2_id, 2,
            "Giai đoạn 2: Composite Index, Covering Index & Join Tuning",
            "Thiết kế thứ tự cột index (Equality -> Sort -> Range) và INCLUDE covering index.",
            "IN_PROGRESS", "UNVERIFIED",
            ["Tối ưu Index-Only Scan bằng INCLUDE", "Phân biệt Hash Join, Merge Join và Nested Loop"],
            "Tối ưu 3 truy vấn dashboard từ 450ms xuống < 15ms.",
            165,
            ["covering_index_include"],
            ["covering_index_include"],
            [str(r2_m1)],
            "Chiến lược Index", 2,
        ),
    ]

    for row in milestones_rows:
        (
            m_id, rm_id, seq, title, desc, status, proof_status,
            outcomes, criteria, effort, req_c, unv_c, prereq, phase_name, phase_order,
        ) = row
        await conn.execute(
            """
            INSERT INTO milestones (
                id, roadmap_id, sequence_order, title, description, status, proof_status,
                learning_outcomes, completion_criteria, estimated_effort_minutes,
                required_concepts, unverified_concepts, prerequisite_milestone_ids,
                phase_name, phase_order, created_at, updated_at
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8::jsonb, $9, $10,
                $11::jsonb, $12::jsonb, $13::jsonb, $14, $15, $16, $16
            )
            """,
            m_id, rm_id, seq, title, desc, status, proof_status,
            json.dumps(outcomes), criteria, effort,
            json.dumps(req_c), json.dumps(unv_c), json.dumps(prereq),
            phase_name, phase_order, now_utc - timedelta(days=20),
        )

    sched1_id, sched2_id = uuid4(), uuid4()
    await conn.execute(
        """
        INSERT INTO official_schedules (
            id, roadmap_id, total_sessions, total_planned_minutes, activated_at,
            buffer_minutes_per_week, recovery_window_days, daily_workload_cap_minutes,
            stability_weight, created_at, updated_at
        )
        VALUES
        ($1, $2, 16, 780, $3, 60, 7, 150, 0.850, $3, $3),
        ($4, $5, 6, 270, $6, 45, 7, 120, 0.800, $6, $6)
        """,
        sched1_id, r1_id, now_utc - timedelta(days=20),
        sched2_id, r2_id, now_utc - timedelta(days=14),
    )

    # Helper day offsets clamped so historical weeks stay clean
    w2_mon = current_monday - timedelta(days=14)
    w1_mon = current_monday - timedelta(days=7)
    # Current week available past days [current_monday .. yesterday]
    curr_past_days = [
        current_monday + timedelta(days=i)
        for i in range(max(0, today.weekday()))
    ]
    d_curr_0 = curr_past_days[0] if len(curr_past_days) > 0 else yesterday
    d_curr_1 = curr_past_days[1] if len(curr_past_days) > 1 else yesterday
    d_curr_2 = curr_past_days[2] if len(curr_past_days) > 2 else yesterday
    d_curr_3 = curr_past_days[3] if len(curr_past_days) > 3 else yesterday
    d_curr_last = curr_past_days[-1] if curr_past_days else yesterday

    tasks_spec: list[dict[str, Any]] = [
        # Roadmap 1 - Milestone 1 (Week -2, all COMPLETED)
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m1, "schedule_id": sched1_id,
            "title": "Đọc hiểu Event Loop, Coroutine & Future trong AsyncIO",
            "desc": "Phân tích vòng đời Task và cách schedule callback không chặn main thread.",
            "mins": 45, "day": w2_mon, "hour": 9, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m1, "schedule_id": sched1_id,
            "title": "Thực hành asyncio.TaskGroup & Semaphore giới hạn concurrency",
            "desc": "Viết batch fetcher giới hạn 10 request song song và hủy task an toàn khi lỗi.",
            "mins": 60, "day": w2_mon + timedelta(days=2), "hour": 19, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m1, "schedule_id": sched1_id,
            "title": "Tách CPU-bound khỏi FastAPI async route bằng anyio.to_thread",
            "desc": "Đo latency trước và sau khi giải phóng Event Loop khỏi hàm nén dữ liệu đồng bộ.",
            "mins": 45, "day": w2_mon + timedelta(days=4), "hour": 9, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m1, "schedule_id": sched1_id,
            "title": "Quản lý vòng đời AsyncSession & Connection Pool trong FastAPI",
            "desc": "Kiểm tra nguyên tắc đóng DB session trước khi gọi external LLM API.",
            "mins": 45, "day": w2_mon + timedelta(days=5), "hour": 10, "status": "COMPLETED", "resched": 0,
        },
        # Roadmap 1 - Milestone 2 (Week -1, all COMPLETED)
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m2, "schedule_id": sched1_id,
            "title": "Thực hành MVCC Snapshot & Read Committed vs Repeatable Read",
            "desc": "Mô phỏng 2 transaction đọc ghi đồng thời trong psql để quan sát anomaly.",
            "mins": 60, "day": w1_mon, "hour": 9, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m2, "schedule_id": sched1_id,
            "title": "Ngăn Race Condition trừ quota với SELECT FOR UPDATE",
            "desc": "So sánh pessimistic locking và optimistic version column khi reserve quota.",
            "mins": 45, "day": w1_mon + timedelta(days=1), "hour": 19, "status": "COMPLETED", "resched": 1,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m2, "schedule_id": sched1_id,
            "title": "Phân tích Deadlock & thứ tự khóa nhất quán trên nhiều bảng",
            "desc": "Tái hiện deadlock 2 session và xử lý retry idempotent.",
            "mins": 45, "day": w1_mon + timedelta(days=3), "hour": 9, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m2, "schedule_id": sched1_id,
            "title": "Thiết kế B-Tree Composite Index & Partial Unique Index",
            "desc": "Tạo partial index cho phiên học active và kiểm tra kích thước index.",
            "mins": 45, "day": w1_mon + timedelta(days=5), "hour": 15, "status": "COMPLETED", "resched": 0,
        },
        # Roadmap 1 - Milestone 3 (Current week: 2 COMPLETED, 1 OVERDUE, 2 TODAY TODO)
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m3, "schedule_id": sched1_id,
            "title": "Thiết kế bảng outbox_events ghi chung AsyncUnitOfWork",
            "desc": "Đảm bảo domain event không bao giờ mất nếu Redis tạm thời ngắt kết nối.",
            "mins": 45, "day": d_curr_0, "hour": 9, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m3, "schedule_id": sched1_id,
            "title": "Xây dựng Outbox Relay Worker đọc Redis Streams Consumer Group",
            "desc": "Cấu hình XREADGROUP, XACK và xử lý pending entries list (PEL).",
            "mins": 45, "day": d_curr_2, "hour": 19, "status": "COMPLETED", "resched": 1,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m3, "schedule_id": sched1_id,
            "title": "Kiểm tra Edge Case Poison Pill & Dead Letter Queue (Quá hạn)",
            "desc": "Xử lý message sai schema lặp lại quá 3 lần mà không chặn consumer group.",
            "mins": 45, "day": d_curr_last, "hour": 20, "status": "TODO", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m3, "schedule_id": sched1_id,
            "title": "Triển khai Idempotent Consumer với bảng processed_events",
            "desc": "Dùng unique constraint event_id và transaction để chặn xử lý lặp lại khi retry.",
            "mins": 45, "day": today, "hour": 14, "status": "TODO", "resched": 1,
            "is_today_focus": True,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m3, "schedule_id": sched1_id,
            "title": "Viết integration test cho Outbox Relay & Idempotency",
            "desc": "Mô phỏng duplicate delivery và xác nhận side-effect chỉ thực thi 1 lần.",
            "mins": 30, "day": today, "hour": 16, "status": "TODO", "resched": 0,
        },
        # Roadmap 1 - Milestone 4 (Next week: 3 TODO)
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m4, "schedule_id": sched1_id,
            "title": "Thiết lập Structured Logging & Correlation ID xuyên request-worker",
            "desc": "Gắn trace_id từ FastAPI middleware vào Taskiq context.",
            "mins": 45, "day": current_monday + timedelta(days=7), "hour": 9, "status": "TODO", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m4, "schedule_id": sched1_id,
            "title": "Cài đặt Token Bucket Rate Limiter bằng Redis Lua Script",
            "desc": "Bảo vệ endpoint AI khỏi burst traffic đồng thời tránh race condition.",
            "mins": 60, "day": current_monday + timedelta(days=9), "hour": 19, "status": "TODO", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r1_id, "milestone_id": r1_m4, "schedule_id": sched1_id,
            "title": "Chạy Load Test 500 RPS và đo p95/p99 latency",
            "desc": "Tổng hợp bottleneck DB pool và tinh chỉnh worker concurrency.",
            "mins": 60, "day": current_monday + timedelta(days=11), "hour": 9, "status": "TODO", "resched": 0,
        },
        # Roadmap 2 - Milestone 1 & 2 (3 COMPLETED, 3 TODO)
        {
            "id": uuid4(), "roadmap_id": r2_id, "milestone_id": r2_m1, "schedule_id": sched2_id,
            "title": "Đọc thông số Buffers (Shared Hit / Read / Dirtied) trong EXPLAIN",
            "desc": "Phân biệt truy vấn lạnh và ấm khi tối ưu bảng lịch sử phiên học.",
            "mins": 45, "day": w1_mon + timedelta(days=2), "hour": 14, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r2_id, "milestone_id": r2_m1, "schedule_id": sched2_id,
            "title": "So sánh Index Scan, Index-Only Scan và Bitmap Heap Scan",
            "desc": "Xác định ngưỡng selectivity khiến planner chuyển sang Seq Scan.",
            "mins": 45, "day": w1_mon + timedelta(days=4), "hour": 14, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r2_id, "milestone_id": r2_m2, "schedule_id": sched2_id,
            "title": "Thiết kế Covering Index với INCLUDE giảm Heap Fetch",
            "desc": "Đưa cột projection nhẹ vào INCLUDE để đạt 100% Index-Only Scan.",
            "mins": 45, "day": d_curr_1, "hour": 15, "status": "COMPLETED", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r2_id, "milestone_id": r2_m2, "schedule_id": sched2_id,
            "title": "Tối ưu truy vấn JOIN nhiều bảng bằng Hash Join vs Nested Loop",
            "desc": "Điều chỉnh work_mem thử nghiệm và quan sát spill ra đĩa tạm.",
            "mins": 45, "day": current_monday + timedelta(days=8), "hour": 14, "status": "TODO", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r2_id, "milestone_id": r2_m2, "schedule_id": sched2_id,
            "title": "Áp dụng Keyset Pagination thay thế OFFSET lớn",
            "desc": "Cải thiện độ trễ trang sâu từ 320ms xuống 4ms.",
            "mins": 45, "day": current_monday + timedelta(days=10), "hour": 14, "status": "TODO", "resched": 0,
        },
        {
            "id": uuid4(), "roadmap_id": r2_id, "milestone_id": r2_m2, "schedule_id": sched2_id,
            "title": "Rà soát Index Bloat & chạy VACUUM ANALYZE định kỳ",
            "desc": "Kiểm tra pg_stat_user_indexes để loại bỏ index dư thừa làm chậm INSERT.",
            "mins": 45, "day": current_monday + timedelta(days=12), "hour": 14, "status": "TODO", "resched": 0,
        },
    ]

    today_focus_task_id: UUID | None = None
    for idx, t in enumerate(tasks_spec):
        start_dt = _ict_dt(t["day"], t["hour"], 0)
        end_dt = start_dt + timedelta(minutes=t["mins"])
        completed_at = end_dt if t["status"] == "COMPLETED" else None
        if t.get("is_today_focus"):
            today_focus_task_id = t["id"]

        await conn.execute(
            """
            INSERT INTO tasks (
                id, roadmap_id, milestone_id, official_schedule_id, title, description,
                estimated_minutes, scheduled_date, scheduled_start, scheduled_end,
                status, completed_at, reschedule_count, learning_resources_json,
                created_at, updated_at
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, '[]'::jsonb, $14, $14
            )
            """,
            t["id"], t["roadmap_id"], t["milestone_id"], t["schedule_id"],
            t["title"], t["desc"], t["mins"], t["day"], start_dt, end_dt,
            t["status"], completed_at, t["resched"], now_utc - timedelta(days=20 - min(idx, 18)),
        )

        block_status = "COMPLETED" if t["status"] == "COMPLETED" else ("MISSED" if t["day"] < today else "PLANNED")
        await conn.execute(
            """
            INSERT INTO schedule_blocks (
                id, roadmap_id, official_schedule_id, task_id, sequence_in_task,
                block_type, block_date, start_time, end_time, scheduled_duration_minutes,
                is_protected, status, sync_status, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, 1, 'STUDY', $5, $6, $7, $8, FALSE, $9, 'SYNCED', $10, $10)
            """,
            uuid4(), t["roadmap_id"], t["schedule_id"], t["id"],
            t["day"], start_dt, end_dt, t["mins"], block_status, now_utc - timedelta(days=15),
        )

    # Seed 3 recent schedule change logs for Analytics Overview
    change_logs = [
        (
            r1_id, sched1_id, tasks_spec[9]["id"], "DOMINO_SHIFT",
            "Tự động dời 1 phiên học sang tối do cuộc họp đột xuất buổi chiều.",
            1, 45, {"shifted_days": 1, "from_slot": "14:00", "to_slot": "19:00"}, "MEETING_OVERLAP", False,
            now_utc - timedelta(days=2),
        ),
        (
            r1_id, sched1_id, tasks_spec[11]["id"], "MANUAL_EDIT",
            "Người học chủ động dời bài Idempotent Consumer sang khung giờ chiều nay.",
            1, 45, {"from_date": str(yesterday), "to_date": str(today)}, "PERSONAL_PLAN", True,
            now_utc - timedelta(days=1),
        ),
        (
            r2_id, sched2_id, tasks_spec[19]["id"], "AI_REPLAN",
            "Tối ưu tải học tuần tới để giữ nhịp < 120 phút/ngày.",
            2, 90, {"strategy": "load_balance"}, "WORKLOAD_CAP", True,
            now_utc - timedelta(hours=18),
        ),
    ]
    for rm_id, sc_id, tk_id, trig, reason, cnt, mins, diff, cat, counts_b, created in change_logs:
        await conn.execute(
            """
            INSERT INTO schedule_change_logs (
                id, roadmap_id, schedule_id, task_id, trigger_type, reason,
                affected_tasks_count, total_shifted_minutes, diff_payload,
                disruption_category, counts_toward_budget, created_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10, $11, $12)
            """,
            uuid4(), rm_id, sc_id, tk_id, trig, reason, cnt, mins, json.dumps(diff), cat, counts_b, created,
        )

    assert today_focus_task_id is not None
    return {
        "r1_id": r1_id,
        "r2_id": r2_id,
        "r1_milestones": (r1_m1, r1_m2, r1_m3, r1_m4),
        "r2_milestones": (r2_m1, r2_m2),
        "tasks": tasks_spec,
        "today_focus_task_id": today_focus_task_id,
        "current_monday": current_monday,
        "curr_past_days": curr_past_days,
        "d_curr_0": d_curr_0,
        "d_curr_1": d_curr_1,
        "d_curr_2": d_curr_2,
        "d_curr_3": d_curr_3,
    }


async def _seed_sessions_and_reflections(
    conn: asyncpg.Connection,
    *,
    user_id: UUID,
    today: date,
    plan: dict[str, Any],
) -> tuple[UUID, int, int]:
    r1_id: UUID = plan["r1_id"]
    r2_id: UUID = plan["r2_id"]
    tasks: list[dict[str, Any]] = plan["tasks"]
    current_monday: date = plan["current_monday"]
    w2_mon = current_monday - timedelta(days=14)
    w1_mon = current_monday - timedelta(days=7)

    # 13 historical completed/partial sessions + 1 pending_takeaway session today morning
    sessions_spec: list[dict[str, Any]] = [
        # Week -2 (Roadmap 1 - 4 sessions)
        {
            "roadmap_id": r1_id, "task": tasks[0], "day": w2_mon, "hour": 9,
            "planned": 45, "actual": 45, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "JUST_RIGHT", "diff": 3, "focus": 4, "conf": 4, "pending": False,
            "takeaway": "Event loop đơn luồng điều phối coroutine qua các điểm await; bất kỳ hàm blocking I/O nào cũng sẽ làm đóng băng toàn bộ request khác.",
        },
        {
            "roadmap_id": r1_id, "task": tasks[1], "day": w2_mon + timedelta(days=2), "hour": 19,
            "planned": 60, "actual": 58, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "JUST_RIGHT", "diff": 4, "focus": 5, "conf": 5, "pending": False,
            "takeaway": "asyncio.TaskGroup tự động hủy các task anh em khi một task raise exception, giúp tránh rò rỉ task nền so với gather truyền thống.",
        },
        {
            "roadmap_id": r1_id, "task": tasks[2], "day": w2_mon + timedelta(days=4), "hour": 9,
            "planned": 45, "actual": 15, "status": "PARTIAL_COMPLETED", "mode": "MVS",
            "suff": "TOO_SHORT", "diff": 3, "focus": 4, "conf": 4, "pending": False,
            "takeaway": "Dù chỉ có 15 phút MVS nhưng đã đo được CPU-bound blocking giảm p95 latency 4 lần khi đẩy qua anyio.to_thread.run_sync.",
        },
        {
            "roadmap_id": r1_id, "task": tasks[3], "day": w2_mon + timedelta(days=5), "hour": 10,
            "planned": 45, "actual": 46, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "JUST_RIGHT", "diff": 3, "focus": 5, "conf": 4, "pending": False,
            "takeaway": "Phải đóng read transaction trước khi gọi LLM để tránh giữ connection pool trong suốt thời gian chờ I/O mạng bên ngoài.",
        },
        # Week -1 (Roadmap 1 - 4 sessions)
        {
            "roadmap_id": r1_id, "task": tasks[4], "day": w1_mon, "hour": 9,
            "planned": 60, "actual": 55, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "TOO_SHORT", "diff": 4, "focus": 4, "conf": 5, "pending": False,
            "takeaway": "Read Committed tạo snapshot mới cho mỗi câu lệnh SQL, còn Repeatable Read giữ snapshot cố định từ đầu transaction nên tránh được Non-Repeatable Read.",
        },
        {
            "roadmap_id": r1_id, "task": tasks[5], "day": w1_mon + timedelta(days=1), "hour": 19,
            "planned": 45, "actual": 42, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "JUST_RIGHT", "diff": 4, "focus": 4, "conf": 4, "pending": False,
            "takeaway": "SELECT FOR UPDATE khóa dòng đang đọc đến hết transaction; kết hợp constraint CHECK trên cột used_calls giúp bảo vệ quota tuyệt đối.",
        },
        {
            "roadmap_id": r1_id, "task": tasks[6], "day": w1_mon + timedelta(days=3), "hour": 9,
            "planned": 45, "actual": 30, "status": "PARTIAL_COMPLETED", "mode": "STANDARD",
            "suff": "TOO_SHORT", "diff": 5, "focus": 3, "conf": 4, "pending": False,
            "takeaway": "Deadlock xảy ra khi hai transaction khóa ngược thứ tự tài nguyên; luôn sắp xếp UUID hoặc bảng theo thứ tự cố định trước khi lock.",
        },
        {
            "roadmap_id": r1_id, "task": tasks[7], "day": w1_mon + timedelta(days=5), "hour": 15,
            "planned": 45, "actual": 50, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "TOO_LONG", "diff": 2, "focus": 5, "conf": 5, "pending": False,
            "takeaway": "Partial unique index WHERE status = 'IN_PROGRESS' ép mỗi user chỉ có tối đa 1 phiên đang chạy ngay ở tầng PostgreSQL với chi phí lưu trữ rất nhỏ.",
        },
        # Week -1 (Roadmap 2 - 2 sessions)
        {
            "roadmap_id": r2_id, "task": tasks[16], "day": w1_mon + timedelta(days=2), "hour": 14,
            "planned": 45, "actual": 45, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "JUST_RIGHT", "diff": 3, "focus": 4, "conf": 4, "pending": False,
            "takeaway": "Shared Hit phản ánh page đọc từ shared_buffers RAM, còn Shared Read là phải đọc từ OS cache hoặc đĩa nên tối ưu giảm buffers quan trọng hơn time nhất thời.",
        },
        {
            "roadmap_id": r2_id, "task": tasks[17], "day": w1_mon + timedelta(days=4), "hour": 14,
            "planned": 45, "actual": 40, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "TOO_LONG", "diff": 2, "focus": 4, "conf": 5, "pending": False,
            "takeaway": "Khi tỷ lệ dòng khớp vượt quá khoảng 15-20% bảng, PostgreSQL ưu tiên Seq Scan hoặc Bitmap Heap Scan thay vì random I/O trên Index Scan.",
        },
        # Current Week past days (ensure consecutive streak ending yesterday)
        {
            "roadmap_id": r1_id, "task": tasks[8], "day": plan["d_curr_0"], "hour": 9,
            "planned": 45, "actual": 45, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "JUST_RIGHT", "diff": 3, "focus": 5, "conf": 4, "pending": False,
            "takeaway": "Ghi outbox_events trong cùng AsyncUnitOfWork đảm bảo atomicity: hoặc cả nghiệp vụ và sự kiện cùng commit, hoặc cùng rollback khi sự cố.",
        },
        {
            "roadmap_id": r2_id, "task": tasks[18], "day": plan["d_curr_1"], "hour": 15,
            "planned": 45, "actual": 42, "status": "COMPLETED", "mode": "STANDARD",
            "suff": "JUST_RIGHT", "diff": 3, "focus": 4, "conf": 4, "pending": False,
            "takeaway": "Dùng INCLUDE trong CREATE INDEX giúp giữ các cột payload ngoài cây B-Tree nhưng vẫn đạt Index-Only Scan khi bảng đã được VACUUM cập nhật Visibility Map.",
        },
        {
            "roadmap_id": r1_id, "task": tasks[9], "day": plan["d_curr_2"], "hour": 19,
            "planned": 45, "actual": 15, "status": "COMPLETED", "mode": "MVS",
            "suff": "TOO_SHORT", "diff": 4, "focus": 4, "conf": 3, "pending": False,
            "takeaway": "Phiên MVS 15 phút giúp giữ chuỗi học khi bận: đã cấu hình xong XREADGROUP và xác nhận message chưa XACK sẽ nằm trong PEL để reclaim sau timeout.",
        },
    ]

    # Add extra streak bridge session if today.weekday() >= 4 so yesterday is always covered
    if today.weekday() >= 4 and (today - timedelta(days=1)) not in {
        plan["d_curr_0"], plan["d_curr_1"], plan["d_curr_2"]
    }:
        sessions_spec.append(
            {
                "roadmap_id": r1_id, "task": tasks[9], "day": today - timedelta(days=1), "hour": 10,
                "planned": 30, "actual": 30, "status": "PARTIAL_COMPLETED", "mode": "STANDARD",
                "suff": "JUST_RIGHT", "diff": 3, "focus": 4, "conf": 4, "pending": False,
                "takeaway": "Thực hành thêm XAUTOCLAIM để tự động thu hồi các message bị worker treo quá min-idle-time mà không cần tự quét XPENDING thủ công.",
            }
        )

    # Pending takeaway session today morning -> triggers Takeaway Debt card in /workspace!
    pending_session_id = uuid4()
    sessions_spec.append(
        {
            "id": pending_session_id,
            "roadmap_id": r1_id, "task": tasks[10], "day": today, "hour": 8,
            "planned": 45, "actual": 25, "status": "PARTIAL_COMPLETED", "mode": "STANDARD",
            "suff": "TOO_SHORT", "diff": 4, "focus": 3, "conf": None, "pending": True,
            "takeaway": None,
        }
    )

    notes_count = 0
    seen_session_task_pairs: set[tuple[UUID, UUID]] = set()
    for s in sessions_spec:
        s_id = s.get("id") or uuid4()
        started_at = _ict_dt(s["day"], s["hour"], 0)
        ended_at = started_at + timedelta(minutes=s["actual"])
        await conn.execute(
            """
            INSERT INTO study_sessions (
                id, user_id, roadmap_id, started_at, ended_at, planned_minutes,
                actual_minutes, status, last_heartbeat_at, session_mode, pending_takeaway,
                checkin_time_sufficiency, checkin_perceived_difficulty, checkin_focus_level,
                created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $5, $9, $10, $11, $12, $13, $4, $5)
            """,
            s_id, user_id, s["roadmap_id"], started_at, ended_at,
            s["planned"], s["actual"], s["status"], s["mode"], s["pending"],
            s["suff"], s["diff"], s["focus"],
        )

        task_id = s["task"]["id"]
        if (s_id, task_id) not in seen_session_task_pairs:
            seen_session_task_pairs.add((s_id, task_id))
            status_after = "COMPLETED" if s["task"]["status"] == "COMPLETED" else "IN_PROGRESS"
            await conn.execute(
                """
                INSERT INTO session_tasks (
                    id, session_id, task_id, allocated_minutes, actual_minutes,
                    status_after_session, created_at, updated_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                uuid4(), s_id, task_id, s["planned"], s["actual"], status_after, started_at, ended_at,
            )

        if s["takeaway"]:
            notes_count += 1
            await conn.execute(
                """
                INSERT INTO study_notes (
                    id, user_id, session_id, task_id, note_type, content,
                    self_confidence, alignment_flag, verification_status, created_at, updated_at
                )
                VALUES ($1, $2, $3, $4, 'TAKEAWAY', $5, $6, 'UNCHECKED', 'PENDING_PROVE', $7, $7)
                """,
                uuid4(), user_id, s_id, task_id, s["takeaway"], s["conf"], ended_at,
            )

    return pending_session_id, len(sessions_spec), notes_count


async def _seed_evaluation_and_mastery(
    conn: asyncpg.Connection,
    *,
    user_id: UUID,
    today: date,
    now_utc: datetime,
    plan: dict[str, Any],
) -> tuple[int, int, int]:
    r1_id: UUID = plan["r1_id"]
    r1_m1, r1_m2, r1_m3, _ = plan["r1_milestones"]
    r2_m1, _ = plan["r2_milestones"]
    current_monday: date = plan["current_monday"]

    # 1. Milestone Proofs (R1 M1 PASSED, R1 M2 NEEDS_REVIEW Illusion, R1 M3 READY for live grading, R2 M1 PASSED)
    proofs = [
        {
            "id": uuid4(),
            "milestone_id": r1_m1,
            "status": "PASSED",
            "score": 88,
            "confidence": Decimal("0.8500"),
            "corrective_action": "Kiến thức AsyncIO & vòng đời FastAPI rất vững. Bạn có thể chuyển tiếp sang kiểm chứng tối ưu PostgreSQL ở Cột mốc 2.",
            "submitted_at": now_utc - timedelta(days=13),
            "created_at": now_utc - timedelta(days=13, hours=1),
            "questions": [
                {"id": "q1", "prompt": "Giải thích sự khác biệt giữa blocking I/O và non-blocking I/O trên AsyncIO Event Loop kèm ví dụ trong FastAPI."},
                {"id": "q2", "prompt": "Vì sao phải đóng AsyncUnitOfWork / DB session trước khi gọi External LLM API trong Use Case?"},
                {"id": "q3", "prompt": "Khi cần gọi 20 external HTTP API song song với giới hạn tối đa 5 kết nối đồng thời, bạn triển khai ra sao?"},
            ],
            "answers": [
                {"question_id": "q1", "answer": "Event loop chạy trên 1 thread; blocking I/O như requests.get giữ thread nên không coroutine nào khác chạy được. Non-blocking I/O như httpx.AsyncClient nhường quyền qua await cho loop chạy coroutine khác."},
                {"question_id": "q2", "answer": "External LLM thường mất 5-20 giây; nếu giữ DB transaction mở sẽ chiếm connection pool dẫn tới cạn kết nối cho các request khác và giữ lock lâu."},
                {"question_id": "q3", "answer": "Kết hợp asyncio.Semaphore(5) với asyncio.TaskGroup để giới hạn số coroutine chạy đồng thời và hủy sạch nếu có lỗi."},
            ],
        },
        {
            "id": uuid4(),
            "milestone_id": r1_m2,
            "status": "NEEDS_REVIEW",
            "score": 48,
            "confidence": Decimal("0.9000"),
            "corrective_action": "Phát hiện Ảo tưởng năng lực (+42% sai số hiệu chuẩn): Bạn tự tin 90% nhưng bài làm mới đạt 48/100. Cần ôn lại cơ chế Write Skew ở Repeatable Read (PostgreSQL SSI) và sự khác biệt giữa SELECT FOR UPDATE với SKIP LOCKED.",
            "submitted_at": now_utc - timedelta(days=6),
            "created_at": now_utc - timedelta(days=6, hours=1),
            "questions": [
                {"id": "q1", "prompt": "Phân tích hiện tượng Write Skew dưới mức cô lập Repeatable Read của PostgreSQL và cách khắc phục triệt để."},
                {"id": "q2", "prompt": "Khi hai worker cùng nhận job từ hàng đợi SQL, dùng SELECT FOR UPDATE khác gì với SELECT FOR UPDATE SKIP LOCKED?"},
                {"id": "q3", "prompt": "Trong trường hợp nào Partial Unique Index không thể thay thế cho khóa dòng (row locking)?"},
            ],
            "answers": [
                {"question_id": "q1", "answer": "Repeatable Read chống được mọi conflict ghi nên không bao giờ bị Write Skew."},
                {"question_id": "q2", "answer": "SKIP LOCKED bỏ qua dòng đang bị transaction khác khóa giúp worker không bị block chờ nhau."},
                {"question_id": "q3", "answer": "Partial index chỉ check trùng lặp giá trị chứ không giữ lock khi cập nhật số dư."},
            ],
        },
        {
            "id": uuid4(),
            "milestone_id": r1_m3,
            "status": "READY",
            "score": None,
            "confidence": None,
            "corrective_action": None,
            "submitted_at": None,
            "created_at": now_utc - timedelta(hours=3),
            "questions": [
                {"id": "q1", "prompt": "Tại sao không nên publish event trực tiếp lên Redis ngay sau khi gọi repository.save() mà phải dùng bảng outbox_events ghi chung AsyncUnitOfWork?"},
                {"id": "q2", "prompt": "Khi Outbox Relay gửi trùng một sự kiện sang Consumer (At-Least-Once Delivery), bạn thiết kế Idempotent Consumer như thế nào để tránh cộng trùng điểm hoặc gửi trùng thông báo?"},
                {"id": "q3", "prompt": "Trong Redis Streams Consumer Group, cơ chế XACK và Pending Entries List (PEL) phối hợp với nhau ra sao khi một worker bị crash giữa chừng?"},
            ],
            "answers": [],
        },
        {
            "id": uuid4(),
            "milestone_id": r2_m1,
            "status": "PASSED",
            "score": 84,
            "confidence": Decimal("0.8000"),
            "corrective_action": "Bạn nắm vững cách đọc Shared Hit/Read và nhận diện Bitmap Heap Scan. Sẵn sàng cho giai đoạn tối ưu Covering Index.",
            "submitted_at": now_utc - timedelta(days=7),
            "created_at": now_utc - timedelta(days=7, hours=1),
            "questions": [
                {"id": "q1", "prompt": "Trong EXPLAIN (ANALYZE, BUFFERS), chỉ số Shared Hit và Shared Read nói lên điều gì?"},
                {"id": "q2", "prompt": "Vì sao cùng một truy vấn WHERE status = ... nhưng lúc planner chọn Index Scan, lúc lại chọn Seq Scan?"},
                {"id": "q3", "prompt": "Làm sao phát hiện một index đang lọc kém hiệu quả qua Rows Removed by Filter?"},
            ],
            "answers": [
                {"question_id": "q1", "answer": "Shared Hit là số block 8KB đọc từ shared_buffers RAM của PostgreSQL, Shared Read là block phải đọc từ OS page cache hoặc ổ đĩa."},
                {"question_id": "q2", "answer": "Do selectivity của giá trị lọc: nếu bảng nhỏ hoặc giá trị chiếm tỷ lệ cao thì Seq Scan ít random I/O hơn Index Scan."},
                {"question_id": "q3", "answer": "Nếu Rows Removed by Filter rất lớn so với số dòng trả về, cần đưa cột đó vào composite index hoặc partial index."},
            ],
        },
    ]

    for p in proofs:
        await conn.execute(
            """
            INSERT INTO milestone_proofs (
                id, milestone_id, user_id, status, questions, answers, score,
                confidence, corrective_action, created_at, submitted_at
            )
            VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7, $8, $9, $10, $11)
            """,
            p["id"], p["milestone_id"], user_id, p["status"],
            json.dumps(p["questions"]), json.dumps(p["answers"]),
            p["score"], p["confidence"], p["corrective_action"],
            p["created_at"], p["submitted_at"],
        )

    # 2. Concept Masteries & Matching Learner Memory Items (7 concepts)
    masteries_spec = [
        (f"milestone:{r1_m1}", Decimal("0.8800"), 1, 0.85, now_utc - timedelta(days=13)),
        ("asyncio_event_loop", Decimal("0.9000"), 2, 0.85, now_utc - timedelta(days=12)),
        (f"milestone:{r1_m2}", Decimal("0.4800"), 1, 0.90, now_utc - timedelta(days=6)),
        ("postgres_mvcc_isolation", Decimal("0.4200"), 1, 0.85, now_utc - timedelta(days=5)),
        ("btree_composite_index", Decimal("0.6800"), 2, 0.70, now_utc - timedelta(days=4)),
        (f"milestone:{r2_m1}", Decimal("0.8400"), 1, 0.80, now_utc - timedelta(days=7)),
        ("explain_analyze_buffers", Decimal("0.6200"), 1, 0.65, now_utc - timedelta(days=3)),
    ]

    memory_count = 0
    for c_key, m_score, ev_cnt, conf, updated in masteries_spec:
        await conn.execute(
            """
            INSERT INTO learner_concept_masteries (
                id, user_id, concept_key, mastery_score, evidence_count,
                last_evidence_type, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, 'PROVE_MODE', $6)
            """,
            uuid4(), user_id, c_key, m_score, ev_cnt, updated,
        )
        memory_count += 1
        await conn.execute(
            """
            INSERT INTO learner_memory_items (
                id, user_id, memory_key, value, category, epistemic_level,
                confidence, sample_size, evidence, status, created_at, updated_at
            )
            VALUES (
                $1, $2, $3, $4::jsonb, 'KNOWLEDGE', 'OBSERVED', $5, $6,
                $7::jsonb, 'CONFIRMED', $8, $8
            )
            """,
            uuid4(),
            user_id,
            f"prove_mode:{c_key}",
            json.dumps({"concept_key": c_key, "confidence": conf, "mastery_score": float(m_score)}),
            conf,
            ev_cnt,
            json.dumps([{"source": "PROVE_MODE", "mastery_score": float(m_score), "confidence": conf}]),
            updated,
        )

    # 3. Historical Weekly Reviews (Week -2 & Week -1 for Roadmap 1; current week intentionally omitted for live UI test)
    w2_start = current_monday - timedelta(days=14)
    w2_end = w2_start + timedelta(days=6)
    w1_start = current_monday - timedelta(days=7)
    w1_end = w1_start + timedelta(days=6)

    weekly_reviews = [
        {
            "roadmap_id": r1_id,
            "period_start": w2_start,
            "period_end": w2_end,
            "generated_at": _ict_dt(w2_end, 21, 0),
            "summary": {
                "source": "deterministic_features",
                "period_days": 7,
                "completed_minutes": 164,
                "planned_minutes": 195,
                "completed_sessions_count": 4,
                "completed_tasks_count": 4,
                "planned_tasks_count": 4,
                "overdue_tasks_count": 0,
                "adherence_rate_pct": 100.0,
                "task_type_breakdown": {"STANDARD": 3, "MVS": 1},
                "previous_week_completed_minutes": 0,
                "week_over_week_delta_pct": None,
                "mastery_count": 2,
                "avg_mastery_score": 0.89,
                "lowest_mastery_concept": "asyncio_event_loop",
                "proofs_count": 1,
                "avg_proof_score": 88.0,
                "avg_proof_confidence": 0.85,
                "has_sufficient_data": True,
                "efficiency_growth_pct": 14.5,
                "peak_hours": "09:00 - 11:00",
            },
            "reflection": {
                "best_win": "Hoàn thành toàn bộ 4 task AsyncIO và đạt 88/100 điểm Prove Mode Cột mốc 1.",
                "biggest_blocker": "Thứ 6 bận đột xuất chỉ học được phiên MVS 15 phút.",
                "next_week_commitment": "Duy trì khung 09:00 sáng và chuẩn bị lab psql trước khi vào giờ học.",
            },
            "strengths": "Tuần khởi đầu rất chắc chắn với 4/4 nhiệm vụ hoàn thành (164 phút thực học trên 195 phút kế hoạch, bám sát 100% các ngày có lịch). Điểm Prove Mode Cột mốc 1 đạt 88/100 khớp với mức tự tin 85%.",
            "bottlenecks": "Một phiên học ngày thứ 6 bị rút ngắn xuống 15 phút (MVS) do thiếu thời gian đệm buổi chiều; tổng thời lượng thực học thấp hơn kế hoạch 31 phút.",
            "actions": "1. Giữ thói quen sử dụng phiên MVS khi lịch bận để bảo toàn nhịp học.\n2. Đặt sẵn môi trường Docker PostgreSQL trước giờ học 5 phút cho Cột mốc 2.\n3. Chia các bài thực hành Isolation thành block 45–60 phút vào buổi sáng.",
        },
        {
            "roadmap_id": r1_id,
            "period_start": w1_start,
            "period_end": w1_end,
            "generated_at": _ict_dt(w1_end, 21, 15),
            "summary": {
                "source": "deterministic_features",
                "period_days": 7,
                "completed_minutes": 177,
                "planned_minutes": 195,
                "completed_sessions_count": 4,
                "completed_tasks_count": 4,
                "planned_tasks_count": 4,
                "overdue_tasks_count": 0,
                "adherence_rate_pct": 100.0,
                "task_type_breakdown": {"STANDARD": 4},
                "previous_week_completed_minutes": 164,
                "week_over_week_delta_pct": 7.9,
                "mastery_count": 5,
                "avg_mastery_score": 0.67,
                "lowest_mastery_concept": "postgres_mvcc_isolation",
                "proofs_count": 2,
                "avg_proof_score": 68.0,
                "avg_proof_confidence": 0.875,
                "has_sufficient_data": True,
                "efficiency_growth_pct": 7.9,
                "peak_hours": "09:00 - 11:00",
            },
            "reflection": {
                "best_win": "Thực hành tái hiện thành công deadlock và viết xong bài SELECT FOR UPDATE.",
                "biggest_blocker": "Chủ quan khi làm Prove Mode Cột mốc 2 nên mất điểm phần Write Skew ở Repeatable Read.",
                "next_week_commitment": "Viết ví dụ minh họa phản chứng trước khi bấm nộp bài Prove Mode tuần 3.",
            },
            "strengths": "Thời lượng học tăng 7.9% lên 177 phút qua 4 phiên học và hoàn thành đủ 4/4 nhiệm vụ kế hoạch (bám sát lịch 100%). Khả năng triển khai Partial Index và Locking cơ bản ổn định.",
            "bottlenecks": "Cảnh báo Ảo tưởng năng lực ở Cột mốc 2 (PostgreSQL MVCC): mức tự tin 90% nhưng điểm kiểm chứng thực tế chỉ đạt 48/100 do hiểu nhầm Repeatable Read đã tự động chặn Write Skew.",
            "actions": "1. Dành 30 phút ôn tập lại sự khác biệt giữa Snapshot Isolation và Serializable (SSI).\n2. Trước khi nộp Prove Mode Cột mốc 3, tự kiểm tra lại bằng kịch bản lỗi thực tế thay vì nhớ định nghĩa.\n3. Theo dõi sát hạn mức 3 lần dời lịch/tuần khi bước vào tuần Outbox Pattern.",
        },
    ]

    for rev in weekly_reviews:
        await conn.execute(
            """
            INSERT INTO ai_reviews (
                id, roadmap_id, user_id, milestone_id, review_cycle,
                period_start, period_end, quantitative_summary,
                strengths_feedback, bottlenecks_feedback, action_recommendations,
                model_used, generated_at, created_at, updated_at, user_reflection_payload
            )
            VALUES (
                $1, $2, $3, NULL, 'WEEKLY', $4, $5, $6::jsonb,
                $7, $8, $9, 'gemini-3.8-flash-high', $10, $10, $10, $11::jsonb
            )
            """,
            uuid4(), rev["roadmap_id"], user_id,
            rev["period_start"], rev["period_end"], json.dumps(rev["summary"]),
            rev["strengths"], rev["bottlenecks"], rev["actions"],
            rev["generated_at"], json.dumps(rev["reflection"]),
        )
        memory_count += 1
        await conn.execute(
            """
            INSERT INTO learner_memory_items (
                id, user_id, memory_key, value, category, epistemic_level,
                confidence, sample_size, evidence, status, created_at, updated_at
            )
            VALUES (
                $1, $2, $3, $4::jsonb, 'BEHAVIOR', 'OBSERVED', 0.85, 4,
                $5::jsonb, 'CONFIRMED', $6, $6
            )
            """,
            uuid4(),
            user_id,
            f"weekly_review:{rev['roadmap_id']}:{rev['period_end'].isoformat()}",
            json.dumps({
                "period_end": rev["period_end"].isoformat(),
                "completed_minutes": rev["summary"]["completed_minutes"],
                "adherence_rate_pct": rev["summary"]["adherence_rate_pct"],
            }),
            json.dumps([{"source": "WEEKLY_REVIEW", "period_end": rev["period_end"].isoformat()}]),
            rev["generated_at"],
        )

    return len(proofs), len(weekly_reviews), memory_count


async def seed_demo(email: str, password: str, full_name: str) -> SeedSummary:
    user = os.environ.get("POSTGRES_USER", "focusflow_user")
    db_password = os.environ.get("POSTGRES_PASSWORD", "focusflow_secure_password")
    db = os.environ.get("POSTGRES_DB", "focusflow_db")
    host = os.environ.get("POSTGRES_SERVER", "localhost")
    port = int(os.environ.get("POSTGRES_PORT", "5432"))

    now_utc = datetime.now(UTC)
    today = now_utc.astimezone(ICT).date()

    conn = await asyncpg.connect(user=user, password=db_password, database=db, host=host, port=port)
    try:
        async with conn.transaction():
            await _cleanup_existing_user(conn, email)
            user_id = await _seed_account(
                conn, email=email, password=password, full_name=full_name, now_utc=now_utc
            )
            plan = await _seed_roadmaps_and_tasks(conn, user_id=user_id, today=today, now_utc=now_utc)
            pending_session_id, sessions_cnt, notes_cnt = await _seed_sessions_and_reflections(
                conn, user_id=user_id, today=today, plan=plan
            )
            proofs_cnt, reviews_cnt, memory_cnt = await _seed_evaluation_and_mastery(
                conn, user_id=user_id, today=today, now_utc=now_utc, plan=plan
            )
    finally:
        await conn.close()

    return SeedSummary(
        user_id=user_id,
        email=email,
        roadmap1_id=plan["r1_id"],
        roadmap2_id=plan["r2_id"],
        r1_milestones=plan["r1_milestones"],
        r2_milestones=plan["r2_milestones"],
        pending_session_id=pending_session_id,
        today_focus_task_id=plan["today_focus_task_id"],
        counts={
            "milestones": 6,
            "tasks": len(plan["tasks"]),
            "study_sessions": sessions_cnt,
            "study_notes": notes_cnt,
            "milestone_proofs": proofs_cnt,
            "ai_reviews": reviews_cnt,
            "concept_masteries": 7,
            "memory_items": memory_cnt,
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed idempotent FocusFlow demo data for 3 evaluation flows.")
    parser.add_argument("--email", default=DEFAULT_EMAIL, help="Demo account email")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="Demo account password")
    parser.add_argument("--full-name", default=DEFAULT_FULL_NAME, help="Demo account display name")
    args = parser.parse_args()

    summary = asyncio.run(seed_demo(args.email, args.password, args.full_name))
    print("\n[SUCCESS] Seeded FocusFlow evaluation demo dataset:")
    print(f"  Email          : {summary.email}")
    print(f"  Password       : {args.password}")
    print(f"  User ID        : {summary.user_id}")
    print(f"  Roadmap 1 (R1) : {summary.roadmap1_id}")
    print(f"  Roadmap 2 (R2) : {summary.roadmap2_id}")
    print(f"  R1 Milestones  : {[str(m) for m in summary.r1_milestones]}")
    print(f"  Pending Session: {summary.pending_session_id}")
    print(f"  Today Task     : {summary.today_focus_task_id}")
    print("  Row counts     :")
    for tbl, cnt in summary.counts.items():
        print(f"    - {tbl}: {cnt}")


if __name__ == "__main__":
    main()

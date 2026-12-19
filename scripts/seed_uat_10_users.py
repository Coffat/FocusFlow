#!/usr/bin/env python3
"""Seed realistic 7-day UAT usage data for 10 diverse FocusFlow learner accounts (U01-U10).

Target emails are derived from the 10 local Chrome profiles excluding protected profiles
(`vut210225`, `23110329`, `hukhe`). Never deletes or modifies any account outside the exact
10-email allowlist, and aborts immediately if any protected identifier appears in targets.

Usage:
    # Validate all generated rows and schema constraints offline (zero DB writes):
    uv run --directory backend python ../scripts/seed_uat_10_users.py --check-only
    uv run --directory backend python ../scripts/seed_uat_10_users.py --check-only --anchor-date 2026-12-16

    # Seed into deployed database via TARGET_DATABASE_URL:
    TARGET_DATABASE_URL="postgresql://..." uv run --directory backend python ../scripts/seed_uat_10_users.py

    # Explicit opt-in to local .env DB (only if testing locally):
    uv run --directory backend python ../scripts/seed_uat_10_users.py --allow-local-env
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import hashlib
import json
import os
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import asyncpg  # type: ignore[import-untyped]
from pwdlib import PasswordHash

ICT = ZoneInfo("Asia/Ho_Chi_Minh")
DAY_NAMES: tuple[str, ...] = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
_PEAK_BUCKET_ORDER: tuple[str, ...] = ("MORNING", "AFTERNOON", "EVENING", "NIGHT")

PROTECTED_IDENTIFIERS: tuple[str, ...] = ("vut210225", "23110329", "hukhe")

# Default login credential for seeded UAT accounts; never printed to stdout or reports.
DEFAULT_SEED_PASSWORD = os.environ.get("UAT_SEED_PASSWORD", "FocusFlow@UAT2026")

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
    "schedule_proposals",
    "official_schedules",
    "schedule_blocks",
    "tasks",
    "study_sessions",
    "session_tasks",
    "study_notes",
    "pause_records",
    "schedule_change_logs",
    "ai_reviews",
)


@dataclass(frozen=True)
class SessionSpec:
    day_offset: int
    start_hour: int
    start_minute: int
    start_second: int
    planned_minutes: int
    actual_minutes: int
    status: str  # COMPLETED | PARTIAL_COMPLETED | CANCELLED
    session_mode: str  # STANDARD | MVS
    pending_takeaway: bool
    time_sufficiency: str | None
    difficulty: int | None
    focus_level: int | None
    task_index: int
    scratchpad: str | None = None
    takeaway: str | None = None
    self_confidence: int | None = None


@dataclass(frozen=True)
class TaskSpec:
    roadmap_idx: int
    milestone_idx: int
    title: str
    description: str
    estimated_minutes: int
    day_offset: int
    hour: int
    minute: int
    status: str  # TODO | IN_PROGRESS | COMPLETED
    reschedule_count: int = 0
    task_kind: str = "LEARNING"
    resources: tuple[dict[str, str], ...] = ()


@dataclass(frozen=True)
class MilestoneSpec:
    roadmap_idx: int
    sequence_order: int
    title: str
    description: str
    status: str  # PENDING | APPROVED | IN_PROGRESS | COMPLETED
    proof_status: str  # UNVERIFIED | PROVEN | NEEDS_REVIEW
    learning_outcomes: tuple[str, ...]
    completion_criteria: str
    estimated_effort_minutes: int
    phase_name: str
    phase_order: int


@dataclass(frozen=True)
class RoadmapSpec:
    goal_title: str
    goal_description: str
    prior_knowledge_level: str
    clarification_context: str
    roadmap_title: str
    roadmap_description: str
    status: str  # ACTIVE | PAUSED | INITIALIZED
    start_day_offset: int
    target_days_ahead: int
    weekly_reschedule_used: int = 0
    has_official_schedule: bool = True
    has_draft_proposal: bool = False
    draft_proposal_type: str = "INITIAL_SCHEDULE"
    proposal_delay_seconds: int = 240
    apply_delay_seconds: int = 360


@dataclass(frozen=True)
class RelativeSlotSpec:
    """Anchor-relative weekly availability slot (`rel_offset = day_offset % 7`)."""

    rel_offset: int  # 0..6 relative to anchor_date weekday
    start_hour: int
    start_minute: int
    end_hour: int
    end_minute: int
    energy: str  # LOW | MEDIUM | HIGH
    quota_hours: float  # Used for MODE_A (0.5..14.0); ignored/recomputed from FIXED slots in MODE_B


@dataclass(frozen=True)
class UserCohortSpec:
    code: str
    participant_id: str
    email: str
    full_name: str
    persona_group: str
    viewport: str
    tier: str  # FREE | PREMIUM
    availability_mode: str  # MODE_A | MODE_B
    calendar_mode: str  # NONE | EXPORT_ICS
    min_session_minutes: int
    relative_slots: tuple[RelativeSlotSpec, ...]
    signup_day_offset: int
    signup_hour: int
    signup_minute: int
    signup_second: int
    roadmaps: tuple[RoadmapSpec, ...]
    milestones: tuple[MilestoneSpec, ...]
    tasks: tuple[TaskSpec, ...]
    sessions: tuple[SessionSpec, ...]
    pause_spec: tuple[int, int, str, str] | None = None  # (start_off, end_off, status, reason)
    change_logs: tuple[tuple[int, str, str, int, int, str, bool], ...] = ()
    has_weekly_review: bool = False
    review_strengths_note: str = ""
    review_bottlenecks: str = ""
    review_actions: str = ""
    memory_items: tuple[tuple[str, dict[str, Any], str], ...] = ()
    concept_masteries: tuple[tuple[str, str, int, str], ...] = ()
    notifications: tuple[tuple[str, str, str, str, bool], ...] = ()


@dataclass
class BuiltUserBundle:
    spec: UserCohortSpec
    user_row: dict[str, Any]
    availability_row: dict[str, Any]
    slot_rows: list[dict[str, Any]] = field(default_factory=list)
    learner_profile_row: dict[str, Any] = field(default_factory=dict)
    ai_quota_row: dict[str, Any] = field(default_factory=dict)
    ai_usage_rows: list[dict[str, Any]] = field(default_factory=list)
    payment_rows: list[dict[str, Any]] = field(default_factory=list)
    webcal_rows: list[dict[str, Any]] = field(default_factory=list)
    notification_rows: list[dict[str, Any]] = field(default_factory=list)
    goal_rows: list[dict[str, Any]] = field(default_factory=list)
    roadmap_rows: list[dict[str, Any]] = field(default_factory=list)
    milestone_rows: list[dict[str, Any]] = field(default_factory=list)
    official_schedule_rows: list[dict[str, Any]] = field(default_factory=list)
    proposal_rows: list[dict[str, Any]] = field(default_factory=list)
    task_rows: list[dict[str, Any]] = field(default_factory=list)
    block_rows: list[dict[str, Any]] = field(default_factory=list)
    session_rows: list[dict[str, Any]] = field(default_factory=list)
    session_task_rows: list[dict[str, Any]] = field(default_factory=list)
    study_note_rows: list[dict[str, Any]] = field(default_factory=list)
    pause_rows: list[dict[str, Any]] = field(default_factory=list)
    change_log_rows: list[dict[str, Any]] = field(default_factory=list)
    ai_review_rows: list[dict[str, Any]] = field(default_factory=list)
    memory_rows: list[dict[str, Any]] = field(default_factory=list)
    mastery_rows: list[dict[str, Any]] = field(default_factory=list)


def _ict_dt(base_date: date, day_offset: int, hour: int, minute: int, second: int) -> datetime:
    target_day = base_date + timedelta(days=day_offset)
    return datetime.combine(
        target_day,
        time(hour=hour, minute=minute, second=second),
        tzinfo=ICT,
    ).astimezone(UTC)


def _clamp_past_dt(dt_utc: datetime, now_utc: datetime, fallback_minutes_ago: int = 35) -> datetime:
    if dt_utc >= now_utc:
        return now_utc - timedelta(minutes=fallback_minutes_ago, seconds=17)
    return dt_utc


def _build_cohort_specs() -> tuple[UserCohortSpec, ...]:
    """Define U01-U10 (2 IT + 8 Non-IT) matching the 10 allowed Chrome profile emails."""
    return (
        # U01 - Diligent 7-day IT learner (PREMIUM, MODE_B, 1280px)
        UserCohortSpec(
            code="U01",
            participant_id="P01",
            email="vut20167@gmail.com",
            full_name="Vũ Quang Thắng",
            persona_group="Sinh viên khối ngành kỹ thuật",
            viewport="1280px",
            tier="PREMIUM",
            availability_mode="MODE_B",
            calendar_mode="EXPORT_ICS",
            min_session_minutes=25,
            relative_slots=(
                RelativeSlotSpec(0, 8, 0, 10, 30, "HIGH", 2.5),
                RelativeSlotSpec(0, 19, 45, 22, 15, "HIGH", 2.5),
                RelativeSlotSpec(1, 8, 30, 11, 0, "HIGH", 2.5),
                RelativeSlotSpec(1, 19, 45, 22, 15, "HIGH", 2.5),
                RelativeSlotSpec(2, 19, 45, 22, 15, "HIGH", 2.5),
                RelativeSlotSpec(3, 19, 45, 22, 15, "MEDIUM", 2.5),
                RelativeSlotSpec(4, 19, 45, 22, 15, "MEDIUM", 2.5),
                RelativeSlotSpec(5, 19, 45, 22, 15, "HIGH", 2.5),
                RelativeSlotSpec(6, 19, 45, 22, 15, "MEDIUM", 2.5),
            ),
            signup_day_offset=-7,
            signup_hour=19,
            signup_minute=38,
            signup_second=14,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Tự học Backend Go & Docker cho đồ án tốt nghiệp",
                    goal_description="Xây dựng REST API chuẩn sạch với Go net/http, PostgreSQL và đóng gói Docker trong 6 tuần.",
                    prior_knowledge_level="INTERMEDIATE",
                    clarification_context="Đã biết SQL và Git cơ bản; cần tập trung vào Goroutine, Channel và tối ưu Dockerfile.",
                    roadmap_title="Backend Go & REST API Thực chiến",
                    roadmap_description="Lộ trình 3 cột mốc từ cú pháp Go concurrency đến viết API kết nối PostgreSQL.",
                    status="ACTIVE",
                    start_day_offset=-7,
                    target_days_ahead=35,
                    weekly_reschedule_used=0,
                    proposal_delay_seconds=90,
                    apply_delay_seconds=135,
                ),
                RoadmapSpec(
                    goal_title="Đóng gói Microservices với Docker & Docker Compose",
                    goal_description="Nắm multi-stage build, network bridge và healthcheck cho hệ thống backend.",
                    prior_knowledge_level="BEGINNER",
                    clarification_context="Tạm dừng 2 ngày do chuẩn bị bảo vệ đề cương đồ án.",
                    roadmap_title="Docker & Compose Cho Hệ Thống Web",
                    roadmap_description="Lộ trình thực hành container hóa dịch vụ API và PostgreSQL.",
                    status="PAUSED",
                    start_day_offset=-6,
                    target_days_ahead=28,
                    weekly_reschedule_used=0,
                    proposal_delay_seconds=120,
                    apply_delay_seconds=180,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Cột mốc 1: Cú pháp Go, Error Handling & Concurrency", "Hiểu struct, interface, goroutine và channel an toàn.", "COMPLETED", "PROVEN", ("Dùng errgroup và context timeout chuẩn", "Tránh goroutine leak khi hủy request"), "Hoàn thành bài tập worker pool.", 205, "Nền tảng Go", 1),
                MilestoneSpec(0, 2, "Cột mốc 2: REST API, PostgreSQL & Integration Test", "Kết nối pgx pool, viết middleware logging và test HTTP handler.", "IN_PROGRESS", "UNVERIFIED", ("Thiết kế repository tách biệt SQL", "Viết test httptest cho endpoint chính"), "Chạy pass bộ test CRUD.", 290, "Xây dựng API", 2),
                MilestoneSpec(1, 1, "Cột mốc 1: Dockerfile Multi-stage & Compose Network", "Tối ưu image nhỏ gọn và cấu hình healthcheck giữa backend-db.", "IN_PROGRESS", "UNVERIFIED", ("Giảm image size xuống dưới 30MB", "Cấu hình depends_on với condition service_healthy"), "Chạy stack 2 container ổn định.", 200, "Container hóa", 1),
            ),
            tasks=(
                TaskSpec(0, 0, "Cài đặt môi trường Go 1.23 & cấu trúc Go Modules", "Khởi tạo workspace, go.mod và viết CLI nhỏ đầu tiên.", 50, -7, 20, 12, "COMPLETED", resources=({"title": "Effective Go", "url": "https://go.dev/doc/effective_go", "source_type": "OFFICIAL_DOC"},)),
                TaskSpec(0, 0, "Thực hành Generics, Slice & Map Performance trong Go", "So sánh cấp phát bộ nhớ pre-alloc slice và benchmark bằng testing.B.", 55, -6, 9, 0, "COMPLETED"),
                TaskSpec(0, 0, "Thực hành Struct, Interface & Error Wrapping (%w)", "Thiết kế domain error và kiểm tra errors.Is/errors.As.", 50, -6, 20, 8, "COMPLETED"),
                TaskSpec(0, 0, "Luyện Goroutine, Channel & Context Cancellation", "Viết worker pool giới hạn 5 goroutine có graceful shutdown.", 50, -5, 19, 54, "COMPLETED"),
                TaskSpec(0, 1, "Thiết kế Router net/http & Middleware Request ID", "Áp dụng chi/stdlib router mới trên Go 1.22+ kèm JSON response.", 45, -4, 20, 19, "COMPLETED"),
                TaskSpec(0, 1, "Kết nối PostgreSQL bằng pgxpool & Transaction", "Thực hiện truy vấn tham số hóa và rollback an toàn.", 50, -3, 20, 3, "COMPLETED"),
                TaskSpec(0, 1, "Viết Middleware Rate Limiting & Structured Logging (slog)", "Tích hợp log/slog xuất JSON và giới hạn tần suất request theo IP.", 55, -3, 21, 8, "COMPLETED"),
                TaskSpec(0, 1, "Viết Unit Test cho HTTP Handler bằng httptest", "Kiểm thử status code 200/400/404 và payload JSON.", 45, -1, 20, 16, "COMPLETED"),
                TaskSpec(0, 1, "Bổ sung Graceful Shutdown cho HTTP Server", "Lắng nghe SIGTERM/SIGINT để đóng kết nối DB sạch sẽ.", 45, 0, 8, 22, "COMPLETED"),
                TaskSpec(0, 1, "Tối ưu SQL Query & Connection Pool Metrics", "Đo thời gian truy vấn và chỉnh MaxConns phù hợp.", 50, 1, 20, 0, "TODO"),
                TaskSpec(1, 2, "Thiết lập Docker Bridge Network & Biến môi trường .env", "Kết nối container Go với PostgreSQL qua mạng nội bộ không mở port thừa.", 55, -5, 21, 5, "COMPLETED"),
                TaskSpec(1, 2, "Viết Dockerfile Multi-stage cho ứng dụng Go", "Tách builder stage và alpine runtime image.", 45, -2, 20, 27, "COMPLETED"),
                TaskSpec(1, 2, "Tối ưu Layer Caching & .dockerignore cho Build CI", "Tách bước copy go.mod/go.sum để tái sử dụng cache khi build lại.", 55, -2, 21, 20, "COMPLETED"),
                TaskSpec(1, 2, "Cấu hình Compose Healthcheck & Volume bền vững", "Thiết lập pg_isready trước khi khởi động backend.", 45, 2, 20, 0, "TODO", reschedule_count=0),
            ),
            sessions=(
                SessionSpec(-7, 20, 14, 23, 50, 50, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 2, 5, 0, "go mod init + thử linter golangci-lint.", "Go ép xử lý lỗi tường minh ngay tại điểm gọi giúp phát hiện nhánh lỗi sớm.", 5),
                SessionSpec(-6, 9, 2, 15, 55, 55, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 1, "go test -bench=. -benchmem cho slice cap=0 vs cap=1000.", "Khởi tạo trước dung lượng slice bằng make([]T, 0, n) giảm hơn 70% số lần cấp phát bộ nhớ.", 5),
                SessionSpec(-6, 20, 9, 41, 50, 48, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 2, None, "Interface trong Go được thỏa mãn ngầm (implicit), giúp giảm coupling giữa domain và adapter.", 4),
                SessionSpec(-5, 19, 56, 12, 50, 52, "COMPLETED", "STANDARD", False, "TOO_SHORT", 4, 5, 3, "Test race detector: go test -race ./...", "Luôn truyền context.Context vào goroutine để tránh rò rỉ tài nguyên khi client ngắt kết nối.", 5),
                SessionSpec(-5, 21, 6, 34, 55, 54, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 10, None, "User-defined bridge network trong Docker tự hỗ trợ phân giải DNS theo tên service mà không cần link thủ công.", 4),
                SessionSpec(-4, 20, 21, 5, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 4, None, "Middleware bọc http.Handler gắn correlation_id giúp truy vết log từng request rất gọn.", 4),
                SessionSpec(-3, 20, 4, 49, 50, 50, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 5, None, "Dùng defer tx.Rollback(ctx) ngay sau Begin để đảm bảo không treo lock nếu có panic.", 5),
                SessionSpec(-3, 21, 9, 47, 55, 56, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 6, None, "log/slog có cấu trúc key-value chuẩn JSON giúp lọc log lỗi trên production nhanh hơn fmt.Printf rất nhiều.", 5),
                SessionSpec(-2, 20, 29, 33, 45, 44, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 2, 4, 11, None, "Multi-stage build giảm kích thước image từ hơn 800MB xuống còn khoảng 22MB.", 4),
                SessionSpec(-2, 21, 21, 18, 55, 55, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 12, None, "Đặt COPY go.mod go.sum và RUN go mod download trước COPY . giúp giữ nguyên cache khi chỉ sửa code Go.", 5),
                SessionSpec(-1, 20, 17, 52, 45, 44, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 7, None, "httptest.NewRecorder kiểm tra handler trực tiếp không cần mở cổng mạng thật.", 5),
                SessionSpec(0, 8, 24, 19, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 8, None, "signal.NotifyContext kết hợp server.Shutdown cho phép chờ request đang chạy hoàn tất tối đa 10 giây.", 5),
            ),
            pause_spec=(-1, 0, "ACTIVE", "Tạm dừng lộ trình Docker 2 ngày để tập trung bảo vệ đề cương đồ án."),
            change_logs=((1, "DOMINO_SHIFT", "Tự động dời các buổi học Docker sang sau kỳ bảo vệ đề cương (Domino Shift).", 1, 45, "SCHEDULE_PAUSE", False),),
            has_weekly_review=True,
            review_strengths_note="duy trì nhịp học đều đặn cho lộ trình Backend Go & REST API",
            review_bottlenecks="Khối lượng mục Concurrency khá nặng khiến 1 phiên bị đánh giá hơi thiếu thời gian.",
            review_actions="Giữ nhịp 50 phút/phiên cho tuần tới và mở lại lộ trình Docker ngay sau khi hoàn tất bảo vệ đề cương.",
            memory_items=(
                ("preferred_session_duration", {"minutes": 50}, "BEHAVIOR"),
                ("study_style", {"note": "Ưu tiên thực hành viết code kèm test ngay trong phiên"}, "PREFERENCE"),
            ),
            concept_masteries=(("go_concurrency", "0.8600", 3, "PROVE_MODE"), ("pgx_transactions", "0.7800", 2, "PROVE_MODE")),
            notifications=(("WEEKLY_REVIEW_READY", "Báo cáo tuần đã sẵn sàng", "", "/analytics", True),),
        ),
        # U02 - Diligent 6-day Non-IT: IELTS 7.0 (FREE, MODE_A, 375px)
        UserCohortSpec(
            code="U02",
            participant_id="P02",
            email="hoanglechi051@gmail.com",
            full_name="Lê Chí Hoàng",
            persona_group="Sinh viên khối kinh tế/ngoại ngữ",
            viewport="375px",
            tier="FREE",
            availability_mode="MODE_A",
            calendar_mode="NONE",
            min_session_minutes=30,
            relative_slots=(
                RelativeSlotSpec(1, 7, 30, 11, 0, "HIGH", 2.5),
                RelativeSlotSpec(2, 19, 30, 21, 30, "MEDIUM", 1.5),
                RelativeSlotSpec(3, 7, 30, 11, 0, "HIGH", 2.5),
                RelativeSlotSpec(4, 19, 30, 21, 30, "MEDIUM", 1.5),
                RelativeSlotSpec(5, 7, 30, 9, 30, "HIGH", 1.5),
                RelativeSlotSpec(6, 19, 0, 22, 0, "MEDIUM", 2.5),
            ),
            signup_day_offset=-7,
            signup_hour=8,
            signup_minute=17,
            signup_second=43,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Ôn thi chứng chỉ IELTS Academic mục tiêu 7.0",
                    goal_description="Nâng điểm Writing Task 2 và Reading Academic từ band 6.0 lên 7.0 trong 8 tuần.",
                    prior_knowledge_level="INTERMEDIATE",
                    clarification_context="Hiện đạt 6.0 overall (Reading 6.5, Writing 5.5); cần luyện lập dàn ý và quản lý thời gian làm bài.",
                    roadmap_title="IELTS Academic 7.0 — Reading & Writing Trọng Tâm",
                    roadmap_description="Phân bổ xen kẽ bài luyện đoạn đọc học thuật, phân tích đề Task 2 và kiểm tra tiến độ.",
                    status="ACTIVE",
                    start_day_offset=-6,
                    target_days_ahead=49,
                    weekly_reschedule_used=1,
                    proposal_delay_seconds=175,
                    apply_delay_seconds=255,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Giai đoạn 1: Chiến lược Reading True/False/Not Given & Matching", "Tăng tốc độ đọc lướt skimming/scanning xuống dưới 18 phút/passage.", "COMPLETED", "PROVEN", ("Phân biệt rõ False và Not Given", "Đạt tối thiểu 30/40 câu đúng"), "Hoàn thành 3 đề Cambridge Reading.", 260, "Kỹ năng Reading", 1),
                MilestoneSpec(0, 2, "Giai đoạn 2: Cấu trúc Writing Task 2 Opinion & Discussion", "Lập dàn ý 5 phút và viết mở bài + 2 thân bài mạch lạc.", "IN_PROGRESS", "UNVERIFIED", ("Viết topic sentence rõ luận điểm", "Kiểm soát lỗi chia thì và mạo từ"), "Hoàn thành 4 bài luận có tự chấm rubric.", 245, "Kỹ năng Writing", 2),
            ),
            tasks=(
                TaskSpec(0, 0, "Luyện Reading Passage 1: Dạng True/False/Not Given", "Làm Cambridge 17 Test 1 Passage 1 bấm giờ 18 phút và dò từ khóa đồng nghĩa.", 45, -6, 8, 12, "COMPLETED"),
                TaskSpec(0, 0, "Luyện Reading Passage 2: Dạng Matching Information & Summary", "Hoàn thành Cambridge 17 Test 1 Passage 2 và ghi chú cụm từ đánh lạc hướng.", 60, -6, 9, 20, "COMPLETED"),
                TaskSpec(0, 0, "Tổng hợp bảng Paraphrase học thuật chủ đề Môi trường", "Ghi 20 cặp từ đồng nghĩa thường gặp trong Reading.", 45, -5, 20, 6, "COMPLETED"),
                TaskSpec(0, 0, "Giải đề Reading Passage 2 & 3 có bấm giờ nghiêm ngặt", "Phân tích 6 câu sai dạng Matching Headings.", 45, -4, 8, 28, "COMPLETED"),
                TaskSpec(0, 0, "Giải full bộ Cambridge Reading Test 2 có bấm giờ 60 phút", "Thi thử trọn bộ 40 câu và rà soát 7 câu sai thuộc dạng Yes/No/Not Given.", 65, -4, 9, 30, "COMPLETED"),
                TaskSpec(0, 1, "Lập dàn ý Writing Task 2 dạng Agree/Disagree", "Phân tích 3 đề về giáo dục đại học và việc làm từ xa.", 45, -3, 19, 44, "COMPLETED"),
                TaskSpec(0, 1, "Viết hoàn chỉnh 2 đoạn Body Paragraph chủ đề Công nghệ", "Áp dụng cấu trúc PEEL (Point - Explain - Example - Link).", 45, -2, 8, 9, "TODO"),
                TaskSpec(0, 1, "Viết full bài Writing Task 2 dạng Discussion & Tự chấm 4 tiêu chí", "Hoàn thiện bài luận 280 từ chủ đề giao thông công cộng và tự đối chiếu band descriptors.", 65, -1, 19, 0, "COMPLETED"),
                TaskSpec(0, 1, "Luyện Listening Section 3 & 4 chủ đề Nghiên cứu khoa học", "Nghe chép chính tả 10 phút và kiểm tra lỗi số nhiều.", 45, -1, 20, 11, "COMPLETED", reschedule_count=0),
                TaskSpec(0, 1, "Viết bài Writing Task 2 hoàn chỉnh bấm giờ 40 phút", "Tự kiểm tra lại tiêu chí Coherence & Lexical Resource.", 45, 1, 8, 0, "TODO"),
            ),
            sessions=(
                SessionSpec(-6, 8, 14, 29, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 0, None, "Sai câu Not Given thường do tự suy diễn kiến thức nền thay vì bám đúng câu văn trong bài.", 4),
                SessionSpec(-6, 9, 22, 14, 60, 60, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 1, None, "Với Matching Information nên làm sau cùng khi đã nắm bố cục tổng thể từng đoạn văn.", 5),
                SessionSpec(-5, 20, 8, 51, 45, 44, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 2, None, "Nhóm từ đồng nghĩa mitigation = alleviation, exacerbate = worsen xuất hiện lặp lại ở nhiều bài đọc.", 5),
                SessionSpec(-4, 8, 31, 17, 45, 46, "COMPLETED", "STANDARD", False, "TOO_SHORT", 4, 4, 3, None, "Đọc câu đầu và câu cuối đoạn trước giúp loại nhanh 2 tiêu đề nhiễu trong Matching Headings.", 4),
                SessionSpec(-4, 9, 31, 48, 65, 64, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 4, 5, 4, "Đạt 32/40 câu (~7.0 Reading), hụt 4 phút ở đoạn cuối.", "Chia mốc 15-20-25 phút cho 3 passage giúp không bị cuống ở Passage 3.", 5),
                SessionSpec(-3, 19, 46, 3, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 5, None, "Dành 5 phút đầu viết rõ 2 luận điểm chính giúp bài viết không bị lặp ý giữa thân bài 1 và 2.", 4),
                SessionSpec(-2, 8, 11, 42, 45, 31, "PARTIAL_COMPLETED", "STANDARD", False, "TOO_SHORT", 4, 4, 6, "Cần kiểm tra lại collocation với từ 'productivity'.", "Đã viết xong thân bài 1 theo khung PEEL, thân bài 2 mới xong phần lập ý nên dừng ở phút 31.", 4),
                SessionSpec(-1, 19, 1, 33, 65, 66, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 4, 5, 7, None, "Khi viết Discussion cần giữ lập trường nhất quán từ mở bài tới kết bài, tránh đổi ý ở đoạn cuối.", 5),
                SessionSpec(-1, 20, 13, 28, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 8, None, "Trong Listening Section 3 cần chú ý từ phủ định 'actually / used to' vì người nói hay đổi ý cuối câu.", 5),
            ),
            change_logs=((0, "AI_REPLAN", "Dời buổi luyện Listening sang khung giờ tối khác do trùng lịch thi giữa kỳ.", 1, 45, "EXAM_CONFLICT", True),),
            has_weekly_review=True,
            review_strengths_note="giữ vững 6 ngày học liên tiếp trên điện thoại 375px với chất lượng takeaway sát đề thi",
            review_bottlenecks="Một phiên viết Body Paragraph vượt quỹ 45 phút nên chỉ hoàn tất 31/45 phút và nhiệm vụ vẫn đang chờ viết nốt thân bài 2.",
            review_actions="Tách bài viết hoàn chỉnh thành 2 bước: lập dàn ý 25p và viết bài 45p.",
        ),
        # U03 - Diligent 5-day Non-IT: Kế toán trưởng & VAS/IFRS (PREMIUM, MODE_B, 768px)
        UserCohortSpec(
            code="U03",
            participant_id="P03",
            email="dla300521@gmail.com",
            full_name="Đỗ Lan Anh",
            persona_group="Nhân viên văn phòng",
            viewport="768px",
            tier="PREMIUM",
            availability_mode="MODE_B",
            calendar_mode="EXPORT_ICS",
            min_session_minutes=25,
            relative_slots=(
                RelativeSlotSpec(1, 12, 15, 13, 15, "MEDIUM", 1.0),
                RelativeSlotSpec(1, 20, 0, 21, 30, "HIGH", 1.5),
                RelativeSlotSpec(2, 20, 0, 21, 30, "HIGH", 1.5),
                RelativeSlotSpec(3, 12, 15, 13, 15, "MEDIUM", 1.0),
                RelativeSlotSpec(3, 20, 0, 21, 30, "HIGH", 1.5),
                RelativeSlotSpec(4, 20, 0, 21, 30, "HIGH", 1.5),
                RelativeSlotSpec(5, 12, 15, 13, 15, "MEDIUM", 1.0),
                RelativeSlotSpec(6, 12, 15, 13, 15, "MEDIUM", 1.0),
            ),
            signup_day_offset=-7,
            signup_hour=12,
            signup_minute=11,
            signup_second=35,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Ôn thi Chứng chỉ Kế toán trưởng & Chuẩn mực VAS/IFRS",
                    goal_description="Hệ thống hóa luật kế toán, chuẩn mực ghi nhận doanh thu và lập báo cáo tài chính hợp nhất trong 6 tuần.",
                    prior_knowledge_level="INTERMEDIATE",
                    clarification_context="Đang làm kế toán tổng hợp, tranh thủ học khung giờ trưa (12:15–13:15) và buổi tối (20:00–21:30) từ 5–6 buổi/tuần.",
                    roadmap_title="Ôn thi Kế toán trưởng — Tài chính & Chuẩn mực",
                    roadmap_description="Chia theo từng chuyên đề hạch toán, thuế TNDN hoãn lại và phân tích BCTC.",
                    status="ACTIVE",
                    start_day_offset=-6,
                    target_days_ahead=40,
                    weekly_reschedule_used=0,
                    proposal_delay_seconds=150,
                    apply_delay_seconds=225,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Chuyên đề 1: Pháp luật Kế toán & Ghi nhận Doanh thu (VAS 14)", "Nắm 5 điều kiện ghi nhận doanh thu bán hàng và cung cấp dịch vụ.", "COMPLETED", "PROVEN", ("Phân biệt thời điểm chuyển giao rủi ro và lợi ích", "Xử lý chiết khấu thương mại đúng kỳ"), "Làm đúng 85% bộ tình huống trắc nghiệm.", 175, "Pháp luật & Doanh thu", 1),
                MilestoneSpec(0, 2, "Chuyên đề 2: Thuế TNDN hoãn lại & Báo cáo lưu chuyển tiền tệ", "Tính chênh lệch tạm thời chịu thuế và được khấu trừ.", "IN_PROGRESS", "UNVERIFIED", ("Lập bút toán tài sản thuế hoãn lại TK 243", "Đối chiếu dòng tiền từ HĐKD theo phương pháp gián tiếp"), "Giải hoàn chỉnh 2 bài tập lớn lập BCTC.", 195, "Thuế & BCTC", 2),
            ),
            tasks=(
                TaskSpec(0, 0, "Ôn 5 điều kiện ghi nhận doanh thu theo VAS 14 & TT200", "Đọc lại quy định doanh thu nhận trước TK 3387 và phân bổ nhiều kỳ.", 45, -6, 12, 18, "COMPLETED"),
                TaskSpec(0, 0, "Giải bộ 25 câu trắc nghiệm tình huống VAS 14 & Chuẩn mực Kế toán", "Luyện tập nhận diện thời điểm xuất hóa đơn và ghi nhận giá vốn tương ứng.", 60, -6, 20, 10, "COMPLETED"),
                TaskSpec(0, 0, "Bài tập hạch toán Chiết khấu thương mại & Hàng trả lại", "Thực hành định khoản giảm trừ doanh thu TK 521.", 45, -5, 20, 7, "COMPLETED"),
                TaskSpec(0, 0, "Đọc hiểu hợp đồng xây dựng & doanh thu theo tiến độ", "So sánh VAS 15 và IFRS 15 ở bước xác định nghĩa vụ thực hiện.", 25, -4, 12, 22, "COMPLETED"),
                TaskSpec(0, 1, "Thực hành lập Bảng cân đối kế toán & Thuyết minh chỉ tiêu công nợ", "Phân loại phải thu ngắn hạn/dài hạn và dự phòng phải thu khó đòi TK 2293.", 60, -4, 20, 15, "COMPLETED"),
                TaskSpec(0, 1, "Phân biệt chênh lệch vĩnh viễn và chênh lệch tạm thời", "Lập bảng đối chiếu lợi nhuận kế toán và thu nhập chịu thuế.", 45, -3, 20, 14, "COMPLETED"),
                TaskSpec(0, 1, "Hạch toán Tài sản thuế thu nhập hoãn lại (TK 243)", "Giải 3 tình huống trích lập dự phòng bảo hành chưa được trừ thuế.", 45, -1, 12, 16, "COMPLETED"),
                TaskSpec(0, 1, "Lập Báo cáo lưu chuyển tiền tệ phương pháp gián tiếp", "Thực hành điều chỉnh khấu hao, lãi lỗ chênh lệch tỷ giá và vốn lưu động.", 45, 1, 20, 0, "TODO"),
            ),
            sessions=(
                SessionSpec(-6, 12, 19, 44, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 0, None, "Doanh thu nhận trước chưa thực hiện phải treo ở TK 3387 và chỉ kết chuyển khi đã chuyển giao dịch vụ.", 4),
                SessionSpec(-6, 20, 11, 29, 60, 60, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 1, None, "Khi khách hàng có quyền trả hàng trong 30 ngày cần ước tính nghĩa vụ hoàn tiền thay vì ghi nhận toàn bộ doanh thu ngay.", 5),
                SessionSpec(-5, 20, 9, 11, 45, 46, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 2, None, "Chiết khấu thanh toán ghi vào chi phí tài chính TK 635, còn chiết khấu thương mại ghi giảm doanh thu TK 521.", 5),
                SessionSpec(-4, 12, 23, 55, 25, 25, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 3, None, "IFRS 15 tách 5 bước ghi nhận doanh thu rõ hơn VAS 15 ở các hợp đồng đa thành phần.", 4),
                SessionSpec(-4, 20, 16, 40, 60, 58, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 4, 5, 4, None, "Số dư chi tiết TK 131 dư Có phải trình bày riêng sang phần Người mua trả tiền trước chứ không bù trừ trên Bảng CĐKT.", 5),
                SessionSpec(-3, 20, 16, 18, 45, 44, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 4, 4, 5, None, "Chi phí không có hóa đơn hợp lệ là chênh lệch vĩnh viễn, không tạo ra thuế TNDN hoãn lại.", 4),
                SessionSpec(-1, 12, 18, 7, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 4, 5, 6, None, "Chênh lệch tạm thời được khấu trừ phát sinh khi lợi nhuận kế toán nhỏ hơn thu nhập chịu thuế -> ghi nhận TK 243.", 5),
            ),
            pause_spec=(-2, -2, "COMPLETED", "Nghỉ 1 buổi do đi công tác đối chiếu sổ sách chi nhánh."),
            change_logs=((0, "DOMINO_SHIFT", "Tự động dời 1 buổi học sang ngày hôm sau sau khi kết thúc tạm dừng 1 ngày.", 1, 45, "BUSINESS_TRIP", False),),
            has_weekly_review=True,
            review_strengths_note="tận dụng tốt khung giờ trưa 12:15–13:15 và buổi tối; đã đồng bộ WebCal ra lịch cá nhân",
            review_bottlenecks="Màn hình tablet đôi lúc phải cuộn ngang khi kiểm tra lịch chi tiết.",
            review_actions="Hoàn tất bài tập LCTT gián tiếp vào tối mai và giữ chuỗi 5 buổi/tuần.",
        ),
        # U04 - Diligent 5-day Non-IT: JLPT N3 (FREE, MODE_A, 1280px, REVISION_INSERT DRAFT)
        UserCohortSpec(
            code="U04",
            participant_id="P04",
            email="hieulc0481@ut.edu.vn",
            full_name="Lê Chí Hiếu",
            persona_group="Sinh viên khối kinh tế/ngoại ngữ",
            viewport="1280px",
            tier="FREE",
            availability_mode="MODE_A",
            calendar_mode="NONE",
            min_session_minutes=30,
            relative_slots=(
                RelativeSlotSpec(1, 19, 30, 21, 30, "HIGH", 2.0),
                RelativeSlotSpec(2, 19, 0, 22, 0, "HIGH", 2.5),
                RelativeSlotSpec(3, 19, 30, 21, 30, "HIGH", 2.0),
                RelativeSlotSpec(4, 19, 0, 22, 0, "MEDIUM", 2.5),
                RelativeSlotSpec(5, 19, 30, 21, 30, "MEDIUM", 2.0),
                RelativeSlotSpec(6, 19, 30, 21, 30, "HIGH", 2.0),
            ),
            signup_day_offset=-6,
            signup_hour=19,
            signup_minute=14,
            signup_second=52,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Luyện thi tiếng Nhật JLPT N3 (Ngữ pháp, Kanji & Đọc hiểu)",
                    goal_description="Hoàn thiện 120 mẫu ngữ pháp N3 cốt lõi, 350 chữ Kanji và luyện đọc hiểu Chubun trong 10 tuần.",
                    prior_knowledge_level="INTERMEDIATE",
                    clarification_context="Đã đỗ N4 với 132/180 điểm; yếu nhất là phần Đọc hiểu dài và phân biệt các mẫu ngữ pháp gần nghĩa.",
                    roadmap_title="JLPT N3 — Ngữ pháp, Kanji & Đọc hiểu Chubun",
                    roadmap_description="Học theo cụm chủ đề Shinkanzen Master kết hợp ôn tập lặp lại.",
                    status="ACTIVE",
                    start_day_offset=-5,
                    target_days_ahead=60,
                    weekly_reschedule_used=0,
                    has_draft_proposal=True,
                    draft_proposal_type="REVISION_INSERT",
                    proposal_delay_seconds=135,
                    apply_delay_seconds=195,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Tuần 1: Cụm ngữ pháp Thời gian & Điều kiện (〜うちに, 〜最中に, 〜わけにはいかない)", "Phân biệt sắc thái và viết 2 câu ví dụ mỗi mẫu.", "COMPLETED", "PROVEN", ("Dùng đúng 〜うちに và 〜間に", "Nắm cấu trúc 〜わけにはいかない (không thể vì lý do đạo đức/quy tắc)"), "Đạt 18/20 câu trắc nghiệm.", 205, "Ngữ pháp N3", 1),
                MilestoneSpec(0, 2, "Tuần 2: Kanji Chủ đề Đời sống & Đọc hiểu Đoạn ngắn (Tanbun)", "Nhớ âm On/Kun của 60 Kanji và tìm ý chính đoạn văn 200 chữ.", "IN_PROGRESS", "UNVERIFIED", ("Đọc trôi chảy 60 chữ Hán trong ngữ cảnh", "Trả lời đúng 4/5 đoạn Tanbun"), "Hoàn thành 10 đoạn đọc ngắn.", 210, "Kanji & Đọc hiểu", 2),
            ),
            tasks=(
                TaskSpec(0, 0, "Học 10 mẫu ngữ pháp chỉ thời điểm (〜うちに・〜最中に・〜ばかりに)", "Đọc sách Shinkanzen N3 bài 1-2 và đặt ví dụ.", 50, -5, 19, 43, "COMPLETED"),
                TaskSpec(0, 0, "Luyện nghe hiểu Mondai 1 (Nắm ý chính) & Chép từ khóa", "Nghe 6 đoạn hội thoại công việc/trường học và ghi chú hành động cần làm tiếp theo.", 55, -5, 20, 50, "COMPLETED"),
                TaskSpec(0, 0, "Phân biệt 〜わけにはいかない và 〜ないわけにはいかない", "Giải 20 câu điền từ vào chỗ trống có ngữ cảnh hội thoại.", 50, -4, 20, 5, "COMPLETED"),
                TaskSpec(0, 0, "Ôn 30 Kanji nhóm Hành động & Giao thông", "Viết nháp âm Kun và ghép từ vựng hay thi N3.", 50, -3, 19, 51, "COMPLETED"),
                TaskSpec(0, 1, "Đọc hiểu tổng hợp 3 đoạn văn trung bình (Chubun) chủ đề Đời sống", "Luyện kỹ thuật gạch chân liên từ nguyên nhân - kết quả và tóm tắt ý từng đoạn.", 60, -3, 20, 55, "COMPLETED"),
                TaskSpec(0, 1, "Luyện 5 bài đọc hiểu ngắn (Tanbun) chủ đề Thư thông báo", "Xác định từ nối nghịch ý và câu hỏi 'Tại sao tác giả viết...'", 50, -2, 20, 14, "COMPLETED"),
                TaskSpec(0, 1, "Tổng ôn 30 Kanji tiếp theo & Nghe hiểu Mondai 2", "Nghe các câu hỏi suy luận lý do từ hội thoại.", 50, -1, 19, 48, "COMPLETED"),
                TaskSpec(0, 1, "Luyện 4 bài đọc hiểu trung bình (Chubun) bấm giờ", "Kiểm soát mỗi bài tối đa 10 phút.", 50, 1, 20, 0, "TODO"),
            ),
            sessions=(
                SessionSpec(-5, 19, 45, 9, 50, 50, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 0, None, "〜うちに mang nghĩa 'tranh thủ lúc trạng thái còn chưa đổi' nên vế sau thường là hành động có chủ đích.", 5),
                SessionSpec(-5, 20, 51, 18, 55, 56, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 1, None, "Trong Mondai 1 cần nghe kỹ từ chuyển tiếp như まず (trước hết) và あとで (sau đó) để không chọn nhầm thứ tự việc.", 5),
                SessionSpec(-4, 20, 7, 36, 50, 49, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 2, None, "〜わけにはいかない là 'không thể làm dù muốn' (vì quy tắc/tình huống), khác với 〜はずがない (chắc chắn không có chuyện).", 4),
                SessionSpec(-3, 19, 53, 21, 50, 50, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 3, None, "Học Kanji theo cặp từ ghép 2 chữ (ví dụ 交通, 連絡) nhớ lâu gấp đôi học từng chữ rời.", 5),
                SessionSpec(-3, 20, 56, 4, 60, 59, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 4, 5, 4, None, "Khi đọc Chubun nên đọc câu hỏi trước để định vị đoạn chứa gạch chân, tiết kiệm được 2-3 phút mỗi bài.", 5),
                SessionSpec(-2, 20, 16, 44, 50, 50, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 4, 4, 5, None, "Trong bài đọc ngắn N3, đáp án thường nằm ngay sau từ nối しかし hoặc つまり.", 4),
                SessionSpec(-1, 19, 50, 12, 50, 51, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 6, None, "Mondai 2 hay bẫy bằng cách nhắc cả 4 đáp án trong băng nhưng bác bỏ 3 phương án đầu.", 5),
            ),
            has_weekly_review=True,
            review_strengths_note="duy trì tốc độ học đều ~50 phút/phiên vào buổi tối và có đề xuất ôn tập ngắt quãng 20 phút",
            review_bottlenecks="Phần đọc Chubun cần giữ kỷ luật thời gian 10 phút/bài để không hụt giờ cuối đề.",
            review_actions="Áp dụng bản nháp ôn tập ngữ pháp 20 phút trước khi chuyển sang bài đọc dài.",
            concept_masteries=(("jlpt_n3_time_grammar", "0.6800", 2, "PROVE_MODE"),),
        ),
        # U05 - Moderate 3-day Career Switcher IT #2: Web Frontend (FREE, MODE_A, 1280px)
        UserCohortSpec(
            code="U05",
            participant_id="P05",
            email="nguyensevin1@gmail.com",
            full_name="Nguyễn Minh Tuân",
            persona_group="Người chuyển ngành",
            viewport="1280px",
            tier="FREE",
            availability_mode="MODE_A",
            calendar_mode="NONE",
            min_session_minutes=30,
            relative_slots=(
                RelativeSlotSpec(1, 20, 0, 21, 30, "HIGH", 1.5),
                RelativeSlotSpec(2, 20, 0, 21, 30, "MEDIUM", 1.5),
                RelativeSlotSpec(3, 20, 0, 21, 30, "MEDIUM", 1.5),
                RelativeSlotSpec(4, 20, 0, 21, 30, "LOW", 1.5),
                RelativeSlotSpec(5, 20, 0, 21, 30, "MEDIUM", 1.5),
                RelativeSlotSpec(6, 20, 0, 21, 30, "MEDIUM", 1.5),
            ),
            signup_day_offset=-6,
            signup_hour=20,
            signup_minute=6,
            signup_second=19,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Kỹ sư cơ khí chuyển ngành tự học Web Frontend (HTML/CSS/JS)",
                    goal_description="Nắm vững HTML ngữ nghĩa, Flexbox/Grid và JavaScript DOM trong 12 tuần với quỹ 1.5h mỗi tối.",
                    prior_knowledge_level="BEGINNER",
                    clarification_context="Đi làm nhà máy đến 18h30, thường xuyên có tăng ca đột xuất 1-2 buổi/tuần.",
                    roadmap_title="Frontend Cơ Bản Cho Người Chuyển Ngành",
                    roadmap_description="Từng bước thực hành giao diện tĩnh và thao tác DOM không cần khung quá nặng.",
                    status="ACTIVE",
                    start_day_offset=-5,
                    target_days_ahead=75,
                    weekly_reschedule_used=0,
                    proposal_delay_seconds=270,
                    apply_delay_seconds=390,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Phần 1: HTML Semantic & Bố cục Flexbox / CSS Grid", "Dựng được trang giới thiệu sản phẩm responsive cơ bản.", "IN_PROGRESS", "UNVERIFIED", ("Phân biệt display flex và grid", "Dựng form liên hệ chuẩn semantic"), "Hoàn thành 1 trang landing tĩnh.", 225, "HTML & CSS", 1),
            ),
            tasks=(
                TaskSpec(0, 0, "Cấu trúc HTML Semantic & Thuộc tính Accessibility cơ bản", "Thực hành header, nav, main, section và label cho form.", 45, -5, 20, 17, "COMPLETED"),
                TaskSpec(0, 0, "Thực hành CSS Box Model & Flexbox căn chỉnh thanh điều hướng", "Hiểu flex-direction, justify-content và align-items.", 45, -4, 20, 24, "COMPLETED"),
                TaskSpec(0, 0, "Dựng lưới sản phẩm 3 cột bằng CSS Grid", "Dùng repeat(auto-fit, minmax(220px, 1fr)) cho responsive.", 45, -2, 20, 11, "COMPLETED"),
                TaskSpec(0, 0, "Làm bài tập Responsive Media Queries 375px-1280px", "Kiểm tra thanh cuộn ngang và kích thước chữ trên mobile.", 45, -1, 20, 30, "TODO", reschedule_count=0),
                TaskSpec(0, 0, "Nhập môn JavaScript: Biến, Mảng & Bắt sự kiện Click", "Viết nút đóng/mở menu đơn giản bằng addEventListener.", 45, 1, 20, 0, "TODO"),
            ),
            sessions=(
                SessionSpec(-5, 20, 19, 31, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 0, None, "Dùng thẻ semantic như <main>, <nav>, <button> thay cho toàn <div> giúp screen reader và CSS rõ nghĩa hơn.", 4),
                SessionSpec(-4, 20, 26, 8, 45, 43, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 1, None, "justify-content căn theo trục chính (main axis), còn align-items căn theo trục phụ (cross axis).", 4),
                SessionSpec(-3, 20, 41, 50, 45, 12, "CANCELLED", "STANDARD", False, "TOO_SHORT", 4, 2, 2, None, None, None),
                SessionSpec(-2, 20, 13, 4, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 2, None, "CSS Grid với auto-fit và minmax giúp chia cột tự động co giãn mà không cần viết quá nhiều breakpoint.", 4),
            ),
            pause_spec=(-3, -3, "COMPLETED", "Tăng ca đột xuất ở xưởng cơ khí đến 21h30."),
            change_logs=((0, "DOMINO_SHIFT", "Dời bài CSS Grid sang tối hôm sau do tăng ca đột xuất.", 1, 45, "OVERTIME", False),),
        ),
        # U06 - Moderate 3-day Non-IT: Excel nâng cao & Power BI (FREE, MODE_B, 375px)
        UserCohortSpec(
            code="U06",
            participant_id="P06",
            email="lechih146@gmail.com",
            full_name="Lê Chí Hường",
            persona_group="Nhân viên văn phòng",
            viewport="375px",
            tier="FREE",
            availability_mode="MODE_B",
            calendar_mode="NONE",
            min_session_minutes=25,
            relative_slots=(
                RelativeSlotSpec(0, 9, 0, 11, 0, "HIGH", 2.0),
                RelativeSlotSpec(2, 20, 0, 21, 30, "MEDIUM", 1.5),
                RelativeSlotSpec(3, 20, 0, 21, 30, "HIGH", 1.5),
                RelativeSlotSpec(4, 20, 0, 21, 30, "HIGH", 1.5),
                RelativeSlotSpec(5, 19, 30, 21, 30, "HIGH", 2.0),
                RelativeSlotSpec(6, 9, 0, 11, 0, "HIGH", 2.0),
                RelativeSlotSpec(6, 20, 0, 21, 30, "MEDIUM", 1.5),
            ),
            signup_day_offset=-5,
            signup_hour=20,
            signup_minute=4,
            signup_second=27,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Làm chủ Excel nâng cao & Power BI cho báo cáo kinh doanh",
                    goal_description="Tự động hóa file tổng hợp doanh số hàng tuần bằng Power Query, PivotTable và hàm DAX cơ bản.",
                    prior_knowledge_level="BEGINNER",
                    clarification_context="Đang dùng VLOOKUP và Pivot cơ bản ở công ty, muốn giảm thời gian làm báo cáo thứ Hai.",
                    roadmap_title="Excel Nâng Cao & Power BI Báo Cáo Doanh Thu",
                    roadmap_description="Học cách chuẩn hóa dữ liệu thô và tạo dashboard tự cập nhật.",
                    status="ACTIVE",
                    start_day_offset=-5,
                    target_days_ahead=35,
                    weekly_reschedule_used=0,
                    proposal_delay_seconds=215,
                    apply_delay_seconds=315,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Phần 1: XLOOKUP, SUMIFS & Làm sạch dữ liệu bằng Power Query", "Ghép nhiều file CSV bán hàng tự động không cần copy tay.", "IN_PROGRESS", "UNVERIFIED", ("Thay thế VLOOKUP bằng XLOOKUP xử lý lỗi gọn", "Biết Unpivot cột tháng trong Power Query"), "Tạo được bảng tổng hợp sạch từ 3 file mẫu.", 305, "Xử lý dữ liệu", 1),
            ),
            tasks=(
                TaskSpec(0, 0, "Thay thế VLOOKUP bằng XLOOKUP & Xử lý lỗi #N/A", "Thực hành dò tìm 2 chiều và trả về giá trị mặc định.", 25, -4, 20, 14, "COMPLETED"),
                TaskSpec(0, 0, "Tổng hợp doanh số đa điều kiện với SUMIFS & PivotTable", "Tạo Slicer lọc theo khu vực và nhóm khách hàng.", 45, -3, 20, 19, "COMPLETED"),
                TaskSpec(0, 0, "Ghép dữ liệu bán hàng từ nhiều file CSV bằng Power Query Folder", "Tự động nối 6 file báo cáo chi nhánh theo cùng cấu trúc cột.", 50, -2, 20, 5, "COMPLETED"),
                TaskSpec(0, 0, "Xây dựng mô hình dữ liệu Star Schema (Fact/Dimension) trong Power BI", "Thiết lập quan hệ 1-nhiều giữa bảng Doanh số và bảng Khách hàng/Thời gian.", 50, -1, 9, 30, "COMPLETED"),
                TaskSpec(0, 0, "Làm sạch dữ liệu thô bằng Power Query (Split & Unpivot)", "Chuyển bảng báo cáo ngang theo 12 tháng về dạng chuẩn dọc.", 45, -1, 20, 23, "COMPLETED"),
                TaskSpec(0, 0, "Viết công thức DAX CALCULATE & SAMEPERIODLASTYEAR", "So sánh doanh thu tháng này với cùng kỳ năm ngoái.", 45, 0, 9, 15, "TODO"),
                TaskSpec(0, 0, "Thiết kế Dashboard KPI 1 trang trên Power BI Desktop", "Sắp xếp card KPI, biểu đồ cột và bộ lọc ngày.", 45, 2, 20, 10, "TODO"),
            ),
            sessions=(
                SessionSpec(-4, 20, 16, 11, 25, 25, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 2, 5, 0, None, "XLOOKUP không bị gãy công thức khi chèn thêm cột giữa bảng và hỗ trợ tìm ngược từ dưới lên.", 5),
                SessionSpec(-3, 20, 21, 38, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 1, None, "Đưa vùng dữ liệu vào Excel Table (Ctrl+T) trước khi tạo PivotTable giúp tự động mở rộng khi thêm dòng mới.", 4),
                SessionSpec(-2, 20, 6, 52, 50, 49, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 2, None, "Kết nối Folder trong Power Query chỉ cần thả file CSV tháng mới vào thư mục rồi bấm Refresh là tự động cập nhật.", 5),
                SessionSpec(-1, 9, 32, 15, 50, 51, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 3, None, "Tách bảng DimDate riêng và đánh dấu Mark as Date Table giúp các hàm Time Intelligence hoạt động chính xác.", 5),
                SessionSpec(-1, 20, 25, 49, 45, 44, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 5, 4, None, "Unpivot Columns trong Power Query biến bảng báo cáo 12 cột tháng thành 2 cột Tháng và Giá trị rất dễ vẽ biểu đồ.", 5),
            ),
        ),
        # U07 - Moderate 3-day Non-IT: Digital Marketing & Ads (FREE, MODE_A, 768px)
        UserCohortSpec(
            code="U07",
            participant_id="P07",
            email="qkhue2@gmail.com",
            full_name="Nguyễn Ngọc Khuê",
            persona_group="Nhân viên văn phòng",
            viewport="768px",
            tier="FREE",
            availability_mode="MODE_A",
            calendar_mode="NONE",
            min_session_minutes=25,
            relative_slots=(
                RelativeSlotSpec(1, 19, 30, 21, 0, "MEDIUM", 1.5),
                RelativeSlotSpec(2, 19, 30, 21, 0, "MEDIUM", 1.5),
                RelativeSlotSpec(3, 19, 30, 21, 0, "MEDIUM", 1.5),
                RelativeSlotSpec(4, 19, 30, 21, 0, "MEDIUM", 1.5),
                RelativeSlotSpec(5, 19, 30, 21, 0, "MEDIUM", 1.5),
                RelativeSlotSpec(6, 14, 0, 21, 0, "HIGH", 1.5),
            ),
            signup_day_offset=-5,
            signup_hour=19,
            signup_minute=42,
            signup_second=8,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Thực hành Digital Marketing & Chạy quảng cáo đa kênh",
                    goal_description="Lập kế hoạch phễu chuyển đổi, đọc chỉ số ROAS/CPA và tối ưu nội dung quảng cáo Meta & TikTok Ads.",
                    prior_knowledge_level="BEGINNER",
                    clarification_context="Đang phụ trách nội dung fanpage bán lẻ, muốn hiểu cách đo lường chuyển đổi và test A/B.",
                    roadmap_title="Digital Marketing Thực Chiến & Đo Lường Chuyển Đổi",
                    roadmap_description="Đi từ chân dung khách hàng đến setup chiến dịch và đọc chỉ số hiệu quả.",
                    status="ACTIVE",
                    start_day_offset=-4,
                    target_days_ahead=35,
                    weekly_reschedule_used=0,
                    proposal_delay_seconds=350,
                    apply_delay_seconds=510,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Giai đoạn 1: Phễu khách hàng (TOFU-MOFU-BOFU) & Hook Content", "Viết 3 kịch bản video ngắn giữ chân 3 giây đầu và gắn UTM tracking.", "IN_PROGRESS", "UNVERIFIED", ("Tính đúng CTR, CPC, CPM và CPA", "Phân biệt mục tiêu Awareness và Conversion"), "Hoàn thành bảng kế hoạch test 3 mẫu quảng cáo.", 205, "Chiến lược & Chỉ số", 1),
            ),
            tasks=(
                TaskSpec(0, 0, "Xây dựng phễu TOFU-MOFU-BOFU cho sản phẩm gia dụng", "Xác định thông điệp và CTA phù hợp từng giai đoạn mua hàng.", 45, -4, 19, 51, "COMPLETED"),
                TaskSpec(0, 0, "Hiểu các chỉ số cốt lõi: CTR, CPC, CPM, CPA và ROAS", "Lập bảng Excel tính điểm hòa vốn CPA tối đa theo biên lợi nhuận.", 25, -3, 20, 14, "COMPLETED"),
                TaskSpec(0, 0, "Viết 5 mẫu Hook 3 giây đầu cho TikTok & Reels", "Áp dụng mô hình Problem-Agitate-Solve cho video ngắn.", 45, -1, 19, 40, "TODO"),
                TaskSpec(0, 0, "Cài đặt UTM Parameters & Đọc báo cáo nguồn truy cập", "Phân biệt traffic từ bài viết tự nhiên và quảng cáo trả phí.", 45, 1, 19, 40, "TODO"),
                TaskSpec(0, 0, "Thiết lập A/B Test 2 nhóm đối tượng quảng cáo", "So sánh hiệu quả tệp Lookalike và tệp quan tâm sở thích.", 45, 2, 19, 30, "TODO"),
            ),
            sessions=(
                SessionSpec(-4, 19, 53, 14, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 0, None, "Không nên chạy chuyển đổi trực tiếp tới khách lạnh mà thiếu nội dung MOFU giải đáp uy tín và đánh giá thật.", 4),
                SessionSpec(-3, 20, 16, 42, 25, 18, "PARTIAL_COMPLETED", "STANDARD", False, "TOO_SHORT", 3, 3, 1, None, "Nếu CTR tốt (>1.5%) nhưng không có đơn thì vấn đề nằm ở trang đích hoặc giá bán chứ không phải mẫu quảng cáo.", 4),
                SessionSpec(-1, 14, 18, 5, 25, 25, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 2, 4, 1, None, "Rà soát lại bảng tính biên lợi nhuận: mức CPA mục tiêu không được vượt quá 28% giá trị đơn hàng.", 4),
            ),
            pause_spec=(-2, -2, "COMPLETED", "Tạm nghỉ 1 ngày do bận chạy sự kiện livestream cuối tháng."),
            change_logs=((0, "DOMINO_SHIFT", "Dời lịch 1 ngày do bận chạy chiến dịch livestream.", 2, 90, "CAMPAIGN_DUTY", False),),
        ),
        # U08 - Moderate 3-day Non-IT: TOEIC 750+ (FREE, MODE_B, 1280px)
        UserCohortSpec(
            code="U08",
            participant_id="P08",
            email="ld2828262@gmail.com",
            full_name="Dương Tùng Lâm",
            persona_group="Sinh viên khối kinh tế/ngoại ngữ",
            viewport="1280px",
            tier="FREE",
            availability_mode="MODE_B",
            calendar_mode="NONE",
            min_session_minutes=25,
            relative_slots=(
                RelativeSlotSpec(1, 20, 0, 21, 30, "MEDIUM", 1.5),
                RelativeSlotSpec(4, 8, 0, 9, 30, "HIGH", 1.5),
                RelativeSlotSpec(5, 20, 0, 21, 30, "MEDIUM", 1.5),
                RelativeSlotSpec(6, 8, 0, 9, 30, "HIGH", 1.5),
            ),
            signup_day_offset=-4,
            signup_hour=8,
            signup_minute=12,
            signup_second=39,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Ôn thi TOEIC 750+ chuẩn đầu ra đại học",
                    goal_description="Tăng điểm Part 2, Part 5 ngữ pháp nhanh và Part 7 đọc hiểu kép trong 6 tuần.",
                    prior_knowledge_level="INTERMEDIATE",
                    clarification_context="Thi thử đầu vào được 585 điểm; hay mất điểm ở Part 5 câu từ loại và hết giờ ở 15 câu cuối Part 7.",
                    roadmap_title="TOEIC 750+ — Tối Ưu Tốc Độ Part 5 & Part 7",
                    roadmap_description="Kết hợp các phiên Pomodoro 25 phút giải đề ngắn và rút lỗi sai.",
                    status="ACTIVE",
                    start_day_offset=-3,
                    target_days_ahead=38,
                    weekly_reschedule_used=0,
                    proposal_delay_seconds=185,
                    apply_delay_seconds=270,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Chặng 1: Chốt điểm chắc Part 2 & Part 5 (Từ loại - Giới từ)", "Giải 30 câu Part 5 trong dưới 12 phút với tỷ lệ đúng >= 85%.", "IN_PROGRESS", "UNVERIFIED", ("Nhận diện đuôi từ loại trong 5 giây", "Tránh bẫy câu hỏi gián tiếp Part 2"), "Đạt >= 26/30 câu Part 5.", 140, "Nền tảng Part 2 & 5", 1),
            ),
            tasks=(
                TaskSpec(0, 0, "Hệ thống hóa 4 nhóm từ loại (N/Adj/Adv/V) cho Part 5", "Làm 30 câu chọn từ loại và ghi lại hậu tố hay gặp.", 25, -3, 8, 16, "COMPLETED"),
                TaskSpec(0, 0, "Luyện Listening Part 2: Câu hỏi Wh- & Câu trả lời gián tiếp", "Nghe 25 câu và chép lại các mẫu từ chối khéo.", 45, -2, 20, 14, "COMPLETED"),
                TaskSpec(0, 0, "Luyện Part 5 chuyên đề Liên từ & Giới từ (Although vs Despite)", "Làm bộ 30 câu phân biệt mệnh đề và cụm danh từ.", 25, -1, 8, 22, "COMPLETED"),
                TaskSpec(0, 0, "Giải 3 bài đọc Double Passage Part 7 bấm giờ 15 phút", "Tập kỹ thuật tìm thông tin chéo giữa email và hóa đơn.", 45, 1, 20, 0, "TODO"),
            ),
            sessions=(
                SessionSpec(-3, 8, 18, 27, 25, 25, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 2, 5, 0, "Sau mạo từ + trước danh từ thường là tính từ; trước động từ thường/tính từ là trạng từ.", "Khoanh vị trí trống trước-sau 2 từ giúp loại đáp án sai ngữ pháp chỉ trong dưới 8 giây.", 5),
                SessionSpec(-2, 20, 16, 41, 45, 45, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 1, None, "Part 2 thường có đáp án đúng không lặp lại từ khóa trong câu hỏi mà trả lời bằng cách gợi ý ('Let's check with...').", 4),
                SessionSpec(-1, 8, 24, 15, 25, 25, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 2, None, "Sau 'Despite / In spite of' phải là cụm danh từ hoặc V-ing, còn 'Although / Even though' đi với S + V.", 4),
            ),
        ),
        # U09 - Light/New 2-day Non-IT: Thiết kế UI/UX Figma (FREE, MODE_A, 375px, Cold-start)
        UserCohortSpec(
            code="U09",
            participant_id="P09",
            email="lekevic7@gmail.com",
            full_name="Lê Gia Bảo",
            persona_group="Người chuyển ngành",
            viewport="375px",
            tier="FREE",
            availability_mode="MODE_A",
            calendar_mode="NONE",
            min_session_minutes=25,
            relative_slots=(
                RelativeSlotSpec(1, 20, 30, 21, 30, "MEDIUM", 1.0),
                RelativeSlotSpec(3, 10, 0, 11, 30, "HIGH", 1.5),
                RelativeSlotSpec(4, 20, 30, 21, 30, "MEDIUM", 1.0),
                RelativeSlotSpec(6, 20, 30, 21, 30, "MEDIUM", 1.0),
            ),
            signup_day_offset=-3,
            signup_hour=20,
            signup_minute=9,
            signup_second=48,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Tự học Thiết kế UI/UX cơ bản với Figma",
                    goal_description="Làm quen Auto Layout, Component, Typography và dựng 3 màn hình app bán hàng trên mobile.",
                    prior_knowledge_level="BEGINNER",
                    clarification_context="Mới làm quen thiết kế giao diện, chưa biết dùng Auto Layout và Design Tokens.",
                    roadmap_title="Nhập Môn Thiết Kế UI/UX Với Figma",
                    roadmap_description="Lộ trình thực hành từng công cụ nhỏ 25–30 phút mỗi buổi.",
                    status="ACTIVE",
                    start_day_offset=-3,
                    target_days_ahead=30,
                    weekly_reschedule_used=0,
                    proposal_delay_seconds=470,
                    apply_delay_seconds=690,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Bước 1: Frame, Grid 8pt & Auto Layout cơ bản", "Thiết kế card sản phẩm co giãn linh hoạt không bị vỡ chữ.", "IN_PROGRESS", "UNVERIFIED", ("Dùng lưới 4 cột cho mobile 375px", "Thiết lập padding và gap trong Auto Layout"), "Hoàn thành 2 component Card & Button.", 85, "Làm quen Figma", 1),
            ),
            tasks=(
                TaskSpec(0, 0, "Làm quen Frame 375px, Layout Grid & Khoảng cách 8pt", "Tạo file Figma đầu tiên và dựng lưới 4 cột cho màn hình mobile.", 25, -3, 20, 33, "COMPLETED"),
                TaskSpec(0, 0, "Thực hành Auto Layout cho nút bấm & Card sản phẩm", "Thử nghiệm Hug Contents và Fill Container khi đổi độ dài chữ.", 30, -1, 20, 41, "COMPLETED"),
                TaskSpec(0, 0, "Tạo Styles cho Màu sắc & Bộ chữ Typography", "Đặt tên theo vai trò (Heading, Body, Muted) để dễ tái sử dụng.", 30, 1, 20, 30, "TODO"),
            ),
            sessions=(
                SessionSpec(-3, 20, 35, 11, 25, 25, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 0, None, "Hệ lưới 8pt giúp khoảng cách giữa các thẻ đều mắt; trên màn hình 375px thường dùng 4 cột với margin 16px.", 4),
                SessionSpec(-1, 20, 43, 27, 30, 28, "COMPLETED", "STANDARD", False, "JUST_RIGHT", 3, 4, 1, None, "Bật Fill Container cho thẻ chữ bên trong Auto Layout giúp card tự xuống dòng khi nội dung dài ra.", 4),
            ),
        ),
        # U10 - Light/New 1-day Non-IT: Quản lý dự án Agile/Scrum (FREE, MODE_A, 768px, Cold-start, AI_RECOVERY DRAFT)
        UserCohortSpec(
            code="U10",
            participant_id="P10",
            email="dvu32556@gmail.com",
            full_name="Dương Hoàng Vũ",
            persona_group="Khác",
            viewport="768px",
            tier="FREE",
            availability_mode="MODE_A",
            calendar_mode="NONE",
            min_session_minutes=25,
            relative_slots=(
                RelativeSlotSpec(1, 20, 0, 21, 0, "MEDIUM", 1.0),
                RelativeSlotSpec(2, 20, 0, 21, 0, "HIGH", 1.0),
                RelativeSlotSpec(3, 20, 0, 21, 0, "MEDIUM", 1.0),
                RelativeSlotSpec(6, 20, 0, 21, 0, "MEDIUM", 1.0),
            ),
            signup_day_offset=-1,
            signup_hour=19,
            signup_minute=44,
            signup_second=31,
            roadmaps=(
                RoadmapSpec(
                    goal_title="Tự học Quản lý dự án Agile/Scrum & chuẩn bị chứng chỉ PMP cơ bản",
                    goal_description="Nắm các nghi thức Scrum, cách viết User Story và phân biệt phạm vi dự án Agile vs Waterfall.",
                    prior_knowledge_level="BEGINNER",
                    clarification_context="Mới chuyển sang điều phối nhóm vận hành, muốn hệ thống lại quy trình giao việc và theo dõi tiến độ.",
                    roadmap_title="Quản Lý Dự Án Agile/Scrum Thực Tiễn",
                    roadmap_description="Làm quen khái niệm cơ bản và áp dụng vào sprint 2 tuần.",
                    status="ACTIVE",
                    start_day_offset=-1,
                    target_days_ahead=30,
                    weekly_reschedule_used=0,
                    has_draft_proposal=True,
                    draft_proposal_type="AI_RECOVERY",
                    proposal_delay_seconds=600,
                    apply_delay_seconds=885,
                ),
            ),
            milestones=(
                MilestoneSpec(0, 1, "Phần 1: 3 Vai trò, 5 Nghi thức & 3 Tạo tác trong Scrum", "Hiểu trách nhiệm Product Owner, Scrum Master và quy trình Sprint Planning.", "APPROVED", "UNVERIFIED", ("Phân biệt Product Backlog và Sprint Backlog", "Viết được User Story theo mẫu As a / I want / So that"), "Hoàn thành backlog mẫu 8 đầu việc.", 85, "Cơ bản Scrum", 1),
            ),
            tasks=(
                TaskSpec(0, 0, "Tìm hiểu 3 vai trò & 5 sự kiện trong khung Scrum Guide", "Tóm tắt mục tiêu của Sprint Planning, Daily Standup và Retrospective.", 25, -1, 20, 11, "TODO"),
                TaskSpec(0, 0, "Thực hành viết User Story & Tiêu chí nghiệm thu (AC)", "Chia nhỏ yêu cầu tính năng thành câu chuyện người dùng có thể kiểm thử.", 30, 1, 20, 0, "TODO"),
                TaskSpec(0, 0, "Ước lượng khối lượng công việc bằng Story Points", "Hiểu độ phức tạp tương đối thay vì đoán số giờ tuyệt đối.", 30, 3, 20, 0, "TODO"),
            ),
            sessions=(
                SessionSpec(-1, 20, 14, 53, 25, 11, "CANCELLED", "STANDARD", True, None, None, None, 0, None, None, None),
            ),
        ),
    )


def _hour_to_slot(hour: int) -> str:
    """Match AggregateSrlProfileUseCase._hour_to_slot exactly."""
    if 5 <= hour <= 11:
        return "MORNING"
    if 12 <= hour <= 17:
        return "AFTERNOON"
    if 18 <= hour <= 22:
        return "EVENING"
    return "NIGHT"


def _preferred_period_for_hour(hour: int) -> str:
    """Match account.domain.models.availability.PreferredPeriod."""
    if 5 <= hour <= 11:
        return "MORNING"
    if 12 <= hour <= 17:
        return "AFTERNOON"
    if 18 <= hour <= 22:
        return "EVENING"
    return "ANY"


def _compute_streak(study_dates: set[date], effective_today: date) -> tuple[int, int]:
    """Match ExecutionDashboardAdapter._compute_streak exactly."""
    streak_days = 0
    check_date = effective_today
    if check_date not in study_dates:
        check_date = effective_today - timedelta(days=1)

    while check_date in study_dates:
        streak_days += 1
        check_date -= timedelta(days=1)

    personal_best = streak_days
    if study_dates:
        sorted_dates = sorted(study_dates)
        curr = 0
        prev_d: date | None = None
        for d in sorted_dates:
            if prev_d is None or d == prev_d + timedelta(days=1):
                curr += 1
            else:
                curr = 1
            prev_d = d
            if curr > personal_best:
                personal_best = curr

    return streak_days, personal_best


def _format_minutes_hhmm(total_minutes: int) -> str:
    clamped = max(0, min(23 * 60 + 59, total_minutes))
    return f"{clamped // 60:02d}:{clamped % 60:02d}"


def _derive_peak_hours(sessions_utc: list[dict[str, Any]]) -> str:
    """Derive peak hours string (e.g. '19:45 - 21:15') directly from actual session timestamps."""
    if not sessions_utc:
        return "--:--"
    by_bucket: dict[str, list[tuple[int, int]]] = {}
    for sr in sessions_utc:
        s_local = sr["started_at"].astimezone(ICT)
        e_local = sr["ended_at"].astimezone(ICT)
        bucket = _hour_to_slot(s_local.hour)
        s_m = s_local.hour * 60 + s_local.minute
        e_m = e_local.hour * 60 + e_local.minute
        by_bucket.setdefault(bucket, []).append((s_m, max(s_m + 30, e_m)))
    top_bucket = sorted(
        by_bucket.items(),
        key=lambda item: (-len(item[1]), _PEAK_BUCKET_ORDER.index(item[0])),
    )[0][0]
    intervals = by_bucket[top_bucket]
    start_m = (min(s for s, _ in intervals) // 15) * 15
    end_m = ((max(e for _, e in intervals) + 14) // 15) * 15
    if end_m - start_m < 60:
        end_m = min(23 * 60 + 45, start_m + 60)
    return f"{_format_minutes_hhmm(start_m)} - {_format_minutes_hhmm(end_m)}"


def _build_availability_rows(
    spec: UserCohortSpec,
    *,
    avail_id: UUID,
    base_date_ict: date,
    created_at: datetime,
    task_rows: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Derive weekday-aligned `daily_quotas` (H-01) and `availability_slots` (H-04) for any anchor date."""
    slot_type = "FIXED" if spec.availability_mode == "MODE_B" else "ALLOWED"
    slots_by_dow: dict[int, list[tuple[time, time, str, float]]] = {d: [] for d in range(7)}

    for rel in spec.relative_slots:
        dow = (base_date_ict + timedelta(days=rel.rel_offset)).weekday()
        slots_by_dow[dow].append(
            (
                time(hour=rel.start_hour, minute=rel.start_minute),
                time(hour=rel.end_hour, minute=rel.end_minute),
                rel.energy,
                rel.quota_hours,
            )
        )

    # Guard against early-morning clamping on day_offset == 0 (e.g., U01 running before 08:22 ICT)
    for tr in task_rows:
        t_start_local = tr["scheduled_start"].astimezone(ICT)
        t_end_local = tr["scheduled_end"].astimezone(ICT)
        dow = tr["scheduled_date"].weekday()
        t_s_m = t_start_local.hour * 60 + t_start_local.minute
        t_e_m = t_end_local.hour * 60 + t_end_local.minute
        day_list = slots_by_dow[dow]
        fits = any(
            (s.hour * 60 + s.minute) <= t_s_m and t_e_m <= (e.hour * 60 + e.minute)
            for s, e, _, _ in day_list
        )
        if not fits and day_list:
            # Expand the closest slot on that weekday without overlapping sibling slots
            best_idx = min(
                range(len(day_list)),
                key=lambda i: abs((day_list[i][0].hour * 60 + day_list[i][0].minute) - t_s_m),
            )
            cur_s, cur_e, energy, q_h = day_list[best_idx]
            new_s_m = min(cur_s.hour * 60 + cur_s.minute, (t_s_m // 15) * 15)
            new_e_m = max(cur_e.hour * 60 + cur_e.minute, ((t_e_m + 14) // 15) * 15)
            day_list[best_idx] = (
                time(hour=new_s_m // 60, minute=new_s_m % 60),
                time(hour=min(23, new_e_m // 60), minute=new_e_m % 60 if new_e_m < 1440 else 59),
                energy,
                q_h,
            )

    daily_quotas: dict[str, Any] = {}
    slot_rows: list[dict[str, Any]] = []

    for dow in range(7):
        day_name = DAY_NAMES[dow]
        day_slots = sorted(slots_by_dow[dow], key=lambda item: (item[0], item[1]))
        if not day_slots:
            daily_quotas[day_name] = {
                "enabled": False,
                "quota_hours": 0.0,
                "min_session_minutes": spec.min_session_minutes,
                "preferred_period": "ANY",
                "allowed_window": {"start": "07:00", "end": "23:00"},
            }
            continue

        total_slot_minutes = sum(
            (e.hour * 60 + e.minute) - (s.hour * 60 + s.minute) for s, e, _, _ in day_slots
        )
        if spec.availability_mode == "MODE_B":
            quota_hours = round(total_slot_minutes / 60.0, 2)
        else:
            quota_hours = round(max(0.5, min(14.0, day_slots[0][3])), 2)

        win_start = min(s for s, _, _, _ in day_slots)
        win_end = max(e for _, e, _, _ in day_slots)
        preferred_period = _preferred_period_for_hour(day_slots[0][0].hour)

        daily_quotas[day_name] = {
            "enabled": True,
            "quota_hours": quota_hours,
            "min_session_minutes": spec.min_session_minutes,
            "preferred_period": preferred_period,
            "allowed_window": {
                "start": win_start.strftime("%H:%M"),
                "end": win_end.strftime("%H:%M"),
            },
        }

        for s_t, e_t, energy, _ in day_slots:
            slot_rows.append(
                {
                    "id": uuid4(),
                    "availability_id": avail_id,
                    "day_of_week": dow,
                    "start_time": s_t,
                    "end_time": e_t,
                    "end_day_offset": 0,
                    "slot_type": slot_type,
                    "energy_level": energy,
                    "is_active": True,
                    "created_at": created_at,
                    "updated_at": created_at,
                }
            )

    return daily_quotas, slot_rows


def _build_proposal_task_dict(
    tr: dict[str, Any],
    ms_row: dict[str, Any],
    *,
    task_order: int,
    scheduled_date: date | None = None,
    scheduled_start: datetime | None = None,
    scheduled_end: datetime | None = None,
) -> dict[str, Any]:
    """Serialize a task into exact backend `ScheduleProposal.proposal_data['tasks']` schema."""
    seq = int(ms_row["sequence_order"])
    outcomes = list(ms_row.get("learning_outcomes") or [])
    covered_outcome_ids = [f"M{seq}-O{i}" for i in range(1, len(outcomes) + 1)]
    eff_date = scheduled_date or tr["scheduled_date"]
    eff_start = scheduled_start or tr["scheduled_start"]
    eff_end = scheduled_end or tr["scheduled_end"]
    return {
        "task_id": str(tr["id"]),
        "milestone_id": str(tr["milestone_id"]),
        "title": tr["title"],
        "description": tr["description"],
        "estimated_minutes": int(tr["estimated_minutes"]),
        "task_kind": tr["task_kind"],
        "learning_objective": tr["description"] or f"Hoàn thành nhiệm vụ: {tr['title']}",
        "completion_criteria": ms_row.get("completion_criteria")
        or f"Hoàn thành đầy đủ nội dung '{tr['title']}'",
        "covered_outcome_ids": covered_outcome_ids,
        "concept_ids": [],
        "learning_resources": list(tr.get("learning_resources_json") or []),
        "task_order": task_order,
        "scheduled_date": eff_date.isoformat(),
        "scheduled_start": eff_start.isoformat(),
        "scheduled_end": eff_end.isoformat(),
    }


def _build_proposal_block_dict(
    *,
    task_id: UUID,
    block_date: date,
    scheduled_start: datetime,
    scheduled_end: datetime,
    scheduled_duration_minutes: int,
    block_type: str = "STUDY",
    sequence_in_task: int = 1,
) -> dict[str, Any]:
    """Serialize a block into exact backend `ScheduleProposal.proposal_data['schedule_blocks']` schema."""
    return {
        "task_id": str(task_id),
        "sequence_in_task": sequence_in_task,
        "block_type": block_type,
        "block_date": block_date.isoformat(),
        "scheduled_start": scheduled_start.isoformat(),
        "scheduled_end": scheduled_end.isoformat(),
        "scheduled_duration_minutes": int(scheduled_duration_minutes),
    }


def _append_ai_usage_log(
    bundle: BuiltUserBundle,
    *,
    user_id: UUID,
    action_type: str,
    created_at: datetime,
    seed_salt: int,
) -> None:
    """Append a realistic AI usage audit log matching a seeded AI artifact."""
    base_profiles: dict[str, tuple[int, int, int]] = {
        "ROADMAP_GENERATION": (1520, 1180, 17400),
        "SCHEDULE_PROPOSAL": (890, 680, 9200),
        "AI_REVIEW_WEEKLY": (920, 590, 7200),
        "OVERDUE_RECOVERY": (840, 540, 8600),
    }
    base_lat, base_comp, base_tot = base_profiles[action_type]
    lat_ms = base_lat + (seed_salt * 37) % 240
    comp_tok = base_comp + (seed_salt * 53) % 180
    tot_tok = base_tot + (seed_salt * 197) % 1600
    prompt_tok = max(100, tot_tok - comp_tok)
    bundle.ai_usage_rows.append(
        {
            "id": uuid4(),
            "user_id": user_id,
            "action_type": action_type,
            "model_name": "gemini-2.5-flash",
            "prompt_tokens": prompt_tok,
            "completion_tokens": comp_tok,
            "total_tokens": tot_tok,
            "latency_ms": lat_ms,
            "status": "SUCCESS",
            "estimated_cost_usd": Decimal(f"{tot_tok * 0.0000012:.6f}"),
            "created_at": created_at,
        }
    )


def _select_change_log_task(
    spec: UserCohortSpec,
    bundle: BuiltUserBundle,
    roadmap_id: UUID,
    trigger_type: str,
) -> dict[str, Any]:
    """Pick the specific task shifted by a pause/replan change log."""
    rm_tasks = [tr for tr in bundle.task_rows if tr["roadmap_id"] == roadmap_id]
    if spec.code == "U01":
        return next((tr for tr in rm_tasks if "Healthcheck" in tr["title"]), rm_tasks[-1])
    if spec.code == "U02":
        return next((tr for tr in rm_tasks if "Listening" in tr["title"]), rm_tasks[-2])
    if spec.code == "U03":
        return next((tr for tr in rm_tasks if "TK 243" in tr["title"]), rm_tasks[-2])
    if spec.code == "U05":
        return next((tr for tr in rm_tasks if "CSS Grid" in tr["title"]), rm_tasks[2])
    if spec.code == "U07":
        return next((tr for tr in rm_tasks if "Hook" in tr["title"]), rm_tasks[2])
    return rm_tasks[-1] if trigger_type == "DOMINO_SHIFT" else rm_tasks[0]


def build_user_bundle(
    spec: UserCohortSpec,
    *,
    base_date_ict: date,
    now_utc: datetime,
    password_hash: str,
) -> BuiltUserBundle:
    """Construct complete DB rows for one user with 100% consistent FKs, domain invariants & timestamps."""
    user_id = uuid4()
    user_salt = int(spec.code[1:])
    signup_dt = _clamp_past_dt(
        _ict_dt(base_date_ict, spec.signup_day_offset, spec.signup_hour, spec.signup_minute, spec.signup_second),
        now_utc,
        fallback_minutes_ago=180,
    )
    last_activity_dt = signup_dt

    # Premium payment & expiry (M-05: premium_expires_at == paid_at + 30d, FF-PM- prefix)
    payment_rows: list[dict[str, Any]] = []
    premium_exp: datetime | None = None
    if spec.tier == "PREMIUM":
        paid_dt = _clamp_past_dt(signup_dt + timedelta(hours=1, minutes=14), now_utc, fallback_minutes_ago=40)
        if paid_dt <= signup_dt + timedelta(minutes=5):
            paid_dt = signup_dt + timedelta(minutes=12)
        txn_created_dt = paid_dt - timedelta(minutes=3)
        premium_exp = paid_dt + timedelta(days=30)
        payment_rows.append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "transaction_ref": f"FF-PM-UAT{spec.code}{paid_dt.strftime('%Y%m%d')}",
                "gateway_provider": "PAYOS",
                "amount_vnd": 99000,
                "currency": "VND",
                "status": "PAID",
                "webhook_signature_verified": True,
                "paid_at": paid_dt,
                "payment_method": "VIETQR",
                "plan_code": "PREMIUM_MONTHLY",
                "expires_at": txn_created_dt + timedelta(minutes=15),
                "provider_order_id": f"FF{spec.code}{base_date_ict.strftime('%Y%m%d')}",
                "provider_txn_id": f"TXN{spec.code}9841",
                "created_at": txn_created_dt,
                "updated_at": paid_dt,
            }
        )

    avail_id = uuid4()
    avail_created = signup_dt + timedelta(minutes=2)

    bundle = BuiltUserBundle(
        spec=spec,
        user_row={
            "id": user_id,
            "email": spec.email.lower().strip(),
            "password_hash": password_hash,
            "full_name": spec.full_name,
            "timezone": "Asia/Ho_Chi_Minh",
            "role": "LEARNER",
            "tier": spec.tier,
            "is_locked": False,
            "premium_expires_at": premium_exp,
            "created_at": signup_dt,
            "updated_at": signup_dt,
        },
        availability_row={
            "id": avail_id,
            "user_id": user_id,
            "mode": spec.availability_mode,
            "calendar_integration_mode": spec.calendar_mode,
            "daily_quotas": {},
            "min_session_minutes": spec.min_session_minutes,
            "created_at": avail_created,
            "updated_at": avail_created,
        },
        payment_rows=payment_rows,
    )

    if spec.calendar_mode == "EXPORT_ICS":
        wc_created = signup_dt + timedelta(hours=2)
        if wc_created >= now_utc:
            wc_created = signup_dt + timedelta(minutes=15)
        wc_last_used = max(wc_created + timedelta(minutes=5), now_utc - timedelta(hours=4))
        if wc_last_used >= now_utc:
            wc_last_used = now_utc - timedelta(minutes=5)
        token_hash = hashlib.sha256(f"uat-webcal-seed-{spec.code}".encode()).hexdigest()
        bundle.webcal_rows.append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "token_hash": token_hash,
                "is_active": True,
                "last_used_at": wc_last_used,
                "created_at": wc_created,
                "updated_at": wc_last_used,
            }
        )

    # Roadmaps & Goals (H-02: strictly after signup_dt, never hardcoded :25)
    roadmap_ids: list[UUID] = []
    sched_ids: list[UUID | None] = []
    current_monday = base_date_ict - timedelta(days=base_date_ict.weekday())

    for r_idx, rm in enumerate(spec.roadmaps):
        goal_id = uuid4()
        rm_id = uuid4()
        roadmap_ids.append(rm_id)
        if r_idx == 0:
            rm_created = signup_dt + timedelta(minutes=8)
        else:
            candidate_rm = _ict_dt(base_date_ict, rm.start_day_offset, 19, 10, 11)
            rm_created = max(signup_dt + timedelta(minutes=18 + r_idx * 5), candidate_rm)
        rm_created = _clamp_past_dt(rm_created, now_utc, fallback_minutes_ago=120)
        if rm_created <= signup_dt:
            rm_created = signup_dt + timedelta(minutes=8 + r_idx * 5)

        bundle.goal_rows.append(
            {
                "id": goal_id,
                "user_id": user_id,
                "title": rm.goal_title,
                "raw_description": rm.goal_description,
                "target_date": base_date_ict + timedelta(days=rm.target_days_ahead),
                "status": "ACTIVE",
                "prior_knowledge_level": rm.prior_knowledge_level,
                "clarification_context": rm.clarification_context,
                "created_at": rm_created,
                "updated_at": rm_created,
            }
        )
        bundle.roadmap_rows.append(
            {
                "id": rm_id,
                "user_id": user_id,
                "goal_id": goal_id,
                "title": rm.roadmap_title,
                "description": rm.roadmap_description,
                "status": rm.status,
                "start_date": base_date_ict + timedelta(days=rm.start_day_offset),
                "target_date": base_date_ict + timedelta(days=rm.target_days_ahead),
                "weekly_reschedule_budget": 3,
                "weekly_reschedule_used": rm.weekly_reschedule_used,
                "budget_week_start": current_monday,
                "last_study_activity_at": rm_created,
                "reset_ritual_count": 0,
                "planning_metadata": {"preferred_session_mins": 25},
                "created_at": rm_created,
                "updated_at": rm_created,
            }
        )
        _append_ai_usage_log(
            bundle,
            user_id=user_id,
            action_type="ROADMAP_GENERATION",
            created_at=rm_created - timedelta(seconds=25),
            seed_salt=user_salt * 10 + r_idx * 3 + 1,
        )

        if rm.has_official_schedule:
            sched_id = uuid4()
            sched_ids.append(sched_id)
            rm_tasks = [t for t in spec.tasks if t.roadmap_idx == r_idx]
            activated_at = rm_created + timedelta(seconds=rm.apply_delay_seconds)
            bundle.official_schedule_rows.append(
                {
                    "id": sched_id,
                    "roadmap_id": rm_id,
                    "total_sessions": len(rm_tasks),
                    "total_planned_minutes": sum(t.estimated_minutes for t in rm_tasks),
                    "activated_at": activated_at,
                    "buffer_minutes_per_week": 60,
                    "recovery_window_days": 7,
                    "daily_workload_cap_minutes": 180,
                    "stability_weight": Decimal("0.800"),
                    "created_at": activated_at,
                    "updated_at": activated_at,
                }
            )
        else:
            sched_ids.append(None)

    # Milestones (L-02: estimated_effort_minutes == exact sum of child tasks' estimated_minutes)
    milestone_ids: list[UUID] = []
    milestone_by_id: dict[UUID, dict[str, Any]] = {}
    for m_idx, ms in enumerate(spec.milestones):
        ms_id = uuid4()
        milestone_ids.append(ms_id)
        rm_created = bundle.roadmap_rows[ms.roadmap_idx]["created_at"]
        ms_created = rm_created + timedelta(minutes=1)
        child_effort = sum(t.estimated_minutes for t in spec.tasks if t.milestone_idx == m_idx)
        ms_row = {
            "id": ms_id,
            "roadmap_id": roadmap_ids[ms.roadmap_idx],
            "sequence_order": ms.sequence_order,
            "title": ms.title,
            "description": ms.description,
            "status": ms.status,
            "proof_status": ms.proof_status,
            "learning_outcomes": list(ms.learning_outcomes),
            "completion_criteria": ms.completion_criteria,
            "estimated_effort_minutes": child_effort,
            "required_concepts": [],
            "unverified_concepts": [],
            "prerequisite_milestone_ids": [],
            "phase_name": ms.phase_name,
            "phase_order": ms.phase_order,
            "created_at": ms_created,
            "updated_at": ms_created,
        }
        bundle.milestone_rows.append(ms_row)
        milestone_by_id[ms_id] = ms_row

    # Tasks & Schedule Blocks
    sched_activated_by_rm: dict[UUID, datetime] = {
        os_r["roadmap_id"]: os_r["activated_at"] for os_r in bundle.official_schedule_rows
    }
    for t in spec.tasks:
        task_id = uuid4()
        rm_id = roadmap_ids[t.roadmap_idx]
        task_sched_id = sched_ids[t.roadmap_idx]
        task_created = sched_activated_by_rm.get(
            rm_id,
            bundle.roadmap_rows[t.roadmap_idx]["created_at"]
            + timedelta(seconds=spec.roadmaps[t.roadmap_idx].apply_delay_seconds),
        )
        start_dt = _ict_dt(base_date_ict, t.day_offset, t.hour, t.minute, 0)
        if t.day_offset <= 0 and t.status == "COMPLETED":
            start_dt = _clamp_past_dt(start_dt, now_utc, fallback_minutes_ago=t.estimated_minutes + 15)
        end_dt = start_dt + timedelta(minutes=t.estimated_minutes)
        completed_at = end_dt if t.status == "COMPLETED" else None
        task_date = start_dt.astimezone(ICT).date()

        bundle.task_rows.append(
            {
                "id": task_id,
                "roadmap_id": rm_id,
                "milestone_id": milestone_ids[t.milestone_idx],
                "official_schedule_id": task_sched_id,
                "title": t.title,
                "description": t.description,
                "estimated_minutes": t.estimated_minutes,
                "scheduled_date": task_date,
                "scheduled_start": start_dt,
                "scheduled_end": end_dt,
                "status": t.status,
                "completed_at": completed_at,
                "reschedule_count": 0 if t.status == "COMPLETED" else t.reschedule_count,
                "learning_resources_json": list(t.resources),
                "task_kind": t.task_kind,
                "created_at": task_created,
                "updated_at": completed_at or task_created,
            }
        )

        if task_sched_id is not None:
            if t.status == "COMPLETED":
                b_status = "COMPLETED"
            elif task_date < base_date_ict:
                b_status = "MISSED"
            else:
                b_status = "PLANNED"
            bundle.block_rows.append(
                {
                    "id": uuid4(),
                    "roadmap_id": rm_id,
                    "official_schedule_id": task_sched_id,
                    "task_id": task_id,
                    "sequence_in_task": 1,
                    "block_type": "REVISION" if t.task_kind == "REVISION" else "STUDY",
                    "block_date": task_date,
                    "start_time": start_dt,
                    "end_time": end_dt,
                    "scheduled_duration_minutes": t.estimated_minutes,
                    "is_protected": False,
                    "status": b_status,
                    "sync_status": "SYNCED",
                    "created_at": task_created,
                    "updated_at": completed_at or task_created,
                }
            )

    # Finalize weekday-aligned availability & slots (H-01 & H-04) now that final task times exist
    daily_quotas, slot_rows = _build_availability_rows(
        spec,
        avail_id=avail_id,
        base_date_ict=base_date_ict,
        created_at=avail_created,
        task_rows=bundle.task_rows,
    )
    bundle.availability_row["daily_quotas"] = daily_quotas
    bundle.slot_rows = slot_rows

    # Study Sessions, Session Tasks, and Study Notes (M-03 & L-01)
    completed_sessions_count = 0
    block_by_task_id: dict[UUID, dict[str, Any]] = {br["task_id"]: br for br in bundle.block_rows}

    for s in spec.sessions:
        target_task = bundle.task_rows[s.task_index]
        started_at = _clamp_past_dt(
            _ict_dt(base_date_ict, s.day_offset, s.start_hour, s.start_minute, s.start_second),
            now_utc,
            fallback_minutes_ago=s.actual_minutes + 10,
        )
        ended_at = started_at + timedelta(minutes=s.actual_minutes)
        if ended_at > now_utc:
            ended_at = now_utc - timedelta(minutes=2, seconds=9)
            started_at = ended_at - timedelta(minutes=s.actual_minutes)

        if ended_at > last_activity_dt:
            last_activity_dt = ended_at
        if s.status in ("COMPLETED", "PARTIAL_COMPLETED"):
            completed_sessions_count += 1

        sess_id = uuid4()
        bundle.session_rows.append(
            {
                "id": sess_id,
                "user_id": user_id,
                "roadmap_id": target_task["roadmap_id"],
                "started_at": started_at,
                "ended_at": ended_at,
                "planned_minutes": s.planned_minutes,
                "actual_minutes": s.actual_minutes,
                "status": s.status,
                "last_heartbeat_at": ended_at,
                "session_mode": s.session_mode,
                "pending_takeaway": s.pending_takeaway,
                "checkin_time_sufficiency": s.time_sufficiency,
                "checkin_perceived_difficulty": s.difficulty,
                "checkin_focus_level": s.focus_level,
                "created_at": started_at,
                "updated_at": ended_at,
            }
        )

        # M-03: status_after_session strictly consistent with session & task status
        if s.status == "CANCELLED":
            status_after = "TODO"
        elif s.status == "PARTIAL_COMPLETED":
            status_after = "IN_PROGRESS" if target_task["status"] == "COMPLETED" else "TODO"
        else:
            status_after = "COMPLETED" if target_task["status"] == "COMPLETED" else "IN_PROGRESS"

        if s.status == "COMPLETED" and target_task["status"] == "COMPLETED":
            target_task["completed_at"] = ended_at
            target_task["updated_at"] = ended_at
            if target_task["id"] in block_by_task_id:
                block_by_task_id[target_task["id"]]["updated_at"] = ended_at

        bundle.session_task_rows.append(
            {
                "id": uuid4(),
                "session_id": sess_id,
                "task_id": target_task["id"],
                "allocated_minutes": s.planned_minutes,
                "actual_minutes": s.actual_minutes,
                "status_after_session": status_after,
                "created_at": started_at,
                "updated_at": ended_at,
            }
        )

        if s.scratchpad:
            sp_dt = min(ended_at, started_at + timedelta(minutes=8))
            bundle.study_note_rows.append(
                {
                    "id": uuid4(),
                    "user_id": user_id,
                    "session_id": sess_id,
                    "task_id": target_task["id"],
                    "note_type": "SCRATCHPAD",
                    "content": s.scratchpad,
                    "self_confidence": None,
                    "alignment_flag": "UNCHECKED",
                    "verification_status": "PENDING_PROVE",
                    "created_at": sp_dt,
                    "updated_at": sp_dt,
                }
            )
        if s.takeaway:
            # L-01: Only VERIFIED when parent milestone is PROVEN; otherwise PENDING_PROVE
            parent_ms = milestone_by_id[target_task["milestone_id"]]
            is_proven = parent_ms["proof_status"] == "PROVEN"
            bundle.study_note_rows.append(
                {
                    "id": uuid4(),
                    "user_id": user_id,
                    "session_id": sess_id,
                    "task_id": target_task["id"],
                    "note_type": "TAKEAWAY",
                    "content": s.takeaway,
                    "self_confidence": s.self_confidence,
                    "alignment_flag": "ALIGNED" if is_proven else "UNCHECKED",
                    "verification_status": "VERIFIED" if is_proven else "PENDING_PROVE",
                    "created_at": ended_at,
                    "updated_at": ended_at,
                }
            )

    # Sync last_study_activity_at on roadmaps
    for rm_row in bundle.roadmap_rows:
        rm_sessions = [sr for sr in bundle.session_rows if sr["roadmap_id"] == rm_row["id"]]
        if rm_sessions:
            latest_rm_end = max(sr["ended_at"] for sr in rm_sessions)
            rm_row["last_study_activity_at"] = latest_rm_end
            rm_row["updated_at"] = latest_rm_end

    # Schedule Proposals (H-03: exact backend schema keys for APPLIED & DRAFT proposals)
    weekly_avail_minutes = int(
        round(
            sum(
                float(cfg["quota_hours"]) * 60
                for cfg in daily_quotas.values()
                if cfg.get("enabled")
            )
        )
    )
    for r_idx, rm in enumerate(spec.roadmaps):
        rm_id = roadmap_ids[r_idx]
        rm_created = bundle.roadmap_rows[r_idx]["created_at"]
        rm_tasks = [tr for tr in bundle.task_rows if tr["roadmap_id"] == rm_id]
        rm_tasks_payload = [
            _build_proposal_task_dict(tr, milestone_by_id[tr["milestone_id"]], task_order=idx)
            for idx, tr in enumerate(rm_tasks)
        ]
        rm_blocks_payload = [
            _build_proposal_block_dict(
                task_id=br["task_id"],
                block_date=br["block_date"],
                scheduled_start=br["start_time"],
                scheduled_end=br["end_time"],
                scheduled_duration_minutes=br["scheduled_duration_minutes"],
                block_type=br["block_type"],
                sequence_in_task=br["sequence_in_task"],
            )
            for br in bundle.block_rows
            if br["roadmap_id"] == rm_id
        ]
        required_mins = sum(int(tr["estimated_minutes"]) for tr in rm_tasks)
        avail_horizon_mins = max(required_mins, weekly_avail_minutes * 4)
        proposal_payload = {
            "source": "INITIAL_SCHEDULE",
            "tasks": rm_tasks_payload,
            "schedule_blocks": rm_blocks_payload,
            "dependencies": [],
            "validation_violations": [],
            "soft_overflow_warnings": [],
            "advisory_warnings": [],
            "unscheduled_tasks": [],
            "is_valid": True,
            "is_partial_schedule": False,
            "scheduled_tasks_count": len(rm_tasks_payload),
            "unscheduled_tasks_count": 0,
            "availability_mode": spec.availability_mode,
            "judge_status": "PASSED",
            "feasibility_verdict": "VERIFIED_FEASIBLE",
            "schedule_completeness_status": "FULL",
            "feasibility": {
                "status": "FEASIBLE",
                "required_minutes": required_mins,
                "available_minutes": avail_horizon_mins,
                "scheduled_minutes": required_mins,
                "schedulable_ratio": 1.0,
                "unscheduled_minutes": 0,
                "reason_codes": [],
                "recommended_actions": ["APPLY"],
            },
        }
        if rm.has_official_schedule:
            prop_created = rm_created + timedelta(seconds=rm.proposal_delay_seconds)
            prop_applied = rm_created + timedelta(seconds=rm.apply_delay_seconds)
            bundle.proposal_rows.append(
                {
                    "id": uuid4(),
                    "roadmap_id": rm_id,
                    "user_id": user_id,
                    "proposal_data": proposal_payload,
                    "original_proposal_data": dict(proposal_payload),
                    "proposal_type": "INITIAL_SCHEDULE",
                    "user_edit_count": 0,
                    "pedagogical_warnings": [],
                    "status": "APPLIED",
                    "applied_at": prop_applied,
                    "created_at": prop_created,
                    "updated_at": prop_applied,
                }
            )
            _append_ai_usage_log(
                bundle,
                user_id=user_id,
                action_type="SCHEDULE_PROPOSAL",
                created_at=prop_created - timedelta(seconds=15),
                seed_salt=user_salt * 10 + r_idx * 3 + 2,
            )

        if rm.has_draft_proposal:
            draft_created = _clamp_past_dt(
                max(last_activity_dt + timedelta(minutes=15), now_utc - timedelta(hours=3, minutes=14)),
                now_utc,
                fallback_minutes_ago=25,
            )
            if draft_created <= signup_dt:
                draft_created = signup_dt + timedelta(minutes=25)

            if rm.draft_proposal_type == "REVISION_INSERT":
                # H-03 (U04): Genuine incremental 20-minute REVISION task/block on future day_offset=+2
                rev_task_id = uuid4()
                rev_date = base_date_ict + timedelta(days=2)
                rev_start = _ict_dt(base_date_ict, 2, 19, 30, 0)
                rev_end = rev_start + timedelta(minutes=20)
                first_ms_id = milestone_ids[0]
                draft_payload: dict[str, Any] = {
                    "apply_mode": "INCREMENTAL",
                    "source_ref": f"concept:jlpt_n3_time_grammar:{rev_date.isoformat()}",
                    "source": {
                        "kind": "SPACED_REVIEW",
                        "concept_key": "jlpt_n3_time_grammar",
                        "mastery_level": "DEVELOPING",
                    },
                    "tasks": [
                        {
                            "task_id": str(rev_task_id),
                            "milestone_id": str(first_ms_id),
                            "title": "Ôn tập ngắt quãng: Cụm ngữ pháp Thời gian & Điều kiện (N3)",
                            "description": (
                                "- Tự nhớ lại (không xem tài liệu) sự khác biệt giữa 〜うちに, "
                                "〜最中に và 〜わけにはいかない, đặt 3 câu ví dụ mới.\n"
                                "Kết thúc buổi ôn bằng một ghi chú ngắn tóm tắt điều bạn đã hiểu lại."
                            ),
                            "estimated_minutes": 20,
                            "task_kind": "REVISION",
                            "scheduled_date": rev_date.isoformat(),
                            "scheduled_start": rev_start.isoformat(),
                            "scheduled_end": rev_end.isoformat(),
                        }
                    ],
                    "schedule_blocks": [
                        _build_proposal_block_dict(
                            task_id=rev_task_id,
                            block_date=rev_date,
                            scheduled_start=rev_start,
                            scheduled_end=rev_end,
                            scheduled_duration_minutes=20,
                            block_type="REVISION",
                            sequence_in_task=1,
                        )
                    ],
                    "dependencies": [],
                }
                draft_log_action = "SCHEDULE_PROPOSAL"
            else:
                # H-03 (U10): Genuine AI_RECOVERY recovering overdue task(s) onto valid future slot (+2)
                rec_tasks_payload: list[dict[str, Any]] = []
                rec_blocks_payload: list[dict[str, Any]] = []
                incomplete_rm_tasks = [
                    tr for tr in rm_tasks if tr["status"] in ("TODO", "IN_PROGRESS")
                ]
                for idx, tr in enumerate(incomplete_rm_tasks):
                    if tr["scheduled_date"] < base_date_ict:
                        new_date = base_date_ict + timedelta(days=2)
                        new_start = _ict_dt(base_date_ict, 2, 20, 0, 0)
                        new_end = new_start + timedelta(minutes=int(tr["estimated_minutes"]))
                    else:
                        new_date = tr["scheduled_date"]
                        new_start = tr["scheduled_start"]
                        new_end = tr["scheduled_end"]
                    rec_tasks_payload.append(
                        _build_proposal_task_dict(
                            tr,
                            milestone_by_id[tr["milestone_id"]],
                            task_order=idx,
                            scheduled_date=new_date,
                            scheduled_start=new_start,
                            scheduled_end=new_end,
                        )
                    )
                    rec_blocks_payload.append(
                        _build_proposal_block_dict(
                            task_id=tr["id"],
                            block_date=new_date,
                            scheduled_start=new_start,
                            scheduled_end=new_end,
                            scheduled_duration_minutes=int(tr["estimated_minutes"]),
                            block_type="STUDY",
                            sequence_in_task=1,
                        )
                    )
                rec_required = sum(int(t["estimated_minutes"]) for t in rec_tasks_payload)
                draft_payload = {
                    "source": "AI_RECOVERY",
                    "tasks": rec_tasks_payload,
                    "schedule_blocks": rec_blocks_payload,
                    "dependencies": [],
                    "validation_violations": [],
                    "soft_overflow_warnings": [],
                    "advisory_warnings": [],
                    "unscheduled_tasks": [],
                    "is_valid": True,
                    "is_partial_schedule": False,
                    "scheduled_tasks_count": len(rec_tasks_payload),
                    "unscheduled_tasks_count": 0,
                    "availability_mode": spec.availability_mode,
                    "judge_status": "PASSED",
                    "feasibility_verdict": "VERIFIED_FEASIBLE",
                    "schedule_completeness_status": "FULL",
                    "feasibility": {
                        "status": "FEASIBLE",
                        "required_minutes": rec_required,
                        "available_minutes": max(rec_required, weekly_avail_minutes * 4),
                        "scheduled_minutes": rec_required,
                        "schedulable_ratio": 1.0,
                        "unscheduled_minutes": 0,
                        "reason_codes": [],
                        "recommended_actions": ["APPLY"],
                    },
                }
                draft_log_action = "OVERDUE_RECOVERY"

            bundle.proposal_rows.append(
                {
                    "id": uuid4(),
                    "roadmap_id": rm_id,
                    "user_id": user_id,
                    "proposal_data": draft_payload,
                    "original_proposal_data": dict(draft_payload),
                    "proposal_type": rm.draft_proposal_type,
                    "user_edit_count": 0,
                    "pedagogical_warnings": [],
                    "status": "DRAFT",
                    "applied_at": None,
                    "created_at": draft_created,
                    "updated_at": draft_created,
                }
            )
            _append_ai_usage_log(
                bundle,
                user_id=user_id,
                action_type=draft_log_action,
                created_at=draft_created - timedelta(seconds=10),
                seed_salt=user_salt * 10 + 7,
            )

    # Pause records & Schedule change logs (L-03: realistic timestamps after signup & before shifted task)
    pause_created_by_rm: dict[UUID, datetime] = {}
    if spec.pause_spec is not None:
        p_start_off, p_end_off, p_status, p_reason = spec.pause_spec
        p_rm_idx = _roadmap_paused_idx(spec)
        p_rm_id = roadmap_ids[p_rm_idx]
        p_start_date = base_date_ict + timedelta(days=p_start_off)
        p_end_date = base_date_ict + timedelta(days=p_end_off)
        shifted_days = (p_end_date - p_start_date).days + 1
        if spec.code == "U03":
            p_created = _ict_dt(base_date_ict, p_start_off, 8, 41, 22)
        elif spec.code == "U05":
            p_created = _ict_dt(base_date_ict, p_start_off, 21, 5, 18)
        elif spec.code == "U07":
            p_created = _ict_dt(base_date_ict, p_start_off, 18, 12, 35)
        else:
            p_created = _ict_dt(base_date_ict, p_start_off, 18, 41, 22)
        p_created = _clamp_past_dt(p_created, now_utc, fallback_minutes_ago=50)
        if p_created <= signup_dt:
            p_created = signup_dt + timedelta(minutes=30)
        pause_created_by_rm[p_rm_id] = p_created
        bundle.pause_rows.append(
            {
                "id": uuid4(),
                "roadmap_id": p_rm_id,
                "pause_start_date": p_start_date,
                "pause_end_date": p_end_date,
                "shifted_days": shifted_days,
                "reason": p_reason,
                "status": p_status,
                "created_at": p_created,
                "updated_at": p_created,
            }
        )

    for cl_rm_idx, trig, reason, cnt, mins, cat, counts_b in spec.change_logs:
        cl_rm_id = roadmap_ids[cl_rm_idx]
        shifted_task = _select_change_log_task(spec, bundle, cl_rm_id, trig)
        if cl_rm_id in pause_created_by_rm and trig == "DOMINO_SHIFT":
            cl_created = pause_created_by_rm[cl_rm_id] + timedelta(seconds=12)
        else:
            cl_created = shifted_task["scheduled_start"] - timedelta(hours=2, minutes=55)
            cl_created = _clamp_past_dt(cl_created, now_utc, fallback_minutes_ago=45)
        if cl_created <= signup_dt:
            cl_created = signup_dt + timedelta(minutes=35)
        if cl_created >= shifted_task["scheduled_start"]:
            cl_created = shifted_task["scheduled_start"] - timedelta(minutes=20)
        bundle.change_log_rows.append(
            {
                "id": uuid4(),
                "roadmap_id": cl_rm_id,
                "schedule_id": sched_ids[cl_rm_idx],
                "task_id": shifted_task["id"],
                "trigger_type": trig,
                "reason": reason,
                "affected_tasks_count": cnt,
                "total_shifted_minutes": mins,
                "diff_payload": {"source": "uat_observation", "category": cat},
                "disruption_category": cat,
                "counts_toward_budget": counts_b,
                "created_at": cl_created,
            }
        )
        if trig == "AI_REPLAN":
            _append_ai_usage_log(
                bundle,
                user_id=user_id,
                action_type="OVERDUE_RECOVERY",
                created_at=cl_created - timedelta(seconds=10),
                seed_salt=user_salt * 10 + 8,
            )

    # Weekly AI Review (M-01 & L-05: scoped strictly to roadmap_id & [period_start, period_end] before generated_at)
    if spec.has_weekly_review:
        review_rm_id = roadmap_ids[0]
        w_start = base_date_ict - timedelta(days=7)
        w_end = base_date_ict - timedelta(days=1)
        period_start_utc = datetime.combine(w_start, time.min, tzinfo=ICT).astimezone(UTC)
        period_end_utc = datetime.combine(w_end + timedelta(days=1), time.min, tzinfo=ICT).astimezone(UTC)
        review_gen_at = _clamp_past_dt(_ict_dt(base_date_ict, -1, 22, 18, 42), now_utc, fallback_minutes_ago=20)

        period_sessions = [
            sr
            for sr in bundle.session_rows
            if sr["roadmap_id"] == review_rm_id
            and sr["status"] in ("COMPLETED", "PARTIAL_COMPLETED")
            and period_start_utc <= sr["started_at"] < period_end_utc
            and sr["ended_at"] <= review_gen_at
        ]
        period_tasks = [
            tr
            for tr in bundle.task_rows
            if tr["roadmap_id"] == review_rm_id
            and tr["status"] != "CANCELLED"
            and w_start <= tr["scheduled_date"] <= w_end
        ]
        period_mins = sum(int(sr["actual_minutes"]) for sr in period_sessions)
        period_planned_mins = sum(int(tr["estimated_minutes"]) for tr in period_tasks)
        period_comp_tasks = sum(1 for tr in period_tasks if tr["status"] == "COMPLETED")
        period_overdue_tasks = sum(1 for tr in period_tasks if tr["status"] in ("TODO", "IN_PROGRESS"))
        period_adherence = (
            round((period_comp_tasks / len(period_tasks)) * 100.0, 1) if period_tasks else 0.0
        )
        focus_vals = [
            int(sr["checkin_focus_level"])
            for sr in period_sessions
            if sr["checkin_focus_level"] is not None
        ]
        avg_focus = sum(focus_vals) / len(focus_vals) if focus_vals else 4.0
        peak_hours = _derive_peak_hours(period_sessions)
        efficiency_growth_pct = round(
            min(25.0, max(2.0, (period_adherence / 100.0) * avg_focus * 3.0)),
            1,
        )
        period_active_days = len({sr["started_at"].astimezone(ICT).date() for sr in period_sessions})
        strengths_text = (
            f"Hoàn thành {len(period_sessions)} phiên học ({period_mins} phút tập trung thực tế "
            f"trong {period_active_days} ngày, tỷ lệ bám sát {period_adherence:.1f}%, "
            f"độ tập trung trung bình {avg_focus:.1f}/5); {spec.review_strengths_note}."
        )
        bundle.ai_review_rows.append(
            {
                "id": uuid4(),
                "roadmap_id": review_rm_id,
                "user_id": user_id,
                "milestone_id": None,
                "review_cycle": "WEEKLY",
                "period_start": w_start,
                "period_end": w_end,
                "quantitative_summary": {
                    "source": "deterministic_features",
                    "period_days": 7,
                    "completed_minutes": period_mins,
                    "planned_minutes": period_planned_mins,
                    "completed_sessions_count": len(period_sessions),
                    "completed_tasks_count": period_comp_tasks,
                    "planned_tasks_count": len(period_tasks),
                    "overdue_tasks_count": period_overdue_tasks,
                    "adherence_rate_pct": period_adherence,
                    "peak_hours": peak_hours,
                    "efficiency_growth_pct": efficiency_growth_pct,
                },
                "strengths_feedback": strengths_text,
                "bottlenecks_feedback": spec.review_bottlenecks,
                "action_recommendations": spec.review_actions,
                "model_used": "gemini-2.5-flash",
                "user_reflection_payload": {},
                "action_items": [{"id": "a1", "title": spec.review_actions}],
                "action_followup": [],
                "generated_at": review_gen_at,
                "created_at": review_gen_at,
                "updated_at": review_gen_at,
            }
        )
        _append_ai_usage_log(
            bundle,
            user_id=user_id,
            action_type="AI_REVIEW_WEEKLY",
            created_at=review_gen_at - timedelta(seconds=12),
            seed_salt=user_salt * 10 + 9,
        )

    # Learner Profile (M-02: exact AggregateSrlProfileUseCase calculation)
    valid_sessions = [
        sr for sr in bundle.session_rows if sr["status"] in ("COMPLETED", "PARTIAL_COMPLETED")
    ]
    total_valid = len(valid_sessions)
    is_cold_start = total_valid < 3

    current_sunday = current_monday + timedelta(days=6)
    non_paused_rm_ids = {
        r["id"] for r in bundle.roadmap_rows if r["status"] not in ("PAUSED", "ARCHIVED")
    }
    week_tasks = [
        t
        for t in bundle.task_rows
        if t["roadmap_id"] in non_paused_rm_ids
        and t["status"] != "CANCELLED"
        and t["scheduled_date"] is not None
        and current_monday <= t["scheduled_date"] <= current_sunday
    ]
    week_completed = sum(1 for t in week_tasks if t["status"] == "COMPLETED")
    raw_week_rate = round((week_completed / len(week_tasks)) * 100.0, 1) if week_tasks else 0.0
    weekly_completion_rate = Decimal(f"{max(0.0, min(100.0, raw_week_rate)):.2f}")

    if is_cold_start:
        opt_focus_mins = 25
        est_bias = Decimal("1.00")
        peak_slots_list: list[str] = []
    else:
        durations = [int(sr["actual_minutes"]) for sr in valid_sessions if int(sr["actual_minutes"]) > 0]
        opt_focus_mins = max(15, min(120, int(round(float(median(durations)))))) if durations else 25
        ratios = [
            float(sr["actual_minutes"]) / float(sr["planned_minutes"])
            for sr in valid_sessions
            if int(sr["actual_minutes"]) > 0 and int(sr["planned_minutes"]) > 0
        ]
        if len(ratios) >= 3:
            mean_ratio = sum(ratios) / len(ratios)
            est_bias = Decimal(f"{max(0.50, min(2.00, mean_ratio)):.2f}")
        else:
            est_bias = Decimal("1.00")
        slot_counts: dict[str, int] = {}
        for sr in valid_sessions:
            slot_key = _hour_to_slot(sr["started_at"].astimezone(ICT).hour)
            slot_counts[slot_key] = slot_counts.get(slot_key, 0) + 1
        ranked_slots = sorted(
            slot_counts.items(),
            key=lambda item: (-item[1], _PEAK_BUCKET_ORDER.index(item[0])),
        )
        peak_slots_list = [slot_k for slot_k, _ in ranked_slots[:2]]

    for rm_row in bundle.roadmap_rows:
        rm_row["planning_metadata"] = {"preferred_session_mins": opt_focus_mins}

    lp_created = signup_dt + timedelta(seconds=10)
    lp_updated = max(lp_created, last_activity_dt)
    bundle.learner_profile_row = {
        "id": uuid4(),
        "user_id": user_id,
        "optimal_focus_duration_mins": opt_focus_mins,
        "peak_productivity_slots": peak_slots_list,
        "estimation_bias_factor": est_bias,
        "weekly_completion_rate": weekly_completion_rate,
        "total_completed_sessions": total_valid,
        "is_cold_start": is_cold_start,
        "last_aggregated_at": lp_updated,
        "created_at": lp_created,
        "updated_at": lp_updated,
    }

    # AI Quotas strictly aggregated from ai_usage_rows (M-04)
    bundle.ai_usage_rows.sort(key=lambda r: r["created_at"])
    total_tokens = sum(int(ul["total_tokens"]) for ul in bundle.ai_usage_rows)
    quota_created = signup_dt + timedelta(seconds=5)
    quota_updated = max(
        [quota_created, *(ul["created_at"] for ul in bundle.ai_usage_rows)]
    )
    bundle.ai_quota_row = {
        "id": uuid4(),
        "user_id": user_id,
        "monthly_limit": 300 if spec.tier == "PREMIUM" else 30,
        "used_calls": len(bundle.ai_usage_rows),
        "reserved_calls": 0,
        "tokens_consumed": total_tokens,
        "cycle_start": quota_created,
        "cycle_end": quota_created + timedelta(days=30),
        "created_at": quota_created,
        "updated_at": quota_updated,
    }

    # Memory, Concept Masteries & Notifications
    for mem_key, mem_val, mem_cat in spec.memory_items:
        bundle.memory_rows.append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "memory_key": mem_key,
                "value": mem_val,
                "category": mem_cat,
                "epistemic_level": "OBSERVED",
                "confidence": 0.85,
                "sample_size": max(1, completed_sessions_count),
                "evidence": [{"source": "STUDY_SESSION"}],
                "status": "CONFIRMED",
                "created_at": lp_updated,
                "updated_at": lp_updated,
            }
        )

    for c_key, score_str, ev_cnt, ev_type in spec.concept_masteries:
        bundle.mastery_rows.append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "concept_key": c_key,
                "mastery_score": Decimal(score_str),
                "evidence_count": ev_cnt,
                "last_evidence_type": ev_type,
                "mastery_level": "PROFICIENT" if Decimal(score_str) >= Decimal("0.75") else "DEVELOPING",
                "created_at": lp_updated,
                "updated_at": lp_updated,
            }
        )

    for n_type, n_title, n_content, n_url, is_read in spec.notifications:
        if n_type == "WEEKLY_REVIEW_READY" and bundle.ai_review_rows:
            rv = bundle.ai_review_rows[0]
            qs = rv["quantitative_summary"]
            resolved_content = (
                f"AI đã tổng hợp 7 ngày học vừa qua ({qs['completed_sessions_count']} phiên, "
                f"{qs['completed_minutes']} phút tập trung, bám sát {qs['adherence_rate_pct']:.1f}%)."
            )
            notif_dt = rv["generated_at"] + timedelta(seconds=5)
        else:
            resolved_content = n_content
            notif_dt = lp_updated
        bundle.notification_rows.append(
            {
                "id": uuid4(),
                "user_id": user_id,
                "notification_type": n_type,
                "title": n_title,
                "content": resolved_content,
                "resource_url": n_url,
                "is_read": is_read,
                "read_at": (notif_dt + timedelta(minutes=12) if is_read else None),
                "created_at": notif_dt,
                "updated_at": notif_dt + timedelta(minutes=12) if is_read else notif_dt,
            }
        )

    return bundle


def validate_cohort_integrity(
    specs: tuple[UserCohortSpec, ...],
    bundles: list[BuiltUserBundle] | None = None,
    *,
    base_date_ict: date | None = None,
) -> None:
    """Assert zero protected profile overlap and 100% ORM / domain / use-case compliance offline."""
    assert len(specs) == 10, f"Expected 10 users, got {len(specs)}"
    seen_emails: set[str] = set()
    for spec in specs:
        low_email = spec.email.lower().strip()
        assert low_email not in seen_emails, f"Duplicate email: {low_email}"
        seen_emails.add(low_email)
        for prot in PROTECTED_IDENTIFIERS:
            assert prot not in low_email, f"Protected identifier {prot!r} detected in target {low_email!r}"
            assert prot not in spec.full_name.lower(), f"Protected identifier {prot!r} in full_name"

        assert spec.tier in ("FREE", "PREMIUM")
        assert spec.availability_mode in ("MODE_A", "MODE_B")
        assert 15 <= spec.min_session_minutes <= 120
        for rel in spec.relative_slots:
            assert 0 <= rel.rel_offset <= 6
            assert (rel.end_hour, rel.end_minute) > (rel.start_hour, rel.start_minute)
            assert rel.energy in ("LOW", "MEDIUM", "HIGH")

        for rm in spec.roadmaps:
            assert 0 < rm.proposal_delay_seconds < rm.apply_delay_seconds, (
                f"{spec.code}: invalid proposal/apply delays ({rm.proposal_delay_seconds}, {rm.apply_delay_seconds})"
            )

        for t in spec.tasks:
            assert 15 <= t.estimated_minutes <= 240, f"Task duration out of bounds on {spec.code}"
            assert t.estimated_minutes % 5 == 0, f"Task estimated_minutes not multiple of 5 on {spec.code}"
            assert t.status in ("TODO", "IN_PROGRESS", "COMPLETED", "CANCELLED")
            assert t.task_kind in ("LEARNING", "REVISION")

        for s in spec.sessions:
            assert s.planned_minutes > 0
            assert s.actual_minutes >= 0
            assert s.status in ("COMPLETED", "PARTIAL_COMPLETED", "CANCELLED")
            assert s.session_mode in ("STANDARD", "MVS")
            if s.difficulty is not None:
                assert 1 <= s.difficulty <= 5
            if s.focus_level is not None:
                assert 1 <= s.focus_level <= 5
            if s.self_confidence is not None:
                assert 1 <= s.self_confidence <= 5

    if bundles is None:
        return
    assert base_date_ict is not None, "base_date_ict required when validating built bundles"

    # Import backend Availability domain models to verify MODE_A/MODE_B invariants directly
    from src.account.domain.models.availability import (
        AllowedWindow,
        AvailabilityMode,
        DaySchedule,
        PreferredPeriod,
        TimeSlot,
        WeeklySchedule,
    )

    for b in bundles:
        code = b.spec.code
        user = b.user_row
        signup_dt: datetime = user["created_at"]

        # H-01: availabilities.daily_quotas schema & MODE_A/MODE_B invariants
        avail = b.availability_row
        dq = avail["daily_quotas"]
        assert tuple(dq.keys()) == DAY_NAMES, f"{code}: daily_quotas keys mismatch: {list(dq.keys())}"
        slots_by_dow: dict[int, list[dict[str, Any]]] = {d: [] for d in range(7)}
        for sl in b.slot_rows:
            slots_by_dow[sl["day_of_week"]].append(sl)
            assert sl["is_active"] is True
            if avail["mode"] == "MODE_B":
                assert sl["slot_type"] == "FIXED", f"{code}: MODE_B has non-FIXED slot {sl}"
            else:
                assert sl["slot_type"] == "ALLOWED", f"{code}: MODE_A has non-ALLOWED slot {sl}"

        days_domain: dict[str, DaySchedule] = {}
        for dow, day_name in enumerate(DAY_NAMES):
            cfg = dq[day_name]
            assert isinstance(cfg["enabled"], bool)
            assert isinstance(cfg["quota_hours"], (int, float))
            assert 15 <= int(cfg["min_session_minutes"]) <= 120
            assert cfg["preferred_period"] in ("MORNING", "AFTERNOON", "EVENING", "ANY")
            win = cfg["allowed_window"]
            assert isinstance(win, dict) and "start" in win and "end" in win
            day_slots = slots_by_dow[dow]
            if not cfg["enabled"]:
                assert cfg["quota_hours"] == 0.0, f"{code}: disabled day {day_name} has quota > 0"
                assert len(day_slots) == 0, f"{code}: disabled day {day_name} has {len(day_slots)} slots"
            else:
                assert len(day_slots) >= 1, f"{code}: enabled day {day_name} has 0 slots"
                if avail["mode"] == "MODE_A":
                    assert 0.5 <= cfg["quota_hours"] <= 14.0
                    assert len(day_slots) == 1
                    assert day_slots[0]["start_time"].strftime("%H:%M") == win["start"]
                    assert day_slots[0]["end_time"].strftime("%H:%M") == win["end"]

            fixed_ts = tuple(
                TimeSlot(start_time=s["start_time"], end_time=s["end_time"], end_day_offset=s["end_day_offset"])
                for s in day_slots
                if s["slot_type"] == "FIXED"
            )
            days_domain[day_name] = DaySchedule(
                enabled=cfg["enabled"],
                quota_hours=float(cfg["quota_hours"]),
                time_slots=fixed_ts,
                allowed_window=AllowedWindow(start=win["start"], end=win["end"]),
                preferred_period=PreferredPeriod(cfg["preferred_period"]),
                min_session_minutes=int(cfg["min_session_minutes"]),
            )
        WeeklySchedule(days=days_domain).validate_invariants(AvailabilityMode(avail["mode"]))

        # H-02: users.created_at strictly earlier than EVERY child record
        child_groups: list[tuple[str, list[dict[str, Any]]]] = [
            ("availabilities", [b.availability_row]),
            ("availability_slots", b.slot_rows),
            ("learner_profiles", [b.learner_profile_row]),
            ("ai_quotas", [b.ai_quota_row]),
            ("ai_usage_logs", b.ai_usage_rows),
            ("payment_transactions", b.payment_rows),
            ("webcal_tokens", b.webcal_rows),
            ("notifications", b.notification_rows),
            ("goals", b.goal_rows),
            ("roadmaps", b.roadmap_rows),
            ("milestones", b.milestone_rows),
            ("official_schedules", b.official_schedule_rows),
            ("schedule_proposals", b.proposal_rows),
            ("tasks", b.task_rows),
            ("schedule_blocks", b.block_rows),
            ("study_sessions", b.session_rows),
            ("session_tasks", b.session_task_rows),
            ("study_notes", b.study_note_rows),
            ("pause_records", b.pause_rows),
            ("schedule_change_logs", b.change_log_rows),
            ("ai_reviews", b.ai_review_rows),
            ("learner_memory_items", b.memory_rows),
            ("learner_concept_masteries", b.mastery_rows),
        ]
        for table_name, rows in child_groups:
            for row in rows:
                assert row["created_at"] > signup_dt, (
                    f"{code}: {table_name}.created_at ({row['created_at']}) <= users.created_at ({signup_dt})"
                )

        # H-04: 0 availability & pause_records violations across tasks, blocks & DRAFT proposals
        def _assert_inside_availability(label: str, d: date, s_dt: datetime, e_dt: datetime) -> None:
            dow = d.weekday()
            day_name = DAY_NAMES[dow]
            assert dq[day_name]["enabled"] is True, f"{code}: {label} on disabled {day_name} ({d})"
            s_loc = s_dt.astimezone(ICT)
            e_loc = e_dt.astimezone(ICT)
            assert s_loc.date() == d and e_loc.date() == d, f"{code}: {label} crosses midnight"
            s_m = s_loc.hour * 60 + s_loc.minute
            e_m = e_loc.hour * 60 + e_loc.minute
            fits = any(
                (sl["start_time"].hour * 60 + sl["start_time"].minute) <= s_m
                and e_m <= (sl["end_time"].hour * 60 + sl["end_time"].minute)
                for sl in slots_by_dow[dow]
            )
            assert fits, (
                f"{code}: {label} {s_loc.strftime('%H:%M')}-{e_loc.strftime('%H:%M')} on {day_name} ({d}) "
                f"outside slots {[(sl['start_time'].strftime('%H:%M'), sl['end_time'].strftime('%H:%M')) for sl in slots_by_dow[dow]]}"
            )

        pauses_by_rm: dict[UUID, list[tuple[date, date]]] = {}
        for pr in b.pause_rows:
            pauses_by_rm.setdefault(pr["roadmap_id"], []).append((pr["pause_start_date"], pr["pause_end_date"]))
            assert pr["shifted_days"] == (pr["pause_end_date"] - pr["pause_start_date"]).days + 1

        daily_task_minutes: dict[date, int] = {}
        for tr in b.task_rows:
            assert tr["estimated_minutes"] % 5 == 0
            _assert_inside_availability(f"task '{tr['title']}'", tr["scheduled_date"], tr["scheduled_start"], tr["scheduled_end"])
            for p_s, p_e in pauses_by_rm.get(tr["roadmap_id"], ()):
                assert not (p_s <= tr["scheduled_date"] <= p_e), (
                    f"{code}: task '{tr['title']}' scheduled on paused date {tr['scheduled_date']}"
                )
            daily_task_minutes[tr["scheduled_date"]] = daily_task_minutes.get(tr["scheduled_date"], 0) + int(tr["estimated_minutes"])

            # H-05: COMPLETED tasks have reschedule_count == 0 and completed_at is not None
            if tr["status"] == "COMPLETED":
                assert tr["reschedule_count"] == 0, f"{code}: COMPLETED task has reschedule_count={tr['reschedule_count']}"
                assert tr["completed_at"] is not None
            else:
                assert tr["completed_at"] is None

        for d, mins in daily_task_minutes.items():
            cap = int(round(float(dq[DAY_NAMES[d.weekday()]]["quota_hours"]) * 60))
            assert mins <= cap, f"{code}: daily task minutes {mins}m exceeds cap {cap}m on {d}"

        for br in b.block_rows:
            _assert_inside_availability(f"block {br['id']}", br["block_date"], br["start_time"], br["end_time"])

        # Assert zero overlapping schedule_blocks for the same user
        sorted_blocks = sorted(b.block_rows, key=lambda r: (r["start_time"], r["end_time"]))
        for prev_b, curr_b in zip(sorted_blocks, sorted_blocks[1:], strict=False):
            assert prev_b["end_time"] <= curr_b["start_time"], (
                f"{code}: overlapping schedule_blocks {prev_b['start_time']}..{prev_b['end_time']} "
                f"and {curr_b['start_time']}..{curr_b['end_time']}"
            )

        # Assert KPI-1 timestamp ordering: signup < goal.created_at < proposal.created_at <= applied_at == activated_at
        goal_by_id = {g["id"]: g for g in b.goal_rows}
        rm_by_id = {r["id"]: r for r in b.roadmap_rows}
        os_by_rm_id = {os_r["roadmap_id"]: os_r for os_r in b.official_schedule_rows}
        for sp in b.proposal_rows:
            if sp["status"] == "APPLIED":
                g_row = goal_by_id[rm_by_id[sp["roadmap_id"]]["goal_id"]]
                os_row = os_by_rm_id[sp["roadmap_id"]]
                assert g_row["created_at"] < sp["created_at"] < sp["applied_at"], (
                    f"{code}: invalid KPI-1 ordering goal={g_row['created_at']} prop={sp['created_at']} apply={sp['applied_at']}"
                )
                assert os_row["activated_at"] == sp["applied_at"], (
                    f"{code}: official_schedule.activated_at != proposal.applied_at"
                )

        # H-03: Proposal payload keys + U04 REVISION_INSERT + U10 AI_RECOVERY
        existing_block_intervals = [(br["start_time"], br["end_time"]) for br in b.block_rows]
        for sp in b.proposal_rows:
            pdata = sp["proposal_data"]
            assert isinstance(pdata, dict)
            for pt in pdata.get("tasks", []):
                assert "task_id" in pt and "id" not in pt, f"{code}: proposal task must use 'task_id'"
                assert UUID(str(pt["task_id"]))
                assert UUID(str(pt["milestone_id"]))
                assert pt["scheduled_date"] and pt["scheduled_start"] and pt["scheduled_end"]
            for pb in pdata.get("schedule_blocks", []):
                assert "task_id" in pb and "scheduled_start" in pb and "scheduled_end" in pb
                assert "sequence_in_task" in pb and "scheduled_duration_minutes" in pb
                assert "start_time" not in pb and "end_time" not in pb

            if sp["status"] == "DRAFT":
                if sp["proposal_type"] == "REVISION_INSERT":
                    assert pdata.get("apply_mode") == "INCREMENTAL"
                    assert len(pdata["tasks"]) == 1 and len(pdata["schedule_blocks"]) == 1
                    rt = pdata["tasks"][0]
                    rb = pdata["schedule_blocks"][0]
                    assert rt["task_kind"] == "REVISION" and rt["estimated_minutes"] == 20
                    assert rb["block_type"] == "REVISION" and rb["scheduled_duration_minutes"] == 20
                    rd = date.fromisoformat(rb["block_date"])
                    rs = datetime.fromisoformat(rb["scheduled_start"])
                    re = datetime.fromisoformat(rb["scheduled_end"])
                    assert rd > base_date_ict, f"{code}: REVISION_INSERT must be on future date"
                    _assert_inside_availability("DRAFT REVISION_INSERT", rd, rs, re)
                    for es, ee in existing_block_intervals:
                        assert not (rs < ee and es < re), f"{code}: REVISION_INSERT overlaps existing block"
                elif sp["proposal_type"] == "AI_RECOVERY":
                    assert pdata.get("source") == "AI_RECOVERY"
                    assert len(pdata["tasks"]) >= 1
                    for rt, rb in zip(pdata["tasks"], pdata["schedule_blocks"], strict=True):
                        assert rt.get("learning_objective") and rt.get("completion_criteria")
                        assert rt.get("covered_outcome_ids")
                        rd = date.fromisoformat(rb["block_date"])
                        rs = datetime.fromisoformat(rb["scheduled_start"])
                        re = datetime.fromisoformat(rb["scheduled_end"])
                        assert rd > base_date_ict, f"{code}: AI_RECOVERY task must be on future date, got {rd}"
                        _assert_inside_availability("DRAFT AI_RECOVERY", rd, rs, re)

        # H-05: BUSR-07 weekly_reschedule_used matches counts_toward_budget change logs
        for rm_row in b.roadmap_rows:
            rm_budget_logs = [
                cl for cl in b.change_log_rows
                if cl["roadmap_id"] == rm_row["id"] and cl["counts_toward_budget"]
            ]
            assert rm_row["weekly_reschedule_used"] == len(rm_budget_logs), (
                f"{code}: weekly_reschedule_used={rm_row['weekly_reschedule_used']} != {len(rm_budget_logs)}"
            )

        # M-03: Task <-> Session <-> ScheduleBlock consistency
        task_by_id = {tr["id"]: tr for tr in b.task_rows}
        sess_by_id = {sr["id"]: sr for sr in b.session_rows}
        sessions_by_task: dict[UUID, list[dict[str, Any]]] = {tid: [] for tid in task_by_id}
        for st in b.session_task_rows:
            sr = sess_by_id[st["session_id"]]
            tr = task_by_id[st["task_id"]]
            sessions_by_task[tr["id"]].append(sr)
            assert sr["planned_minutes"] == tr["estimated_minutes"], (
                f"{code}: session planned_minutes={sr['planned_minutes']} != task estimated_minutes={tr['estimated_minutes']}"
            )
            assert sr["started_at"] > tr["created_at"], (
                f"{code}: session.started_at ({sr['started_at']}) <= task.created_at ({tr['created_at']})"
            )
            if sr["status"] == "CANCELLED":
                assert st["status_after_session"] != "COMPLETED", f"{code}: CANCELLED session marked COMPLETED"
            if sr["status"] == "CANCELLED" and sr["pending_takeaway"]:
                assert sr["checkin_time_sufficiency"] is None
                assert sr["checkin_perceived_difficulty"] is None
                assert sr["checkin_focus_level"] is None

        for tr in b.task_rows:
            linked_sessions = sessions_by_task[tr["id"]]
            if tr["status"] == "IN_PROGRESS":
                assert len(linked_sessions) > 0, f"{code}: IN_PROGRESS task '{tr['title']}' has 0 sessions"
            if tr["status"] == "COMPLETED":
                assert any(sr["status"] == "COMPLETED" for sr in linked_sessions), (
                    f"{code}: COMPLETED task '{tr['title']}' lacks a COMPLETED session"
                )

        if code == "U10":
            assert b.milestone_rows[0]["status"] == "APPROVED"

        # M-01 & L-05: ai_reviews strict period accuracy + dashboard keys
        for rv in b.ai_review_rows:
            qs = rv["quantitative_summary"]
            p_s = datetime.combine(rv["period_start"], time.min, tzinfo=ICT).astimezone(UTC)
            p_e = datetime.combine(rv["period_end"] + timedelta(days=1), time.min, tzinfo=ICT).astimezone(UTC)
            exp_sess = [
                sr for sr in b.session_rows
                if sr["roadmap_id"] == rv["roadmap_id"]
                and sr["status"] in ("COMPLETED", "PARTIAL_COMPLETED")
                and p_s <= sr["started_at"] < p_e
                and sr["ended_at"] <= rv["generated_at"]
            ]
            exp_tasks = [
                tr for tr in b.task_rows
                if tr["roadmap_id"] == rv["roadmap_id"]
                and tr["status"] != "CANCELLED"
                and rv["period_start"] <= tr["scheduled_date"] <= rv["period_end"]
            ]
            assert qs["completed_sessions_count"] == len(exp_sess)
            assert qs["completed_minutes"] == sum(sr["actual_minutes"] for sr in exp_sess)
            assert qs["planned_tasks_count"] == len(exp_tasks)
            assert qs["completed_tasks_count"] == sum(1 for tr in exp_tasks if tr["status"] == "COMPLETED")
            assert qs["planned_minutes"] == sum(tr["estimated_minutes"] for tr in exp_tasks)
            assert isinstance(qs.get("peak_hours"), str) and "-" in qs["peak_hours"]
            assert isinstance(qs.get("efficiency_growth_pct"), (int, float))

        # M-02: learner_profiles exact match with AggregateSrlProfileUseCase
        lp = b.learner_profile_row
        valid_s = [sr for sr in b.session_rows if sr["status"] in ("COMPLETED", "PARTIAL_COMPLETED")]
        assert lp["total_completed_sessions"] == len(valid_s)
        assert lp["is_cold_start"] == (len(valid_s) < 3)
        if lp["is_cold_start"]:
            assert lp["optimal_focus_duration_mins"] == 25
            assert lp["estimation_bias_factor"] == Decimal("1.00")
            assert lp["peak_productivity_slots"] == []
        else:
            exp_med = max(15, min(120, int(round(float(median([s["actual_minutes"] for s in valid_s]))))))
            assert lp["optimal_focus_duration_mins"] == exp_med
            actual_periods = {_hour_to_slot(s["started_at"].astimezone(ICT).hour) for s in valid_s}
            assert set(lp["peak_productivity_slots"]).issubset(actual_periods)

        # M-04 & M-05: ai_quotas / ai_usage_logs & payment_transactions
        aq = b.ai_quota_row
        assert aq["used_calls"] == len(b.ai_usage_rows)
        assert aq["tokens_consumed"] == sum(ul["total_tokens"] for ul in b.ai_usage_rows)
        assert aq["used_calls"] + aq["reserved_calls"] <= aq["monthly_limit"]
        for rv in b.ai_review_rows:
            assert any(
                ul["action_type"] == "AI_REVIEW_WEEKLY"
                and abs((rv["generated_at"] - ul["created_at"]).total_seconds()) <= 60
                for ul in b.ai_usage_rows
            ), f"{code}: missing matching AI_REVIEW_WEEKLY usage log"
        for sp in b.proposal_rows:
            if sp["status"] == "DRAFT":
                expected_act = "SCHEDULE_PROPOSAL" if sp["proposal_type"] == "REVISION_INSERT" else "OVERDUE_RECOVERY"
                assert any(
                    ul["action_type"] == expected_act
                    and abs((sp["created_at"] - ul["created_at"]).total_seconds()) <= 60
                    for ul in b.ai_usage_rows
                ), f"{code}: missing matching usage log for DRAFT {sp['proposal_type']}"

        if user["tier"] == "PREMIUM":
            assert len(b.payment_rows) == 1
            pt = b.payment_rows[0]
            assert pt["transaction_ref"].startswith("FF-PM-")
            assert user["premium_expires_at"] == pt["paid_at"] + timedelta(days=30)
        else:
            assert user["premium_expires_at"] is None

        # L-01..L-04: study_notes, milestones effort sum, change_log ordering, U04 typo
        ms_by_id = {m["id"]: m for m in b.milestone_rows}
        for sn in b.study_note_rows:
            tr = task_by_id[sn["task_id"]]
            ms = ms_by_id[tr["milestone_id"]]
            if sn["note_type"] == "TAKEAWAY" and ms["proof_status"] == "PROVEN":
                assert sn["verification_status"] == "VERIFIED"
            else:
                assert sn["verification_status"] == "PENDING_PROVE"

        for ms in b.milestone_rows:
            child_sum = sum(tr["estimated_minutes"] for tr in b.task_rows if tr["milestone_id"] == ms["id"])
            assert ms["estimated_effort_minutes"] == child_sum, (
                f"{code}: milestone effort {ms['estimated_effort_minutes']} != task sum {child_sum}"
            )
            assert "〜うちに, 〜うちに" not in ms["title"], f"{code}: duplicate typo in milestone title"

        for cl in b.change_log_rows:
            shifted_tr = task_by_id[cl["task_id"]]
            assert cl["created_at"] < shifted_tr["scheduled_start"], (
                f"{code}: change_log.created_at ({cl['created_at']}) >= shifted task start ({shifted_tr['scheduled_start']})"
            )


def _format_cohort_summary_table(bundles: list[BuiltUserBundle], *, base_date_ict: date) -> str:
    """Build a crisp per-user metrics summary table matching ExecutionDashboardAdapter formulas."""
    header = (
        f"{'User':<4} | {'Email':<26} | {'Mode':<6} | {'ApplyMin':>8} | {'ActDays':>7} | {'CurStrk':>7} | "
        f"{'BestStrk':>8} | {'Sess(V/T)':>9} | {'ValidMin':>8} | {'Overdue':>7} | {'DraftType':<15}"
    )
    sep = "-" * len(header)
    lines = [header, sep]
    for b in bundles:
        valid_s = [sr for sr in b.session_rows if sr["status"] in ("COMPLETED", "PARTIAL_COMPLETED")]
        study_dates: set[date] = {sr["started_at"].astimezone(ICT).date() for sr in valid_s}
        for tr in b.task_rows:
            if tr["status"] == "COMPLETED" and tr["completed_at"] is not None:
                study_dates.add(tr["completed_at"].astimezone(ICT).date())
        cur_streak, best_streak = _compute_streak(study_dates, base_date_ict)
        active_rm_ids = {r["id"] for r in b.roadmap_rows if r["status"] == "ACTIVE"}
        overdue_cnt = sum(
            1
            for tr in b.task_rows
            if tr["roadmap_id"] in active_rm_ids
            and tr["status"] in ("TODO", "IN_PROGRESS")
            and tr["scheduled_date"] < base_date_ict
        )
        valid_mins = sum(int(sr["actual_minutes"]) for sr in valid_s)
        drafts = [sp["proposal_type"] for sp in b.proposal_rows if sp["status"] == "DRAFT"]
        draft_label = ",".join(drafts) if drafts else "-"
        first_rm_id = b.roadmap_rows[0]["id"]
        first_goal_at = b.goal_rows[0]["created_at"]
        first_applied = next(
            (sp["applied_at"] for sp in b.proposal_rows if sp["roadmap_id"] == first_rm_id and sp["status"] == "APPLIED"),
            None,
        )
        apply_min_str = (
            f"{(first_applied - first_goal_at).total_seconds() / 60.0:.2f}"
            if first_applied is not None
            else "-"
        )
        lines.append(
            f"{b.spec.code:<4} | {b.user_row['email']:<26} | {b.availability_row['mode']:<6} | "
            f"{apply_min_str:>8} | {len(study_dates):>7} | {cur_streak:>7} | {best_streak:>8} | "
            f"{f'{len(valid_s)}/{len(b.session_rows)}':>9} | {valid_mins:>8} | "
            f"{overdue_cnt:>7} | {draft_label:<15}"
        )
    return "\n".join(lines)


def _roadmap_paused_idx(spec: UserCohortSpec) -> int:
    for idx, rm in enumerate(spec.roadmaps):
        if rm.status == "PAUSED":
            return idx
    return 0


def _resolve_target_dsn(
    *,
    allow_local_env: bool,
    prompt_password: bool = False,
    use_container_env: bool = False,
) -> tuple[str | dict[str, Any], str]:
    """Resolve PostgreSQL connection target safely; return (dsn_or_kwargs, safe_display_label)."""
    if use_container_env:
        container_url = os.environ.get("DATABASE_URL", "").strip()
        if not container_url:
            raise RuntimeError("Missing DATABASE_URL inside container environment.")
        dsn = container_url.replace("postgresql+asyncpg://", "postgresql://", 1)
        parts = urlsplit(dsn)
        safe_label = f"{parts.hostname or 'unknown'}:{parts.port or 5432}/{(parts.path or '').lstrip('/')}"
        return dsn, safe_label

    pg_host = os.environ.get("TARGET_PGHOST", "").strip()
    pg_user = os.environ.get("TARGET_PGUSER", "").strip()
    pg_db = os.environ.get("TARGET_PGDATABASE", "").strip()
    pg_pass = os.environ.get("TARGET_PGPASSWORD")
    if pg_host and pg_user and pg_db and (pg_pass is not None or prompt_password):
        resolved_pass = pg_pass if pg_pass is not None else getpass.getpass(
            f"Password for {pg_user}@{pg_host}/{pg_db}: "
        )
        pg_port = int(os.environ.get("TARGET_PGPORT", "5432").strip() or "5432")
        kwargs: dict[str, Any] = {
            "host": pg_host,
            "port": pg_port,
            "user": pg_user,
            "password": resolved_pass,
            "database": pg_db,
        }
        return kwargs, f"{pg_host}:{pg_port}/{pg_db}"

    raw = os.environ.get("TARGET_DATABASE_URL", "").strip()
    if not raw and allow_local_env:
        env_path = Path(__file__).resolve().parent.parent / ".env"
        if env_path.exists():
            parsed_env: dict[str, str] = {}
            for line in env_path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "=" in stripped:
                    k, v = stripped.split("=", 1)
                    parsed_env[k.strip()] = v.strip().strip('"').strip("'")
            host = parsed_env.get("POSTGRES_SERVER", "localhost")
            port = parsed_env.get("POSTGRES_PORT", "5432")
            user = parsed_env.get("POSTGRES_USER", "")
            password = parsed_env.get("POSTGRES_PASSWORD", "")
            db = parsed_env.get("POSTGRES_DB", "")
            if user and db:
                raw = f"postgresql://{user}:{password}@{host}:{port}/{db}"
    if not raw:
        raise RuntimeError(
            "Missing TARGET_DATABASE_URL (or TARGET_PGHOST/TARGET_PGUSER/TARGET_PGPASSWORD/TARGET_PGDATABASE). "
            "Set them for your deployed PostgreSQL (or pass --allow-local-env for local testing), "
            "or use --check-only for offline validation."
        )
    dsn = raw.replace("postgresql+asyncpg://", "postgresql://", 1)
    parts = urlsplit(dsn)
    safe_label = f"{parts.hostname or 'unknown'}:{parts.port or 5432}/{(parts.path or '').lstrip('/')}"
    return dsn, safe_label


async def _cleanup_target_users(conn: asyncpg.Connection, target_emails: tuple[str, ...]) -> int:
    """Delete ONLY old rows belonging to the exact 10 target emails, respecting ON DELETE RESTRICT."""
    for email in target_emails:
        low = email.lower().strip()
        for prot in PROTECTED_IDENTIFIERS:
            if prot in low:
                raise RuntimeError(f"Safety abort: protected identifier {prot!r} matched in cleanup list")

    rows = await conn.fetch(
        "SELECT id, email FROM users WHERE lower(email) = ANY($1::text[])",
        [e.lower().strip() for e in target_emails],
    )
    if not rows:
        return 0

    user_ids = [r["id"] for r in rows]
    for r in rows:
        low = str(r["email"]).lower()
        for prot in PROTECTED_IDENTIFIERS:
            if prot in low:
                raise RuntimeError("Safety abort: attempted cleanup of protected profile")

    # Handle ON DELETE RESTRICT foreign keys first.
    await conn.execute(
        """
        DELETE FROM session_tasks
        WHERE session_id IN (SELECT id FROM study_sessions WHERE user_id = ANY($1::uuid[]))
           OR task_id IN (
               SELECT t.id FROM tasks t
               JOIN roadmaps r ON r.id = t.roadmap_id
               WHERE r.user_id = ANY($1::uuid[])
           )
        """,
        user_ids,
    )
    await conn.execute("DELETE FROM payment_transactions WHERE user_id = ANY($1::uuid[])", user_ids)
    await conn.execute("DELETE FROM users WHERE id = ANY($1::uuid[])", user_ids)
    return len(user_ids)


async def _insert_bundle(conn: asyncpg.Connection, b: BuiltUserBundle, counts: Counter[str]) -> None:
    u = b.user_row
    await conn.execute(
        """
        INSERT INTO users (
            id, email, password_hash, full_name, timezone, role, tier, is_locked,
            premium_expires_at, created_at, updated_at
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
        """,
        u["id"], u["email"], u["password_hash"], u["full_name"], u["timezone"], u["role"],
        u["tier"], u["is_locked"], u["premium_expires_at"], u["created_at"], u["updated_at"],
    )
    counts["users"] += 1

    av = b.availability_row
    await conn.execute(
        """
        INSERT INTO availabilities (
            id, user_id, mode, calendar_integration_mode, daily_quotas, min_session_minutes,
            created_at, updated_at
        )
        VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7, $8)
        """,
        av["id"], av["user_id"], av["mode"], av["calendar_integration_mode"],
        json.dumps(av["daily_quotas"]), av["min_session_minutes"], av["created_at"], av["updated_at"],
    )
    counts["availabilities"] += 1

    for sl in b.slot_rows:
        await conn.execute(
            """
            INSERT INTO availability_slots (
                id, availability_id, day_of_week, start_time, end_time, end_day_offset,
                slot_type, energy_level, is_active, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """,
            sl["id"], sl["availability_id"], sl["day_of_week"], sl["start_time"], sl["end_time"],
            sl["end_day_offset"], sl["slot_type"], sl["energy_level"], sl["is_active"],
            sl["created_at"], sl["updated_at"],
        )
        counts["availability_slots"] += 1

    lp = b.learner_profile_row
    await conn.execute(
        """
        INSERT INTO learner_profiles (
            id, user_id, optimal_focus_duration_mins, peak_productivity_slots,
            estimation_bias_factor, weekly_completion_rate, total_completed_sessions,
            is_cold_start, last_aggregated_at, created_at, updated_at
        )
        VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7, $8, $9, $10, $11)
        """,
        lp["id"], lp["user_id"], lp["optimal_focus_duration_mins"],
        json.dumps(lp["peak_productivity_slots"]), lp["estimation_bias_factor"],
        lp["weekly_completion_rate"], lp["total_completed_sessions"], lp["is_cold_start"],
        lp["last_aggregated_at"], lp["created_at"], lp["updated_at"],
    )
    counts["learner_profiles"] += 1

    aq = b.ai_quota_row
    await conn.execute(
        """
        INSERT INTO ai_quotas (
            id, user_id, monthly_limit, used_calls, reserved_calls, tokens_consumed,
            cycle_start, cycle_end, created_at, updated_at
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        """,
        aq["id"], aq["user_id"], aq["monthly_limit"], aq["used_calls"], aq["reserved_calls"],
        aq["tokens_consumed"], aq["cycle_start"], aq["cycle_end"], aq["created_at"], aq["updated_at"],
    )
    counts["ai_quotas"] += 1

    for ul in b.ai_usage_rows:
        await conn.execute(
            """
            INSERT INTO ai_usage_logs (
                id, user_id, action_type, model_name, prompt_tokens, completion_tokens,
                total_tokens, latency_ms, status, estimated_cost_usd, created_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """,
            ul["id"], ul["user_id"], ul["action_type"], ul["model_name"], ul["prompt_tokens"],
            ul["completion_tokens"], ul["total_tokens"], ul["latency_ms"], ul["status"],
            ul["estimated_cost_usd"], ul["created_at"],
        )
        counts["ai_usage_logs"] += 1

    for pt in b.payment_rows:
        await conn.execute(
            """
            INSERT INTO payment_transactions (
                id, user_id, transaction_ref, gateway_provider, amount_vnd, currency,
                status, webhook_signature_verified, paid_at, payment_method, plan_code,
                expires_at, provider_order_id, provider_txn_id, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
            """,
            pt["id"], pt["user_id"], pt["transaction_ref"], pt["gateway_provider"], pt["amount_vnd"],
            pt["currency"], pt["status"], pt["webhook_signature_verified"], pt["paid_at"],
            pt["payment_method"], pt["plan_code"], pt["expires_at"], pt["provider_order_id"],
            pt["provider_txn_id"], pt["created_at"], pt["updated_at"],
        )
        counts["payment_transactions"] += 1

    for wt in b.webcal_rows:
        await conn.execute(
            """
            INSERT INTO webcal_tokens (
                id, user_id, token_hash, is_active, last_used_at, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            wt["id"], wt["user_id"], wt["token_hash"], wt["is_active"],
            wt["last_used_at"], wt["created_at"], wt["updated_at"],
        )
        counts["webcal_tokens"] += 1

    for g in b.goal_rows:
        await conn.execute(
            """
            INSERT INTO goals (
                id, user_id, title, raw_description, target_date, status,
                prior_knowledge_level, clarification_context, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            """,
            g["id"], g["user_id"], g["title"], g["raw_description"], g["target_date"],
            g["status"], g["prior_knowledge_level"], g["clarification_context"],
            g["created_at"], g["updated_at"],
        )
        counts["goals"] += 1

    for r in b.roadmap_rows:
        await conn.execute(
            """
            INSERT INTO roadmaps (
                id, user_id, goal_id, title, description, status, start_date, target_date,
                weekly_reschedule_budget, weekly_reschedule_used, budget_week_start,
                last_study_activity_at, reset_ritual_count, planning_metadata, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14::jsonb, $15, $16)
            """,
            r["id"], r["user_id"], r["goal_id"], r["title"], r["description"], r["status"],
            r["start_date"], r["target_date"], r["weekly_reschedule_budget"],
            r["weekly_reschedule_used"], r["budget_week_start"], r["last_study_activity_at"],
            r["reset_ritual_count"], json.dumps(r["planning_metadata"]), r["created_at"], r["updated_at"],
        )
        counts["roadmaps"] += 1

    for m in b.milestone_rows:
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
                $11::jsonb, $12::jsonb, $13::jsonb, $14, $15, $16, $17
            )
            """,
            m["id"], m["roadmap_id"], m["sequence_order"], m["title"], m["description"],
            m["status"], m["proof_status"], json.dumps(m["learning_outcomes"]),
            m["completion_criteria"], m["estimated_effort_minutes"],
            json.dumps(m["required_concepts"]), json.dumps(m["unverified_concepts"]),
            json.dumps(m["prerequisite_milestone_ids"]), m["phase_name"], m["phase_order"],
            m["created_at"], m["updated_at"],
        )
        counts["milestones"] += 1

    for os_row in b.official_schedule_rows:
        await conn.execute(
            """
            INSERT INTO official_schedules (
                id, roadmap_id, total_sessions, total_planned_minutes, activated_at,
                buffer_minutes_per_week, recovery_window_days, daily_workload_cap_minutes,
                stability_weight, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """,
            os_row["id"], os_row["roadmap_id"], os_row["total_sessions"],
            os_row["total_planned_minutes"], os_row["activated_at"],
            os_row["buffer_minutes_per_week"], os_row["recovery_window_days"],
            os_row["daily_workload_cap_minutes"], os_row["stability_weight"],
            os_row["created_at"], os_row["updated_at"],
        )
        counts["official_schedules"] += 1

    for tk in b.task_rows:
        await conn.execute(
            """
            INSERT INTO tasks (
                id, roadmap_id, milestone_id, official_schedule_id, title, description,
                estimated_minutes, scheduled_date, scheduled_start, scheduled_end,
                status, completed_at, reschedule_count, learning_resources_json,
                task_kind, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14::jsonb, $15, $16, $17)
            """,
            tk["id"], tk["roadmap_id"], tk["milestone_id"], tk["official_schedule_id"],
            tk["title"], tk["description"], tk["estimated_minutes"], tk["scheduled_date"],
            tk["scheduled_start"], tk["scheduled_end"], tk["status"], tk["completed_at"],
            tk["reschedule_count"], json.dumps(tk["learning_resources_json"]),
            tk["task_kind"], tk["created_at"], tk["updated_at"],
        )
        counts["tasks"] += 1

    for sb in b.block_rows:
        await conn.execute(
            """
            INSERT INTO schedule_blocks (
                id, roadmap_id, official_schedule_id, task_id, sequence_in_task,
                block_type, block_date, start_time, end_time, scheduled_duration_minutes,
                is_protected, status, sync_status, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
            """,
            sb["id"], sb["roadmap_id"], sb["official_schedule_id"], sb["task_id"],
            sb["sequence_in_task"], sb["block_type"], sb["block_date"], sb["start_time"],
            sb["end_time"], sb["scheduled_duration_minutes"], sb["is_protected"],
            sb["status"], sb["sync_status"], sb["created_at"], sb["updated_at"],
        )
        counts["schedule_blocks"] += 1

    for sp in b.proposal_rows:
        await conn.execute(
            """
            INSERT INTO schedule_proposals (
                id, roadmap_id, user_id, proposal_data, original_proposal_data,
                proposal_type, user_edit_count, pedagogical_warnings, status,
                applied_at, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4::jsonb, $5::jsonb, $6, $7, $8::jsonb, $9, $10, $11, $12)
            """,
            sp["id"], sp["roadmap_id"], sp["user_id"], json.dumps(sp["proposal_data"]),
            json.dumps(sp["original_proposal_data"]), sp["proposal_type"], sp["user_edit_count"],
            json.dumps(sp["pedagogical_warnings"]), sp["status"], sp["applied_at"],
            sp["created_at"], sp["updated_at"],
        )
        counts["schedule_proposals"] += 1

    for ss in b.session_rows:
        await conn.execute(
            """
            INSERT INTO study_sessions (
                id, user_id, roadmap_id, started_at, ended_at, planned_minutes,
                actual_minutes, status, last_heartbeat_at, session_mode, pending_takeaway,
                checkin_time_sufficiency, checkin_perceived_difficulty, checkin_focus_level,
                created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
            """,
            ss["id"], ss["user_id"], ss["roadmap_id"], ss["started_at"], ss["ended_at"],
            ss["planned_minutes"], ss["actual_minutes"], ss["status"], ss["last_heartbeat_at"],
            ss["session_mode"], ss["pending_takeaway"], ss["checkin_time_sufficiency"],
            ss["checkin_perceived_difficulty"], ss["checkin_focus_level"],
            ss["created_at"], ss["updated_at"],
        )
        counts["study_sessions"] += 1

    for st in b.session_task_rows:
        await conn.execute(
            """
            INSERT INTO session_tasks (
                id, session_id, task_id, allocated_minutes, actual_minutes,
                status_after_session, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
            st["id"], st["session_id"], st["task_id"], st["allocated_minutes"],
            st["actual_minutes"], st["status_after_session"], st["created_at"], st["updated_at"],
        )
        counts["session_tasks"] += 1

    for sn in b.study_note_rows:
        await conn.execute(
            """
            INSERT INTO study_notes (
                id, user_id, session_id, task_id, note_type, content,
                self_confidence, alignment_flag, verification_status, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """,
            sn["id"], sn["user_id"], sn["session_id"], sn["task_id"], sn["note_type"],
            sn["content"], sn["self_confidence"], sn["alignment_flag"],
            sn["verification_status"], sn["created_at"], sn["updated_at"],
        )
        counts["study_notes"] += 1

    for pr in b.pause_rows:
        await conn.execute(
            """
            INSERT INTO pause_records (
                id, roadmap_id, pause_start_date, pause_end_date, shifted_days,
                reason, status, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            """,
            pr["id"], pr["roadmap_id"], pr["pause_start_date"], pr["pause_end_date"],
            pr["shifted_days"], pr["reason"], pr["status"], pr["created_at"], pr["updated_at"],
        )
        counts["pause_records"] += 1

    for cl in b.change_log_rows:
        await conn.execute(
            """
            INSERT INTO schedule_change_logs (
                id, roadmap_id, schedule_id, task_id, trigger_type, reason,
                affected_tasks_count, total_shifted_minutes, diff_payload,
                disruption_category, counts_toward_budget, created_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10, $11, $12)
            """,
            cl["id"], cl["roadmap_id"], cl["schedule_id"], cl["task_id"], cl["trigger_type"],
            cl["reason"], cl["affected_tasks_count"], cl["total_shifted_minutes"],
            json.dumps(cl["diff_payload"]), cl["disruption_category"],
            cl["counts_toward_budget"], cl["created_at"],
        )
        counts["schedule_change_logs"] += 1

    for ar in b.ai_review_rows:
        await conn.execute(
            """
            INSERT INTO ai_reviews (
                id, roadmap_id, user_id, milestone_id, review_cycle, period_start, period_end,
                quantitative_summary, strengths_feedback, bottlenecks_feedback,
                action_recommendations, model_used, user_reflection_payload,
                action_items, action_followup, generated_at, created_at, updated_at
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8::jsonb, $9, $10, $11, $12,
                $13::jsonb, $14::jsonb, $15::jsonb, $16, $17, $18
            )
            """,
            ar["id"], ar["roadmap_id"], ar["user_id"], ar["milestone_id"], ar["review_cycle"],
            ar["period_start"], ar["period_end"], json.dumps(ar["quantitative_summary"]),
            ar["strengths_feedback"], ar["bottlenecks_feedback"], ar["action_recommendations"],
            ar["model_used"], json.dumps(ar["user_reflection_payload"]),
            json.dumps(ar["action_items"]), json.dumps(ar["action_followup"]),
            ar["generated_at"], ar["created_at"], ar["updated_at"],
        )
        counts["ai_reviews"] += 1

    for mi in b.memory_rows:
        await conn.execute(
            """
            INSERT INTO learner_memory_items (
                id, user_id, memory_key, value, category, epistemic_level, confidence,
                sample_size, evidence, status, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7, $8, $9::jsonb, $10, $11, $12)
            """,
            mi["id"], mi["user_id"], mi["memory_key"], json.dumps(mi["value"]),
            mi["category"], mi["epistemic_level"], mi["confidence"], mi["sample_size"],
            json.dumps(mi["evidence"]), mi["status"], mi["created_at"], mi["updated_at"],
        )
        counts["learner_memory_items"] += 1

    for cm in b.mastery_rows:
        await conn.execute(
            """
            INSERT INTO learner_concept_masteries (
                id, user_id, concept_key, mastery_score, evidence_count,
                last_evidence_type, mastery_level, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            """,
            cm["id"], cm["user_id"], cm["concept_key"], cm["mastery_score"],
            cm["evidence_count"], cm["last_evidence_type"], cm["mastery_level"],
            cm["created_at"], cm["updated_at"],
        )
        counts["learner_concept_masteries"] += 1

    for nf in b.notification_rows:
        await conn.execute(
            """
            INSERT INTO notifications (
                id, user_id, notification_type, title, content, resource_url,
                is_read, read_at, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            """,
            nf["id"], nf["user_id"], nf["notification_type"], nf["title"], nf["content"],
            nf["resource_url"], nf["is_read"], nf["read_at"], nf["created_at"], nf["updated_at"],
        )
        counts["notifications"] += 1


def _summarize_bundles(bundles: list[BuiltUserBundle]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for b in bundles:
        counts["users"] += 1
        counts["availabilities"] += 1
        counts["availability_slots"] += len(b.slot_rows)
        counts["learner_profiles"] += 1
        counts["ai_quotas"] += 1
        counts["ai_usage_logs"] += len(b.ai_usage_rows)
        counts["payment_transactions"] += len(b.payment_rows)
        counts["webcal_tokens"] += len(b.webcal_rows)
        counts["goals"] += len(b.goal_rows)
        counts["roadmaps"] += len(b.roadmap_rows)
        counts["milestones"] += len(b.milestone_rows)
        counts["official_schedules"] += len(b.official_schedule_rows)
        counts["tasks"] += len(b.task_rows)
        counts["schedule_blocks"] += len(b.block_rows)
        counts["schedule_proposals"] += len(b.proposal_rows)
        counts["study_sessions"] += len(b.session_rows)
        counts["session_tasks"] += len(b.session_task_rows)
        counts["study_notes"] += len(b.study_note_rows)
        counts["pause_records"] += len(b.pause_rows)
        counts["schedule_change_logs"] += len(b.change_log_rows)
        counts["ai_reviews"] += len(b.ai_review_rows)
        counts["learner_memory_items"] += len(b.memory_rows)
        counts["learner_concept_masteries"] += len(b.mastery_rows)
        counts["notifications"] += len(b.notification_rows)
    return counts


async def run_seed(
    *,
    check_only: bool,
    allow_local_env: bool,
    prompt_password: bool,
    use_container_env: bool,
    anchor_date: date | None = None,
) -> None:
    specs = _build_cohort_specs()
    validate_cohort_integrity(specs)

    real_now_utc = datetime.now(UTC)
    today_ict = real_now_utc.astimezone(ICT).date()
    effective_anchor = anchor_date or today_ict
    if anchor_date is not None and anchor_date != today_ict:
        effective_now_utc = _ict_dt(effective_anchor, 0, 22, 30, 0)
    else:
        effective_now_utc = real_now_utc

    password_hash = PasswordHash.recommended().hash(DEFAULT_SEED_PASSWORD)
    bundles = [
        build_user_bundle(
            spec,
            base_date_ict=effective_anchor,
            now_utc=effective_now_utc,
            password_hash=password_hash,
        )
        for spec in specs
    ]
    validate_cohort_integrity(specs, bundles, base_date_ict=effective_anchor)

    if check_only:
        preview_counts = _summarize_bundles(bundles)
        print(
            f"Constraint & payload check PASSED (offline check-only, 0 DB writes, anchor_date={effective_anchor.isoformat()})."
        )
        print("Protected identifiers excluded:", ", ".join(PROTECTED_IDENTIFIERS))
        print("\nPer-user UAT cohort summary:")
        print(_format_cohort_summary_table(bundles, base_date_ict=effective_anchor))
        print("\nWeekly AI reviews (quantitative_summary):")
        for b in bundles:
            for rv in b.ai_review_rows:
                qs = rv["quantitative_summary"]
                print(
                    f"  {b.spec.code}: period={rv['period_start']}..{rv['period_end']} | "
                    f"sess={qs['completed_sessions_count']} | mins={qs['completed_minutes']}/{qs['planned_minutes']} | "
                    f"tasks={qs['completed_tasks_count']}/{qs['planned_tasks_count']} (overdue={qs['overdue_tasks_count']}) | "
                    f"adherence={qs['adherence_rate_pct']:.1f}% | peak={qs['peak_hours']}"
                )
        print("\nTable row counts:")
        for table, cnt in sorted(preview_counts.items()):
            print(f"  {table:<28} {cnt}")
        return

    conn_target, safe_target = _resolve_target_dsn(
        allow_local_env=allow_local_env,
        prompt_password=prompt_password,
        use_container_env=use_container_env,
    )
    print(f"Connecting to PostgreSQL target: {safe_target}")
    conn = (
        await asyncpg.connect(**conn_target)
        if isinstance(conn_target, dict)
        else await asyncpg.connect(dsn=conn_target)
    )
    try:
        existing_tables = {
            row["table_name"]
            for row in await conn.fetch(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
            )
        }
        missing = [t for t in REQUIRED_TABLES if t not in existing_tables]
        if missing:
            raise RuntimeError(f"Schema incomplete, missing tables: {', '.join(missing)}")

        alembic_head = await conn.fetchval("SELECT version_num FROM alembic_version LIMIT 1")
        print(f"Schema check PASSED (alembic_version={alembic_head}).")

        target_emails = tuple(s.email for s in specs)
        counts: Counter[str] = Counter()
        async with conn.transaction():
            removed = await _cleanup_target_users(conn, target_emails)
            print(f"Cleaned previous records for {removed} target UAT account(s) only.")
            for bundle in bundles:
                await _insert_bundle(conn, bundle, counts)

        print("Seed transaction COMMITTED successfully. Row counts inserted:")
        for table, cnt in sorted(counts.items()):
            print(f"  {table:<28} {cnt}")
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Validate all 10 user records against DB schema constraints offline without writing.",
    )
    parser.add_argument(
        "--anchor-date",
        type=date.fromisoformat,
        default=None,
        help="Optional anchor date (YYYY-MM-DD in Asia/Ho_Chi_Minh). Defaults to today ICT.",
    )
    parser.add_argument(
        "--allow-local-env",
        action="store_true",
        help="Allow fallback to repo .env local PostgreSQL settings when TARGET_DATABASE_URL is unset.",
    )
    parser.add_argument(
        "--prompt-password",
        action="store_true",
        help="Securely prompt for TARGET_PGPASSWORD via getpass when TARGET_PGHOST/USER/DATABASE are set.",
    )
    parser.add_argument(
        "--use-container-env",
        action="store_true",
        help="Read DATABASE_URL directly inside the deployed backend container (no password prompt needed).",
    )
    args = parser.parse_args()
    asyncio.run(
        run_seed(
            check_only=args.check_only,
            allow_local_env=args.allow_local_env,
            prompt_password=args.prompt_password,
            use_container_env=args.use_container_env,
            anchor_date=args.anchor_date,
        )
    )


if __name__ == "__main__":
    main()

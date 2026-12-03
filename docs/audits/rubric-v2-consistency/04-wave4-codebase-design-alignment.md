# Báo cáo Kiểm toán Đợt 4 (Wave 4): Đối chiếu Mã nguồn Backend & Frontend với Thiết kế – Đặc tả (TC2.1 & TC2.2)

> **Ngày kiểm toán:** 2026-12-01  
> **Nhánh / Commit:** `feat/email-templates` (`HEAD 8367d91`)  
> **Chế độ:** Audit-only (đọc và phân tích AST/mã nguồn 100%, không sửa/xóa/tạo file gốc nào)  
> **Khung đối chiếu:** `docs/Rubric_Do_An_Mon_Hoc_CNPM_v2.docx.md` (TC2.1: độ khớp 100% giữa sơ đồ–đặc tả–mã nguồn khi đối chiếu 5 điểm ngẫu nhiên; TC2.2: mức độ hoàn thiện chức năng, xử lý ngoại lệ/trạng thái biên, phân quyền, responsive; Mục 6: năng lực giải trình mã nguồn)

---

## 1. Phạm vi Kiểm toán Đợt 4

| Tầng hệ thống | Quy mô đã kiểm toán | Phương pháp |
|---|---|---|
| **Backend `account` + `shared_kernel` + Alembic** | 169 `.py`, 52 endpoints, 18 migrations (`0001..0018`), 36 ORM models | Đối chiếu từng bảng/cột ORM ↔ Alembic ↔ `schema.sql` + kiểm tra sâu Auth/CSRF/Billing/Calendar/Notifications/SSRF/Circuit Breaker/Outbox |
| **Backend `planning` + `execution` + `evaluation`** | 181 `.py`, 66 endpoints, 11 Taskiq tasks | Quét AST cross-context/JOIN/IDOR/UoW + đối chiếu từng FR & bất biến nghiệp vụ |
| **Frontend Angular 21 (`frontend/src/app/`)** | 313 `.ts` (190 prod + 123 spec), 42 `.html`, 42 `.scss`, 102 `@Component`, 18 feature slices | Quét 100% decorator/template/storage/interceptor/API ops (`119` operations trong `schema.d.ts`) |

---

## 2. Đánh giá Tổng quan Kiến trúc & Mức độ Hoàn thiện (TC2.2)

### 2.1. Điểm mạnh kỹ thuật đã được xác minh trực tiếp trong mã nguồn
- **Backend Boundary & Security Integrity (0 vi phạm):**
  - **0** cross-context imports (ngoài `public_api` & `shared_kernel`), **0** ORM `relationship()`, **0** cross-context SQL `JOIN`, **0** vi phạm `session.commit()` trong repository (ngoại lệ hợp lệ duy nhất là autonomous `audit_session` ghi `ai_usage_logs`).
  - **IDOR Check (`user_id → 404`):** Đầy đủ trên toàn bộ endpoints tài nguyên của cả 4 Bounded Contexts; endpoint admin bắt buộc `role = ADMIN` → `403`.
  - **Phòng thủ chiều sâu thực tế:** CSRF fail-closed middleware (`csrf_middleware.py`), HttpOnly/SameSite/Secure cookies, chống Account Enumeration ở quên mật khẩu, SSRF Guard cực chặt (chặn IPv4/IPv6/mapped/6to4/Teredo/zone-id, kiểm tra redirect tối đa 3 hop, **IP pinning chống DNS Rebinding**), Prompt Injection Guard (`<untrusted_knowledge_context>` + redaction), Circuit Breaker 3 trạng thái `CLOSED → OPEN → HALF_OPEN` dùng Redis Lua, Outbox Relay `SKIP LOCKED` + savepoint + `processed_events`, khóa `SELECT ... FOR UPDATE` chống race condition khi Apply Proposal & Settle Payment, mã hóa Fernet (`AES-128-CBC + HMAC-SHA256`), WebCal 64 hex ký tự lưu `SHA-256`.
  - **Tích hợp thực đầy đủ (không phải stub):** 3 cổng thanh toán thật (`PayOS`, `MoMo`, `VNPay` + `local_mock` + `FREE_BETA` fail-closed), Google Calendar API v3 2 chiều (OAuth Outbound push + Push Webhook), Clarification v2 (0–3 câu + tối đa 1 follow-up), Adaptive Multi-Wave SSE + Dynamic Quota TTL (`120..360s`) + Wave Heartbeat, Domino Shift cập nhật đồng thời `schedule_blocks` & `tasks` với 3 chế độ `Early/On-Time/Late Resume`.
- **Frontend Engineering & Core Invariants (rất vững):**
  - **102/102** `@Component` đều `standalone` & `ChangeDetectionStrategy.OnPush`; `provideZonelessChangeDetection()` đang bật; **0** `*ngIf`/`*ngFor`/`*ngSwitch`; **206/206** `@for` có `track`; **0** NgRx; **0** `: any` trong prod TS; **0** JWT trong `localStorage`/`sessionStorage`; `withCredentials: true` trên cả HttpClient lẫn `EventSource`; **0** `[innerHTML]` (1 `bypassSecurityTrustResourceUrl` duy nhất có allowlist YouTube/Spotify chặt).
  - **4/4 bất biến nghiệp vụ UI ĐẠT:** Không auto-apply `ScheduleProposal(DRAFT)`, xác nhận tường minh Soft Overflow trên cả 4 luồng, timer tính theo timestamp + cleanup đầy đủ 6/6 `setInterval` & `EventSource`, không tự dời task quá hạn.
  - **Độ phủ API trên UI:** **107 / 119 (89,9%)** OpenAPI operations đã nối prod UI (trong 12 endpoints còn lại có 5 status/health, 5 webhooks, 1 iCal feed — chỉ duy nhất **1** endpoint user-facing `GET /api/v1/planning/knowledge-sources/{source_id}` chưa có consumer UI).

---

## 3. Ma trận Truy vết Thực tế: SRS / UC Specs ↔ Backend ↔ Frontend

### 3.1. Nhóm Chức năng Đã triển khai Đầy đủ End-to-End (BE + FE nối API thật)
- **Auth & Profile (`UC-01..03`, `FR-AUTH-001..004`, `FR-PROFILE-001`):** Đăng ký Hard OTP-before-persist, Đăng nhập/Google SSO/Refresh/Logout, Quên mật khẩu 3 bước OTP (Redis Lua), Quản lý Profile & Learner Memory, Xuất dữ liệu GDPR Art. 20 (`GET /account/export`).
- **Availability (`UC-04`, `FR-AVAIL-001..003`):** Mode A (ngày nghỉ `enabled=False`, `0.5–14h/ngày`, `≥ 1h/tuần`) & Mode B (`end_day_offset=1`).
- **Planning & RAG (`UC-07..10`, `UC-12`, `FR-GOAL-001..003`, `FR-PLAN-001..006`):** Tạo Goal, Upload PDF/DOCX/TXT/URL (Hybrid search `tsvector` + `pgvector` RRF + SSRF), Clarification v2, 2-Stage Multi-Wave SSE, Milestones + Phase Grouping, Manual Edit & Apply Proposal (có lock chống race trần 3/15 active roadmaps), Archive `INITIALIZED/ACTIVE/PAUSED`.
- **Execution & Workspace (`UC-11`, `UC-13..16`, `FR-TASK-001..003`, `FR-SCHEDULE-001`, `FR-SESSION-001..003`):** CRUD Task + Dependencies DAG + Backlog Priority Ranker + Drag-and-drop Reschedule (`STALLED` block + `schedule_blocks` sync), Study Workspace (Standard + MVS 10–15p + Heartbeat 60s + Takeaway Layer-1 guard + Daily Check-in + Abandoned Sweeper).
- **Calendar & WebCal (`UC-17..18`, `FR-CALENDAR-001..003`):** Google Calendar OAuth2 Outbound Push + Inbound Webhook + WebCal `.ics` (64 hex SHA-256) + Export `.ics`.
- **Evaluation, Pause, Prove Mode & Weekly Review (`UC-19..23`, `FR-PAUSE-001..002`, `FR-REPORT-001..003`):** Dashboard Analytics, Pause/Resume + Domino Shift, Overdue Sweeper (Email + In-App), Overdue Recovery (Deterministic Draft), Weekly AI Review (`BUSR-12` + Outbox reset budget), Prove Mode (2 LLM calls, pass `≥ 70`, Concept Masteries).
- **Billing & Admin phần đã triển khai (`UC-04/05/06/27/28`):** Checkout 3 cổng (`PayOS/MoMo/VNPay` + `local_mock` + `FREE_BETA`), Webhooks HMAC + Idempotent Settlement, Cron hạ cấp hết hạn `premium_expires_at` / thu hồi pending 15p / reset quota đầu tháng, Admin Billing Reconcile (`UC-27`) & Admin AI Quality Telemetry (`UC-28`).

### 3.2. Nhóm Chức năng Có trong SRS/UC Specs nhưng CHƯA Triển khai trong Code (Implementation Gaps)

| # | Tính năng trong SRS / UC Specs | Thực tế Backend | Thực tế Frontend | Mức độ ảnh hưởng TC2.2 |
|---:|---|---|---|---|
| **1** | **GDPR Xóa / Ẩn danh tài khoản (`FR-PROFILE-002` / `UC-ACC-05`)** | **0 endpoint / 0 use case.** Ngoài ra `payment_transactions.user_id` đang `ON DELETE RESTRICT` (`user_orm.py:536`). | Hiển thị thông báo honest-unavailable (`settings-page.component.ts:1451–1467`). | **High** — SRS v1.4 liệt kê rõ là FR chính thức |
| **2** | **AI Micro-Stepping chia nhỏ task (`FR-TASK-001` / `UC-EXEC-05`)** | **0 endpoint / 0 LLM call** (chỉ có cột `tasks.parent_task_id`, `task_orm.py:83`). | **0 UI.** | **High** — Xuất hiện cả trong SRS & UC Specs |
| **3** | **Reset Ritual cho lộ trình `DORMANT` (`FR-ADAPT-003` / `UC-24`)** | Chỉ có cron gửi email nhắc sau 7 ngày + cột `roadmaps.reset_ritual_count`; **0 endpoint Reset Ritual**. | **0 UI.** | **High** — Xuất hiện trong bảng 28 UC SRS |
| **4** | **What-if Planning (`WHAT_IF_SIMULATION`, `FR-PLAN-002`)** | Chỉ có enum `WHAT_IF_SIMULATION`; **0 endpoint** (chỉ có `reoptimize-schedule`). | **0 UI What-if riêng.** | **Medium** |
| **5** | **Quản trị người dùng / Khóa tài khoản / Chỉnh quota (`FR-ADM-001..002` / `UC-26`)** | `users.is_locked` chỉ được **đọc** (không có endpoint ghi); `admin/status` tự khai báo `user_quota_management: False` (`routers.py:88–109`). Chỉ có 1 role `ADMIN` (không có 3 sub-roles, không có `UC-ADM-07` CMS, không có xuất PDF chữ ký số). | Hiển thị `admin-honest-status-card` (`admin-dashboard-page.component.ts:113`). | **High** — SRS cam kết 3 màn hình Admin (`UC-26..28`), mới xong `UC-27/28` |
| **6** | **Commitment Contract đầy đủ cho `STALLED` & 24h `pending_takeaway` Sweeper (`OS-01`, `FR-ADAPT-003`)** | `STALLED` mới có boolean flag `allow_stalled_commitment`; **không có cron giải phóng `pending_takeaway` sau 24h**. | Chỉ checkbox/xác nhận đơn giản; user phải trả nợ Takeaway để mở phiên mới. | **Medium** |

### 3.3. Nhóm Chức năng Có trong Code nhưng VƯỢT NGOÀI SRS (Scope Drift chưa đồng bộ vào SRS/ADR)
1. **Bảng `#36` `notifications` & FE `/notifications` slice** (5 loại thông báo in-app qua Outbox).
2. **Cột `users.notification_preferences` (migration `0018`)** — thiếu cả trong **`docs/database/schema.sql`** (vì `schema.sql` được dump ở `0017`!).
3. **4 loại email mở rộng trên nhánh `feat/email-templates`**: `welcome`, `dormant_roadmap_reminder`, `premium_upgraded`, `premium_downgraded`.
4. **Multi-gateway Billing (`MoMo` + `VNPay` + `PayOS/VietQR` + giá `99.000 / 990.000 VNĐ` + `BILLING_RELEASE_MODE=FREE_BETA`)**.
5. **Milestone Phase Grouping (`phase_name`, `phase_order` từ migration `0017`)**.
6. **5 trang Public Marketing FE** (`landing`, `how-it-works`, `features`, `pricing`, `faq`) & 4 trang lỗi hệ thống (`403/404/500/503`).

---

## 4. Danh mục Bug Mã nguồn Thực tế & Lệch Hành vi Docs ↔ Code (`CON-W4-*`, `BUG-W4-*`)

### 4.1. 6 Lỗi Logic / Kỹ thuật Thật Phát hiện Trực tiếp trong Code (`BUG-W4-01..06`)

| Mã | Mức độ | Vị trí (`path:line`) | Mô tả lỗi thực tế đã xác minh trong mã nguồn |
|---|---|---|---|
| **BUG-W4-01** | **CRITICAL** | `backend/src/account/application/use_cases/handle_google_calendar_oauth_callback_use_case.py:142–144,157–158`; `calendar_connection_query_adapter.py:63–69`; `weekly_availability_query_adapter.py:123–129` | **Google Calendar `freeBusy` tự gây Self-Blocking:** Khi OAuth callback tạo lịch phụ `"FocusFlow"` (`external_cal_id`), code **cố tình thêm chính `external_cal_id` vào `source_calendars_json`** (`["primary", external_cal_id]`), và cả 2 adapter đọc `freeBusy` đều không lọc bỏ `external_calendar_id` → các `schedule_blocks` FocusFlow tự đẩy lên Google Calendar sẽ tự chặn ngược lại lịch rảnh của chính người học! |
| **BUG-W4-02** | **HIGH** | `backend/src/execution/presentation/tasks.py:165,178,188` | **Overdue Sweeper lệch múi giờ 1 ngày (UTC vs ICT) & không miễn trừ ca xuyên đêm:** Cron chạy `5 17 * * *` (00:05 ICT UTC+7), nhưng dòng `178` tính `effective_today = current_time.date()` **theo UTC** → lúc 00:05 sáng ngày `D+1` ở Việt Nam, UTC vẫn là `17:05` ngày `D`, khiến toàn bộ cảnh báo quá hạn trễ 1 ngày; đồng thời không kiểm `scheduled_end > current_time` cho ca Mode B xuyên đêm. |
| **BUG-W4-03** | **HIGH** | `backend/src/execution/presentation/tasks.py:124–131` | **Orphan `schedule_blocks` khi Abandoned Sweeper trả task về Backlog:** Taskiq job cập nhật trực tiếp cột trên `TaskORM` (`scheduled_date = None`, `status = TODO`) nhưng **không gọi `sync_task_lifecycle_to_blocks`**, bỏ lại `schedule_blocks` mồ côi ở trạng thái `PLANNED`. |
| **BUG-W4-04** | **MEDIUM** | `backend/src/account/domain/models/availability.py:170–207` | **Thiếu kiểm tra chồng lấn ca Mode B xuyên ngày (`end_day_offset = 1`):** `WeeklySchedule.validate_invariants` duyệt từng ngày độc lập nên bỏ lọt trường hợp slot tối ngày `d` (vd `23:00–02:00 +1`) chồng lên slot sáng sớm ngày `d+1` (`01:00–03:00`). *(Lỗ hổng này trùng khớp đúng với lỗ hổng đã phản biện trên SRS ở Đợt 2!)* |
| **BUG-W4-05** | **MEDIUM** | `backend/src/execution/domain/models/study_session.py:326,366–382,418–424` | **Thiếu cận trên `actual_minutes` & thiếu `max_length` cho Takeaway:** Khi client gửi `actual_minutes`, server nhận `max(self.actual_minutes, int(actual_minutes))` **mà không kiểm tra `<= elapsed_minutes`** (cho phép giả mạo thời gian học vượt thời gian thực); `NoteType.TAKEAWAY` không có giới hạn độ dài tối đa (chỉ `SCRATCHPAD` có 10.000 ký tự). |
| **BUG-W4-06** | **MEDIUM** | `frontend/src/app/features/dashboard/dashboard.component.html:21–62`; `dashboard.service.ts:339–344` | **Dashboard thiếu Loading Skeleton & nuốt lỗi API:** Khi đang tải lần đầu (`isLoading()`), template không render skeleton nên nháy nhầm `<app-dashboard-empty-state>`; `catchError` nuốt lỗi API thành `EMPTY_DASHBOARD_SUMMARY` mà không lưu error state hay nút Thử lại. |

### 4.2. Các Sai lệch Hành vi & Hợp đồng Quan trọng giữa Docs và Code (`CON-W4-01..07`)

| Mã | Mức độ | Tài liệu vs Mã nguồn (`path:line`) | Chi tiết phân xử trung lập |
|---|---|---|---|
| **CON-W4-01** | **High** | `docs/database/schema.sql` vs `backend/alembic/versions/0018_add_user_notification_preferences.py` & `user_orm.py:57–67` | **`schema.sql` đang cũ hơn migration `0018` đúng 1 cột:** `schema.sql` được dump ở commit `861ac96` (`0017`), nên **thiếu cột `users.notification_preferences`** (JSONB). 35 bảng còn lại khớp 100% giữa ORM và `schema.sql`. |
| **CON-W4-02** | **High** | SRS `FR-ADAPT-002` (`UC-23`) vs `proposal_management_use_cases.py:2653–2715` | **Overdue Recovery (`UC-23`) chạy thuần Deterministic (0 AI quota, không trừ weekly budget):** SRS mô tả AI Overdue Replan gọi LLM, trừ 1 AI quota và trừ `weekly_reschedule_budget`; nhưng code dùng `generate_uuid7()` làm `reservation_id` giả, **không gọi LLM, không trừ quota, không trừ `weekly_reschedule_budget`** (chỉ manual reschedule mới trừ budget). Về kỹ thuật hướng deterministic rất hợp lý (nhanh, 0 chi phí, 0 hallucination), nhưng **SRS và Code đang nói ngược nhau**. |
| **CON-W4-03** | **High** | SRS `FR-PLAN-002/005` vs `spatio_temporal_engine.py:2363,3363–3367` & `config.py:224` | **Tham số Schedule Resilience chết (`dead params`) & Tier 3 Judge tắt mặc định:** Trong code, `buffer_minutes_per_week` bị bỏ qua tường minh (`_ = (buffer_minutes_per_week, include_weekly_buffers)` tại `L3367`), `recovery_window_days` & `stability_weight` chỉ lưu DB không đưa vào solver, không có luật 48h cứng (chỉ dùng `end_buffer_ratio=0.12`, `max_consecutive_study_days=5`, `is_protected`). Đồng thời **`enable_tier3_judge = False` mặc định** (`config.py:224`). |
| **CON-W4-04** | **High** | SRS `FR-REPORT-001` vs `EVAL-03` vs `execution_dashboard_adapter.py:371–400` vs `weekly_execution_metrics_adapter.py:149–153` | **2 công thức Plan Adherence Rate song song trong code:** Dashboard/Analytics tính theo **Ngày/Ngày** (có tính cả Standard `PARTIAL_COMPLETED`), còn Weekly AI Review tính theo **Task/Task** (`completed_tasks / planned_tasks`). |
| **CON-W4-05** | **Medium** | UC Specs `UC-ACC-01` & Class Diagram `PasswordResetToken` vs `otp_repository.py:112–189` & `register_otp_use_case.py:43–220` | **Phân xử Auth & `PasswordResetToken`:** Đăng ký dùng **Hard OTP-before-persist** trên Redis (không có cột `email_verified`, không có Soft Verification như UC Specs). `PasswordResetToken` lưu **100% trên Redis** (`otp:reset_password` + `password_reset_token`, 0 bảng PostgreSQL — cần đổi stereotype trong Class Diagram thành transient/Redis object thay vì Persistent Entity). Ngoài ra `LoginResponseSchema` vẫn trả `access_token` trong JSON body bên cạnh HttpOnly cookie. |
| **CON-W4-06** | **Medium** | `AGENTS.md §4` & `§9` vs Frontend (`constant/api.constant.ts:18`, 5 model files, templates, Dark Mode) | **4 điểm lệch chuẩn Frontend:** (1) Hardcode **`GOOGLE_CLIENT_ID`** trong `frontend/src/app/constant/api.constant.ts:18` (file trùng vai trò với `core/constants/api-endpoints.ts`); (2) **5 file model viết tay** không import `schema.d.ts` (`auth.interface.ts`, `auth.model.ts`, `user.model.ts`, `dashboard.model.ts`, `api-response.model.ts`) + **2 `$any()`** trong workspace templates; (3) **Rò mã nội bộ SRS/DB lên UI người dùng cuối** (`UC-07/08/09/12/22/23/28`, `BUSR-02/04/06`, `reschedule_count`, `estimated_effort`, `Immutable Knowledge Graph`); (4) **160 dòng màu sáng cứng thiếu `dark:` override** (nhiều nhất: `availability-config` 72 dòng, `dashboard` 49 dòng, `roadmaps` 24 dòng). |
| **CON-W4-07** | **Low** | SRS `FR-GOAL-003` vs `knowledge_source_use_cases.py:107–202` | **Không giới hạn số lượng file/URL tối đa trên mỗi Goal** (chỉ giới hạn `20 MB`/file, `5 MB`/URL, zip-bomb DOCX, dedup hash và rate-limit upload). |

---

## 5. Thử nghiệm Mô phỏng Hội đồng Đối chiếu 5 Điểm Ngẫu nhiên (TC2.1 Mức 5 & Mục 6)

Rubric TC2.1 Mức 5 chấm tiêu chí: **"Tỉ lệ sơ đồ khớp mã nguồn (đối chiếu 5 điểm ngẫu nhiên): Mức 3 ≥ 60%, Mức 4 ≥ 80%, Mức 5 = 100%"**. Dưới đây là kết quả mô phỏng nếu Hội đồng chọn ngẫu nhiên 5 điểm cốt lõi ngay hôm nay:

| # | Điểm chọn ngẫu nhiên | Tài liệu / Sơ đồ nói gì? | Mã nguồn thực tế là gì? | Kết quả đối chiếu |
|---:|---|---|---|---|
| **1** | **Bảng & Lớp `MilestoneProof` (Prove Mode)** | Data Dictionary/DBML/Class Diagram: 17 cột (`proof_verdict`, `mistake_taxonomy_json`, `corrective_task_id`, `roadmap_id`, `avg_self_confidence`). | `milestone_proof_orm.py` & `schema.sql`: 11 cột (`questions`, `answers`, `confidence`, `score`, `status`, `corrective_action`, `submitted_at`). | **KHÔNG KHỚP (0%)** |
| **2** | **Module Google Calendar Sync & WebCal** | `system-architecture.md` & C4 Component: thuộc **`execution` BC**, endpoint `/api/v1/calendar/webcal/{token}.ics`; `FR-CALENDAR-002` không có OAuth Outbound. | `account/presentation/calendar_router.py`: thuộc **`account` BC**, endpoint `/api/v1/feeds/{token}.ics` & `/api/v1/account/calendar/*`, có đầy đủ OAuth Outbound Push + Webhook. | **KHÔNG KHỚP (0%)** |
| **3** | **Bảng `PaymentTransaction` & Multi-gateway Billing** | Docs DB/ADR/SRS: chỉ `PayOS/VNPay`, 12–13 cột, 5 trạng thái. | `user_orm.py` & `billing_router.py`: **27 cột** (thêm 14 cột + `MOMO` + `REFUNDED` + `FREE_BETA` + Admin Reconcile). | **LỆCH NẶNG (~45%)** |
| **4** | **Entity `PasswordResetToken` & `Notification`** | Class Diagram có entity `PasswordResetToken` nhưng không có `Notification`; ERD/SRS có 35 bảng (không có `notifications`). | `PasswordResetToken` nằm trên **Redis** (0 bảng DB); bảng #36 `notifications` & cột `users.notification_preferences` có thật trên DB + FE. | **KHÔNG KHỚP (0%)** |
| **5** | **Luồng `ScheduleProposal (DRAFT) → Apply → OfficialSchedule` + `Domino Shift`** | SRS/C4/ADR-009: AI chỉ tạo DRAFT, Apply mới ghi OfficialSchedule với lock, Domino Shift không tăng `reschedule_count`. | `proposal_management_use_cases.py` & `domino_shift_orchestrator.py`: **Khớp 100% bất biến lõi** (chỉ lệch tham số phụ `buffer_minutes_per_week` dead param & Tier 3 tắt mặc định). | **KHỚP (~85–90%)** |

> [!WARNING]
> **Kết luận Mô phỏng TC2.1 & TC2.2:**
> - **Tỉ lệ khớp sơ đồ ↔ mã nguồn hiện tại chỉ đạt ~35–50%** (dưới cả ngưỡng Mức 3 `≥ 60%`) — **không phải vì code yếu, mà vì code đã tiến hóa vượt rất xa so với bộ tài liệu thiết kế từ ngày `09/11`**.
> - **Độ hoàn thiện sản phẩm (TC2.2):** Hệ thống cốt lõi đã hoàn thiện rất cao (~85–90% chức năng chính chạy E2E thật, kiến trúc & bảo mật rất bài bản), nhưng còn 5 chức năng ghi trong SRS chưa có BE/FE (GDPR Delete, AI Micro-Stepping, Reset Ritual, What-if, Admin UC-26) và 6 bug logic thật (đặc biệt `BUG-W4-01` Google Calendar self-blocking & `BUG-W4-02` Overdue timezone).

---

## 6. Tổng hợp Thiếu hụt Rubric Đợt 4 (`GAP-W4-*`)

| Mã Gap | Mức ưu tiên | Tiêu chí liên quan | Mô tả cụ thể |
|---|---|---|---|
| **GAP-W4-01** | **P0 (Blocker)** | **TC2.1 (khớp 100% mã nguồn)** | Mô phỏng 5 điểm ngẫu nhiên hiện chỉ khớp ~35–50%; `schema.sql` thiếu cột `users.notification_preferences` (`0018`); các bảng `milestone_proofs`, `learner_concept_masteries`, `learner_memory_items`, `payment_transactions` và Calendar BC lệch mạnh với toàn bộ docs/sơ đồ. |
| **GAP-W4-02** | **P0 (Blocker)** | **TC2.2 (0 lỗi demo & chức năng cam kết)** | 3 bug runtime nghiêm trọng trong Backend: `BUG-W4-01` (Google Calendar tự self-blocking), `BUG-W4-02` (Overdue Sweeper trễ 1 ngày do UTC vs ICT), `BUG-W4-03` (Abandoned Sweeper để lại `schedule_blocks` mồ côi). |
| **GAP-W4-03** | **P1 (High)** | **TC2.2 (100% chức năng cam kết)** | 5 tính năng được ghi trong SRS/UC Specs nhưng chưa có BE+FE: GDPR Delete Account (`FR-PROFILE-002`), AI Micro-Stepping (`UC-EXEC-05`), Reset Ritual API (`UC-24`), What-if Planning, Admin User/Quota Management (`UC-26`). Cần quyết định rõ: triển khai bổ sung HOẶC chốt lại phạm vi Bước 3 loại trừ minh bạch khỏi bản cam kết. |
| **GAP-W4-04** | **P1 (High)** | **TC2.1 & TC5 (Hành vi docs ↔ code)** | Hòa giải các điểm code chạy khác SRS: Overdue Recovery deterministic (0 AI quota, không trừ budget), `buffer_minutes_per_week` dead param, Tier 3 Judge tắt mặc định, 2 công thức Plan Adherence song song, thiếu sweeper 24h `pending_takeaway`, Hard OTP thay Soft Email Verification. |
| **GAP-W4-05** | **P2 (Medium)** | **TC2.2 (UX/Responsive/Dark Mode) & TC2.4** | Sửa `BUG-W4-04..06` (Mode B overnight overlap, `actual_minutes` upper bound, Dashboard loading/error state); gỡ hardcode `GOOGLE_CLIENT_ID` ở `constant/api.constant.ts:18`; dọn mã nội bộ `UC-xx`/`BUSR-xx`/`reschedule_count` khỏi UI người dùng; bổ sung `dark:` cho 160 dòng sáng cứng & hợp nhất 5 file model viết tay sang `schema.d.ts`. |

---

## 7. Wave Gate 4 — Xác nhận trước khi sang Đợt 5

Đợt 4 đã hoàn tất đối chiếu sâu 100% mã nguồn Backend & Frontend với tài liệu thiết kế/đặc tả. Ở **Đợt 5 (Kiểm chứng Thực thi Chất lượng, Kiểm thử, Bảo mật & Git — TC2.3, TC2.4, TC2.5)**, kế hoạch sẽ **chạy trực tiếp các lệnh read-only** để đo số liệu định lượng thực tế cho Bảng Metric Mục 5 Rubric:
- Backend: `ruff check`, `ruff format --check`, `mypy --strict src`, `lint-imports`, `pytest tests/unit tests/ai_evals` + đo **line/branch coverage thực tế** toàn `backend/src/` (và kiểm tra trạng thái `tests/integration` 40 files).
- API Contract & Frontend: `scripts/check-api-contract.sh`, `pnpm exec ng lint`, `pnpm exec ng test --watch=false`, `pnpm exec ng build --configuration production`.
- Code Duplication, Quét Secret (working tree + 214 commits lịch sử Git), Phân tích Git/PR Governance (`gh pr list`, % tuần có commit), kiểm tra **TC2.3 (AI Usage Log — Gate G3/G4)** và kiểm kê các tầng kiểm thử / Test Plan (TC2.5 — Gate G5).

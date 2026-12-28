# FocusFlow — Từ điển Dữ liệu, Ma trận Ràng buộc & Ma trận Chỉ mục (Database Schema Governance)

## Thông tin Hồ sơ Kỹ thuật
* **Dự án:** FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI (FocusFlow Learning Intelligence Harness)
* **Phiên bản:** v3.5 — Chuẩn Quản trị Lược đồ Cơ sở Dữ liệu Đầy đủ 40 Bảng 3NF/BCNF kết hợp Controlled JSONB Value Objects + `pgvector` (40 Physical Tables Schema Governance Baseline — 4 Bounded Contexts + Shared Kernel: 15 / 10 / 5 / 4 / 6)
* **Migration head:** `0028_drop_notification_prefs`
* **Hệ quản trị CSDL:** PostgreSQL 16+ (`pgvector` extension enabled)
* **Tiêu chuẩn kỹ thuật:** ISO/IEC 9075:2023 (SQL Standard), ISO/IEC/IEEE 29148:2018 (Requirements Engineering)
* **Căn cứ đánh giá học thuật:** Khung Rubric Đồ án Tốt nghiệp CNTT — Tiêu chí TC2.1 & TC2.3 (Mức 5)
* **Tài liệu nguồn chân lý liên kết:**
  * Tập lệnh DDL: [`docs/database/schema.sql`](schema.sql)
  * Thiết kế CSDL Chi tiết: [`docs/database/database-schema-design.md`](database-schema-design.md)
  * Quyết định Kiến trúc CSDL: [`docs/decisions/ADR-007-database-schema-and-persistence.md`](../decisions/ADR-007-database-schema-and-persistence.md)
  * Đặc tả Yêu cầu SRS v1.3: [`docs/srs/srs.md`](../srs/srs.md)
  * Sơ đồ Lớp UML: [`docs/uml/05-domain/domain-class-core.drawio`](../uml/05-domain/domain-class-core.drawio) \| [`docs/uml/05-domain/domain-model.md`](../uml/05-domain/domain-model.md)
  * Sơ đồ CSDL DBML: [`docs/database/schema.dbml`](schema.dbml)

---

## 1. Nguyên tắc Cốt lõi & Quy ước Định danh Toàn hệ thống

> [!IMPORTANT]
> **20 Quyết định Kiến trúc & Quy chuẩn Cơ sở Dữ liệu FocusFlow v3.5 (40 Bảng 3NF/BCNF + `pgvector`):**
> 1. **Hệ quản trị CSDL & Extension `pgvector`:** PostgreSQL 16 vận hành tối ưu hóa trên container Docker Compose, kết nối qua `SQLAlchemy 2.0 Async + asyncpg`, kích hoạt `CREATE EXTENSION IF NOT EXISTS vector;` phục vụ Hybrid RAG (`tsvector` GIN + `vector(768)` HNSW) ngay trong cùng cụm CSDL quan hệ mà không cần thêm container Vector DB riêng.
> 2. **Chiến lược Khóa chính:** UUIDv7 (RFC 9562, 128-bit Time-Ordered Monotonic) sinh tại tầng Backend FastAPI (`uuid_utils`/`uuid6`), Fallback tại CSDL `DEFAULT gen_random_uuid()` loại bỏ phân mảnh B-Tree và chống tấn công đoán ID (riêng `processed_events` dùng khóa chính kép `(event_id, handler_name)`, `learning_concepts` dùng `concept_id VARCHAR(120)` và `concept_prerequisites` dùng `(source_concept_id, prerequisite_concept_id)`).
> 3. **Phân rã theo 4 Bounded Contexts + Shared Kernel (`15 / 10 / 5 / 4 / 6` = 40 Bảng):**
>    - **`account` (15 bảng):** `users`, `learner_profiles`, `webcal_tokens`, `calendar_connections`, `availabilities`, `availability_slots`, `ai_quotas`, `ai_quota_reservations`, `ai_usage_logs`, `payment_transactions`, `learner_memory_items`, `learner_concept_masteries`, `notifications`, `billing_plan_versions`, `user_consents`.
>    - **`planning` (10 bảng):** `goals`, `roadmaps`, `milestones`, `official_schedules`, `schedule_proposals`, `learning_concepts`, `concept_prerequisites`, `knowledge_sources`, `knowledge_chunks`, `schedule_blocks`.
>    - **`execution` (5 bảng):** `tasks`, `task_dependencies`, `study_sessions`, `session_tasks`, `study_notes`.
>    - **`evaluation` (4 bảng):** `pause_records`, `ai_reviews`, `schedule_change_logs`, `milestone_proofs`.
>    - **`shared_kernel` (6 bảng):** `outbox_events`, `processed_events`, `workflow_runs`, `workflow_step_executions`, `ai_provider_configs`, `audit_logs`.
> 4. **Quy tắc Modular Monolith & Controlled JSONB Value Objects:** Giữ nguyên Foreign Key vật lý ở tầng PostgreSQL 16 để đảm bảo toàn vẹn dữ liệu 3NF/BCNF kết hợp Controlled JSONB Value Objects có ràng buộc `CHECK` kiểm định miền giá trị (`daily_quotas`, `learning_resources_json`, `mistake_taxonomy_json`), nhưng cấm ORM JOIN chéo Bounded Context trong mã nguồn (chỉ giao tiếp qua `public_api.py` và `outbox_events`).
> 5. **Cô lập Đa người dùng (Multi-tenant):** Sử dụng Single Surrogate FK chuẩn, `user_id` hiện diện tại các bảng gốc, kiểm soát ủy quyền sở hữu tại Application Service Layer.
> 6. **Quản trị AI Quota 2 Pha ACID & Mô hình Cấu hình được:** Tách biệt `ai_quotas` (hạn ngạch hiện tại kèm `reserved_calls`), `ai_quota_reservations` (sổ cái giữ chỗ 2 pha `RESERVED -> COMMITTED/RELEASED/EXPIRED` với TTL động **120–360 giây**), và `ai_usage_logs` (nhật ký kiểm toán chi tiết với `model_name` là mô hình đã xử lý, 12 loại nghiệp vụ gồm `'KNOWLEDGE_INGESTION'` và `'WHAT_IF_SIMULATION'`).
> 7. **Trí nhớ Người học Cấu trúc hóa (Structured Learner Memory 4×3) & Skill Mastery:** Bảng `learner_memory_items` chuẩn hóa 4 danh mục (`PROFILE`, `BEHAVIORAL`, `KNOWLEDGE`, `INTERACTION`) × 3 mức nhận thức (`EXPLICIT`, `OBSERVED`, `INFERRED`) kèm điểm tin cậy và xác nhận của người học; bảng `learner_concept_masteries` theo dõi điểm thành thạo (`0..1`) và lịch ôn tập thông minh (`next_review_at`).
> 8. **Knowledge Engine & Hybrid RAG:** Bảng `knowledge_sources` quản lý tài liệu (`PDF`, `DOCX`, `TXT`, `URL`) với kiểm duyệt SSRF và `content_hash` SHA-256; bảng `knowledge_chunks` lưu từng phân đoạn kèm `search_vector TSVECTOR` (GIN) và `embedding vector(768)` (HNSW).
> 9. **Tách biệt Nỗ lực Ước tính (`tasks.estimated_minutes`) và Khối Lịch Học Thực thi (`schedule_blocks`):** Cột `tasks.estimated_minutes` đại diện cho nỗ lực ước tính bởi AI (`estimated_effort`), trong khi `schedule_blocks.scheduled_duration_minutes` đại diện cho thời lượng phân bổ của từng buổi học (`STUDY`, `BUFFER`, `REVISION`, `RECOVERY`) và ánh xạ `external_calendar_event_id` với Google Calendar.
> 10. **Chính sách Lịch Học Chống Đứt Gãy (Resilience Policy) & Mô phỏng What-If:** Bảng `official_schedules` bổ sung `buffer_minutes_per_week`, `recovery_window_days`, `daily_workload_cap_minutes`, `stability_weight`; bảng `schedule_proposals` hỗ trợ `'WHAT_IF_SIMULATION'` và `'SCHEDULE_ONLY_REOPTIMIZE'`.
> 11. **Phiên học Pomodoro, MVS, Heartbeat 60s & Daily Learning Check-in:** Bảng `study_sessions` bổ sung 3 cột khảo sát nhanh cuối phiên (`checkin_time_sufficiency`, `checkin_perceived_difficulty`, `checkin_focus_level`).
> 12. **Phản tư Tuần (Weekly Reflection) & Mistake Intelligence:** Bảng `ai_reviews` bổ sung `user_reflection_payload JSONB`; bảng `milestone_proofs` bổ sung `mistake_taxonomy_json JSONB` phân loại lỗi sai vào 4 nhóm (`MISSING_FOUNDATION`, `CONCEPT_MISCONCEPTION`, `PROCESS_ERROR`, `LACK_OF_PRACTICE`).
> 13. **Điều phối Workflow Bền vững (Durable Workflow Orchestration):** Hai bảng `workflow_runs` và `workflow_step_executions` trong `shared_kernel` lưu vết trạng thái thực thi và điểm dừng Human-in-the-Loop cho 5 Workflow cốt lõi.
> 14. **Tách biệt Nghiêm ngặt `AI Execution Run` và `Learning Event`:** Nhật ký vận hành AI (`workflow_runs`, `workflow_step_executions`, `ai_usage_logs`) tách biệt hoàn toàn khỏi sự kiện học tập của người học (`study_sessions`, `study_notes`, `milestone_proofs`, `schedule_change_logs`).
> 15. **Transactional Outbox & Idempotent Consumer:** Bảng `outbox_events` và `processed_events` đảm bảo 0% mất sự kiện và 0% xử lý trùng lặp trên **Taskiq Worker (Redis Streams)**.
> 16. **Quản lý Thời gian, Trigger & Chỉ mục:** `TIMESTAMPTZ` (UTC) cho mọi mốc thời gian; hàm trigger `fn_set_updated_at()` tự động cập nhật `updated_at` trên **27 bảng** có trigger này; **79 chỉ mục chuyên biệt** (B-Tree, Partial Unique, GIN, HNSW).

### 1.1. Bảng Ánh xạ 11 Khái niệm Logic của FocusFlow Learning Intelligence Harness sang 40 Bảng Vật lý

| STT | Khái niệm Logic (Learning Intelligence Harness) | Bảng Vật lý Ánh xạ (`schema.sql`) | Bounded Context | Lý giải Chuẩn hóa 3NF/BCNF & Tách biệt Ngữ nghĩa |
| :---: | :--- | :--- | :---: | :--- |
| **1** | **AI Execution Run** | `workflow_runs`, `ai_usage_logs`, `ai_quota_reservations` | `shared_kernel`, `account` | Lưu vết phiên chạy điều phối AI, giữ chỗ hạn ngạch 2 pha và chi phí token/độ trễ của LLM. **Tách biệt 100% khỏi `Learning Event`** để dữ liệu vận hành AI không làm nhiễu phân tích hành vi học tập. |
| **2** | **Workflow Step Execution** | `workflow_step_executions` | `shared_kernel` | Quan hệ 1:N chuẩn 3NF với `workflow_runs`, lưu checkpoint đầu vào/đầu ra và liên kết `ai_usage_log_id` của từng bước trong Workflow. |
| **3** | **Knowledge Source** | `knowledge_sources`, `learning_concepts`, `concept_prerequisites` | `planning` | Quản lý tài liệu đầu vào (`PDF`, `DOCX`, `TXT`, `URL` kèm `content_hash` SHA-256) và đồ thị khái niệm học thuật chuẩn hóa. |
| **4** | **Knowledge Chunk** | `knowledge_chunks` | `planning` | Quan hệ 1:N chuẩn 3NF với `knowledge_sources` (`UNIQUE (source_id, chunk_index)`), tích hợp `search_vector TSVECTOR` (GIN) và `embedding vector(768)` (HNSW). |
| **5** | **Learning Event** | `study_sessions`, `session_tasks`, `study_notes`, `milestone_proofs`, `schedule_change_logs` | `execution`, `evaluation` | Ghi nhận bằng chứng học tập thực tế của người học: phiên Pomodoro + Daily Check-in, ghi chép Takeaway, bài kiểm chứng năng lực + `mistake_taxonomy_json`, và biến động lịch. **Tuyệt đối không trộn với `AI Execution Run`.** |
| **6** | **Learner Profile** | `users`, `learner_profiles`, `learner_concept_masteries` | `account` | Quản lý định danh, các chỉ số SRL tổng hợp 1:1 (`learner_profiles`), và mức độ thành thạo từng khái niệm 1:N (`learner_concept_masteries`). |
| **7** | **Learner Feature Snapshot** | `learner_memory_items` | `account` | Chuẩn hóa 3NF/BCNF cho các nhận định trí nhớ người học theo **4 Categories × 3 Epistemic Levels** (`UNIQUE (user_id, memory_key)`). |
| **8** | **Availability Snapshot** | `availabilities`, `availability_slots` | `account` | Cấu hình quỹ thời gian rảnh Mode A (`availabilities.daily_quotas`) và các khung giờ rảnh kèm mức năng lượng Mode B chuẩn 3NF (`availability_slots`). |
| **9** | **Schedule Revision** | `official_schedules`, `schedule_proposals`, `pause_records` | `planning`, `evaluation` | Quản lý lịch chính thức đóng băng kèm chính sách chống đứt gãy (`official_schedules`), bản nháp What-If (`schedule_proposals`) và lịch sử tạm dừng (`pause_records`). |
| **10** | **Calendar Event Mapping** | `schedule_blocks`, `calendar_connections`, `webcal_tokens` | `planning`, `account` | Bảng `schedule_blocks` phân bổ các khối lịch thực thi (`STUDY`, `BUFFER`, `REVISION`, `RECOVERY`) và ánh xạ `external_calendar_event_id` sang Google Calendar (`calendar_connections`). |
| **11** | **Weekly Review** | `ai_reviews` | `evaluation` | Báo cáo đánh giá định kỳ kết hợp chỉ số định lượng (`quantitative_summary`), phản tư chủ quan của người học (`user_reflection_payload`) và khuyến nghị thích ứng từ AI. |

---

## 2. Từ điển Dữ liệu Toàn diện (Data Dictionary - 40 Bảng Vật lý)

---

### PHẦN A — BOUNDED CONTEXT 1: `account` (15 BẢNG)

#### 2.1. Bảng `users` (Tài khoản, Phân quyền RBAC & Gói dịch vụ)
* **Mục đích:** Quản lý danh tính người dùng, phân quyền, gói dịch vụ, trạng thái khóa tài khoản và múi giờ cục bộ.
* **Ánh xạ yêu cầu:** `FR-AUTH-001`, `FR-ADM-002`, `BUSR-01`, `BUSR-11`, `OS-02`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `email` | `VARCHAR(255)` | No | — | UQ | Email đăng nhập, duy nhất không phân biệt hoa thường. |
| `password_hash` | `VARCHAR(255)` | No | — | — | Mật khẩu băm Argon2id. |
| `full_name` | `VARCHAR(100)` | No | — | — | Họ tên hiển thị. |
| `timezone` | `VARCHAR(50)` | No | `'Asia/Ho_Chi_Minh'` | — | Múi giờ IANA, căn cứ để tính “hôm nay”. |
| `role` | `VARCHAR(20)` | No | `'LEARNER'` | — | Vai trò: LEARNER, ADMIN. |
| `tier` | `VARCHAR(20)` | No | `'FREE'` | — | Gói dịch vụ: FREE, PREMIUM. |
| `is_locked` | `BOOLEAN` | No | `false` | — | Tài khoản bị quản trị viên khóa. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `premium_expires_at` | `TIMESTAMPTZ` | Yes | — | — | Hạn gói Premium. |
| `learner_memory_enabled` | `BOOLEAN` | No | `true` | — | Cho phép dùng bộ nhớ người học để cá nhân hóa. |
| `analytics_consent_enabled` | `BOOLEAN` | No | `false` | — | Đồng ý phân tích sử dụng. |
| `processing_restricted` | `BOOLEAN` | No | `false` | — | Yêu cầu hạn chế xử lý dữ liệu. |
| `age_verified_16_plus` | `BOOLEAN` | No | `false` | — | Đã xác nhận đủ 16 tuổi. |
| `privacy_policy_version` | `VARCHAR(32)` | Yes | — | — | Phiên bản chính sách đã đồng ý. |
| `deleted_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm xóa, ẩn danh tài khoản. |

**Ràng buộc:**
* `chk_users_role`: `CHECK (role IN ('LEARNER', 'ADMIN'))`
* `chk_users_tier`: `CHECK (tier IN ('FREE', 'PREMIUM'))`

#### 2.2. Bảng `learner_profiles` (Hồ sơ Năng lực Người học - Zimmerman SRL)
* **Mục đích:** Quan hệ 1:1 với `users`, lưu trữ thói quen và độ dốc nhận thức được tổng hợp bất đồng bộ qua Taskiq Worker.
* **Ánh xạ yêu cầu:** `FR-PROFILE-001` (Learner Profile Memory - Zimmerman Self-Regulated Learning).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users`, UQ | Người dùng sở hữu bản ghi. |
| `optimal_focus_duration_mins` | `INTEGER` | No | `25` | — | Thời lượng tập trung phù hợp (phút). |
| `peak_productivity_slots` | `JSONB` | No | `'["MORNING", "EVENING"]'` | — | Khung giờ có tỷ lệ hoàn thành cao. |
| `estimation_bias_factor` | `NUMERIC(4,2)` | No | `1.00` | — | Tỷ lệ thời gian thực tế trên ước lượng. |
| `weekly_completion_rate` | `NUMERIC(5,2)` | No | `0.00` | — | Tỷ lệ hoàn thành trong tuần (%). |
| `total_completed_sessions` | `INTEGER` | No | `0` | — | Tổng số phiên hoàn thành. |
| `is_cold_start` | `BOOLEAN` | No | `true` | — | Chưa đủ dữ liệu, dưới 3 phiên hoàn thành. |
| `last_aggregated_at` | `TIMESTAMPTZ` | Yes | `now()` | — | Thời điểm Taskiq Worker chạy tổng hợp chỉ số gần nhất. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_learner_profiles_bias`: `CHECK ((estimation_bias_factor >= 0.50) AND (estimation_bias_factor <= 2.00))`
* `chk_learner_profiles_duration`: `CHECK ((optimal_focus_duration_mins >= 15) AND (optimal_focus_duration_mins <= 120))`
* `chk_learner_profiles_rate`: `CHECK ((weekly_completion_rate >= 0.00) AND (weekly_completion_rate <= 100.00))`
* `chk_learner_profiles_sessions`: `CHECK (total_completed_sessions >= 0)`

#### 2.3. Bảng `webcal_tokens` (Bảo mật Đồng bộ Lịch 1 Chiều WebCal Feed .ics)
* **Mục đích:** Lưu trữ bản băm SHA-256 của token đồng bộ lịch 1 chiều (`.ics`) phục vụ người học đăng ký feed lịch cá nhân vào Apple/Google/Outlook Calendar mà không cần cấp quyền OAuth.
* **Ánh xạ yêu cầu:** `FR-CALENDAR-002`, `FR-CALENDAR-003`, `BUSR-08`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users`, UQ | Người dùng sở hữu bản ghi. |
| `token_hash` | `VARCHAR(64)` | No | — | UQ | Bản băm SHA-256 của token 32 byte ngẫu nhiên. |
| `oauth_refresh_token_encrypted` | `TEXT` | Yes | — | — | Cột dự phòng, token mã hóa Fernet. |
| `external_calendar_id` | `VARCHAR(255)` | Yes | — | — | Cột dự phòng, mã lịch ngoài. |
| `is_active` | `BOOLEAN` | No | `true` | — | Trạng thái hiệu lực; chuyển sang FALSE khi người học thu hồi token. |
| `last_used_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm ứng dụng lịch ngoại vi đồng bộ feed gần nhất. |
| `rotated_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm đặt lại token gần nhất. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_webcal_tokens_hash`: `CHECK (token_hash ~ '^[0-9a-f]{64}$')`

#### 2.4. Bảng `calendar_connections` (Kết nối Lịch Ngoại vi 2 Chiều OAuth - Chuẩn hóa 3NF/BCNF)
* **Mục đích:** Kết nối OAuth hai chiều với Google Calendar.
* **Ánh xạ yêu cầu:** `SRS §12`, `FR-CALENDAR-002`, `FR-CALENDAR-003`, `OS-05`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users`, UQ (kép) | Người dùng sở hữu bản ghi. |
| `provider` | `VARCHAR(30)` | No | `'GOOGLE'` | UQ (kép) | Nhà cung cấp lịch; mã nguồn hiện chỉ có Google: GOOGLE, OUTLOOK. |
| `external_calendar_id` | `VARCHAR(255)` | No | `'primary'` | — | Lịch đích, mặc định primary. |
| `oauth_refresh_token_encrypted` | `TEXT` | No | — | — | Refresh token OAuth mã hóa Fernet. |
| `sync_status` | `VARCHAR(20)` | No | `'ACTIVE'` | — | Trạng thái đồng bộ lịch: ACTIVE, REVOKED, ERROR. |
| `sync_token` | `TEXT` | Yes | — | — | syncToken của Google cho lần đồng bộ gia tăng kế tiếp. |
| `channel_id` | `VARCHAR(255)` | Yes | — | — | Mã kênh nhận thông báo đẩy. |
| `resource_id` | `VARCHAR(255)` | Yes | — | — | Mã tài nguyên Google gắn với kênh. |
| `channel_token_hash` | `VARCHAR(64)` | Yes | — | — | Bản băm token xác thực kênh. |
| `channel_expiration` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm kênh hết hạn, tác vụ nền gia hạn trước. |
| `source_calendars_json` | `JSONB` | No | `'["primary"]'` | — | Các lịch nguồn dùng để đọc giờ bận. |
| `sync_metadata_json` | `JSONB` | No | `'{}'` | — | Dữ liệu phụ của quá trình đồng bộ. |
| `last_synced_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm đồng bộ 2 chiều thành công gần nhất. |
| `error_detail` | `TEXT` | Yes | — | — | Chi tiết thông báo lỗi nếu đồng bộ thất bại. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_calendar_connections_provider`: `CHECK (provider IN ('GOOGLE', 'OUTLOOK'))`
* `chk_calendar_connections_status`: `CHECK (sync_status IN ('ACTIVE', 'REVOKED', 'ERROR'))`
* `uq_calendar_connections_user_provider`: `UNIQUE (user_id, provider)`

#### 2.5. Bảng `availabilities` (Cấu hình Quỹ Thời gian Rảnh Tổng thể)
* **Mục đích:** Cấu hình thời gian rảnh gốc của người dùng (Mode A quỹ giờ/ngày hoặc Mode B khung giờ cố định).
* **Ánh xạ yêu cầu:** `FR-AVAIL-001..002`, `BUSR-03..04`, `OS-06`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users`, UQ | Người dùng sở hữu bản ghi. |
| `mode` | `VARCHAR(20)` | No | `'MODE_A'` | — | Chế độ khai báo: MODE_A, MODE_B. |
| `calendar_integration_mode` | `VARCHAR(20)` | No | `'NONE'` | — | Mức tích hợp lịch ngoài: NONE, EXPORT_ICS, CONNECTED. |
| `daily_quotas` | `JSONB` | No | `'{}'` | — | Số giờ học từng ngày trong tuần, dùng cho Mode A. |
| `min_session_minutes` | `INTEGER` | No | `30` | — | Thời lượng phiên học tối thiểu khả thi. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_availabilities_cal_mode`: `CHECK (calendar_integration_mode IN ('NONE', 'EXPORT_ICS', 'CONNECTED'))`
* `chk_availabilities_min_session`: `CHECK ((min_session_minutes >= 15) AND (min_session_minutes <= 120))`
* `chk_availabilities_mode`: `CHECK (mode IN ('MODE_A', 'MODE_B'))`

#### 2.6. Bảng `availability_slots` (Khung Giờ Rảnh & Mức Năng Lượng Chi tiết - Chuẩn hóa 3NF)
* **Mục đích:** Lưu trữ chuẩn hóa từng khung giờ rảnh trong tuần kèm mức năng lượng `energy_level`, ánh xạ trực tiếp sang Value Objects `WeeklySchedule` & `TimeSlot` tại tầng Repository.
* **Ánh xạ yêu cầu:** `FR-AVAIL-002`, `BUSR-03`, `BUSR-04`, Mentor §7.2 (Energy-Aware Planning).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `availability_id` | `UUID` | No | — | FK → `availabilities` | Khóa ngoại tới cấu hình rảnh cha. |
| `day_of_week` | `SMALLINT` | No | — | — | Ngày trong tuần, 0 là Thứ Hai. |
| `start_time` | `TIME` | No | — | — | Giờ bắt đầu khung thời gian rảnh. |
| `end_time` | `TIME` | No | — | — | Giờ kết thúc khung thời gian rảnh. |
| `end_day_offset` | `SMALLINT` | No | `'0'` | — | 1 nếu khung kéo qua nửa đêm: 0, 1. |
| `slot_type` | `VARCHAR(20)` | No | `'ALLOWED'` | — | Khung cho phép hoặc khung cố định: ALLOWED, FIXED. |
| `is_active` | `BOOLEAN` | No | `true` | — | Trạng thái bật/tắt của khung giờ rảnh này. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `energy_level` | `VARCHAR(10)` | No | `'MEDIUM'` | — | Mức năng lượng tự khai báo. |

**Ràng buộc:**
* `chk_avail_slots_day`: `CHECK ((day_of_week >= 0) AND (day_of_week <= 6))`
* `chk_avail_slots_energy`: `CHECK (energy_level IN ('LOW', 'MEDIUM', 'HIGH'))`
* `chk_avail_slots_offset`: `CHECK (end_day_offset IN (0, 1))`
* `chk_avail_slots_time`: `CHECK ((end_day_offset = 1) OR (end_time > start_time))`
* `chk_avail_slots_type`: `CHECK (slot_type IN ('ALLOWED', 'FIXED'))`

#### 2.7. Bảng `ai_quotas` (Hạn ngạch AI Chu kỳ Hiện tại - 2-Phase Quota Guard)
* **Mục đích:** Kiểm soát hạn ngạch số lượt gọi AI của người dùng trong một chu kỳ tháng kèm bộ đếm giữ chỗ 2 pha `reserved_calls`.
* **Ánh xạ yêu cầu:** `FR-QUOTA-001`, `BUSR-10`, `OS-02`, `ASR-02`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users`, UQ | Người dùng sở hữu bản ghi. |
| `monthly_limit` | `INTEGER` | No | `30` | — | Định mức gọi AI tối đa trong chu kỳ. |
| `used_calls` | `INTEGER` | No | `0` | — | Số lượt gọi AI đã thực thi và commit thành công trong chu kỳ. |
| `reserved_calls` | `INTEGER` | No | `0` | — | Số lượt gọi AI đang tạm giữ chỗ (RESERVED) chờ LLM phản hồi. |
| `tokens_consumed` | `BIGINT` | No | `'0'::bigint` | — | Tổng token tiêu thụ trong chu kỳ (kiểu BIGINT chống tràn số). |
| `cycle_start` | `TIMESTAMPTZ` | No | — | — | Thời điểm bắt đầu chu kỳ (đầu tháng). |
| `cycle_end` | `TIMESTAMPTZ` | No | — | — | Thời điểm kết thúc chu kỳ (cuối tháng). |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_ai_quotas_cycle`: `CHECK (cycle_end > cycle_start)`
* `chk_ai_quotas_limit`: `CHECK ((used_calls + reserved_calls) <= monthly_limit)`
* `chk_ai_quotas_monthly_limit`: `CHECK (monthly_limit > 0)`
* `chk_ai_quotas_reserved_calls`: `CHECK (reserved_calls >= 0)`
* `chk_ai_quotas_tokens`: `CHECK (tokens_consumed >= 0)`
* `chk_ai_quotas_used_calls`: `CHECK (used_calls >= 0)`

#### 2.8. Bảng `ai_quota_reservations` (Sổ cái Giữ chỗ Hạn ngạch AI 2 Pha)
* **Mục đích:** Theo dõi từng giao dịch giữ chỗ hạn ngạch AI 2 pha (`Reserve -> Commit / Release / Expired`), giúp Taskiq `QuotaSweeper` tự động thu hồi các lượt giữ chỗ bị treo khi tiến trình gọi LLM gặp sự cố.
* **Ánh xạ yêu cầu:** `FR-QUOTA-001`, `BUSR-10`, `ASR-02`, Sequence Diagram `SD3` & `SD9`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `quota_id` | `UUID` | No | — | FK → `ai_quotas` | Khóa ngoại tham chiếu bản ghi hạn ngạch gốc. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `operation_type` | `VARCHAR(50)` | No | — | — | Loại thao tác yêu cầu giữ chỗ (ví dụ: ROADMAP_GENERATION, SCHEDULE_PROPOSAL, KNOWLEDGE_INGESTION). |
| `status` | `VARCHAR(20)` | No | `'RESERVED'` | — | Trạng thái vòng đời của bản ghi giữ chỗ: RESERVED, COMMITTED, RELEASED, EXPIRED. |
| `tokens_reserved` | `INTEGER` | No | `0` | — | Số lượng token tạm ước tính/giữ chỗ. |
| `expires_at` | `TIMESTAMPTZ` | No | — | — | Thời điểm hết hạn giữ chỗ (mặc định created_at + 5 phút (300 giây)). |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `resolved_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm chốt Pha 2 (COMMITTED, RELEASED hoặc EXPIRED). |

**Ràng buộc:**
* `chk_ai_quota_res_resolved`: `CHECK (((status = 'RESERVED') AND (resolved_at IS NULL)) OR ((status <> 'RESERVED') AND (resolved_at IS NOT NULL)))`
* `chk_ai_quota_res_status`: `CHECK (status IN ('RESERVED', 'COMMITTED', 'RELEASED', 'EXPIRED'))`
* `chk_ai_quota_res_tokens`: `CHECK (tokens_reserved >= 0)`

#### 2.9. Bảng `ai_usage_logs` (Nhật ký Gọi Dịch vụ AI Chi tiết)
* **Mục đích:** Nhật ký từng lượt gọi LLM: nghiệp vụ, token, độ trễ, chi phí, kết quả.
* **Ánh xạ yêu cầu:** `FR-QUOTA-001`, `FR-ADM-003`, `NFR-SEC-003`, `BUSR-10`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `action_type` | `VARCHAR(50)` | No | — | — | Nghiệp vụ gọi AI: ROADMAP_GENERATION, SCHEDULE_PROPOSAL, AI_REVIEW_WEEKLY, AI_REVIEW_MILESTONE, MILESTONE_BREAKDOWN, CHAT_ASSISTANT, KNOWLEDGE_INGESTION, WHAT_IF_SIMULATION, OVERDUE_RECOVERY, RESET_RITUAL, CONTINUOUS_LEARNING, GOAL_CLARIFICATION. |
| `model_name` | `VARCHAR(100)` | No | `'gpt-4o-mini'` | — | Mô hình đã xử lý. |
| `prompt_tokens` | `INTEGER` | No | `0` | — | Số lượng token đầu vào (prompt). |
| `completion_tokens` | `INTEGER` | No | `0` | — | Số lượng token đầu ra (completion). |
| `total_tokens` | `INTEGER` | No | `0` | — | Tổng số token tiêu thụ của lượt gọi. |
| `latency_ms` | `INTEGER` | No | `0` | — | Thời gian phản hồi tính bằng mili-giây. |
| `status` | `VARCHAR(20)` | No | `'SUCCESS'` | — | Kết quả gọi: 'SUCCESS', 'FAILED', 'RATE_LIMITED', 'TIMEOUT'. |
| `error_message` | `TEXT` | Yes | — | — | Chi tiết thông báo lỗi nếu gọi thất bại. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `estimated_cost_usd` | `NUMERIC(12,6)` | No | `'0'` | — | Chi phí ước tính tính bằng USD dựa trên định mức giá token của model. |
| `error_code` | `VARCHAR(80)` | Yes | — | — | Mã lỗi đã chuẩn hóa. |
| `idempotency_key` | `VARCHAR(255)` | Yes | — | — | Khóa lũy đẳng của từng lượt thử. |
| `audit_metadata` | `JSONB` | Yes | — | — | Dữ liệu kiểm toán chi phí: mô hình yêu cầu và thực tế, phiên bản giá, mức đầy đủ của số liệu. |

**Ràng buộc:**
* `chk_ai_usage_logs_action`: `CHECK (action_type IN ('ROADMAP_GENERATION', 'SCHEDULE_PROPOSAL', 'AI_REVIEW_WEEKLY', 'AI_REVIEW_MILESTONE', 'MILESTONE_BREAKDOWN', 'CHAT_ASSISTANT', 'KNOWLEDGE_INGESTION', 'WHAT_IF_SIMULATION', 'OVERDUE_RECOVERY', 'CONTINUOUS_LEARNING', 'GOAL_CLARIFICATION', 'RESET_RITUAL'))`
* `chk_ai_usage_logs_latency`: `CHECK (latency_ms >= 0)`
* `chk_ai_usage_logs_status`: `CHECK (status IN ('SUCCESS', 'FAILED', 'RATE_LIMITED', 'TIMEOUT'))`
* `chk_ai_usage_logs_tokens`: `CHECK ((prompt_tokens >= 0) AND (completion_tokens >= 0) AND (total_tokens >= 0))`

#### 2.10. Bảng `payment_transactions` (Giao dịch Thanh toán Nâng cấp Gói)
* **Mục đích:** Lưu trữ đơn hàng và kết quả đối soát Webhook `HMAC-SHA256` khi người học nâng cấp lên gói `PREMIUM` qua `PaymentGatewayPort`.
* **Ánh xạ yêu cầu:** `FR-QUOTA-002`, `UC-04`, `UC-05`, `UC-27`, `ASR-06`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `transaction_ref` | `VARCHAR(100)` | No | — | UQ | Mã đơn hàng duy nhất. |
| `gateway_provider` | `VARCHAR(20)` | No | `'PAYOS'` | — | Cổng thanh toán; mã nguồn hiện chỉ có PayOS: PAYOS, MOMO, VNPAY. |
| `amount_vnd` | `INTEGER` | No | — | — | Số tiền thanh toán tính bằng Đồng Việt Nam. |
| `currency` | `VARCHAR(10)` | No | `'VND'` | — | Đơn vị tiền tệ thanh toán. |
| `status` | `VARCHAR(20)` | No | `'PENDING'` | — | Trạng thái vòng đời của giao dịch: PENDING, PAID, FAILED, CANCELLED, EXPIRED. |
| `qr_code_url` | `TEXT` | Yes | — | — | Liên kết ảnh QR. |
| `webhook_signature_verified` | `BOOLEAN` | No | `false` | — | Cờ xác nhận chữ ký số Webhook HMAC-SHA256 đã được kiểm tra hợp lệ. |
| `paid_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm thanh toán thành công. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `payment_method` | `VARCHAR(20)` | No | `'VIETQR'` | — | Phương thức thanh toán: VIETQR, MOMO, VNPAY. |
| `plan_code` | `VARCHAR(32)` | No | `'PREMIUM_MONTHLY'` | — | Mã gói: PREMIUM_MONTHLY, PREMIUM_YEARLY. |
| `expires_at` | `TIMESTAMPTZ` | No | — | — | Hạn thanh toán, 15 phút sau khi tạo. |
| `checkout_url` | `TEXT` | Yes | — | — | Liên kết trang thanh toán. |
| `qr_code_data` | `TEXT` | Yes | — | — | Chuỗi dữ liệu VietQR. |
| `provider_order_id` | `VARCHAR(100)` | Yes | — | — | Mã đơn phía cổng. |
| `provider_txn_id` | `VARCHAR(100)` | Yes | — | — | Mã giao dịch phía cổng. |
| `payment_instructions` | `JSONB` | Yes | — | — | Thông tin chuyển khoản hiển thị cho người học. |
| `failure_reason` | `VARCHAR(255)` | Yes | — | — | Lý do thất bại. |
| `late_payment_reconciled` | `BOOLEAN` | No | `false` | — | Đã ghi nhận thanh toán đến muộn. |
| `manual_reconciled` | `BOOLEAN` | No | `false` | — | Đã xác nhận thủ công. |
| `bank_ref_code` | `VARCHAR(100)` | Yes | — | — | Mã tham chiếu ngân hàng khi xác nhận thủ công. |
| `reconciliation_reason` | `TEXT` | Yes | — | — | Lý do xác nhận thủ công. |
| `reconciled_by_admin_id` | `UUID` | Yes | — | FK → `users` | Quản trị viên thực hiện. |
| `reconciled_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm đối soát. |
| `plan_snapshot` | `JSONB` | Yes | — | — | Ảnh chụp giá và quyền lợi lúc tạo đơn. |

**Ràng buộc:**
* `chk_payment_transactions_amount`: `CHECK (amount_vnd > 0)`
* `chk_payment_transactions_method`: `CHECK (payment_method IN ('VIETQR', 'MOMO', 'VNPAY'))`
* `chk_payment_transactions_paid_at`: `CHECK (((status = 'PAID') AND (paid_at IS NOT NULL)) OR ((status <> 'PAID') AND (paid_at IS NULL)))`
* `chk_payment_transactions_plan_code`: `CHECK (plan_code IN ('PREMIUM_MONTHLY', 'PREMIUM_YEARLY'))`
* `chk_payment_transactions_provider`: `CHECK (gateway_provider IN ('PAYOS', 'MOMO', 'VNPAY'))`
* `chk_payment_transactions_status`: `CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'EXPIRED'))`

#### 2.11. Bảng `learner_memory_items` (Trí nhớ Người học Cấu trúc hóa 4×3)
* **Mục đích:** Mục ghi nhớ về người học theo 4 nhóm và 3 mức nhận thức, kèm độ tin cậy và xác nhận.
* **Ánh xạ yêu cầu:** `FR-PROFILE-001`, FocusFlow Learning Intelligence Harness (`Learner Feature Snapshot`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users`, UQ (kép) | Người dùng sở hữu bản ghi. |
| `memory_key` | `VARCHAR(160)` | No | — | UQ (kép) | Khóa nhận định, duy nhất theo người dùng. |
| `value` | `JSONB` | No | — | — | Nội dung nhận định. |
| `category` | `VARCHAR(30)` | No | — | — | Nhóm: PROFILE, BEHAVIORAL, KNOWLEDGE, INTERACTION. |
| `epistemic_level` | `VARCHAR(20)` | No | — | — | Mức nhận thức: EXPLICIT, OBSERVED, INFERRED. |
| `confidence` | `DOUBLE PRECISION` | No | — | — | Độ tin cậy từ 0 đến 1. |
| `sample_size` | `INTEGER` | No | `0` | — | Số lượng phiên học/sự kiện làm cơ sở thống kê cho nhận định. |
| `evidence` | `JSONB` | No | `'[]'` | — | Bằng chứng làm cơ sở cho nhận định. |
| `observation_started_at` | `TIMESTAMPTZ` | Yes | — | — | Bắt đầu khoảng quan sát. |
| `observation_ended_at` | `TIMESTAMPTZ` | Yes | — | — | Kết thúc khoảng quan sát. |
| `status` | `VARCHAR(20)` | No | `'PENDING'` | — | Trạng thái xác nhận của người học: PENDING, CONFIRMED, REJECTED. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_learner_memory_confidence`: `CHECK ((confidence >= 0) AND (confidence <= 1))`
* `chk_learner_memory_epistemic`: `CHECK (epistemic_level IN ('EXPLICIT', 'OBSERVED', 'INFERRED'))`
* `chk_learner_memory_sample_size`: `CHECK (sample_size >= 0)`
* `chk_learner_memory_status`: `CHECK (status IN ('PENDING', 'CONFIRMED', 'REJECTED'))`
* `uq_learner_memory_user_key`: `UNIQUE (user_id, memory_key)`

#### 2.12. Bảng `learner_concept_masteries` (Theo dõi Thành thạo Khái niệm & Ôn tập Thông minh)
* **Mục đích:** Mức thành thạo từng khái niệm qua nhiều lộ trình và lịch ôn.
* **Ánh xạ yêu cầu:** `FR-PROFILE-001`, `FR-EVAL-004`, FocusFlow Learning Intelligence Harness (`Skill Mastery & Intelligent Revision`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users`, UQ (kép) | Người dùng sở hữu bản ghi. |
| `concept_key` | `VARCHAR(160)` | No | — | UQ (kép) | Khóa khái niệm. |
| `mastery_score` | `NUMERIC(5,4)` | No | — | — | Điểm thành thạo từ 0 đến 1. |
| `evidence_count` | `INTEGER` | No | — | — | Số lượng bằng chứng (Takeaway, Prove Mode) đã đóng góp vào điểm thành thạo. |
| `last_evidence_type` | `VARCHAR(40)` | No | — | — | Loại bằng chứng gần nhất. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `mastery_level` | `VARCHAR(16)` | No | `'NOVICE'` | — | Cấp độ thành thạo hiện tại: NOVICE, DEVELOPING, PROFICIENT, MASTERED. |
| `next_review_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm nên ôn lại. |
| `review_interval_days` | `INTEGER` | No | `0` | — | Khoảng cách ôn hiện tại (ngày). |
| `consecutive_passes` | `INTEGER` | No | `0` | — | Số lần đạt liên tiếp. |
| `mistake_pattern_summary` | `JSONB` | No | `'{}'` | — | Tóm tắt các mẫu lỗi sai thường gặp của người học trên khái niệm này. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |

**Ràng buộc:**
* `chk_learner_mastery_evidence`: `CHECK (evidence_count > 0)`
* `chk_learner_mastery_level`: `CHECK (mastery_level IN ('NOVICE', 'DEVELOPING', 'PROFICIENT', 'MASTERED'))`
* `chk_learner_mastery_mistakes_object`: `CHECK (jsonb_typeof(mistake_pattern_summary) = 'object')`
* `chk_learner_mastery_review_interval`: `CHECK ((review_interval_days >= 0) AND (consecutive_passes >= 0))`
* `chk_learner_mastery_score`: `CHECK ((mastery_score >= 0) AND (mastery_score <= 1))`
* `uq_learner_mastery_user_concept`: `UNIQUE (user_id, concept_key)`

#### 2.13. Bảng `notifications` (Trung tâm Thông báo)
* **Mục đích:** Thông báo trong ứng dụng của người học, sinh từ sự kiện miền.
* **Ánh xạ yêu cầu:** `UC-13`, `UC-15`, `UC-05`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `event_id` | `UUID` | Yes | — | — | Sự kiện nguồn, dùng để chống tạo trùng. |
| `notification_type` | `VARCHAR(64)` | No | — | — | Loại: OVERDUE_TASK, SCHEDULE_APPLIED, SESSION_COMPLETED, BILLING_UPGRADED, BILLING_DOWNGRADED. |
| `title` | `VARCHAR(200)` | No | — | — | Tiêu đề. |
| `content` | `TEXT` | No | — | — | Nội dung. |
| `resource_url` | `VARCHAR(255)` | Yes | — | — | Đường dẫn tới tài nguyên liên quan. |
| `is_read` | `BOOLEAN` | No | `false` | — | Đã đọc hay chưa. |
| `read_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm đọc. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

#### 2.14. Bảng `billing_plan_versions` (Phiên bản Danh mục Gói)
* **Mục đích:** Các phiên bản danh mục gói và giá do quản trị viên cấu hình.
* **Ánh xạ yêu cầu:** `UC-04`, `UC-27`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `version` | `INTEGER` | No | `nextval('billing_plan_versions_version_seq'::regclass)` | PK | Số phiên bản, khóa chính. |
| `catalog` | `JSONB` | No | — | — | Danh mục gói: giá, thời hạn, quyền lợi. |
| `updated_by` | `UUID` | No | — | — | Quản trị viên cập nhật. |
| `created_at` | `TIMESTAMPTZ` | No | — | — | Thời điểm tạo. |

**Ràng buộc:**
* `chk_billing_plan_version`: `CHECK (version > 0)`

#### 2.15. Bảng `user_consents` (Lịch sử Đồng ý Xử lý Dữ liệu)
* **Mục đích:** Lịch sử đồng ý xử lý dữ liệu, chỉ thêm mới.
* **Ánh xạ yêu cầu:** `NFR-SEC-004`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `purpose` | `VARCHAR(50)` | No | — | — | Mục đích xử lý dữ liệu: TERMS_AND_PRIVACY, AGE_CONFIRMATION_16_PLUS, ANALYTICS, AI_MEMORY_PERSONALIZATION, PROCESSING_RESTRICTION. |
| `granted` | `BOOLEAN` | No | — | — | Đồng ý hoặc rút lại. |
| `policy_version` | `VARCHAR(32)` | No | — | — | Phiên bản chính sách tại thời điểm chọn. |
| `source` | `VARCHAR(40)` | No | — | — | Nơi ghi nhận: REGISTER_FORM, GOOGLE_SSO, PRIVACY_SETTINGS, ACCOUNT_DELETED. |
| `ip_hash` | `VARCHAR(64)` | Yes | — | — | Bản băm địa chỉ IP. |
| `user_agent` | `VARCHAR(255)` | Yes | — | — | Trình duyệt khi ghi nhận. |
| `created_at` | `TIMESTAMPTZ` | No | — | — | Thời điểm tạo. |

**Ràng buộc:**
* `chk_user_consents_purpose`: `CHECK (purpose IN ('TERMS_AND_PRIVACY', 'AGE_CONFIRMATION_16_PLUS', 'ANALYTICS', 'AI_MEMORY_PERSONALIZATION', 'PROCESSING_RESTRICTION'))`
* `chk_user_consents_source`: `CHECK (source IN ('REGISTER_FORM', 'GOOGLE_SSO', 'PRIVACY_SETTINGS', 'ACCOUNT_DELETED'))`

---

### PHẦN B — BOUNDED CONTEXT 2: `planning` (10 BẢNG)

#### 2.16. Bảng `goals` (Mục tiêu Học tập)
* **Mục đích:** Lưu trữ mục tiêu học tập gốc của người học trước khi AI sinh lộ trình thích ứng.
* **Ánh xạ yêu cầu:** `FR-GOAL-001..002`, `NFR-SEC-003`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `title` | `TEXT` | No | — | — | Tên tiêu đề mục tiêu học tập. |
| `raw_description` | `TEXT` | No | — | — | Mô tả mong muốn, nền tảng và bối cảnh. |
| `target_date` | `DATE` | Yes | — | — | Hạn chót kỳ vọng hoàn thành mục tiêu. |
| `status` | `VARCHAR(20)` | No | `'ACTIVE'` | — | Trạng thái mục tiêu: ACTIVE, COMPLETED, ARCHIVED. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `prior_knowledge_level` | `VARCHAR(50)` | No | `'BEGINNER'` | — | Trình độ hiện tại. |
| `clarification_context` | `TEXT` | Yes | — | — | Ngữ cảnh làm rõ: dữ kiện, khoảng trống, giả định. |

**Ràng buộc:**
* `chk_goals_status`: `CHECK (status IN ('ACTIVE', 'COMPLETED', 'ARCHIVED'))`

#### 2.17. Bảng `roadmaps` (Lộ trình Tự học Thích ứng)
* **Mục đích:** Kế hoạch học tập tổng thể phân rã từ Goal, quản lý trạng thái vòng đời học tập, hạn mức dời lịch tuần (`weekly_reschedule_budget`) và phát hiện lộ trình bị bỏ quên (`DORMANT >= 7 ngày`).
* **Ánh xạ yêu cầu:** `FR-PLAN-001`, `BUSR-01`, Mentor §7.1, §8.4, §8.6.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `goal_id` | `UUID` | No | — | FK → `goals` | Mục tiêu nguồn. |
| `title` | `VARCHAR(255)` | No | — | — | Tên định danh của lộ trình học tập. |
| `description` | `TEXT` | Yes | — | — | Diễn giải phạm vi kiến thức và chuẩn đầu ra của lộ trình. |
| `status` | `VARCHAR(20)` | No | `'INITIALIZED'` | — | Vòng đời lộ trình: INITIALIZED, ACTIVE, PAUSED, COMPLETED, ARCHIVED. |
| `start_date` | `DATE` | Yes | — | — | Ngày bắt đầu thực thi lộ trình. |
| `target_date` | `DATE` | Yes | — | — | Ngày dự kiến hoàn tất toàn bộ lộ trình. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `weekly_reschedule_budget` | `SMALLINT` | No | `'3'` | — | Số lượt dời quá hạn tối đa mỗi tuần. |
| `weekly_reschedule_used` | `SMALLINT` | No | `'0'` | — | Số lượt dời task quá hạn đã dùng trong tuần hiện tại. |
| `budget_week_start` | `DATE` | Yes | — | — | Ngày bắt đầu tuần tính ngân sách dời lịch. |
| `last_study_activity_at` | `TIMESTAMPTZ` | Yes | — | — | Lần học hợp lệ gần nhất. |
| `reset_ritual_count` | `INTEGER` | No | `0` | — | Số lần khởi động lại sau gián đoạn (UC-ADAPT-04). |
| `planning_metadata` | `JSONB` | No | `'{}'` | — | Dữ liệu phụ của quá trình lập kế hoạch. |

**Ràng buộc:**
* `chk_roadmaps_dates`: `CHECK ((target_date IS NULL) OR (start_date IS NULL) OR (target_date >= start_date))`
* `chk_roadmaps_reset_count`: `CHECK (reset_ritual_count >= 0)`
* `chk_roadmaps_status`: `CHECK (status IN ('INITIALIZED', 'ACTIVE', 'PAUSED', 'COMPLETED', 'ARCHIVED'))`
* `chk_roadmaps_weekly_budget`: `CHECK ((weekly_reschedule_budget >= 0) AND (weekly_reschedule_used >= 0))`

#### 2.18. Bảng `milestones` (Mốc Kiến thức Tuần tự Cấp 1)
* **Mục đích:** Chia nhỏ lộ trình thành các chặng/mốc kiến thức tuần tự với cơ chế hoán đổi thứ tự và theo dõi trạng thái kiểm chứng Prove Mode.
* **Ánh xạ yêu cầu:** `FR-PLAN-002`, `BUSR-02`, Mentor §8.2.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps`, UQ (kép) | Lộ trình chứa mốc kiến thức này. |
| `sequence_order` | `INTEGER` | No | — | UQ (kép) | Thứ tự trong lộ trình. |
| `title` | `VARCHAR(255)` | No | — | — | Tiêu đề mốc kiến thức. |
| `description` | `TEXT` | Yes | — | — | Mô tả chi tiết nội dung kiến thức cần lĩnh hội. |
| `status` | `VARCHAR(20)` | No | `'PENDING'` | — | Trạng thái mốc: PENDING, APPROVED, IN_PROGRESS, COMPLETED. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `proof_status` | `VARCHAR(20)` | No | `'UNVERIFIED'` | — | Trạng thái kiểm chứng năng lực Prove Mode: UNVERIFIED, PENDING_REVIEW, PROVEN, NEEDS_REVIEW. |
| `learning_outcomes` | `JSONB` | No | `'[]'` | — | Kết quả học tập kỳ vọng. |
| `completion_criteria` | `TEXT` | Yes | — | — | Tiêu chí hoàn thành. |
| `estimated_effort_minutes` | `INTEGER` | No | `60` | — | Công sức ước lượng. |
| `required_concepts` | `JSONB` | No | `'[]'` | — | Khái niệm cần có. |
| `unverified_concepts` | `JSONB` | No | `'[]'` | — | Khái niệm chưa đối chiếu được với danh mục. |
| `prerequisite_milestone_ids` | `JSONB` | No | `'[]'` | — | Các cột mốc tiên quyết. |
| `phase_name` | `VARCHAR(120)` | Yes | — | — | Tên giai đoạn. |
| `phase_order` | `INTEGER` | Yes | — | — | Thứ tự giai đoạn. |

**Ràng buộc:**
* `chk_milestones_proof_status`: `CHECK (proof_status IN ('UNVERIFIED', 'PENDING_REVIEW', 'PROVEN', 'NEEDS_REVIEW'))`
* `chk_milestones_seq`: `CHECK (sequence_order >= 1)`
* `chk_milestones_status`: `CHECK (status IN ('PENDING', 'APPROVED', 'IN_PROGRESS', 'COMPLETED'))`
* `ck_milestones_phase_order_positive`: `CHECK ((phase_order IS NULL) OR (phase_order >= 1))`
* `uq_milestones_roadmap_seq`: `UNIQUE (roadmap_id, sequence_order) DEFERRABLE INITIALLY DEFERRED`

#### 2.19. Bảng `official_schedules` (Lịch trình Học tập Chính thức — Frozen Baseline & Resilience Policy)
* **Mục đích:** Đại diện cho lịch học tập chính thức đang kích hoạt; đóng băng chỉ số kế hoạch cơ sở (`total_sessions`, `total_planned_minutes`) cho KPI 3 và lưu trữ cấu hình chống đứt gãy lịch trình (**Resilience Policy**).
* **Ánh xạ yêu cầu:** `FR-PLAN-003`, `BUSR-02`, `BUSR-08`, `OS-03`, FocusFlow Learning Intelligence Harness (`Resilient Scheduling Policy`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps`, UQ | Lộ trình, mỗi lộ trình một lịch chính thức. |
| `total_sessions` | `INTEGER` | No | `0` | — | Tổng số phiên theo kế hoạch lúc áp dụng. |
| `total_planned_minutes` | `INTEGER` | No | `0` | — | Tổng số phút theo kế hoạch lúc áp dụng. |
| `activated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm người học kích hoạt lịch chính thức. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `buffer_minutes_per_week` | `INTEGER` | No | `60` | — | Phút dự phòng mỗi tuần. |
| `recovery_window_days` | `SMALLINT` | No | `'7'` | — | Cửa sổ phân bổ lại phần quá hạn (ngày). |
| `daily_workload_cap_minutes` | `INTEGER` | No | `180` | — | Trần phút học mỗi ngày. |
| `stability_weight` | `NUMERIC(4,3)` | No | `0.800` | — | Trọng số giữ nguyên lịch cũ khi tối ưu lại. |

**Ràng buộc:**
* `chk_official_schedules_minutes`: `CHECK (total_planned_minutes >= 0)`
* `chk_official_schedules_resilience`: `CHECK ((buffer_minutes_per_week >= 0) AND ((recovery_window_days >= 7) AND (recovery_window_days <= 14)) AND ((daily_workload_cap_minutes >= 30) AND (daily_workload_cap_minutes <= 840)) AND ((stability_weight >= 0) AND (stability_weight <= 1)))`
* `chk_official_schedules_sessions`: `CHECK (total_sessions >= 0)`

#### 2.20. Bảng `schedule_proposals` (Bản Đề xuất Lịch Xem trước & Mô phỏng What-If)
* **Mục đích:** Lưu trữ bản nháp đề xuất lịch xem trước từ AI/Scheduler sau khi vượt qua **3-Tier Hybrid Validation Gate**, hỗ trợ mô phỏng `'WHAT_IF_SIMULATION'`, tối ưu hóa lại lịch `'SCHEDULE_ONLY_REOPTIMIZE'`, và đo KPI AI Proposal Edit Rate.
* **Ánh xạ yêu cầu:** `FR-PLAN-005`, `BUSR-02` (Strict Apply Policy), `OS-03`, `ASR-04`, Mentor §7.3.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps` | Lộ trình được đề xuất lịch. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `proposal_data` | `JSONB` | No | — | — | Danh sách nhiệm vụ/khối lịch dự thảo và chỉ số đánh đổi. |
| `status` | `VARCHAR(20)` | No | `'DRAFT'` | — | Vòng đời đề xuất: DRAFT, APPLIED, DISCARDED. |
| `applied_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm người học bấm Apply để đưa vào lịch chính thức. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `proposal_type` | `VARCHAR(35)` | No | `'INITIAL_SCHEDULE'` | — | Loại đề xuất: khởi tạo, chỉ tối ưu lịch, phục hồi, ôn tập, thủ công, mô phỏng What-if, khởi động lại. |
| `original_proposal_data` | `JSONB` | No | `'{}'` | — | Bản gốc trước khi người học chỉnh, để đo tỷ lệ sửa. |
| `user_edit_count` | `INTEGER` | No | `0` | — | Số lần người học chỉnh sửa. |
| `pedagogical_warnings` | `JSONB` | No | `'[]'` | — | Góp ý sư phạm từ Tầng 3. |

**Ràng buộc:**
* `chk_schedule_proposals_data`: `CHECK (jsonb_typeof(proposal_data) = 'object')`
* `chk_schedule_proposals_edit_count`: `CHECK (user_edit_count >= 0)`
* `chk_schedule_proposals_original`: `CHECK (jsonb_typeof(original_proposal_data) = 'object')`
* `chk_schedule_proposals_status`: `CHECK (status IN ('DRAFT', 'APPLIED', 'DISCARDED'))`
* `chk_schedule_proposals_type`: `CHECK (proposal_type IN ('INITIAL_SCHEDULE', 'AI_RECOVERY', 'POST_FAILURE_RESET', 'SCHEDULE_ONLY_REOPTIMIZE', 'WHAT_IF_SIMULATION', 'REVISION_INSERT'))`
* `chk_schedule_proposals_warnings`: `CHECK (jsonb_typeof(pedagogical_warnings) = 'array')`

#### 2.21. Bảng `learning_concepts` (Cơ sở Tri thức Học thuật Đã Xác thực - Knowledge Base)
* **Mục đích:** Lưu trữ các khái niệm học thuật chuẩn hóa phục vụ tra cứu chỉ đọc (Read-only Tool Calling) cho AI Milestone Planner và làm Ground Truth kiểm chứng Takeaway ở Prove Mode.
* **Ánh xạ yêu cầu:** `FR-PLAN-004`, `ASR-04`, Mentor §8.2.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `concept_id` | `VARCHAR(120)` | No | — | PK | Định danh học thuật chuẩn (ví dụ: 'python.asyncio', 'sql.bcnf'). |
| `title` | `VARCHAR(255)` | No | — | — | Tiêu đề khái niệm kiến thức. |
| `summary` | `TEXT` | No | — | — | Tóm tắt lý thuyết cốt lõi của khái niệm. |
| `domain` | `VARCHAR(100)` | No | — | — | Lĩnh vực chuyên môn (ví dụ: 'Backend', 'Database', 'Machine Learning'). |
| `difficulty_level` | `VARCHAR(50)` | No | `'BEGINNER'` | — | Mức độ khó (BEGINNER, INTERMEDIATE, ADVANCED). |
| `estimated_effort_minutes` | `INTEGER` | No | `60` | — | Thời lượng ước tính trung bình để nắm vững khái niệm. |
| `keywords` | `JSONB` | No | `'[]'` | — | Danh sách từ khóa chuyên môn liên quan. |
| `learning_outcomes` | `JSONB` | No | `'[]'` | — | Chuẩn đầu ra nhận thức kỳ vọng (Bloom's Taxonomy). |
| `verification_status` | `VARCHAR(30)` | No | `'VERIFIED'` | — | Trạng thái thẩm định học thuật: VERIFIED, UNVERIFIED, DEPRECATED. |
| `version` | `VARCHAR(20)` | No | `'1.0.0'` | — | Phiên bản định dạng tri thức. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_learning_concepts_effort_positive`: `CHECK (estimated_effort_minutes > 0)`
* `chk_learning_concepts_verification_status`: `CHECK (verification_status IN ('VERIFIED', 'UNVERIFIED', 'DEPRECATED'))`

#### 2.22. Bảng `concept_prerequisites` (Quan hệ Tiên quyết Giữa các Khái niệm Tri thức)
* **Mục đích:** Lưu trữ đồ thị tiên quyết giữa các khái niệm học thuật, kiểm định không tự chu trình, cung cấp tri thức cho thuật toán sinh lộ trình.
* **Ánh xạ yêu cầu:** `FR-PLAN-004`, `ASR-04`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `source_concept_id` | `VARCHAR(120)` | No | — | FK → `learning_concepts`, PK | Khái niệm cần học. |
| `prerequisite_concept_id` | `VARCHAR(120)` | No | — | FK → `learning_concepts`, PK | Khái niệm bắt buộc biết trước. |
| `relation_type` | `VARCHAR(30)` | No | `'REQUIRES'` | — | Mức độ bắt buộc của quan hệ: REQUIRES, RECOMMENDED_BEFORE. |
| `rationale` | `TEXT` | No | `''` | — | Lý do sư phạm cần học trước. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |

**Ràng buộc:**
* `chk_concept_prerequisites_no_self_loop`: `CHECK (source_concept_id <> prerequisite_concept_id)`
* `chk_concept_prerequisites_relation_type`: `CHECK (relation_type IN ('REQUIRES', 'RECOMMENDED_BEFORE'))`
* `concept_prerequisites_pkey`: `PRIMARY KEY (source_concept_id, prerequisite_concept_id)`

#### 2.23. Bảng `knowledge_sources` (Nguồn Tài liệu Học tập Đầu vào — Knowledge Engine)
* **Mục đích:** Quản lý tài liệu (`PDF`, `DOCX`, `TXT`) và đường dẫn `URL` do người học tải lên/cung cấp cho một mục tiêu học tập, tích hợp kiểm duyệt chống SSRF, chống trùng lặp nội dung qua `content_hash` SHA-256 và lưu siêu dữ liệu nguồn gốc (`provenance_metadata`).
* **Ánh xạ yêu cầu:** `FR-PLAN-001`, `FR-PLAN-004`, FocusFlow Learning Intelligence Harness (`Knowledge Source`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users`, UQ (kép) | Người dùng sở hữu bản ghi. |
| `goal_id` | `UUID` | No | — | FK → `goals`, UQ (kép) | Mục tiêu dùng tài liệu này. |
| `source_type` | `VARCHAR(20)` | No | — | — | Định dạng nguồn: PDF, DOCX, TXT, URL. |
| `title` | `VARCHAR(255)` | No | — | — | Tên hiển thị của tài liệu hoặc trang web. |
| `source_uri` | `TEXT` | Yes | — | — | Nơi lưu tệp hoặc URL đã qua kiểm tra SSRF. |
| `content_hash` | `VARCHAR(64)` | No | — | UQ (kép) | SHA-256 của nội dung gốc. |
| `ingestion_status` | `VARCHAR(20)` | No | `'PENDING'` | — | Trạng thái xử lý bóc tách và lập chỉ mục tài liệu: PENDING, PROCESSING, INDEXED, FAILED, QUARANTINED. |
| `chunk_count` | `INTEGER` | No | `0` | — | Tổng số phân đoạn (knowledge_chunks) đã được bóc tách. |
| `provenance_metadata` | `JSONB` | No | `'{}'` | — | Thông tin nguồn gốc: số trang, kích thước, tên miền. |
| `error_detail` | `TEXT` | Yes | — | — | Chi tiết nguyên nhân nếu bóc tách thất bại hoặc bị cách ly (QUARANTINED). |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_knowledge_sources_chunks`: `CHECK (chunk_count >= 0)`
* `chk_knowledge_sources_hash`: `CHECK (content_hash ~ '^[0-9a-f]{64}$')`
* `chk_knowledge_sources_provenance`: `CHECK (jsonb_typeof(provenance_metadata) = 'object')`
* `chk_knowledge_sources_status`: `CHECK (ingestion_status IN ('PENDING', 'PROCESSING', 'INDEXED', 'FAILED', 'QUARANTINED'))`
* `chk_knowledge_sources_type`: `CHECK (source_type IN ('PDF', 'DOCX', 'TXT', 'URL'))`
* `uq_knowledge_sources_owner_hash`: `UNIQUE (user_id, goal_id, content_hash)`

#### 2.24. Bảng `knowledge_chunks` (Phân đoạn Tri thức RAG — `tsvector` + `pgvector`)
* **Mục đích:** Lưu trữ từng phân đoạn văn bản bóc tách từ `knowledge_sources`, phục vụ truy xuất lai Hybrid RAG kết hợp tìm kiếm toàn văn bản (`search_vector TSVECTOR` GIN) và tìm kiếm tương đồng ngữ nghĩa (`embedding vector(768)` HNSW).
* **Ánh xạ yêu cầu:** `FR-PLAN-004`, FocusFlow Learning Intelligence Harness (`Knowledge Chunk`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `source_id` | `UUID` | No | — | FK → `knowledge_sources`, UQ (kép) | Nguồn tài liệu cha. |
| `goal_id` | `UUID` | No | — | FK → `goals` | Mục tiêu học tập sở hữu phân đoạn. |
| `chunk_index` | `INTEGER` | No | — | UQ (kép) | Thứ tự phân đoạn trong tài liệu nguồn. |
| `section_title` | `VARCHAR(255)` | Yes | — | — | Tiêu đề chương/mục chứa phân đoạn văn bản. |
| `page_number` | `INTEGER` | Yes | — | — | Số trang trong tài liệu PDF/DOCX. |
| `content` | `TEXT` | No | — | — | Nội dung văn bản đã làm sạch của phân đoạn. |
| `token_count` | `INTEGER` | No | — | — | Số lượng token của phân đoạn. |
| `search_vector` | `TSVECTOR` | No | generated | — | Vector từ khóa phục vụ Full-Text Search qua chỉ mục GIN. |
| `embedding` | `vector(768)` | Yes | — | — | Vector nhúng ngữ nghĩa phục vụ truy xuất tương đồng Cosine qua chỉ mục HNSW. |
| `provenance_json` | `JSONB` | No | `'{}'` | — | Siêu dữ liệu trích dẫn bổ sung (offset ký tự, đoạn văn). |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |

**Ràng buộc:**
* `chk_knowledge_chunks_index`: `CHECK (chunk_index >= 0)`
* `chk_knowledge_chunks_page`: `CHECK ((page_number IS NULL) OR (page_number >= 1))`
* `chk_knowledge_chunks_provenance`: `CHECK (jsonb_typeof(provenance_json) = 'object')`
* `chk_knowledge_chunks_tokens`: `CHECK (token_count > 0)`
* `uq_knowledge_chunks_source_idx`: `UNIQUE (source_id, chunk_index)`

#### 2.25. Bảng `schedule_blocks` (Khối Lịch Học Thực thi & Ánh xạ Sự kiện Lịch Ngoại vi)
* **Mục đích:** Tách biệt hoàn toàn nỗ lực ước tính của một nhiệm vụ (`tasks.estimated_minutes` = `estimated_effort`, ví dụ 120 phút) với các khối thời gian thực tế được Bộ lập lịch tất định phân bổ vào lịch (`scheduled_duration_minutes`, ví dụ hai khối 60 phút), hỗ trợ các khối `STUDY`, `BUFFER`, `REVISION`, `RECOVERY` và lưu `external_calendar_event_id` để đồng bộ Google/Outlook Calendar.
* **Ánh xạ yêu cầu:** `FR-PLAN-003`, `FR-CALENDAR-002`, FocusFlow Learning Intelligence Harness (`Calendar Event Mapping` & `Resilient Scheduling`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps` | Lộ trình sở hữu khối lịch. |
| `official_schedule_id` | `UUID` | No | — | FK → `official_schedules` | Lịch chính thức chứa khối lịch này. |
| `task_id` | `UUID` | Yes | — | FK → `tasks` | Nhiệm vụ học tập được phân bổ vào khối này. |
| `sequence_in_task` | `SMALLINT` | No | `'1'` | — | Thứ tự buổi học của cùng một Task khi Task lớn được chia thành nhiều khối lịch. |
| `block_type` | `VARCHAR(20)` | No | `'STUDY'` | — | Phân loại khối lịch: Học chính thức (STUDY), Dự phòng (BUFFER), Ôn tập (REVISION), Phục hồi (RECOVERY). |
| `block_date` | `DATE` | No | — | — | Ngày diễn ra khối lịch học. |
| `start_time` | `TIMESTAMPTZ` | No | — | — | Thời điểm bắt đầu khối lịch. |
| `end_time` | `TIMESTAMPTZ` | No | — | — | Thời điểm kết thúc khối lịch. |
| `scheduled_duration_minutes` | `INTEGER` | No | — | — | Thời lượng phân bổ của khối lịch này tính bằng phút. |
| `is_protected` | `BOOLEAN` | No | `false` | — | Khối được giữ nguyên khi tối ưu lại. |
| `status` | `VARCHAR(20)` | No | `'PLANNED'` | — | Trạng thái thực thi của khối lịch: PLANNED, COMPLETED, MISSED, RESCHEDULED, CANCELLED. |
| `external_calendar_event_id` | `VARCHAR(255)` | Yes | — | — | Mã sự kiện trên Google Calendar. |
| `etag` | `VARCHAR(255)` | Yes | — | — | Phiên bản sự kiện phía Google. |
| `sync_status` | `VARCHAR(30)` | No | `'SYNCED'` | — | Trạng thái đồng bộ khối. |
| `last_synced_at` | `TIMESTAMPTZ` | Yes | — | — | Lần đồng bộ gần nhất. |
| `placement_rationale` | `TEXT` | Yes | — | — | Lý do đặt khối vào khung giờ này. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_schedule_blocks_duration`: `CHECK ((scheduled_duration_minutes >= 10) AND (scheduled_duration_minutes <= 240))`
* `chk_schedule_blocks_seq`: `CHECK (sequence_in_task >= 1)`
* `chk_schedule_blocks_status`: `CHECK (status IN ('PLANNED', 'COMPLETED', 'MISSED', 'RESCHEDULED', 'CANCELLED'))`
* `chk_schedule_blocks_time_order`: `CHECK (end_time > start_time)`
* `chk_schedule_blocks_type`: `CHECK (block_type IN ('STUDY', 'BUFFER', 'REVISION', 'RECOVERY'))`

---

### PHẦN C — BOUNDED CONTEXT 3: `execution` (5 BẢNG)

#### 2.26. Bảng `tasks` (Nhiệm vụ Học tập Chi tiết Cấp 2)
* **Mục đích:** Đầu việc học tập cụ thể, hỗ trợ chia nhỏ nhiệm vụ Micro-Stepping (`parent_task_id`), neo tri thức học thuật (`concept_id`) và lưu danh sách trích dẫn nguồn từ Knowledge Engine (`learning_resources_json`). **Lưu ý quan trọng:** Cột `estimated_minutes` biểu diễn nỗ lực ước tính bởi AI (`estimated_effort`), trong khi thời lượng phân bổ lịch của từng buổi học được quản lý tại `schedule_blocks.scheduled_duration_minutes`.
* **Ánh xạ yêu cầu:** `FR-TASK-001`, `FR-ADAPT-003`, `BUSR-06`, `BUSR-07`, `UC-13`, `UC-14`, `UC-23`, Mentor §8.2.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps` | Lộ trình chứa nhiệm vụ. |
| `milestone_id` | `UUID` | No | — | FK → `milestones` | Mốc kiến thức trực thuộc. |
| `official_schedule_id` | `UUID` | Yes | — | FK → `official_schedules` | Lịch chính thức phân bổ nhiệm vụ này. |
| `title` | `VARCHAR(255)` | No | — | — | Tên nhiệm vụ cụ thể. |
| `description` | `TEXT` | Yes | — | — | Hướng dẫn chi tiết hoặc mục tiêu đầu ra của nhiệm vụ. |
| `estimated_minutes` | `INTEGER` | No | — | — | Công sức ước lượng, 15–240 phút. |
| `scheduled_date` | `DATE` | Yes | — | — | Ngày học; để trống nghĩa là ở Backlog. |
| `scheduled_start` | `TIMESTAMPTZ` | Yes | — | — | Mốc thời gian bắt đầu xếp lịch. |
| `scheduled_end` | `TIMESTAMPTZ` | Yes | — | — | Mốc thời gian kết thúc xếp lịch. |
| `status` | `VARCHAR(20)` | No | `'TODO'` | — | Trạng thái nhiệm vụ: TODO, IN_PROGRESS, COMPLETED, CANCELLED. |
| `completed_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm đánh dấu hoàn thành nhiệm vụ. |
| `reschedule_count` | `INTEGER` | No | `0` | — | Số lần dời; từ 3 thì STALLED. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `parent_task_id` | `UUID` | Yes | — | FK → `tasks` | Nhiệm vụ gốc, có giá trị khi nhiệm vụ là bước nhỏ tạo từ UC-EXEC-06. |
| `concept_id` | `VARCHAR(120)` | Yes | — | FK → `learning_concepts` | Khái niệm liên quan. |
| `learning_resources_json` | `JSONB` | No | `'[]'` | — | Trích dẫn học liệu. |
| `task_kind` | `VARCHAR(16)` | No | `'LEARNING'` | — | Loại nhiệm vụ: học hoặc ôn tập: LEARNING, REVISION. |

**Ràng buộc:**
* `chk_tasks_completed_at`: `CHECK (((status = 'COMPLETED') AND (completed_at IS NOT NULL)) OR ((status <> 'COMPLETED') AND (completed_at IS NULL)))`
* `chk_tasks_estimated_minutes`: `CHECK ((estimated_minutes >= 15) AND (estimated_minutes <= 240))`
* `chk_tasks_reschedule_count`: `CHECK (reschedule_count >= 0)`
* `chk_tasks_resources_json`: `CHECK (jsonb_typeof(learning_resources_json) = 'array')`
* `chk_tasks_scheduled_time_order`: `CHECK (((scheduled_start IS NULL) AND (scheduled_end IS NULL)) OR ((scheduled_start IS NOT NULL) AND (scheduled_end IS NOT NULL) AND (scheduled_end > scheduled_start)))`
* `chk_tasks_status`: `CHECK (status IN ('TODO', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED'))`
* `chk_tasks_task_kind`: `CHECK (task_kind IN ('LEARNING', 'REVISION'))`

#### 2.27. Bảng `task_dependencies` (Quan hệ Tiên quyết Nhiệm vụ - DAG)
* **Mục đích:** Lưu trữ quan hệ phụ thuộc có hướng giữa các nhiệm vụ trong cùng lộ trình; kiểm định không chu trình bởi `DagCycleValidator`.
* **Ánh xạ yêu cầu:** `FR-TASK-003`, `ASR-04`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `predecessor_id` | `UUID` | No | — | FK → `tasks`, UQ (kép) | Nhiệm vụ phải xong trước. |
| `successor_id` | `UUID` | No | — | FK → `tasks`, UQ (kép) | Nhiệm vụ phụ thuộc. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps` | Lộ trình chung chứa cả 2 task. |
| `is_mandatory` | `BOOLEAN` | No | `true` | — | Bắt buộc xong trước hay chỉ khuyến nghị. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |

**Ràng buộc:**
* `chk_task_deps_not_self`: `CHECK (predecessor_id <> successor_id)`
* `uq_task_deps_pair`: `UNIQUE (predecessor_id, successor_id)`

#### 2.28. Bảng `study_sessions` (Phiên Thực thi Học tập Pomodoro / Stopwatch / MVS & Daily Check-in)
* **Mục đích:** Quản lý buổi học tập trung, hỗ trợ Minimum Viable Session (10–15 phút), ghi nhận thời gian thực học, tín hiệu duy trì Heartbeat ping 60s, quản lý cờ thiếu Takeaway và thu thập 3 chỉ số **Daily Learning Check-in** cuối phiên.
* **Ánh xạ yêu cầu:** `FR-SESSION-001..003`, `BUSR-09`, `OS-01`, `OS-07`, `ASR-05`, `UC-14`, `UC-15`, `UC-16`, Mentor §7.2.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps` | Lộ trình đang học. |
| `started_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm bắt đầu bấm giờ phiên học. |
| `ended_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm kết thúc phiên. |
| `planned_minutes` | `INTEGER` | No | — | — | Thời lượng dự kiến ban đầu. |
| `actual_minutes` | `INTEGER` | No | `0` | — | Số phút học thực tế. |
| `status` | `VARCHAR(20)` | No | `'IN_PROGRESS'` | — | Trạng thái phiên học: IN_PROGRESS, COMPLETED, PARTIAL_COMPLETED, CANCELLED. |
| `last_heartbeat_at` | `TIMESTAMPTZ` | No | `now()` | — | Tín hiệu duy trì gần nhất. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `session_mode` | `VARCHAR(15)` | No | `'STANDARD'` | — | Phiên chuẩn hoặc tối thiểu: STANDARD, MVS. |
| `pending_takeaway` | `BOOLEAN` | No | `false` | — | Còn thiếu đúc kết. |
| `checkin_time_sufficiency` | `VARCHAR(15)` | Yes | — | — | Check-in: đủ thời gian hay không. |
| `checkin_perceived_difficulty` | `SMALLINT` | Yes | — | — | Check-in: độ khó cảm nhận. |
| `checkin_focus_level` | `SMALLINT` | Yes | — | — | Check-in: mức tập trung. |

**Ràng buộc:**
* `chk_study_sessions_actual_min`: `CHECK (actual_minutes >= 0)`
* `chk_study_sessions_checkin_scores`: `CHECK (((checkin_perceived_difficulty IS NULL) OR ((checkin_perceived_difficulty >= 1) AND (checkin_perceived_difficulty <= 5))) AND ((checkin_focus_level IS NULL) OR ((checkin_focus_level >= 1) AND (checkin_focus_level <= 5))))`
* `chk_study_sessions_checkin_time`: `CHECK ((checkin_time_sufficiency IS NULL) OR (checkin_time_sufficiency IN ('TOO_SHORT', 'JUST_RIGHT', 'TOO_LONG')))`
* `chk_study_sessions_mode`: `CHECK (session_mode IN ('STANDARD', 'MVS'))`
* `chk_study_sessions_planned_min`: `CHECK (planned_minutes > 0)`
* `chk_study_sessions_status`: `CHECK (status IN ('IN_PROGRESS', 'COMPLETED', 'PARTIAL_COMPLETED', 'CANCELLED'))`
* `chk_study_sessions_status_ended`: `CHECK (((status = 'IN_PROGRESS') AND (ended_at IS NULL)) OR ((status <> 'IN_PROGRESS') AND (ended_at IS NOT NULL)))`
* `chk_study_sessions_times`: `CHECK ((ended_at IS NULL) OR (ended_at >= started_at))`

#### 2.29. Bảng `session_tasks` (Bảng Liên kết Nhiều - Nhiều giữa Phiên học và Nhiệm vụ)
* **Mục đích:** Cho phép một phiên học chọn nhiều task, hoặc một task chia nhỏ học trong nhiều phiên; bảo vệ lịch sử học tập với `ON DELETE RESTRICT` nội bộ Context `execution`.
* **Ánh xạ yêu cầu:** `FR-SESSION-002`, `BUSR-09`, `OS-01`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `session_id` | `UUID` | No | — | FK → `study_sessions`, UQ (kép) | Phiên học. |
| `task_id` | `UUID` | No | — | FK → `tasks`, UQ (kép) | Nhiệm vụ. |
| `allocated_minutes` | `INTEGER` | No | `0` | — | Số phút dự kiến phân bổ cho nhiệm vụ này trong phiên. |
| `actual_minutes` | `INTEGER` | No | `0` | — | Số phút thực học thực tế cho nhiệm vụ này trong phiên. |
| `status_after_session` | `VARCHAR(20)` | No | `'IN_PROGRESS'` | — | Trạng thái nhiệm vụ sau phiên: TODO, IN_PROGRESS, COMPLETED. |
| `notes` | `TEXT` | Yes | — | — | Ghi chú ngắn về tiến độ thực hiện nhiệm vụ trong phiên. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_session_tasks_actual`: `CHECK (actual_minutes >= 0)`
* `chk_session_tasks_allocated`: `CHECK (allocated_minutes >= 0)`
* `chk_session_tasks_status_after`: `CHECK (status_after_session IN ('TODO', 'IN_PROGRESS', 'COMPLETED'))`
* `uq_session_tasks_session_task`: `UNIQUE (session_id, task_id)`

#### 2.30. Bảng `study_notes` (Ghi chép Không gian Học tập & Thẩm định Bằng chứng Takeaway)
* **Mục đích:** Lưu trữ bản nháp tức thời (`SCRATCHPAD`), đúc kết cốt lõi (`TAKEAWAY`) và ghi chép tổng quát (`GENERAL`). Tích hợp thang đo tự tin (Confidence Calibration), điểm bằng chứng AI chấm và cơ chế chống ghi chú đối phó (Anti-Gaming).
* **Ánh xạ yêu cầu:** `FR-SESSION-002`, `NFR-SEC-003`, Mentor §8.2 & §8.3.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `session_id` | `UUID` | Yes | — | FK → `study_sessions`, UQ (kép) | Phiên học liên kết. |
| `task_id` | `UUID` | Yes | — | FK → `tasks` | Nhiệm vụ liên kết. |
| `note_type` | `VARCHAR(20)` | No | — | UQ (kép) | Phân loại ghi chú: SCRATCHPAD, TAKEAWAY, GENERAL. |
| `content` | `TEXT` | No | `''` | — | Nội dung; đúc kết từ 30 ký tự. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `self_confidence` | `SMALLINT` | Yes | — | — | Mức tự tin 1–5. |
| `ai_evidence_score` | `NUMERIC(4,2)` | Yes | — | — | Điểm chất lượng bằng chứng do AI chấm. |
| `alignment_flag` | `VARCHAR(20)` | No | `'UNCHECKED'` | — | Mức khớp của đúc kết với nội dung nhiệm vụ: UNCHECKED, ALIGNED, SUPERFICIAL, OFF_TOPIC, CONTRADICTORY. |
| `verification_status` | `VARCHAR(25)` | No | `'PENDING_PROVE'` | — | Trạng thái thẩm định Takeaway: 'PENDING_PROVE', 'VERIFIED', 'FLAGGED_SHALLOW', 'NEEDS_REVIEW'. |

**Ràng buộc:**
* `chk_study_notes_alignment`: `CHECK (alignment_flag IN ('UNCHECKED', 'ALIGNED', 'SUPERFICIAL', 'OFF_TOPIC', 'CONTRADICTORY'))`
* `chk_study_notes_confidence`: `CHECK ((self_confidence IS NULL) OR ((self_confidence >= 1) AND (self_confidence <= 5)))`
* `chk_study_notes_evidence`: `CHECK ((ai_evidence_score IS NULL) OR ((ai_evidence_score >= 1) AND (ai_evidence_score <= 5)))`
* `chk_study_notes_type`: `CHECK (note_type IN ('SCRATCHPAD', 'TAKEAWAY', 'GENERAL'))`
* `chk_study_notes_verification`: `CHECK (verification_status IN ('PENDING_PROVE', 'VERIFIED', 'FLAGGED_SHALLOW', 'NEEDS_REVIEW'))`
* `uq_study_notes_session_type`: `UNIQUE (session_id, note_type)`

---

### PHẦN D — BOUNDED CONTEXT 4: `evaluation` (4 BẢNG)

#### 2.31. Bảng `pause_records` (Lịch sử Tạm dừng Lộ trình & Tịnh tiến Domino Shift)
* **Mục đích:** Lưu trữ các đợt tạm dừng học tập và số ngày đã tịnh tiến dời lịch tự động của toàn bộ nhiệm vụ.
* **Ánh xạ yêu cầu:** `FR-PAUSE-001..002`, `BUSR-07`, `EVAL-03`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps` | Lộ trình được tạm dừng. |
| `pause_start_date` | `DATE` | No | — | — | Ngày bắt đầu tạm dừng. |
| `pause_end_date` | `DATE` | No | — | — | Ngày kết thúc tạm dừng. |
| `shifted_days` | `INTEGER` | No | — | — | Số ngày tạm dừng, tính cả hai đầu. |
| `reason` | `TEXT` | Yes | — | — | Lý do tạm dừng. |
| `status` | `VARCHAR(20)` | No | `'ACTIVE'` | — | Trạng thái đợt tạm dừng: ACTIVE, COMPLETED, CANCELLED. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_pause_records_dates`: `CHECK (pause_end_date >= pause_start_date)`
* `chk_pause_records_duration`: `CHECK (shifted_days = ((pause_end_date - pause_start_date) + 1))`
* `chk_pause_records_shifted`: `CHECK (shifted_days > 0)`
* `chk_pause_records_status`: `CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED'))`

#### 2.32. Bảng `ai_reviews` (Báo cáo Đánh giá Tiến độ, Phản tư Tuần & Khuyến nghị Thích ứng)
* **Mục đích:** Lưu trữ nhận xét định tính, bản chụp số liệu `QuantitativeMetrics` và nội dung **Weekly Reflection** (2–3 câu hỏi & câu trả lời phản tư chủ quan của người học) định kỳ tuần hoặc sau mỗi mốc kiến thức.
* **Ánh xạ yêu cầu:** `FR-REPORT-001..002`, `BUSR-12`, FocusFlow Learning Intelligence Harness (`Weekly Review`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps` | Lộ trình được đánh giá. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `milestone_id` | `UUID` | Yes | — | FK → `milestones` | Cột mốc được đánh giá, khi chu kỳ là MILESTONE. |
| `review_cycle` | `VARCHAR(20)` | No | — | — | Chu kỳ đánh giá: WEEKLY, MONTHLY, MILESTONE. |
| `period_start` | `DATE` | Yes | — | — | Ngày bắt đầu chu kỳ. |
| `period_end` | `DATE` | Yes | — | — | Ngày kết thúc chu kỳ. |
| `quantitative_summary` | `JSONB` | No | `'{}'` | — | Số liệu tất định của chu kỳ: phút học, số phiên, tuân thủ kế hoạch, quá hạn. |
| `strengths_feedback` | `TEXT` | No | — | — | Nhận xét điểm mạnh. |
| `bottlenecks_feedback` | `TEXT` | No | — | — | Nhận xét điểm nghẽn. |
| `action_recommendations` | `TEXT` | No | — | — | Đề xuất hành động. |
| `model_used` | `VARCHAR(100)` | No | — | — | Mô hình đã dùng để viết nhận xét. |
| `generated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo đánh giá. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |
| `user_reflection_payload` | `JSONB` | No | `'{}'` | — | Câu hỏi và câu trả lời phản tư. |
| `action_items` | `JSONB` | No | `'[]'` | — | Các cam kết cho kỳ tới. |
| `action_followup` | `JSONB` | No | `'[]'` | — | Kết quả theo dõi cam kết kỳ trước. |

**Ràng buộc:**
* `chk_ai_reviews_action_followup_array`: `CHECK (jsonb_typeof(action_followup) = 'array')`
* `chk_ai_reviews_action_items_array`: `CHECK (jsonb_typeof(action_items) = 'array')`
* `chk_ai_reviews_cycle`: `CHECK (review_cycle IN ('WEEKLY', 'MONTHLY', 'MILESTONE'))`
* `chk_ai_reviews_period_order`: `CHECK (((review_cycle = 'MILESTONE') AND (milestone_id IS NOT NULL) AND (period_start IS NULL) AND (period_end IS NULL)) OR ((review_cycle IN ('WEEKLY', 'MONTHLY') AND (milestone_id IS NULL) AND (period_start IS NOT NULL) AND (period_end IS NOT NULL) AND (period_end >= period_start))))`
* `chk_ai_reviews_quantitative_summary`: `CHECK (jsonb_typeof(quantitative_summary) = 'object')`
* `chk_ai_reviews_reflection`: `CHECK (jsonb_typeof(user_reflection_payload) = 'object')`

#### 2.33. Bảng `schedule_change_logs` (Nhật ký Kiểm toán Biến động Lịch học)
* **Mục đích:** Nhật ký các lần thay đổi lịch.
* **Ánh xạ yêu cầu:** `FR-ADAPT-001`, `BUSR-07`, `UC-13`, `UC-22`, `UC-23`, `UC-24`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `roadmap_id` | `UUID` | No | — | FK → `roadmaps` | Lộ trình có lịch bị thay đổi. |
| `schedule_id` | `UUID` | Yes | — | FK → `official_schedules` | Lịch chính thức bị tác động. |
| `task_id` | `UUID` | Yes | — | FK → `tasks` | Nhiệm vụ cụ thể bị tác động nếu dời đơn lẻ. |
| `trigger_type` | `VARCHAR(30)` | No | — | — | Nguồn gây thay đổi: DOMINO_SHIFT, MANUAL_EDIT, AI_REPLAN, CALENDAR_SYNC. |
| `reason` | `TEXT` | Yes | — | — | Lý do thay đổi lịch trình. |
| `affected_tasks_count` | `INTEGER` | No | `1` | — | Tổng số nhiệm vụ bị thay đổi ngày/giờ học trong đợt này. |
| `total_shifted_minutes` | `INTEGER` | No | `0` | — | Tổng số phút học bị dịch chuyển. |
| `diff_payload` | `JSONB` | No | `'{}'` | — | Trạng thái trước và sau thay đổi. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `disruption_category` | `VARCHAR(40)` | Yes | — | — | Nguyên nhân gián đoạn do người học hoặc hệ thống ghi. |
| `counts_toward_budget` | `BOOLEAN` | No | `true` | — | Có tính vào ngân sách dời lịch tuần hay không. |

**Ràng buộc:**
* `chk_sched_change_logs_affected`: `CHECK (affected_tasks_count >= 0)`
* `chk_sched_change_logs_minutes`: `CHECK (total_shifted_minutes >= 0)`
* `chk_sched_change_logs_payload`: `CHECK (jsonb_typeof(diff_payload) = 'object')`
* `chk_sched_change_logs_trigger`: `CHECK (trigger_type IN ('DOMINO_SHIFT', 'MANUAL_EDIT', 'AI_REPLAN', 'CALENDAR_SYNC'))`

#### 2.34. Bảng `milestone_proofs` (Bằng chứng Khảo sát Năng lực Mốc & Mistake Intelligence)
* **Mục đích:** Các lần làm bài kiểm tra cột mốc: đề, câu trả lời, điểm và kết quả.
* **Ánh xạ yêu cầu:** `BUSR-04`, `BUSR-11`, `FR-REPORT-003`, `UC-20`, FocusFlow Learning Intelligence Harness (`Mistake Intelligence`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `milestone_id` | `UUID` | No | — | FK → `milestones` | Mốc kiến thức được khảo sát năng lực. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `status` | `VARCHAR(24)` | No | `'READY'` | — | Trạng thái bài: READY, PASSED, NEEDS_REVIEW. |
| `questions` | `JSONB` | No | `'[]'` | — | Danh sách 3 câu hỏi. |
| `answers` | `JSONB` | No | `'[]'` | — | Câu trả lời của người học. |
| `score` | `INTEGER` | Yes | — | — | Tổng điểm 0–100. |
| `confidence` | `NUMERIC(5,4)` | Yes | — | — | Độ tin cậy của kết quả chấm, 0–1. |
| `corrective_action` | `TEXT` | Yes | — | — | Gợi ý khắc phục. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `submitted_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm nộp. |
| `attempt_no` | `INTEGER` | No | `1` | — | Lần làm thứ mấy. |
| `question_meta` | `JSONB` | No | `'[]'` | — | Vai trò, trọng số và đáp án tham chiếu của từng câu, không gửi cho client. |
| `question_scores` | `JSONB` | No | `'[]'` | — | Điểm từng câu. |
| `answer_evidence` | `JSONB` | No | `'[]'` | — | Trích dẫn trong câu trả lời làm căn cứ chấm. |
| `mistake_taxonomy_json` | `JSONB` | No | `'[]'` | — | Lỗi sai theo 4 nhóm: MISSING_FOUNDATION, CONCEPT_MISCONCEPTION, PROCESS_ERROR, LACK_OF_PRACTICE. |
| `takeaway_alignment` | `JSONB` | No | `'[]'` | — | Kết quả đối chiếu đúc kết với nội dung nhiệm vụ. |
| `grounding_snapshot` | `JSONB` | No | `'{}'` | — | Dữ liệu nền dùng để ra đề, chấm. |
| `next_attempt_allowed_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm được làm lại. |
| `graded_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm chấm. |

**Ràng buộc:**
* `chk_milestone_proofs_answer_evidence_array`: `CHECK (jsonb_typeof(answer_evidence) = 'array')`
* `chk_milestone_proofs_attempt_no`: `CHECK (attempt_no >= 1)`
* `chk_milestone_proofs_confidence`: `CHECK ((confidence IS NULL) OR ((confidence >= 0) AND (confidence <= 1)))`
* `chk_milestone_proofs_grounding_object`: `CHECK (jsonb_typeof(grounding_snapshot) = 'object')`
* `chk_milestone_proofs_mistake_taxonomy_json_array`: `CHECK (jsonb_typeof(mistake_taxonomy_json) = 'array')`
* `chk_milestone_proofs_question_meta_array`: `CHECK (jsonb_typeof(question_meta) = 'array')`
* `chk_milestone_proofs_question_scores_array`: `CHECK (jsonb_typeof(question_scores) = 'array')`
* `chk_milestone_proofs_status`: `CHECK (status IN ('READY', 'PASSED', 'NEEDS_REVIEW'))`
* `chk_milestone_proofs_takeaway_alignment_array`: `CHECK (jsonb_typeof(takeaway_alignment) = 'array')`

---

### PHẦN E — SHARED KERNEL: `shared_kernel` (6 BẢNG)

#### 2.35. Bảng `outbox_events` (Hàng đợi Sự kiện Giao dịch Liên Context)
* **Mục đích:** Triển khai mẫu **Transactional Outbox Pattern**, lưu sự kiện miền trong cùng giao dịch ACID với thay đổi của Aggregate Root trước khi đẩy sang **Taskiq Redis Streams**.
* **Ánh xạ yêu cầu:** `ASR-01` (Modularity), `ASR-02` (0% mất sự kiện liên Context).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | PK | Khóa chính. |
| `aggregate_type` | `VARCHAR(100)` | No | — | — | Loại đối tượng phát sinh sự kiện. |
| `aggregate_id` | `UUID` | No | — | — | Định danh của Aggregate Root phát sinh sự kiện. |
| `event_type` | `VARCHAR(120)` | No | — | — | Loại sự kiện miền. |
| `payload` | `JSONB` | No | — | — | Dữ liệu chi tiết của sự kiện miền. |
| `status` | `VARCHAR(20)` | No | `'PENDING'` | — | Trạng thái chuyển tiếp: PENDING, PUBLISHED, FAILED. |
| `retry_count` | `INTEGER` | No | `0` | — | Số lần thử tiếp vận lại khi Redis gặp sự cố tạm thời. |
| `correlation_id` | `VARCHAR(64)` | Yes | — | — | Mã truy vết từ yêu cầu HTTP tới tác vụ nền. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `published_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm chuyển tiếp thành công. |

**Ràng buộc:**
* `chk_outbox_events_payload`: `CHECK (jsonb_typeof(payload) = 'object')`
* `chk_outbox_events_published`: `CHECK (((status = 'PUBLISHED') AND (published_at IS NOT NULL)) OR ((status <> 'PUBLISHED') AND (published_at IS NULL)))`
* `chk_outbox_events_retry`: `CHECK (retry_count >= 0)`
* `chk_outbox_events_status`: `CHECK (status IN ('PENDING', 'PUBLISHED', 'FAILED'))`

#### 2.36. Bảng `processed_events` (Sổ cái Chống Xử lý Trùng Sự kiện)
* **Mục đích:** Triển khai mẫu **Idempotent Consumer Pattern** cho các trình xử lý sự kiện trên **Taskiq Worker**, đảm bảo mỗi handler chỉ xử lý một `event_id` đúng một lần duy nhất.
* **Ánh xạ yêu cầu:** `ASR-01`, `ASR-02`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `event_id` | `UUID` | No | — | FK → `outbox_events`, PK | Sự kiện đã xử lý. |
| `handler_name` | `VARCHAR(120)` | No | — | PK | Tên trình xử lý. |
| `processed_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm hoàn tất xử lý sự kiện thành công. |

**Ràng buộc:**
* `processed_events_pkey`: `PRIMARY KEY (event_id, handler_name)`

#### 2.37. Bảng `workflow_runs` (Trạng thái Điều phối Workflow Bền vững)
* **Mục đích:** Trạng thái bền vững của quy trình AI nhiều bước.
* **Ánh xạ yêu cầu:** `ASR-01`, `ASR-02`, FocusFlow Learning Intelligence Harness (`AI Execution Run`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `user_id` | `UUID` | No | — | FK → `users` | Người dùng sở hữu bản ghi. |
| `goal_id` | `UUID` | Yes | — | FK → `goals` | Mục tiêu liên kết. |
| `roadmap_id` | `UUID` | Yes | — | FK → `roadmaps` | Lộ trình liên kết. |
| `workflow_type` | `VARCHAR(40)` | No | — | — | Loại Workflow điều phối: PLAN_CREATION, SCHEDULE_GENERATION, OVERDUE_RECOVERY, WEEKLY_REVIEW, CONTINUOUS_LEARNING. |
| `current_step` | `VARCHAR(60)` | No | — | — | Tên bước đang thực thi hoặc đang tạm dừng chờ người học. |
| `status` | `VARCHAR(25)` | No | `'RUNNING'` | — | Trạng thái vòng đời của Workflow: RUNNING, PAUSED_WAITING_USER, COMPLETED, FAILED, CANCELLED. |
| `context_snapshot` | `JSONB` | No | `'{}'` | — | Ảnh chụp ngữ cảnh bền vững để tiếp tục Workflow sau khi tạm dừng. |
| `error_detail` | `TEXT` | Yes | — | — | Chi tiết lỗi nếu Workflow chuyển sang FAILED. |
| `started_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm bắt đầu chạy Workflow. |
| `paused_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm tạm dừng tại cổng Human-in-the-Loop. |
| `completed_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm hoàn tất Workflow. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm cập nhật gần nhất. |

**Ràng buộc:**
* `chk_workflow_runs_snapshot`: `CHECK (jsonb_typeof(context_snapshot) = 'object')`
* `chk_workflow_runs_status`: `CHECK (status IN ('RUNNING', 'PAUSED_WAITING_USER', 'COMPLETED', 'FAILED', 'CANCELLED'))`
* `chk_workflow_runs_type`: `CHECK (workflow_type IN ('PLAN_CREATION', 'SCHEDULE_GENERATION', 'OVERDUE_RECOVERY', 'WEEKLY_REVIEW', 'CONTINUOUS_LEARNING'))`

#### 2.38. Bảng `workflow_step_executions` (Nhật ký Điểm dừng & Truy vết Từng Bước Workflow)
* **Mục đích:** Ghi nhận chi tiết từng bước thực thi (step-by-step checkpoint) bên trong một `workflow_run`, liên kết trực tiếp với `ai_usage_logs` khi bước đó có gọi LLM.
* **Ánh xạ yêu cầu:** `ASR-01`, `ASR-02`, FocusFlow Learning Intelligence Harness (`Workflow Step Execution`).

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `workflow_run_id` | `UUID` | No | — | FK → `workflow_runs` | Quy trình cha. |
| `step_name` | `VARCHAR(60)` | No | — | — | Tên bước. |
| `step_order` | `SMALLINT` | No | — | — | Thứ tự bước trong quy trình. |
| `status` | `VARCHAR(25)` | No | `'RUNNING'` | — | Trạng thái của bước thực thi: PENDING, RUNNING, WAITING_USER, COMPLETED, FAILED, SKIPPED. |
| `input_summary` | `JSONB` | No | `'{}'` | — | Tóm tắt đầu vào của bước thực thi. |
| `output_payload` | `JSONB` | No | `'{}'` | — | Kết quả đầu ra của bước thực thi. |
| `ai_usage_log_id` | `UUID` | Yes | — | FK → `ai_usage_logs` | Lượt gọi LLM của bước này, nếu có. |
| `retry_count` | `SMALLINT` | No | `'0'` | — | Số lần thử lại của bước thực thi. |
| `started_at` | `TIMESTAMPTZ` | No | `now()` | — | Thời điểm bắt đầu bước. |
| `completed_at` | `TIMESTAMPTZ` | Yes | — | — | Thời điểm hoàn thành bước. |

**Ràng buộc:**
* `chk_workflow_steps_input_json`: `CHECK (jsonb_typeof(input_summary) = 'object')`
* `chk_workflow_steps_order`: `CHECK (step_order >= 1)`
* `chk_workflow_steps_output_json`: `CHECK (jsonb_typeof(output_payload) = 'object')`
* `chk_workflow_steps_retry`: `CHECK (retry_count >= 0)`
* `chk_workflow_steps_status`: `CHECK (status IN ('PENDING', 'RUNNING', 'WAITING_USER', 'COMPLETED', 'FAILED', 'SKIPPED'))`

#### 2.39. Bảng `ai_provider_configs` (Cấu hình Nhà cung cấp AI)
* **Mục đích:** Các phiên bản cấu hình nhà cung cấp LLM; mỗi lúc một bản có hiệu lực.
* **Ánh xạ yêu cầu:** `UC-28`, `ADR-005`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `provider` | `VARCHAR(30)` | No | — | — | Nhà cung cấp: gemini, openai, anthropic. |
| `base_url` | `VARCHAR(2048)` | Yes | — | — | Địa chỉ API. |
| `api_key_encrypted` | `TEXT` | Yes | — | — | Khóa API mã hóa Fernet. |
| `api_key_last4` | `VARCHAR(4)` | Yes | — | — | 4 ký tự cuối để hiển thị. |
| `model` | `VARCHAR(200)` | No | — | — | Mô hình mặc định. |
| `model_low` | `VARCHAR(200)` | Yes | — | — | Mô hình cho tác vụ nhẹ. |
| `model_medium` | `VARCHAR(200)` | Yes | — | — | Mô hình cho tác vụ trung bình. |
| `model_high` | `VARCHAR(200)` | Yes | — | — | Mô hình cho tác vụ nặng. |
| `thinking_control` | `VARCHAR(30)` | No | — | — | Cách điều khiển mức suy luận: model_suffix, param. |
| `is_active` | `BOOLEAN` | No | — | — | Bản đang có hiệu lực. |
| `version` | `INTEGER` | No | — | — | Số phiên bản, dùng cho khóa lạc quan. |
| `updated_by_user_id` | `UUID` | No | — | — | Quản trị viên cập nhật. |
| `created_at` | `TIMESTAMPTZ` | No | — | — | Thời điểm tạo. |
| `updated_at` | `TIMESTAMPTZ` | No | — | — | Thời điểm cập nhật gần nhất. |
| `input_price_per_million` | `NUMERIC(18,8)` | Yes | — | — | Giá 1 triệu token đầu vào. |
| `cached_input_price_per_million` | `NUMERIC(18,8)` | Yes | — | — | Giá 1 triệu token đầu vào có cache. |
| `output_price_per_million` | `NUMERIC(18,8)` | Yes | — | — | Giá 1 triệu token đầu ra. |

**Ràng buộc:**
* `chk_ai_config_prices`: `CHECK (((input_price_per_million IS NULL) AND (cached_input_price_per_million IS NULL) AND (output_price_per_million IS NULL)) OR ((input_price_per_million IS NOT NULL) AND (input_price_per_million >= 0) AND (input_price_per_million <= 1000000) AND (cached_input_price_per_million IS NOT NULL) AND (cached_input_price_per_million >= 0) AND (cached_input_price_per_million <= 1000000) AND (output_price_per_million IS NOT NULL) AND (output_price_per_million >= 0) AND (output_price_per_million <= 1000000)))`
* `chk_ai_config_provider`: `CHECK (provider IN ('gemini', 'openai', 'anthropic'))`
* `chk_ai_config_thinking`: `CHECK (thinking_control IN ('model_suffix', 'param'))`
* `chk_ai_config_version`: `CHECK (version > 0)`

#### 2.40. Bảng `audit_logs` (Nhật ký Thao tác Quản trị)
* **Mục đích:** Nhật ký thao tác quản trị và thao tác nhạy cảm.
* **Ánh xạ yêu cầu:** `UC-26`, `UC-27`, `UC-28`, `NFR-SEC-004`.

| Cột | Kiểu dữ liệu | Null | Mặc định | Khóa | Ý nghĩa & miền giá trị |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | PK | Khóa chính. |
| `actor_user_id` | `UUID` | Yes | — | — | Người thực hiện. |
| `target_user_id` | `UUID` | Yes | — | — | Người dùng bị tác động. |
| `action` | `VARCHAR(120)` | No | — | — | Mã hành động. |
| `resource_type` | `VARCHAR(80)` | No | — | — | Loại tài nguyên. |
| `resource_id` | `VARCHAR(120)` | Yes | — | — | Mã tài nguyên. |
| `reason` | `TEXT` | Yes | — | — | Lý do do người thực hiện nhập. |
| `metadata_json` | `JSONB` | Yes | — | — | Dữ liệu bổ sung, không chứa secret. |
| `created_at` | `TIMESTAMPTZ` | No | — | — | Thời điểm tạo. |

---

## 3. Ma trận Ràng buộc Toàn vẹn Khóa ngoại & Chiến lược Xóa (Referential Actions Matrix — 40 Bảng)

### 3.1. Ma trận Phân loại Intra-Context FK vs Cross-Context FK & Hành vi `ON DELETE` (Theo Phân rã `15 / 10 / 5 / 4 / 6`)

| Bảng Nguồn (Child Table) | Bounded Context Nguồn | Cột Khóa Ngoại | Bảng Đích (Parent Table) | Bounded Context Đích | Phân loại FK | Hành vi `ON DELETE` | Mục đích Kỹ thuật & Bảo toàn Dữ liệu |
|---|---|---|---|---|---|---|---|
| `learner_profiles` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa hồ sơ thói quen khi tài khoản người học bị xóa. |
| `webcal_tokens` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa token đồng bộ lịch 1 chiều WebCal khi tài khoản bị xóa. |
| `calendar_connections` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa kết nối đồng bộ Google/Outlook Calendar khi tài khoản bị xóa (`UC-17`). |
| `availabilities` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa cấu hình thời gian rảnh khi tài khoản bị xóa. |
| `availability_slots` | `account` | `availability_id` | `availabilities(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa toàn bộ khung giờ rảnh khi cấu hình rảnh bị xóa. |
| `ai_quotas` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa hạn ngạch AI khi tài khoản bị xóa. |
| `ai_quota_reservations` | `account` | `quota_id` | `ai_quotas(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa sổ cái giữ chỗ khi bản ghi hạn ngạch bị xóa. |
| `ai_quota_reservations` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa sổ cái giữ chỗ khi tài khoản bị xóa. |
| `ai_usage_logs` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa nhật ký kiểm toán AI khi tài khoản bị xóa. |
| `payment_transactions` | `account` | `reconciled_by_admin_id` | `users(id)` | `account` | **Intra-Context FK** | `SET NULL` | Giữ bản ghi, bỏ liên kết khi `users` bị xóa. |
| `payment_transactions` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `RESTRICT` | **Bảo vệ chứng từ tài chính:** Chặn xóa cứng người dùng đã có giao dịch thanh toán. |
| `learner_memory_items` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa các mục trí nhớ cấu trúc hóa khi tài khoản người học bị xóa. |
| `learner_concept_masteries` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa dữ liệu thành thạo khái niệm khi tài khoản người học bị xóa. |
| `notifications` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa bản ghi con khi `users` bị xóa. |
| `user_consents` | `account` | `user_id` | `users(id)` | `account` | **Intra-Context FK** | `CASCADE` | Xóa bản ghi con khi `users` bị xóa. |
| `goals` | `planning` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa mục tiêu khi người dùng xóa tài khoản. |
| `roadmaps` | `planning` | `goal_id` | `goals(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa các lộ trình liên thuộc khi mục tiêu bị xóa. |
| `roadmaps` | `planning` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa lộ trình khi người dùng xóa tài khoản. |
| `milestones` | `planning` | `roadmap_id` | `roadmaps(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa mốc kiến thức khi lộ trình bị xóa. |
| `official_schedules` | `planning` | `roadmap_id` | `roadmaps(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa lịch chính thức khi lộ trình bị xóa. |
| `schedule_proposals` | `planning` | `roadmap_id` | `roadmaps(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa đề xuất lịch khi lộ trình bị xóa. |
| `schedule_proposals` | `planning` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa đề xuất lịch khi tài khoản người học bị xóa. |
| `concept_prerequisites` | `planning` | `prerequisite_concept_id` | `learning_concepts(concept_id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa cạnh đồ thị khi khái niệm tiên quyết bị xóa. |
| `concept_prerequisites` | `planning` | `source_concept_id` | `learning_concepts(concept_id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa cạnh đồ thị khi khái niệm nguồn bị xóa. |
| `knowledge_sources` | `planning` | `goal_id` | `goals(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa nguồn tài liệu khi mục tiêu học tập bị xóa. |
| `knowledge_sources` | `planning` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa nguồn tài liệu khi người học xóa tài khoản. |
| `knowledge_chunks` | `planning` | `goal_id` | `goals(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa toàn bộ phân đoạn khi mục tiêu học tập bị xóa. |
| `knowledge_chunks` | `planning` | `source_id` | `knowledge_sources(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa toàn bộ phân đoạn vector/tsvector khi tài liệu nguồn bị xóa. |
| `schedule_blocks` | `planning` | `roadmap_id` | `roadmaps(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa khối lịch học khi lộ trình bị xóa. |
| `schedule_blocks` | `planning` | `official_schedule_id` | `official_schedules(id)` | `planning` | **Intra-Context FK** | `CASCADE` | Xóa khối lịch học khi lịch chính thức bị xóa. |
| `schedule_blocks` | `planning` | `task_id` | `tasks(id)` | `execution` | **Cross-Context FK** | `CASCADE` | Xóa khối lịch học tương ứng khi nhiệm vụ bị xóa (`planning` -> `execution`). |
| `tasks` | `execution` | `concept_id` | `learning_concepts(concept_id)` | `planning` | **Cross-Context FK** | `SET NULL` | Giữ nguyên nhiệm vụ thực thi, chỉ ngắt liên kết khái niệm nếu node tri thức bị xóa. |
| `tasks` | `execution` | `milestone_id` | `milestones(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa nhiệm vụ khi mốc kiến thức bị xóa (`execution` -> `planning`). |
| `tasks` | `execution` | `official_schedule_id` | `official_schedules(id)` | `planning` | **Cross-Context FK** | `SET NULL` | Giữ lại task nhưng ngắt liên kết lịch khi lịch chính thức được thay thế. |
| `tasks` | `execution` | `parent_task_id` | `tasks(id)` | `execution` | **Intra-Context FK** | `SET NULL` | Giữ nguyên subtask con, chỉ ngắt liên kết cha nếu task cha bị xóa. |
| `tasks` | `execution` | `roadmap_id` | `roadmaps(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa nhiệm vụ khi lộ trình bị xóa (`execution` -> `planning`). |
| `task_dependencies` | `execution` | `predecessor_id` | `tasks(id)` | `execution` | **Intra-Context FK** | `CASCADE` | Tự động dọn cạnh đồ thị khi nhiệm vụ tiên quyết bị xóa. |
| `task_dependencies` | `execution` | `roadmap_id` | `roadmaps(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Dọn dẹp cạnh đồ thị khi lộ trình bị xóa. |
| `task_dependencies` | `execution` | `successor_id` | `tasks(id)` | `execution` | **Intra-Context FK** | `CASCADE` | Tự động dọn cạnh đồ thị khi nhiệm vụ phụ thuộc bị xóa. |
| `study_sessions` | `execution` | `roadmap_id` | `roadmaps(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa phiên học khi lộ trình bị xóa. |
| `study_sessions` | `execution` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa phiên học khi tài khoản người học bị xóa. |
| `session_tasks` | `execution` | `session_id` | `study_sessions(id)` | `execution` | **Intra-Context FK** | `CASCADE` | Xóa dòng liên kết khi phiên học bị xóa. |
| `session_tasks` | `execution` | `task_id` | `tasks(id)` | `execution` | **Intra-Context FK** | `RESTRICT` | **Bảo vệ lịch sử học tập:** Chặn xóa cứng nhiệm vụ đã có phiên Pomodoro ghi nhận. |
| `study_notes` | `execution` | `session_id` | `study_sessions(id)` | `execution` | **Intra-Context FK** | `CASCADE` | Xóa ghi chép gắn với phiên học khi phiên học bị xóa. |
| `study_notes` | `execution` | `task_id` | `tasks(id)` | `execution` | **Intra-Context FK** | `SET NULL` | Giữ nguyên ghi chép học tập, chỉ gỡ liên kết task nếu task bị xóa. |
| `study_notes` | `execution` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa ghi chép khi tài khoản bị xóa. |
| `pause_records` | `evaluation` | `roadmap_id` | `roadmaps(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa lịch sử tạm dừng khi lộ trình bị xóa. |
| `ai_reviews` | `evaluation` | `milestone_id` | `milestones(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa báo cáo mốc khi mốc kiến thức bị xóa. |
| `ai_reviews` | `evaluation` | `roadmap_id` | `roadmaps(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa báo cáo AI khi lộ trình bị xóa. |
| `ai_reviews` | `evaluation` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa báo cáo AI khi tài khoản bị xóa. |
| `schedule_change_logs` | `evaluation` | `roadmap_id` | `roadmaps(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa nhật ký biến động lịch khi lộ trình bị xóa. |
| `schedule_change_logs` | `evaluation` | `schedule_id` | `official_schedules(id)` | `planning` | **Cross-Context FK** | `SET NULL` | Giữ nguyên nhật ký kiểm toán ngay cả khi lịch chính thức được tạo mới. |
| `schedule_change_logs` | `evaluation` | `task_id` | `tasks(id)` | `execution` | **Cross-Context FK** | `SET NULL` | Giữ nguyên nhật ký kiểm toán nếu nhiệm vụ chưa học bị xóa. |
| `milestone_proofs` | `evaluation` | `milestone_id` | `milestones(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa bằng chứng khảo sát khi mốc kiến thức bị xóa. |
| `milestone_proofs` | `evaluation` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa bằng chứng khảo sát khi người học xóa tài khoản. |
| `processed_events` | `shared_kernel` | `event_id` | `outbox_events(id)` | `shared_kernel` | **Intra-Context FK** | `CASCADE` | Dọn dẹp bản ghi chống lặp khi sự kiện Outbox cũ được lưu trữ/xóa. |
| `workflow_runs` | `shared_kernel` | `goal_id` | `goals(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa phiên chạy Workflow gắn với mục tiêu khi mục tiêu bị xóa. |
| `workflow_runs` | `shared_kernel` | `roadmap_id` | `roadmaps(id)` | `planning` | **Cross-Context FK** | `CASCADE` | Xóa phiên chạy Workflow gắn với lộ trình khi lộ trình bị xóa. |
| `workflow_runs` | `shared_kernel` | `user_id` | `users(id)` | `account` | **Cross-Context FK** | `CASCADE` | Xóa lịch sử chạy Workflow khi tài khoản người dùng bị xóa. |
| `workflow_step_executions` | `shared_kernel` | `ai_usage_log_id` | `ai_usage_logs(id)` | `account` | **Cross-Context FK** | `SET NULL` | Giữ nguyên vết bước thực thi nếu nhật ký AI cũ được dọn dẹp. |
| `workflow_step_executions` | `shared_kernel` | `workflow_run_id` | `workflow_runs(id)` | `shared_kernel` | **Intra-Context FK** | `CASCADE` | Xóa các bước thực thi khi phiên chạy Workflow cha bị xóa. |

---

## 4. Ma trận Chỉ mục Hiệu năng & Ràng buộc Đồng thời (Indexes Matrix — 79 Chỉ mục)

| Tên Chỉ mục (Index Name) | Bảng Áp dụng | Các Cột Chỉ mục | Loại Index | Điều kiện (WHERE Clause / Partial) | Mục đích Kỹ thuật & Nghiệp vụ |
|---|---|---|---|---|---|
| `idx_users_premium_expires` | `users` | `(tier, premium_expires_at)` | B-Tree Partial | `WHERE ((tier = 'PREMIUM') AND (premium_expires_at IS NOT NULL))` | Tăng tốc truy vấn `users` theo `tier`, `premium_expires_at`. |
| `uq_users_lower_email` | `users` | `(lower((email)))` | B-Tree Unique | Không | Chống trùng email không phân biệt hoa thường (`FR-AUTH-001`). |
| `idx_calendar_connections_channel` | `calendar_connections` | `(channel_id)` | B-Tree Partial | `WHERE (channel_id IS NOT NULL)` | Tăng tốc truy vấn `calendar_connections` theo `channel_id`. |
| `idx_calendar_connections_user_status` | `calendar_connections` | `(user_id, sync_status)` | B-Tree | Không | Lọc kết nối Google/Outlook Calendar đang hoạt động của người học để đồng bộ 2 chiều (`UC-17`). |
| `idx_avail_slots_availability_day` | `availability_slots` | `(availability_id, day_of_week)` | B-Tree | Không | `HybridAvailabilityRuleEngine` nạp khung giờ rảnh của người học theo từng ngày trong tuần. |
| `idx_ai_quota_reservations_quota_id` | `ai_quota_reservations` | `(quota_id)` | B-Tree | Không | Tối ưu hóa hiệu năng CASCADE DELETE và kiểm tra hạn ngạch giữ chỗ theo `quota_id`. |
| `idx_quota_reservations_cleanup` | `ai_quota_reservations` | `(expires_at)` | B-Tree Partial | `WHERE (status = 'RESERVED')` | Taskiq `QuotaSweeper` quét và thu hồi nhanh các giữ chỗ AI bị treo quá hạn (`ASR-02`). |
| `idx_quota_reservations_user_status` | `ai_quota_reservations` | `(user_id, status, created_at DESC)` | B-Tree | Không | Tra cứu lịch sử giữ chỗ hạn ngạch AI theo người dùng. |
| `idx_ai_usage_logs_user_action` | `ai_usage_logs` | `(user_id, action_type, created_at DESC)` | B-Tree | Không | Thống kê số lượng gọi AI và chi phí token theo từng loại nghiệp vụ. |
| `uq_ai_usage_logs_idempotency_key` | `ai_usage_logs` | `(idempotency_key)` | B-Tree Unique Partial | `WHERE (idempotency_key IS NOT NULL)` | Bảo đảm tính lũy đẳng nguyên tử theo per-attempt key giữa các worker/session đồng thời mà không xung đột với dữ liệu legacy `NULL`. |
| `idx_payment_transactions_pending_expires` | `payment_transactions` | `(expires_at)` | B-Tree Partial | `WHERE (status = 'PENDING')` | Taskiq Sweeper quét định kỳ các giao dịch thanh toán chờ quá hạn để cập nhật trạng thái `EXPIRED` (`ASR-06`). |
| `idx_payment_transactions_status` | `payment_transactions` | `(status, created_at DESC)` | B-Tree | Không | Đối soát và thống kê doanh thu theo trạng thái giao dịch (`UC-27`). |
| `idx_payment_transactions_user_created` | `payment_transactions` | `(user_id, created_at DESC)` | B-Tree | Không | Truy vấn lịch sử thanh toán nâng cấp gói cước của người học (`UC-04`, `UC-27`). |
| `uq_payment_transactions_provider_order` | `payment_transactions` | `(gateway_provider, provider_order_id)` | B-Tree Unique Partial | `WHERE (provider_order_id IS NOT NULL)` | Bảo đảm duy nhất theo `gateway_provider`, `provider_order_id`. |
| `idx_learner_memory_context` | `learner_memory_items` | `(user_id, status, category)` | B-Tree | Không | Tăng tốc truy vấn `learner_memory_items` theo `user_id`, `status`, `category`. |
| `idx_learner_mastery_due_review` | `learner_concept_masteries` | `(user_id, next_review_at)` | B-Tree Partial | `WHERE (next_review_at IS NOT NULL)` | Tăng tốc truy vấn `learner_concept_masteries` theo `user_id`, `next_review_at`. |
| `idx_notifications_user_unread` | `notifications` | `(user_id, is_read, created_at DESC)` | B-Tree | Không | Tăng tốc truy vấn `notifications` theo `user_id`, `is_read`, `created_at DESC`. |
| `uq_notifications_user_event_type` | `notifications` | `(user_id, event_id, notification_type)` | B-Tree Unique Partial | `WHERE (event_id IS NOT NULL)` | Bảo đảm duy nhất theo `user_id`, `event_id`, `notification_type`. |
| `idx_user_consents_user_created` | `user_consents` | `(user_id, created_at)` | B-Tree | Không | Tăng tốc truy vấn `user_consents` theo `user_id`, `created_at`. |
| `idx_user_consents_user_purpose` | `user_consents` | `(user_id, purpose, created_at)` | B-Tree | Không | Tăng tốc truy vấn `user_consents` theo `user_id`, `purpose`, `created_at`. |
| `idx_goals_user_id` | `goals` | `(user_id)` | B-Tree | Không | Lấy danh sách mục tiêu học tập của người dùng. |
| `idx_roadmaps_goal_id` | `roadmaps` | `(goal_id)` | B-Tree | Không | Tối ưu hóa truy vấn các lộ trình thuộc một mục tiêu cụ thể. |
| `idx_roadmaps_user_status` | `roadmaps` | `(user_id, status)` | B-Tree | Không | Lọc nhanh danh sách lộ trình của người học theo trạng thái (`ACTIVE`, `PAUSED`). |
| `idx_schedule_proposals_roadmap_status` | `schedule_proposals` | `(roadmap_id, status)` | B-Tree | Không | Lọc đề xuất lịch theo trạng thái để thực hiện phê duyệt (Strict Apply). |
| `idx_schedule_proposals_user_id` | `schedule_proposals` | `(user_id)` | B-Tree | Không | Bảo vệ khóa ngoại và tra cứu đề xuất của người dùng. |
| `uq_schedule_proposals_revision_draft` | `schedule_proposals` | `(roadmap_id, ((proposal_data ->> 'source_ref')))` | B-Tree Unique Partial | `WHERE ((status = 'DRAFT') AND (proposal_type = 'REVISION_INSERT'))` | Bảo đảm duy nhất theo `roadmap_id`, `((proposal_data ->> 'source_ref'`. |
| `uq_schedule_proposals_roadmap_draft` | `schedule_proposals` | `(roadmap_id)` | B-Tree Unique Partial | `WHERE ((status = 'DRAFT') AND (proposal_type <> 'REVISION_INSERT'))` | **Bất biến đề xuất:** Mỗi lộ trình tại một thời điểm chỉ có tối đa 1 bản nháp đề xuất chưa duyệt. |
| `idx_learning_concepts_domain_level` | `learning_concepts` | `(domain, difficulty_level, verification_status)` | B-Tree | Không | Tra cứu cây khái niệm tri thức theo lĩnh vực, độ khó và trạng thái thẩm định. |
| `idx_concept_prerequisites_prereq` | `concept_prerequisites` | `(prerequisite_concept_id)` | B-Tree | Không | Tìm các khái niệm phụ thuộc khi một khái niệm được xác minh. |
| `idx_concept_prerequisites_source` | `concept_prerequisites` | `(source_concept_id)` | B-Tree | Không | Kiểm tra điều kiện tiên quyết giữa các khái niệm tri thức. |
| `idx_knowledge_sources_goal_status` | `knowledge_sources` | `(goal_id, ingestion_status)` | B-Tree | Không | Kiểm tra trạng thái bóc tách tài liệu học tập của một mục tiêu. |
| `idx_knowledge_chunks_embedding_hnsw` | `knowledge_chunks` | `(embedding vector_cosine_ops)` | HNSW | Không | Tìm kiếm láng giềng gần nhất theo độ tương đồng Cosine trên vector 768 chiều (Hybrid RAG Semantic Search). |
| `idx_knowledge_chunks_goal_id` | `knowledge_chunks` | `(goal_id)` | B-Tree | Không | Lọc phạm vi các phân đoạn tri thức thuộc mục tiêu học tập hiện tại trước khi truy xuất RAG. |
| `idx_knowledge_chunks_search_vector` | `knowledge_chunks` | `(search_vector)` | GIN | Không | Tìm kiếm toàn văn bản tốc độ cao theo từ khóa chuyên ngành (Hybrid RAG Lexical Search). |
| `idx_schedule_blocks_external_event` | `schedule_blocks` | `(external_calendar_event_id)` | B-Tree Partial | `WHERE (external_calendar_event_id IS NOT NULL)` | Đối soát nhanh sự kiện đồng bộ 2 chiều với Google/Outlook Calendar. |
| `idx_schedule_blocks_roadmap_date` | `schedule_blocks` | `(roadmap_id, block_date, start_time)` | B-Tree | Không | Hiển thị lịch học theo ngày/tuần trên giao diện Calendar View. |
| `idx_schedule_blocks_schedule_id` | `schedule_blocks` | `(official_schedule_id)` | B-Tree | Không | Truy vấn toàn bộ khối lịch thuộc phiên bản lịch chính thức hiện tại. |
| `idx_schedule_blocks_task_id` | `schedule_blocks` | `(task_id)` | B-Tree Partial | `WHERE (task_id IS NOT NULL)` | Lấy danh sách các khối lịch đã phân bổ cho một nhiệm vụ học tập cụ thể. |
| `idx_tasks_concept_id` | `tasks` | `(concept_id)` | B-Tree | Không | Liên kết và tổng hợp tiến độ hoàn thành các khái niệm tri thức. |
| `idx_tasks_milestone_id` | `tasks` | `(milestone_id)` | B-Tree | Không | Lấy toàn bộ nhiệm vụ của một mốc kiến thức cụ thể. |
| `idx_tasks_official_schedule_id` | `tasks` | `(official_schedule_id)` | B-Tree | Không | Tối ưu hóa tra cứu task thuộc lịch chính thức và dọn dẹp khóa ngoại. |
| `idx_tasks_overdue` | `tasks` | `(scheduled_date)` | B-Tree Partial | `WHERE (status IN ('TODO', 'IN_PROGRESS') AND (scheduled_date IS NOT NULL))` | **Phát hiện nhiệm vụ quá hạn tất định:** Truy vấn nhanh các task trễ hạn cần cảnh báo (`BUSR-06`). |
| `idx_tasks_parent_id` | `tasks` | `(parent_task_id)` | B-Tree | Không | Tăng tốc truy vấn `tasks` theo `parent_task_id`. |
| `idx_tasks_roadmap_scheduled_date` | `tasks` | `(roadmap_id, scheduled_date)` | B-Tree | Không | Truy vấn danh sách nhiệm vụ của lộ trình theo từng ngày học. |
| `idx_tasks_scheduled_start` | `tasks` | `(scheduled_start)` | B-Tree Partial | `WHERE (scheduled_start IS NOT NULL)` | Tối ưu hóa Calendar View và feed xuất lịch iCal/WebCal. |
| `idx_task_deps_predecessor` | `task_dependencies` | `(predecessor_id)` | B-Tree | Không | Mở khóa các task phía sau khi task trước hoàn thành. |
| `idx_task_deps_roadmap` | `task_dependencies` | `(roadmap_id)` | B-Tree | Không | Truy vấn toàn bộ đồ thị DAG của lộ trình để dựng giao diện và kiểm tra chu trình. |
| `idx_task_deps_successor` | `task_dependencies` | `(successor_id)` | B-Tree | Không | Kiểm tra điều kiện tiên quyết khi người học bấm Start Session. |
| `idx_study_sessions_heartbeat` | `study_sessions` | `(last_heartbeat_at)` | B-Tree Partial | `WHERE (status = 'IN_PROGRESS')` | Taskiq `AbandonedSessionSweeper` quét định kỳ phát hiện phiên mất kết nối quá 5 phút (`OS-07`). |
| `idx_study_sessions_roadmap_started` | `study_sessions` | `(roadmap_id, started_at DESC)` | B-Tree | Không | Thống kê số giờ học thực tế theo lộ trình. |
| `idx_study_sessions_user_started` | `study_sessions` | `(user_id, started_at DESC)` | B-Tree | Không | Tối ưu hóa truy vấn lịch sử học tập & biểu đồ Dashboard của người dùng. |
| `uq_study_sessions_user_active` | `study_sessions` | `(user_id)` | B-Tree Unique Partial | `WHERE (status = 'IN_PROGRESS')` | **Bất biến đồng thời:** Một user tại một thời điểm chỉ có tối đa 1 phiên học đang chạy (`OS-01`). |
| `idx_session_tasks_session_id` | `session_tasks` | `(session_id)` | B-Tree | Không | Lấy toàn bộ nhiệm vụ thực hiện trong một phiên học cụ thể. |
| `idx_session_tasks_task_id` | `session_tasks` | `(task_id)` | B-Tree | Không | Tra cứu lịch sử phiên học của một nhiệm vụ; bảo vệ khóa ngoại `RESTRICT`. |
| `idx_study_notes_task_id` | `study_notes` | `(task_id)` | B-Tree | Không | Tra cứu ghi chú đính kèm theo nhiệm vụ cụ thể. |
| `idx_study_notes_user_session` | `study_notes` | `(user_id, session_id)` | B-Tree | Không | Tải bản nháp Scratchpad và đúc kết Takeaways trong phiên học. |
| `idx_pause_records_roadmap_id` | `pause_records` | `(roadmap_id)` | B-Tree | Không | Lấy lịch sử tạm dừng và số ngày tịnh tiến của lộ trình. |
| `idx_ai_reviews_roadmap_cycle` | `ai_reviews` | `(roadmap_id, review_cycle, generated_at DESC)` | B-Tree | Không | Tải báo cáo AI gần nhất của lộ trình theo chu kỳ tuần hoặc mốc. |
| `idx_ai_reviews_user_id` | `ai_reviews` | `(user_id)` | B-Tree | Không | Lấy toàn bộ báo cáo AI của người dùng. |
| `uq_ai_reviews_milestone` | `ai_reviews` | `(roadmap_id, milestone_id)` | B-Tree Unique Partial | `WHERE (review_cycle = 'MILESTONE')` | Chống sinh trùng báo cáo mốc khi Taskiq Worker Retry (Idempotency). |
| `uq_ai_reviews_monthly` | `ai_reviews` | `(roadmap_id, period_start, period_end)` | B-Tree Unique Partial | `WHERE (review_cycle = 'MONTHLY')` | Bảo đảm duy nhất theo `roadmap_id`, `period_start`, `period_end`. |
| `uq_ai_reviews_weekly` | `ai_reviews` | `(roadmap_id, period_start, period_end)` | B-Tree Unique Partial | `WHERE (review_cycle = 'WEEKLY')` | Chống sinh trùng báo cáo tuần khi Taskiq Worker Retry (Idempotency). |
| `idx_sched_change_logs_roadmap_created` | `schedule_change_logs` | `(roadmap_id, created_at DESC)` | B-Tree | Không | Truy vấn dòng thời gian lịch sử biến động lịch học của một lộ trình. |
| `idx_sched_change_logs_schedule_id` | `schedule_change_logs` | `(schedule_id)` | B-Tree Partial | `WHERE (schedule_id IS NOT NULL)` | Tối ưu hóa hiệu năng tra cứu và cascade SET NULL theo phiên bản lịch chính thức. |
| `idx_sched_change_logs_task_id` | `schedule_change_logs` | `(task_id)` | B-Tree Partial | `WHERE (task_id IS NOT NULL)` | Tối ưu hóa tra cứu lịch sử biến động dời lịch của một bài học cụ thể. |
| `idx_sched_change_logs_trigger` | `schedule_change_logs` | `(trigger_type, created_at DESC)` | B-Tree | Không | Thống kê tần suất biến động lịch theo nguyên nhân (`DOMINO_SHIFT`, `AI_REPLAN`, v.v.). |
| `idx_milestone_proofs_milestone_graded` | `milestone_proofs` | `(milestone_id, graded_at)` | B-Tree | Không | Tăng tốc truy vấn `milestone_proofs` theo `milestone_id`, `graded_at`. |
| `idx_milestone_proofs_owner` | `milestone_proofs` | `(user_id, milestone_id)` | B-Tree | Không | Tăng tốc truy vấn `milestone_proofs` theo `user_id`, `milestone_id`. |
| `idx_outbox_events_aggregate` | `outbox_events` | `(aggregate_type, aggregate_id)` | B-Tree | Không | Tra cứu nhanh lịch sử sự kiện theo Aggregate Root. |
| `idx_outbox_events_pending` | `outbox_events` | `(created_at)` | B-Tree Partial | `WHERE (status = 'PENDING')` | Taskiq `OutboxRelayTask` quét nhanh các sự kiện chờ phát sang Redis Streams (`ASR-02`). |
| `idx_workflow_runs_goal_id` | `workflow_runs` | `(goal_id)` | B-Tree | Không | Truy vấn các luồng workflow phân tán gắn với một mục tiêu học tập cụ thể. |
| `idx_workflow_runs_roadmap_type` | `workflow_runs` | `(roadmap_id, workflow_type)` | B-Tree | Không | Kiểm tra tiến trình Workflow theo lộ trình và loại luồng điều phối. |
| `idx_workflow_runs_user_status` | `workflow_runs` | `(user_id, status, updated_at)` | B-Tree | Không | Truy vấn các phiên chạy Workflow đang hoạt động hoặc tạm dừng chờ người học (`PAUSED_WAITING_USER`). |
| `idx_workflow_step_executions_ai_log_id` | `workflow_step_executions` | `(ai_usage_log_id)` | B-Tree | Không | Tra cứu liên kết giữa bước thực thi workflow và bản ghi kiểm toán cuộc gọi LLM. |
| `idx_workflow_step_executions_run_order` | `workflow_step_executions` | `(workflow_run_id, step_order)` | B-Tree | Không | Truy xuất tuần tự lịch sử từng bước thực thi (checkpoint trace) của một Workflow. |
| `uq_ai_provider_config_active` | `ai_provider_configs` | `(is_active)` | B-Tree Unique Partial | `WHERE is_active` | Mỗi lúc chỉ một cấu hình nhà cung cấp AI có hiệu lực. |
| `idx_audit_logs_action_created` | `audit_logs` | `(action, created_at)` | B-Tree | Không | Tăng tốc truy vấn `audit_logs` theo `action`, `created_at`. |
| `idx_audit_logs_actor_created` | `audit_logs` | `(actor_user_id, created_at)` | B-Tree | Không | Tăng tốc truy vấn `audit_logs` theo `actor_user_id`, `created_at`. |
| `idx_audit_logs_target_created` | `audit_logs` | `(target_user_id, created_at)` | B-Tree | Không | Tăng tốc truy vấn `audit_logs` theo `target_user_id`, `created_at`. |

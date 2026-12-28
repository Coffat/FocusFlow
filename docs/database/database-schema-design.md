# FocusFlow — Thiết kế Cơ sở Dữ liệu Quan hệ & Sơ đồ Lược đồ (Database Schema Diagram & Design Document)
## Phiên bản: v3.5 — Chuẩn Cơ sở Dữ liệu Vật lý Đầy đủ 40 Bảng 3NF/BCNF kết hợp Controlled JSONB Value Objects + `pgvector` (4 Bounded Contexts + Shared Kernel: 15 / 10 / 5 / 4 / 6)
**Dự án:** FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI (FocusFlow Learning Intelligence Harness)  
**Hệ quản trị CSDL:** PostgreSQL 16 + `pgvector` (vận hành qua Docker Compose, kết nối bất đồng bộ qua `SQLAlchemy 2.0 Async + asyncpg`)  
**Kiến trúc Hệ thống:** Context-First Modular Monolith + Hexagonal Architecture (`account`, `planning`, `execution`, `evaluation`, `shared_kernel`)  
**Tiêu chuẩn thiết kế:** ISO/IEC 9075:2023 (SQL Standard), Chuẩn hóa 3NF/BCNF kết hợp Controlled JSONB Value Objects (`daily_quotas`, `learning_resources_json`, `mistake_taxonomy_json`), DB Diagram Physical Specification, Hybrid RAG (`tsvector` GIN + `pgvector` HNSW), Transactional Outbox Pattern  
**Căn cứ đánh giá học thuật:** Khung Rubric Đồ án Tốt nghiệp CNTT — Tiêu chí TC2.1 (Phân tích thiết kế) & TC2.3 (Hiện thực hóa kỹ thuật) — Mức 5  
**Tài liệu liên kết:** [`docs/srs/srs.md`](../srs/srs.md), [`docs/database/data-dictionary.md`](data-dictionary.md), [`docs/database/schema.sql`](schema.sql), [`docs/decisions/ADR-007-database-schema-and-persistence.md`](../decisions/ADR-007-database-schema-and-persistence.md), [`docs/uml/08-design-class/patterns.md`](../uml/08-design-class/patterns.md)

---

## MỤC LỤC

1. [Tổng quan & Phương pháp luận Thiết kế Dữ liệu](#1-tổng-quan--phương-pháp-luận-thiết-kế-dữ-liệu)
   - 1.1 [Yêu cầu từ Giảng viên Hướng dẫn (DB Diagram Vật lý 40 Bảng thay vì Conceptual ERD)](#11-yêu-cầu-từ-giảng-viên-hướng-dẫn-db-diagram-vật-lý-40-bảng-thay-vì-conceptual-erd)
   - 1.2 [Chiến lược Khóa chính Tuần tự Thời gian (UUIDv7 - RFC 9562) & Extension `pgvector`](#12-chiến-lược-khóa-chính-tuần-tự-thời-gian-uuidv7---rfc-9562--extension-pgvector)
   - 1.3 [Quy tắc Modular Monolith: Bảo toàn FK Vật lý tại DB nhưng Cấm ORM JOIN Chéo Context](#13-quy-tắc-modular-monolith-bảo-toàn-fk-vật-lý-tại-db-nhưng-cấm-orm-join-chéo-context)
   - 1.4 [Chiến lược Đa người dùng (Multi-tenant Isolation), Quy ước Định danh & Quản lý Thời gian](#14-chiến-lược-đa-người-dùng-multi-tenant-isolation-quy-ước-định-danh--quản-lý-thời-gian)
2. [Sơ đồ Lược đồ Cơ sở Dữ liệu Vật lý (Physical Database Schema Diagram - 40 Bảng)](#2-sơ-đồ-lược-đồ-cơ-sở-dữ-liệu-vật-lý-physical-database-schema-diagram---40-bảng)
   - 2.1 [Sơ đồ Mermaid Database Schema (Chuẩn Crow's Foot - 40 Bảng)](#21-sơ-đồ-mermaid-database-schema-chuẩn-crows-foot---40-bảng)
   - 2.2 [Mã nguồn DBML (Database Markup Language cho dbdiagram.io - 40 Bảng)](#22-mã-nguồn-dbml-database-markup-language-cho-dbdiagramio---40-bảng)
3. [Đặc tả Chi tiết 40 Bảng Dữ liệu Vật lý theo 4 Bounded Contexts + Shared Kernel (`15 / 10 / 5 / 4 / 6`)](#3-đặc-tả-chi-tiết-40-bảng-dữ-liệu-vật-lý-theo-4-bounded-contexts--shared-kernel-15--10--5--4--6)
   - 3.1 [Bounded Context 1 (`account` — 15 Bảng): Định danh, Hồ sơ SRL, Trí nhớ Cấu trúc hóa 4×3, Thành thạo Khái niệm, Thời gian rảnh, Quota 2 Pha, Đồng bộ Lịch, Thanh toán, Thông báo & Đồng ý Xử lý Dữ liệu](#31-bounded-context-1-account--15-bảng-định-danh-hồ-sơ-srl-trí-nhớ-cấu-trúc-hóa-43-thành-thạo-khái-niệm-thời-gian-rảnh-quota-2-pha-đồng-bộ-lịch-thanh-toán-thông-báo--đồng-ý-xử-lý-dữ-liệu)
   - 3.2 [Bounded Context 2 (`planning` — 10 Bảng): Mục tiêu, Lộ trình, Cột mốc, Lịch chính thức (Resilience Policy), Đề xuất Lịch (What-If), Đồ thị Tri thức, Knowledge Engine (RAG) & Khối Lịch Học (`schedule_blocks`)](#32-bounded-context-2-planning--10-bảng-mục-tiêu-lộ-trình-cột-mốc-lịch-chính-thức-resilience-policy-đề-xuất-lịch-what-if-đồ-thị-tri-thức-knowledge-engine-rag--khối-lịch-học-schedule_blocks)
   - 3.3 [Bounded Context 3 (`execution` — 5 Bảng): Nhiệm vụ (kèm Trích dẫn RAG), Tiên quyết DAG, Phiên học Pomodoro (kèm Daily Check-in), Liên kết Nhiệm vụ & Ghi chép](#33-bounded-context-3-execution--5-bảng-nhiệm-vụ-kèm-trích-dẫn-rag-tiên-quyết-dag-phiên-học-pomodoro-kèm-daily-check-in-liên-kết-nhiệm-vụ--ghi-chép)
   - 3.4 [Bounded Context 4 (`evaluation` — 4 Bảng): Lịch sử Tạm dừng, Báo cáo Đánh giá AI (kèm Phản tư Tuần), Nhật ký Biến động Lịch học & Bằng chứng Khảo sát Mốc (kèm Mistake Intelligence)](#34-bounded-context-4-evaluation--4-bảng-lịch-sử-tạm-dừng-báo-cáo-đánh-giá-ai-kèm-phản-tư-tuần-nhật-ký-biến-động-lịch-học--bằng-chứng-khảo-sát-mốc-kèm-mistake-intelligence)
   - 3.5 [Shared Kernel (`shared_kernel` — 6 Bảng): Hàng đợi Sự kiện Giao dịch Outbox, Sổ cái Idempotent Consumer & Điều phối Workflow Bền vững (`workflow_runs`, `workflow_step_executions`), Cấu hình AI & Nhật ký Quản trị](#35-shared-kernel-shared_kernel--6-bảng-hàng-đợi-sự-kiện-giao-dịch-outbox-sổ-cái-idempotent-consumer--điều-phối-workflow-bền-vững-workflow_runs-workflow_step_executions-cấu-hình-ai--nhật-ký-quản-trị)
   - 3.6 [Ma trận Ánh xạ 11 Khái niệm Logic của FocusFlow Learning Intelligence Harness sang 40 Bảng Vật lý](#36-ma-trận-ánh-xạ-11-khái-niệm-logic-của-focusflow-learning-intelligence-harness-sang-40-bảng-vật-lý)
4. [Phân tích Chuẩn hóa Dữ liệu (Database Normalization Analysis - 3NF / BCNF)](#4-phân-tích-chuẩn-hóa-dữ-liệu-database-normalization-analysis---3nf--bcnf)
   - 4.1 [Chứng minh Dạng Chuẩn 1 (1NF), 2 (2NF), 3 (3NF) & Boyce-Codd (BCNF) trên 40 Bảng](#41-chứng-minh-dạng-chuẩn-1-1nf-2-2nf-3-3nf--boyce-codd-bcnf-kết-hợp-controlled-jsonb-value-objects-trên-40-bảng)
   - 4.2 [Cơ chế Ánh xạ Repository giữa Bảng 3NF `availability_slots` và Domain Value Objects (`WeeklySchedule`, `TimeSlot`)](#42-cơ-chế-ánh-xạ-repository-giữa-bảng-3nf-availability_slots-và-domain-value-objects-weeklyschedule-timeslot)
   - 4.3 [Tính Hợp thức của Frozen Baseline (`official_schedules`) và Audit Snapshots trong Lý thuyết Chuẩn hóa](#43-tính-hợp-thức-của-frozen-baseline-official_schedules-và-audit-snapshots-trong-lý-thuyết-chuẩn-hóa)
   - 4.4 [Luận cứ Chuẩn hóa 3NF/BCNF cho 7 Bảng Mới của Learning Intelligence Harness & Sự Tách biệt Khối Lịch Học](#44-luận-cứ-chuẩn-hóa-3nfbcnf-cho-7-bảng-mới-của-learning-intelligence-harness--sự-tách-biệt-khối-lịch-học)
5. [Thiết kế Chỉ mục Hiệu năng & Ràng buộc Toàn vẹn (Indexing & Constraints Strategy)](#5-thiết-kế-chỉ-mục-hiệu-năng--ràng-buộc-toàn-vẹn-indexing--constraints-strategy)
   - 5.1 [Chiến lược B-Tree, Partial Unique, GIN `tsvector` & HNSW `pgvector` Indexes (79 Chỉ mục)](#51-chiến-lược-b-tree-partial-unique-gin-tsvector--hnsw-pgvector-indexes-79-chỉ-mục)
   - 5.2 [Ràng buộc Toàn vẹn Tham chiếu Lai (Hybrid Cascading & Deletion Protection)](#52-ràng-buộc-toàn-vẹn-tham-chiếu-lai-hybrid-cascading--deletion-protection)
6. [Quản trị Giao dịch, Khóa Đồng thời & Transactional Outbox](#6-quản-trị-giao-dịch-khóa-đồng-thời--transactional-outbox)
   - 6.1 [Giao dịch Giữ chỗ Hạn ngạch AI 2 Pha (2-Phase ACID Quota Reservation)](#61-giao-dịch-giữ-chỗ-hạn-ngạch-ai-2-pha-2-phase-acid-quota-reservation---asr-02)
   - 6.2 [Giao dịch Phê duyệt Lịch Xem trước, Ghi `schedule_blocks` & Phát Sự kiện Outbox (`OfficialScheduleAppliedEvent`)](#62-giao-dịch-phê-duyệt-lịch-xem-trước-ghi-schedule_blocks--phát-sự-kiện-outbox-officialscheduleappliedevent)
   - 6.3 [Giao dịch Tịnh tiến Tất định Domino Shift & Ghi Nhật ký `schedule_change_logs` (`BUSR-07`)](#63-giao-dịch-tịnh-tiến-tất-định-domino-shift--ghi-nhật-ký-schedule_change_logs-busr-07)
   - 6.4 [Giao dịch Giám sát Heartbeat & Chốt Phiên Gián đoạn qua Taskiq Scheduler (`BUSR-09`, `OS-01`, `OS-07`)](#64-giao-dịch-giám-sát-heartbeat--chốt-phiên-gián-đoạn-qua-taskiq-scheduler-busr-09-os-01-os-07)
7. [Tập lệnh SQL DDL Khởi tạo Cơ sở Dữ liệu Hoàn chỉnh (PostgreSQL 16 DDL Script)](#7-tập-lệnh-sql-ddl-khởi-tạo-cơ-sở-dữ-liệu-hoàn-chỉnh-postgresql-16-ddl-script)
8. [Ma trận Truy vết từ Yêu cầu SRS v1.3 & Learning Intelligence Harness sang 40 Bảng Cơ sở Dữ liệu](#8-ma-trận-truy-vết-từ-yêu-cầu-srs-v13--learning-intelligence-harness-sang-40-bảng-cơ-sở-dữ-liệu)

---

## 1. Tổng quan & Phương pháp luận Thiết kế Dữ liệu

### 1.1. Yêu cầu từ Giảng viên Hướng dẫn (DB Diagram Vật lý 40 Bảng thay vì Conceptual ERD)
Theo yêu cầu trực tiếp từ Giảng viên Hướng dẫn Đồ án Tốt nghiệp CNTT:
> **Định hướng Học thuật:** Không sử dụng biểu đồ ERD khái niệm hình thoi (Chen notation) mang tính trừu tượng sơ lược. Bắt buộc xây dựng **Sơ đồ Lược đồ Cơ sở Dữ liệu Vật lý (Physical Database Schema Diagram / DB Diagram)** phản ánh chính xác cấu trúc **40 bảng thực tế** trong hệ quản trị PostgreSQL 16 (theo phân rã 4 Bounded Contexts + Shared Kernel: `15 / 10 / 5 / 4 / 6`, bổ sung `notifications` ở migration `0015`, `ai_provider_configs` ở `0024`, `billing_plan_versions` ở `0025`, `user_consents` và `audit_logs` ở `0026`), thể hiện rõ tên bảng, tên cột, kiểu dữ liệu vật lý chuẩn (`UUID`, `VARCHAR`, `TIMESTAMPTZ`, `JSONB`, `BOOLEAN`, `SMALLINT`, `INTEGER`, `BIGINT`, `NUMERIC`, `TSVECTOR`, `vector(768)`), chỉ định Khóa chính (`PK`), Khóa ngoại (`FK`), Ràng buộc duy nhất (`UQ`), Ràng buộc kiểm tra (`CHECK`) và các quan hệ 1:1, 1:N, N:M với ký hiệu Crow's Foot chuẩn mực.

### 1.2. Chiến lược Khóa chính Tuần tự Thời gian (UUIDv7 - RFC 9562) & Extension `pgvector`
Toàn bộ các bảng thực thể trong hệ thống FocusFlow sử dụng kiểu dữ liệu `UUID` cho khóa chính (riêng bảng sổ cái chống lặp `processed_events` sử dụng khóa chính kép `(event_id, handler_name)`, bảng `learning_concepts` dùng `concept_id VARCHAR(120)` và `concept_prerequisites` dùng `(source_concept_id, prerequisite_concept_id)`):
* **Sinh khóa tại Tầng Backend:** Giá trị khóa chính được sinh trực tiếp tại tầng Backend Application (Python FastAPI sử dụng thư viện `uuid_utils` theo chuẩn **RFC 9562 - UUIDv7 Time-Ordered Monotonic**) trước khi thực hiện câu lệnh `INSERT` xuống CSDL.
* **Fallback an toàn tại CSDL:** Tại tầng CSDL PostgreSQL 16, các bảng khai báo `id UUID PRIMARY KEY DEFAULT gen_random_uuid()` đóng vai trò Fallback an toàn khi thao tác chèn trực tiếp bằng SQL script ngoài tầng Application.
* **Tích hợp `pgvector` cho Hybrid RAG ngay trong PostgreSQL 16:** Kích hoạt `CREATE EXTENSION IF NOT EXISTS vector;` ở đầu tệp `schema.sql`. Bảng `knowledge_chunks` kết hợp cột `search_vector TSVECTOR` (chỉ mục GIN) và cột `embedding vector(768)` (chỉ mục HNSW `vector_cosine_ops`) để thực hiện truy xuất ngữ nghĩa lai (Hybrid Keyword + Semantic Retrieval) mà không cần triển khai thêm container Vector DB riêng biệt, giữ vững kiến trúc 4 container Docker Compose.
* **Luận cứ Kỹ thuật & Học thuật (Rubric TC2.3 Mức 5):**
  1. *Khắc phục nhược điểm phân mảnh trang của UUIDv4:* UUIDv4 ngẫu nhiên hoàn toàn làm cho các chỉ mục B-Tree Primary Key bị phân mảnh trang dữ liệu (B-Tree Page Splitting), làm suy giảm nghiêm trọng hiệu năng bộ đệm (Buffer Cache) và I/O khi dữ liệu tăng trưởng.
  2. *Ưu điểm vượt trội của UUIDv7:* Chứa 48-bit timestamp ở phần đầu (Time-Ordered Monotonic), UUIDv7 tự động sắp xếp tăng dần theo thời gian, giúp cây B-Tree luôn được ghi tuần tự vào các trang cuối (Append-only behavior), triệt tiêu phân mảnh trang và tăng tốc độ tra cứu clustered index.
  3. *Bảo mật cao:* Vẫn chứa 74 bits ngẫu nhiên mã hóa mạnh, loại bỏ 100% rủi ro tấn công đoán số thứ tự (ID Enumeration Attack) như khóa tự tăng `SERIAL`/`BIGINT`.

### 1.3. Quy tắc Modular Monolith: Bảo toàn FK Vật lý tại DB nhưng Cấm ORM JOIN Chéo Context
Trong kiến trúc **Context-First Modular Monolith** của FocusFlow, toàn bộ **40 bảng vật lý** cùng cư trú trong schema `public` của một cụm PostgreSQL 16 nhưng được phân định quyền sở hữu nghiêm ngặt về **4 Bounded Contexts + 1 Shared Kernel (`15 / 10 / 5 / 4 / 6`)**:
1. **Tại tầng Cơ sở Dữ liệu Vật lý (Physical DB Level):** Giữ nguyên đầy đủ các ràng buộc **Foreign Key (`FK`) vật lý** giữa các bảng (kể cả các Cross-Context FK như từ `planning.roadmaps` về `account.users`, từ `account.learner_concept_masteries` về `planning.learning_concepts`, từ `planning.schedule_blocks` về `execution.tasks`, từ `execution.tasks` về `planning.roadmaps`/`planning.milestones`/`planning.official_schedules`, từ `evaluation.pause_records` về `planning.roadmaps`, hay các Intra-Context FK như `execution.session_tasks` về `execution.tasks` với `ON DELETE RESTRICT`). Điều này đảm bảo tính toàn vẹn tham chiếu 100% ở mức hệ quản trị CSDL (Defense-in-Depth) và đáp ứng trọn vẹn tiêu chí chuẩn hóa 3NF/BCNF của Hội đồng Chấm Đồ án.
2. **Tại tầng Mã nguồn Ứng dụng (Application & ORM Code Level):** Nghiêm cấm viết các câu lệnh SQLAlchemy ORM `JOIN` hoặc `relationship()` nối trực tiếp giữa các ORM Model thuộc hai Bounded Context khác nhau (được kiểm soát tự động bởi công cụ `import-linter`).
   - Khi một Context cần **đọc dữ liệu** từ Context khác: Bắt buộc gọi qua giao diện truy vấn công khai `public_api.py` (ví dụ: `AvailabilityQueryPort`, `QuotaFacadePort`, `RoadmapTaskQueryPort`, `KnowledgeRetrievalPort`, `LearnerMemoryQueryPort`).
   - Khi một Context cần **kích hoạt hiệu ứng phụ (side-effect)** sang Context khác: Bắt buộc phát sự kiện miền bất đồng bộ qua bảng **`outbox_events`** (Transactional Outbox), được tiếp vận qua **Taskiq Worker (Redis Streams)** và kiểm tra chống xử lý trùng tại bảng **`processed_events`**.

### 1.4. Chiến lược Đa người dùng (Multi-tenant Isolation), Quy ước Định danh & Quản lý Thời gian
* **Cô lập Dữ liệu Đa người dùng:** Sử dụng Single Surrogate FK chuẩn, `user_id` hiện diện tại các bảng gốc (`users`, `learner_profiles`, `webcal_tokens`, `calendar_connections`, `availabilities`, `ai_quotas`, `ai_quota_reservations`, `ai_usage_logs`, `payment_transactions`, `learner_memory_items`, `learner_concept_masteries`, `notifications`, `goals`, `roadmaps`, `schedule_proposals`, `knowledge_sources`, `study_sessions`, `study_notes`, `ai_reviews`, `milestone_proofs`, `workflow_runs`). Việc kiểm tra quyền sở hữu được thực hiện nghiêm ngặt ở Application Service Layer (`WHERE user_id = current_user.id`).
* **Quy ước Định danh (Naming Conventions):**
  * Tên bảng: Chữ thường, số nhiều, nối bằng dấu gạch dưới (`snake_case`).
  * Khóa ngoại: `{tên_bảng_số_ít}_id`, ví dụ: `user_id`, `roadmap_id`, `session_id`, `task_id`, `milestone_id`, `source_id`, `workflow_run_id`.
  * Tiền tố ràng buộc: Khóa chính `pk_`, khóa ngoại `fk_`, duy nhất `uq_`, kiểm tra `chk_`, chỉ mục `idx_`, trigger `trg_`.
  * Trạng thái (Enum/Status): Sử dụng `VARCHAR(...)` kết hợp ràng buộc `CHECK (status IN (...))` thân thiện với công cụ migration Alembic, loại bỏ nguy cơ khóa bảng (Table Lock) của kiểu `CREATE TYPE ... AS ENUM`.
* **Quản lý Thời gian Chuẩn hóa (TIMESTAMPTZ UTC & Timezone):**
  * Toàn bộ các cột mốc thời gian được lưu trữ dưới kiểu `TIMESTAMPTZ` theo giờ phối hợp quốc tế (UTC).
  * Bảng `users` lưu cột `timezone VARCHAR(50) NOT NULL DEFAULT 'Asia/Ho_Chi_Minh'` để chuyển đổi biểu diễn trên giao diện người dùng và tính toán chu kỳ chuyển giao ngày trong tác vụ nền **Taskiq Scheduler**.
  * Hàm trigger `fn_set_updated_at()` tự động cập nhật `updated_at = NOW()` trước mỗi thao tác `UPDATE` trên tất cả **26 bảng** có cột `updated_at`.

---

## 2. Sơ đồ Lược đồ Cơ sở Dữ liệu Vật lý (Physical Database Schema Diagram - 40 Bảng)

> **Tệp mã nguồn DBML độc lập (tương thích 100% dbdiagram.io):** [`docs/database/schema.dbml`](schema.dbml)  
> **Tệp mã nguồn PlantUML ERD:** [`docs/database/database-schema.puml`](database-schema.puml)  
> **Hình ảnh sơ đồ CSDL vật lý:**  
> ![FocusFlow Database Diagram](images/FocusFlow_Database_Diagram.png)

### 2.1. Sơ đồ Mermaid Database Schema (Chuẩn Crow's Foot - 40 Bảng)

```mermaid
erDiagram
    users ||--o| learner_profiles : "user_id (1:0..1)"
    users ||--o| webcal_tokens : "user_id (1:0..1)"
    users ||--o{ calendar_connections : "user_id (1:N)"
    users ||--o| availabilities : "user_id (1:0..1)"
    availabilities ||--o{ availability_slots : "availability_id (1:N)"
    users ||--o| ai_quotas : "user_id (1:0..1)"
    ai_quotas ||--o{ ai_quota_reservations : "quota_id (1:N)"
    users ||--o{ ai_quota_reservations : "user_id (1:N)"
    users ||--o{ ai_usage_logs : "user_id (1:N)"
    users |o--o{ payment_transactions : "reconciled_by_admin_id (0..1:N)"
    users ||--o{ payment_transactions : "user_id (1:N)"
    users ||--o{ learner_memory_items : "user_id (1:N)"
    users ||--o{ learner_concept_masteries : "user_id (1:N)"
    users ||--o{ notifications : "user_id (1:N)"
    users ||--o{ user_consents : "user_id (1:N)"
    users ||--o{ goals : "user_id (1:N)"
    goals ||--o{ roadmaps : "goal_id (1:N)"
    users ||--o{ roadmaps : "user_id (1:N)"
    roadmaps ||--o{ milestones : "roadmap_id (1:N)"
    roadmaps ||--o| official_schedules : "roadmap_id (1:0..1)"
    roadmaps ||--o{ schedule_proposals : "roadmap_id (1:N)"
    users ||--o{ schedule_proposals : "user_id (1:N)"
    learning_concepts ||--o{ concept_prerequisites : "prerequisite_concept_id (1:N)"
    learning_concepts ||--o{ concept_prerequisites : "source_concept_id (1:N)"
    goals ||--o{ knowledge_sources : "goal_id (1:N)"
    users ||--o{ knowledge_sources : "user_id (1:N)"
    goals ||--o{ knowledge_chunks : "goal_id (1:N)"
    knowledge_sources ||--o{ knowledge_chunks : "source_id (1:N)"
    roadmaps ||--o{ schedule_blocks : "roadmap_id (1:N)"
    official_schedules ||--o{ schedule_blocks : "official_schedule_id (1:N)"
    tasks |o--o{ schedule_blocks : "task_id (0..1:N)"
    learning_concepts |o--o{ tasks : "concept_id (0..1:N)"
    milestones ||--o{ tasks : "milestone_id (1:N)"
    official_schedules |o--o{ tasks : "official_schedule_id (0..1:N)"
    tasks |o--o{ tasks : "parent_task_id (0..1:N)"
    roadmaps ||--o{ tasks : "roadmap_id (1:N)"
    tasks ||--o{ task_dependencies : "predecessor_id (1:N)"
    roadmaps ||--o{ task_dependencies : "roadmap_id (1:N)"
    tasks ||--o{ task_dependencies : "successor_id (1:N)"
    roadmaps ||--o{ study_sessions : "roadmap_id (1:N)"
    users ||--o{ study_sessions : "user_id (1:N)"
    study_sessions ||--o{ session_tasks : "session_id (1:N)"
    tasks ||--o{ session_tasks : "task_id (1:N)"
    study_sessions |o--o{ study_notes : "session_id (0..1:N)"
    tasks |o--o{ study_notes : "task_id (0..1:N)"
    users ||--o{ study_notes : "user_id (1:N)"
    roadmaps ||--o{ pause_records : "roadmap_id (1:N)"
    milestones |o--o{ ai_reviews : "milestone_id (0..1:N)"
    roadmaps ||--o{ ai_reviews : "roadmap_id (1:N)"
    users ||--o{ ai_reviews : "user_id (1:N)"
    roadmaps ||--o{ schedule_change_logs : "roadmap_id (1:N)"
    official_schedules |o--o{ schedule_change_logs : "schedule_id (0..1:N)"
    tasks |o--o{ schedule_change_logs : "task_id (0..1:N)"
    milestones ||--o{ milestone_proofs : "milestone_id (1:N)"
    users ||--o{ milestone_proofs : "user_id (1:N)"
    outbox_events ||--o{ processed_events : "event_id (1:N)"
    goals |o--o{ workflow_runs : "goal_id (0..1:N)"
    roadmaps |o--o{ workflow_runs : "roadmap_id (0..1:N)"
    users ||--o{ workflow_runs : "user_id (1:N)"
    ai_usage_logs |o--o{ workflow_step_executions : "ai_usage_log_id (0..1:N)"
    workflow_runs ||--o{ workflow_step_executions : "workflow_run_id (1:N)"

    users {
        uuid id PK
        varchar email UK
        varchar password_hash
        varchar full_name
        varchar timezone
        varchar role
        varchar tier
        boolean is_locked
        timestamptz created_at
        timestamptz updated_at
        timestamptz premium_expires_at
        boolean learner_memory_enabled
        boolean analytics_consent_enabled
        boolean processing_restricted
        boolean age_verified_16_plus
        varchar privacy_policy_version
        timestamptz deleted_at
    }

    learner_profiles {
        uuid id PK
        uuid user_id FK, UK
        integer optimal_focus_duration_mins
        jsonb peak_productivity_slots
        numeric estimation_bias_factor
        numeric weekly_completion_rate
        integer total_completed_sessions
        boolean is_cold_start
        timestamptz last_aggregated_at
        timestamptz created_at
        timestamptz updated_at
    }

    webcal_tokens {
        uuid id PK
        uuid user_id FK, UK
        varchar token_hash UK
        text oauth_refresh_token_encrypted
        varchar external_calendar_id
        boolean is_active
        timestamptz last_used_at
        timestamptz rotated_at
        timestamptz created_at
        timestamptz updated_at
    }

    calendar_connections {
        uuid id PK
        uuid user_id FK
        varchar provider
        varchar external_calendar_id
        text oauth_refresh_token_encrypted
        varchar sync_status
        text sync_token
        varchar channel_id
        varchar resource_id
        varchar channel_token_hash
        timestamptz channel_expiration
        jsonb source_calendars_json
        jsonb sync_metadata_json
        timestamptz last_synced_at
        text error_detail
        timestamptz created_at
        timestamptz updated_at
    }

    availabilities {
        uuid id PK
        uuid user_id FK, UK
        varchar mode
        varchar calendar_integration_mode
        jsonb daily_quotas
        integer min_session_minutes
        timestamptz created_at
        timestamptz updated_at
    }

    availability_slots {
        uuid id PK
        uuid availability_id FK
        smallint day_of_week
        time start_time
        time end_time
        smallint end_day_offset
        varchar slot_type
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
        varchar energy_level
    }

    ai_quotas {
        uuid id PK
        uuid user_id FK, UK
        integer monthly_limit
        integer used_calls
        integer reserved_calls
        bigint tokens_consumed
        timestamptz cycle_start
        timestamptz cycle_end
        timestamptz created_at
        timestamptz updated_at
    }

    ai_quota_reservations {
        uuid id PK
        uuid quota_id FK
        uuid user_id FK
        varchar operation_type
        varchar status
        integer tokens_reserved
        timestamptz expires_at
        timestamptz created_at
        timestamptz resolved_at
    }

    ai_usage_logs {
        uuid id PK
        uuid user_id FK
        varchar action_type
        varchar model_name
        integer prompt_tokens
        integer completion_tokens
        integer total_tokens
        integer latency_ms
        varchar status
        text error_message
        timestamptz created_at
        numeric estimated_cost_usd
        varchar error_code
        varchar idempotency_key
        jsonb audit_metadata
    }

    payment_transactions {
        uuid id PK
        uuid user_id FK
        varchar transaction_ref UK
        varchar gateway_provider
        integer amount_vnd
        varchar currency
        varchar status
        text qr_code_url
        boolean webhook_signature_verified
        timestamptz paid_at
        timestamptz created_at
        timestamptz updated_at
        varchar payment_method
        varchar plan_code
        timestamptz expires_at
        text checkout_url
        text qr_code_data
        varchar provider_order_id
        varchar provider_txn_id
        jsonb payment_instructions
        varchar failure_reason
        boolean late_payment_reconciled
        boolean manual_reconciled
        varchar bank_ref_code
        text reconciliation_reason
        uuid reconciled_by_admin_id FK
        timestamptz reconciled_at
        jsonb plan_snapshot
    }

    learner_memory_items {
        uuid id PK
        uuid user_id FK
        varchar memory_key
        jsonb value
        varchar category
        varchar epistemic_level
        double confidence
        integer sample_size
        jsonb evidence
        timestamptz observation_started_at
        timestamptz observation_ended_at
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }

    learner_concept_masteries {
        uuid id PK
        uuid user_id FK
        varchar concept_key
        numeric mastery_score
        integer evidence_count
        varchar last_evidence_type
        timestamptz updated_at
        varchar mastery_level
        timestamptz next_review_at
        integer review_interval_days
        integer consecutive_passes
        jsonb mistake_pattern_summary
        timestamptz created_at
    }

    notifications {
        uuid id PK
        uuid user_id FK
        uuid event_id
        varchar notification_type
        varchar title
        text content
        varchar resource_url
        boolean is_read
        timestamptz read_at
        timestamptz created_at
        timestamptz updated_at
    }

    billing_plan_versions {
        integer version PK
        jsonb catalog
        uuid updated_by
        timestamptz created_at
    }

    user_consents {
        uuid id PK
        uuid user_id FK
        varchar purpose
        boolean granted
        varchar policy_version
        varchar source
        varchar ip_hash
        varchar user_agent
        timestamptz created_at
    }

    goals {
        uuid id PK
        uuid user_id FK
        text title
        text raw_description
        date target_date
        varchar status
        timestamptz created_at
        timestamptz updated_at
        varchar prior_knowledge_level
        text clarification_context
    }

    roadmaps {
        uuid id PK
        uuid user_id FK
        uuid goal_id FK
        varchar title
        text description
        varchar status
        date start_date
        date target_date
        timestamptz created_at
        timestamptz updated_at
        smallint weekly_reschedule_budget
        smallint weekly_reschedule_used
        date budget_week_start
        timestamptz last_study_activity_at
        integer reset_ritual_count
        jsonb planning_metadata
    }

    milestones {
        uuid id PK
        uuid roadmap_id FK
        integer sequence_order
        varchar title
        text description
        varchar status
        timestamptz created_at
        timestamptz updated_at
        varchar proof_status
        jsonb learning_outcomes
        text completion_criteria
        integer estimated_effort_minutes
        jsonb required_concepts
        jsonb unverified_concepts
        jsonb prerequisite_milestone_ids
        varchar phase_name
        integer phase_order
    }

    official_schedules {
        uuid id PK
        uuid roadmap_id FK, UK
        integer total_sessions
        integer total_planned_minutes
        timestamptz activated_at
        timestamptz created_at
        timestamptz updated_at
        integer buffer_minutes_per_week
        smallint recovery_window_days
        integer daily_workload_cap_minutes
        numeric stability_weight
    }

    schedule_proposals {
        uuid id PK
        uuid roadmap_id FK
        uuid user_id FK
        jsonb proposal_data
        varchar status
        timestamptz applied_at
        timestamptz created_at
        timestamptz updated_at
        varchar proposal_type
        jsonb original_proposal_data
        integer user_edit_count
        jsonb pedagogical_warnings
    }

    learning_concepts {
        varchar concept_id PK
        varchar title
        text summary
        varchar domain
        varchar difficulty_level
        integer estimated_effort_minutes
        jsonb keywords
        jsonb learning_outcomes
        varchar verification_status
        varchar version
        timestamptz created_at
        timestamptz updated_at
    }

    concept_prerequisites {
        varchar source_concept_id PK, FK
        varchar prerequisite_concept_id PK, FK
        varchar relation_type
        text rationale
        timestamptz created_at
    }

    knowledge_sources {
        uuid id PK
        uuid user_id FK
        uuid goal_id FK
        varchar source_type
        varchar title
        text source_uri
        varchar content_hash
        varchar ingestion_status
        integer chunk_count
        jsonb provenance_metadata
        text error_detail
        timestamptz created_at
        timestamptz updated_at
    }

    knowledge_chunks {
        uuid id PK
        uuid source_id FK
        uuid goal_id FK
        integer chunk_index
        varchar section_title
        integer page_number
        text content
        integer token_count
        tsvector search_vector
        vector embedding
        jsonb provenance_json
        timestamptz created_at
    }

    schedule_blocks {
        uuid id PK
        uuid roadmap_id FK
        uuid official_schedule_id FK
        uuid task_id FK
        smallint sequence_in_task
        varchar block_type
        date block_date
        timestamptz start_time
        timestamptz end_time
        integer scheduled_duration_minutes
        boolean is_protected
        varchar status
        varchar external_calendar_event_id
        varchar etag
        varchar sync_status
        timestamptz last_synced_at
        text placement_rationale
        timestamptz created_at
        timestamptz updated_at
    }

    tasks {
        uuid id PK
        uuid roadmap_id FK
        uuid milestone_id FK
        uuid official_schedule_id FK
        varchar title
        text description
        integer estimated_minutes
        date scheduled_date
        timestamptz scheduled_start
        timestamptz scheduled_end
        varchar status
        timestamptz completed_at
        integer reschedule_count
        timestamptz created_at
        timestamptz updated_at
        uuid parent_task_id FK
        varchar concept_id FK
        jsonb learning_resources_json
        varchar task_kind
    }

    task_dependencies {
        uuid id PK
        uuid predecessor_id FK
        uuid successor_id FK
        uuid roadmap_id FK
        boolean is_mandatory
        timestamptz created_at
    }

    study_sessions {
        uuid id PK
        uuid user_id FK
        uuid roadmap_id FK
        timestamptz started_at
        timestamptz ended_at
        integer planned_minutes
        integer actual_minutes
        varchar status
        timestamptz last_heartbeat_at
        timestamptz created_at
        timestamptz updated_at
        varchar session_mode
        boolean pending_takeaway
        varchar checkin_time_sufficiency
        smallint checkin_perceived_difficulty
        smallint checkin_focus_level
    }

    session_tasks {
        uuid id PK
        uuid session_id FK
        uuid task_id FK
        integer allocated_minutes
        integer actual_minutes
        varchar status_after_session
        text notes
        timestamptz created_at
        timestamptz updated_at
    }

    study_notes {
        uuid id PK
        uuid user_id FK
        uuid session_id FK
        uuid task_id FK
        varchar note_type
        text content
        timestamptz created_at
        timestamptz updated_at
        smallint self_confidence
        numeric ai_evidence_score
        varchar alignment_flag
        varchar verification_status
    }

    pause_records {
        uuid id PK
        uuid roadmap_id FK
        date pause_start_date
        date pause_end_date
        integer shifted_days
        text reason
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }

    ai_reviews {
        uuid id PK
        uuid roadmap_id FK
        uuid user_id FK
        uuid milestone_id FK
        varchar review_cycle
        date period_start
        date period_end
        jsonb quantitative_summary
        text strengths_feedback
        text bottlenecks_feedback
        text action_recommendations
        varchar model_used
        timestamptz generated_at
        timestamptz created_at
        timestamptz updated_at
        jsonb user_reflection_payload
        jsonb action_items
        jsonb action_followup
    }

    schedule_change_logs {
        uuid id PK
        uuid roadmap_id FK
        uuid schedule_id FK
        uuid task_id FK
        varchar trigger_type
        text reason
        integer affected_tasks_count
        integer total_shifted_minutes
        jsonb diff_payload
        timestamptz created_at
        varchar disruption_category
        boolean counts_toward_budget
    }

    milestone_proofs {
        uuid id PK
        uuid milestone_id FK
        uuid user_id FK
        varchar status
        jsonb questions
        jsonb answers
        integer score
        numeric confidence
        text corrective_action
        timestamptz created_at
        timestamptz submitted_at
        integer attempt_no
        jsonb question_meta
        jsonb question_scores
        jsonb answer_evidence
        jsonb mistake_taxonomy_json
        jsonb takeaway_alignment
        jsonb grounding_snapshot
        timestamptz next_attempt_allowed_at
        timestamptz graded_at
    }

    outbox_events {
        uuid id PK
        varchar aggregate_type
        uuid aggregate_id
        varchar event_type
        jsonb payload
        varchar status
        integer retry_count
        varchar correlation_id
        timestamptz created_at
        timestamptz published_at
    }

    processed_events {
        uuid event_id PK, FK
        varchar handler_name PK
        timestamptz processed_at
    }

    workflow_runs {
        uuid id PK
        uuid user_id FK
        uuid goal_id FK
        uuid roadmap_id FK
        varchar workflow_type
        varchar current_step
        varchar status
        jsonb context_snapshot
        text error_detail
        timestamptz started_at
        timestamptz paused_at
        timestamptz completed_at
        timestamptz created_at
        timestamptz updated_at
    }

    workflow_step_executions {
        uuid id PK
        uuid workflow_run_id FK
        varchar step_name
        smallint step_order
        varchar status
        jsonb input_summary
        jsonb output_payload
        uuid ai_usage_log_id FK
        smallint retry_count
        timestamptz started_at
        timestamptz completed_at
    }

    ai_provider_configs {
        uuid id PK
        varchar provider
        varchar base_url
        text api_key_encrypted
        varchar api_key_last4
        varchar model
        varchar model_low
        varchar model_medium
        varchar model_high
        varchar thinking_control
        boolean is_active
        integer version
        uuid updated_by_user_id
        timestamptz created_at
        timestamptz updated_at
        numeric input_price_per_million
        numeric cached_input_price_per_million
        numeric output_price_per_million
    }

    audit_logs {
        uuid id PK
        uuid actor_user_id
        uuid target_user_id
        varchar action
        varchar resource_type
        varchar resource_id
        text reason
        jsonb metadata_json
        timestamptz created_at
    }
```

---

### 2.2. Mã nguồn DBML (Database Markup Language cho dbdiagram.io - 40 Bảng)

```dbml
Project FocusFlow_v3_5 {
  database_type: 'PostgreSQL 16'
  Note: '''
    # FocusFlow Physical Database Schema v3.5
    - Migration head: 0028_drop_notification_prefs
    - 40 bảng: account (15), planning (10), execution (5), evaluation (4), shared_kernel (6)
    - 61 khóa ngoại, 79 chỉ mục CREATE INDEX, 27 trigger updated_at
    - Khóa chính UUIDv7 sinh tại backend; pgvector + tsvector cho Hybrid RAG
  '''
}

// ============================================================================
// BOUNDED CONTEXT 1: ACCOUNT (15 TABLES)
// ============================================================================

Table users {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  email varchar(255) [not null, unique, note: 'Email đăng nhập, duy nhất không phân biệt hoa thường']
  password_hash varchar(255) [not null, note: 'Mật khẩu băm Argon2id']
  full_name varchar(100) [not null, note: 'Họ tên hiển thị']
  timezone varchar(50) [not null, default: 'Asia/Ho_Chi_Minh', note: 'Múi giờ IANA, căn cứ để tính “hôm nay”']
  role varchar(20) [not null, default: 'LEARNER', note: 'Vai trò: LEARNER, ADMIN']
  tier varchar(20) [not null, default: 'FREE', note: 'Gói dịch vụ: FREE, PREMIUM']
  is_locked boolean [not null, default: false, note: 'Tài khoản bị quản trị viên khóa']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  premium_expires_at timestamptz [note: 'Hạn gói Premium']
  learner_memory_enabled boolean [not null, default: true, note: 'Cho phép dùng bộ nhớ người học để cá nhân hóa']
  analytics_consent_enabled boolean [not null, default: false, note: 'Đồng ý phân tích sử dụng']
  processing_restricted boolean [not null, default: false, note: 'Yêu cầu hạn chế xử lý dữ liệu']
  age_verified_16_plus boolean [not null, default: false, note: 'Đã xác nhận đủ 16 tuổi']
  privacy_policy_version varchar(32) [note: 'Phiên bản chính sách đã đồng ý']
  deleted_at timestamptz [note: 'Thời điểm xóa, ẩn danh tài khoản']

  indexes {
    (tier, premium_expires_at) [name: 'idx_users_premium_expires', type: btree, note: 'WHERE ((tier = \'PREMIUM\') AND (premium_expires_at IS NOT NULL))']
    (`lower((email))`) [unique, name: 'uq_users_lower_email', type: btree]
  }

  Note: '''
    Tài khoản, vai trò, gói, múi giờ và lựa chọn riêng tư.
    - chk_users_role: CHECK (role IN ('LEARNER', 'ADMIN'))
    - chk_users_tier: CHECK (tier IN ('FREE', 'PREMIUM'))
  '''
}

Table learner_profiles {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, unique, note: 'Người dùng sở hữu bản ghi']
  optimal_focus_duration_mins integer [not null, default: 25, note: 'Thời lượng tập trung phù hợp (phút)']
  peak_productivity_slots jsonb [not null, default: '["MORNING", "EVENING"]', note: 'Khung giờ có tỷ lệ hoàn thành cao']
  estimation_bias_factor numeric(4,2) [not null, default: 1.00, note: 'Tỷ lệ thời gian thực tế trên ước lượng']
  weekly_completion_rate numeric(5,2) [not null, default: 0.00, note: 'Tỷ lệ hoàn thành trong tuần (%)']
  total_completed_sessions integer [not null, default: 0, note: 'Tổng số phiên hoàn thành']
  is_cold_start boolean [not null, default: true, note: 'Chưa đủ dữ liệu, dưới 3 phiên hoàn thành']
  last_aggregated_at timestamptz [default: `now()`, note: 'Thời điểm Taskiq Worker chạy tổng hợp chỉ số gần nhất']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  Note: '''
    Hồ sơ thói quen học tổng hợp từ phiên học.
    - chk_learner_profiles_bias: CHECK ((estimation_bias_factor >= 0.50) AND (estimation_bias_factor <= 2.00))
    - chk_learner_profiles_duration: CHECK ((optimal_focus_duration_mins >= 15) AND (optimal_focus_duration_mins <= 120))
    - chk_learner_profiles_rate: CHECK ((weekly_completion_rate >= 0.00) AND (weekly_completion_rate <= 100.00))
    - chk_learner_profiles_sessions: CHECK (total_completed_sessions >= 0)
  '''
}

Table webcal_tokens {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, unique, note: 'Người dùng sở hữu bản ghi']
  token_hash varchar(64) [not null, unique, note: 'Bản băm SHA-256 của token 32 byte ngẫu nhiên']
  oauth_refresh_token_encrypted text [note: 'Cột dự phòng, token mã hóa Fernet']
  external_calendar_id varchar(255) [note: 'Cột dự phòng, mã lịch ngoài']
  is_active boolean [not null, default: true, note: 'Trạng thái hiệu lực; chuyển sang FALSE khi người học thu hồi token']
  last_used_at timestamptz [note: 'Thời điểm ứng dụng lịch ngoại vi đồng bộ feed gần nhất']
  rotated_at timestamptz [note: 'Thời điểm đặt lại token gần nhất']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  Note: '''
    Token nguồn lịch WebCal, chỉ lưu bản băm SHA-256.
    - chk_webcal_tokens_hash: CHECK (token_hash ~ '^[0-9a-f]{64}$')
  '''
}

Table calendar_connections {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  provider varchar(30) [not null, default: 'GOOGLE', note: 'Nhà cung cấp lịch; mã nguồn hiện chỉ có Google: GOOGLE, OUTLOOK']
  external_calendar_id varchar(255) [not null, default: 'primary', note: 'Lịch đích, mặc định primary']
  oauth_refresh_token_encrypted text [not null, note: 'Refresh token OAuth mã hóa Fernet']
  sync_status varchar(20) [not null, default: 'ACTIVE', note: 'Trạng thái đồng bộ lịch: ACTIVE, REVOKED, ERROR']
  sync_token text [note: 'syncToken của Google cho lần đồng bộ gia tăng kế tiếp']
  channel_id varchar(255) [note: 'Mã kênh nhận thông báo đẩy']
  resource_id varchar(255) [note: 'Mã tài nguyên Google gắn với kênh']
  channel_token_hash varchar(64) [note: 'Bản băm token xác thực kênh']
  channel_expiration timestamptz [note: 'Thời điểm kênh hết hạn, tác vụ nền gia hạn trước']
  source_calendars_json jsonb [not null, default: '["primary"]', note: 'Các lịch nguồn dùng để đọc giờ bận']
  sync_metadata_json jsonb [not null, default: '{}', note: 'Dữ liệu phụ của quá trình đồng bộ']
  last_synced_at timestamptz [note: 'Thời điểm đồng bộ 2 chiều thành công gần nhất']
  error_detail text [note: 'Chi tiết thông báo lỗi nếu đồng bộ thất bại']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (user_id, provider) [unique, name: 'uq_calendar_connections_user_provider']
    (channel_id) [name: 'idx_calendar_connections_channel', type: btree, note: 'WHERE (channel_id IS NOT NULL)']
    (user_id, sync_status) [name: 'idx_calendar_connections_user_status', type: btree]
  }

  Note: '''
    Kết nối OAuth hai chiều với Google Calendar.
    - chk_calendar_connections_provider: CHECK (provider IN ('GOOGLE', 'OUTLOOK'))
    - chk_calendar_connections_status: CHECK (sync_status IN ('ACTIVE', 'REVOKED', 'ERROR'))
  '''
}

Table availabilities {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, unique, note: 'Người dùng sở hữu bản ghi']
  mode varchar(20) [not null, default: 'MODE_A', note: 'Chế độ khai báo: MODE_A, MODE_B']
  calendar_integration_mode varchar(20) [not null, default: 'NONE', note: 'Mức tích hợp lịch ngoài: NONE, EXPORT_ICS, CONNECTED']
  daily_quotas jsonb [not null, default: '{}', note: 'Số giờ học từng ngày trong tuần, dùng cho Mode A']
  min_session_minutes integer [not null, default: 30, note: 'Thời lượng phiên học tối thiểu khả thi']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  Note: '''
    Cấu hình thời gian rảnh Mode A hoặc Mode B.
    - chk_availabilities_cal_mode: CHECK (calendar_integration_mode IN ('NONE', 'EXPORT_ICS', 'CONNECTED'))
    - chk_availabilities_min_session: CHECK ((min_session_minutes >= 15) AND (min_session_minutes <= 120))
    - chk_availabilities_mode: CHECK (mode IN ('MODE_A', 'MODE_B'))
  '''
}

Table availability_slots {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  availability_id uuid [not null, note: 'Khóa ngoại tới cấu hình rảnh cha']
  day_of_week smallint [not null, note: 'Ngày trong tuần, 0 là Thứ Hai']
  start_time time [not null, note: 'Giờ bắt đầu khung thời gian rảnh']
  end_time time [not null, note: 'Giờ kết thúc khung thời gian rảnh']
  end_day_offset smallint [not null, default: '0', note: '1 nếu khung kéo qua nửa đêm: 0, 1']
  slot_type varchar(20) [not null, default: 'ALLOWED', note: 'Khung cho phép hoặc khung cố định: ALLOWED, FIXED']
  is_active boolean [not null, default: true, note: 'Trạng thái bật/tắt của khung giờ rảnh này']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  energy_level varchar(10) [not null, default: 'MEDIUM', note: 'Mức năng lượng tự khai báo']

  indexes {
    (availability_id, day_of_week) [name: 'idx_avail_slots_availability_day', type: btree]
  }

  Note: '''
    Các khung giờ rảnh trong tuần kèm mức năng lượng.
    - chk_avail_slots_day: CHECK ((day_of_week >= 0) AND (day_of_week <= 6))
    - chk_avail_slots_energy: CHECK (energy_level IN ('LOW', 'MEDIUM', 'HIGH'))
    - chk_avail_slots_offset: CHECK (end_day_offset IN (0, 1))
    - chk_avail_slots_time: CHECK ((end_day_offset = 1) OR (end_time > start_time))
    - chk_avail_slots_type: CHECK (slot_type IN ('ALLOWED', 'FIXED'))
  '''
}

Table ai_quotas {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, unique, note: 'Người dùng sở hữu bản ghi']
  monthly_limit integer [not null, default: 30, note: 'Định mức gọi AI tối đa trong chu kỳ']
  used_calls integer [not null, default: 0, note: 'Số lượt gọi AI đã thực thi và commit thành công trong chu kỳ']
  reserved_calls integer [not null, default: 0, note: 'Số lượt gọi AI đang tạm giữ chỗ (RESERVED) chờ LLM phản hồi']
  tokens_consumed bigint [not null, default: `'0'::bigint`, note: 'Tổng token tiêu thụ trong chu kỳ (kiểu BIGINT chống tràn số)']
  cycle_start timestamptz [not null, note: 'Thời điểm bắt đầu chu kỳ (đầu tháng)']
  cycle_end timestamptz [not null, note: 'Thời điểm kết thúc chu kỳ (cuối tháng)']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  Note: '''
    Hạn ngạch lượt gọi AI theo tháng, có bộ đếm giữ chỗ.
    - chk_ai_quotas_cycle: CHECK (cycle_end > cycle_start)
    - chk_ai_quotas_limit: CHECK ((used_calls + reserved_calls) <= monthly_limit)
    - chk_ai_quotas_monthly_limit: CHECK (monthly_limit > 0)
    - chk_ai_quotas_reserved_calls: CHECK (reserved_calls >= 0)
    - chk_ai_quotas_tokens: CHECK (tokens_consumed >= 0)
    - chk_ai_quotas_used_calls: CHECK (used_calls >= 0)
  '''
}

Table ai_quota_reservations {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  quota_id uuid [not null, note: 'Khóa ngoại tham chiếu bản ghi hạn ngạch gốc']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  operation_type varchar(50) [not null, note: 'Loại thao tác yêu cầu giữ chỗ (ví dụ: ROADMAP_GENERATION, SCHEDULE_PROPOSAL, KNOWLEDGE_INGESTION)']
  status varchar(20) [not null, default: 'RESERVED', note: 'Trạng thái vòng đời của bản ghi giữ chỗ: RESERVED, COMMITTED, RELEASED, EXPIRED']
  tokens_reserved integer [not null, default: 0, note: 'Số lượng token tạm ước tính/giữ chỗ']
  expires_at timestamptz [not null, note: 'Thời điểm hết hạn giữ chỗ (mặc định created_at + 5 phút (300 giây))']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  resolved_at timestamptz [note: 'Thời điểm chốt Pha 2 (COMMITTED, RELEASED hoặc EXPIRED)']

  indexes {
    (quota_id) [name: 'idx_ai_quota_reservations_quota_id', type: btree]
    (expires_at) [name: 'idx_quota_reservations_cleanup', type: btree, note: 'WHERE (status = \'RESERVED\')']
    (user_id, status, created_at) [name: 'idx_quota_reservations_user_status', type: btree, note: 'created_at DESC']
  }

  Note: '''
    Từng lượt giữ chỗ hạn ngạch hai pha.
    - chk_ai_quota_res_resolved: CHECK (((status = 'RESERVED') AND (resolved_at IS NULL)) OR ((status <> 'RESERVED') AND (resolved_at IS NOT NULL)))
    - chk_ai_quota_res_status: CHECK (status IN ('RESERVED', 'COMMITTED', 'RELEASED', 'EXPIRED'))
    - chk_ai_quota_res_tokens: CHECK (tokens_reserved >= 0)
  '''
}

Table ai_usage_logs {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  action_type varchar(50) [not null, note: 'Nghiệp vụ gọi AI: ROADMAP_GENERATION, SCHEDULE_PROPOSAL, AI_REVIEW_WEEKLY, AI_REVIEW_MILESTONE, MILESTONE_BREAKDOWN, CHAT_ASSISTANT, KNOWLEDGE_INGESTION, WHAT_IF_SIMULATION, OVERDUE_RECOVERY, RESET_RITUAL, CONTINUOUS_LEARNING, GOAL_CLARIFICATION']
  model_name varchar(100) [not null, default: 'gpt-4o-mini', note: 'Mô hình đã xử lý']
  prompt_tokens integer [not null, default: 0, note: 'Số lượng token đầu vào (prompt)']
  completion_tokens integer [not null, default: 0, note: 'Số lượng token đầu ra (completion)']
  total_tokens integer [not null, default: 0, note: 'Tổng số token tiêu thụ của lượt gọi']
  latency_ms integer [not null, default: 0, note: 'Thời gian phản hồi tính bằng mili-giây']
  status varchar(20) [not null, default: 'SUCCESS', note: 'Kết quả gọi: \'SUCCESS\', \'FAILED\', \'RATE_LIMITED\', \'TIMEOUT\'']
  error_message text [note: 'Chi tiết thông báo lỗi nếu gọi thất bại']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  estimated_cost_usd numeric(12,6) [not null, default: '0', note: 'Chi phí ước tính tính bằng USD dựa trên định mức giá token của model']
  error_code varchar(80) [note: 'Mã lỗi đã chuẩn hóa']
  idempotency_key varchar(255) [note: 'Khóa lũy đẳng của từng lượt thử']
  audit_metadata jsonb [note: 'Dữ liệu kiểm toán chi phí: mô hình yêu cầu và thực tế, phiên bản giá, mức đầy đủ của số liệu']

  indexes {
    (user_id, action_type, created_at) [name: 'idx_ai_usage_logs_user_action', type: btree, note: 'created_at DESC']
    (idempotency_key) [unique, name: 'uq_ai_usage_logs_idempotency_key', type: btree, note: 'WHERE (idempotency_key IS NOT NULL)']
  }

  Note: '''
    Nhật ký từng lượt gọi LLM: nghiệp vụ, token, độ trễ, chi phí, kết quả.
    - chk_ai_usage_logs_action: CHECK (action_type IN ('ROADMAP_GENERATION', 'SCHEDULE_PROPOSAL', 'AI_REVIEW_WEEKLY', 'AI_REVIEW_MILESTONE', 'MILESTONE_BREAKDOWN', 'CHAT_ASSISTANT', 'KNOWLEDGE_INGESTION', 'WHAT_IF_SIMULATION', 'OVERDUE_RECOVERY', 'CONTINUOUS_LEARNING', 'GOAL_CLARIFICATION', 'RESET_RITUAL'))
    - chk_ai_usage_logs_latency: CHECK (latency_ms >= 0)
    - chk_ai_usage_logs_status: CHECK (status IN ('SUCCESS', 'FAILED', 'RATE_LIMITED', 'TIMEOUT'))
    - chk_ai_usage_logs_tokens: CHECK ((prompt_tokens >= 0) AND (completion_tokens >= 0) AND (total_tokens >= 0))
  '''
}

Table payment_transactions {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  transaction_ref varchar(100) [not null, unique, note: 'Mã đơn hàng duy nhất']
  gateway_provider varchar(20) [not null, default: 'PAYOS', note: 'Cổng thanh toán; mã nguồn hiện chỉ có PayOS: PAYOS, MOMO, VNPAY']
  amount_vnd integer [not null, note: 'Số tiền thanh toán tính bằng Đồng Việt Nam']
  currency varchar(10) [not null, default: 'VND', note: 'Đơn vị tiền tệ thanh toán']
  status varchar(20) [not null, default: 'PENDING', note: 'Trạng thái vòng đời của giao dịch: PENDING, PAID, FAILED, CANCELLED, EXPIRED']
  qr_code_url text [note: 'Liên kết ảnh QR']
  webhook_signature_verified boolean [not null, default: false, note: 'Cờ xác nhận chữ ký số Webhook HMAC-SHA256 đã được kiểm tra hợp lệ']
  paid_at timestamptz [note: 'Thời điểm thanh toán thành công']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  payment_method varchar(20) [not null, default: 'VIETQR', note: 'Phương thức thanh toán: VIETQR, MOMO, VNPAY']
  plan_code varchar(32) [not null, default: 'PREMIUM_MONTHLY', note: 'Mã gói: PREMIUM_MONTHLY, PREMIUM_YEARLY']
  expires_at timestamptz [not null, note: 'Hạn thanh toán, 15 phút sau khi tạo']
  checkout_url text [note: 'Liên kết trang thanh toán']
  qr_code_data text [note: 'Chuỗi dữ liệu VietQR']
  provider_order_id varchar(100) [note: 'Mã đơn phía cổng']
  provider_txn_id varchar(100) [note: 'Mã giao dịch phía cổng']
  payment_instructions jsonb [note: 'Thông tin chuyển khoản hiển thị cho người học']
  failure_reason varchar(255) [note: 'Lý do thất bại']
  late_payment_reconciled boolean [not null, default: false, note: 'Đã ghi nhận thanh toán đến muộn']
  manual_reconciled boolean [not null, default: false, note: 'Đã xác nhận thủ công']
  bank_ref_code varchar(100) [note: 'Mã tham chiếu ngân hàng khi xác nhận thủ công']
  reconciliation_reason text [note: 'Lý do xác nhận thủ công']
  reconciled_by_admin_id uuid [note: 'Quản trị viên thực hiện']
  reconciled_at timestamptz [note: 'Thời điểm đối soát']
  plan_snapshot jsonb [note: 'Ảnh chụp giá và quyền lợi lúc tạo đơn']

  indexes {
    (expires_at) [name: 'idx_payment_transactions_pending_expires', type: btree, note: 'WHERE (status = \'PENDING\')']
    (status, created_at) [name: 'idx_payment_transactions_status', type: btree, note: 'created_at DESC']
    (user_id, created_at) [name: 'idx_payment_transactions_user_created', type: btree, note: 'created_at DESC']
    (gateway_provider, provider_order_id) [unique, name: 'uq_payment_transactions_provider_order', type: btree, note: 'WHERE (provider_order_id IS NOT NULL)']
  }

  Note: '''
    Đơn nâng cấp Premium và kết quả đối soát.
    - chk_payment_transactions_amount: CHECK (amount_vnd > 0)
    - chk_payment_transactions_method: CHECK (payment_method IN ('VIETQR', 'MOMO', 'VNPAY'))
    - chk_payment_transactions_paid_at: CHECK (((status = 'PAID') AND (paid_at IS NOT NULL)) OR ((status <> 'PAID') AND (paid_at IS NULL)))
    - chk_payment_transactions_plan_code: CHECK (plan_code IN ('PREMIUM_MONTHLY', 'PREMIUM_YEARLY'))
    - chk_payment_transactions_provider: CHECK (gateway_provider IN ('PAYOS', 'MOMO', 'VNPAY'))
    - chk_payment_transactions_status: CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'EXPIRED'))
  '''
}

Table learner_memory_items {
  id uuid [pk, not null, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  memory_key varchar(160) [not null, note: 'Khóa nhận định, duy nhất theo người dùng']
  value jsonb [not null, note: 'Nội dung nhận định']
  category varchar(30) [not null, note: 'Nhóm: PROFILE, BEHAVIORAL, KNOWLEDGE, INTERACTION']
  epistemic_level varchar(20) [not null, note: 'Mức nhận thức: EXPLICIT, OBSERVED, INFERRED']
  confidence "double precision" [not null, note: 'Độ tin cậy từ 0 đến 1']
  sample_size integer [not null, default: 0, note: 'Số lượng phiên học/sự kiện làm cơ sở thống kê cho nhận định']
  evidence jsonb [not null, default: '[]', note: 'Bằng chứng làm cơ sở cho nhận định']
  observation_started_at timestamptz [note: 'Bắt đầu khoảng quan sát']
  observation_ended_at timestamptz [note: 'Kết thúc khoảng quan sát']
  status varchar(20) [not null, default: 'PENDING', note: 'Trạng thái xác nhận của người học: PENDING, CONFIRMED, REJECTED']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (user_id, memory_key) [unique, name: 'uq_learner_memory_user_key']
    (user_id, status, category) [name: 'idx_learner_memory_context', type: btree]
  }

  Note: '''
    Mục ghi nhớ về người học theo 4 nhóm và 3 mức nhận thức, kèm độ tin cậy và xác nhận.
    - chk_learner_memory_confidence: CHECK ((confidence >= 0) AND (confidence <= 1))
    - chk_learner_memory_epistemic: CHECK (epistemic_level IN ('EXPLICIT', 'OBSERVED', 'INFERRED'))
    - chk_learner_memory_sample_size: CHECK (sample_size >= 0)
    - chk_learner_memory_status: CHECK (status IN ('PENDING', 'CONFIRMED', 'REJECTED'))
  '''
}

Table learner_concept_masteries {
  id uuid [pk, not null, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  concept_key varchar(160) [not null, note: 'Khóa khái niệm']
  mastery_score numeric(5,4) [not null, note: 'Điểm thành thạo từ 0 đến 1']
  evidence_count integer [not null, note: 'Số lượng bằng chứng (Takeaway, Prove Mode) đã đóng góp vào điểm thành thạo']
  last_evidence_type varchar(40) [not null, note: 'Loại bằng chứng gần nhất']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  mastery_level varchar(16) [not null, default: 'NOVICE', note: 'Cấp độ thành thạo hiện tại: NOVICE, DEVELOPING, PROFICIENT, MASTERED']
  next_review_at timestamptz [note: 'Thời điểm nên ôn lại']
  review_interval_days integer [not null, default: 0, note: 'Khoảng cách ôn hiện tại (ngày)']
  consecutive_passes integer [not null, default: 0, note: 'Số lần đạt liên tiếp']
  mistake_pattern_summary jsonb [not null, default: '{}', note: 'Tóm tắt các mẫu lỗi sai thường gặp của người học trên khái niệm này']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']

  indexes {
    (user_id, concept_key) [unique, name: 'uq_learner_mastery_user_concept']
    (user_id, next_review_at) [name: 'idx_learner_mastery_due_review', type: btree, note: 'WHERE (next_review_at IS NOT NULL)']
  }

  Note: '''
    Mức thành thạo từng khái niệm qua nhiều lộ trình và lịch ôn.
    - chk_learner_mastery_evidence: CHECK (evidence_count > 0)
    - chk_learner_mastery_level: CHECK (mastery_level IN ('NOVICE', 'DEVELOPING', 'PROFICIENT', 'MASTERED'))
    - chk_learner_mastery_mistakes_object: CHECK (jsonb_typeof(mistake_pattern_summary) = 'object')
    - chk_learner_mastery_review_interval: CHECK ((review_interval_days >= 0) AND (consecutive_passes >= 0))
    - chk_learner_mastery_score: CHECK ((mastery_score >= 0) AND (mastery_score <= 1))
  '''
}

Table notifications {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  event_id uuid [note: 'Sự kiện nguồn, dùng để chống tạo trùng']
  notification_type varchar(64) [not null, note: 'Loại: OVERDUE_TASK, SCHEDULE_APPLIED, SESSION_COMPLETED, BILLING_UPGRADED, BILLING_DOWNGRADED']
  title varchar(200) [not null, note: 'Tiêu đề']
  content text [not null, note: 'Nội dung']
  resource_url varchar(255) [note: 'Đường dẫn tới tài nguyên liên quan']
  is_read boolean [not null, default: false, note: 'Đã đọc hay chưa']
  read_at timestamptz [note: 'Thời điểm đọc']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (user_id, is_read, created_at) [name: 'idx_notifications_user_unread', type: btree, note: 'created_at DESC']
    (user_id, event_id, notification_type) [unique, name: 'uq_notifications_user_event_type', type: btree, note: 'WHERE (event_id IS NOT NULL)']
  }

  Note: '''
    Thông báo trong ứng dụng của người học, sinh từ sự kiện miền.
  '''
}

Table billing_plan_versions {
  version integer [pk, not null, default: `nextval('billing_plan_versions_version_seq'::regclass)`, note: 'Số phiên bản, khóa chính']
  catalog jsonb [not null, note: 'Danh mục gói: giá, thời hạn, quyền lợi']
  updated_by uuid [not null, note: 'Quản trị viên cập nhật']
  created_at timestamptz [not null, note: 'Thời điểm tạo']

  Note: '''
    Các phiên bản danh mục gói và giá do quản trị viên cấu hình.
    - chk_billing_plan_version: CHECK (version > 0)
  '''
}

Table user_consents {
  id uuid [pk, not null, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  purpose varchar(50) [not null, note: 'Mục đích xử lý dữ liệu: TERMS_AND_PRIVACY, AGE_CONFIRMATION_16_PLUS, ANALYTICS, AI_MEMORY_PERSONALIZATION, PROCESSING_RESTRICTION']
  granted boolean [not null, note: 'Đồng ý hoặc rút lại']
  policy_version varchar(32) [not null, note: 'Phiên bản chính sách tại thời điểm chọn']
  source varchar(40) [not null, note: 'Nơi ghi nhận: REGISTER_FORM, GOOGLE_SSO, PRIVACY_SETTINGS, ACCOUNT_DELETED']
  ip_hash varchar(64) [note: 'Bản băm địa chỉ IP']
  user_agent varchar(255) [note: 'Trình duyệt khi ghi nhận']
  created_at timestamptz [not null, note: 'Thời điểm tạo']

  indexes {
    (user_id, created_at) [name: 'idx_user_consents_user_created', type: btree]
    (user_id, purpose, created_at) [name: 'idx_user_consents_user_purpose', type: btree]
  }

  Note: '''
    Lịch sử đồng ý xử lý dữ liệu, chỉ thêm mới.
    - chk_user_consents_purpose: CHECK (purpose IN ('TERMS_AND_PRIVACY', 'AGE_CONFIRMATION_16_PLUS', 'ANALYTICS', 'AI_MEMORY_PERSONALIZATION', 'PROCESSING_RESTRICTION'))
    - chk_user_consents_source: CHECK (source IN ('REGISTER_FORM', 'GOOGLE_SSO', 'PRIVACY_SETTINGS', 'ACCOUNT_DELETED'))
  '''
}

// ============================================================================
// BOUNDED CONTEXT 2: PLANNING (10 TABLES)
// ============================================================================

Table goals {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  title text [not null, note: 'Tên tiêu đề mục tiêu học tập']
  raw_description text [not null, note: 'Mô tả mong muốn, nền tảng và bối cảnh']
  target_date date [note: 'Hạn chót kỳ vọng hoàn thành mục tiêu']
  status varchar(20) [not null, default: 'ACTIVE', note: 'Trạng thái mục tiêu: ACTIVE, COMPLETED, ARCHIVED']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  prior_knowledge_level varchar(50) [not null, default: 'BEGINNER', note: 'Trình độ hiện tại']
  clarification_context text [note: 'Ngữ cảnh làm rõ: dữ kiện, khoảng trống, giả định']

  indexes {
    (user_id) [name: 'idx_goals_user_id', type: btree]
  }

  Note: '''
    Mục tiêu học tập gốc của người học.
    - chk_goals_status: CHECK (status IN ('ACTIVE', 'COMPLETED', 'ARCHIVED'))
  '''
}

Table roadmaps {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  goal_id uuid [not null, note: 'Mục tiêu nguồn']
  title varchar(255) [not null, note: 'Tên định danh của lộ trình học tập']
  description text [note: 'Diễn giải phạm vi kiến thức và chuẩn đầu ra của lộ trình']
  status varchar(20) [not null, default: 'INITIALIZED', note: 'Vòng đời lộ trình: INITIALIZED, ACTIVE, PAUSED, COMPLETED, ARCHIVED']
  start_date date [note: 'Ngày bắt đầu thực thi lộ trình']
  target_date date [note: 'Ngày dự kiến hoàn tất toàn bộ lộ trình']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  weekly_reschedule_budget smallint [not null, default: '3', note: 'Số lượt dời quá hạn tối đa mỗi tuần']
  weekly_reschedule_used smallint [not null, default: '0', note: 'Số lượt dời task quá hạn đã dùng trong tuần hiện tại']
  budget_week_start date [note: 'Ngày bắt đầu tuần tính ngân sách dời lịch']
  last_study_activity_at timestamptz [note: 'Lần học hợp lệ gần nhất']
  reset_ritual_count integer [not null, default: 0, note: 'Số lần khởi động lại sau gián đoạn (UC-ADAPT-04)']
  planning_metadata jsonb [not null, default: '{}', note: 'Dữ liệu phụ của quá trình lập kế hoạch']

  indexes {
    (goal_id) [name: 'idx_roadmaps_goal_id', type: btree]
    (user_id, status) [name: 'idx_roadmaps_user_status', type: btree]
  }

  Note: '''
    Lộ trình học tập, vòng đời và ngân sách dời lịch tuần.
    - chk_roadmaps_dates: CHECK ((target_date IS NULL) OR (start_date IS NULL) OR (target_date >= start_date))
    - chk_roadmaps_reset_count: CHECK (reset_ritual_count >= 0)
    - chk_roadmaps_status: CHECK (status IN ('INITIALIZED', 'ACTIVE', 'PAUSED', 'COMPLETED', 'ARCHIVED'))
    - chk_roadmaps_weekly_budget: CHECK ((weekly_reschedule_budget >= 0) AND (weekly_reschedule_used >= 0))
  '''
}

Table milestones {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  roadmap_id uuid [not null, note: 'Lộ trình chứa mốc kiến thức này']
  sequence_order integer [not null, note: 'Thứ tự trong lộ trình']
  title varchar(255) [not null, note: 'Tiêu đề mốc kiến thức']
  description text [note: 'Mô tả chi tiết nội dung kiến thức cần lĩnh hội']
  status varchar(20) [not null, default: 'PENDING', note: 'Trạng thái mốc: PENDING, APPROVED, IN_PROGRESS, COMPLETED']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  proof_status varchar(20) [not null, default: 'UNVERIFIED', note: 'Trạng thái kiểm chứng năng lực Prove Mode: UNVERIFIED, PENDING_REVIEW, PROVEN, NEEDS_REVIEW']
  learning_outcomes jsonb [not null, default: '[]', note: 'Kết quả học tập kỳ vọng']
  completion_criteria text [note: 'Tiêu chí hoàn thành']
  estimated_effort_minutes integer [not null, default: 60, note: 'Công sức ước lượng']
  required_concepts jsonb [not null, default: '[]', note: 'Khái niệm cần có']
  unverified_concepts jsonb [not null, default: '[]', note: 'Khái niệm chưa đối chiếu được với danh mục']
  prerequisite_milestone_ids jsonb [not null, default: '[]', note: 'Các cột mốc tiên quyết']
  phase_name varchar(120) [note: 'Tên giai đoạn']
  phase_order integer [note: 'Thứ tự giai đoạn']

  indexes {
    (roadmap_id, sequence_order) [unique, name: 'uq_milestones_roadmap_seq']
  }

  Note: '''
    Cột mốc theo thứ tự của lộ trình và trạng thái kiểm chứng.
    - chk_milestones_proof_status: CHECK (proof_status IN ('UNVERIFIED', 'PENDING_REVIEW', 'PROVEN', 'NEEDS_REVIEW'))
    - chk_milestones_seq: CHECK (sequence_order >= 1)
    - chk_milestones_status: CHECK (status IN ('PENDING', 'APPROVED', 'IN_PROGRESS', 'COMPLETED'))
    - ck_milestones_phase_order_positive: CHECK ((phase_order IS NULL) OR (phase_order >= 1))
  '''
}

Table official_schedules {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  roadmap_id uuid [not null, unique, note: 'Lộ trình, mỗi lộ trình một lịch chính thức']
  total_sessions integer [not null, default: 0, note: 'Tổng số phiên theo kế hoạch lúc áp dụng']
  total_planned_minutes integer [not null, default: 0, note: 'Tổng số phút theo kế hoạch lúc áp dụng']
  activated_at timestamptz [not null, default: `now()`, note: 'Thời điểm người học kích hoạt lịch chính thức']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  buffer_minutes_per_week integer [not null, default: 60, note: 'Phút dự phòng mỗi tuần']
  recovery_window_days smallint [not null, default: '7', note: 'Cửa sổ phân bổ lại phần quá hạn (ngày)']
  daily_workload_cap_minutes integer [not null, default: 180, note: 'Trần phút học mỗi ngày']
  stability_weight numeric(4,3) [not null, default: 0.800, note: 'Trọng số giữ nguyên lịch cũ khi tối ưu lại']

  Note: '''
    Lịch chính thức đang áp dụng của lộ trình và cấu hình chống vỡ lịch.
    - chk_official_schedules_minutes: CHECK (total_planned_minutes >= 0)
    - chk_official_schedules_resilience: CHECK ((buffer_minutes_per_week >= 0) AND ((recovery_window_days >= 7) AND (recovery_window_days <= 14)) AND ((daily_workload_cap_minutes >= 30) AND (daily_workload_cap_minutes <= 840)) AND ((stability_weight >= 0) AND (stability_weight <= 1)))
    - chk_official_schedules_sessions: CHECK (total_sessions >= 0)
  '''
}

Table schedule_proposals {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  roadmap_id uuid [not null, note: 'Lộ trình được đề xuất lịch']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  proposal_data jsonb [not null, note: 'Danh sách nhiệm vụ/khối lịch dự thảo và chỉ số đánh đổi']
  status varchar(20) [not null, default: 'DRAFT', note: 'Vòng đời đề xuất: DRAFT, APPLIED, DISCARDED']
  applied_at timestamptz [note: 'Thời điểm người học bấm Apply để đưa vào lịch chính thức']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  proposal_type varchar(35) [not null, default: 'INITIAL_SCHEDULE', note: 'Loại đề xuất: khởi tạo, chỉ tối ưu lịch, phục hồi, ôn tập, thủ công, mô phỏng What-if, khởi động lại']
  original_proposal_data jsonb [not null, default: '{}', note: 'Bản gốc trước khi người học chỉnh, để đo tỷ lệ sửa']
  user_edit_count integer [not null, default: 0, note: 'Số lần người học chỉnh sửa']
  pedagogical_warnings jsonb [not null, default: '[]', note: 'Góp ý sư phạm từ Tầng 3']

  indexes {
    (roadmap_id, status) [name: 'idx_schedule_proposals_roadmap_status', type: btree]
    (user_id) [name: 'idx_schedule_proposals_user_id', type: btree]
    (roadmap_id, `((proposal_data ->> 'source_ref'))`) [unique, name: 'uq_schedule_proposals_revision_draft', type: btree, note: 'WHERE ((status = \'DRAFT\') AND (proposal_type = \'REVISION_INSERT\'))']
    (roadmap_id) [unique, name: 'uq_schedule_proposals_roadmap_draft', type: btree, note: 'WHERE ((status = \'DRAFT\') AND (proposal_type <> \'REVISION_INSERT\'))']
  }

  Note: '''
    Bản nháp đề xuất lịch do AI, bộ lập lịch hoặc người học tạo.
    - chk_schedule_proposals_data: CHECK (jsonb_typeof(proposal_data) = 'object')
    - chk_schedule_proposals_edit_count: CHECK (user_edit_count >= 0)
    - chk_schedule_proposals_original: CHECK (jsonb_typeof(original_proposal_data) = 'object')
    - chk_schedule_proposals_status: CHECK (status IN ('DRAFT', 'APPLIED', 'DISCARDED'))
    - chk_schedule_proposals_type: CHECK (proposal_type IN ('INITIAL_SCHEDULE', 'AI_RECOVERY', 'POST_FAILURE_RESET', 'SCHEDULE_ONLY_REOPTIMIZE', 'WHAT_IF_SIMULATION', 'REVISION_INSERT'))
    - chk_schedule_proposals_warnings: CHECK (jsonb_typeof(pedagogical_warnings) = 'array')
  '''
}

Table learning_concepts {
  concept_id varchar(120) [pk, not null, note: 'Định danh học thuật chuẩn (ví dụ: \'python.asyncio\', \'sql.bcnf\')']
  title varchar(255) [not null, note: 'Tiêu đề khái niệm kiến thức']
  summary text [not null, note: 'Tóm tắt lý thuyết cốt lõi của khái niệm']
  domain varchar(100) [not null, note: 'Lĩnh vực chuyên môn (ví dụ: \'Backend\', \'Database\', \'Machine Learning\')']
  difficulty_level varchar(50) [not null, default: 'BEGINNER', note: 'Mức độ khó (BEGINNER, INTERMEDIATE, ADVANCED)']
  estimated_effort_minutes integer [not null, default: 60, note: 'Thời lượng ước tính trung bình để nắm vững khái niệm']
  keywords jsonb [not null, default: '[]', note: 'Danh sách từ khóa chuyên môn liên quan']
  learning_outcomes jsonb [not null, default: '[]', note: 'Chuẩn đầu ra nhận thức kỳ vọng (Bloom\'s Taxonomy)']
  verification_status varchar(30) [not null, default: 'VERIFIED', note: 'Trạng thái thẩm định học thuật: VERIFIED, UNVERIFIED, DEPRECATED']
  version varchar(20) [not null, default: '1.0.0', note: 'Phiên bản định dạng tri thức']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (domain, difficulty_level, verification_status) [name: 'idx_learning_concepts_domain_level', type: btree]
  }

  Note: '''
    Danh mục khái niệm chuẩn hóa để lập cột mốc và đối chiếu.
    - chk_learning_concepts_effort_positive: CHECK (estimated_effort_minutes > 0)
    - chk_learning_concepts_verification_status: CHECK (verification_status IN ('VERIFIED', 'UNVERIFIED', 'DEPRECATED'))
  '''
}

Table concept_prerequisites {
  source_concept_id varchar(120) [not null, note: 'Khái niệm cần học']
  prerequisite_concept_id varchar(120) [not null, note: 'Khái niệm bắt buộc biết trước']
  relation_type varchar(30) [not null, default: 'REQUIRES', note: 'Mức độ bắt buộc của quan hệ: REQUIRES, RECOMMENDED_BEFORE']
  rationale text [not null, default: '', note: 'Lý do sư phạm cần học trước']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']

  indexes {
    (source_concept_id, prerequisite_concept_id) [pk]
    (prerequisite_concept_id) [name: 'idx_concept_prerequisites_prereq', type: btree]
    (source_concept_id) [name: 'idx_concept_prerequisites_source', type: btree]
  }

  Note: '''
    Quan hệ tiên quyết giữa các khái niệm.
    - chk_concept_prerequisites_no_self_loop: CHECK (source_concept_id <> prerequisite_concept_id)
    - chk_concept_prerequisites_relation_type: CHECK (relation_type IN ('REQUIRES', 'RECOMMENDED_BEFORE'))
  '''
}

Table knowledge_sources {
  id uuid [pk, not null, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  goal_id uuid [not null, note: 'Mục tiêu dùng tài liệu này']
  source_type varchar(20) [not null, note: 'Định dạng nguồn: PDF, DOCX, TXT, URL']
  title varchar(255) [not null, note: 'Tên hiển thị của tài liệu hoặc trang web']
  source_uri text [note: 'Nơi lưu tệp hoặc URL đã qua kiểm tra SSRF']
  content_hash varchar(64) [not null, note: 'SHA-256 của nội dung gốc']
  ingestion_status varchar(20) [not null, default: 'PENDING', note: 'Trạng thái xử lý bóc tách và lập chỉ mục tài liệu: PENDING, PROCESSING, INDEXED, FAILED, QUARANTINED']
  chunk_count integer [not null, default: 0, note: 'Tổng số phân đoạn (knowledge_chunks) đã được bóc tách']
  provenance_metadata jsonb [not null, default: '{}', note: 'Thông tin nguồn gốc: số trang, kích thước, tên miền']
  error_detail text [note: 'Chi tiết nguyên nhân nếu bóc tách thất bại hoặc bị cách ly (QUARANTINED)']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (user_id, goal_id, content_hash) [unique, name: 'uq_knowledge_sources_owner_hash']
    (goal_id, ingestion_status) [name: 'idx_knowledge_sources_goal_status', type: btree]
  }

  Note: '''
    Tài liệu và URL người học nạp cho một mục tiêu.
    - chk_knowledge_sources_chunks: CHECK (chunk_count >= 0)
    - chk_knowledge_sources_hash: CHECK (content_hash ~ '^[0-9a-f]{64}$')
    - chk_knowledge_sources_provenance: CHECK (jsonb_typeof(provenance_metadata) = 'object')
    - chk_knowledge_sources_status: CHECK (ingestion_status IN ('PENDING', 'PROCESSING', 'INDEXED', 'FAILED', 'QUARANTINED'))
    - chk_knowledge_sources_type: CHECK (source_type IN ('PDF', 'DOCX', 'TXT', 'URL'))
  '''
}

Table knowledge_chunks {
  id uuid [pk, not null, note: 'Khóa chính']
  source_id uuid [not null, note: 'Nguồn tài liệu cha']
  goal_id uuid [not null, note: 'Mục tiêu học tập sở hữu phân đoạn']
  chunk_index integer [not null, note: 'Thứ tự phân đoạn trong tài liệu nguồn']
  section_title varchar(255) [note: 'Tiêu đề chương/mục chứa phân đoạn văn bản']
  page_number integer [note: 'Số trang trong tài liệu PDF/DOCX']
  content text [not null, note: 'Nội dung văn bản đã làm sạch của phân đoạn']
  token_count integer [not null, note: 'Số lượng token của phân đoạn']
  search_vector tsvector [not null, note: 'Generated. Vector từ khóa phục vụ Full-Text Search qua chỉ mục GIN']
  embedding vector(768) [note: 'Vector nhúng ngữ nghĩa phục vụ truy xuất tương đồng Cosine qua chỉ mục HNSW']
  provenance_json jsonb [not null, default: '{}', note: 'Siêu dữ liệu trích dẫn bổ sung (offset ký tự, đoạn văn)']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']

  indexes {
    (source_id, chunk_index) [unique, name: 'uq_knowledge_chunks_source_idx']
    (embedding) [name: 'idx_knowledge_chunks_embedding_hnsw', note: 'HNSW']
    (goal_id) [name: 'idx_knowledge_chunks_goal_id', type: btree]
    (search_vector) [name: 'idx_knowledge_chunks_search_vector', note: 'GIN']
  }

  Note: '''
    Đoạn văn bản tách từ tài liệu, phục vụ truy xuất lai toàn văn và ngữ nghĩa.
    - chk_knowledge_chunks_index: CHECK (chunk_index >= 0)
    - chk_knowledge_chunks_page: CHECK ((page_number IS NULL) OR (page_number >= 1))
    - chk_knowledge_chunks_provenance: CHECK (jsonb_typeof(provenance_json) = 'object')
    - chk_knowledge_chunks_tokens: CHECK (token_count > 0)
  '''
}

Table schedule_blocks {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  roadmap_id uuid [not null, note: 'Lộ trình sở hữu khối lịch']
  official_schedule_id uuid [not null, note: 'Lịch chính thức chứa khối lịch này']
  task_id uuid [note: 'Nhiệm vụ học tập được phân bổ vào khối này']
  sequence_in_task smallint [not null, default: '1', note: 'Thứ tự buổi học của cùng một Task khi Task lớn được chia thành nhiều khối lịch']
  block_type varchar(20) [not null, default: 'STUDY', note: 'Phân loại khối lịch: Học chính thức (STUDY), Dự phòng (BUFFER), Ôn tập (REVISION), Phục hồi (RECOVERY)']
  block_date date [not null, note: 'Ngày diễn ra khối lịch học']
  start_time timestamptz [not null, note: 'Thời điểm bắt đầu khối lịch']
  end_time timestamptz [not null, note: 'Thời điểm kết thúc khối lịch']
  scheduled_duration_minutes integer [not null, note: 'Thời lượng phân bổ của khối lịch này tính bằng phút']
  is_protected boolean [not null, default: false, note: 'Khối được giữ nguyên khi tối ưu lại']
  status varchar(20) [not null, default: 'PLANNED', note: 'Trạng thái thực thi của khối lịch: PLANNED, COMPLETED, MISSED, RESCHEDULED, CANCELLED']
  external_calendar_event_id varchar(255) [note: 'Mã sự kiện trên Google Calendar']
  etag varchar(255) [note: 'Phiên bản sự kiện phía Google']
  sync_status varchar(30) [not null, default: 'SYNCED', note: 'Trạng thái đồng bộ khối']
  last_synced_at timestamptz [note: 'Lần đồng bộ gần nhất']
  placement_rationale text [note: 'Lý do đặt khối vào khung giờ này']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (external_calendar_event_id) [name: 'idx_schedule_blocks_external_event', type: btree, note: 'WHERE (external_calendar_event_id IS NOT NULL)']
    (roadmap_id, block_date, start_time) [name: 'idx_schedule_blocks_roadmap_date', type: btree]
    (official_schedule_id) [name: 'idx_schedule_blocks_schedule_id', type: btree]
    (task_id) [name: 'idx_schedule_blocks_task_id', type: btree, note: 'WHERE (task_id IS NOT NULL)']
  }

  Note: '''
    Khối thời gian cụ thể của một nhiệm vụ trên lịch; một nhiệm vụ có thể có nhiều khối.
    - chk_schedule_blocks_duration: CHECK ((scheduled_duration_minutes >= 10) AND (scheduled_duration_minutes <= 240))
    - chk_schedule_blocks_seq: CHECK (sequence_in_task >= 1)
    - chk_schedule_blocks_status: CHECK (status IN ('PLANNED', 'COMPLETED', 'MISSED', 'RESCHEDULED', 'CANCELLED'))
    - chk_schedule_blocks_time_order: CHECK (end_time > start_time)
    - chk_schedule_blocks_type: CHECK (block_type IN ('STUDY', 'BUFFER', 'REVISION', 'RECOVERY'))
  '''
}

// ============================================================================
// BOUNDED CONTEXT 3: EXECUTION (5 TABLES)
// ============================================================================

Table tasks {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  roadmap_id uuid [not null, note: 'Lộ trình chứa nhiệm vụ']
  milestone_id uuid [not null, note: 'Mốc kiến thức trực thuộc']
  official_schedule_id uuid [note: 'Lịch chính thức phân bổ nhiệm vụ này']
  title varchar(255) [not null, note: 'Tên nhiệm vụ cụ thể']
  description text [note: 'Hướng dẫn chi tiết hoặc mục tiêu đầu ra của nhiệm vụ']
  estimated_minutes integer [not null, note: 'Công sức ước lượng, 15–240 phút']
  scheduled_date date [note: 'Ngày học; để trống nghĩa là ở Backlog']
  scheduled_start timestamptz [note: 'Mốc thời gian bắt đầu xếp lịch']
  scheduled_end timestamptz [note: 'Mốc thời gian kết thúc xếp lịch']
  status varchar(20) [not null, default: 'TODO', note: 'Trạng thái nhiệm vụ: TODO, IN_PROGRESS, COMPLETED, CANCELLED']
  completed_at timestamptz [note: 'Thời điểm đánh dấu hoàn thành nhiệm vụ']
  reschedule_count integer [not null, default: 0, note: 'Số lần dời; từ 3 thì STALLED']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  parent_task_id uuid [note: 'Nhiệm vụ gốc, có giá trị khi nhiệm vụ là bước nhỏ tạo từ UC-EXEC-06']
  concept_id varchar(120) [note: 'Khái niệm liên quan']
  learning_resources_json jsonb [not null, default: '[]', note: 'Trích dẫn học liệu']
  task_kind varchar(16) [not null, default: 'LEARNING', note: 'Loại nhiệm vụ: học hoặc ôn tập: LEARNING, REVISION']

  indexes {
    (concept_id) [name: 'idx_tasks_concept_id', type: btree]
    (milestone_id) [name: 'idx_tasks_milestone_id', type: btree]
    (official_schedule_id) [name: 'idx_tasks_official_schedule_id', type: btree]
    (scheduled_date) [name: 'idx_tasks_overdue', type: btree, note: 'WHERE (status IN (\'TODO\', \'IN_PROGRESS\') AND (scheduled_date IS NOT NULL))']
    (parent_task_id) [name: 'idx_tasks_parent_id', type: btree]
    (roadmap_id, scheduled_date) [name: 'idx_tasks_roadmap_scheduled_date', type: btree]
    (scheduled_start) [name: 'idx_tasks_scheduled_start', type: btree, note: 'WHERE (scheduled_start IS NOT NULL)']
  }

  Note: '''
    Nhiệm vụ học tập; estimated_minutes là công sức ước lượng, thời lượng xếp lịch nằm ở schedule_blocks.
    - chk_tasks_completed_at: CHECK (((status = 'COMPLETED') AND (completed_at IS NOT NULL)) OR ((status <> 'COMPLETED') AND (completed_at IS NULL)))
    - chk_tasks_estimated_minutes: CHECK ((estimated_minutes >= 15) AND (estimated_minutes <= 240))
    - chk_tasks_reschedule_count: CHECK (reschedule_count >= 0)
    - chk_tasks_resources_json: CHECK (jsonb_typeof(learning_resources_json) = 'array')
    - chk_tasks_scheduled_time_order: CHECK (((scheduled_start IS NULL) AND (scheduled_end IS NULL)) OR ((scheduled_start IS NOT NULL) AND (scheduled_end IS NOT NULL) AND (scheduled_end > scheduled_start)))
    - chk_tasks_status: CHECK (status IN ('TODO', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED'))
    - chk_tasks_task_kind: CHECK (task_kind IN ('LEARNING', 'REVISION'))
  '''
}

Table task_dependencies {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  predecessor_id uuid [not null, note: 'Nhiệm vụ phải xong trước']
  successor_id uuid [not null, note: 'Nhiệm vụ phụ thuộc']
  roadmap_id uuid [not null, note: 'Lộ trình chung chứa cả 2 task']
  is_mandatory boolean [not null, default: true, note: 'Bắt buộc xong trước hay chỉ khuyến nghị']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']

  indexes {
    (predecessor_id, successor_id) [unique, name: 'uq_task_deps_pair']
    (predecessor_id) [name: 'idx_task_deps_predecessor', type: btree]
    (roadmap_id) [name: 'idx_task_deps_roadmap', type: btree]
    (successor_id) [name: 'idx_task_deps_successor', type: btree]
  }

  Note: '''
    Quan hệ phụ thuộc giữa các nhiệm vụ cùng lộ trình.
    - chk_task_deps_not_self: CHECK (predecessor_id <> successor_id)
  '''
}

Table study_sessions {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  roadmap_id uuid [not null, note: 'Lộ trình đang học']
  started_at timestamptz [not null, default: `now()`, note: 'Thời điểm bắt đầu bấm giờ phiên học']
  ended_at timestamptz [note: 'Thời điểm kết thúc phiên']
  planned_minutes integer [not null, note: 'Thời lượng dự kiến ban đầu']
  actual_minutes integer [not null, default: 0, note: 'Số phút học thực tế']
  status varchar(20) [not null, default: 'IN_PROGRESS', note: 'Trạng thái phiên học: IN_PROGRESS, COMPLETED, PARTIAL_COMPLETED, CANCELLED']
  last_heartbeat_at timestamptz [not null, default: `now()`, note: 'Tín hiệu duy trì gần nhất']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  session_mode varchar(15) [not null, default: 'STANDARD', note: 'Phiên chuẩn hoặc tối thiểu: STANDARD, MVS']
  pending_takeaway boolean [not null, default: false, note: 'Còn thiếu đúc kết']
  checkin_time_sufficiency varchar(15) [note: 'Check-in: đủ thời gian hay không']
  checkin_perceived_difficulty smallint [note: 'Check-in: độ khó cảm nhận']
  checkin_focus_level smallint [note: 'Check-in: mức tập trung']

  indexes {
    (last_heartbeat_at) [name: 'idx_study_sessions_heartbeat', type: btree, note: 'WHERE (status = \'IN_PROGRESS\')']
    (roadmap_id, started_at) [name: 'idx_study_sessions_roadmap_started', type: btree, note: 'started_at DESC']
    (user_id, started_at) [name: 'idx_study_sessions_user_started', type: btree, note: 'started_at DESC']
    (user_id) [unique, name: 'uq_study_sessions_user_active', type: btree, note: 'WHERE (status = \'IN_PROGRESS\')']
  }

  Note: '''
    Phiên học chuẩn hoặc MVS, tín hiệu duy trì, cờ thiếu đúc kết và check-in cuối phiên.
    - chk_study_sessions_actual_min: CHECK (actual_minutes >= 0)
    - chk_study_sessions_checkin_scores: CHECK (((checkin_perceived_difficulty IS NULL) OR ((checkin_perceived_difficulty >= 1) AND (checkin_perceived_difficulty <= 5))) AND ((checkin_focus_level IS NULL) OR ((checkin_focus_level >= 1) AND (checkin_focus_level <= 5))))
    - chk_study_sessions_checkin_time: CHECK ((checkin_time_sufficiency IS NULL) OR (checkin_time_sufficiency IN ('TOO_SHORT', 'JUST_RIGHT', 'TOO_LONG')))
    - chk_study_sessions_mode: CHECK (session_mode IN ('STANDARD', 'MVS'))
    - chk_study_sessions_planned_min: CHECK (planned_minutes > 0)
    - chk_study_sessions_status: CHECK (status IN ('IN_PROGRESS', 'COMPLETED', 'PARTIAL_COMPLETED', 'CANCELLED'))
    - chk_study_sessions_status_ended: CHECK (((status = 'IN_PROGRESS') AND (ended_at IS NULL)) OR ((status <> 'IN_PROGRESS') AND (ended_at IS NOT NULL)))
    - chk_study_sessions_times: CHECK ((ended_at IS NULL) OR (ended_at >= started_at))
  '''
}

Table session_tasks {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  session_id uuid [not null, note: 'Phiên học']
  task_id uuid [not null, note: 'Nhiệm vụ']
  allocated_minutes integer [not null, default: 0, note: 'Số phút dự kiến phân bổ cho nhiệm vụ này trong phiên']
  actual_minutes integer [not null, default: 0, note: 'Số phút thực học thực tế cho nhiệm vụ này trong phiên']
  status_after_session varchar(20) [not null, default: 'IN_PROGRESS', note: 'Trạng thái nhiệm vụ sau phiên: TODO, IN_PROGRESS, COMPLETED']
  notes text [note: 'Ghi chú ngắn về tiến độ thực hiện nhiệm vụ trong phiên']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (session_id, task_id) [unique, name: 'uq_session_tasks_session_task']
    (session_id) [name: 'idx_session_tasks_session_id', type: btree]
    (task_id) [name: 'idx_session_tasks_task_id', type: btree]
  }

  Note: '''
    Nhiệm vụ được học trong một phiên.
    - chk_session_tasks_actual: CHECK (actual_minutes >= 0)
    - chk_session_tasks_allocated: CHECK (allocated_minutes >= 0)
    - chk_session_tasks_status_after: CHECK (status_after_session IN ('TODO', 'IN_PROGRESS', 'COMPLETED'))
  '''
}

Table study_notes {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  session_id uuid [note: 'Phiên học liên kết']
  task_id uuid [note: 'Nhiệm vụ liên kết']
  note_type varchar(20) [not null, note: 'Phân loại ghi chú: SCRATCHPAD, TAKEAWAY, GENERAL']
  content text [not null, default: '', note: 'Nội dung; đúc kết từ 30 ký tự']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  self_confidence smallint [note: 'Mức tự tin 1–5']
  ai_evidence_score numeric(4,2) [note: 'Điểm chất lượng bằng chứng do AI chấm']
  alignment_flag varchar(20) [not null, default: 'UNCHECKED', note: 'Mức khớp của đúc kết với nội dung nhiệm vụ: UNCHECKED, ALIGNED, SUPERFICIAL, OFF_TOPIC, CONTRADICTORY']
  verification_status varchar(25) [not null, default: 'PENDING_PROVE', note: 'Trạng thái thẩm định Takeaway: \'PENDING_PROVE\', \'VERIFIED\', \'FLAGGED_SHALLOW\', \'NEEDS_REVIEW\'']

  indexes {
    (session_id, note_type) [unique, name: 'uq_study_notes_session_type']
    (task_id) [name: 'idx_study_notes_task_id', type: btree]
    (user_id, session_id) [name: 'idx_study_notes_user_session', type: btree]
  }

  Note: '''
    Ghi chú nháp, đúc kết và ghi chú chung của người học.
    - chk_study_notes_alignment: CHECK (alignment_flag IN ('UNCHECKED', 'ALIGNED', 'SUPERFICIAL', 'OFF_TOPIC', 'CONTRADICTORY'))
    - chk_study_notes_confidence: CHECK ((self_confidence IS NULL) OR ((self_confidence >= 1) AND (self_confidence <= 5)))
    - chk_study_notes_evidence: CHECK ((ai_evidence_score IS NULL) OR ((ai_evidence_score >= 1) AND (ai_evidence_score <= 5)))
    - chk_study_notes_type: CHECK (note_type IN ('SCRATCHPAD', 'TAKEAWAY', 'GENERAL'))
    - chk_study_notes_verification: CHECK (verification_status IN ('PENDING_PROVE', 'VERIFIED', 'FLAGGED_SHALLOW', 'NEEDS_REVIEW'))
  '''
}

// ============================================================================
// BOUNDED CONTEXT 4: EVALUATION (4 TABLES)
// ============================================================================

Table pause_records {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  roadmap_id uuid [not null, note: 'Lộ trình được tạm dừng']
  pause_start_date date [not null, note: 'Ngày bắt đầu tạm dừng']
  pause_end_date date [not null, note: 'Ngày kết thúc tạm dừng']
  shifted_days integer [not null, note: 'Số ngày tạm dừng, tính cả hai đầu']
  reason text [note: 'Lý do tạm dừng']
  status varchar(20) [not null, default: 'ACTIVE', note: 'Trạng thái đợt tạm dừng: ACTIVE, COMPLETED, CANCELLED']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (roadmap_id) [name: 'idx_pause_records_roadmap_id', type: btree]
  }

  Note: '''
    Các đợt tạm dừng và số ngày đã tịnh tiến.
    - chk_pause_records_dates: CHECK (pause_end_date >= pause_start_date)
    - chk_pause_records_duration: CHECK (shifted_days = ((pause_end_date - pause_start_date) + 1))
    - chk_pause_records_shifted: CHECK (shifted_days > 0)
    - chk_pause_records_status: CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED'))
  '''
}

Table ai_reviews {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  roadmap_id uuid [not null, note: 'Lộ trình được đánh giá']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  milestone_id uuid [note: 'Cột mốc được đánh giá, khi chu kỳ là MILESTONE']
  review_cycle varchar(20) [not null, note: 'Chu kỳ đánh giá: WEEKLY, MONTHLY, MILESTONE']
  period_start date [note: 'Ngày bắt đầu chu kỳ']
  period_end date [note: 'Ngày kết thúc chu kỳ']
  quantitative_summary jsonb [not null, default: '{}', note: 'Số liệu tất định của chu kỳ: phút học, số phiên, tuân thủ kế hoạch, quá hạn']
  strengths_feedback text [not null, note: 'Nhận xét điểm mạnh']
  bottlenecks_feedback text [not null, note: 'Nhận xét điểm nghẽn']
  action_recommendations text [not null, note: 'Đề xuất hành động']
  model_used varchar(100) [not null, note: 'Mô hình đã dùng để viết nhận xét']
  generated_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo đánh giá']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']
  user_reflection_payload jsonb [not null, default: '{}', note: 'Câu hỏi và câu trả lời phản tư']
  action_items jsonb [not null, default: '[]', note: 'Các cam kết cho kỳ tới']
  action_followup jsonb [not null, default: '[]', note: 'Kết quả theo dõi cam kết kỳ trước']

  indexes {
    (roadmap_id, review_cycle, generated_at) [name: 'idx_ai_reviews_roadmap_cycle', type: btree, note: 'generated_at DESC']
    (user_id) [name: 'idx_ai_reviews_user_id', type: btree]
    (roadmap_id, milestone_id) [unique, name: 'uq_ai_reviews_milestone', type: btree, note: 'WHERE (review_cycle = \'MILESTONE\')']
    (roadmap_id, period_start, period_end) [unique, name: 'uq_ai_reviews_monthly', type: btree, note: 'WHERE (review_cycle = \'MONTHLY\')']
    (roadmap_id, period_start, period_end) [unique, name: 'uq_ai_reviews_weekly', type: btree, note: 'WHERE (review_cycle = \'WEEKLY\')']
  }

  Note: '''
    Đánh giá định kỳ tuần, tháng: số liệu tất định, nhận xét, phản tư và cam kết của người học.
    - chk_ai_reviews_action_followup_array: CHECK (jsonb_typeof(action_followup) = 'array')
    - chk_ai_reviews_action_items_array: CHECK (jsonb_typeof(action_items) = 'array')
    - chk_ai_reviews_cycle: CHECK (review_cycle IN ('WEEKLY', 'MONTHLY', 'MILESTONE'))
    - chk_ai_reviews_period_order: CHECK (((review_cycle = 'MILESTONE') AND (milestone_id IS NOT NULL) AND (period_start IS NULL) AND (period_end IS NULL)) OR ((review_cycle IN ('WEEKLY', 'MONTHLY') AND (milestone_id IS NULL) AND (period_start IS NOT NULL) AND (period_end IS NOT NULL) AND (period_end >= period_start))))
    - chk_ai_reviews_quantitative_summary: CHECK (jsonb_typeof(quantitative_summary) = 'object')
    - chk_ai_reviews_reflection: CHECK (jsonb_typeof(user_reflection_payload) = 'object')
  '''
}

Table schedule_change_logs {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  roadmap_id uuid [not null, note: 'Lộ trình có lịch bị thay đổi']
  schedule_id uuid [note: 'Lịch chính thức bị tác động']
  task_id uuid [note: 'Nhiệm vụ cụ thể bị tác động nếu dời đơn lẻ']
  trigger_type varchar(30) [not null, note: 'Nguồn gây thay đổi: DOMINO_SHIFT, MANUAL_EDIT, AI_REPLAN, CALENDAR_SYNC']
  reason text [note: 'Lý do thay đổi lịch trình']
  affected_tasks_count integer [not null, default: 1, note: 'Tổng số nhiệm vụ bị thay đổi ngày/giờ học trong đợt này']
  total_shifted_minutes integer [not null, default: 0, note: 'Tổng số phút học bị dịch chuyển']
  diff_payload jsonb [not null, default: '{}', note: 'Trạng thái trước và sau thay đổi']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  disruption_category varchar(40) [note: 'Nguyên nhân gián đoạn do người học hoặc hệ thống ghi']
  counts_toward_budget boolean [not null, default: true, note: 'Có tính vào ngân sách dời lịch tuần hay không']

  indexes {
    (roadmap_id, created_at) [name: 'idx_sched_change_logs_roadmap_created', type: btree, note: 'created_at DESC']
    (schedule_id) [name: 'idx_sched_change_logs_schedule_id', type: btree, note: 'WHERE (schedule_id IS NOT NULL)']
    (task_id) [name: 'idx_sched_change_logs_task_id', type: btree, note: 'WHERE (task_id IS NOT NULL)']
    (trigger_type, created_at) [name: 'idx_sched_change_logs_trigger', type: btree, note: 'created_at DESC']
  }

  Note: '''
    Nhật ký các lần thay đổi lịch.
    - chk_sched_change_logs_affected: CHECK (affected_tasks_count >= 0)
    - chk_sched_change_logs_minutes: CHECK (total_shifted_minutes >= 0)
    - chk_sched_change_logs_payload: CHECK (jsonb_typeof(diff_payload) = 'object')
    - chk_sched_change_logs_trigger: CHECK (trigger_type IN ('DOMINO_SHIFT', 'MANUAL_EDIT', 'AI_REPLAN', 'CALENDAR_SYNC'))
  '''
}

Table milestone_proofs {
  id uuid [pk, not null, note: 'Khóa chính']
  milestone_id uuid [not null, note: 'Mốc kiến thức được khảo sát năng lực']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  status varchar(24) [not null, default: 'READY', note: 'Trạng thái bài: READY, PASSED, NEEDS_REVIEW']
  questions jsonb [not null, default: '[]', note: 'Danh sách 3 câu hỏi']
  answers jsonb [not null, default: '[]', note: 'Câu trả lời của người học']
  score integer [note: 'Tổng điểm 0–100']
  confidence numeric(5,4) [note: 'Độ tin cậy của kết quả chấm, 0–1']
  corrective_action text [note: 'Gợi ý khắc phục']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  submitted_at timestamptz [note: 'Thời điểm nộp']
  attempt_no integer [not null, default: 1, note: 'Lần làm thứ mấy']
  question_meta jsonb [not null, default: '[]', note: 'Vai trò, trọng số và đáp án tham chiếu của từng câu, không gửi cho client']
  question_scores jsonb [not null, default: '[]', note: 'Điểm từng câu']
  answer_evidence jsonb [not null, default: '[]', note: 'Trích dẫn trong câu trả lời làm căn cứ chấm']
  mistake_taxonomy_json jsonb [not null, default: '[]', note: 'Lỗi sai theo 4 nhóm: MISSING_FOUNDATION, CONCEPT_MISCONCEPTION, PROCESS_ERROR, LACK_OF_PRACTICE']
  takeaway_alignment jsonb [not null, default: '[]', note: 'Kết quả đối chiếu đúc kết với nội dung nhiệm vụ']
  grounding_snapshot jsonb [not null, default: '{}', note: 'Dữ liệu nền dùng để ra đề, chấm']
  next_attempt_allowed_at timestamptz [note: 'Thời điểm được làm lại']
  graded_at timestamptz [note: 'Thời điểm chấm']

  indexes {
    (milestone_id, graded_at) [name: 'idx_milestone_proofs_milestone_graded', type: btree]
    (user_id, milestone_id) [name: 'idx_milestone_proofs_owner', type: btree]
  }

  Note: '''
    Các lần làm bài kiểm tra cột mốc: đề, câu trả lời, điểm và kết quả.
    - chk_milestone_proofs_answer_evidence_array: CHECK (jsonb_typeof(answer_evidence) = 'array')
    - chk_milestone_proofs_attempt_no: CHECK (attempt_no >= 1)
    - chk_milestone_proofs_confidence: CHECK ((confidence IS NULL) OR ((confidence >= 0) AND (confidence <= 1)))
    - chk_milestone_proofs_grounding_object: CHECK (jsonb_typeof(grounding_snapshot) = 'object')
    - chk_milestone_proofs_mistake_taxonomy_json_array: CHECK (jsonb_typeof(mistake_taxonomy_json) = 'array')
    - chk_milestone_proofs_question_meta_array: CHECK (jsonb_typeof(question_meta) = 'array')
    - chk_milestone_proofs_question_scores_array: CHECK (jsonb_typeof(question_scores) = 'array')
    - chk_milestone_proofs_status: CHECK (status IN ('READY', 'PASSED', 'NEEDS_REVIEW'))
    - chk_milestone_proofs_takeaway_alignment_array: CHECK (jsonb_typeof(takeaway_alignment) = 'array')
  '''
}

// ============================================================================
// SHARED_KERNEL (6 TABLES)
// ============================================================================

Table outbox_events {
  id uuid [pk, not null, default: `gen_random_uuid()`, note: 'Khóa chính']
  aggregate_type varchar(100) [not null, note: 'Loại đối tượng phát sinh sự kiện']
  aggregate_id uuid [not null, note: 'Định danh của Aggregate Root phát sinh sự kiện']
  event_type varchar(120) [not null, note: 'Loại sự kiện miền']
  payload jsonb [not null, note: 'Dữ liệu chi tiết của sự kiện miền']
  status varchar(20) [not null, default: 'PENDING', note: 'Trạng thái chuyển tiếp: PENDING, PUBLISHED, FAILED']
  retry_count integer [not null, default: 0, note: 'Số lần thử tiếp vận lại khi Redis gặp sự cố tạm thời']
  correlation_id varchar(64) [note: 'Mã truy vết từ yêu cầu HTTP tới tác vụ nền']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  published_at timestamptz [note: 'Thời điểm chuyển tiếp thành công']

  indexes {
    (aggregate_type, aggregate_id) [name: 'idx_outbox_events_aggregate', type: btree]
    (created_at) [name: 'idx_outbox_events_pending', type: btree, note: 'WHERE (status = \'PENDING\')']
  }

  Note: '''
    Sự kiện miền ghi cùng giao dịch nghiệp vụ, chờ chuyển tiếp.
    - chk_outbox_events_payload: CHECK (jsonb_typeof(payload) = 'object')
    - chk_outbox_events_published: CHECK (((status = 'PUBLISHED') AND (published_at IS NOT NULL)) OR ((status <> 'PUBLISHED') AND (published_at IS NULL)))
    - chk_outbox_events_retry: CHECK (retry_count >= 0)
    - chk_outbox_events_status: CHECK (status IN ('PENDING', 'PUBLISHED', 'FAILED'))
  '''
}

Table processed_events {
  event_id uuid [not null, note: 'Sự kiện đã xử lý']
  handler_name varchar(120) [not null, note: 'Tên trình xử lý']
  processed_at timestamptz [not null, default: `now()`, note: 'Thời điểm hoàn tất xử lý sự kiện thành công']

  indexes {
    (event_id, handler_name) [pk]
  }

  Note: '''
    Dấu vết sự kiện đã xử lý, bảo đảm mỗi handler chỉ xử lý một lần.
  '''
}

Table workflow_runs {
  id uuid [pk, not null, note: 'Khóa chính']
  user_id uuid [not null, note: 'Người dùng sở hữu bản ghi']
  goal_id uuid [note: 'Mục tiêu liên kết']
  roadmap_id uuid [note: 'Lộ trình liên kết']
  workflow_type varchar(40) [not null, note: 'Loại Workflow điều phối: PLAN_CREATION, SCHEDULE_GENERATION, OVERDUE_RECOVERY, WEEKLY_REVIEW, CONTINUOUS_LEARNING']
  current_step varchar(60) [not null, note: 'Tên bước đang thực thi hoặc đang tạm dừng chờ người học']
  status varchar(25) [not null, default: 'RUNNING', note: 'Trạng thái vòng đời của Workflow: RUNNING, PAUSED_WAITING_USER, COMPLETED, FAILED, CANCELLED']
  context_snapshot jsonb [not null, default: '{}', note: 'Ảnh chụp ngữ cảnh bền vững để tiếp tục Workflow sau khi tạm dừng']
  error_detail text [note: 'Chi tiết lỗi nếu Workflow chuyển sang FAILED']
  started_at timestamptz [not null, default: `now()`, note: 'Thời điểm bắt đầu chạy Workflow']
  paused_at timestamptz [note: 'Thời điểm tạm dừng tại cổng Human-in-the-Loop']
  completed_at timestamptz [note: 'Thời điểm hoàn tất Workflow']
  created_at timestamptz [not null, default: `now()`, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, default: `now()`, note: 'Thời điểm cập nhật gần nhất']

  indexes {
    (goal_id) [name: 'idx_workflow_runs_goal_id', type: btree]
    (roadmap_id, workflow_type) [name: 'idx_workflow_runs_roadmap_type', type: btree]
    (user_id, status, updated_at) [name: 'idx_workflow_runs_user_status', type: btree]
  }

  Note: '''
    Trạng thái bền vững của quy trình AI nhiều bước.
    - chk_workflow_runs_snapshot: CHECK (jsonb_typeof(context_snapshot) = 'object')
    - chk_workflow_runs_status: CHECK (status IN ('RUNNING', 'PAUSED_WAITING_USER', 'COMPLETED', 'FAILED', 'CANCELLED'))
    - chk_workflow_runs_type: CHECK (workflow_type IN ('PLAN_CREATION', 'SCHEDULE_GENERATION', 'OVERDUE_RECOVERY', 'WEEKLY_REVIEW', 'CONTINUOUS_LEARNING'))
  '''
}

Table workflow_step_executions {
  id uuid [pk, not null, note: 'Khóa chính']
  workflow_run_id uuid [not null, note: 'Quy trình cha']
  step_name varchar(60) [not null, note: 'Tên bước']
  step_order smallint [not null, note: 'Thứ tự bước trong quy trình']
  status varchar(25) [not null, default: 'RUNNING', note: 'Trạng thái của bước thực thi: PENDING, RUNNING, WAITING_USER, COMPLETED, FAILED, SKIPPED']
  input_summary jsonb [not null, default: '{}', note: 'Tóm tắt đầu vào của bước thực thi']
  output_payload jsonb [not null, default: '{}', note: 'Kết quả đầu ra của bước thực thi']
  ai_usage_log_id uuid [note: 'Lượt gọi LLM của bước này, nếu có']
  retry_count smallint [not null, default: '0', note: 'Số lần thử lại của bước thực thi']
  started_at timestamptz [not null, default: `now()`, note: 'Thời điểm bắt đầu bước']
  completed_at timestamptz [note: 'Thời điểm hoàn thành bước']

  indexes {
    (ai_usage_log_id) [name: 'idx_workflow_step_executions_ai_log_id', type: btree]
    (workflow_run_id, step_order) [name: 'idx_workflow_step_executions_run_order', type: btree]
  }

  Note: '''
    Điểm kiểm tra của từng bước trong một quy trình.
    - chk_workflow_steps_input_json: CHECK (jsonb_typeof(input_summary) = 'object')
    - chk_workflow_steps_order: CHECK (step_order >= 1)
    - chk_workflow_steps_output_json: CHECK (jsonb_typeof(output_payload) = 'object')
    - chk_workflow_steps_retry: CHECK (retry_count >= 0)
    - chk_workflow_steps_status: CHECK (status IN ('PENDING', 'RUNNING', 'WAITING_USER', 'COMPLETED', 'FAILED', 'SKIPPED'))
  '''
}

Table ai_provider_configs {
  id uuid [pk, not null, note: 'Khóa chính']
  provider varchar(30) [not null, note: 'Nhà cung cấp: gemini, openai, anthropic']
  base_url varchar(2048) [note: 'Địa chỉ API']
  api_key_encrypted text [note: 'Khóa API mã hóa Fernet']
  api_key_last4 varchar(4) [note: '4 ký tự cuối để hiển thị']
  model varchar(200) [not null, note: 'Mô hình mặc định']
  model_low varchar(200) [note: 'Mô hình cho tác vụ nhẹ']
  model_medium varchar(200) [note: 'Mô hình cho tác vụ trung bình']
  model_high varchar(200) [note: 'Mô hình cho tác vụ nặng']
  thinking_control varchar(30) [not null, note: 'Cách điều khiển mức suy luận: model_suffix, param']
  is_active boolean [not null, note: 'Bản đang có hiệu lực']
  version integer [not null, note: 'Số phiên bản, dùng cho khóa lạc quan']
  updated_by_user_id uuid [not null, note: 'Quản trị viên cập nhật']
  created_at timestamptz [not null, note: 'Thời điểm tạo']
  updated_at timestamptz [not null, note: 'Thời điểm cập nhật gần nhất']
  input_price_per_million numeric(18,8) [note: 'Giá 1 triệu token đầu vào']
  cached_input_price_per_million numeric(18,8) [note: 'Giá 1 triệu token đầu vào có cache']
  output_price_per_million numeric(18,8) [note: 'Giá 1 triệu token đầu ra']

  indexes {
    (is_active) [unique, name: 'uq_ai_provider_config_active', type: btree, note: 'WHERE is_active']
  }

  Note: '''
    Các phiên bản cấu hình nhà cung cấp LLM; mỗi lúc một bản có hiệu lực.
    - chk_ai_config_prices: CHECK (((input_price_per_million IS NULL) AND (cached_input_price_per_million IS NULL) AND (output_price_per_million IS NULL)) OR ((input_price_per_million IS NOT NULL) AND (input_price_per_million >= 0) AND (input_price_per_million <= 1000000) AND (cached_input_price_per_million IS NOT NULL) AND (cached_input_price_per_million >= 0) AND (cached_input_price_per_million <= 1000000) AND (output_price_per_million IS NOT NULL) AND (output_price_per_million >= 0) AND (output_price_per_million <= 1000000)))
    - chk_ai_config_provider: CHECK (provider IN ('gemini', 'openai', 'anthropic'))
    - chk_ai_config_thinking: CHECK (thinking_control IN ('model_suffix', 'param'))
    - chk_ai_config_version: CHECK (version > 0)
  '''
}

Table audit_logs {
  id uuid [pk, not null, note: 'Khóa chính']
  actor_user_id uuid [note: 'Người thực hiện']
  target_user_id uuid [note: 'Người dùng bị tác động']
  action varchar(120) [not null, note: 'Mã hành động']
  resource_type varchar(80) [not null, note: 'Loại tài nguyên']
  resource_id varchar(120) [note: 'Mã tài nguyên']
  reason text [note: 'Lý do do người thực hiện nhập']
  metadata_json jsonb [note: 'Dữ liệu bổ sung, không chứa secret']
  created_at timestamptz [not null, note: 'Thời điểm tạo']

  indexes {
    (action, created_at) [name: 'idx_audit_logs_action_created', type: btree]
    (actor_user_id, created_at) [name: 'idx_audit_logs_actor_created', type: btree]
    (target_user_id, created_at) [name: 'idx_audit_logs_target_created', type: btree]
  }

  Note: '''
    Nhật ký thao tác quản trị và thao tác nhạy cảm.
  '''
}

// ============================================================================
// FOREIGN KEYS
// ============================================================================

Ref fk_learner_profiles_user: learner_profiles.user_id - users.id [delete: cascade]
Ref fk_webcal_tokens_user: webcal_tokens.user_id - users.id [delete: cascade]
Ref fk_calendar_connections_user: calendar_connections.user_id > users.id [delete: cascade]
Ref availabilities_user_id_fkey: availabilities.user_id - users.id [delete: cascade]
Ref availability_slots_availability_id_fkey: availability_slots.availability_id > availabilities.id [delete: cascade]
Ref ai_quotas_user_id_fkey: ai_quotas.user_id - users.id [delete: cascade]
Ref fk_ai_quota_res_quota: ai_quota_reservations.quota_id > ai_quotas.id [delete: cascade]
Ref fk_ai_quota_res_user: ai_quota_reservations.user_id > users.id [delete: cascade]
Ref fk_ai_usage_logs_user: ai_usage_logs.user_id > users.id [delete: cascade]
Ref fk_payment_transactions_reconciled_by: payment_transactions.reconciled_by_admin_id > users.id [delete: set null]
Ref fk_payment_transactions_user: payment_transactions.user_id > users.id [delete: restrict]
Ref learner_memory_items_user_id_fkey: learner_memory_items.user_id > users.id [delete: cascade]
Ref learner_concept_masteries_user_id_fkey: learner_concept_masteries.user_id > users.id [delete: cascade]
Ref fk_notifications_user: notifications.user_id > users.id [delete: cascade]
Ref fk_user_consents_user: user_consents.user_id > users.id [delete: cascade]
Ref fk_goals_user: goals.user_id > users.id [delete: cascade]  // cross-context
Ref fk_roadmaps_goal: roadmaps.goal_id > goals.id [delete: cascade]
Ref fk_roadmaps_user: roadmaps.user_id > users.id [delete: cascade]  // cross-context
Ref fk_milestones_roadmap: milestones.roadmap_id > roadmaps.id [delete: cascade]
Ref fk_official_schedules_roadmap: official_schedules.roadmap_id - roadmaps.id [delete: cascade]
Ref fk_schedule_proposals_roadmap: schedule_proposals.roadmap_id > roadmaps.id [delete: cascade]
Ref fk_schedule_proposals_user: schedule_proposals.user_id > users.id [delete: cascade]  // cross-context
Ref fk_concept_prerequisites_prereq: concept_prerequisites.prerequisite_concept_id > learning_concepts.concept_id [delete: cascade]
Ref fk_concept_prerequisites_source: concept_prerequisites.source_concept_id > learning_concepts.concept_id [delete: cascade]
Ref knowledge_sources_goal_id_fkey: knowledge_sources.goal_id > goals.id [delete: cascade]
Ref knowledge_sources_user_id_fkey: knowledge_sources.user_id > users.id [delete: cascade]  // cross-context
Ref knowledge_chunks_goal_id_fkey: knowledge_chunks.goal_id > goals.id [delete: cascade]
Ref knowledge_chunks_source_id_fkey: knowledge_chunks.source_id > knowledge_sources.id [delete: cascade]
Ref fk_schedule_blocks_roadmap: schedule_blocks.roadmap_id > roadmaps.id [delete: cascade]
Ref fk_schedule_blocks_schedule: schedule_blocks.official_schedule_id > official_schedules.id [delete: cascade]
Ref fk_schedule_blocks_task: schedule_blocks.task_id > tasks.id [delete: cascade]  // cross-context
Ref fk_tasks_concept: tasks.concept_id > learning_concepts.concept_id [delete: set null]  // cross-context
Ref fk_tasks_milestone: tasks.milestone_id > milestones.id [delete: cascade]  // cross-context
Ref fk_tasks_official_schedule: tasks.official_schedule_id > official_schedules.id [delete: set null]  // cross-context
Ref fk_tasks_parent: tasks.parent_task_id > tasks.id [delete: set null]
Ref fk_tasks_roadmap: tasks.roadmap_id > roadmaps.id [delete: cascade]  // cross-context
Ref fk_task_deps_pred: task_dependencies.predecessor_id > tasks.id [delete: cascade]
Ref fk_task_deps_roadmap: task_dependencies.roadmap_id > roadmaps.id [delete: cascade]  // cross-context
Ref fk_task_deps_succ: task_dependencies.successor_id > tasks.id [delete: cascade]
Ref fk_study_sessions_roadmap: study_sessions.roadmap_id > roadmaps.id [delete: cascade]  // cross-context
Ref fk_study_sessions_user: study_sessions.user_id > users.id [delete: cascade]  // cross-context
Ref fk_session_tasks_session: session_tasks.session_id > study_sessions.id [delete: cascade]
Ref fk_session_tasks_task: session_tasks.task_id > tasks.id [delete: restrict]
Ref fk_study_notes_session: study_notes.session_id > study_sessions.id [delete: cascade]
Ref fk_study_notes_task: study_notes.task_id > tasks.id [delete: set null]
Ref fk_study_notes_user: study_notes.user_id > users.id [delete: cascade]  // cross-context
Ref fk_pause_records_roadmap: pause_records.roadmap_id > roadmaps.id [delete: cascade]  // cross-context
Ref fk_ai_reviews_milestone: ai_reviews.milestone_id > milestones.id [delete: cascade]  // cross-context
Ref fk_ai_reviews_roadmap: ai_reviews.roadmap_id > roadmaps.id [delete: cascade]  // cross-context
Ref fk_ai_reviews_user: ai_reviews.user_id > users.id [delete: cascade]  // cross-context
Ref fk_sched_change_logs_roadmap: schedule_change_logs.roadmap_id > roadmaps.id [delete: cascade]  // cross-context
Ref fk_sched_change_logs_schedule: schedule_change_logs.schedule_id > official_schedules.id [delete: set null]  // cross-context
Ref fk_sched_change_logs_task: schedule_change_logs.task_id > tasks.id [delete: set null]  // cross-context
Ref milestone_proofs_milestone_id_fkey: milestone_proofs.milestone_id > milestones.id [delete: cascade]  // cross-context
Ref milestone_proofs_user_id_fkey: milestone_proofs.user_id > users.id [delete: cascade]  // cross-context
Ref processed_events_event_id_fkey: processed_events.event_id > outbox_events.id [delete: cascade]
Ref workflow_runs_goal_id_fkey: workflow_runs.goal_id > goals.id [delete: cascade]  // cross-context
Ref workflow_runs_roadmap_id_fkey: workflow_runs.roadmap_id > roadmaps.id [delete: cascade]  // cross-context
Ref workflow_runs_user_id_fkey: workflow_runs.user_id > users.id [delete: cascade]  // cross-context
Ref workflow_step_executions_ai_usage_log_id_fkey: workflow_step_executions.ai_usage_log_id > ai_usage_logs.id [delete: set null]  // cross-context
Ref workflow_step_executions_workflow_run_id_fkey: workflow_step_executions.workflow_run_id > workflow_runs.id [delete: cascade]

TableGroup AccountContext [color: #4F46E5] {
  users
  learner_profiles
  webcal_tokens
  calendar_connections
  availabilities
  availability_slots
  ai_quotas
  ai_quota_reservations
  ai_usage_logs
  payment_transactions
  learner_memory_items
  learner_concept_masteries
  notifications
  billing_plan_versions
  user_consents
}

TableGroup PlanningContext [color: #059669] {
  goals
  roadmaps
  milestones
  official_schedules
  schedule_proposals
  learning_concepts
  concept_prerequisites
  knowledge_sources
  knowledge_chunks
  schedule_blocks
}

TableGroup ExecutionContext [color: #D97706] {
  tasks
  task_dependencies
  study_sessions
  session_tasks
  study_notes
}

TableGroup EvaluationContext [color: #DB2777] {
  pause_records
  ai_reviews
  schedule_change_logs
  milestone_proofs
}

TableGroup SharedKernel [color: #64748B] {
  outbox_events
  processed_events
  workflow_runs
  workflow_step_executions
  ai_provider_configs
  audit_logs
}
```

---

## 3. Đặc tả Chi tiết 40 Bảng Dữ liệu Vật lý theo 4 Bounded Contexts + Shared Kernel (`15 / 10 / 5 / 4 / 6`)

| STT Module | Bounded Context | Số lượng Bảng | Danh sách Bảng Vật lý (`schema.sql`) |
| :--- | :--- | :---: | :--- |
| **1** | `account` | **15 bảng** | `users`, `learner_profiles`, `webcal_tokens`, `calendar_connections`, `availabilities`, `availability_slots`, `ai_quotas`, `ai_quota_reservations`, `ai_usage_logs`, `payment_transactions`, `learner_memory_items`, `learner_concept_masteries`, `notifications`, `billing_plan_versions`, `user_consents` |
| **2** | `planning` | **10 bảng** | `goals`, `roadmaps`, `milestones`, `official_schedules`, `schedule_proposals`, `learning_concepts`, `concept_prerequisites`, `knowledge_sources`, `knowledge_chunks`, `schedule_blocks` |
| **3** | `execution` | **5 bảng** | `tasks`, `task_dependencies`, `study_sessions`, `session_tasks`, `study_notes` |
| **4** | `evaluation` | **4 bảng** | `pause_records`, `ai_reviews`, `schedule_change_logs`, `milestone_proofs` |
| **5** | `shared_kernel` | **6 bảng** | `outbox_events`, `processed_events`, `workflow_runs`, `workflow_step_executions`, `ai_provider_configs`, `audit_logs` |
| **Tổng cộng** | **4 Contexts + Shared Kernel** | **40 bảng** | **Chuẩn hóa 3NF/BCNF, tích hợp `pgvector`, đồng bộ 100% với Learning Intelligence Harness & Alembic head (`0028_drop_notification_prefs`)** |

### 3.1. Bounded Context 1 (`account` — 15 Bảng): Định danh, Hồ sơ SRL, Trí nhớ Cấu trúc hóa 4×3, Thành thạo Khái niệm, Thời gian rảnh, Quota 2 Pha, Đồng bộ Lịch, Thanh toán, Thông báo & Đồng ý Xử lý Dữ liệu
1. `users`: Định danh gốc người học và quản trị viên (`LEARNER`, `ADMIN`), gói dịch vụ (`FREE`, `PREMIUM`), trạng thái khóa tài khoản (`is_locked`), hạn gói dịch vụ (`premium_expires_at`), mốc đăng nhập gần nhất (`last_login_at`), mật khẩu băm Argon2id và múi giờ IANA.
2. `learner_profiles`: Hồ sơ năng lực 1:1 theo lý thuyết Tự điều chỉnh học tập Zimmerman SRL, lưu trữ thời lượng tập trung tối ưu (`optimal_focus_duration_mins`), hệ số chệch ước lượng (`estimation_bias_factor`), và tỷ lệ hoàn thành tuần.
3. `webcal_tokens`: Token đồng bộ lịch 1 chiều xuất feed `.ics` bảo mật (bản băm SHA-256 của CSPRN 32-byte hex, `token_hash` UNIQUE, `is_active`, `last_used_at`, `rotated_at`).
4. `calendar_connections`: Kết nối đồng bộ 2 chiều qua OAuth2 với lịch ngoài (`provider IN ('GOOGLE', 'OUTLOOK')`, hiện chỉ có adapter Google Calendar; `sync_status IN ('ACTIVE', 'REVOKED', 'ERROR')`). `oauth_refresh_token_encrypted` mã hóa Fernet; `sync_token`, `channel_id`, `resource_id`, `channel_token_hash`, `channel_expiration` phục vụ đồng bộ tăng dần và push notification.
5. `availabilities`: Cấu hình thời gian rảnh tổng thể, quan hệ `0..1` với `users`: `MODE_A` là quỹ giờ mỗi ngày trong `daily_quotas` JSONB, `MODE_B` là khung giờ cố định trong `availability_slots`. CSDL kiểm `mode`, `calendar_integration_mode` và `min_session_minutes` (15–120); miền giá trị của `daily_quotas` do tầng domain kiểm.
6. `availability_slots`: Chuẩn hóa 3NF lưu từng khung giờ rảnh theo ngày trong tuần (`day_of_week` 0–6, `start_time`, `end_time`, `end_day_offset` 0/1, `slot_type` `ALLOWED`/`FIXED`, `energy_level` `HIGH`/`MEDIUM`/`LOW`, `is_active`). Chỉ mục `idx_avail_slots_availability_day` phục vụ đọc theo ngày.
7. `ai_quotas`: Quản trị hạn ngạch gọi AI trong chu kỳ tháng (`FREE`: 30, `PREMIUM`: 300), bộ đếm lượt đang giữ chỗ `reserved_calls` (`used_calls + reserved_calls <= monthly_limit`) và tổng số token tiêu thụ (`BIGINT`).
8. `ai_quota_reservations`: Sổ cái giữ chỗ hạn ngạch AI 2 pha (`id`, `quota_id`, `user_id`, `operation_type`, `status` `IN ('RESERVED', 'COMMITTED', 'RELEASED', 'EXPIRED')`, `tokens_reserved`, `expires_at` với TTL động **120–360 giây**, `created_at`, `resolved_at`).
9. `ai_usage_logs`: Nhật ký từng lần gọi LLM qua `LLMProviderPort`: mô hình đã xử lý, token, độ trễ, chi phí ước tính, trạng thái. `action_type` có 12 loại nghiệp vụ; khởi động lại lộ trình có loại riêng `'RESET_RITUAL'`, tách khỏi `'OVERDUE_RECOVERY'`. `idempotency_key` chống ghi trùng; mã giữ chỗ quota nằm trong `audit_metadata`, không phải khóa ngoại.
10. `payment_transactions`: Giao dịch nâng cấp gói `PREMIUM` (`status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'EXPIRED')`; `paid_at` chỉ có khi `PAID`). `ON DELETE RESTRICT` trên `user_id` bảo vệ lịch sử tài chính; `reconciled_by_admin_id` ghi quản trị viên đã đối soát.
11. `learner_memory_items`: Trí nhớ người học có cấu trúc theo **4 nhóm** (`PROFILE`, `BEHAVIORAL`, `KNOWLEDGE`, `INTERACTION`) × **3 mức nhận thức** (`EXPLICIT`, `OBSERVED`, `INFERRED`). Mỗi nhận định (`memory_key`) có `value`, `evidence`, `sample_size`, khoảng quan sát, `confidence` (0–1) và `status IN ('PENDING', 'CONFIRMED', 'REJECTED')`. Khóa duy nhất `UNIQUE (user_id, memory_key)`.
12. `learner_concept_masteries`: Mức thành thạo từng khái niệm và lịch ôn, giữ qua nhiều lộ trình (`concept_key`, `mastery_score` 0–1, `mastery_level IN ('NOVICE', 'DEVELOPING', 'PROFICIENT', 'MASTERED')`, `evidence_count`, `review_interval_days`, `consecutive_passes`, `next_review_at`, `mistake_pattern_summary JSONB`). `concept_key` không phải khóa ngoại vì khái niệm có thể nằm ngoài `learning_concepts`. Khóa duy nhất `UNIQUE (user_id, concept_key)`.
13. `notifications`: Lưu trữ thông báo bền vững cho Trung tâm Thông báo (Notification Center) của người học (`id UUID PK`, `user_id UUID FK -> users(id) ON DELETE CASCADE`, `event_id UUID NULL` phục vụ chống lặp từ Outbox/Sweeper, `notification_type VARCHAR(64)`, `title VARCHAR(200)`, `content TEXT`, `resource_url VARCHAR(255)`, `is_read BOOLEAN DEFAULT false`, `read_at TIMESTAMPTZ`, `created_at`, `updated_at` kèm trigger `trg_notifications_updated_at`). Trang bị Partial Unique Index `uq_notifications_user_event_type (user_id, event_id, notification_type) WHERE event_id IS NOT NULL` và chỉ mục đọc nhanh `idx_notifications_user_unread (user_id, is_read, created_at DESC)`.
14. `billing_plan_versions`: Các phiên bản danh mục gói dịch vụ do quản trị viên phát hành (`version` là khóa chính, nội dung trong `catalog` JSONB). Chỉ thêm phiên bản mới, không sửa phiên bản cũ.
15. `user_consents`: Lịch sử đồng ý hoặc rút lại đồng ý xử lý dữ liệu theo từng mục đích (`purpose`, `granted`, `policy_version`, `source`); địa chỉ IP chỉ lưu bản băm.

### 3.2. Bounded Context 2 (`planning` — 10 Bảng): Mục tiêu, Lộ trình, Cột mốc, Lịch chính thức (Resilience Policy), Đề xuất Lịch (What-If), Đồ thị Tri thức, Knowledge Engine (RAG) & Khối Lịch Học (`schedule_blocks`)
16. `goals`: Mục tiêu tự học tổng quát của người dùng (`title`, `raw_description`, `target_date`, `status` `IN ('DRAFT', 'CLARIFIED', 'ACTIVE', 'PAUSED', 'COMPLETED', 'ABANDONED')`, `prior_knowledge_level`, `clarification_context`).
17. `roadmaps`: Lộ trình học tập chi tiết được phân rã từ Goal, liên kết 1:1 qua `goal_id UNIQUE`, quản lý trạng thái máy (`INITIALIZED`, `ACTIVE`, `PAUSED`, `COMPLETED`, `ARCHIVED`), ngân sách dời lịch (`weekly_reschedule_budget`, `weekly_reschedule_used`, `budget_week_start`), mốc hoạt động gần nhất (`last_study_activity_at`) và `reset_ritual_count`.
18. `milestones`: Các mốc kiến thức tuần tự Cấp 1 trong lộ trình (`sequence_order`), trang bị ràng buộc `DEFERRABLE INITIALLY DEFERRED`, kèm cờ trạng thái thẩm định năng lực `proof_status` (`UNVERIFIED`, `PENDING_REVIEW`, `PROVEN`, `NEEDS_REVIEW`).
19. `official_schedules`: Bản lịch chính thức đang kích hoạt (**Frozen Baseline Planned Schedule** kèm **Resilience Policy**): quản lý `version_number`, `strategy`, đóng băng `total_sessions` và `total_planned_minutes` cho KPI 3, đồng thời lưu cấu hình chống đứt gãy lịch trình: `buffer_minutes_per_week` (mặc định 60 phút), `recovery_window_days` (mặc định 7 ngày, `1..30`), `daily_workload_cap_minutes` (mặc định 180 phút, `15..720`), và trọng số ổn định `stability_weight` (mặc định `0.80`, `0.00..1.00`).
20. `schedule_proposals`: Đề xuất lịch xem trước do AI/Scheduler sinh (`proposal_data` JSONB), mở rộng `proposal_type` hỗ trợ 6 loại: `'INITIAL_SCHEDULE'`, `'AI_RECOVERY'`, `'POST_FAILURE_RESET'`, `'WHAT_IF_SIMULATION'`, `'SCHEDULE_ONLY_REOPTIMIZE'`, `'REVISION_INSERT'`.
21. `learning_concepts`: Cơ sở Tri thức Toàn cục (Global Knowledge Base) chuẩn hóa (`concept_id VARCHAR(120) PRIMARY KEY`, `title`, `summary`, `domain`, `difficulty_level`, `estimated_effort_minutes`, `keywords`, `learning_outcomes`, `verification_status`, `version`).
22. `concept_prerequisites`: Quản lý đồ thị tri thức có hướng biểu diễn quan hệ phụ thuộc tiên quyết giữa các khái niệm (`source_concept_id`, `prerequisite_concept_id`, `relation_type IN ('REQUIRES', 'RECOMMENDED_BEFORE')`, `rationale`).
23. `knowledge_sources`: Quản lý các nguồn tài liệu học tập đầu vào do người học cung cấp cho từng mục tiêu (`user_id`, `goal_id`, `source_type IN ('PDF', 'DOCX', 'TXT', 'URL')`, `title`, `source_uri`, bản băm nội dung SHA-256 `content_hash`, trạng thái bóc tách `ingestion_status IN ('PENDING', 'PROCESSING', 'INDEXED', 'FAILED', 'QUARANTINED')`, `chunk_count`, `provenance_metadata JSONB`, `error_detail`).
24. `knowledge_chunks`: Lưu trữ từng phân đoạn văn bản bóc tách từ `knowledge_sources` phục vụ truy xuất lai Hybrid RAG (`source_id`, `goal_id`, `chunk_index`, `section_title`, `page_number`, `content`, `token_count`, `search_vector TSVECTOR` cho tìm kiếm từ khóa GIN, `embedding vector(768)` cho tìm kiếm ngữ nghĩa HNSW, và `provenance_json JSONB`). Khóa duy nhất `UNIQUE (source_id, chunk_index)`.
25. `schedule_blocks`: Lưu trữ các **Khối Lịch Học Thực thi & Ánh xạ Sự kiện Lịch Ngoại vi**. Cho phép 1 `Task` (`tasks.estimated_minutes` = nỗ lực ước tính bởi AI, ví dụ 120 phút) được Bộ lập lịch tất định chia thành nhiều khối lịch (`scheduled_duration_minutes`, ví dụ 2 khối 60 phút với `sequence_in_task = 1, 2`), hoặc tạo các khối không gắn task cố định như `BUFFER`, `REVISION`, `RECOVERY` (`block_type IN ('STUDY', 'BUFFER', 'REVISION', 'RECOVERY')`), đồng thời lưu `external_calendar_event_id` để đồng bộ 2 chiều với Google Calendar và `is_protected` để khóa các khối lịch ưu tiên.

#### Ma trận Phân loại Intra-Context FK vs Cross-Context FK (Theo Phân rã `15 / 10 / 5 / 4 / 6`)

| Khóa ngoại Vật lý (`Child.column -> Parent(id)`) | Context Nguồn -> Context Đích | Phân loại FK | Hành vi `ON DELETE` | Quy tắc Giao tiếp Kiến trúc (`import-linter`) |
| :--- | :---: | :---: | :---: | :--- |
| `learner_profiles.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `account`. |
| `webcal_tokens.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `account`. |
| `calendar_connections.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `account`. |
| `availabilities.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `account`. |
| `availability_slots.availability_id -> availabilities(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Mapper 3NF <-> `WeeklySchedule` / `TimeSlot`. |
| `ai_quotas.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `account`. |
| `ai_quota_reservations.quota_id -> ai_quotas(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Giao dịch ACID 2 pha nội bộ `account`. |
| `ai_quota_reservations.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `account`. |
| `ai_usage_logs.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `account`. |
| `payment_transactions.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `RESTRICT` | Bảo vệ chứng từ thanh toán nội bộ `account`. |
| `payment_transactions.reconciled_by_admin_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `SET NULL` | Ghi quản trị viên đã đối soát giao dịch (nullable). |
| `learner_memory_items.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Quản lý trí nhớ người học cấu trúc hóa nội bộ `account`. |
| `learner_concept_masteries.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Quản lý thành thạo khái niệm theo người dùng trong `account`. |
| `notifications.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Thông báo thuộc về một người học. |
| `user_consents.user_id -> users(id)` | `account` -> `account` | **Intra-Context FK** | `CASCADE` | Lịch sử đồng ý thuộc về một người dùng. |
| `goals.user_id -> users(id)` | `planning` -> `account` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `user_id` (UUID), cấm ORM JOIN sang `account`. |
| `roadmaps.user_id -> users(id)` | `planning` -> `account` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `user_id` (UUID), cấm ORM JOIN sang `account`. |
| `roadmaps.goal_id -> goals(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `milestones.roadmap_id -> roadmaps(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `official_schedules.roadmap_id -> roadmaps(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `schedule_proposals.roadmap_id -> roadmaps(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `schedule_proposals.user_id -> users(id)` | `planning` -> `account` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `user_id` (UUID), cấm ORM JOIN sang `account`. |
| `concept_prerequisites.source_concept_id -> learning_concepts(concept_id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `concept_prerequisites.prerequisite_concept_id -> learning_concepts(concept_id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `knowledge_sources.user_id -> users(id)` | `planning` -> `account` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `user_id` (UUID), cấm ORM JOIN sang `account`. |
| `knowledge_sources.goal_id -> goals(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `knowledge_chunks.source_id -> knowledge_sources(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `knowledge_chunks.goal_id -> goals(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn Hybrid RAG nội bộ trong `planning`. |
| `schedule_blocks.roadmap_id -> roadmaps(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `schedule_blocks.official_schedule_id -> official_schedules(id)` | `planning` -> `planning` | **Intra-Context FK** | `CASCADE` | Cho phép truy vấn nội bộ trong `planning`. |
| `schedule_blocks.task_id -> tasks(id)` | `planning` -> `execution` | **Cross-Context FK** | `CASCADE` | Liên kết khối lịch với `task_id` (nullable cho `BUFFER`), cấm ORM JOIN. |
| `tasks.roadmap_id -> roadmaps(id)` | `execution` -> `planning` | **Cross-Context FK** | `CASCADE` | Giao tiếp qua `public_api.py` / `outbox_events`, cấm ORM JOIN. |
| `tasks.milestone_id -> milestones(id)` | `execution` -> `planning` | **Cross-Context FK** | `CASCADE` | Giao tiếp qua `public_api.py` / `outbox_events`, cấm ORM JOIN. |
| `tasks.official_schedule_id -> official_schedules(id)` | `execution` -> `planning` | **Cross-Context FK** | `SET NULL` | Giao tiếp qua `public_api.py` / `outbox_events`, cấm ORM JOIN. |
| `tasks.parent_task_id -> tasks(id)` | `execution` -> `execution` | **Intra-Context FK** | `SET NULL` | Cây phân cấp subtask nội bộ `execution` (`FR-EXEC-005`). |
| `tasks.concept_id -> learning_concepts(concept_id)` | `execution` -> `planning` | **Cross-Context FK** | `SET NULL` | Liên kết khái niệm tri thức, cấm ORM JOIN sang `planning`. |
| `task_dependencies.predecessor_id -> tasks(id)` | `execution` -> `execution` | **Intra-Context FK** | `CASCADE` | Đồ thị DAG nội bộ trong `execution`. |
| `task_dependencies.successor_id -> tasks(id)` | `execution` -> `execution` | **Intra-Context FK** | `CASCADE` | Đồ thị DAG nội bộ trong `execution`. |
| `task_dependencies.roadmap_id -> roadmaps(id)` | `execution` -> `planning` | **Cross-Context FK** | `CASCADE` | Tham chiếu định danh lộ trình, cấm ORM JOIN sang `planning`. |
| `study_sessions.user_id -> users(id)` | `execution` -> `account` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `user_id` (UUID), cấm ORM JOIN sang `account`. |
| `study_sessions.roadmap_id -> roadmaps(id)` | `execution` -> `planning` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `roadmap_id` (UUID), cấm ORM JOIN sang `planning`. |
| `session_tasks.session_id -> study_sessions(id)` | `execution` -> `execution` | **Intra-Context FK** | `CASCADE` | Liên kết phiên học và nhiệm vụ nội bộ `execution`. |
| `session_tasks.task_id -> tasks(id)` | `execution` -> `execution` | **Intra-Context FK** | `RESTRICT` | Bảo vệ lịch sử học tập nội bộ trong `execution`. |
| `study_notes.user_id -> users(id)` | `execution` -> `account` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `user_id` (UUID), cấm ORM JOIN sang `account`. |
| `study_notes.session_id -> study_sessions(id)` | `execution` -> `execution` | **Intra-Context FK** | `CASCADE` | Liên kết ghi chú với phiên học nội bộ `execution`. |
| `study_notes.task_id -> tasks(id)` | `execution` -> `execution` | **Intra-Context FK** | `SET NULL` | Liên kết ghi chú với nhiệm vụ nội bộ `execution`. |
| `pause_records.roadmap_id -> roadmaps(id)` | `evaluation` -> `planning` | **Cross-Context FK** | `CASCADE` | Giao tiếp qua `public_api.py` / `outbox_events`, cấm ORM JOIN. |
| `ai_reviews.roadmap_id -> roadmaps(id)` | `evaluation` -> `planning` | **Cross-Context FK** | `CASCADE` | Truy xuất dữ liệu qua Query Port, cấm ORM JOIN. |
| `ai_reviews.user_id -> users(id)` | `evaluation` -> `account` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `user_id` (UUID), cấm ORM JOIN sang `account`. |
| `ai_reviews.milestone_id -> milestones(id)` | `evaluation` -> `planning` | **Cross-Context FK** | `CASCADE` | Truy xuất dữ liệu qua Query Port, cấm ORM JOIN. |
| `schedule_change_logs.roadmap_id -> roadmaps(id)` | `evaluation` -> `planning` | **Cross-Context FK** | `CASCADE` | Ghi nhật ký kiểm toán qua sự kiện/command, cấm ORM JOIN. |
| `schedule_change_logs.schedule_id -> official_schedules(id)` | `evaluation` -> `planning` | **Cross-Context FK** | `SET NULL` | Ghi nhật ký kiểm toán qua sự kiện/command, cấm ORM JOIN. |
| `schedule_change_logs.task_id -> tasks(id)` | `evaluation` -> `execution` | **Cross-Context FK** | `SET NULL` | Ghi nhật ký kiểm toán qua sự kiện/command, cấm ORM JOIN. |
| `milestone_proofs.milestone_id -> milestones(id)` | `evaluation` -> `planning` | **Cross-Context FK** | `CASCADE` | Khảo sát năng lực mốc kiến thức, cấm ORM JOIN. |
| `milestone_proofs.user_id -> users(id)` | `evaluation` -> `account` | **Cross-Context FK** | `CASCADE` | Chỉ truyền `user_id` (UUID), cấm ORM JOIN sang `account`. |
| `processed_events.event_id -> outbox_events(id)` | `shared_kernel` -> `shared_kernel` | **Intra-Context FK** | `CASCADE` | Đối soát Idempotent Consumer nội bộ `shared_kernel`. |
| `workflow_runs.user_id -> users(id)` | `shared_kernel` -> `account` | **Cross-Context FK** | `CASCADE` | Lưu định danh người học khởi chạy workflow. |
| `workflow_runs.goal_id -> goals(id)` | `shared_kernel` -> `planning` | **Cross-Context FK** | `CASCADE` | Liên kết mục tiêu đang chạy workflow (nullable). |
| `workflow_runs.roadmap_id -> roadmaps(id)` | `shared_kernel` -> `planning` | **Cross-Context FK** | `CASCADE` | Liên kết lộ trình đang chạy workflow (nullable). |
| `workflow_step_executions.workflow_run_id -> workflow_runs(id)` | `shared_kernel` -> `shared_kernel` | **Intra-Context FK** | `CASCADE` | Liên kết bước thực thi với phiên chạy workflow cha. |
| `workflow_step_executions.ai_usage_log_id -> ai_usage_logs(id)` | `shared_kernel` -> `account` | **Cross-Context FK** | `SET NULL` | Đối chiếu chi phí token/độ trễ của bước gọi LLM. |

### 3.3. Bounded Context 3 (`execution` — 5 Bảng): Nhiệm vụ (kèm Trích dẫn RAG), Tiên quyết DAG, Phiên học Pomodoro (kèm Daily Check-in), Liên kết Nhiệm vụ & Ghi chép
26. `tasks`: Đầu việc học tập chi tiết Cấp 2 (15–240 phút). Cột `estimated_minutes` đại diện cho **nỗ lực ước tính bởi AI (`estimated_effort`)**, trong khi thời lượng phân bổ lịch cụ thể theo từng buổi được quản lý tại `schedule_blocks.scheduled_duration_minutes`. Bổ sung cột `learning_resources_json JSONB NOT NULL DEFAULT '[]'::jsonb` lưu danh sách trích dẫn nguồn từ Knowledge Engine (`source_id`, `chunk_id`, `section`, `page`, `relevance`).
27. `task_dependencies`: Đồ thị có hướng không chu trình (DAG) quản lý quan hệ tiên quyết giữa các nhiệm vụ (`predecessor_id -> successor_id`, `is_mandatory`), kiểm định bởi `DagCycleValidator`.
28. `study_sessions`: Phiên thực thi học tập Pomodoro/Stopwatch, hỗ trợ `session_mode` (`STANDARD`, `MVS`), `timer_mode` (`POMODORO`, `STOPWATCH`), lưu trữ thời gian thực học (`actual_minutes`), cờ thiếu đúc kết `pending_takeaway`, mốc Heartbeat ping 60s gần nhất, và tích hợp 3 cột **Daily Learning Check-in** cuối phiên:
    - `checkin_time_sufficiency VARCHAR(20) NULL` (`'ENOUGH'`, `'TIGHT'`, `'INSUFFICIENT'`)
    - `checkin_perceived_difficulty VARCHAR(20) NULL` (`'EASY'`, `'AS_EXPECTED'`, `'HARDER'`)
    - `checkin_focus_level SMALLINT NULL` (`1..5`)
29. `session_tasks`: Bảng liên kết quan hệ Nhiều - Nhiều nội bộ Context `execution` giữa phiên học (`study_sessions`) và nhiệm vụ (`tasks`). Khóa ngoại `ON DELETE RESTRICT` trên `task_id` bảo vệ 100% lịch sử học tập.
30. `study_notes`: Ghi chép học tập phân loại rõ ràng: Bản nháp (`SCRATCHPAD`), Đúc kết cốt lõi (`TAKEAWAY`), và Ghi chú chung (`GENERAL`), tích hợp các trường thẩm định năng lực (`self_confidence`, `ai_evidence_score`, `alignment_flag`, `verification_status`).

### 3.4. Bounded Context 4 (`evaluation` — 4 Bảng): Lịch sử Tạm dừng, Báo cáo Đánh giá AI (kèm Phản tư Tuần), Nhật ký Biến động Lịch học & Bằng chứng Khảo sát Mốc (kèm Mistake Intelligence)
31. `pause_records`: Lưu trữ lịch sử các đợt tạm dừng lộ trình và số ngày tịnh tiến tự động của thuật toán **Domino Shift** (`shifted_days = pause_end_date - pause_start_date` khi `status = 'COMPLETED'`).
32. `ai_reviews`: Báo cáo đánh giá tiến độ định kỳ tuần (`WEEKLY`) hoặc sau mỗi cột mốc (`MILESTONE`). Bổ sung cột `user_reflection_payload JSONB NOT NULL DEFAULT '{}'::jsonb` lưu trữ 2–3 câu hỏi & câu trả lời **Weekly Reflection** chủ quan của người học trước khi AI tổng hợp báo cáo.
33. `schedule_change_logs`: Sổ nhật ký kiểm toán bất biến ghi nhận mọi đợt biến động lịch học (`trigger_type`, `disruption_category`, `counts_toward_budget`, `affected_tasks_count`, `total_shifted_minutes`, `diff_payload` JSONB).
34. `milestone_proofs`: Các lần kiểm tra cột mốc (Prove Mode), `status IN ('READY', 'PASSED', 'NEEDS_REVIEW')`, đánh số bằng `attempt_no`. Lưu câu hỏi, câu trả lời, điểm từng câu, căn cứ chấm, `mistake_taxonomy_json` (phân loại lỗi sai), `corrective_action` và `next_attempt_allowed_at` (thời gian chờ trước khi làm lại).

### 3.5. Shared Kernel (`shared_kernel` — 6 Bảng): Hàng đợi Sự kiện Giao dịch Outbox, Sổ cái Idempotent Consumer & Điều phối Workflow Bền vững (`workflow_runs`, `workflow_step_executions`), Cấu hình AI & Nhật ký Quản trị
35. `outbox_events`: Bảng triển khai mẫu **Transactional Outbox Pattern** (`id`, `aggregate_type`, `aggregate_id`, `event_type`, `payload` JSONB, `status` `IN ('PENDING', 'PUBLISHED', 'FAILED')`, `retry_count`, `correlation_id`, `created_at`, `published_at`).
36. `processed_events`: Bảng triển khai mẫu **Idempotent Consumer Pattern** (`event_id`, `handler_name`, `processed_at`, với khóa chính kép `PRIMARY KEY (event_id, handler_name)`).
37. `workflow_runs`: Quản lý trạng thái điều phối bền vững (Durable Workflow State) cho 5 luồng nghiệp vụ trọng tâm: `'PLAN_CREATION'`, `'SCHEDULE_GENERATION'`, `'OVERDUE_RECOVERY'`, `'WEEKLY_REVIEW'`, `'CONTINUOUS_LEARNING'`. Hỗ trợ tạm dừng chờ người dùng xác nhận (`status IN ('RUNNING', 'PAUSED_WAITING_USER', 'COMPLETED', 'FAILED', 'CANCELLED')`) và lưu ảnh chụp ngữ cảnh tại `context_snapshot JSONB`.
38. `workflow_step_executions`: Lưu vết checkpoint chi tiết của từng bước thực thi bên trong một `workflow_run` (`workflow_run_id`, `step_name`, `step_order`, `status IN ('PENDING', 'RUNNING', 'WAITING_USER', 'COMPLETED', 'FAILED', 'SKIPPED')`, `input_summary JSONB`, `output_payload JSONB`, `ai_usage_log_id`, `retry_count`, `started_at`, `completed_at`).
39. `ai_provider_configs`: Cấu hình nhà cung cấp AI do quản trị viên đặt (`provider`, `base_url`, mô hình, đơn giá). API key mã hóa Fernet; `uq_ai_provider_config_active` bảo đảm chỉ một cấu hình có hiệu lực; `version` phục vụ optimistic locking.
40. `audit_logs`: Nhật ký thao tác quản trị và thao tác nhạy cảm (`action`, `resource_type`, `resource_id`, `reason`). Không có khóa ngoại tới `users` để nhật ký còn lại sau khi xóa tài khoản.

---

### 3.6. Ma trận Ánh xạ 11 Khái niệm Logic của FocusFlow Learning Intelligence Harness sang 40 Bảng Vật lý

> [!IMPORTANT]
> **Nguyên tắc Ranh giới Ngữ nghĩa Cốt lõi:** Hệ thống tách biệt tuyệt đối giữa **`AI Execution Run`** (nhật ký điều phối workflow và tiêu thụ tài nguyên LLM tại `workflow_runs`, `workflow_step_executions`, `ai_usage_logs`) và **`Learning Event`** (bằng chứng hành vi học tập thực tế của người học tại `study_sessions`, `study_notes`, `milestone_proofs`, `schedule_change_logs`). Sự tách biệt này đảm bảo các thuật toán phân tích hành vi người học không bao giờ bị làm nhiễu bởi các lần retry kỹ thuật hoặc các lượt chạy mô phỏng What-If của AI.

| STT | Khái niệm Logic (Learning Intelligence Harness) | Bảng Vật lý Ánh xạ (`schema.sql`) | Bounded Context | Vai trò Kỹ thuật & Chuẩn hóa 3NF/BCNF |
| :---: | :--- | :--- | :---: | :--- |
| **1** | **AI Execution Run** | `workflow_runs`, `ai_usage_logs`, `ai_quota_reservations` | `shared_kernel`, `account` | Quản lý vòng đời phiên chạy Workflow đa bước, giữ chỗ hạn ngạch 2 pha và kiểm toán chi phí/độ trễ của từng lệnh gọi LLM. **Tách biệt hoàn toàn khỏi `Learning Event`.** |
| **2** | **Workflow Step Execution** | `workflow_step_executions` | `shared_kernel` | Lưu vết từng bước (step-by-step checkpoint) trong `workflow_runs` (`step_order`, `input_summary`, `output_payload`, `ai_usage_log_id`). |
| **3** | **Knowledge Source** | `knowledge_sources`, `learning_concepts`, `concept_prerequisites` | `planning` | Lưu trữ nguồn tài liệu học tập đầu vào (`PDF`, `DOCX`, `TXT`, `URL` kèm `content_hash` SHA-256 và `provenance_metadata`) cùng đồ thị khái niệm học thuật chuẩn hóa. |
| **4** | **Knowledge Chunk** | `knowledge_chunks` | `planning` | Lưu phân đoạn văn bản bóc tách từ `knowledge_sources`, tích hợp tìm kiếm lai Hybrid RAG (`search_vector TSVECTOR` GIN + `embedding vector(768)` HNSW) và thông tin trích dẫn (`section_title`, `page_number`). |
| **5** | **Learning Event** | `study_sessions`, `session_tasks`, `study_notes`, `milestone_proofs`, `schedule_change_logs` | `execution`, `evaluation` | Ghi nhận sự kiện học tập thực tế của người học: phiên Pomodoro + Daily Check-in (`study_sessions`), đúc kết Takeaway (`study_notes`), kiểm chứng Prove Mode + phân loại lỗi sai (`milestone_proofs.mistake_taxonomy_json`), và biến động lịch (`schedule_change_logs`). |
| **6** | **Learner Profile** | `users`, `learner_profiles`, `learner_concept_masteries` | `account` | Hồ sơ năng lực tổng hợp 1:1 (`learner_profiles`) và bảng theo dõi mức độ thành thạo từng khái niệm 1:N (`learner_concept_masteries`). |
| **7** | **Learner Feature Snapshot** | `learner_memory_items` | `account` | Lưu trữ trí nhớ người học cấu trúc hóa theo **4 Categories × 3 Epistemic Levels** kèm `confidence`, `sample_size` và trạng thái xác nhận `status`. |
| **8** | **Availability Snapshot** | `availabilities`, `availability_slots` | `account` | Cấu hình quỹ thời gian rảnh Mode A (`daily_quotas`) và khung giờ rảnh kèm mức năng lượng Mode B chuẩn 3NF (`availability_slots`). |
| **9** | **Schedule Revision** | `official_schedules`, `schedule_proposals`, `pause_records` | `planning`, `evaluation` | Quản lý lịch chính thức đóng băng kèm chính sách chống đứt gãy (`buffer_minutes_per_week`, `recovery_window_days`, `daily_workload_cap_minutes`, `stability_weight`), bản nháp What-If (`schedule_proposals`) và lịch sử tạm dừng (`pause_records`). |
| **10** | **Calendar Event Mapping** | `schedule_blocks`, `calendar_connections`, `webcal_tokens` | `planning`, `account` | Bảng `schedule_blocks` phân bổ các khối lịch thực thi (`STUDY`, `BUFFER`, `REVISION`, `RECOVERY`) và ánh xạ `external_calendar_event_id` sang Google Calendar (`calendar_connections`). |
| **11** | **Weekly Review** | `ai_reviews` | `evaluation` | Báo cáo đánh giá định kỳ kết hợp chỉ số định lượng (`quantitative_summary`), phản tư chủ quan của người học (`user_reflection_payload`) và khuyến nghị thích ứng từ AI. |

---

## 4. Phân tích Chuẩn hóa Dữ liệu (Database Normalization Analysis - 3NF / BCNF)

### 4.1. Chứng minh Dạng Chuẩn 1 (1NF), 2 (2NF), 3 (3NF) & Boyce-Codd (BCNF) Kết hợp Controlled JSONB Value Objects trên 40 Bảng

1. **Dạng chuẩn 1 (1NF - First Normal Form) & Controlled JSONB Value Objects:**
   * *Định nghĩa:* Mọi thuộc tính quan hệ trong bảng đều có tính nguyên tử (Atomic Values); các cấu trúc tập hợp cần truy vấn/ràng buộc khóa ngoại quan hệ được tách thành bảng con độc lập, trong khi các cấu trúc giá trị bất biến nội tại (Self-contained Value Objects / Audit Payloads) sử dụng kiểu `JSONB` kèm ràng buộc `CHECK` kiểm định kiểu và miền giá trị ở cấp CSDL.
   * *Hiện thực:* Mọi thực thể và tập hợp quan hệ trong cả 40 bảng đều được phân rã chuẩn hóa: khung giờ rảnh Mode B tách thành `availability_slots`, phân đoạn tài liệu RAG tách thành `knowledge_chunks`, khối lịch học chia nhỏ từ một nhiệm vụ tách thành `schedule_blocks`, nhận định trí nhớ người học và mức độ thành thạo khái niệm tách thành `learner_memory_items` và `learner_concept_masteries`, thông báo người học tách thành `notifications`, bước thực thi workflow tách thành `workflow_step_executions`. Đối với các **Controlled JSONB Value Objects** (`availabilities.daily_quotas`, `tasks.learning_resources_json`, `milestone_proofs.mistake_taxonomy_json`), `CHECK` tại PostgreSQL kiểm kiểu JSON (`chk_tasks_resources_json`, `chk_milestone_proofs_mistake_taxonomy_json_array`), còn miền giá trị bên trong, gồm cả `daily_quotas`, do tầng domain và Pydantic kiểm trước khi ghi.
2. **Dạng chuẩn 2 (2NF - Second Normal Form):**
   * *Định nghĩa:* Bảng đạt 1NF và mọi thuộc tính không khóa đều phụ thuộc hàm toàn phần (Full Functional Dependency) vào toàn bộ khóa chính, không có phụ thuộc một phần vào một bộ phận của khóa chính.
   * *Hiện thực:* 38/40 bảng sử dụng Khóa chính đơn thuộc tính Surrogate Key (`id UUID`, `concept_id VARCHAR(120)` hoặc `version`), triệt tiêu hoàn toàn phụ thuộc hàm bộ phận. Hai bảng có khóa chính kép là `processed_events (event_id, handler_name)` và `concept_prerequisites (source_concept_id, prerequisite_concept_id)` — trong đó mọi thuộc tính không khóa đều phụ thuộc toàn phần vào cả cặp khóa chính. Do đó cả 40/40 bảng đạt chuẩn 2NF.
3. **Dạng chuẩn 3 (3NF - Third Normal Form):**
   * *Định nghĩa:* Bảng đạt 2NF và không có thuộc tính không khóa nào phụ thuộc bắc cầu (Transitive Dependency) vào khóa chính ($X \to Y \to Z$).
   * *Hiện thực:*
     * Trong bảng `tasks`, thông tin của mốc kiến thức (`sequence_order`, `title`) không lưu trùng mà chỉ liên kết qua `milestone_id`; nỗ lực ước tính tổng (`estimated_minutes`) thuộc về `tasks`, trong khi từng khung giờ phân bổ lịch cụ thể (`scheduled_duration_minutes`, `external_calendar_event_id`) được tách sang `schedule_blocks`.
     * Trong bảng `knowledge_chunks`, thông tin cấp tài liệu (`title`, `source_type`, `source_uri`, `content_hash`) thuộc về `knowledge_sources`, không lặp lại ở từng chunk.
     * Trong bảng `workflow_step_executions`, thông tin chi phí token/độ trễ LLM không lưu trùng lặp mà tham chiếu qua `ai_usage_log_id -> ai_usage_logs(id)`.
4. **Dạng chuẩn Boyce-Codd (BCNF):**
   * *Định nghĩa:* Một lược đồ quan hệ đạt BCNF nếu với mọi phụ thuộc hàm không tầm thường $X \to Y$, $X$ bắt buộc phải là một Siêu khóa (Superkey / Candidate Key).
   * *Hiện thực:* Trong toàn bộ 40 bảng vật lý, mọi vế trái của các phụ thuộc hàm nghiệp vụ xác định đều là Khóa chính hoặc Khóa ứng viên được bảo vệ bằng ràng buộc `UNIQUE` (`email` trong `users`, `transaction_ref` trong `payment_transactions`, `user_id` trong `learner_profiles`/`availabilities`/`ai_quotas`, `(user_id, memory_key)` trong `learner_memory_items`, `(user_id, concept_key)` trong `learner_concept_masteries`, `(user_id, event_id, notification_type) WHERE event_id IS NOT NULL` trong `notifications`, `(source_id, chunk_index)` trong `knowledge_chunks`, `(roadmap_id, sequence_order)` trong `milestones`, `(session_id, task_id)` trong `session_tasks`). Do đó, hệ thống đạt chuẩn BCNF toàn diện.

### 4.2. Cơ chế Ánh xạ Repository giữa Bảng 3NF `availability_slots` và Domain Value Objects (`WeeklySchedule`, `TimeSlot`)
Để hòa giải trọn vẹn giữa **Mô hình Miền Phong phú (Rich Domain Model)** và **Lược đồ Quan hệ Chuẩn hóa 3NF** trong PostgreSQL 16:
* **Tại tầng Domain (`account/domain/`):** Thực thể `AvailabilityProfile` sở hữu đối tượng giá trị bất biến `WeeklySchedule` (`dailyQuotas`, `allowedWindows`, `fixedSlots`, `minSessionMinutes`), bên trong chứa danh sách các đối tượng giá trị `TimeSlot` (`dayOfWeek`, `startTime`, `endTime`, `endDayOffset`, `energyLevel`).
* **Tại tầng Cơ sở Dữ liệu (`availabilities` + `availability_slots`):** Lớp hạ tầng `SqlAvailabilityRepository` thực hiện ánh xạ 2 chiều (Data Mapper Pattern) giữa Value Object và các dòng chuẩn hóa 3NF trong `availability_slots`.

### 4.3. Tính Hợp thức của Frozen Baseline (`official_schedules`) và Audit Snapshots trong Lý thuyết Chuẩn hóa
* Trong bảng `official_schedules`, hai trường `total_sessions` và `total_planned_minutes` là **Frozen Baseline Snapshot (Chỉ số kế hoạch cơ sở đóng băng tại thời điểm người học duyệt lịch)** phục vụ tính toán chỉ số KPI 3 (*Plan Adherence Rate*), cùng 4 cột cấu hình chính sách chống đứt gãy (`buffer_minutes_per_week`, `recovery_window_days`, `daily_workload_cap_minutes`, `stability_weight`).
* Tương tự, trường `quantitative_summary` và `user_reflection_payload` trong `ai_reviews`, `context_snapshot` trong `workflow_runs`, và `diff_payload` trong `schedule_change_logs` là các **Historical Audit Snapshots** bất biến tại thời điểm phát sinh sự kiện lịch sử.

### 4.4. Luận cứ Chuẩn hóa 3NF/BCNF cho 7 Bảng Mới của Learning Intelligence Harness & Sự Tách biệt Khối Lịch Học
1. **Tách `schedule_blocks` khỏi `tasks` (Chuẩn hóa 1NF/3NF & Đồng bộ Lịch Ngoại vi):**
   * *Bản chất kỹ thuật:* Cột `tasks.estimated_minutes` biểu diễn tổng nỗ lực ước tính (`estimated_effort`) do AI phân tích từ độ phức tạp của khái niệm. Khi xếp lịch vào các khung giờ rảnh thực tế của người học, Bộ lập lịch tất định có thể chia một Task 120 phút thành hai buổi học 60 phút ở hai ngày khác nhau (`sequence_in_task = 1, 2`), hoặc chèn thêm các khối dự phòng (`BUFFER`), ôn tập (`REVISION`) và phục hồi (`RECOVERY`). Ngoài ra, mỗi khối lịch học trên lịch chính thức tương ứng với đúng một sự kiện trên Google Calendar (`external_calendar_event_id`).
   * *Luận cứ 3NF/BCNF:* Việc tách bảng `schedule_blocks` giúp chuẩn hóa hoàn toàn quan hệ `1 Task : N Schedule Blocks`, hỗ trợ các khối `BUFFER` không gắn với task cụ thể (`task_id IS NULL`), và lưu trữ `external_calendar_event_id` đúng tại đơn vị sự kiện lịch mà không làm phình hay lặp dữ liệu trong bảng `tasks`.
2. **Tách `knowledge_sources` và `knowledge_chunks` (Chuẩn hóa 3NF cho Knowledge Engine & Hybrid RAG):**
   * Cấp độ tài liệu (`knowledge_sources`) quản lý vòng đời bóc tách (`ingestion_status`), kiểm tra trùng lặp nội dung qua `content_hash` SHA-256 và kiểm duyệt an toàn SSRF.
   * Cấp độ phân đoạn (`knowledge_chunks`) quản lý từng đoạn văn bản nhỏ kèm số trang/tiêu đề mục, vector ngữ nghĩa `embedding vector(768)` và vector từ khóa `search_vector TSVECTOR`, đạt chuẩn 3NF với khóa ứng viên `UNIQUE (source_id, chunk_index)`.
3. **Tách `learner_memory_items` và `learner_concept_masteries` (Chuẩn hóa 3NF/BCNF cho Learner Intelligence):**
   * Thay vì nhồi nhét toàn bộ nhận định về người học và điểm thành thạo hàng chục khái niệm vào một cột JSONB trong `learner_profiles`, việc tách thành `learner_memory_items` (`UNIQUE (user_id, memory_key)`) và `learner_concept_masteries` (`UNIQUE (user_id, concept_key)`) cho phép truy vấn, xác nhận (`CONFIRMED`/`REJECTED`) và lập lịch ôn tập (`next_review_at`) bằng chỉ mục B-Tree trong $O(\log N)$.
4. **Tách `workflow_runs` và `workflow_step_executions` (Chuẩn hóa 3NF cho Durable Workflow Orchestration):**
   * Cho phép hệ thống tạm dừng workflow tại các cổng Human-in-the-Loop (`PAUSED_WAITING_USER`) và tiếp tục thực thi chính xác từ bước dừng mà không mất ngữ cảnh hay trộn lẫn với dữ liệu sự kiện học tập của người học.

---

## 5. Thiết kế Chỉ mục Hiệu năng & Ràng buộc Toàn vẹn (Indexing & Constraints Strategy)

### 5.1. Chiến lược B-Tree, Partial Unique, GIN `tsvector` & HNSW `pgvector` Indexes (79 Chỉ mục)
Hệ thống có **79 chỉ mục** khai báo bằng `CREATE [UNIQUE] INDEX` trong `schema.sql` (77 B-Tree, 1 GIN, 1 HNSW), chưa tính chỉ mục PostgreSQL tự tạo cho khóa chính và 17 ràng buộc `UNIQUE`, nhằm thỏa mãn yêu cầu hiệu năng **ASR-03** (phản hồi API CRUD $\le 250\text{ms}$ P95 và truy xuất Hybrid RAG $< 50\text{ms}$):

1. **Bảo vệ Bất biến Đồng thời bằng Unique Index (10 partial và 1 theo biểu thức):**
   * `uq_users_lower_email`: Email duy nhất không phân biệt hoa thường.
   * `uq_study_sessions_user_active`: Bảo đảm mỗi người dùng tại một thời điểm chỉ có tối đa 1 phiên học `IN_PROGRESS`.
   * `uq_schedule_proposals_roadmap_draft` & `uq_schedule_proposals_revision_draft`: Mỗi lộ trình chỉ có 1 bản nháp lịch `DRAFT`; bản nháp chèn buổi ôn được tính riêng theo `source_ref`.
   * `uq_ai_reviews_weekly`, `uq_ai_reviews_milestone` & `uq_ai_reviews_monthly`: Bảo vệ tính Idempotency khi Taskiq Worker retry tác vụ sinh đánh giá AI.
   * `uq_ai_usage_logs_idempotency_key`: Không ghi trùng nhật ký cho cùng một lần gọi LLM.
   * `uq_payment_transactions_provider_order`: Mỗi mã đơn của cổng thanh toán chỉ ứng với một giao dịch.
   * `uq_ai_provider_config_active`: Chỉ một cấu hình nhà cung cấp AI có hiệu lực.
   * `uq_notifications_user_event_type`: Chống tạo trùng thông báo cho cùng `(user_id, event_id, notification_type)` khi `event_id IS NOT NULL` (migration `0015`).
2. **Chỉ mục Truy xuất Ngữ nghĩa Lai — Hybrid RAG Indexes (GIN + HNSW):**
   * `idx_knowledge_chunks_search_vector`: `CREATE INDEX ... ON knowledge_chunks USING GIN (search_vector);` — Tăng tốc tìm kiếm toàn văn bản theo từ khóa chuyên ngành (BM25 / Full-Text Search).
   * `idx_knowledge_chunks_embedding_hnsw`: `CREATE INDEX ... ON knowledge_chunks USING hnsw (embedding vector_cosine_ops);` — Chỉ mục đồ thị HNSW trên vector 768 chiều cho phép tìm kiếm các phân đoạn tài liệu tương đồng ngữ nghĩa nhanh gấp hàng chục lần so với quét tuần tự.
3. **Tối ưu hóa Truy vấn Lịch Học, Trí nhớ Người học, Ôn tập Khái niệm & Durable Workflows (B-Tree):**
   * `idx_learner_memory_context`: Truy vấn nhanh các nhận định trí nhớ theo danh mục và trạng thái xác nhận của người học.
   * `idx_learner_mastery_due_review`: Quét nhanh các khái niệm đến hạn cần ôn tập (`next_review_at`) của người học.
   * `idx_schedule_blocks_roadmap_date` & `idx_schedule_blocks_external_event`: Phục vụ hiển thị lịch học theo ngày và đối soát sự kiện đồng bộ 2 chiều với Google Calendar.
   * `idx_workflow_runs_user_status` & `idx_workflow_step_executions_run_order`: Phục vụ khôi phục trạng thái workflow đang tạm dừng chờ người học (`PAUSED_WAITING_USER`).
4. **Tối ưu hóa Hiệu năng Khóa ngoại & Thao tác Cascade/Join (B-Tree):**
   * `idx_ai_quota_reservations_quota_id`: Tối ưu hóa CASCADE DELETE và kiểm tra hạn ngạch giữ chỗ theo `quota_id`.
   * `idx_sched_change_logs_schedule_id` & `idx_sched_change_logs_task_id`: Tối ưu hóa tra cứu và cascade SET NULL theo phiên bản lịch chính thức (`WHERE schedule_id IS NOT NULL`) và bài học (`WHERE task_id IS NOT NULL`).
   * `idx_milestone_proofs_owner` & `idx_milestone_proofs_milestone_graded`: Tra cứu các lần kiểm tra cột mốc theo người học và theo thời điểm chấm.
   * `idx_workflow_runs_goal_id` & `idx_workflow_step_executions_ai_log_id`: Tra cứu workflow theo mục tiêu và theo bản ghi nhật ký gọi LLM.

### 5.2. Ràng buộc Toàn vẹn Tham chiếu Lai (Hybrid Cascading & Deletion Protection)
* **Xóa Tự động (`ON DELETE CASCADE`):** Áp dụng cho các nhánh sở hữu phụ thuộc (Composition). Khi xóa một `Roadmap`, toàn bộ `milestones`, `tasks`, `official_schedules`, `schedule_blocks`, `pause_records`, `schedule_change_logs` liên thuộc sẽ bị xóa theo.
* **Bảo vệ Lịch sử Học tập & Giao dịch Tài chính (`ON DELETE RESTRICT`):**
  * Trên `session_tasks.task_id` (Intra-Context FK `execution -> execution`): Chặn xóa cứng (`HARD DELETE`) nhiệm vụ đã từng tham gia phiên học Pomodoro.
  * Trên `payment_transactions.user_id` (Intra-Context FK `account -> account`): Bảo vệ tuyệt đối sổ cái chứng từ giao dịch thanh toán nâng cấp gói cước.
* **Ngắt liên kết An toàn (`ON DELETE SET NULL`):** Áp dụng trên `tasks.official_schedule_id`, `tasks.parent_task_id`, `tasks.concept_id`, `study_notes.task_id`, `schedule_change_logs.schedule_id`, `schedule_change_logs.task_id` và `workflow_step_executions.ai_usage_log_id`.

---

## 6. Quản trị Giao dịch, Khóa Đồng thời & Transactional Outbox

### 6.1. Giao dịch Giữ chỗ Hạn ngạch AI 2 Pha (2-Phase ACID Quota Reservation - ASR-02)
```sql
-- PHA 1: RESERVE QUOTA (Trước khi mở luồng gọi External LLM Provider, TTL động 120–360 giây)
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT id, monthly_limit, used_calls, reserved_calls
FROM ai_quotas
WHERE user_id = :user_id
FOR UPDATE;

-- Kiểm tra used_calls + reserved_calls < monthly_limit tại Domain Entity AIQuota
UPDATE ai_quotas
SET reserved_calls = reserved_calls + 1
WHERE id = :quota_id;

INSERT INTO ai_quota_reservations (id, quota_id, user_id, operation_type, status, tokens_reserved, expires_at)
VALUES (:reservation_id, :quota_id, :user_id, :operation_type, 'RESERVED', :estimated_tokens, NOW() + make_interval(secs => :ttl_seconds));

COMMIT;

-- PHA 2A: COMMIT QUOTA (Khi LLM trả về kết quả hợp lệ qua 3-Tier Validation Gate)
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

UPDATE ai_quota_reservations
SET status = 'COMMITTED', resolved_at = NOW()
WHERE id = :reservation_id AND status = 'RESERVED';

UPDATE ai_quotas
SET used_calls = used_calls + 1,
    reserved_calls = GREATEST(0, reserved_calls - 1),
    tokens_consumed = tokens_consumed + :actual_tokens
WHERE id = :quota_id;

INSERT INTO ai_usage_logs (id, user_id, idempotency_key, audit_metadata, action_type, model_name, prompt_tokens, completion_tokens, total_tokens, latency_ms, status)
VALUES (:log_id, :user_id, :idempotency_key, jsonb_build_object('reservation_id', :reservation_id), :action_type, :resolved_model, :prompt_tokens, :completion_tokens, :actual_tokens, :latency_ms, 'SUCCESS');

COMMIT;
```

### 6.2. Giao dịch Phê duyệt Lịch Xem trước, Ghi `schedule_blocks` & Phát Sự kiện Outbox (`OfficialScheduleAppliedEvent`)
```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

-- 1. Khóa bi quan bản ghi đề xuất lịch kiểm tra trạng thái DRAFT
SELECT id, roadmap_id, proposal_data
FROM schedule_proposals
WHERE id = :proposal_id AND status = 'DRAFT'
FOR UPDATE;

-- 2. Đóng băng hoặc cập nhật bảng official_schedules (Frozen Baseline + Resilience Policy)
INSERT INTO official_schedules (
    id, roadmap_id, total_sessions, total_planned_minutes,
    buffer_minutes_per_week, recovery_window_days, daily_workload_cap_minutes, stability_weight, activated_at
)
VALUES (
    :schedule_id, :roadmap_id, :total_sessions, :total_planned_minutes,
    :buffer_minutes, :recovery_days, :daily_cap, :stability_weight, NOW()
)
ON CONFLICT (roadmap_id) DO UPDATE SET
    version_number = official_schedules.version_number + 1,
    total_sessions = EXCLUDED.total_sessions,
    total_planned_minutes = EXCLUDED.total_planned_minutes,
    buffer_minutes_per_week = EXCLUDED.buffer_minutes_per_week,
    recovery_window_days = EXCLUDED.recovery_window_days,
    daily_workload_cap_minutes = EXCLUDED.daily_workload_cap_minutes,
    stability_weight = EXCLUDED.stability_weight,
    activated_at = NOW();

-- 3. Ghi các khối lịch thực thi vào bảng schedule_blocks (STUDY, BUFFER, REVISION, RECOVERY)
INSERT INTO schedule_blocks (
    id, roadmap_id, official_schedule_id, task_id, sequence_in_task,
    block_type, block_date, start_time, end_time, scheduled_duration_minutes, placement_rationale
)
VALUES (
    :block_id, :roadmap_id, :schedule_id, :task_id, :seq_in_task,
    :block_type, :block_date, :start_time, :end_time, :duration_mins, :rationale
);

-- 4. Cập nhật ngày giờ bắt đầu và kết thúc trên bảng tasks
UPDATE tasks
SET scheduled_date = :scheduled_date,
    scheduled_start = :scheduled_start,
    scheduled_end = :scheduled_end,
    official_schedule_id = :schedule_id,
    status = 'TODO'
WHERE id = :task_id AND roadmap_id = :roadmap_id;

-- 5. Chốt trạng thái đề xuất sang APPLIED và kích hoạt Roadmap sang ACTIVE
UPDATE schedule_proposals SET status = 'APPLIED', applied_at = NOW() WHERE id = :proposal_id;
UPDATE roadmaps SET status = 'ACTIVE' WHERE id = :roadmap_id;

-- 6. Ghi sự kiện liên Context vào Transactional Outbox trong cùng giao dịch ACID
INSERT INTO outbox_events (id, aggregate_type, aggregate_id, event_type, payload, status, correlation_id)
VALUES (:event_id, 'Roadmap', :roadmap_id, 'OfficialScheduleAppliedEvent', :event_payload, 'PENDING', :correlation_id);

COMMIT;
```

### 6.3. Giao dịch Tịnh tiến Tất định Domino Shift & Ghi Nhật ký `schedule_change_logs` (`BUSR-07`)
```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

-- 1. Ghi nhận đợt tạm dừng vào pause_records
INSERT INTO pause_records (id, roadmap_id, pause_start_date, pause_end_date, shifted_days, reason, status)
VALUES (:pause_id, :roadmap_id, :start_date, :end_date, :shifted_days, :reason, 'COMPLETED');

-- 2. Tịnh tiến các nhiệm vụ và khối lịch chưa hoàn thành theo kết quả của DominoShiftEngine
UPDATE tasks
SET scheduled_date = :new_scheduled_date,
    scheduled_start = :new_scheduled_start,
    scheduled_end = :new_scheduled_end
WHERE id = :task_id AND roadmap_id = :roadmap_id;

UPDATE schedule_blocks
SET block_date = :new_block_date,
    start_time = :new_start_time,
    end_time = :new_end_time,
    status = 'RESCHEDULED'
WHERE official_schedule_id = :schedule_id AND status = 'PLANNED';

-- 3. Cập nhật ngày đích dự kiến của lộ trình
UPDATE roadmaps
SET target_date = target_date + :shifted_days,
    status = 'ACTIVE'
WHERE id = :roadmap_id;

-- 4. Ghi nhật ký kiểm toán biến động lịch vào schedule_change_logs
INSERT INTO schedule_change_logs (id, roadmap_id, schedule_id, trigger_type, reason, affected_tasks_count, total_shifted_minutes, diff_payload)
VALUES (:log_id, :roadmap_id, :schedule_id, 'DOMINO_SHIFT', :reason, :affected_count, :shifted_minutes, :diff_payload);

COMMIT;
```

### 6.4. Giao dịch Giám sát Heartbeat & Chốt Phiên Gián đoạn qua Taskiq Scheduler (`BUSR-09`, `OS-01`, `OS-07`)
Được vận hành định kỳ mỗi 60 giây bởi **Taskiq Scheduler (`replicas: 1`)** đẩy qua **Taskiq Worker (Redis Streams)**:
```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

-- Quét các phiên học mất tín hiệu Heartbeat quá 5 phút mà không khóa chéo worker khác
SELECT id, user_id, roadmap_id, started_at, last_heartbeat_at, planned_minutes
FROM study_sessions
WHERE status = 'IN_PROGRESS'
  AND last_heartbeat_at < NOW() - INTERVAL '5 minutes'
FOR UPDATE SKIP LOCKED;

-- Phiên chưa có Key Takeaway nên đóng ở CANCELLED; pending_takeaway = TRUE khi đạt OS-01
-- (interrupted_session_qualifies) để người học bổ sung sau
UPDATE study_sessions
SET status = 'CANCELLED',
    pending_takeaway = :qualifies_os01,
    ended_at = last_heartbeat_at,
    actual_minutes = GREATEST(0, EXTRACT(EPOCH FROM (last_heartbeat_at - started_at)) / 60)
WHERE id = :session_id;

-- Phát sự kiện StudySessionAbandonedEvent vào Transactional Outbox
INSERT INTO outbox_events (id, aggregate_type, aggregate_id, event_type, payload, status)
VALUES (:event_id, 'StudySession', :session_id, 'StudySessionAbandonedEvent', :payload, 'PENDING');

COMMIT;
```

---

## 7. Tập lệnh SQL DDL Khởi tạo Cơ sở Dữ liệu Hoàn chỉnh (PostgreSQL 16 DDL Script)

Tập lệnh SQL DDL hoàn chỉnh (40 bảng ứng dụng 3NF/BCNF + `alembic_version` = 41 bảng + `pgvector`, phân nhóm theo 4 Bounded Contexts + Shared Kernel với tỷ lệ `15 / 10 / 5 / 4 / 6`, đầy đủ ràng buộc, 27 trigger `fn_set_updated_at()` và 79 chỉ mục `CREATE INDEX` tường minh — đồng bộ 0-drift từ Alembic head `0028_drop_notification_prefs`) được quản lý tập trung tại tệp:  
👉 **[`docs/database/schema.sql`](schema.sql)**

---

## 8. Ma trận Truy vết từ Yêu cầu SRS v1.3 & Learning Intelligence Harness sang 40 Bảng Cơ sở Dữ liệu

| STT | Bounded Context | Tên Bảng Vật lý (`schema.sql`) | Thực thể / Value Object Miền (`class-diagrams.md`) | Mã Yêu cầu SRS / Harness Chi phối |
| :--- | :--- | :--- | :--- | :--- |
| **1** | `account` | `users` | `User` | `FR-AUTH-001`, `FR-ADM-002`, `BUSR-01`, `BUSR-11`, `OS-02` |
| **2** | `account` | `learner_profiles` | `LearnerProfile` | `FR-PROFILE-001` (Zimmerman SRL Memory) |
| **3** | `account` | `webcal_tokens` | `WebCalToken` | `FR-CALENDAR-002`, `FR-CALENDAR-003`, `BUSR-08`, `OS-05` |
| **4** | `account` | `calendar_connections` | `CalendarConnection` | `FR-CALENDAR-002`, `FR-CALENDAR-003`, `UC-17`, `ASR-06` |
| **5** | `account` | `availabilities` | `AvailabilityProfile` + `WeeklySchedule` | `FR-AVAIL-001`, `BUSR-03`, `OS-06` |
| **6** | `account` | `availability_slots` | `WeeklySchedule` + `TimeSlot` (3NF Mapper) | `FR-AVAIL-002`, `BUSR-03`, `BUSR-04` |
| **7** | `account` | `ai_quotas` | `AIQuota` | `FR-QUOTA-001`, `BUSR-10`, `OS-02`, `ASR-02` |
| **8** | `account` | `ai_quota_reservations` | `AIQuotaReservation` | `FR-QUOTA-001`, `BUSR-10`, `ASR-02` (2-Phase ACID Quota, TTL 120–360 giây) |
| **9** | `account` | `ai_usage_logs` | `AIUsageLog` | `FR-QUOTA-001`, `FR-ADM-003`, `NFR-SEC-003` |
| **10** | `account` | `payment_transactions` | `PaymentTransaction` | `FR-QUOTA-002`, `UC-04`, `UC-05`, `UC-27`, `ASR-06` |
| **11** | `account` | `learner_memory_items` | `LearnerMemoryItem` | `FR-PROFILE-001`, Structured Learner Memory (4 Categories × 3 Epistemic Levels) |
| **12** | `account` | `learner_concept_masteries` | `LearnerConceptMastery` | `FR-PROFILE-001`, `FR-EVAL-004`, Skill Mastery & Intelligent Revision |
| **13** | `account` | `notifications` | `Notification` | Notification Center (`FE-MOCK-08`, migration `0015_add_notifications_table`, idempotent via `event_id`) |
| **14** | `account` | `billing_plan_versions` | `BillingCatalogDTO` | `UC-04`, `UC-27` |
| **15** | `account` | `user_consents` | `UserConsentRecord` | `NFR-SEC-004` |
| **16** | `planning` | `goals` | `Goal` | `FR-GOAL-001`, `FR-GOAL-002`, `NFR-SEC-003` |
| **17** | `planning` | `roadmaps` | `Roadmap` | `FR-PLAN-001`, `BUSR-01`, `BUSR-05`, `OS-04` |
| **18** | `planning` | `milestones` | `Milestone` | `FR-PLAN-002`, `BUSR-02` (Human-in-the-Loop Gate Cấp 1) |
| **19** | `planning` | `official_schedules` | `OfficialSchedule` | `FR-PLAN-003`, `BUSR-02`, `BUSR-08`, `OS-03` + Resilience Policy |
| **20** | `planning` | `schedule_proposals` | `ScheduleProposal` | `FR-PLAN-002`, `FR-PLAN-005`, `BUSR-02`, `ASR-04` + What-If Simulation |
| **21** | `planning` | `learning_concepts` | `LearningConcept` | `BUSR-01`, `FR-PLAN-001`, `FR-PLAN-004`, `UC-08`, `UC-20` |
| **22** | `planning` | `concept_prerequisites` | `ConceptPrerequisite` | `BUSR-01`, `FR-PLAN-001`, `FR-PLAN-004`, `UC-08` |
| **23** | `planning` | `knowledge_sources` | `KnowledgeSource` | `FR-PLAN-001`, `FR-PLAN-004`, Knowledge Engine Ingestion & SSRF Guard |
| **24** | `planning` | `knowledge_chunks` | `KnowledgeChunk` | `FR-PLAN-004`, Hybrid RAG (`tsvector` GIN + `pgvector` HNSW `vector(768)`) |
| **25** | `planning` | `schedule_blocks` | `ScheduleBlock` | `FR-PLAN-003`, `FR-CALENDAR-002`, Decoupled Schedule Blocks & External Calendar Sync |
| **26** | `execution` | `tasks` | `Task` | `FR-TASK-001`, `FR-ADAPT-003`, `BUSR-06`, `BUSR-07` + `learning_resources_json` |
| **27** | `execution` | `task_dependencies` | `TaskDependency` | `FR-TASK-003`, `ASR-04` (`DagCycleValidator`) |
| **28** | `execution` | `study_sessions` | `StudySession` | `FR-SESSION-001..003`, `BUSR-09`, `OS-01`, `OS-07` + Daily Learning Check-in |
| **29** | `execution` | `session_tasks` | `SessionTask` (Association Class) | `FR-SESSION-002`, `BUSR-09`, `OS-01` (`ON DELETE RESTRICT`) |
| **30** | `execution` | `study_notes` | `StudyNote` | `FR-SESSION-002`, `NFR-SEC-003` |
| **31** | `evaluation` | `pause_records` | `PauseRecord` | `FR-PAUSE-001`, `FR-PAUSE-002`, `BUSR-07`, `EVAL-03`, `UC-22` |
| **32** | `evaluation` | `ai_reviews` | `AIReview` + `QuantitativeMetrics` | `FR-REPORT-001`, `FR-REPORT-002`, `BUSR-12`, `UC-21` + Weekly Reflection |
| **33** | `evaluation` | `schedule_change_logs` | `ScheduleChangeLog` | `FR-ADAPT-001`, `BUSR-07`, `UC-13`, `UC-22`, `UC-23`, `UC-24` |
| **34** | `evaluation` | `milestone_proofs` | `MilestoneProof` | `BUSR-04`, `BUSR-11`, `FR-REPORT-003`, `UC-20` + Mistake Intelligence |
| **35** | `shared_kernel` | `outbox_events` | `OutboxEvent` | `ASR-01`, `ASR-02` (Transactional Outbox Pattern) |
| **36** | `shared_kernel` | `processed_events` | `ProcessedEvent` | `ASR-01`, `ASR-02` (Idempotent Taskiq Consumer) |
| **37** | `shared_kernel` | `workflow_runs` | `WorkflowRun` | `ASR-01`, `ASR-02`, Durable Workflow Orchestration State (5 Core Workflows) |
| **38** | `shared_kernel` | `workflow_step_executions` | `WorkflowStepExecution` | `ASR-01`, `ASR-02`, Step-by-Step Checkpoint & LLM Execution Trace |
| **39** | `shared_kernel` | `ai_provider_configs` | `AIProviderConfig` | `UC-28`, `ADR-005` |
| **40** | `shared_kernel` | `audit_logs` | `AuditLogORM` | `UC-26`, `UC-27`, `UC-28`, `NFR-SEC-004` |

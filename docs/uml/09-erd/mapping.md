# Bước 9 — Ánh xạ lớp → ERD và chuẩn hóa

> **Đầu vào**: domain model (bước 5), design class (bước 8), ORM `backend/src/*/infrastructure/orm` + migration head `0026_pdpl_compliance`.
> **Đầu ra**: `erd-00-overview` (40 bảng) và `erd-01` … `erd-05` theo context, ký hiệu chân chim (Crow's foot).
> **Nguồn sự thật cho ERD là ORM/Alembic**, không phải `docs/database/schema.sql`: file này đang thiếu `user_consents`, `audit_logs`, `users.deleted_at` (migration 0026). Cần sinh lại từ `alembic upgrade head` (AGENTS §4: không sửa tay).

## 9.1 Quy tắc ánh xạ đã áp dụng

| Domain / design | ERD | Ví dụ trong FocusFlow |
|---|---|---|
| Lớp thực thể | Bảng, PK `id uuid` | `Roadmap` → `roadmaps` |
| Định danh tự nhiên | PK tự nhiên | `learning_concepts.concept_id`, `billing_plan_versions.version` |
| 1–N | FK ở bảng phía N | `milestones.roadmap_id` |
| 1–1 | FK + UNIQUE | `learner_profiles.user_id`, `ai_quotas.user_id`, `official_schedules.roadmap_id` |
| N–N có thuộc tính (lớp liên kết) | Bảng trung gian | `session_tasks`, `task_dependencies`, `concept_prerequisites` (PK ghép) |
| Composition | FK NOT NULL + `ON DELETE CASCADE` | `availability_slots`, `knowledge_chunks`, `session_tasks.session_id` |
| Liên kết phải giữ lịch sử | `ON DELETE RESTRICT` / `SET NULL` | `payment_transactions.user_id` RESTRICT; `session_tasks.task_id` RESTRICT; `schedule_change_logs.task_id` SET NULL |
| Tự tham chiếu | FK tới chính bảng | `tasks.parent_task_id` (micro-step) |
| Enum trạng thái | Cột `varchar` + `CHECK (... IN (...))` | `chk_roadmaps_status`, `chk_tasks_status`… (khớp `StrEnum` trong domain) |
| Value object | Cột phẳng hoặc JSONB | `DailyCheckin` → `study_sessions.checkin_*`; `WeeklySchedule` → `availability_slots` |
| Kế thừa | Không dùng | Learner/Administrator là `users.role` (một bảng + cột loại) |

## 9.2 Chuẩn hóa

- **1NF**: không nhóm lặp dạng cột; khung giờ Mode B tách bảng `availability_slots` thay vì nhồi JSONB.
- **2NF**: các bảng PK ghép (`concept_prerequisites`, `processed_events`) không có thuộc tính phụ thuộc một phần khóa.
- **3NF**: không có phụ thuộc bắc cầu trong thuộc tính nghiệp vụ; tên/email người học chỉ ở `users`.

**Dư thừa có chủ đích** (đã cân nhắc, không phải lỗi):

| Chỗ | Lý do |
|---|---|
| `payment_transactions.plan_snapshot`, `amount_vnd` | Giá tại thời điểm mua là dữ liệu lịch sử; danh mục gói đổi phiên bản. |
| `schedule_blocks.roadmap_id` cạnh `official_schedule_id` | Truy vấn lịch đa lộ trình theo ngày không phải JOIN qua `official_schedules`. |
| `knowledge_chunks.goal_id` cạnh `source_id` | Lọc RAG theo mục tiêu nhanh (index), tránh JOIN khi tìm kiếm lai. |
| `milestones.required_concepts` JSONB | Khái niệm có thể chưa tồn tại trong `learning_concepts` (UNVERIFIED). |
| `ai_quotas.used_calls`, `reserved_calls` | Bộ đếm tổng hợp để khóa hàng `FOR UPDATE` thay vì đếm `ai_quota_reservations`. |
| JSONB (`proposal_data`, `quantitative_summary`, `questions`…) | Ảnh chụp đầu ra AI / số liệu tại thời điểm tạo, đọc nguyên khối. |

## 9.3 FK vật lý liên context

DB có FK chéo context (vd. `tasks.roadmap_id → roadmaps`) để bảo toàn toàn vẹn, nhưng **code không** dùng `relationship()` hay JOIN chéo context (AGENTS §4); đọc qua Query Port, phản ứng qua outbox. `audit_logs` cố ý không có FK tới `users` để nhật ký tồn tại sau khi tài khoản bị ẩn danh.

## 9.4 Từ điển dữ liệu

Chi tiết kiểu, ràng buộc, mô tả từng cột: `docs/database/data-dictionary.md` (cần bổ sung 2 bảng PDPL — xem mục trên).

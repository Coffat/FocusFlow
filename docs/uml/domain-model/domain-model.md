# FocusFlow — Sơ đồ lớp miền (Domain Class Diagram)

> File: `domain-class-diagram.puml` (một sơ đồ duy nhất).
> Mức mô hình: **khái niệm** (Larman / Evans) — các đối tượng nghiệp vụ quan trọng, mỗi lớp chỉ giữ thuộc tính **định nghĩa** đối tượng; không khóa chính/ngoại, không cột kỹ thuật, không lớp hạ tầng (outbox, workflow, quota reservation, usage log, cấu hình AI). Thiết kế chi tiết bảng xem `docs/database/`; thiết kế hành vi xem `../class-diagrams/behavioral-design-*.puml`.

## 1. Các nhóm đối tượng

| Nhóm | Lớp | Vai trò |
|---|---|---|
| Tài khoản | User {abstract}, Learner, Administrator, Availability, AvailabilitySlot, AIQuota, PaymentTransaction, CalendarConnection | Ai dùng hệ thống, quỹ thời gian, quyền lợi gói |
| Learner Model — *học như thế nào* | LearnerProfile, LearnerMemoryItem, ConceptMastery | Mô hình người học dùng xuyên nhiều lộ trình |
| Kế hoạch — *học gì* | Goal, KnowledgeSource, LearningConcept, Roadmap, Milestone, Task | Cấu trúc nội dung và nỗ lực ước tính |
| Lịch — *học khi nào* | ScheduleProposal, OfficialSchedule, ScheduleBlock, PauseRecord, ScheduleChange | Thời gian biểu, bản nháp AI, lịch sử thay đổi |
| Thực thi & Đánh giá | StudySession, Takeaway, MilestoneProof, LearningReview | Bằng chứng học thật và phản tư |

## 2. Quan hệ chính và lý do chọn ký hiệu

| Quan hệ | Ký hiệu | Lý do |
|---|---|---|
| Learner, Administrator ▷ User | Generalization | Cùng danh tính/đăng nhập, khác quyền |
| Roadmap ◆ Milestone ◆ Task | Composition | Cột mốc, công việc không tồn tại ngoài lộ trình |
| OfficialSchedule ◆ ScheduleBlock; Availability ◆ AvailabilitySlot; LearnerProfile ◆ LearnerMemoryItem; StudySession ◆ Takeaway; Roadmap ◆ PauseRecord, ScheduleChange | Composition | Vòng đời phụ thuộc lớp chứa |
| Goal ◇ KnowledgeSource | Aggregation | Tài liệu có thể dùng lại, tồn tại độc lập |
| ScheduleBlock 1..* — 1 Task | Association | Một Task dài có thể chia nhiều block (tách Roadmap khỏi Schedule) |
| ScheduleProposal 0..* — 0..1 OfficialSchedule *được áp dụng vào* | Association | Chỉ Apply của người học mới tạo/đổi lịch chính thức |
| Task — Task *tiền đề của*; Task — Task *được chia nhỏ thành* | Self-association | Đồ thị DAG; micro-step ≤ 30 phút |
| LearningConcept — LearningConcept *tiên quyết của* | Self-association | Đồ thị khái niệm |
| Milestone — LearningConcept *bao phủ*; ConceptMastery — LearningConcept *đo mức* | Association | Căn cứ kiểm chứng và theo dõi thành thạo |
| MilestoneProof — Takeaway *đối chiếu* | Association | Prove Mode đối chiếu đúc kết với ground truth |

## 3. Thuộc tính dẫn xuất

- `Task./isOverdue` = `status ≠ COMPLETED ∧ scheduledDate < hôm nay` (múi giờ người học).
- `Roadmap./isDormant` = `ACTIVE ∧ ≥ 7 ngày không có phiên hợp lệ` (trừ ngày tạm dừng).

## 4. Kiểu liệt kê

| Kiểu | Giá trị |
|---|---|
| Tier | FREE, PREMIUM |
| AvailabilityMode | MODE_A, MODE_B |
| RoadmapStatus | INITIALIZED, ACTIVE, PAUSED, COMPLETED, ARCHIVED |
| TaskStatus | TODO, IN_PROGRESS, COMPLETED, CANCELLED |
| ProofStatus | UNVERIFIED, PENDING_REVIEW, PROVEN, NEEDS_REVIEW |
| ProposalType | INITIAL_SCHEDULE, AI_RECOVERY, POST_FAILURE_RESET, SCHEDULE_ONLY_REOPTIMIZE, WHAT_IF_SIMULATION, REVISION_INSERT |
| ProposalStatus | DRAFT, APPLIED, DISCARDED |
| BlockType | STUDY, BUFFER, REVISION, RECOVERY |
| SessionMode / SessionStatus | STANDARD, MVS / IN_PROGRESS, COMPLETED, PARTIAL_COMPLETED, CANCELLED |
| VerificationStatus | PENDING_PROVE, VERIFIED, FLAGGED_SHALLOW, NEEDS_REVIEW |
| MasteryLevel | NOVICE, DEVELOPING, PROFICIENT, MASTERED |
| EpistemicLevel | EXPLICIT, OBSERVED, INFERRED |
| ReviewCycle | WEEKLY, MONTHLY, MILESTONE |
| ChangeTrigger | DOMINO_SHIFT, MANUAL_EDIT, AI_REPLAN, CALENDAR_SYNC |
| PaymentStatus | PENDING, PAID, FAILED, CANCELLED, EXPIRED, REFUNDED |

## 5. Ánh xạ lớp miền ↔ bảng (tham khảo)

| Lớp miền | Bảng |
|---|---|
| User / Learner / Administrator | `users` (`role`) |
| Availability, AvailabilitySlot | `availabilities`, `availability_slots` |
| AIQuota, PaymentTransaction, CalendarConnection | `ai_quotas`, `payment_transactions`, `calendar_connections` |
| LearnerProfile, LearnerMemoryItem, ConceptMastery | `learner_profiles`, `learner_memory_items`, `learner_concept_masteries` |
| Goal, KnowledgeSource, LearningConcept | `goals`, `knowledge_sources` (+ `knowledge_chunks`), `learning_concepts` (+ `concept_prerequisites`) |
| Roadmap, Milestone, Task | `roadmaps`, `milestones`, `tasks` (+ `task_dependencies`) |
| ScheduleProposal, OfficialSchedule, ScheduleBlock | `schedule_proposals`, `official_schedules`, `schedule_blocks` |
| PauseRecord, ScheduleChange | `pause_records`, `schedule_change_logs` |
| StudySession, Takeaway | `study_sessions` (+ `session_tasks`), `study_notes` (`note_type = TAKEAWAY`) |
| MilestoneProof, LearningReview | `milestone_proofs`, `ai_reviews` |

Không thể hiện trên sơ đồ miền (hạ tầng / kỹ thuật): `ai_quota_reservations`, `ai_usage_logs`, `webcal_tokens`, `notifications`, `outbox_events`, `processed_events`, `workflow_runs`, `workflow_step_executions`, `ai_provider_configs`.

## 6. Lệch SRS ↔ schema đã ghi nhận

| # | SRS | Schema | Mô hình chọn |
|---|---|---|---|
| D1 | `User.status ∈ {ACTIVE, LOCKED, DELETED}` | `users.is_locked` | Không đưa trạng thái lên sơ đồ khái niệm; xóa tài khoản = ẩn danh PII. `TODO(spec)` |
| D2 | `review_cycle ∈ {WEEKLY, MILESTONE}` | thêm `MONTHLY` | Theo schema (đề xuất v1.4) |
| D3 | 35 bảng | 37 bảng | Theo schema (đã duyệt) |

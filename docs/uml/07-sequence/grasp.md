# Bước 7 — Sequence diagram và gán trách nhiệm (GRASP)

> **Đầu vào**: activity (bước 4), BCE (bước 6), code `backend/src/*`.
> **Kỹ thuật**: lifeline theo thứ tự Actor → Boundary (UI, router) → Control (UseCase) → Entity / Domain Service → Port → hệ thống ngoài. Luồng thay thế → `alt`/`opt`, lặp → `loop`, UC dùng chung → `ref`.
> **Đầu ra**: 51 sơ đồ `<phân hệ>/seq-<UC>.puml`; mọi thông điệp gửi tới một lifeline là nguồn phương thức cho design class (bước 8).

## 7.1 Quy ước

- **Tên lớp** (UseCase, Port, Domain Service, Entity) lấy đúng tên trong code tại thời điểm 19/12/2026.
- **Tên phương thức của Port** là tên mức thiết kế (động từ nghiệp vụ). Một số khác tên hàm thật trong adapter; khi sửa code, ưu tiên đổi tên theo sơ đồ hoặc cập nhật sơ đồ — không để lệch mà không ghi chú.
- Lifeline `boundary "xxx_router"` là module FastAPI (presentation), không phải lớp.
- UC có AI: luồng dài chạy nền Taskiq, trả `202 + job_id`, kết quả qua SSE; quota `reserve → commit | release` nằm trong `AIExecutionManager`.
- Hai sơ đồ **thiết kế đề xuất** (chưa có code): `seq-UC-EXEC-06` (`SplitTaskWithAIUseCase`) và `seq-UC-ADAPT-04` (`InitiateResetRitualUseCase`).

## 7.2 Bảng GRASP — những quyết định gán trách nhiệm chính

| Việc | Giao cho | Mẫu GRASP | Lý do |
|---|---|---|---|
| Nhận HTTP, kiểm tra quyền, map DTO | Router (`presentation`) | Controller (UI) | Tách giao thức khỏi nghiệp vụ; `Depends` chỉ ở `presentation/deps.py`. |
| Điều phối một UC, mở/đóng giao dịch | `*UseCase` (`application`) | Controller (use case) | Một UC = một lớp; router và Taskiq task gọi cùng use case. |
| Chuyển trạng thái Roadmap (`activate`, `pause`, `complete`, `archive`) | `Roadmap` | Information Expert | Roadmap giữ `status` và ngân sách dời lịch. |
| Kiểm tra quá hạn / STALLED, dời lịch Task | `Task` (`is_overdue`, `is_stalled`, `reschedule`) | Information Expert | Task giữ `scheduled_date`, `reschedule_count`. |
| Phân định PARTIAL_COMPLETED / CANCELLED | `StudySession.evaluate_early_stop_status` | Information Expert | Phiên có thời lượng và Task đã xong (OS-01); chỉ xét khi đã có đúc kết hợp lệ. |
| Tạo `ScheduleProposal`, `Milestone` | Use case sinh lịch / cột mốc | Creator | Use case gom dữ liệu khởi tạo (kết quả AI + kiểm định). |
| Tạo `MilestoneProof` | `GenerateMilestoneProofUseCase` | Creator | Có câu hỏi + lần thử. |
| Xếp Task vào khung giờ | `SpatioTemporalRuleEngine` | Pure Fabrication | Thuật toán tất định không thuộc entity nào; tách khỏi AI. |
| Kiểm tra DAG | `DagCycleValidator` | Pure Fabrication, High cohesion | Dùng lại ở PLAN-09, PLAN-10, EXEC-04. |
| Domino Shift | `DominoShiftEngine` + `DominoShiftOrchestrator` | Pure Fabrication | Engine thuần (domain), orchestrator lo I/O (application). |
| Kiểm định 3 tầng | `ProposalValidationGateOrchestrator` | Controller + Indirection | Một điểm vào cho 8 UC include UC-PLAN-09. |
| Đúc kết chống đối phó | `TakeawayGuard` | Pure Fabrication | Quy tắc thuần, test được không I/O. |
| Lưu / đọc dữ liệu | `*RepositoryPort` → `SqlAlchemy*Repository` | Pure Fabrication, Protected Variations | Domain không biết SQLAlchemy (DIP). |
| Đọc dữ liệu context khác | `*QueryPort` trong `public_api` | Indirection, Low coupling | Không import chéo context, không JOIN chéo. |
| Phản ứng liên context | Outbox event + consumer idempotent | Low coupling | Giao dịch cục bộ, at-least-once (`processed_events`). |
| Gọi LLM, quota, retry, timeout | `AIExecutionManager` (+ `ContextEngine`, `PromptRegistry`, `OutputEngine`) | Pure Fabrication, Protected Variations | Một lối duy nhất ra LLM (Shared AI Harness Runtime). |
| Chọn cổng thanh toán | `PaymentGatewayRegistryPort` | Polymorphism | PayOS / VNPay / MoMo cùng giao diện `PaymentGatewayPort`. |

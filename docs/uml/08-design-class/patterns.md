# Bước 8 — Design class: mẫu thiết kế và lý do

> **Đầu vào**: thông điệp trong 51 sequence (bước 7). **Kỹ thuật**: gom mọi thông điệp gửi tới một lifeline → phương thức của lớp; quan hệ có hướng theo chiều gọi. **Đầu ra**: `dcd-00` (kiến trúc lớp Hexagonal) và 12 sơ đồ theo cụm chức năng: `dcd-01a/b/c` (account: xác thực, hồ sơ, thanh toán), `dcd-02a/b/c` (planning: mục tiêu, lịch, vòng đời lộ trình), `dcd-03a/b` (execution: Task, phiên học), `dcd-04a/b` (evaluation: Prove, review), `dcd-05a/b` (shared_kernel: AI Harness, UoW/Outbox). Adapter chỉ vẽ ở `dcd-00`, `dcd-01c`, `dcd-05a/b` để sơ đồ tính năng không rối.

| Mẫu | Ở đâu | Vấn đề giải quyết | Nguyên lý |
|---|---|---|---|
| Hexagonal (Ports & Adapters) | Mọi context: `application/ports` ↔ `infrastructure` | Domain không phụ thuộc DB/LLM/cổng thanh toán | DIP, testable offline (stubs `backend/tests/helpers/`) |
| Repository | `*RepositoryPort` → `SqlAlchemy*Repository` | Ẩn ORM, map ORM ↔ domain | SRP, Pure Fabrication |
| Unit of Work | `AsyncUnitOfWork` → `SqlAlchemyUnitOfWork` | Một giao dịch cho aggregate + outbox; repository không `commit` | Nhất quán ACID |
| Transactional Outbox + Idempotent Consumer | `OutboxRepositoryPort`, `OutboxRelay`, `processed_events` | Phản ứng liên context không import chéo, at-least-once | Low coupling |
| Strategy + Registry | `PaymentGatewayRegistryPort` → `PaymentGatewayPort` (PayOS…) | Thêm cổng thanh toán không sửa use case | OCP |
| Adapter | `LiteLLMAdapter`, `GoogleCalendarAdapter`, `PayOSPaymentAdapter` | Bọc API ngoài sau Port | DIP |
| Factory | `EmbeddingFactory` | Chọn embedding LiteLLM / local theo cấu hình | OCP |
| Facade | `QuotaFacadeAdapter`, `CalendarSyncFacadeAdapter` | Context khác dùng quota/lịch qua một giao diện gọn | Low coupling |
| Chain of Responsibility | `ProposalValidationGateOrchestrator` (Tier 1 → 2 → 3) | Dừng sớm ở tầng rẻ, Tier 3 fail-open | SRP |
| Circuit Breaker | `CircuitBreaker` trong `LiteLLMAdapter` | Chặn dồn lỗi khi LLM sập (NFR-AI-002) | Resilience |
| Domain Service | `SpatioTemporalRuleEngine`, `DagCycleValidator`, `DominoShiftEngine`, `TakeawayGuard`, `ProveScoringPolicy` | Logic tất định không thuộc entity nào; tách AI Reasoning khỏi Scheduling | High cohesion |
| Query Port (public_api) | `PlanningReadQueryPort`, `WeeklyExecutionMetricsQueryPort`… | Đọc dữ liệu context khác không JOIN chéo | Indirection |

**Chỗ lệch giữa thiết kế và code cần biết**
- `User` trong code là entity mỏng (chỉ `is_account_locked`, `is_admin`, `requires_consent`); khóa, đổi mật khẩu, cập nhật hồ sơ đi qua `UserRepositoryPort`. Sơ đồ giữ đúng code; nếu muốn rich domain thì đó là refactor riêng.
- UC-EXEC-06 tách thành hai use case: `SuggestMicroStepsUseCase` (gọi AI, chưa lưu) và `SplitTaskUseCase` (lưu các bước đã xác nhận). UC-ADAPT-04 tách thành `InitiateResetRitualUseCase` (giữ chỗ hạn ngạch, trả 202) và `ExecuteResetRitualUseCase` (chạy nền).
- Tên phương thức của Port là tên mức thiết kế; một số khác tên hàm trong adapter (xem `07-sequence/grasp.md` §7.1).

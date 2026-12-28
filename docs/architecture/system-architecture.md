# FocusFlow — Tài liệu Kiến trúc Hệ thống (System Architecture Document - arc42)
## Phiên bản: v3.2 — Chuẩn Kiến trúc FocusFlow Learning Intelligence Harness & 35 Bảng 3NF/BCNF
**Dự án:** FocusFlow Learning Intelligence Harness — Hệ thống Lập kế hoạch & Quản lý Học tập Thích ứng Tích hợp AI (*An adaptive AI-powered learning management system*)  
**Tiêu chuẩn tài liệu:** arc42 Architecture Template (v8.2), ISO/IEC/IEEE 42010, ISO/IEC 25010:2023, C4 Model, UML 2.5.1, Domain-Driven Design (DDD)  
**Căn cứ đánh giá học thuật:** Khung Rubric Đồ án Tốt nghiệp CNTT — Tiêu chí TC1, TC2.1 & TC2.3 (Mức 5)  
**Tài liệu liên kết nguồn:**
- Định nghĩa bài toán & Yêu cầu: [`docs/requirements/problem-definition.md`](file:///Users/vuthang/Documents/FocusFlow/docs/requirements/problem-definition.md), [`docs/requirements/business-goals-and-kpis.md`](file:///Users/vuthang/Documents/FocusFlow/docs/requirements/business-goals-and-kpis.md)
- Đặc tả yêu cầu phần mềm (SRS v1.3 — 28 Use Cases): [`docs/srs/srs.md`](file:///Users/vuthang/Documents/FocusFlow/docs/srs/srs.md)
- Kiến trúc chuyên sâu AI Harness: [`docs/architecture/ai-learning-intelligence-harness.md`](file:///Users/vuthang/Documents/FocusFlow/docs/architecture/ai-learning-intelligence-harness.md)
- Sơ đồ ca sử dụng & Luồng nghiệp vụ: [`docs/uml/use-cases/UC_Master.drawio`](file:///Users/vuthang/Documents/FocusFlow/docs/uml/use-cases/UC_Master.drawio), [`docs/uml/use-case-specifications.md`](file:///Users/vuthang/Documents/FocusFlow/docs/uml/use-case-specifications.md)
- Biểu đồ Lớp (Domain Model & DCD): [`docs/uml/class-diagrams.md`](file:///Users/vuthang/Documents/FocusFlow/docs/uml/class-diagrams.md)
- Mô hình C4 & Thành phần (v3.2): [`docs/architecture/c4-model-components.md`](file:///Users/vuthang/Documents/FocusFlow/docs/architecture/c4-model-components.md)
- Thiết kế cơ sở dữ liệu (35 bảng 3NF/BCNF + `pgvector`): [`docs/database/schema.dbml`](file:///Users/vuthang/Documents/FocusFlow/docs/database/schema.dbml), [`docs/database/database-schema-design.md`](file:///Users/vuthang/Documents/FocusFlow/docs/database/database-schema-design.md), [`docs/database/schema.sql`](file:///Users/vuthang/Documents/FocusFlow/docs/database/schema.sql), [`docs/database/data-dictionary.md`](file:///Users/vuthang/Documents/FocusFlow/docs/database/data-dictionary.md)
- Các bản ghi quyết định kiến trúc: [`docs/decisions/`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions) (`ADR-001` đến `ADR-010`)

---

## MỤC LỤC THEO CHUẨN ARC42
1. [Giới thiệu & Mục tiêu (Introduction and Goals)](#1-giới-thiệu--mục-tiêu-introduction-and-goals)
2. [Ràng buộc Kiến trúc (Architecture Constraints)](#2-ràng-buộc-kiến-trúc-architecture-constraints)
3. [Bối cảnh & Phạm vi (Context and Scope)](#3-bối-cảnh--phạm-vi-context-and-scope)
4. [Chiến lược Giải pháp (Solution Strategy)](#4-chiến-lược-giải-pháp-solution-strategy)
5. [Cấu trúc Khối tĩnh (Building Block View)](#5-cấu-trúc-khối-tĩnh-building-block-view)
6. [Động lực học & Luồng Thực thi (Runtime View)](#6-động-lực-học--luồng-thực-thi-runtime-view)
7. [Kiến trúc Triển khai (Deployment View)](#7-kiến-trúc-triển-khai-deployment-view)
8. [Các Khái niệm Xuyên suốt (Cross-cutting Concepts)](#8-các-khái-niệm-xuyên-suốt-cross-cutting-concepts)
9. [Các Quyết định Kiến trúc Cốt lõi (Architecture Decisions - ADRs)](#9-các-quyết-định-kiến-trúc-cốt-lõi-architecture-decisions---adrs)
10. [Yêu cầu Chất lượng (Quality Requirements)](#10-yêu-cầu-chất-lượng-quality-requirements)
11. [Rủi ro & Nợ Kỹ thuật (Risks and Technical Debt)](#11-rủi-ro--nợ-kỹ-thuật-risks-and-technical-debt)
12. [Thuật ngữ Chuẩn hóa (Glossary)](#12-thuật-ngữ-chuẩn-hóa-glossary)

---

## 1. Giới thiệu & Mục tiêu (Introduction and Goals)

### 1.1 Tổng quan bài toán & Định vị Kiến trúc FocusFlow Learning Intelligence Harness
**FocusFlow** được định vị ở cấp độ kiến trúc tổng thể là **FocusFlow Learning Intelligence Harness — An adaptive AI-powered learning management system** (xem chi tiết tại [`docs/architecture/ai-learning-intelligence-harness.md`](file:///Users/vuthang/Documents/FocusFlow/docs/architecture/ai-learning-intelligence-harness.md)). Hệ thống kết hợp **Vòng lặp Học tập Thích ứng 6 Bước (`Understand → Plan → Schedule → Adapt → Learn → Improve`)** với **Mô hình Học tập Tự điều chỉnh 3 Pha của Zimmerman (SRL)**:
- **Pha 1 — Forethought (`Understand + Plan + Schedule`):** Tiếp nhận mục tiêu và tài liệu học tập (`knowledge_sources`, `knowledge_chunks` với Hybrid RAG `tsvector` + `pgvector`), phỏng vấn chẩn đoán ngắn, phân rã cấu trúc `Roadmap` (`milestones`, `tasks` với `estimated_minutes`, `task_dependencies`) và chạy **Deterministic Scheduling Engine** tạo các khối thời gian biểu thực tế (`schedule_blocks`).
- **Pha 2 — Performance (`Execute + Check-in + Prove`):** Vận hành không gian học tập trung Pomodoro/Stopwatch hoặc Minimum Viable Session (`MVS`), ghi nhận `Daily Learning Check-in` (`checkin_*`), đúc kết `Key Takeaway` và kiểm chứng năng lực thực chất qua **Prove Mode 2 tầng (`milestone_proofs`)**.
- **Pha 3 — Self-Reflection (`Adapt + Learn + Improve`):** Phục hồi lịch quá hạn theo cửa sổ trượt (**Rolling-Horizon Rescheduling** 7–14 ngày với 5 cơ chế **Schedule Resilience**), cập nhật **Structured Learner Memory** (4 danh mục $\times$ 3 tầng nhận thức `EXPLICIT`, `OBSERVED`, `INFERRED`) và **Skill Mastery (`learner_concept_masteries`)**, đồng thời thực hiện `Weekly Review & Reflection` để cá nhân hóa xuyên suốt nhiều Roadmap.

> [!IMPORTANT]
> **Hai Quyết định Kiến trúc Nền tảng của FocusFlow v3.2:**
> 1. **1 AI Harness Runtime Dùng Chung (`shared_kernel`) + Các Workflow Chuyên biệt:** Không xây dựng 3 AI Agent rời rạc. Toàn bộ 3 nhóm nghiệp vụ lớn (`01. Learning Plan Generation`, `02. Adaptive Rescheduling`, `03. Weekly Review & Learner Intelligence`) dùng chung một lõi `AI Harness Runtime` (`PromptEngine`, `ContextEngine` 5 tầng theo hướng Hermes, `ModelGateway` kết nối Gemini qua `GeminiAdapter` + `MockLLMAdapter`, `ToolRegistry`, `OutputEngine`, `ExecutionManager`) và điều phối qua **Durable Workflow State** (`workflow_runs`, `workflow_step_executions`).
> 2. **Tách biệt 3 Thực thể Cốt lõi (`Roadmap` $\neq$ `Schedule` $\neq$ `Learner Model`):** Khi người học thay đổi thời gian rảnh (ví dụ: từ `2 giờ/ngày` xuống `1 giờ/ngày`), hệ thống chỉ chạy lại `Scheduling Engine` để tái phân bổ `schedule_blocks` (`proposal_type = 'SCHEDULE_ONLY_REOPTIMIZE'`) mà không cần gọi LLM sinh lại `Roadmap`. `Learner Model` tồn tại độc lập để chuyển giao trí tuệ cá nhân hóa qua nhiều `Roadmap` liên tiếp.

Hệ thống giải quyết chuỗi đứt gãy liên hoàn của người tự học công nghệ và kỹ năng số:
1. **Rào cản phân rã mục tiêu (Decomposition Barrier):** Mục tiêu lớn trừu tượng và giáo trình PDF/URL dài khó chuyển hóa thành đầu việc học tập khả thi hàng ngày có xét đến điều kiện tiên quyết (DAG).
2. **Phân mảnh công cụ (Tool Fragmentation):** Người học bị phân tán sự chú ý giữa Chatbot AI, Google Calendar, Notion và Pomodoro App độc lập.
3. **Đứt gãy kế hoạch khi có biến cố (Rigid Planning Failure):** Khi có việc bận đột xuất hoặc quá tải, kế hoạch bị đổ vỡ dồn ứ (cascade overdue loop), dẫn đến bỏ cuộc.

### 1.2 Mục tiêu nghiệp vụ & 5 KPI định lượng
Hệ thống được thiết kế để thỏa mãn 5 chỉ số KPI định lượng đo lường được trong đợt thử nghiệm người dùng thật (UAT):

| Mã KPI | Tên chỉ số | Giá trị mục tiêu | Ý nghĩa đo lường kỹ thuật |
| :--- | :--- | :--- | :--- |
| **KPI 1** | Thời gian khởi tạo lộ trình (*Plan Creation Time*) | $\le \mathbf{5}$ phút | Tự động hóa quá trình phân rã mục tiêu 2 cấp (Milestones $\to$ Tasks) thay vì mất 30–60 phút thủ công. |
| **KPI 2** | Hiệu quả thực thi buổi học (*Session Execution Efficiency*) | $\ge \mathbf{80\%}$ | Tỷ lệ hoàn thành các đầu việc được lên lịch trong mỗi phiên học Pomodoro/Stopwatch. |
| **KPI 3** | Tỷ lệ nhiệm vụ được xếp lịch (*Schedule Coverage*) | $\ge \mathbf{95\%}$ | Số nhiệm vụ của lộ trình đã Apply có ít nhất một khối trong lịch chính thức / tổng số nhiệm vụ của lộ trình (không tính nhiệm vụ đã hủy). |
| **KPI 4** | Tỷ lệ hoàn thành tác vụ (*Task Success Rate*) | $\ge \mathbf{90\%}$ | Người dùng hoàn thành luồng chính (tạo lộ trình, chạy Pomodoro, lưu ghi chú, xem báo cáo SRL). |
| **KPI 5** | Điểm trải nghiệm người dùng (*SUS Usability Score*) | $\ge \mathbf{80/100}$ | Đánh giá độ khả dụng theo bảng câu hỏi chuẩn hóa System Usability Scale trên $\ge 10$ người dùng. |

### 1.3 Yêu cầu Có Ý nghĩa Kiến trúc (ASR — Architecturally Significant Requirements)

| Mã ASR | Thuộc tính chất lượng (ISO 25010) | Kịch bản đo lường (Quality Attribute Scenario) | Chiến thuật kiến trúc đáp ứng (Architectural Tactics) |
| :--- | :--- | :--- | :--- |
| **ASR-01** | **Modularity & Maintainability** (Tính mô-đun & Bảo trì) | Khi thêm mới hoặc sửa đổi một quy tắc nghiệp vụ trong 1 Bounded Context (ví dụ: `evaluation`), không có bất kỳ file nội bộ nào của 3 Context còn lại bị ảnh hưởng. | **Context-First Modular Monolith** (`account`, `planning`, `execution`, `evaluation`, `shared_kernel`); giao tiếp duy nhất qua `public_api.py` (Read-only Query Port) và **Transactional Outbox**; kiểm chứng tự động bằng **`import-linter`**. |
| **ASR-02** | **Data Integrity & Consistency** (Toàn vẹn & Nhất quán dữ liệu) | Khi nhiều luồng cùng yêu cầu gọi AI hoặc khi sự kiện hoàn thành phiên học kích hoạt cập nhật chéo module, hệ thống đảm bảo **0% race condition** trên hạn ngạch AI và **0% mất sự kiện** nếu worker sập giữa chừng. | **2-Phase ACID Quota Reservation** (`SELECT ... FOR UPDATE` trên `ai_quotas` + `ai_quota_reservations`); **Transactional Outbox (`outbox_events`) + Idempotent Consumer (`processed_events`)** đẩy qua **Taskiq Redis Streams (`XACK`)**. |
| **ASR-03** | **Performance & Responsiveness** (Hiệu năng & Phản hồi thời gian thực) | Khi người học yêu cầu AI phân rã mục tiêu lớn (mất 8–20 giây), giao diện hiển thị token đầu tiên (**TTFT**) trong $\le 2.5\text{s}$ (P95); API CRUD phản hồi trong $\le 250\text{ms}$ (P95). | **Uniform 2-Stage SSE Streaming** (`POST` khởi tạo/giữ chỗ $\to$ `GET` `EventSource` bọc qua RxJS `toSignal()` trên **Angular 21+ Zoneless**); **SQLAlchemy 2.0 Async (`asyncpg`)**. |
| **ASR-04** | **AI Output Reliability & Safety** (Độ tin cậy của đầu ra AI) | Khi LLM sinh lộ trình hoặc lịch học bị ảo giác (vượt trần Mode A/B, tạo chu trình DAG, sai JSON), **100% lịch trình vi phạm bị chặn** trước khi lưu bản nháp `DRAFT`. | **3-Tier Hybrid Validation Gate** (`Tier 1`: Pydantic v2 Structured Output $\to$ `Tier 2`: Pure Domain Rule Engine `HybridAvailabilityRuleEngine` & `DagCycleValidator` là 2 cổng chặn cứng kích hoạt tối đa 2 vòng tự sửa lỗi $\to$ `Tier 3`: `PedagogicalJudgeAdapter` là cổng tư vấn mềm $\le 10\text{s}$ timeout, Fail-Open đính kèm `pedagogical_warnings`). |
| **ASR-05** | **Fault Tolerance & Recoverability** (Khả năng chịu lỗi & Phục hồi) | Khi người học mất kết nối mạng hoặc đóng trình duyệt đột ngột lúc đang chạy Pomodoro, hệ thống bảo toàn tiến độ với độ lệch tối đa **$\le 60\text{s}$** và tự động thu hồi phiên treo sau **5 phút**. | **60s Client Heartbeat** ghi trực tiếp xuống PostgreSQL + **Taskiq Scheduler (`replicas: 1`)** quét định kỳ mỗi 60s với `SELECT ... FOR UPDATE SKIP LOCKED`. |
| **ASR-06** | **Portability & Vendor Independence** (Độc lập nhà cung cấp) | Khi đổi nhà cung cấp LLM (Gemini, OpenAI, Claude, Ollama) hoặc chạy bảo vệ khóa luận **offline không có Internet**, hệ thống chuyển đổi chỉ qua cấu hình `.env` mà **không sửa code**. | **Hexagonal Output Ports** (`LLMProviderPort` dùng `LiteLLM`/Strategy + `MockLLMAdapter`; `PaymentGatewayPort` hỗ trợ PayOS/VNPay Sandbox + `LocalMockPaymentAdapter`; `CalendarSyncPort` hỗ trợ Google OAuth2/WebCal + `LocalCalendarAdapter`). |

### 1.4 Các bên liên quan (Stakeholders)
- **Learner (Người học):** Sinh viên, người chuyển ngành cần lộ trình học thích ứng và không gian học tập trung (Study Workspace).
- **Administrator (Quản trị viên hệ thống):** Giám sát mức tiêu thụ token AI, chi phí API, quản trị tài khoản và hạn ngạch Quota phân tầng (Free/Premium).
- **External Systems:** Nhà cung cấp LLM đa nền tảng (OpenAI / Gemini / Claude / Ollama), Cổng thanh toán (PayOS / VNPay Sandbox), và Hệ thống lịch cá nhân (Google Calendar OAuth2 2 chiều & Apple/Outlook WebCal `.ics` 1 chiều).
- **Giảng viên hướng dẫn & Hội đồng bảo vệ khóa luận:** Đánh giá tính chuẩn mực công nghệ phần mềm, độ tinh khiết của kiến trúc, chuẩn hóa CSDL 3NF/BCNF và khả năng vận hành thực chứng.

---

## 2. Ràng buộc Kiến trúc (Architecture Constraints)

| Mã Ràng buộc | Phân loại | Nội dung chi tiết | Tác động kiến trúc |
| :--- | :--- | :--- | :--- |
| **CON-01** | Thời gian & Nhân lực | Hoàn thành toàn bộ đồ án trong 15 tuần với đội ngũ 2 sinh viên. | Loại bỏ Microservices phân tán; chọn **Context-First Modular Monolith + Hexagonal Architecture** để cô lập miền nghiệp vụ nhưng đơn giản hóa vận hành. |
| **CON-02** | Ngân sách vận hành | Chi phí gọi API LLM và máy chủ hạ tầng ở mức sinh viên (\$0 – \$5/tháng). | Thiết kế **2-Phase ACID Quota Reservation** (`ai_quotas` + `ai_quota_reservations`) ngăn cạn kiệt ngân sách; hỗ trợ Ollama local & `MockLLMAdapter`. |
| **CON-03** | Bảo mật bí mật | Tuyệt đối không rò rỉ API Key của LLM, `SECRET_KEY`, OAuth Token ra client (*Zero Secret Leak*). | Backend proxy toàn bộ cuộc gọi AI; mã hóa OAuth token bằng **Fernet (AES-128-CBC + HMAC)**; lọc sạch secret/PII qua `structlog` processor. |
| **CON-04** | Môi trường nghiệm thu | Hệ thống phải demo offline mượt mà trước Hội đồng (Local Docker) và deploy online cho UAT người dùng thật. | Mô hình triển khai Hybrid: Docker Compose 6 containers đồng nhất với Cloud PaaS, tích hợp `MockLLMAdapter` và `LocalMockPaymentAdapter` cho phòng bảo vệ offline. |
| **CON-05** | Chuẩn mực học thuật & CSDL | Tuân thủ ISO/IEC 42010, UML 2.5.1, RFC 5545 iCalendar, chuẩn hóa CSDL **3NF/BCNF** nghiêm ngặt. | Đồng bộ **35 bảng vật lý 3NF/BCNF** (kèm tiện ích mở rộng **`pgvector`** cho Hybrid RAG) trong schema `public` với khóa ngoại đơn (Single Surrogate FK) đảm bảo toàn vẹn tham chiếu ở cấp DB, nhưng **cấm tuyệt đối ORM JOIN chéo Bounded Context** ở tầng code. |
| **CON-06** | Kiểm soát ranh giới tự động | Ngăn chặn suy thoái kiến trúc (Architectural Erosion) trong quá trình phát triển. | Bắt buộc tích hợp **`import-linter`** trong `pyproject.toml` làm cổng chặn CI/CD kiểm tra cô lập giữa 4 Bounded Contexts và chiều phụ thuộc Hexagonal. |

---

## 3. Bối cảnh & Phạm vi (Context and Scope)

### 3.1 Bối cảnh Nghiệp vụ (Business Context - C4 Level 1)
Hệ thống FocusFlow tương tác với **8 Tác nhân & Hệ thống Ngoại vi (`ACT-00`..`ACT-07`)** đồng bộ tuyệt đối với `SRS v1.4` và **`28 Use Cases (UC-01..UC-28)`** (trong đó các thành phần nội bộ `PostgreSQL`, `Redis`, `Taskiq Worker/Scheduler`, `Shared AI Harness` nằm hoàn toàn bên trong `FocusFlow System Boundary`):

```mermaid
flowchart TD
    Learner["👤 Learner (Người học - ACT-02, kế thừa ACT-01) & Guest (ACT-00)<br/>[Person - Primary / Beneficiary Actor]<br/>Sinh viên, người chuyển ngành, tự ôn luyện (UC-01..UC-25)"]
    Admin["🛡️ Administrator (Quản trị viên - ACT-03, kế thừa ACT-01)<br/>[Person - Primary / Beneficiary Actor]<br/>Quản trị người dùng, đối soát thanh toán & giám sát hệ thống (UC-02, UC-06, UC-26..UC-28)"]
    
    subgraph Boundary["FocusFlow System Boundary"]
        FocusFlow["🎯 FocusFlow Learning Intelligence Harness<br/>[Software System]<br/>Hệ thống Lập kế hoạch & Quản lý Học tập Thích ứng Tích hợp AI<br/>(Context-First Modular Monolith + Shared AI Harness + 35 Tables 3NF/BCNF)"]
    end
    
    LLM["🤖 External LLM Provider (ACT-04)<br/>[External AI System]<br/>Google Gemini (gemini-2.5-flash / pro + text-embedding-004)<br/>(Qua GeminiAdapter / LiteLLMAdapter & MockLLMAdapter)"]
    PayGW["💳 Payment Gateway (ACT-05)<br/>[External Financial System]<br/>PayOS / VNPay Sandbox & LocalMockPaymentAdapter<br/>(QR Checkout & HMAC-SHA256 Webhook)"]
    ExtCal["📅 External Calendar Service (ACT-06)<br/>[External Calendar System]<br/>Google Calendar (Controlled 2-Way OAuth2 freeBusy & syncToken)<br/>& Apple/Outlook Calendar (1-Way SHA-256 WebCal .ics Feed)"]
    EmailSvc["📧 Email Notification Service (ACT-07)<br/>[External Messaging System]<br/>SMTP / Transactional Email (Khôi phục mật khẩu, Cảnh báo quá hạn & nhắc lịch học)"]

    Learner -->|"HTTPS: Thiết lập mục tiêu/tài liệu, duyệt Roadmap & Schedule, học Pomodoro/MVS, Prove Mode, Weekly Review"| FocusFlow
    Admin -->|"HTTPS: Quản trị tài khoản, đối soát giao dịch, giám sát chi phí & độ trễ AI"| FocusFlow
    FocusFlow -->|"HTTPS / LLMProviderPort: Gửi 5-Layer Context đã làm sạch, nhận Structured JSON / SSE stream & Embeddings"| LLM
    FocusFlow -->|"HTTPS / PaymentGatewayPort: Khởi tạo phiên thanh toán & đối soát đơn nâng cấp gói Premium"| PayGW
    PayGW -->|"HTTPS POST Webhook (HMAC-SHA256): Xác nhận giao dịch thành công bất đồng bộ"| FocusFlow
    FocusFlow <-->|"HTTPS / CalendarSyncPort: Đồng bộ 2 chiều có kiểm soát (OAuth2 freeBusy/syncToken & schedule_blocks)"| ExtCal
    ExtCal -->|"HTTPS GET: Polling lịch học 1 chiều qua /api/v1/calendar/webcal/{token}.ics"| FocusFlow
    FocusFlow -->|"SMTP/HTTPS / EmailNotificationPort: Gửi email cảnh báo task quá hạn lúc 00:05"| EmailSvc
```

### 3.2 Bối cảnh Kỹ thuật & Giao thức Tích hợp (Technical Context)

| Tác nhân / Hệ thống ngoài | Chiều tương tác | Giao thức & Định dạng | Cổng Trừu tượng (Hexagonal Port) | Cơ chế Bảo mật & Dự phòng |
| :--- | :--- | :--- | :--- | :--- |
| **Learner** | 2 chiều (Client $\leftrightarrow$ Server) | HTTPS (TLS 1.3), REST JSON + Uniform 2-Stage SSE (`EventSource`) | FastAPI Routers (`/api/v1/*`) | `PyJWT` (`HttpOnly`, `Secure`, `SameSite=Lax`) + Redis Refresh Token Rotation |
| **Administrator** | 2 chiều (Client $\leftrightarrow$ Server) | HTTPS REST JSON (`/api/v1/admin/*`) | `AdminUserRouter`, `AdminMonitoringRouter` | RBAC Guard (`role == 'ADMIN'`) |
| **External LLM Provider** | Outbound (Backend/Worker $\to$ LLM) | HTTPS Streaming & Structured JSON Output | `LLMProviderPort` (`shared_kernel`) | Strategy/Factory + `LiteLLM` + `PromptSanitizer` + `MockLLMAdapter` (Offline) |
| **Payment Gateway** | Outbound (Tạo link) & Inbound (Webhook) | HTTPS REST + Webhook Callback (`POST /api/v1/billing/webhook`) | `PaymentGatewayPort` (`account`) | Xác thực chữ ký **`HMAC-SHA256`** + Idempotent `transaction_ref` + `LocalMockPaymentAdapter` |
| **External Calendar Application** | 2 chiều (Google OAuth2) & 1 chiều (WebCal Pull) | Google Calendar REST API v3 & HTTP GET `text/calendar` (RFC 5545) | `CalendarSyncPort` (`execution`) | Mã hóa OAuth token bằng **Fernet**; WebCal Token băm **SHA-256** |

---

## 4. Chiến lược Giải pháp (Solution Strategy)

### 4.1 So sánh Phương án Kiến trúc & Phân tích Đánh đổi (Trade-off Analysis)

| Tiêu chí Đánh giá (Trọng số) | Phương án A: Layer-First Monolith + Celery (Kiến trúc cũ) | Phương án B (Được chọn): Context-First Modular Monolith + Hexagonal + Taskiq + Outbox | Phương án C: Microservices (4 Services độc lập + Kafka/RabbitMQ) |
| :--- | :--- | :--- | :--- |
| **Cô lập miền nghiệp vụ (25%)** | 2/5 — Các lớp của 4 module nằm lẫn lộn trong `src/domain/`, dễ gọi chéo mất kiểm soát. | **5/5** — Cô lập theo 4 Bounded Contexts ở cấp 1, chỉ lộ `public_api.py`, khóa chặt bằng `import-linter`. | 5/5 — Cô lập vật lý ở cấp tiến trình và DB riêng. |
| **Tương thích Async Python (20%)** | 2/5 — Celery là đồng bộ, lệch pha với `FastAPI + asyncpg`, phải dùng `asyncio.run()` / `NullPool`. | **5/5** — **Taskiq + Redis Streams** thuần `async/await`, dùng chung DI (`taskiq-fastapi`) và `AsyncUnitOfWork`. | 4/5 — Thuần async nhưng phức tạp hóa giao tiếp mạng gRPC/HTTP. |
| **Độ tin cậy sự kiện liên module (20%)** | 2/5 — Không có Outbox, dễ mất sự kiện hoặc lệch trạng thái khi process chết sau commit. | **5/5** — **Transactional Outbox (`outbox_events`)** + **Idempotent Handler (`processed_events`)** + **Redis Streams ACK**. | 4/5 — Đòi hỏi triển khai Distributed Saga & Outbox trên từng DB riêng. |
| **Chi phí vận hành & Phù hợp quy mô đồ án (20%)** | 4/5 — 6 containers nhưng cấu hình Celery cồng kềnh. | **5/5** — 6 containers gọn nhẹ (`postgres`, `redis`, `backend`, `worker`, `scheduler`, `frontend`), dễ debug local. | 1/5 — Quá tải vận hành (12+ containers) cho quy mô sinh viên / UAT. |
| **Bảo toàn chuẩn 3NF/BCNF cho Hội đồng (15%)** | 3/5 — Tài liệu cũ mâu thuẫn giữa 15, 16 và 19 bảng. | **5/5** — Đồng bộ tuyệt đối **35 bảng 3NF/BCNF** (kèm `pgvector`) trong schema `public`, giữ FK vật lý ở DB nhưng cấm ORM JOIN chéo Context. | 2/5 — Mất hoàn toàn Foreign Key vật lý giữa các service. |
| **Tổng điểm có trọng số** | **2.55 / 5.0** | **5.00 / 5.0 (Lựa chọn tối ưu)** | **3.35 / 5.0** |

> [!IMPORTANT]
> **Điều kiện chuyển đổi kiến trúc (Re-evaluation Trigger):** Chỉ tách một Bounded Context (ví dụ: `planning` hoặc `evaluation`) từ Modular Monolith sang Microservice độc lập hoặc tách Schema DB vật lý khi lưu lượng vượt ngưỡng $> 500\text{ req/s}$ bền vững hoặc khi dự án tách thành nhiều đội phát triển độc lập. Do mọi giao tiếp hiện đã đi qua `public_api.py` và `outbox_events`, chi phí tách service trong tương lai là tối thiểu.

### 4.2 Bảng Chiến lược Giải pháp Kỹ thuật

| Thách thức Kỹ thuật | Giải pháp Kiến trúc Lựa chọn | Căn cứ Quyết định |
| :--- | :--- | :--- |
| Cô lập 4 miền nghiệp vụ rõ ràng, dùng chung 1 AI Harness Runtime và ngăn gọi chéo tùy tiện | **Context-First Modular Monolith kết hợp Kiến trúc Lục giác (Hexagonal Architecture)**. Đặt **AI Harness Runtime** dùng chung (`PromptEngine`, `ContextEngine` 5 tầng, `ModelGateway`, `ToolRegistry`, `OutputEngine`, `ExecutionManager`) tại `shared_kernel`. Mỗi Context (`account`, `planning`, `execution`, `evaluation`) chỉ giao tiếp qua `public_api.py` hoặc Outbox Events, kiểm chứng bằng **`import-linter`**. | **ADR-001** |
| Xử lý I/O bất đồng bộ hiệu năng cao và kết nối chuẩn hóa với hệ sinh thái Google Gemini | Backend **Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 Async (`asyncpg`)**. Tích hợp AI qua `ModelGateway` (`LLMProviderPort`) với **`GeminiAdapter`** (`gemini-2.5-flash` / `gemini-2.5-pro` + `text-embedding-004`), `LiteLLMAdapter` và `MockLLMAdapter`. | **ADR-002** |
| Giao diện công thái học hiện đại, phản ứng tức thời không cần `zone.js`, đồng bộ kiểu 100% với Backend | Frontend **Angular 21+ (Zoneless Change Detection, Standalone Components, `OnPush`, Signals / `rxResource`) + Tailwind CSS v4 + PrimeNG v21 + Lucide Icons**. Sinh kiểu tự động từ OpenAPI 3.1 qua **`openapi-typescript`**, kiểm thử bằng **Vitest & Playwright**. | **ADR-003** |
| Điều phối quy trình AI nhiều bước bền vững (Durable Workflow State) và tác vụ nền thuần `async/await` | Trạng thái của 5 workflow cốt lõi được lưu bền vững trong PostgreSQL (**`workflow_runs`**, **`workflow_step_executions`**); **Taskiq + Redis 7 Streams (`RedisStreamBroker`) + `TaskiqScheduler` (`replicas: 1`)** đóng vai trò trình thực thi nền kết hợp **Transactional Outbox (`outbox_events`)** và **Idempotent Consumer (`processed_events`)**. | **ADR-004** |
| Hiển thị tiến trình sinh lộ trình AI mượt mà, hỗ trợ tạm dừng chờ người dùng phỏng vấn (Pause/Resume) | **Uniform 2-Stage Server-Sent Events (SSE)** (`POST` khởi tạo và giữ chỗ Quota $\to$ `GET` `EventSource` stream) kết hợp **2-Phase ACID Quota Reservation** (`ai_quotas` + `ai_quota_reservations`) và `PAUSED_WAITING_USER` trên `workflow_runs`. | **ADR-005** |
| Lưu trữ dữ liệu chuẩn hóa học thuật 3NF/BCNF, tích hợp Hybrid RAG và tách biệt `Roadmap` $\neq$ `Schedule` $\neq$ `Learner Model` | **PostgreSQL 16 với 35 bảng chuẩn 3NF/BCNF + `pgvector` (`vector(768)` HNSW + `tsvector` GIN)**, khóa chính **UUIDv7**, tách biệt `tasks.estimated_minutes` khỏi `schedule_blocks.scheduled_duration_minutes`, và tách biệt `AI Execution Run` (`workflow_runs`, `ai_usage_logs`) khỏi `Learning Event` (`study_sessions`, `study_notes`, `milestone_proofs`). | **ADR-007** |
| Ngăn chặn ảo giác AI tự đoán ngày giờ lịch học hoặc vi phạm phụ thuộc DAG | **Tách biệt AI Reasoning và Deterministic Scheduling Engine** (`RollingHorizonScheduler` + 5 cơ chế `Schedule Resilience`: `Buffer Time`, `Recovery Window`, `Daily Workload Cap`, `Protected Sessions`, `Schedule Stability`), đi qua **3-Tier Hybrid Validation Gate** (`UC-12`) và đánh giá trên **Golden Evaluation Dataset (10 Metrics)**. | **ADR-009** |
| Cá nhân hóa xuyên suốt nhiều Roadmap theo chu kỳ Zimmerman SRL và chống vòng lặp trì hoãn | **Structured Learner Memory** (`learner_profiles`, `learner_memory_items` với 4 Categories $\times$ 3 Epistemic Levels `EXPLICIT`/`OBSERVED`/`INFERRED`, `learner_concept_masteries`), **Rolling-Horizon Overdue Recovery** (`UC-23` đi qua đủ 3 tầng `UC-12`), **Domino Shift** (`UC-22`) và **Anti-Loop Escalation (`STALLED`) + Reset Ritual (`UC-24`)**. | **ADR-010** |

---

## 5. Cấu trúc Khối tĩnh (Building Block View)

### 5.1 Cấp độ 1: Mô hình Vùng chứa (C4 Level 2 — Container View)

```mermaid
flowchart TB
    Learner["👤 Learner<br/>(Người học)"]
    Admin["🛡️ Administrator<br/>(Quản trị viên)"]

    subgraph FocusFlow["Hệ thống FocusFlow (Docker Compose / Cloud Deployment)"]
        SPA["💻 Angular 21+ SPA<br/>[Container: TypeScript, Tailwind v4, PrimeNG v21]<br/>Giao diện Zoneless Signals, Pomodoro Timer, SSE Client"]
        API["⚙️ FastAPI Backend<br/>[Container: Python 3.12, FastAPI, SQLAlchemy 2.0 Async]<br/>Context-First Modular Monolith (4 Bounded Contexts + Shared Kernel)"]
        Worker["⚡ Taskiq Worker<br/>[Container: Python 3.12, Taskiq, Asyncpg]<br/>Xử lý Outbox Events, AI Aggregation, Calendar Sync, Sweeps"]
        Scheduler["⏰ Taskiq Scheduler (replicas: 1)<br/>[Container: Python 3.12, TaskiqScheduler]<br/>Kích hoạt lịch định kỳ (60s Session/Quota/Outbox Sweep)"]
        PG[("🐘 PostgreSQL 16 + pgvector<br/>[Container: Relational & Vector DB]<br/>35 bảng 3NF/BCNF, UUIDv7, Hybrid RAG (tsvector + vector(768)), Durable Workflows & Outbox")]
        Redis[("🔴 Redis 7 (AOF Enabled)<br/>[Container: In-Memory Store & Broker]<br/>Redis Streams (Taskiq Broker), Refresh Token Rotation, Rate Limit, SSE Pub/Sub")]
    end

    LLM["🤖 External LLM Provider<br/>[Google Gemini 2.5 Flash/Pro + Embeddings]<br/>Qua GeminiAdapter / LiteLLM & MockLLMAdapter"]
    PayGW["💳 Payment Gateway<br/>[PayOS / VNPay Sandbox]<br/>QR Checkout & HMAC-SHA256 Webhook"]
    ExtCal["📅 External Calendar<br/>[Google Calendar OAuth2 & WebCal .ics]<br/>2-Way Sync (freeBusy/syncToken) & 1-Way Feed"]

    Learner -->|"HTTPS (REST + Cookie JWT + 2-Stage SSE)"| SPA
    Admin -->|"HTTPS (Admin Portal /admin/*)"| SPA
    SPA -->|"REST JSON & EventSource SSE"| API
    PayGW -->|"POST Webhook (HMAC-SHA256)"| API
    ExtCal -->|"GET /api/v1/calendar/webcal/{token}.ics"| API

    API -->|"Asyncpg (ACID Transactions + Outbox)"| PG
    API -->|"Redis Streams / Cache / PubSub"| Redis
    Scheduler -->|"Đẩy lịch Cron vào Stream"| Redis
    Redis -->|"XREADGROUP / XACK"| Worker
    Worker -->|"Asyncpg (Idempotent Execution)"| PG

    API -->|"LLMProviderPort (Streaming / Structured JSON)"| LLM
    Worker -->|"LLMProviderPort (AI Review / Judge)"| LLM
    API -->|"PaymentGatewayPort (Create Link)"| PayGW
    Worker -->|"CalendarSyncPort (OAuth2 Free/Busy & Events)"| ExtCal
```

### 5.2 Cấp độ 2: Phân rã Context-First Modular Monolith + Hexagonal Architecture (Backend)
Khác với cách chia theo tầng kỹ thuật ở cấp cao nhất (Layer-First), FocusFlow v3.2 phân rã cấp 1 theo **4 Bounded Contexts nghiệp vụ (`account`, `planning`, `execution`, `evaluation`) + `shared_kernel`**, tích hợp **7 Nhóm Trách nhiệm Logic của FocusFlow Learning Intelligence Harness** vào bên trong cấu trúc **Kiến trúc Lục giác (Hexagonal Architecture / Ports & Adapters)** 4 tầng:

```text
backend/src/
├── main.py                           # FastAPI Entrypoint, Middlewares, Router & Taskiq Registration
├── shared_kernel/                    # Shared Kernel: AI Harness Runtime + Durable Workflow + Outbox (4 bảng)
│   ├── config.py                     # Pydantic Settings (.env)
│   ├── logging.py                    # Structlog JSON + Correlation ID + PII Sanitizer
│   ├── domain/
│   │   ├── base.py                   # Entity, AggregateRoot, ValueObject base classes (UUIDv7)
│   │   ├── events.py                 # DomainEvent base class
│   │   └── exceptions.py             # Base DomainException
│   ├── application/
│   │   ├── uow.py                    # AsyncUnitOfWork Protocol
│   │   ├── event_bus.py              # InProcessEventBus & OutboxPort Protocols
│   │   ├── workflow/                 # DurableWorkflowEngine (workflow_runs, workflow_step_executions)
│   │   ├── harness/                  # Shared AI Harness Runtime: PromptEngine, ContextEngine (5-Layer), ToolRegistry, OutputEngine, ExecutionManager
│   │   └── ports/
│   │       └── llm_provider_port.py  # LLMProviderPort (ModelGateway Output Port)
│   └── infrastructure/
│       ├── database/                 # SQLAlchemy 2.0 AsyncEngine, Base, Outbox SqlAlchemyUoW
│       ├── outbox/                   # OutboxEventORM, ProcessedEventORM, OutboxRelayTask
│       ├── workflow/                 # WorkflowRunORM, WorkflowStepExecutionORM, SqlAlchemyWorkflowRepository
│       ├── redis/                    # Redis client & Streams helper
│       ├── worker/                   # Taskiq RedisStreamBroker & TaskiqScheduler setup
│       └── external_ai/              # GeminiAdapter, LiteLLMAdapter, MockLLMAdapter & PromptSanitizer
├── account/                          # Bounded Context 1: Account, Structured Learner Memory, Availability & Quota (12 bảng)
│   ├── domain/
│   │   ├── models/                   # Rich Aggregates & VOs: User, LearnerProfile, LearnerMemoryItem, LearnerConceptMastery, AvailabilityProfile, CalendarConnection, WebCalToken, AIQuota, AIQuotaReservation, PaymentTransaction
│   │   └── services/                 # Pure Domain Services: HybridAvailabilityRuleEngine, AvailabilityNormalizer, LearnerFeatureAggregator
│   ├── application/                  # UC-01..UC-06, UC-17, UC-18, UC-25, UC-26..UC-28 Use Cases, StructuredMemoryService
│   ├── infrastructure/               # 12 ORM Models, Repositories, PayOSAdapter, LocalMockPaymentAdapter, Argon2/PyJWT/Fernet Adapters
│   ├── presentation/                 # Routers (/auth, /profile, /learner-memory, /availabilities, /billing, /admin/users), Taskiq Tasks (QuotaReservationSweeperTask, LearnerProfileAggregatorTask), deps.py
│   └── public_api.py                 # AvailabilityQueryPort, QuotaFacadePort, LearnerProfileQueryPort, WebCalTokenQueryPort
├── planning/                         # Bounded Context 2: Goal, Knowledge RAG, Roadmap, Milestone & Deterministic Schedule (10 bảng)
│   ├── domain/
│   │   ├── models/                   # Rich Aggregates: Goal, KnowledgeSource, KnowledgeChunk, Roadmap, Milestone, OfficialSchedule, ScheduleProposal, ScheduleBlock, LearningConcept, ConceptPrerequisite
│   │   └── services/                 # Pure Domain Service: RollingHorizonScheduler (Schedule Resilience: Buffer, Cap, Protected, Stability)
│   ├── application/                  # UC-07..UC-12 Use Cases, KnowledgeEngine (SSRF Guard + Hybrid RAG), ValidationGateOrchestrator (3-Tier Gate)
│   ├── infrastructure/               # 10 ORM Models (bao gồm knowledge_chunks với tsvector GIN + pgvector HNSW và schedule_blocks), PedagogicalJudgeAdapter
│   ├── presentation/                 # Routers (/goals, /knowledge, /roadmaps, /schedules), Taskiq Tasks, deps.py
│   └── public_api.py                 # RoadmapScheduleQueryPort & KnowledgeConceptQueryPort
├── execution/                        # Bounded Context 3: Task DAG, Study Session, Daily Check-in, Pomodoro Workspace & Calendar Sync (5 bảng)
│   ├── domain/
│   │   ├── models/                   # Rich Aggregates: Task, TaskDependency, StudySession (kèm checkin_*), SessionTask, StudyNote
│   │   └── services/                 # Pure Domain Services: DagCycleValidator, DeterministicTakeawayGuard
│   ├── application/                  # UC-13..UC-18 Use Cases, Ports (CalendarSyncPort)
│   ├── infrastructure/               # 5 ORM Models (tasks, task_dependencies, study_sessions, session_tasks, study_notes), GoogleCalendarOAuthAdapter, IcsFeedGenerator, LocalCalendarAdapter
│   ├── presentation/                 # Routers (/tasks, /sessions, /notes, /calendar), Taskiq Tasks (AbandonedSessionSweeperTask, CalendarSyncTask), deps.py
│   └── public_api.py                 # StudyExecutionQueryPort
└── evaluation/                       # Bounded Context 4: Pause, Prove Mode, Mistake Intelligence, Weekly Review & Overdue Recovery (4 bảng)
    ├── domain/
    │   ├── models/                   # Rich Aggregates & VOs: PauseRecord, AIReview (kèm user_reflection_payload), ScheduleChangeLog, MilestoneProof (kèm mistake_taxonomy_json), QuantitativeMetrics
    │   └── services/                 # Pure Domain Services: DominoShiftEngine, MistakeIntelligenceAnalyzer
    ├── application/                  # UC-19..UC-25, UC-28 Use Cases, Ports (EmailNotificationPort)
    ├── infrastructure/               # 4 ORM Models (pause_records, ai_reviews, schedule_change_logs, milestone_proofs), SmtpEmailNotificationAdapter
    ├── presentation/                 # Routers (/pauses, /analytics, /reviews, /prove, /adaptation, /admin/monitoring), Taskiq Tasks (OverdueAntiLoopSweeperTask), deps.py
    └── public_api.py                 # EvaluationMetricsQueryPort
```

#### Sự kết hợp hài hòa giữa Rich Aggregate Roots và Pure Domain Services
Để đạt chuẩn DDD học thuật, tầng `domain/` của mỗi Bounded Context kết hợp:
1. **Rich Aggregate Roots & Value Objects (`domain/models/`)**: Tự bảo vệ các bất biến nội tại (local invariants) của thực thể như `TimeSlot` ($\ge 30\text{m}$, `end_day_offset`), `WeeklySchedule`, `AvailabilityProfile`, `Roadmap`, `ScheduleBlock`, `Task`, `StudySession`, `LearnerMemoryItem`, `MilestoneProof`, `PauseRecord`, `AIQuota`.
2. **Pure Domain Services (`domain/services/`)**: Chứa các thuật toán nghiệp vụ tất định phức tạp mà không làm phình to một Entity đơn lẻ:
   - `AvailabilityNormalizer` & `HybridAvailabilityRuleEngine` (`account/domain/services/`): Hợp nhất giờ rảnh thủ công Mode A/B với Google Calendar `freeBusy`/`syncToken` thành `UnifiedAvailabilityModel`, thẩm định trần giờ rảnh Mode A (Hard Ceiling) và khớp khung giờ vị trí thực tế Mode B (Slot-fit & Soft Overflow $\le 30\text{m}$).
   - `RollingHorizonScheduler` (`planning/domain/services/`): Phân bổ tất định `tasks.estimated_minutes` thành các khối `schedule_blocks.scheduled_duration_minutes` trong cửa sổ trượt 7–14 ngày với 5 cơ chế **Schedule Resilience** (`Buffer Time`, `Recovery Window`, `Daily Workload Cap`, `Protected Sessions`, `Schedule Stability`).
   - `DagCycleValidator` (`execution/domain/services/`): Kiểm tra chu trình đồ thị có hướng (DFS/Kahn $O(V+E)$) trên tập `TaskDependency` và `ConceptPrerequisite`.
   - `DominoShiftEngine` (`evaluation/domain/services/`): Giải thuật tất định tịnh tiến các `Task` và `ScheduleBlock` chưa hoàn thành qua các ngày khả dụng tiếp theo (< 50ms) khi tạm dừng/tiếp tục lộ trình (`PauseRecord`) mà không làm tăng `reschedule_count`.

### 5.3 Ma trận Trách nhiệm, Sở hữu Dữ liệu (35 Bảng 3NF/BCNF + `pgvector`) & Giao tiếp Liên Context

| Bounded Context | Trách nhiệm cốt lõi (Single Sentence Responsibility) | Bảng PostgreSQL 16 sở hữu (Tổng: 35 bảng 3NF/BCNF) | Giao diện công khai (`public_api.py`) | Sự kiện phát ra (Outbox Domain Events) |
| :--- | :--- | :--- | :--- | :--- |
| **`shared_kernel`** | Cung cấp hạt nhân kỹ thuật dùng chung: **AI Harness Runtime** (`PromptEngine`, `ContextEngine` 5 tầng, `ModelGateway`, `ToolRegistry`, `OutputEngine`, `ExecutionManager`), **Durable Workflow Engine**, `AsyncUnitOfWork` và Transactional Outbox Relay. | `outbox_events`, `processed_events`, `workflow_runs`, `workflow_step_executions` **(4 bảng)** | `AsyncUnitOfWork`, `DomainEvent`, `LLMProviderPort`, `DurableWorkflowEngine` | — |
| **`account`** | Quản lý định danh, xác thực, **Structured Learner Memory** (4×3) & **Skill Mastery**, cấu hình lịch rảnh Mode A/B + kết nối OAuth Google Calendar, hạn ngạch AI 2 pha, nhật ký token AI và thanh toán nâng cấp gói. | `users`, `learner_profiles`, `learner_memory_items`, `learner_concept_masteries`, `webcal_tokens`, `calendar_connections`, `availabilities`, `availability_slots`, `ai_quotas`, `ai_quota_reservations`, `ai_usage_logs`, `payment_transactions` **(12 bảng)** | `AvailabilityQueryPort` (`UnifiedAvailabilityModel`), `QuotaFacadePort` (Reserve/Commit/Release), `LearnerProfileQueryPort`, `WebCalTokenQueryPort` | `UserUpgradedToPremiumEvent`, `AvailabilityUpdatedEvent`, `LearnerMemoryUpdatedEvent` |
| **`planning`** | Quản lý mục tiêu, **Knowledge Engine (Hybrid RAG `tsvector` + `pgvector`)**, Đồ thị Tri thức (`learning_concepts`), cấu trúc `Roadmap`/`Milestone`, **Deterministic Scheduling Engine (`schedule_blocks`)**, cổng kiểm duyệt AI 3 tầng (`UC-12`) và áp dụng lịch chính thức. | `goals`, `knowledge_sources`, `knowledge_chunks`, `roadmaps`, `milestones`, `official_schedules`, `schedule_proposals`, `schedule_blocks`, `learning_concepts`, `concept_prerequisites` **(10 bảng)** | `RoadmapScheduleQueryPort`, `KnowledgeConceptQueryPort` | `OfficialScheduleAppliedEvent`, `RoadmapPausedEvent`, `ScheduleProposalCreatedEvent` |
| **`execution`** | Quản lý nhiệm vụ (`tasks`), đồ thị phụ thuộc DAG (`DagCycleValidator`), vận hành không gian học tập Pomodoro/Stopwatch & MVS (`UC-14`, `UC-15`), thu thập `Daily Learning Check-in` (`checkin_*`), ghi nhận Heartbeat 60s (`UC-16`) và đồng bộ lịch 2 chiều / WebCal `.ics`. | `tasks`, `task_dependencies`, `study_sessions`, `session_tasks`, `study_notes` **(5 bảng)** | `StudyExecutionQueryPort` (cung cấp thông tin Task/DAG, Takeaway và thống kê phiên học cho lập kế hoạch và đánh giá) | `StudySessionCompletedEvent`, `StudySessionAbandonedEvent`, `ExternalCalendarBusyUpdatedEvent`, `TaskStalledThresholdReachedEvent` |
| **`evaluation`** | Quản lý bảo lưu/tạm dừng lộ trình (`pause_records`), kiểm chứng **Prove Mode 2 tầng & Mistake Intelligence (`milestone_proofs`)**, sinh báo cáo **Weekly Review & Reflection (`ai_reviews`)**, dịch lịch Domino Shift (`UC-22`) và phục hồi quá hạn theo cửa sổ trượt (**Rolling-Horizon Overdue Recovery** — `UC-23`, `UC-24`). | `pause_records`, `ai_reviews`, `schedule_change_logs`, `milestone_proofs` **(4 bảng)** | `EvaluationMetricsQueryPort` | `DominoShiftRequestedEvent`, `AIReviewGeneratedEvent`, `MilestoneProofCompletedEvent`, `OverdueTasksDetectedEvent` |

> [!NOTE]
> **Nguyên tắc Ranh giới Dữ liệu trong PostgreSQL 16 (35 Bảng 3NF/BCNF + `pgvector`):**  
> Toàn bộ 35 bảng nằm trong schema `public` với khóa chính **UUIDv7** và giữ **Single Surrogate Foreign Keys** ở mức DDL vật lý để đảm bảo toàn vẹn tham chiếu (Referential Integrity) khi kiểm định học thuật. Tuy nhiên, ở tầng mã nguồn SQLAlchemy ORM, **nghiêm cấm sử dụng `relationship()` hoặc câu lệnh `JOIN` trực tiếp giữa các bảng thuộc 2 Bounded Context khác nhau**. Mọi nhu cầu đọc dữ liệu liên Context phải gọi qua Query Port trong `public_api.py`, và mọi cập nhật chéo Context phải đi qua Domain Event / Transactional Outbox.

### 5.4 Kiến trúc Frontend Angular 21+ (`frontend/src/app/`)
- **Nền tảng Core:** **Angular 21+** với `standalone: true`, `provideZonelessChangeDetection()` (loại bỏ hoàn toàn `zone.js`) và `ChangeDetectionStrategy.OnPush` trên 100% components.
- **UI & Styling:** **Tailwind CSS v4** kết hợp **PrimeNG v21** (Preset Semantic CSS Variables `var(--p-primary-color)`) + **Lucide Icons**, đạt chuẩn khả năng tiếp cận Lighthouse Accessibility $\ge 90$.
- **State Management & Reactivity:**
  - **Local & Feature State:** Native Angular **Signals** (`signal`, `computed`, `linkedSignal`, `rxResource`) bên trong các `@Injectable` Services (`AuthService`, `WorkspaceSessionService`, `AvailabilityService`).
  - **Streaming & Async:** `HttpClient` + `EventSource` bọc thành RxJS `Observable` trong `AiSseStreamingService` và chuyển đổi sang Signal bằng `toSignal()`, tự động hủy đăng ký qua `takeUntilDestroyed()`.
- **Đồng bộ Hợp đồng API & Kiểm thử:** Sinh tự động `core/api/schema.d.ts` từ OpenAPI 3.1 của FastAPI bằng **`openapi-typescript`**; kiểm thử đơn vị bằng **Vitest** và kiểm thử E2E bằng **Playwright**.
- **9 Feature Modules (`frontend/src/app/features/`):**
  - `auth/` (`UC-01`, `UC-02`): Đăng ký, đăng nhập, quản lý phiên.
  - `dashboard/`: Tổng quan tiến độ hôm nay, mục `Needs Attention` cảnh báo quá hạn và nút `AI Reschedule (Dời lịch hợp lý)`.
  - `planning/` (`UC-06..UC-09`, tương ứng `roadmaps/`): Khởi tạo mục tiêu, duyệt Milestones, sinh & duyệt Schedule Proposal.
  - `workspace/` (`UC-11`, `UC-12`): Không gian học tập trung Pomodoro/Stopwatch, ghi chú `StudyNote`, Heartbeat 60s.
  - `calendar/` (`UC-10`, `UC-13`, tương ứng `schedule/`): Xem lịch học chính thức và đồng bộ lịch ngoại vi Google Calendar OAuth2 / WebCal `.ics`.
  - `tasks/` (`UC-09`, `UC-17`): Quản lý danh sách công việc, đồ thị phụ thuộc DAG và hộp thoại can thiệp `STALLED`.
  - `analytics/` (`UC-14..UC-16`): Biểu đồ thống kê định lượng, đánh giá AI Review định kỳ và bảo lưu/dời lịch lộ trình.
  - `settings/` (`UC-03..UC-05`): Thiết lập thời gian rảnh Mode A/B & hồ sơ năng lực SRL (`UC-03`), nâng cấp gói Premium (`UC-04`) và thanh toán trực tuyến (`UC-05`).
  - `admin/` (`UC-18`, `UC-19`): Cổng quản trị người dùng, hạn ngạch Quota và giám sát telemetry AI.

### 5.5 Kiểm soát Kiến trúc Tự động (Architectural Fitness Functions)
Sử dụng **`import-linter`** trong `backend/pyproject.toml` làm cổng chặn tự động (Quality Gate):
1. **Contract 1 — Context Isolation (`forbidden`)**: Các module `account`, `planning`, `execution`, `evaluation` **cấm import** bất kỳ module con nội bộ nào (`domain`, `application`, `infrastructure`, `presentation`) của nhau; chỉ được phép import `src.<context>.public_api` và `src.shared_kernel`.
2. **Contract 2 — Hexagonal Layer Purity (`layers`)**: Trong từng Bounded Context và `shared_kernel`, chiều phụ thuộc bắt buộc là `presentation -> infrastructure -> application -> domain`. Tầng `domain` hoàn toàn tinh khiết (0 import từ FastAPI, SQLAlchemy, Taskiq, Redis).

---

## 6. Động lực học & Luồng Thực thi (Runtime View)

### 6.1 Quy trình Lập kế hoạch Lộ trình Tự học Thích ứng 4 Bước (4-Step Adaptive Roadmap Planning Architecture — UC-07, UC-08, UC-12)
- **Tác nhân:** Learner $\to$ `Angular 21+ SPA` $\to$ `RoadmapRouter` (`planning`) $\to$ `QuotaFacadePort` (`account`) $\to$ `GenerateProposalUseCase` $\to$ `LLMProviderPort` (`LiteLLM` / `Gemini 3.8 Flash`) $\leftrightarrow$ `KnowledgeToolDispatcher` $\to$ `3-Tier Validation Gate` $\to$ PostgreSQL 16.
- **Mô hình Tự điều hòa Học tập (SRL Zimmerman — Forethought Phase):**
  Quy trình được chuẩn hóa thành **4 bước độc lập, minh bạch và có cổng kiểm soát (Gate)** nhằm đảm bảo an toàn AI (Human-in-the-Loop) và tối ưu hóa trải nghiệm tự học:

  1. **Bước 1 — Mục tiêu & Khảo sát Chẩn đoán Thích ứng (`FR-GOAL-002`):**
     - Người học nhập tiêu đề mục tiêu, mô tả, ngày bắt đầu, ngày đích và lựa chọn trình độ đầu vào (`prior_knowledge_level`: `BEGINNER` | `INTERMEDIATE` | `ADVANCED`).
     - AI phân tích bối cảnh và sinh 2–3 câu hỏi chẩn đoán kết hợp:
       * **Trắc nghiệm chọn nhanh (`question_type: "single_choice"`):** Bắt buộc có mảng `options` chứa 3–4 phương án lựa chọn thực tế để người học bấm chọn ngay bằng 1 click.
       * **Tự luận ngắn (`question_type: "text"`):** Cho phép người học tự do nhập mong muốn cụ thể hoặc sản phẩm đầu ra cá nhân.
     - Hỗ trợ tính năng **Bỏ qua (`Skip`)**: Người học có thể bỏ qua khảo sát để chuyển thẳng sang Bước 2 với ngữ cảnh giả định mặc định.

  2. **Bước 2 — Cột mốc Lộ trình Cấp 1 & Cổng Phê duyệt (`UC-07` / `FR-PLAN-001`):**
     - AI sinh tự động **3 đến 7 Cột mốc kiến thức (`Milestones`)** tăng tiến theo nguyên tắc sư phạm qua luồng Uniform 2-Stage SSE.
     - Người học có thể xem, thêm, sửa tiêu đề, mô tả, thay đổi thứ tự hoặc xóa cột mốc.
     - **Cổng Phê duyệt Bắt buộc (Approval Gate):** Người học bấm *"Phê duyệt Cột mốc"* chuyển trạng thái thành `MilestoneStatus.APPROVED`. Chỉ khi được duyệt, hệ thống mới mở khóa điều hướng sang Bước 3 (`go-to-step-3-btn`).

  3. **Bước 3 — Phân rã Nhiệm vụ theo Cột mốc & Công cụ Nguồn học tập (`FR-PLAN-002`):**
     - Tách biệt hoàn toàn phần xem/sửa cấu trúc nhiệm vụ và tài liệu học tập khỏi khâu xếp lịch vào slot giờ.
     - Kích hoạt **Knowledge Base Tool** `get_learning_resources_and_guidance` ở giai đoạn `TASK_DECOMPOSITION`, tự động tra cứu và đính kèm danh sách tài liệu học tập chuẩn hóa (DOCS, TUTORIAL, VIDEO, BOOK, PRACTICE kèm URL thật từ Knowledge Base).
     - Mỗi nhiệm vụ nguyên tử (30–120 phút) hiển thị đầy đủ: `task_type` (`THEORY`, `PRACTICE`, `REVIEW`, `PROJECT`), `learning_objective` (mục tiêu đầu ra), `completion_criteria` (tiêu chuẩn nghiệm thu) và danh sách liên kết tài liệu tham khảo ngoài.
     - Người học rà soát, chỉnh sửa và bấm *"Chốt danh sách nhiệm vụ & Sang Bước 4: Xếp Thời khóa biểu"* (`confirm-tasks-to-step-4-btn`).

  4. **Bước 4 — Thời khóa biểu SpatioTemporal & Kích hoạt Lịch Chính thức (`UC-08` / `UC-12`):**
     - **SpatioTemporal Allocation Engine:** Phân bổ các nhiệm vụ vào quỹ giờ Mode A (Daily Quota) hoặc các khung giờ cố định Mode B (Fixed Slots) khả dụng.
     - **Cổng Kiểm duyệt 3 Tầng (3-Tier Hybrid Validation Gate — ADR-009):**
       * *Tier 1 (Syntactic & Bounds):* Kiểm tra độ dài nhiệm vụ [30, 120] phút, số lượng cột mốc, schema JSON.
       * *Tier 2 (Deterministic SpatioTemporal & DAG Rules):* `DagCycleValidator` kiểm tra không chu trình; `HybridAvailabilityRuleEngine` kiểm tra không vượt trần ngày và phát hiện Tràn mềm (`Soft Overflow` $\le 30$ phút cho bài cuối ngày).
       * *Tier 3 (Pedagogical LLM Judge):* Đánh giá độ dốc nhận thức, cân bằng Cognitive Load, chấm điểm sư phạm (ngưỡng đạt $\ge 70/100$, Fail-Open $\le 5$s).
     - **Cơ chế Soft Overflow Confirmation:** Khóa nút Apply nếu có tràn mềm cho đến khi người học tích xác nhận (`confirm-soft-overflow-checkbox`).
     - **Kích hoạt Lịch Chính thức (`OfficialSchedule`):** Người học bấm *"Gắn Lịch vào Hệ thống (Apply)"* (`apply-proposal-btn`). Hệ thống thực hiện Merge/Future Shift bảo toàn 100% nhiệm vụ quá khứ theo `OS-03`, chuyển `OfficialSchedule` sang `ACTIVE`, chuyển `Roadmap` sang `ACTIVE`, và hiển thị nút dẫn trực tiếp vào Không gian Học tập `/workspace`.

### 6.2 Luồng Sự kiện Liên Module qua Transactional Outbox & Taskiq Redis Streams
- **Tác nhân:** `StudySessionUseCase` (`execution`) $\to$ `SqlAlchemyUoW` (`outbox_events`) $\to$ `OutboxRelayTask` (Taskiq) $\to$ `RedisStreamBroker` $\to$ `Taskiq Worker` $\to$ `account` & `evaluation`.
- **Cơ chế vận hành:**
  1. Khi người học hoàn thành phiên học (`UC-11`, `UC-12`), trong cùng **1 giao dịch ACID PostgreSQL**, `execution` cập nhật `study_sessions` (`COMPLETED`), `session_tasks`, và ghi sự kiện `StudySessionCompletedEvent` vào bảng **`outbox_events`** (`status = 'PENDING'`).
  2. `OutboxRelayTask` đọc các bản ghi `outbox_events` chưa gửi (sử dụng `FOR UPDATE SKIP LOCKED`), đẩy thông điệp vào **Redis Streams** qua Taskiq `RedisStreamBroker` và đánh dấu `PUBLISHED`.
  3. `Taskiq Worker` tiêu thụ sự kiện qua Consumer Group (`XREADGROUP`), kiểm tra chống trùng lặp bằng cách chèn `(event_id, handler_name)` vào bảng **`processed_events`** trước khi cập nhật `learner_profiles` (trong `account`) và kích hoạt tính toán chỉ số SRL (trong `evaluation`), sau đó gửi `XACK`.

### 6.3 Luồng Tạm dừng Lộ trình (`DominoShiftEngine`), Cảnh báo Email Quá hạn & Tái lập lịch AI Đơn Lộ trình (`UC-16`, `UC-17`)
- **Tác nhân:** `OverdueAntiLoopSweeperTask` (`00:05 UTC+7`) / Learner $\to$ `AdaptationRouter` (`evaluation`) $\to$ `EmailNotificationPort` / `LLMProviderPort` / `DominoShiftEngine` $\to$ `execution` & `schedule_change_logs`.
- **Cơ chế vận hành:**
  1. **Tạm dừng & Tiếp tục Lộ trình (`Pause / Resume` — `UC-16`):** Khi người học chủ động tạm dừng và tiếp tục lộ trình (lưu tại `pause_records` thuộc `evaluation`), `DominoShiftEngine` tính toán quỹ ngày khả dụng tiếp theo dựa trên `AvailabilityQueryPort` và dời các task chưa hoàn thành trong $< 50\text{ms}$ mà không tốn chi phí gọi AI, không tăng `reschedule_count`, đồng thời ghi vết kiểm toán vào bảng **`schedule_change_logs`**.
  2. **Quét Nhiệm vụ Quá hạn & Cảnh báo Email (`Overdue Scanner` lúc `00:05 UTC+7`):** Khi phát hiện các task bị quá hạn (`scheduled_date < CURRENT_DATE` và `status != 'COMPLETED'`), tác vụ nền **KHÔNG tự động thay đổi ngầm `scheduled_date` (does NOT silently mutate `scheduled_date`)**. Thay vào đó, hệ thống gửi **Email Notification** tới địa chỉ email đăng ký của người học (qua `EmailNotificationPort` / `SmtpEmailNotificationAdapter`) và hiển thị các task quá hạn trong mục **`Needs Attention`** kèm nút **"AI Reschedule (Dời lịch hợp lý)"** khi người học đăng nhập vào ứng dụng Web.
  3. **Phục hồi Quá hạn theo Cửa sổ Trượt (Rolling-Horizon Overdue Recovery — `UC-23`, `ADR-009`, `ADR-010`):** Khi người học bấm nút **"AI Reschedule (Dời lịch hợp lý)"** trên một lộ trình có task quá hạn, hệ thống thực thi quy trình 7 bước: xác định các task bị ảnh hưởng trên đồ thị DAG, thu thập nguyên nhân gián đoạn (`disruption_category`) và tín hiệu `Daily Learning Check-in` (`Adaptive Workload`), gọi `AI Harness Runtime` để chọn chiến lược phục hồi sư phạm (`SHIFT_BLOCKS`, `MICRO_TASK_SPLIT`, `SCOPE_REDUCTION`, `REORDER_INDEPENDENT_BRANCHES`, `TEMPORARY_CAPACITY_BOOST`), sau đó dùng **`RollingHorizonScheduler` tất định** để tái phân bổ các `schedule_blocks` trong **cửa sổ trượt 7–14 ngày** (ưu tiên hấp thụ vào khối dự phòng `BUFFER` và bảo toàn các phiên `is_protected = TRUE`, tuyệt đối không chạm tới các lộ trình khác của người dùng). Bản đề xuất `ScheduleProposal(DRAFT, proposal_type='AI_RECOVERY')` **bắt buộc đi qua đầy đủ Cổng Kiểm duyệt 3 Tầng (`UC-12`)** và hiển thị bảng đối chiếu Trước/Sau (**Recovery Proposal Diff**) để người học bấm **Apply**. Khi `reschedule_count >= 3`, hệ thống kích hoạt cơ chế leo thang chống lặp (`STALLED` anti-loop escalation) hoặc **Post-Failure Reset Ritual (`UC-24`)** khi lộ trình ngủ đông `DORMANT >= 7 ngày`.

### 6.4 Luồng Đồng bộ Phiên học Heartbeat 60s & Quét Phiên Treo Taskiq (`UC-11`, `UC-12`, `OS-01`, `OS-07`)
- **Tác nhân:** `WorkspaceSessionService` (Angular 21+) $\to$ `SessionRouter` (`execution`) $\to$ PostgreSQL 16 $\leftrightarrow$ `TaskiqScheduler` (`replicas: 1`) $\leftrightarrow$ `Taskiq Worker`.
- **Cơ chế vận hành:**
  1. Trong phiên học Pomodoro/Stopwatch, Angular SPA gửi Heartbeat mỗi **60 giây** cập nhật trực tiếp `actual_minutes` và `last_heartbeat_at = NOW()` vào bảng `study_sessions` (độ lệch dữ liệu tối đa $\le 60\text{s}$).
  2. Mỗi 60 giây, `TaskiqScheduler` kích hoạt `AbandonedSessionSweeperTask` trên `Taskiq Worker` quét các phiên `IN_PROGRESS` có `last_heartbeat_at < NOW() - INTERVAL '5 minutes'` bằng truy vấn `SELECT ... FOR UPDATE SKIP LOCKED`.
  3. Phiên chưa có Key Takeaway nên đóng ở `CANCELLED`. Áp dụng quy tắc `OS-01`: nếu $\text{actual\_minutes} \ge 0.5 \times \text{planned\_minutes}$, có $\ge 1$ `session_tasks` hoàn tất, hoặc phiên MVS $\ge 10$ phút $\to$ gắn `pending_takeaway = TRUE` để người học bổ sung đúc kết (khi đó phiên thành `PARTIAL_COMPLETED`). Đặt `ended_at = last_heartbeat_at` và phát sự kiện `StudySessionAbandonedEvent`.

---

## 7. Kiến trúc Triển khai (Deployment View)

Hệ thống FocusFlow áp dụng **Mô hình Triển khai Hybrid (Hybrid Deployment Model)** theo **`ADR-006`**, bao gồm **6 Containers** đồng nhất giữa môi trường Local Defense và Cloud UAT:

```
+─────────────────────────────────────────────────────────────────────────────────+
|                         MÔ HÌNH TRIỂN KHAI HYBRID FOCUSFLOW v2.0                |
+────────────────────────────────────────┬────────────────────────────────────────+
|   MÔI TRƯỜNG NỘI BỘ / BẢO VỆ ĐỒ ÁN     |   MÔI TRƯỜNG CLOUD UAT (PRODUCTION)    |
|   (Local Defense Environment)          |   (Public Testing Environment)         |
+────────────────────────────────────────┼────────────────────────────────────────+
| • 100% Container hóa bằng Docker       | • Tên miền hợp nhất: .focusflow.vn     |
|   Compose (6 containers chuẩn):        | • Frontend SPA: Vercel / Cloudflare    |
|   1. frontend (Angular 21+ / Nginx)    |   (app.focusflow.vn)                   |
|   2. backend (FastAPI / Uvicorn ASGI)  | • Backend API: Render / Cloud VPS      |
|   3. worker (Taskiq Worker)            |   (api.focusflow.vn - không sleep)     |
|   4. scheduler (TaskiqScheduler, rep:1)| • Worker & Scheduler: Taskiq Prozesse  |
|   5. postgres (PG 16 + pgvector 35 tbl)|   chạy liên tục 24/7 (`replicas: 1`    |
|   6. redis (Redis 7 AOF + Streams)     |   bắt buộc cho `scheduler`)            |
| • Chạy offline 100% với MockLLMAdapter | • Database & Broker: Managed PG 16     |
|   & LocalMockPaymentAdapter hoặc Ollama|   & Managed Redis 7 (AOF enabled)      |
+────────────────────────────────────────┴────────────────────────────────────────+
```

### 7.1 Cấu hình Mạng, Tài nguyên & Ràng buộc Triển khai
- **Quy tắc Singleton cho Bộ lập lịch (`scheduler`):** Container `scheduler` chạy `TaskiqScheduler` bắt buộc cấu hình **`replicas: 1`** để đảm bảo các tác vụ định kỳ (quét mỗi 60s) chỉ được đẩy vào Redis Streams đúng 1 lần mỗi chu kỳ.
- **Bền vững hóa Redis Broker:** Container `redis` (Redis 7 Alpine) bật chế độ **`appendonly yes` (AOF)** để bảo toàn các sự kiện trong Redis Streams và danh sách Refresh Token khi khởi động lại container.
- **Port Mapping chuẩn:**
  - `frontend`: Cổng `3000` (Nginx phục vụ Angular 21+ SPA tĩnh và reverse proxy)
  - `backend`: Cổng `8000` (Endpoints `/api/v1/*`, OpenAPI `/docs`, Health `/api/health`)
  - `postgres`: Cổng `5432` (Cô lập trong mạng nội bộ `focusflow_net` trên production)
  - `redis`: Cổng `6379` (Bảo vệ bằng mật khẩu `requirepass` trong mạng nội bộ)

---

## 8. Các Khái niệm Xuyên suốt (Cross-cutting Concepts)

### 8.1 Kiến trúc Bảo mật Đa tầng & Quyền riêng tư (`ADR-008`)
1. **Xác thực JWT Hai Token & Refresh Token Rotation:** Sử dụng thư viện **`PyJWT`** ký Access Token (15 phút, lưu trong `HttpOnly`, `Secure`, `SameSite=Lax` Cookie) và Refresh Token (7 ngày, lưu trên Redis kèm cơ chế **Refresh Token Rotation - RTR** và thu hồi toàn bộ Token Family khi phát hiện tái sử dụng bất thường).
2. **Băm Mật khẩu Chuẩn Hiện đại (`NFR-SEC-002`):** Sử dụng **`pwdlib[argon2]`** (thuật toán **Argon2id**) kháng tấn công GPU/ASIC.
3. **Mã hóa Token Ngoại vi & Bảo mật Lịch:**
   - OAuth2 Refresh/Access Token của Google Calendar được mã hóa đối xứng bằng **Fernet (`cryptography` — AES-128-CBC + HMAC-SHA256)** trước khi lưu vào CSDL.
   - Token lịch 1 chiều WebCal (`webcal_tokens`) được sinh ngẫu nhiên 32-byte CSPRNG (`secrets.token_urlsafe(32)`), chỉ lưu bản băm **SHA-256** (`token_hash`) trong PostgreSQL.
4. **Xác thực Webhook Thanh toán:** Mọi thông báo callback từ PayOS / VNPay Sandbox tới `/api/v1/billing/webhook` đều được kiểm tra chữ ký điện tử **`HMAC-SHA256`** trên raw payload và đối chiếu khóa chống trùng lặp `transaction_ref` trong bảng `payment_transactions`.
5. **Nhật ký Cấu trúc & Khử PII (`NFR-SEC-003`, `NFR-SEC-004`):**
   - Toàn hệ thống sử dụng **`structlog`** xuất định dạng JSON kèm `correlation_id` xuyên suốt từ HTTP Request sang Taskiq Worker.
   - Bộ lọc `PII & Secret Sanitizer Processor` tự động che giấu `password`, `token`, `api_key`, `authorization` thành `[REDACTED]` trong log và lọc sạch PII (email, số điện thoại, tên thật) qua `PromptSanitizer` trước khi gửi tới External LLM.

### 8.2 Kiến trúc AI Đa Nhà Cung Cấp (Provider-Agnostic LLM — `ADR-002`, `ADR-009`)
- Tầng Application chỉ phụ thuộc vào giao diện **`LLMProviderPort`** định nghĩa trong `shared_kernel`.
- Tầng Infrastructure cài đặt mẫu **Strategy / Factory** sử dụng **`LiteLLM` / OpenAI-Compatible SDK**, cho phép chuyển đổi linh hoạt giữa **Google Gemini, OpenAI (GPT-4o), Anthropic Claude, hoặc Local Ollama** chỉ bằng biến môi trường (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_BASE`) trong `.env`.
- Cung cấp **`MockLLMAdapter`** trả về dữ liệu mẫu tất định (deterministic streaming response) phục vụ kiểm thử tự động CI/CD và kịch bản bảo vệ đồ án khi mất kết nối Internet.

### 8.3 Quản trị Hạn ngạch AI 2 Pha ACID & Cổng Thanh toán (`ADR-005`, `ADR-007`)
- **2-Phase ACID Quota Reservation:** Ngăn chặn hoàn toàn lỗi trừ oan lượt gọi AI khi mạng đứt hoặc race condition khi người dùng mở nhiều tab nhờ sự phối hợp giữa bảng `ai_quotas` (khóa dòng `SELECT ... FOR UPDATE`) và bảng **`ai_quota_reservations`** (khởi tạo ở trạng thái **`'RESERVED'`** với TTL **`120 seconds (2 minutes)`** $\to$ `'COMMITTED'` / `'RELEASED'` / `'EXPIRED'`).
- **Giám sát Token & Chi phí (`UC-19`):** Mọi lời gọi LLM đều được ghi nhận số lượng `prompt_tokens`, `completion_tokens`, `latency_ms`, `model_name` và trạng thái vào bảng **`ai_usage_logs`** để Admin theo dõi trên Dashboard giám sát.
- **Nâng cấp Gói Cước (`UC-05`):** Tích hợp qua `PaymentGatewayPort` với 2 adapter: `PayOSAdapter` / `VNPaySandboxAdapter` (tạo mã VietQR và nhận Webhook `HMAC-SHA256`) và `LocalMockPaymentAdapter` (môi trường giả lập kích hoạt nâng cấp tức thời khi demo offline).

### 8.4 Danh mục Tác vụ Nền & Định kỳ (Taskiq Worker & Scheduler Catalog — `ADR-004`)
Hệ thống vận hành **6 tác vụ nền và định kỳ** thông qua `TaskiqScheduler` (`replicas: 1`) và `Taskiq Worker` trên nền **Redis Streams (`RedisStreamBroker`)**:

| Tên Task (Taskiq) | Bounded Context | Chu kỳ / Kích hoạt | Trách nhiệm & Cơ chế An toàn Đồng thời |
| :--- | :--- | :--- | :--- |
| **`OutboxRelayTask`** | `shared_kernel` | Định kỳ mỗi **5–10 giây** (hoặc trigger tức thời) | Quét bảng `outbox_events` (`status = 'PENDING'`) với `FOR UPDATE SKIP LOCKED`, đẩy sự kiện vào Redis Streams và cập nhật `PUBLISHED`. |
| **`AbandonedSessionSweeperTask`** | `execution` | Định kỳ mỗi **60 giây** | Quét các phiên `study_sessions` (`IN_PROGRESS`) mất heartbeat $> 5$ phút (`OS-07`), đóng ở `CANCELLED` và gắn `pending_takeaway` nếu đạt `OS-01`, với `FOR UPDATE SKIP LOCKED`. |
| **`QuotaReservationSweeperTask`** | `account` | Định kỳ mỗi **60 giây** | Thu hồi các bản ghi `ai_quota_reservations` bị treo ở trạng thái **`'RESERVED'`** quá hạn TTL **`120 seconds (2 minutes)`** (`expires_at < NOW()`), chuyển sang `'EXPIRED'` và hoàn trả `reserved_calls` về `ai_quotas`. |
| **`OverdueAntiLoopSweeperTask`** (`Overdue Scanner`) | `evaluation` | Định kỳ mỗi ngày (**00:05 UTC+7**) | Quét các `tasks` quá hạn (`scheduled_date < CURRENT_DATE` và `status != 'COMPLETED'`). **Không tự động sửa ngầm `scheduled_date`**; gửi Email Notification qua `EmailNotificationPort` (SMTP Adapter) tới email người dùng và đẩy cảnh báo vào mục `Needs Attention` trên Web kèm nút **"AI Reschedule (Dời lịch hợp lý)"** (`UC-23`: thực thi Rolling-Horizon Overdue Recovery trong cửa sổ trượt 7–14 ngày, đi qua đủ 3 tầng `UC-12`, tăng `reschedule_count`, chạm ngưỡng `>= 3` sẽ chuyển sang `STALLED` — `ADR-010`). |
| **`LearnerProfileAggregatorTask`** | `account` | Event-driven (từ Outbox) & Hàng tuần (**Chủ Nhật 23:55**) | Lắng nghe `StudySessionCompletedEvent` / `MilestoneProofCompletedEvent`, cập nhật `learner_profiles`, `learner_memory_items` (4×3) và `learner_concept_masteries`, đồng thời kích hoạt sinh `ai_reviews`. |
| **`CalendarSyncTask`** | `execution` | Event-driven & Định kỳ mỗi **15 phút** | Đồng bộ 2 chiều có kiểm soát với Google Calendar qua `CalendarSyncPort` (kéo `freeBusy` + `syncToken` và đẩy các khối `schedule_blocks` của `OfficialSchedule`). |

---

## 9. Các Quyết định Kiến trúc Cốt lõi (Architecture Decisions - ADRs)

Dự án FocusFlow quản trị kiến trúc thông qua **10 bản ghi quyết định kiến trúc (ADR-001 đến ADR-010)** chuẩn MADR tại thư mục [`docs/decisions/`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions):

| Mã ADR | Tài liệu Liên kết | Tiêu đề Quyết định | Tóm tắt Quyết định & Luận cứ Kỹ thuật |
| :--- | :--- | :--- | :--- |
| **ADR-001** | [`ADR-001-architectural-style.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-001-architectural-style.md) | Phong cách Kiến trúc: Context-First Modular Monolith, Hexagonal & Shared AI Harness | Phân rã hệ thống thành 4 Bounded Contexts (`account`, `planning`, `execution`, `evaluation`) + `shared_kernel` (chứa **1 AI Harness Runtime dùng chung**); tách biệt `Roadmap` $\neq$ `Schedule` $\neq$ `Learner Model`; kiểm soát tự động bằng `import-linter`. |
| **ADR-002** | [`ADR-002-backend-tech-stack.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-002-backend-tech-stack.md) | Ngăn xếp Backend & Model Gateway | Sử dụng **Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 Async (`asyncpg`)**. Trừu tượng hóa LLM qua `LLMProviderPort` (`GeminiAdapter` cho `gemini-2.5-flash`/`pro` & `text-embedding-004` + `LiteLLMAdapter` + `MockLLMAdapter`). |
| **ADR-003** | [`ADR-003-frontend-tech-stack.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-003-frontend-tech-stack.md) | Ngăn xếp Frontend Hiện đại | Sử dụng **Angular 21+ (Zoneless, Standalone, `OnPush`, Signals / `rxResource`) + Tailwind CSS v4 + PrimeNG v21 + Lucide Icons**. Đồng bộ contract bằng `openapi-typescript`, kiểm thử với Vitest & Playwright. |
| **ADR-004** | [`ADR-004-worker-and-scheduled-jobs.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-004-worker-and-scheduled-jobs.md) | Điều phối Workflow Bền vững, Tác vụ Nền & Đưa tin Đáng tin cậy | Lưu trạng thái bền vững của 5 workflow trong PostgreSQL (`workflow_runs`, `workflow_step_executions`); sử dụng **Taskiq + Redis 7 Streams (`RedisStreamBroker`) + `TaskiqScheduler` (`replicas: 1`)** làm trình thực thi nền kết hợp **Transactional Outbox (`outbox_events`)** và **Idempotent Consumer (`processed_events`)**. |
| **ADR-005** | [`ADR-005-ai-streaming-protocol.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-005-ai-streaming-protocol.md) | Giao thức Streaming AI, Pause/Resume & Quản trị Quota 2 Pha | Áp dụng **Uniform 2-Stage SSE** (`POST` khởi tạo/giữ chỗ $\to$ `GET` `EventSource` stream) hỗ trợ `PAUSED_WAITING_USER` cho phỏng vấn chẩn đoán kết hợp **2-Phase ACID Quota Reservation** (`ai_quotas` + `ai_quota_reservations`) và Hard Timeout 60s. |
| **ADR-006** | [`ADR-006-deployment-strategy.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-006-deployment-strategy.md) | Chiến lược Triển khai Hybrid 6 Containers | Đồng bộ 6 containers (`frontend`, `backend`, `worker`, `scheduler` với `replicas: 1`, `postgres`, `redis` bật AOF) trên Docker Compose Local và Cloud PaaS. |
| **ADR-007** | [`ADR-007-database-schema-and-persistence.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-007-database-schema-and-persistence.md) | Thiết kế CSDL Quan hệ 35 Bảng 3NF/BCNF, `pgvector` & Toàn vẹn ACID | Chuẩn hóa **35 bảng vật lý 3NF/BCNF** trên PostgreSQL 16 + **`pgvector` (`vector(768)` HNSW + `tsvector` GIN)**, khóa chính **UUIDv7**, tách `schedule_blocks` khỏi `tasks`, tách `AI Execution Run` khỏi `Learning Event`; cấm ORM JOIN chéo Context. |
| **ADR-008** | [`ADR-008-security-architecture-and-tokens.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-008-security-architecture-and-tokens.md) | Kiến trúc Bảo mật Đa tầng & Quản lý Token | Xác thực `PyJWT` (`HttpOnly` Cookie) + Redis Refresh Token Rotation, băm mật khẩu `pwdlib[argon2]`, mã hóa OAuth token bằng **Fernet**, xác thực Webhook **`HMAC-SHA256`**, băm WebCal **SHA-256**, **SSRF Guard** và bọc `<untrusted_knowledge_context>`. |
| **ADR-009** | [`ADR-009-ai-constraint-validation-and-evaluation-harness.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-009-ai-constraint-validation-and-evaluation-harness.md) | Lập lịch Tất định, Cổng Kiểm duyệt 3 Tầng & Bộ Đánh giá AI | Tách biệt AI Reasoning và **Deterministic Scheduling Engine** (`RollingHorizonScheduler` + 5 cơ chế `Schedule Resilience`); kiểm duyệt qua 3 tầng (`Pydantic v2` $\to$ `Domain Rules` $\to$ `PedagogicalJudgeAdapter`) và đánh giá bằng **10 Workflow Metrics trên Golden Dataset**. |
| **ADR-010** | [`ADR-010-learner-profile-memory-and-anti-loop.md`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions/ADR-010-learner-profile-memory-and-anti-loop.md) | Hệ thống Structured Learner Memory 4×3, Skill Mastery & Chống lặp Quá hạn | Duy trì `learner_profiles`, `learner_memory_items` (4 Categories $\times$ 3 Epistemic Levels) và `learner_concept_masteries` xuyên suốt nhiều Roadmap; kết hợp Domino Shift (`UC-22`), Rolling-Horizon Recovery (`UC-23`), Anti-Loop `STALLED` và Post-Failure Reset Ritual (`UC-24`). |

---

## 10. Yêu cầu Chất lượng (Quality Requirements)

Hệ thống được ánh xạ chặt chẽ theo tiêu chuẩn chất lượng **ISO/IEC 25010:2023**:

| Thuộc tính Chất lượng (ISO 25010) | Chỉ số Định lượng (SRS v1.2 & ASR) | Giải pháp Kiến trúc & Fitness Function |
| :--- | :--- | :--- |
| **Performance Efficiency** | API CRUD latency $\le 250\text{ms}$ (P95); AI SSE TTFT $\le 2.5\text{s}$; Hard Timeout $60\text{s}$ (`NFR-PERF-001..002`, `ASR-03`) | FastAPI + SQLAlchemy 2.0 `asyncpg`, B-Tree Partial Indexes trên UUIDv7, Uniform 2-Stage SSE, Angular 21+ Zoneless Signals. |
| **Modularity & Maintainability** | 0 vi phạm phụ thuộc giữa 4 Bounded Contexts; 100% Domain Layer thuần Python (`ASR-01`) | Context-First Modular Monolith + Hexagonal Architecture; kiểm chứng tự động qua **`import-linter`** (`forbidden` & `layers` contracts). |
| **Reliability & Fault Tolerance** | 0% race condition Quota; 0% mất sự kiện liên module; độ lệch phiên học khi mất mạng $\le 60\text{s}$ (`ASR-02`, `ASR-05`) | 2-Phase ACID Quota (`SELECT ... FOR UPDATE`), Transactional Outbox (`outbox_events`) + Idempotent (`processed_events`) qua Taskiq Redis Streams, Heartbeat 60s. |
| **Functional Correctness (AI Safety)** | Chặn 100% lịch trình AI vi phạm trần Mode A/B hoặc chứa chu trình DAG (`ASR-04`) | 3-Tier Hybrid Validation Gate (`Pydantic v2` + `HybridAvailabilityRuleEngine` + `DagCycleValidator` + `PedagogicalJudgeAdapter`). |
| **Security & Privacy** | 0 rò rỉ secret/PII; chống chiếm quyền phiên và giả mạo Webhook (`NFR-SEC-001..004`) | `PyJWT` HttpOnly Cookie + Redis RTR, `pwdlib[argon2]`, Fernet encryption, `HMAC-SHA256` Webhook, SHA-256 WebCal, `structlog` PII Sanitizer. |
| **Usability & Accessibility** | Điểm SUS $\ge 80/100$; Điểm Lighthouse Accessibility $\ge 90$ (`KPI 5`, `NFR-UX-001..002`) | Angular 21+ OnPush, PrimeNG v21 Semantic Preset + Tailwind CSS v4 + Lucide Icons, hỗ trợ đầy đủ điều hướng bàn phím và ARIA. |
| **Portability & Adaptability** | Chuyển đổi nhà cung cấp LLM hoặc chạy demo offline trong $< 1$ phút chỉ qua `.env` (`ASR-06`) | `LLMProviderPort` (`LiteLLM` + `MockLLMAdapter`), `PaymentGatewayPort` (`LocalMockPaymentAdapter`), `CalendarSyncPort` (`LocalCalendarAdapter`). |

---

## 11. Rủi ro & Nợ Kỹ thuật (Risks and Technical Debt)

| Mã Rủi ro | Mô tả Vấn đề | Tác động Tiềm ẩn | Chiến lược Giảm thiểu & Khắc phục (Đã thiết kế trong v2.0) |
| :--- | :--- | :--- | :--- |
| **RSK-01** | Độ trễ biến thiên hoặc gián đoạn mạng tới dịch vụ LLM đám mây. | Vượt quá thời gian chờ hoặc lỗi kết nối khi bảo vệ khóa luận. | Thiết lập Hard Timeout 60s, Exponential Backoff + Jitter; hiển thị tiến trình qua 2-Stage SSE; hỗ trợ chuyển sang Local Ollama hoặc `MockLLMAdapter` qua `.env` và lập kế hoạch thủ công (`FR-PLAN-004`). |
| **RSK-02** | Trùng lặp tác vụ định kỳ nếu mở rộng nhiều instance Scheduler. | Quét phiên học hoặc đẩy sự kiện trùng lặp gây tranh chấp khóa DB. | Cố định cấu hình `replicas: 1` cho container `scheduler` (`TaskiqScheduler`) và sử dụng `SELECT ... FOR UPDATE SKIP LOCKED` kèm bảng `processed_events` tại tất cả các Taskiq Workers. |
| **RSK-03** | Sự kiện Outbox bị tích tụ nếu Redis tạm thời mất kết nối. | Trễ cập nhật hồ sơ `learner_profiles` sau khi kết thúc phiên học. | Bảng `outbox_events` lưu bền vững trong PostgreSQL 16 với chỉ mục partial index `WHERE status = 'PENDING'`; khi Redis phục hồi, `OutboxRelayTask` tự động vét sạch hàng đợi mà không mất dữ liệu. |
| **RSK-04** | Suy thoái ranh giới module khi lập trình viên import trực tiếp ORM hoặc Entity của Context khác. | Phá vỡ cấu trúc Modular Monolith, gây phụ thuộc vòng. | Tích hợp cứng **`import-linter`** vào quy trình kiểm thử (`lint-imports`) chặn đứng mọi lệnh import vượt qua `public_api.py`. |

---

## 12. Thuật ngữ Chuẩn hóa (Glossary)

| Thuật ngữ | Khái niệm & Ranh giới Kỹ thuật trong Hệ thống FocusFlow |
| :--- | :--- |
| **Bounded Context** | Ranh giới ngữ nghĩa cô lập một miền nghiệp vụ trong Modular Monolith (`account`, `planning`, `execution`, `evaluation`). |
| **Shared Kernel (`shared_kernel`)** | Hạt nhân kỹ thuật dùng chung chứa Base Aggregate, `AsyncUnitOfWork`, Transactional Outbox, Taskiq Broker và `LLMProviderPort`. |
| **Goal & Roadmap** | `Goal` là mục tiêu học tập đầu vào; `Roadmap` là lộ trình tổng thể gồm các `Milestone` (Cấp 1) và `Task` (Cấp 2) liên kết theo đồ thị có hướng không chu trình (DAG). |
| **Schedule Proposal, Official Schedule & Schedule Block** | `ScheduleProposal` là bản nháp lịch học (`DRAFT`); `OfficialSchedule` là lịch học chính thức đã qua 3-Tier Validation Gate (`UC-12`) khi người học bấm "Apply"; `ScheduleBlock` (`schedule_blocks`) là các khối thời gian biểu chi tiết (`scheduled_duration_minutes`, `STUDY`/`BUFFER`/`REVISION`/`RECOVERY`) tách biệt với nỗ lực ước tính `tasks.estimated_minutes`. |
| **Hybrid Availability & Unified Availability Model** | Mô hình thời gian rảnh hợp nhất kết hợp cấu hình thủ công (**Mode A** theo tổng quỹ giờ/ngày; **Mode B** theo khung giờ cố định `availability_slots`) với khoảng bận Google Calendar (`freeBusy`/`syncToken`) qua `AvailabilityNormalizer`. |
| **2-Phase ACID Quota Reservation** | Cơ chế quản lý hạn ngạch AI 2 pha (`Reserve` vào bảng `ai_quota_reservations` trước khi stream SSE $\to$ `Commit` khi hoàn tất hoặc `Release` khi lỗi/timeout). |
| **3-Tier Hybrid Validation Gate** | Cổng kiểm duyệt đầu ra AI 3 tầng (`UC-12`): Pydantic Schema (Tier 1) $\to$ Pure Domain Rule Engines (`HybridAvailabilityRuleEngine`, `DagCycleValidator`, `RollingHorizonScheduler`) (Tier 2) $\to$ Pedagogical LLM Judge (Tier 3). |
| **Transactional Outbox & Durable Workflows** | `outbox_events` / `processed_events` đảm bảo đưa tin sự kiện liên Context; `workflow_runs` / `workflow_step_executions` lưu trạng thái bền vững của 5 quy trình AI để hỗ trợ Pause/Resume và phục hồi lỗi. |
| **Domino Shift, Rolling-Horizon Recovery & Anti-Loop** | **Domino Shift** (`DominoShiftEngine`, `UC-22`) là giải thuật tất định dời lịch khi tạm dừng/tiếp tục lộ trình không tăng `reschedule_count`; **Rolling-Horizon Overdue Recovery** (`UC-23`) phục hồi lịch trễ trong cửa sổ trượt 7–14 ngày qua cổng 3 tầng (`UC-12`), chuyển sang `STALLED` khi `reschedule_count >= 3` hoặc kích hoạt **Post-Failure Reset Ritual** (`UC-24`) khi `DORMANT >= 7 ngày`. |
| **Structured Learner Memory (4×3)** | Hệ thống bộ nhớ người học cấu trúc hóa (`learner_memory_items` + `learner_concept_masteries`) gồm 4 danh mục (`PROFILE`, `BEHAVIORAL`, `KNOWLEDGE`, `INTERACTION`) $\times$ 3 tầng nhận thức (`EXPLICIT`, `OBSERVED`, `INFERRED`) phục vụ cá nhân hóa xuyên suốt nhiều Roadmap. |
| **Zimmerman SRL & 6-Step Intelligence Loop** | Sự kết hợp giữa 3 pha Tự điều chỉnh Học tập của Zimmerman (*Forethought*, *Performance*, *Self-Reflection*) và Vòng lặp 6 bước (*Understand → Plan → Schedule → Adapt → Learn → Improve*). |

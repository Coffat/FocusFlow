# FocusFlow — Mô hình Kiến trúc C4 & Biểu đồ Thành phần (C4 Model & Component Diagrams)
## Phiên bản: v3.2 — Chuẩn Mô hình Hóa C4 Toàn diện (FocusFlow Learning Intelligence Harness & 35 Bảng 3NF/BCNF)
**Dự án:** FocusFlow Learning Intelligence Harness — Hệ thống Lập kế hoạch & Quản lý Học tập Thích ứng Tích hợp AI (*An adaptive AI-powered learning management system*)  
**Tiêu chuẩn thiết kế:** Simon Brown C4 Model Specification, ISO/IEC/IEEE 42010, UML 2.5.1, Domain-Driven Design (DDD)  
**Căn cứ đánh giá học thuật:** Khung Rubric Đồ án Tốt nghiệp CNTT — Tiêu chí TC2.1 & TC2.3 (Mức 5)  
**Tài liệu liên kết nguồn:**
- Đặc tả SRS v1.3 (28 Use Cases): [`docs/srs/srs.md`](file:///Users/vuthang/Documents/FocusFlow/docs/srs/srs.md)
- Kiến trúc chuyên sâu AI Harness: [`docs/architecture/ai-learning-intelligence-harness.md`](file:///Users/vuthang/Documents/FocusFlow/docs/architecture/ai-learning-intelligence-harness.md)
- Kiến trúc tổng thể arc42 v3.2: [`docs/architecture/system-architecture.md`](file:///Users/vuthang/Documents/FocusFlow/docs/architecture/system-architecture.md)
- Sơ đồ ca sử dụng: [`docs/uml/use-cases/UC_Master.drawio`](file:///Users/vuthang/Documents/FocusFlow/docs/uml/use-cases/UC_Master.drawio), [`docs/uml/use-case-specifications.md`](file:///Users/vuthang/Documents/FocusFlow/docs/uml/use-case-specifications.md)
- Biểu đồ lớp (Domain Model & DCD): [`docs/uml/class-diagrams.md`](file:///Users/vuthang/Documents/FocusFlow/docs/uml/class-diagrams.md)
- Thiết kế CSDL vật lý (35 bảng 3NF/BCNF + `pgvector`): [`docs/database/schema.dbml`](file:///Users/vuthang/Documents/FocusFlow/docs/database/schema.dbml), [`docs/database/database-schema-design.md`](file:///Users/vuthang/Documents/FocusFlow/docs/database/database-schema-design.md), [`docs/database/schema.sql`](file:///Users/vuthang/Documents/FocusFlow/docs/database/schema.sql), [`docs/database/data-dictionary.md`](file:///Users/vuthang/Documents/FocusFlow/docs/database/data-dictionary.md)
- Các quyết định kiến trúc: [`docs/decisions/`](file:///Users/vuthang/Documents/FocusFlow/docs/decisions) (`ADR-001` đến `ADR-010`)

---

## MỤC LỤC
1. [Nguyên tắc Phân tầng & Kiểm soát Ranh giới (Boundary Rules)](#1-nguyên-tắc-phân-tầng--kiểm-soát-ranh-giới-boundary-rules)
2. [C4 Level 1: Biểu đồ Bối cảnh Hệ thống (System Context Diagram)](#2-c4-level-1-biểu-đồ-bối-cảnh-hệ-thống-system-context-diagram)
3. [C4 Level 2: Biểu đồ Vùng chứa (Container Diagram)](#3-c4-level-2-biểu-đồ-vùng-chứa-container-diagram)
4. [C4 Level 3: Biểu đồ Thành phần Backend Modular Monolith (Backend Component Diagram)](#4-c4-level-3-biểu-đồ-thành-phần-backend-modular-monolith-backend-component-diagram)
5. [C4 Level 3: Biểu đồ Thành phần Web Frontend Angular 21+ (Frontend Component Diagram)](#5-c4-level-3-biểu-đồ-thành-phần-web-frontend-angular-21-frontend-component-diagram)
6. [C4 Level 3: Biểu đồ Thành phần Taskiq Worker & Taskiq Scheduler (Worker Component Diagram)](#6-c4-level-3-biểu-đồ-thành-phần-taskiq-worker--taskiq-scheduler-worker-component-diagram)
7. [Bảng Đặc tả Trách nhiệm & Hợp đồng Thành phần (Component Catalog)](#7-bảng-đặc-tả-trách-nhiệm--hợp-đồng-thành-phần-component-catalog)
8. [Kiểm toán Tính nhất quán & Kiểm soát Kiến trúc Tự động (Architecture Audit)](#8-kiểm-toán-tính-nhất-quán--kiểm-soát-kiến-trúc-tự-động-architecture-audit)

---

## 1. Nguyên tắc Phân tầng & Kiểm soát Ranh giới (Boundary Rules)

Để tránh rò rỉ mức trừu tượng (Abstraction Leaks) và bảo vệ tiêu chuẩn học thuật của đồ án, mô hình C4 v2.0 của FocusFlow tuân thủ nghiêm ngặt các quy tắc sau:

1. **Không trộn lẫn Abstraction Level:**
   - **Level 1 (System Context):** Chứa 2 Actor con người (`Learner`, `Administrator`), Hệ thống `FocusFlow Learning Intelligence Harness` tổng thể và các Hệ thống ngoại vi (`External LLM Provider`, `Payment Gateway`, `External Calendar Application`, `Email Notification Service`).
   - **Level 2 (Container):** Phân rã thành **6 Containers** thực thi độc lập (`Angular 21+ SPA`, `FastAPI Backend`, `Taskiq Worker`, `Taskiq Scheduler (replicas: 1)`, `PostgreSQL 16 + pgvector (35 tables)`, `Redis 7 (AOF + Streams)`).
   - **Level 3 (Component):** Đi sâu vào bên trong từng Container cốt lõi (`FastAPI Backend`, `Angular 21+ SPA`, `Taskiq Worker & Scheduler`) để mô hình hóa các Bounded Contexts, `Shared AI Harness Runtime` và Components.
2. **Tuân thủ Context-First Modular Monolith + Hexagonal Architecture (`ADR-001`):**
   - Backend chia cấp 1 thành **4 Bounded Contexts** (`account`, `planning`, `execution`, `evaluation`) và **`shared_kernel`** (nơi đặt **1 AI Harness Runtime dùng chung** và **Durable Workflow Engine**).
   - Các Bounded Context **không được import trực tiếp** vào bên trong (`domain`, `application`, `infrastructure`, `presentation`) của nhau; mọi truy vấn đồng bộ liên Context bắt buộc đi qua **`public_api.py`** và mọi phản ứng bất đồng bộ đi qua **Transactional Outbox (`outbox_events`)**.
   - Trong mỗi Bounded Context, chiều phụ thuộc tuân thủ tuyệt đối: `presentation` $\to$ `infrastructure` $\to$ `application` $\to$ `domain`. Toàn bộ quy tắc này được kiểm chứng tự động bằng **`import-linter`**.
3. **Đồng bộ 1:1 với 35 Bảng 3NF/BCNF + `pgvector` & 28 Use Cases (`SRS v1.3`):**
   - Mọi thành phần đều truy vết chính xác tới 28 Use Cases (`UC-01` đến `UC-28`), tách biệt rạch ròi 3 thực thể cốt lõi (`Roadmap` $\neq$ `Schedule` $\neq$ `Learner Model`) và 35 bảng vật lý trong `docs/database/schema.sql`.

---

## 2. C4 Level 1: Biểu đồ Bối cảnh Hệ thống (System Context Diagram)

Biểu đồ bối cảnh hệ thống mô tả cách FocusFlow kết nối với **8 Tác nhân & Hệ thống Ngoại vi (`ACT-00`..`ACT-07`)** theo đúng đặc tả `SRS v1.4` (trong đó `Learner (ACT-02)` và `Administrator (ACT-03)` kế thừa `Registered User (ACT-01)`; `Guest (ACT-00)` nằm ngoài phân cấp này và chỉ đăng ký tài khoản — `UC-01`):

```mermaid
flowchart TD
    subgraph Users["Tác nhân Con người (Primary Actors: ACT-00..ACT-03)"]
        Learner["👤 Learner / Người học (ACT-02, kế thừa ACT-01) & Guest (ACT-00)<br/>[Person]<br/>Sinh viên, người tự ôn thi, người chuyển ngành cần lộ trình học thích ứng Zimmerman SRL (UC-01..UC-25)"]
        Admin["🛡️ Administrator / Quản trị viên (ACT-03, kế thừa ACT-01)<br/>[Person]<br/>Quản trị tài khoản, đối soát thanh toán, cấu hình hạn ngạch AI và giám sát hệ thống (UC-02, UC-06, UC-26..UC-28)"]
    end

    subgraph Boundary["Ranh giới Nền tảng FocusFlow"]
        FocusFlowSystem["🎯 FocusFlow Learning Intelligence Harness<br/>[Software System]<br/>Hệ thống Lập kế hoạch & Quản lý Học tập Thích ứng Tích hợp AI:<br/>1 AI Harness Runtime dùng chung, Hybrid RAG (pgvector), Deterministic Scheduling & Structured Learner Memory"]
    end

    subgraph ExternalServices["Hệ thống Dịch vụ Ngoại vi (Secondary Actors: ACT-04..ACT-07)"]
        LLMProvider["🤖 External LLM Provider (ACT-04)<br/>[External AI System]<br/>Google Gemini (gemini-2.5-flash / pro + text-embedding-004)<br/>(Giao tiếp qua GeminiAdapter / LiteLLMAdapter & MockLLMAdapter)"]
        PaymentGW["💳 Payment Gateway (ACT-05)<br/>[External Financial System]<br/>PayOS / VNPay Sandbox & LocalMockPaymentAdapter<br/>(Thanh toán VietQR & Webhook HMAC-SHA256)"]
        CalendarApps["📅 External Calendar Service (ACT-06)<br/>[External Calendar System]<br/>Google Calendar (Đồng bộ 2 chiều OAuth2 freeBusy & syncToken)<br/>& Apple/Outlook Calendar (Đồng bộ 1 chiều WebCal .ics SHA-256)"]
        EmailSvc["📧 Email Notification Service (ACT-07)<br/>[External Messaging System]<br/>SMTP / Transactional Email (Khôi phục mật khẩu & Cảnh báo task quá hạn 00:05)"]
    end

    Learner -->|"HTTPS: Thiết lập mục tiêu/tài liệu, duyệt Roadmap & Schedule, học Pomodoro/MVS, Prove Mode, Weekly Review"| FocusFlowSystem
    Admin -->|"HTTPS: Quản lý người dùng, đối soát giao dịch, giám sát token & độ trễ AI"| FocusFlowSystem
    FocusFlowSystem -->|"HTTPS / LLMProviderPort: Gửi 5-Layer Context đã làm sạch, nhận Structured JSON, SSE stream & Embeddings"| LLMProvider
    FocusFlowSystem -->|"HTTPS / PaymentGatewayPort: Tạo liên kết thanh toán & đối soát nâng cấp gói Premium"| PaymentGW
    PaymentGW -->|"HTTPS POST Webhook (HMAC-SHA256): Thông báo kết quả giao dịch bất đồng bộ"| FocusFlowSystem
    FocusFlowSystem <-->|"HTTPS / CalendarSyncPort: Đồng bộ 2 chiều OAuth2 (kéo freeBusy/syncToken & đẩy schedule_blocks)"| CalendarApps
    CalendarApps -->|"HTTPS GET: Kéo lịch học 1 chiều qua /api/v1/calendar/webcal/{token}.ics (RFC 5545)"| FocusFlowSystem
    FocusFlowSystem -->|"SMTP/HTTPS / EmailNotificationPort: Gửi email cảnh báo task quá hạn"| EmailSvc
```

---

## 3. C4 Level 2: Biểu đồ Vùng chứa (Container Diagram)

Biểu đồ vùng chứa phân rã hệ thống FocusFlow thành **6 Vùng chứa (Containers)**, khớp 1:1 với cấu trúc triển khai Docker Compose và Cloud PaaS (`ADR-006`):

```mermaid
flowchart TB
    LearnerActor["👤 Learner<br/>[Person]"]
    AdminActor["🛡️ Administrator<br/>[Person]"]
    LLMProvider["🤖 External LLM Provider<br/>[Gemini 2.5 Flash/Pro + Embeddings]"]
    PaymentGW["💳 Payment Gateway<br/>[PayOS / VNPay Sandbox]"]
    ExtCalActor["📅 External Calendar<br/>[Google OAuth2 & WebCal .ics]"]

    subgraph Containers["Hạ tầng 6 Vùng chứa FocusFlow (Docker Compose / Cloud Deployment)"]
        SPA["💻 Angular 21+ SPA<br/>[Container: TypeScript, Tailwind CSS v4, PrimeNG v21, Nginx]<br/>Zoneless Change Detection, Standalone OnPush Components, Signals / rxResource, Lucide Icons<br/>Port: 3000 / 80"]
        
        BackendAPI["⚙️ FastAPI Backend<br/>[Container: Python 3.12, FastAPI, SQLAlchemy 2.0 Async, Uvicorn]<br/>Context-First Modular Monolith (account, planning, execution, evaluation + shared_kernel AI Harness)<br/>Port: 8000"]
        
        TaskiqWorker["⚡ Taskiq Worker<br/>[Container: Python 3.12, Taskiq, taskiq-fastapi, asyncpg]<br/>Thực thi bất đồng bộ: Outbox Relay, Durable Workflow Runner, Learner Memory Aggregation, Calendar Sync, Sweeps"]
        
        TaskiqScheduler["⏰ Taskiq Scheduler (replicas: 1)<br/>[Container: Python 3.12, TaskiqScheduler Singleton]<br/>Kích hoạt lịch định kỳ mỗi 60s/hàng ngày vào Redis Streams (không chạy trùng lặp)"]
        
        PostgresDB[("🐘 PostgreSQL 16 + pgvector (35 tables)<br/>[Container: PostgreSQL 16 Alpine + pgvector]<br/>35 bảng chuẩn 3NF/BCNF, UUIDv7, Hybrid RAG (tsvector + vector(768)), Durable Workflows & Outbox<br/>Port: 5432")]
        
        RedisStore[("🔴 Redis 7 (AOF + Streams)<br/>[Container: Redis 7 Alpine - appendonly yes]<br/>RedisStreamBroker (XREADGROUP/XACK), Refresh Token Rotation, Rate Limit, SSE Pub/Sub<br/>Port: 6379")]
    end

    LearnerActor -->|"HTTPS (REST + Cookie JWT + 2-Stage SSE)"| SPA
    AdminActor -->|"HTTPS (Admin Portal /admin/*)"| SPA
    SPA -->|"REST JSON & EventSource SSE (/api/v1/*)"| BackendAPI
    PaymentGW -->|"POST /api/v1/billing/webhook (HMAC-SHA256)"| BackendAPI
    ExtCalActor -->|"GET /api/v1/calendar/webcal/{token}.ics"| BackendAPI

    BackendAPI -->|"SQLAlchemy 2.0 asyncpg (ACID + Outbox)"| PostgresDB
    BackendAPI -->|"Redis Streams / RTR / Cache"| RedisStore
    
    TaskiqScheduler -->|"Đẩy lịch Cron vào Redis Stream"| RedisStore
    RedisStore -->|"XREADGROUP / XACK (Consumer Group)"| TaskiqWorker
    TaskiqWorker -->|"SQLAlchemy 2.0 asyncpg (Idempotent Execution)"| PostgresDB

    BackendAPI -->|"LLMProviderPort (SSE Stream / Structured JSON)"| LLMProvider
    TaskiqWorker -->|"LLMProviderPort (AI Review / Judge)"| LLMProvider
    BackendAPI -->|"PaymentGatewayPort (Checkout Link)"| PaymentGW
    TaskiqWorker -->|"CalendarSyncPort (Google Calendar OAuth2)"| ExtCalActor
```

---

## 4. C4 Level 3: Biểu đồ Thành phần Backend Modular Monolith (Backend Component Diagram)

Biểu đồ dưới đây thể hiện kiến trúc bên trong **FastAPI Backend Container** theo mô hình **Context-First Modular Monolith + Hexagonal Architecture** (`backend/src/{shared_kernel,account,planning,execution,evaluation}`):

```mermaid
flowchart TB
    Client["💻 Angular 21+ SPA / Webhook / WebCal Client"]

    subgraph BackendContainer["FastAPI Backend Container (backend/src/)"]
        
        subgraph AccountBC["Bounded Context 1: account (src/account/ - 12 Tables)"]
            AccPres["Presentation: AuthRouter, ProfileRouter, LearnerMemoryRouter, AvailabilityRouter, BillingRouter, AdminUserRouter"]
            AccApp["Application: AuthUC, StructuredMemoryService, AvailabilityUC, QuotaService, BillingUpgradeUC, AdminUserUC"]
            AccDom["Domain: User, LearnerProfile, LearnerMemoryItem, LearnerConceptMastery, AvailabilityProfile, CalendarConnection, WebCalToken, AIQuota, AIQuotaReservation<br/>+ Pure Services: HybridAvailabilityRuleEngine, AvailabilityNormalizer, LearnerFeatureAggregator"]
            AccInfra["Infrastructure: 12 ORM Models (users, learner_profiles, learner_memory_items, learner_concept_masteries, availabilities...), PayOSAdapter, LocalMockPaymentAdapter, Argon2/PyJWT/Fernet"]
            AccAPI["public_api.py: AvailabilityQueryPort, QuotaFacadePort, LearnerProfileQueryPort, WebCalTokenQueryPort"]
        end

        subgraph PlanningBC["Bounded Context 2: planning (src/planning/ - 10 Tables)"]
            PlanPres["Presentation: GoalRouter, KnowledgeRouter, RoadmapRouter, ScheduleRouter"]
            PlanApp["Application: PlanCreationWorkflowUC, KnowledgeEngine (SSRF + Hybrid RAG), ScheduleGenerationWorkflowUC, ValidationGateOrchestrator, ApplyScheduleUC"]
            PlanDom["Domain: Goal, KnowledgeSource, KnowledgeChunk, Roadmap, Milestone, OfficialSchedule, ScheduleProposal, ScheduleBlock, LearningConcept, ConceptPrerequisite<br/>+ Pure Service: RollingHorizonScheduler"]
            PlanInfra["Infrastructure: 10 ORM Models (goals, knowledge_sources, knowledge_chunks [tsvector+pgvector], roadmaps, milestones, official_schedules, schedule_proposals, schedule_blocks...), PedagogicalJudgeAdapter"]
            PlanAPI["public_api.py: RoadmapScheduleQueryPort, KnowledgeConceptQueryPort"]
        end

        subgraph ExecutionBC["Bounded Context 3: execution (src/execution/ - 5 Tables)"]
            ExecPres["Presentation: TaskRouter, SessionRouter, NoteRouter, CalendarRouter"]
            ExecApp["Application: TaskUC, StudySessionUC (kèm Daily Check-in), HeartbeatUC, StudyNoteUC, CalendarSyncUC"]
            ExecDom["Domain: Task, TaskDependency, StudySession, SessionTask, StudyNote<br/>+ Pure Services: DagCycleValidator, DeterministicTakeawayGuard"]
            ExecInfra["Infrastructure: 5 ORM Models (tasks, task_dependencies, study_sessions, session_tasks, study_notes), GoogleCalendarOAuthAdapter, IcsFeedGenerator"]
            ExecAPI["public_api.py: StudyExecutionQueryPort"]
        end

        subgraph EvaluationBC["Bounded Context 4: evaluation (src/evaluation/ - 4 Tables)"]
            EvalPres["Presentation: PauseRouter, AnalyticsRouter, ReviewRouter, ProveModeRouter, AdaptationRouter, AdminMonitoringRouter"]
            EvalApp["Application: PauseRoadmapUC, AnalyticsUC, WeeklyReviewWorkflowUC, ProveMilestoneUC, DominoShiftUC, OverdueRecoveryWorkflowUC, AdminMonitoringUC"]
            EvalDom["Domain: PauseRecord, AIReview, ScheduleChangeLog, MilestoneProof, QuantitativeMetrics<br/>+ Pure Services: DominoShiftEngine, MistakeIntelligenceAnalyzer"]
            EvalInfra["Infrastructure: 4 ORM Models (pause_records, ai_reviews, schedule_change_logs, milestone_proofs), SmtpEmailNotificationAdapter"]
            EvalAPI["public_api.py: EvaluationMetricsQueryPort"]
        end

        subgraph SharedKernel["Shared Kernel & AI Harness Runtime (src/shared_kernel/ - 4 Tables)"]
            SKUoW["AsyncUnitOfWork & SqlAlchemyUoW<br/>(Quản lý Transaction ACID & ghi tự động outbox_events)"]
            SKWorkflow["DurableWorkflowEngine<br/>(2 ORM Models: workflow_runs, workflow_step_executions)"]
            SKHarness["Shared AI Harness Runtime<br/>(PromptEngine, 5-Layer ContextEngine, ToolRegistry, OutputEngine, ExecutionManager)"]
            SKOutbox["OutboxRelay & IdempotentConsumer<br/>(2 ORM Models: outbox_events, processed_events)"]
            SKLLM["ModelGateway (LLMProviderPort) + GeminiAdapter, LiteLLMAdapter & MockLLMAdapter<br/>(gemini-2.5-flash/pro + text-embedding-004 + PromptSanitizer)"]
            SKLog["Structlog JSON Logger + PII Sanitizer + Security Middlewares"]
        end
    end

    PG[("🐘 PostgreSQL 16 + pgvector (35 Bảng 3NF/BCNF)")]
    Redis[("🔴 Redis 7 (Streams & Token Store)")]
    ExtLLM["🤖 External LLM Provider"]
    ExtPay["💳 PayOS / VNPay Sandbox"]

    Client --> SKLog
    SKLog --> AccPres & PlanPres & ExecPres & EvalPres

    AccPres --> AccApp --> AccDom
    AccApp --> AccInfra
    PlanPres --> PlanApp --> PlanDom
    PlanApp --> PlanInfra
    ExecPres --> ExecApp --> ExecDom
    ExecApp --> ExecInfra
    EvalPres --> EvalApp --> EvalDom
    EvalApp --> EvalInfra

    %% Cross-context read queries strictly via public_api.py
    PlanApp -.->|"Đọc lịch rảnh & Giữ chỗ Quota"| AccAPI
    ExecApp -.->|"Đọc thông tin Task/Schedule"| PlanAPI
    EvalApp -.->|"Đọc thống kê phiên & lịch rảnh"| ExecAPI & AccAPI

    %% Shared Kernel usage
    AccApp & PlanApp & ExecApp & EvalApp --> SKUoW
    PlanApp & EvalApp --> SKLLM
    SKLLM --> ExtLLM
    AccInfra --> ExtPay
    SKUoW & AccInfra & PlanInfra & ExecInfra & EvalInfra --> PG
    SKOutbox --> Redis
```

### Quy tắc Kiến trúc Nội bộ Backend (Hexagonal & DDD):
- **Trong mỗi Bounded Context (`account`, `planning`, `execution`, `evaluation`)**:
  - `domain/models/`: Chứa các **Rich Aggregate Roots** và **Value Objects** (`AvailabilityProfile`, `WeeklySchedule`, `TimeSlot`, `Roadmap`, `Task`, `StudySession`, `AIReview`) tự bảo vệ bất biến cục bộ.
  - `domain/services/`: Chứa các **Pure Domain Services** (`HybridAvailabilityRuleEngine`, `DagCycleValidator`, `DominoShiftEngine`) thực thi các giải thuật nghiệp vụ tất định phức tạp mà không phụ thuộc vào cơ sở dữ liệu hay thư viện ngoài.
  - `infrastructure/`: Chứa các SQLAlchemy 2.0 ORM Models và Repositories. Ví dụ: `SqlAlchemyAvailabilityRepository` chịu trách nhiệm chuyển đổi giữa Value Object `WeeklySchedule`/`TimeSlot` trong bộ nhớ và bảng chuẩn hóa 3NF/BCNF `availability_slots` trong PostgreSQL 16.
  - `public_api.py`: Điểm tiếp xúc duy nhất để các Bounded Context khác truy vấn dữ liệu đồng bộ (Read-only DTOs), ngăn chặn hoàn toàn việc JOIN ORM chéo Context.

---

## 5. C4 Level 3: Biểu đồ Thành phần Web Frontend Angular 21+ (Frontend Component Diagram)

Biểu đồ dưới đây mô tả cấu trúc bên trong **Angular 21+ SPA Container** tại `frontend/src/app/`, sử dụng **Zoneless Signals, PrimeNG v21, Tailwind CSS v4, Lucide Icons** và **9 Feature Modules**:

```mermaid
flowchart TB
    subgraph FeatureModules["9 Feature Modules (frontend/src/app/features/ - Standalone + OnPush)"]
        AuthFeat["1. auth<br/>[/login, /register]<br/>Đăng nhập, đăng ký, khôi phục phiên"]
        DashFeat["2. dashboard<br/>[/dashboard]<br/>Tổng quan tiến độ hôm nay, chuỗi ngày học, nhắc việc SRL"]
        RoadmapFeat["3. roadmaps<br/>[/roadmaps/*]<br/>Khởi tạo mục tiêu, duyệt Milestones/Tasks qua 2-Stage SSE"]
        WorkspaceFeat["4. workspace<br/>[/workspace/:sessionId]<br/>Không gian học Pomodoro/Stopwatch, Checklist, Ghi chú Cornell"]
        ScheduleFeat["5. schedule<br/>[/schedule]<br/>Thời khóa biểu tuần/tháng, Preview bản nháp, Quick Drawer dời lịch"]
        TasksFeat["6. tasks<br/>[/tasks]<br/>Quản lý Backlog, đồ thị phụ thuộc DAG, cảnh báo quá hạn"]
        AnalyticsFeat["7. analytics<br/>[/analytics]<br/>Biểu đồ Adherence, Velocity, nhận xét AI Review hàng tuần"]
        SettingsFeat["8. settings<br/>[/settings]<br/>Cấu hình Availability Mode A/B, Hồ sơ SRL, Google Calendar & WebCal, Billing"]
        AdminFeat["9. admin (AdminPages)<br/>[/admin/users, /admin/monitoring]<br/>Quản trị người dùng, hạn ngạch Quota, giám sát chi phí & độ trễ AI (UC-18, UC-19)"]
    end

    subgraph CoreServices["Core Services & Reactive Signal State (frontend/src/app/core/)"]
        AuthService["AuthService & authInterceptor<br/>[Angular Signals + HttpInterceptorFn]<br/>Quản lý currentUser signal, Role Guard, tự động xoay vòng Refresh Token khi 401"]
        WorkspaceService["WorkspaceSessionService<br/>[Angular Signals + RxJS timer]<br/>Bộ đếm Pomodoro/Stopwatch Zoneless, lưu nháp tự động & gửi Heartbeat 60s"]
        AiSseService["AiSseStreamingService<br/>[POST Init + EventSource -> toSignal()]<br/>Điều phối Uniform 2-Stage SSE streaming, hiển thị tiến trình sinh lộ trình AI"]
        AvailService["AvailabilityService & Feature Services<br/>[Signals + rxResource]<br/>Quản lý trạng thái lịch rảnh Mode A/B, Roadmaps, Tasks, Analytics"]
        OpenApiSchema["Typed API Client (openapi-typescript)<br/>[core/api/schema.d.ts]<br/>Đồng bộ kiểu tĩnh 100% với OpenAPI 3.1 của FastAPI Backend"]
    end

    subgraph SharedUI["UI & Styling Layer (frontend/src/app/shared/ui/)"]
        PrimeTailwind["PrimeNG v21 + Tailwind CSS v4 + Lucide Icons<br/>[Semantic Design Tokens var(--p-primary-color)]<br/>Accessible Dialog, Drawer, Timeline, Charts, Toast (Lighthouse A11y >= 90)"]
    end

    AuthFeat --> AuthService & PrimeTailwind
    DashFeat & TasksFeat & AnalyticsFeat --> AvailService & PrimeTailwind
    RoadmapFeat --> AiSseService & AvailService & PrimeTailwind
    WorkspaceFeat --> WorkspaceService & PrimeTailwind
    ScheduleFeat & SettingsFeat --> AvailService & PrimeTailwind
    AdminFeat --> AvailService & AuthService & PrimeTailwind

    AuthService & WorkspaceService & AiSseService & AvailService --> OpenApiSchema
```

---

## 6. C4 Level 3: Biểu đồ Thành phần Taskiq Worker & Taskiq Scheduler (Worker Component Diagram)

Biểu đồ dưới đây mô tả cấu trúc bên trong **Taskiq Scheduler (`replicas: 1`)** và **Taskiq Worker Container**, vận hành hoàn toàn trên nền tảng bất đồng bộ thuần `async/await` kết hợp **Redis 7 Streams**:

```mermaid
flowchart LR
    subgraph SchedulerContainer["Taskiq Scheduler Container (replicas: 1)"]
        SchedulerDaemon["TaskiqScheduler<br/>[Singleton Cron/Interval Trigger]<br/>Đảm bảo chỉ có duy nhất 1 instance phát lịch định kỳ"]
    end

    subgraph RedisStreams["Redis 7 (AOF Enabled)"]
        StreamBroker[("RedisStreamBroker<br/>[Consumer Group: XREADGROUP / XACK]<br/>Hàng đợi sự kiện & tác vụ nền bền vững")]
    end

    subgraph WorkerContainer["Taskiq Worker Container (taskiq-fastapi + asyncpg)"]
        IdempotentMW["IdempotentTaskMiddleware<br/>[Deduplication Guard]<br/>Kiểm tra & ghi nhận (event_id, handler) vào bảng processed_events"]
        
        OutboxTask["1. OutboxRelayTask<br/>[shared_kernel - Mỗi 5-10s]<br/>Quét outbox_events (PENDING) bằng FOR UPDATE SKIP LOCKED & đẩy vào Stream"]
        SessionSweepTask["2. AbandonedSessionSweeperTask<br/>[execution - Mỗi 60s]<br/>Quét study_sessions mất heartbeat > 5m (OS-07), đóng CANCELLED, gắn pending_takeaway theo OS-01"]
        QuotaSweepTask["3. QuotaReservationSweeperTask<br/>[account - Mỗi 60s]<br/>Thu hồi ai_quota_reservations (RESERVED) quá hạn TTL 120s (expires_at < NOW()), hoàn trả Quota"]
        OverdueSweepTask["4. OverdueAntiLoopSweeperTask<br/>[evaluation - 00:05 UTC+7 hàng ngày]<br/>Quét tasks quá hạn (không tự sửa scheduled_date), gửi Email Notification & hiển thị Needs Attention + nút AI Reschedule"]
        ProfileAggTask["5. LearnerProfileAggregatorTask<br/>[account - Event-driven & Hàng tuần]<br/>Cập nhật learner_profiles (Velocity, Adherence) & kích hoạt sinh ai_reviews"]
        CalSyncTask["6. CalendarSyncTask<br/>[execution - Event-driven & Mỗi 15m]<br/>Đồng bộ 2 chiều Google Calendar OAuth2 qua CalendarSyncPort"]
    end

    subgraph PGStore["PostgreSQL 16 + pgvector (35 Bảng 3NF/BCNF)"]
        OutboxTables[("outbox_events, processed_events,<br/>workflow_runs, workflow_step_executions")]
        DomainTables[("study_sessions, ai_quotas, ai_quota_reservations,<br/>tasks, schedule_blocks, learner_profiles,<br/>learner_memory_items, learner_concept_masteries, ai_reviews")]
    end

    SchedulerDaemon -->|"Đẩy lịch kích hoạt định kỳ"| StreamBroker
    StreamBroker -->|"XREADGROUP"| IdempotentMW
    IdempotentMW --> OutboxTask & SessionSweepTask & QuotaSweepTask & OverdueSweepTask & ProfileAggTask & CalSyncTask

    OutboxTask <-->|"Đọc PENDING / Đánh dấu PUBLISHED"| OutboxTables
    OutboxTask -->|"Phát Domain Events"| StreamBroker
    IdempotentMW <-->|"Chống xử lý trùng lặp"| OutboxTables

    SessionSweepTask & QuotaSweepTask & OverdueSweepTask & ProfileAggTask & CalSyncTask -->|"SQLAlchemy 2.0 asyncpg (ACID)"| DomainTables
```

---

## 7. Bảng Đặc tả Trách nhiệm & Hợp đồng Thành phần (Component Catalog)

### 7.1 Danh mục Thành phần Backend Modular Monolith (`backend/src/`)

| Tên Thành phần (Component) | Bounded Context | Tầng (Layer) | Trách nhiệm duy nhất (Single Responsibility) | Giao diện Cung cấp / Cổng (Port) | Phụ thuộc (Dependencies) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`AsyncUnitOfWork` / `SqlAlchemyUoW`** | `shared_kernel` | Application / Infrastructure | Quản lý giao dịch ACID `asyncpg` và tự động lưu các Domain Events phát sinh từ Aggregate Roots vào bảng `outbox_events` trong cùng 1 transaction. | `AsyncUnitOfWork` Protocol | PostgreSQL 16 (`outbox_events`) |
| **`DurableWorkflowEngine`** | `shared_kernel` | Application / Infrastructure | Quản lý trạng thái bền vững (`workflow_runs`, `workflow_step_executions`) cho 5 workflow cốt lõi, hỗ trợ tạm dừng `PAUSED_WAITING_USER` và phục hồi từ bước dở dang. | `WorkflowEnginePort` | PostgreSQL 16 (`workflow_runs`, `workflow_step_executions`) |
| **`Shared AI Harness Runtime`** (`PromptEngine`, `ContextEngine`, `ToolRegistry`, `OutputEngine`, `ExecutionManager`) | `shared_kernel` | Application | Lắp ghép ngữ cảnh 5 tầng theo hướng Hermes, quản lý versioned prompt, công cụ đọc có hợp đồng, kiểm soát timeout/retry/2-Phase Quota và ép kiểu đầu ra Pydantic v2. | `AIHarnessRuntime` | `LLMProviderPort`, `QuotaFacadePort` |
| **`GeminiAdapter`, `LiteLLMAdapter` & `MockLLMAdapter`** | `shared_kernel` | Infrastructure | Cài đặt `LLMProviderPort` (`ModelGateway`) kết nối chuẩn hóa với `gemini-2.5-flash`/`pro`, `text-embedding-004` và chế độ giả lập offline tất định. | `LLMProviderPort` | Google GenAI / `LiteLLM` SDK, `PromptSanitizer` |
| **`AvailabilityNormalizer` & `HybridAvailabilityRuleEngine`** | `account` | Domain (`services/`) | Hợp nhất cấu hình Mode A/B với Google Calendar `freeBusy`/`syncToken` thành `UnifiedAvailabilityModel`; thẩm định trần giờ Mode A và khung giờ Mode B. | `normalize_availability()`, `validate_daily_ceiling()` | Thuần Python (`AvailabilityProfile`, `WeeklySchedule`, `TimeSlot`) |
| **`StructuredMemoryService` & `LearnerFeatureAggregator`** | `account` | Domain / Application | Tổng hợp JSON Feature tinh gọn (< 600 tokens) và quản lý bộ nhớ 4 danh mục $\times$ 3 tầng nhận thức (`learner_memory_items`) cùng `learner_concept_masteries`. | `LearnerProfileQueryPort` | `learner_profiles`, `learner_memory_items`, `learner_concept_masteries` |
| **`QuotaService` & `QuotaFacade`** | `account` | Application / `public_api.py` | Thực thi giữ chỗ hạn ngạch 2 pha ACID (`Reserve` $\to$ `Commit` / `Release`) với `SELECT ... FOR UPDATE` và ghi nhận `ai_usage_logs`. | `QuotaFacadePort` | `ai_quotas`, `ai_quota_reservations`, `ai_usage_logs` |
| **`PayOSAdapter` & `LocalMockPaymentAdapter`** | `account` | Infrastructure | Tạo phiên thanh toán VietQR, xác thực Webhook chữ ký `HMAC-SHA256` và hỗ trợ nâng cấp gói giả lập khi demo offline. | `PaymentGatewayPort` | PayOS/VNPay API, `payment_transactions` |
| **`KnowledgeEngine` & `HybridKnowledgeRetriever`** | `planning` | Application / Infrastructure | Kiểm tra SSRF, bóc tách PDF/DOCX/TXT/URL, cắt chunk kèm provenance, bọc `<untrusted_knowledge_context>` và truy xuất lai `tsvector` GIN + `pgvector` HNSW. | `KnowledgeConceptQueryPort` | `knowledge_sources`, `knowledge_chunks`, `learning_concepts` |
| **`RollingHorizonScheduler`** | `planning` | Domain (`services/`) | Phân bổ tất định `tasks.estimated_minutes` thành các khối `schedule_blocks.scheduled_duration_minutes` trong cửa sổ trượt 7–14 ngày với 5 cơ chế `Schedule Resilience`. | `ScheduleOptimizerPort` | Thuần Python (`OfficialSchedule`, `ScheduleBlock`) |
| **`DagCycleValidator`** | `execution` | Domain (`services/`) | Kiểm tra đồ thị có hướng không chu trình (DAG) bằng thuật toán DFS/Kahn $O(V+E)$ trên danh sách `TaskDependency` và `ConceptPrerequisite`. | `validate_no_cycles()` | Thuần Python (`Task`, `TaskDependency`) |
| **`ValidationGateOrchestrator`** | `planning` | Application | Điều phối cổng kiểm duyệt 3 tầng (`UC-12`): Tier 1 (Pydantic Schema) & Tier 2 (`DagCycleValidator`, `HybridAvailabilityRuleEngine`, `RollingHorizonScheduler`) là 2 cổng chặn cứng; Tier 3 (`PedagogicalJudgeAdapter`) là cổng tư vấn mềm ($\le 10\text{s}$ timeout, Fail-Open). | `validate_and_refine_proposal()` | `StudyExecutionQueryPort`, `AvailabilityQueryPort`, `LLMProviderPort` |
| **`StudySessionUseCase` & `HeartbeatUseCase`** | `execution` | Application | Quản lý vòng đời phiên học Pomodoro/Stopwatch & MVS, thu thập `Daily Learning Check-in` (`checkin_*`), ghi nhận Heartbeat mỗi 60s và phát `StudySessionCompletedEvent`. | `SessionInputPort` | `tasks`, `task_dependencies`, `study_sessions`, `session_tasks`, `study_notes`, `AsyncUnitOfWork` |
| **`GoogleCalendarOAuthAdapter` & `IcsFeedGenerator`** | `execution` | Infrastructure | Đồng bộ lịch 2 chiều có kiểm soát qua Google OAuth2 (`freeBusy`, `syncToken`, `schedule_blocks.external_calendar_event_id`) và xuất luồng `.ics` chuẩn RFC 5545. | `CalendarSyncPort` | Google Calendar API, `WebCalTokenQueryPort` |
| **`DominoShiftEngine`, `OverdueRecoveryWorkflowUC` & `ProveMilestoneUC`** | `evaluation` | Domain / Application | Quản lý bảo lưu (`pause_records`), giải thuật Domino Shift (< 50ms), phục hồi quá hạn theo cửa sổ trượt 7–14 ngày qua cổng 3 tầng (`UC-12`, `UC-23`), kiểm chứng Prove Mode 2 tầng & phân loại `Mistake Taxonomy` (`UC-20`). | `calculate_domino_shift()`, `recover_overdue_schedule()`, `prove_milestone()` | `pause_records`, `ai_reviews`, `schedule_change_logs`, `milestone_proofs`, `EmailNotificationPort` |
| **`AdminUserRouter` & `AdminMonitoringRouter`** | `account` & `evaluation` | Presentation | Cung cấp API quản trị người dùng, hạn ngạch Quota, đối soát giao dịch (`UC-26`, `UC-27`) và bảng điều khiển giám sát chi phí/độ trễ token AI (`UC-28`). | `/api/v1/admin/users/*`, `/api/v1/admin/monitoring/*` | RBAC Guard (`role == 'ADMIN'`), `ai_usage_logs` |

### 7.2 Danh mục Thành phần Frontend Angular 21+ (`frontend/src/app/`)

| Tên Thành phần (Component / Service) | Phân lớp Frontend | Trách nhiệm duy nhất (Single Responsibility) | Công nghệ & Cơ chế Phản ứng |
| :--- | :--- | :--- | :--- |
| **`AuthService` & `authInterceptor`** | `core/auth/` | Quản lý trạng thái đăng nhập bằng Signal, bảo vệ route theo Role (`LEARNER` / `ADMIN`) và tự động xoay vòng Refresh Token khi gặp mã 401. | Angular 21+ Signals, `HttpInterceptorFn`, `withCredentials: true` |
| **`WorkspaceSessionService`** | `core/services/` | Điều khiển đồng hồ đếm ngược Pomodoro / Stopwatch trong môi trường Zoneless, lưu nháp ghi chú và gửi Heartbeat định kỳ mỗi 60 giây. | `signal()`, `computed()`, RxJS `interval(60000)`, `takeUntilDestroyed()` |
| **`AiSseStreamingService`** | `core/services/` | Thực thi giao thức Uniform 2-Stage SSE (`POST` giữ chỗ Quota $\to$ `GET` `EventSource`), chuyển đổi luồng chunk JSON thành Signal cập nhật giao diện thời gian thực. | `HttpClient`, `EventSource`, RxJS `Observable` $\to$ `toSignal()` |
| **`AvailabilityService`** | `core/services/` | Quản lý trạng thái cấu hình thời gian rảnh lai (Mode A & Mode B), tính toán tổng giờ tuần tức thời và áp dụng các bộ Preset năng suất. | `signal()`, `computed()`, `rxResource` |
| **`AdminPages` (`features/admin/`)** | `features/admin/` | Giao diện cổng quản trị cho `Administrator`: quản lý người dùng, điều chỉnh Quota (`UC-18`) và biểu đồ giám sát token/độ trễ LLM (`UC-19`). | Standalone `OnPush` Components, PrimeNG v21 Table & Chart, Tailwind v4 |
| **8 Learner Feature Modules** | `features/*` | Bao gồm `auth`, `dashboard`, `roadmaps`, `workspace`, `schedule`, `tasks`, `analytics`, `settings` phục vụ trọn vẹn 17 Use Cases của `Learner`. | Angular 21+ Standalone, PrimeNG v21, Tailwind CSS v4, Lucide Icons |

### 7.3 Danh mục Thành phần Taskiq Worker & Scheduler

| Tên Task Component | Vùng chứa (Container) | Chu kỳ Kích hoạt | Trách nhiệm & Đảm bảo Toàn vẹn (Idempotency) |
| :--- | :--- | :--- | :--- |
| **`OutboxRelayTask`** | Taskiq Worker + Scheduler | Mỗi 5–10 giây | Đọc `outbox_events` (`PENDING`) bằng `FOR UPDATE SKIP LOCKED`, đẩy vào `RedisStreamBroker` và đánh dấu `PUBLISHED`. |
| **`AbandonedSessionSweeperTask`** | Taskiq Worker + Scheduler | Mỗi 60 giây | Quét `study_sessions` (`IN_PROGRESS`) ngừng gửi heartbeat $> 5$ phút (`OS-07`), đóng ở `CANCELLED` và gắn `pending_takeaway` nếu đạt `OS-01`. |
| **`QuotaReservationSweeperTask`** | Taskiq Worker + Scheduler | Mỗi 60 giây | Quét `ai_quota_reservations` ở trạng thái **`'RESERVED'`** đã quá hạn TTL **`120 seconds (2 minutes)`** (`expires_at < NOW()`), chuyển sang `'EXPIRED'` và hoàn trả `reserved_calls` vào `ai_quotas`. |
| **`OverdueAntiLoopSweeperTask`** (`Overdue Scanner`) | Taskiq Worker + Scheduler | Hàng ngày (`00:05 UTC+7`) | Quét các `tasks` quá hạn (`scheduled_date < CURRENT_DATE` và `status != 'COMPLETED'`). **Không tự động sửa ngầm `scheduled_date`**; gửi Email Notification tới email đăng ký của người học (qua `EmailNotificationPort` / SMTP Adapter) và hiển thị các task quá hạn trong mục `Needs Attention` kèm nút **"AI Reschedule (Dời lịch hợp lý)"** (`UC-23`: chạy Rolling-Horizon Overdue Recovery trong cửa sổ trượt 7–14 ngày, đi qua đủ 3 tầng `UC-12`, tăng `reschedule_count` và kích hoạt `STALLED` khi `>= 3` — `ADR-010`). |
| **`LearnerProfileAggregatorTask`** | Taskiq Worker | Event-driven & Chủ Nhật 23:55 | Tiêu thụ `StudySessionCompletedEvent` / `MilestoneProofCompletedEvent` (qua `processed_events`), cập nhật `learner_profiles`, `learner_memory_items` (4×3), `learner_concept_masteries` và kích hoạt sinh báo cáo `ai_reviews`. |
| **`CalendarSyncTask`** | Taskiq Worker + Scheduler | Event-driven & Mỗi 15 phút | Đồng bộ 2 chiều có kiểm soát với Google Calendar OAuth2 (`freeBusy`/`syncToken` & `schedule_blocks`) qua `CalendarSyncPort` (`execution`). |

---

## 8. Kiểm toán Tính nhất quán & Kiểm soát Kiến trúc Tự động (Architecture Audit)

Bảng đối soát kiểm toán xác nhận mô hình C4 v3.2 đồng bộ tuyệt đối với toàn bộ hồ sơ thiết kế của đồ án:

| Tiêu chuẩn Kiểm toán | Kết quả | Bằng chứng Kỹ thuật & Cơ chế Bảo vệ |
| :--- | :--- | :--- |
| **Đồng bộ 8 Tác nhân & Hệ thống Ngoại vi (`ACT-00`..`ACT-07` — C4 Level 1)** | ✅ Đạt 100% | Khớp 1:1 với `SRS v1.4` (`28 Use Cases`): **8 Tác nhân (`ACT-00`..`ACT-07`)** gồm `Guest (ACT-00)`, `Registered User (ACT-01 — abstract)`, `Learner (ACT-02)`, `Administrator (ACT-03)`, `External LLM Provider (ACT-04)`, `Payment Gateway (ACT-05)`, `External Calendar Service (ACT-06)`, `Email Notification Service (ACT-07)`. Các thành phần `TaskiqScheduler`, `TaskiqWorker`, `Redis`, `PostgreSQL`, và `Shared AI Harness` là các C4 Containers/Components nội bộ nằm hoàn toàn bên trong FocusFlow System Boundary (không biểu diễn làm Use Case Actor). |
| **Đồng bộ 6 Vùng chứa Thực thi (C4 Level 2)** | ✅ Đạt 100% | Khớp 1:1 với `docker-compose.yml` và `ADR-006`: `Angular 21+ SPA`, `FastAPI Backend`, `Taskiq Worker`, `Taskiq Scheduler (replicas: 1)`, `PostgreSQL 16 + pgvector`, `Redis 7 (AOF + Streams)`. |
| **Cô lập 4 Bounded Contexts, Shared AI Harness & Hexagonal Purity (C4 Level 3)** | ✅ Đạt 100% | Khóa chặt tự động bằng 2 hợp đồng **`import-linter`** (`forbidden` cross-context internal imports & `layers` dependency direction) trong `backend/pyproject.toml`. |
| **Đồng nhất với 35 Bảng 3NF/BCNF + `pgvector` (`ADR-007`)** | ✅ Đạt 100% | Phân bổ chính xác quyền sở hữu 35 bảng vật lý (`account`: 12, `planning`: 10, `execution`: 5, `evaluation`: 4, `shared_kernel`: 4); cấm ORM JOIN chéo Context. |
| **Đồng nhất Ngăn xếp Frontend Angular 21+ (`ADR-003`)** | ✅ Đạt 100% | Chuẩn hóa trên Angular 21+ Zoneless Signals, Tailwind CSS v4, PrimeNG v21, Lucide Icons, `openapi-typescript`, Vitest/Playwright và đủ 9 Feature Modules. |
| **Đồng nhất Công nghệ Bất đồng bộ, Durable Workflow & Sự kiện** | ✅ Đạt 100% | Sử dụng xuyên suốt **Durable Workflow State (`workflow_runs`, `workflow_step_executions`) + Taskiq + Redis 7 Streams (`RedisStreamBroker`) + `TaskiqScheduler` (`replicas: 1`)** kết hợp **Transactional Outbox (`outbox_events` & `processed_events`)**. |

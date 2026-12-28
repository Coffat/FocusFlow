# FocusFlow

**FocusFlow Learning Intelligence Harness — An adaptive AI-powered learning management system**

Hệ thống quản lý và điều phối học tập cá nhân hóa: AI giúp chia mục tiêu thành lộ trình, thuật toán tất định xếp lịch theo quỹ giờ rảnh thật, và người học luôn là người duyệt trước khi lịch thay đổi.

[![Quality](https://github.com/Coffat/FocusFlow/actions/workflows/quality.yml/badge.svg)](https://github.com/Coffat/FocusFlow/actions/workflows/quality.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-21-DD0031?logo=angular&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16_+_pgvector-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)

**Bản chạy thử:** <https://focusflow.coftech.dev>

---

## Mục lục

- [Vấn đề và cách tiếp cận](#vấn-đề-và-cách-tiếp-cận)
- [Tính năng chính](#tính-năng-chính)
- [Kiến trúc](#kiến-trúc)
- [Công nghệ](#công-nghệ)
- [Khởi chạy nhanh](#khởi-chạy-nhanh)
- [Phát triển và kiểm thử](#phát-triển-và-kiểm-thử)
- [Cấu trúc repository](#cấu-trúc-repository)
- [Tài liệu](#tài-liệu)
- [Nhóm thực hiện](#nhóm-thực-hiện)

## Vấn đề và cách tiếp cận

Việc tự học thường đứt gãy vì kế hoạch không khớp với nhịp sống thật. FocusFlow tách bài toán thành ba thực thể độc lập:

| Thực thể | Trả lời câu hỏi | Khi có thay đổi |
|---|---|---|
| **Roadmap** | Học gì, theo thứ tự nào | Giữ nguyên khi chỉ giờ rảnh thay đổi |
| **Schedule** | Học khi nào | Được tối ưu lại thành bản nháp mới |
| **Learner Model** | Người học học như thế nào | Tích lũy xuyên suốt nhiều lộ trình |

Hệ thống vận hành theo chu trình **Understand → Plan → Schedule → Adapt → Learn → Improve**, gắn với mô hình học tập tự điều chỉnh ba pha của Zimmerman.

## Tính năng chính

- **Lộ trình có hỗ trợ AI:** hỏi làm rõ mục tiêu, chia thành cột mốc và bài học 30–120 phút theo thứ tự tiên quyết.
- **Bám sát tài liệu cá nhân (RAG):** nạp PDF, DOCX, văn bản hoặc đường dẫn web làm ngữ cảnh.
- **Xếp lịch tất định:** ràng buộc cứng được kiểm tra bằng mã, không giao cho mô hình ngôn ngữ.
- **Duyệt trước khi áp dụng:** AI chỉ tạo `ScheduleProposal` dạng nháp; lịch chính thức chỉ đổi khi người học bấm Áp dụng.
- **Không gian tập trung:** Pomodoro, phiên nhanh 10–15 phút và ghi đúc kết sau phiên học.
- **Đánh giá và thích ứng:** báo cáo tuần và tháng, độ nắm vững khái niệm, hỗ trợ phục hồi khi trễ tiến độ.
- **Tích hợp:** Google Calendar, luồng lịch WebCal, email nhắc việc, thanh toán PayOS (mặc định chạy ở chế độ Free Beta).
- **Quản trị:** quản lý người dùng, hạn ngạch AI và cấu hình nhà cung cấp mô hình.

## Kiến trúc

**Context-First Modular Monolith** kết hợp **Hexagonal Architecture** và một **AI Harness Runtime** dùng chung.

```mermaid
flowchart LR
    UI["Angular SPA"] -->|REST + SSE| API["FastAPI"]

    subgraph BE["Backend"]
        API --> CTX["account · planning · execution · evaluation"]
        CTX --> SK["shared_kernel<br/>AI Harness · Outbox · Unit of Work"]
        WK["Taskiq worker + scheduler"] --> CTX
    end

    SK --> DB[("PostgreSQL 16<br/>+ pgvector")]
    SK --> RD[("Redis Streams")]
    RD --> WK
    SK --> LLM["Nhà cung cấp LLM"]
```

Các nguyên tắc được giữ trong toàn bộ mã nguồn:

- **Ranh giới context:** không import chéo; trao đổi qua `public_api.py` hoặc Transactional Outbox. `import-linter` kiểm soát tự động.
- **Hướng phụ thuộc:** `presentation → infrastructure → application → domain`; tầng `domain` là Python thuần, không I/O.
- **Kiểm soát AI:** mọi lệnh gọi LLM đi qua AI Harness và nằm trong vòng đời hạn ngạch *reserve → commit / release / expire*.
- **Bảo mật:** JWT trong cookie `HttpOnly`, mật khẩu băm Argon2, mã hóa token OAuth, xác thực webhook bằng HMAC, chống SSRF và cô lập nội dung tài liệu trong prompt.

Cơ sở dữ liệu có **40 bảng**: `account` 15, `planning` 10, `execution` 5, `evaluation` 4, `shared_kernel` 6.

## Công nghệ

| Phần | Công nghệ |
|---|---|
| Frontend | Angular 21 (standalone, zoneless, Signals), Tailwind CSS v4, PrimeNG v21, Lucide, openapi-typescript |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic, LiteLLM |
| Tác vụ nền | Taskiq, Redis 7 Streams, Supervisord |
| Dữ liệu | PostgreSQL 16, pgvector |
| Kiểm thử | pytest, Vitest, Playwright, k6 |
| Hạ tầng | Docker Compose, GitHub Actions |

## Khởi chạy nhanh

**Yêu cầu:** Docker và Docker Compose.

```bash
git clone https://github.com/Coffat/FocusFlow.git
cd FocusFlow
cp -n .env.example .env
```

Mở `.env`, điền `LLM_BASE_URL` và `LLM_API_KEY` để dùng tính năng AI. Đặt `SECRET_KEY` riêng; khóa Google OAuth, Fernet, embedding và PayOS chỉ cần khi dùng tính năng tương ứng.

```bash
docker compose up -d --build
```

Migration được áp dụng tự động khi container backend khởi động.

| Dịch vụ | Địa chỉ |
|---|---|
| Ứng dụng web | <http://localhost:3000> |
| Tài liệu API (OpenAPI) | <http://localhost:8000/docs> |
| Health check | <http://localhost:8000/api/health> |
| Hộp thư kiểm thử (Mailpit) | <http://localhost:8025> |

Compose khởi chạy năm container: `frontend`, `backend` (API, worker và scheduler), `postgres`, `redis` và `mailpit`.

## Phát triển và kiểm thử

Chạy toàn bộ cổng chất lượng:

```bash
bash scripts/quality-gates.sh
```

Hoặc chạy riêng từng phần.

```bash
# Backend (trong thư mục backend/)
uv sync --extra dev
uv run ruff check . && uv run ruff format --check .
uv run mypy --strict src
uv run lint-imports
uv run pytest -q
```

```bash
# Frontend (trong thư mục frontend/)
pnpm install
pnpm exec ng lint
pnpm exec ng test --watch=false
pnpm exec ng build --configuration production
pnpm exec playwright test
```

Khi API thay đổi, sinh lại kiểu dữ liệu cho frontend bằng `pnpm api:gen` và kiểm tra hợp đồng bằng `scripts/check-api-contract.sh`.

Mã chạy thật không chứa adapter giả lập. Kiểm thử ngoại tuyến dùng stub trong `backend/tests/helpers/`; E2E dùng LLM stub riêng khai báo trong `docker-compose.e2e.yml`.

## Cấu trúc repository

```text
FocusFlow/
├── backend/
│   ├── src/            # account, planning, execution, evaluation, shared_kernel
│   ├── tests/          # unit, integration, ai_evals, e2e_stub
│   └── alembic/        # migration
├── frontend/
│   ├── src/app/        # core, shared, layout, features
│   └── e2e/            # kịch bản Playwright
├── docs/               # yêu cầu, kiến trúc, ADR, CSDL, UML, kiểm thử
├── deploy/             # cấu hình triển khai
├── scripts/            # cổng chất lượng, sao lưu, đo kiểm
└── docker-compose*.yml # local, e2e, staging, production
```

## Tài liệu

| Chủ đề | Liên kết |
|---|---|
| Đặc tả yêu cầu (SRS v1.3) | [docs/srs/srs.md](docs/srs/srs.md) |
| Kiến trúc hệ thống (arc42) | [docs/architecture/system-architecture.md](docs/architecture/system-architecture.md) |
| Mô hình C4 | [docs/architecture/c4-model-components.md](docs/architecture/c4-model-components.md) |
| AI Learning Intelligence Harness | [docs/architecture/ai-learning-intelligence-harness.md](docs/architecture/ai-learning-intelligence-harness.md) |
| Quyết định kiến trúc (ADR-001 đến ADR-010) | [docs/decisions/](docs/decisions/) |
| Thiết kế cơ sở dữ liệu | [docs/database/database-schema-design.md](docs/database/database-schema-design.md) |
| Kế hoạch và báo cáo kiểm thử | [docs/testing/](docs/testing/) |
| Triển khai | [runbook staging](docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf), [Azure](deploy/azure/README.md), [CI/CD](docs_ute/07_minh_chung/tai_lieu_pdf/cicd-pipeline.pdf) |
| Bảo vệ dữ liệu cá nhân | [docs/compliance/](docs/compliance/) |

## Nhóm thực hiện

Đồ án tốt nghiệp ngành Công nghệ Thông tin, Trường Đại học Sư phạm Kỹ thuật TP.HCM (HCMUTE).

| Vai trò | Họ tên |
|---|---|
| Sinh viên | Vũ Toàn Thắng |
| Sinh viên | Phan Đình Duẩn |
| Giảng viên hướng dẫn | ThS. Vũ Đình Bảo |

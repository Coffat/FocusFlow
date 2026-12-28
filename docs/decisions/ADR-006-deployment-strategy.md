# ADR-006: Chiến lược Triển khai 4-Container Docker Compose (Supervisord), Runtime Không Mock & Staging trên Máy ảo Azure

* **Trạng thái:** Được chấp thuận (Approved — Cập nhật v3.1: staging đã triển khai và nghiệm thu đợt 1; v3.0 thay thế topology 6 container và Offline Defense Mode của v2.0)
* **Ngày quyết định:** 29/09/2026 (Cập nhật v2.0: 25/10/2026; Cập nhật v3.0: 14/12/2026; Cập nhật v3.1: 18/12/2026)
* **Người quyết định:** Vũ Toàn Thắng, Phan Đình Duẩn
* **Căn cứ đánh giá:** Rubric CNPM v2 — Tiêu chí TC2.2, TC2.6, TC2.7
* **Yêu cầu liên quan:** `ASR-05`, `ASR-06`, `NFR-AVAIL-001`, `NFR-SEC-001`, `EVAL-04`, `EVAL-05`, Ràng buộc Kiến trúc `CON-04`
* **Tài liệu liên quan:** `docker-compose.yml`, `docker-compose.prod.yml`, `docker-compose.e2e.yml`, `backend/supervisord.conf`, `backend/supervisord.prod.conf`, `deploy/`, `docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf`, `docs_ute/07_minh_chung/tai_lieu_pdf/cicd-pipeline.pdf`

---

## 1. Ngữ cảnh & Đặt vấn đề (Context)
FocusFlow phải đáp ứng đồng thời ba nhu cầu vận hành:
1. **Phát triển và demo trên máy cá nhân:** khởi chạy toàn bộ hệ thống bằng một lệnh `docker compose up --build`, môi trường đồng nhất giữa hai thành viên.
2. **Staging công khai cho thực nghiệm người dùng (TC2.6, TC2.7):** hệ thống chạy qua HTTPS trên Internet để người dùng thật truy cập, có quy trình triển khai, kiểm tra sức khỏe và rollback lặp lại được.
3. **Kiểm thử tự động không phụ thuộc dịch vụ ngoài:** CI và E2E phải chạy được mà không gọi LLM, cổng thanh toán hay Google Calendar thật, nhưng mã chạy thật (`backend/src/`) không được chứa adapter giả lập.

Bản v2.0 của ADR này chọn 6 container (tách `worker` và `scheduler`) và một Offline Defense Mode hoán đổi `MockLLMAdapter`, `LocalMockPaymentAdapter`, `LocalCalendarAdapter` qua `.env`. Khi triển khai thực tế, hai lựa chọn này không còn phù hợp: tách 3 container Python dùng chung một image làm tăng bộ nhớ và số dịch vụ cần theo dõi trên một máy ảo nhỏ; mã giả lập nằm trong runtime tạo nguy cơ bật nhầm ở production và làm kết quả demo không phản ánh hệ thống thật.

---

## 2. Các phương án xem xét (Alternatives Considered)

### Phương án A: Chạy trực tiếp trên máy chủ, không đóng gói container
* *Ưu điểm:* Không cần Docker.
* *Nhược điểm:* Xung đột phiên bản Python 3.12, Node.js, PostgreSQL 16 và Redis 7 giữa các máy; khó tái lập môi trường khi demo và khi triển khai staging.

### Phương án B: Kubernetes (K8s/Helm) trên đám mây
* *Ưu điểm:* Mở rộng quy mô tốt.
* *Nhược điểm:* Quá tải vận hành và chi phí cho nhóm 2 sinh viên; không cần thiết với tải thực nghiệm khoảng 10–15 người dùng.

### Phương án C (v2.0, đã thay thế): 6 container + Offline Defense Mode bằng adapter giả lập trong runtime
* *Ưu điểm:* `worker` có thể scale riêng; demo được khi mất mạng.
* *Nhược điểm:* 3 container Python cùng image tốn bộ nhớ trên máy ảo 4 GiB; adapter giả lập trong `backend/src/` có thể bị bật nhầm ở production và che lỗi tích hợp thật.

### Phương án D: 4 container, backend gộp API, worker, scheduler bằng Supervisord; runtime không mock; stub chỉ trong thư mục test (Được chọn — v3.0)
* `backend` chạy ba tiến trình dưới Supervisord: Uvicorn (API), `taskiq worker` và đúng một `taskiq scheduler`.
* Mã chạy thật không chứa adapter giả lập; kiểm thử offline dùng stub trong `backend/tests/helpers/`, E2E trỏ `LLM_BASE_URL` tới container HTTP stub riêng (`backend/tests/e2e_stub/server.py`, cổng 8090).
* Staging chạy trên một máy ảo Azure với Caddy làm reverse proxy HTTPS; image được CI build, quét và đẩy lên GHCR rồi triển khai theo tag.

---

## 3. Quyết định (Decision)
**Chấp thuận Phương án D.**

### 3.1. Topology 4 container
Các dịch vụ chạy lâu dài trong `docker-compose.prod.yml` (mạng nội bộ `focusflow-internal`):

| STT | Dịch vụ | Image nền tảng | Trách nhiệm & cấu hình chính |
| :---: | :--- | :--- | :--- |
| **1** | **`postgres`** | `pgvector/pgvector:pg16` | CSDL quan hệ chính (40 bảng, xem ADR-007) kèm `pgvector`; volume bền vững và `healthcheck` bằng `pg_isready`. |
| **2** | **`redis`** | `redis:7-alpine` | Broker Redis Streams cho Taskiq, rate limit, trạng thái circuit breaker; bật `--appendonly yes`, `maxmemory-policy noeviction`, có mật khẩu. |
| **3** | **`backend`** | `ghcr.io/astral-sh/uv:python3.12-bookworm-slim` | Supervisord chạy 3 chương trình: `backend` (Uvicorn, REST API, SSE 2 chặng, webhook), `worker` (`taskiq worker --workers 2`: outbox relay, AI aggregation, đồng bộ lịch, sweeper) và `scheduler` (`taskiq scheduler`, chỉ một tiến trình). |
| **4** | **`frontend`** | Node 22 (build) → Nginx | Phục vụ Angular 21 SPA tĩnh, reverse proxy `/api` về `backend`, tắt buffering cho luồng SSE. |

Ngoài ra có dịch vụ một lần `migrate` (profile `migrate`) chạy `alembic upgrade head` trước khi thay `backend`. Môi trường phát triển (`docker-compose.yml`) thêm `mailpit` để nhận email thử nghiệm.

### 3.2. Runtime không mock và kiểm thử offline
* Mặc định runtime dùng nhà cung cấp thật: `LLM_PROVIDER=gemini` (gateway tương thích OpenAI, mặc định CobHub, cấu hình được trong Admin Portal — ADR-005), `PAYMENT_PROVIDER=payos`/`multi` trên sandbox, `CALENDAR_PROVIDER=google`.
* Unit test và golden eval trong CI dùng stub tại `backend/tests/helpers/`.
* E2E dùng `docker-compose.e2e.yml`: container `e2e-llm-stub` phục vụ API LLM giả lập qua HTTP, backend được trỏ tới bằng `LLM_BASE_URL=http://e2e-llm-stub:8090`.
* Demo khi mất mạng không còn được hỗ trợ bằng adapter giả lập. Phương án dự phòng cho buổi bảo vệ là chạy trên staging hoặc dùng video demo đã quay trước.

### 3.3. Staging trên máy ảo Azure
* Máy ảo Ubuntu Server 24.04 (`Standard_B2als_v2`, 2 vCPU, 4 GiB) dựng bằng `deploy/azure/cloud-init.yaml`; Caddy nhận cổng 80/443 và tự cấp, gia hạn chứng chỉ Let's Encrypt. Domain lấy từ biến `FOCUSFLOW_DOMAIN` (mẫu cấu hình dùng `staging-focusflow.coftech.dev`); staging đang chạy dùng `focusflow.coftech.dev`, DNS trên Cloudflare.
* CI build và quét image, đẩy lên GHCR với tag `sha-<12 ký tự>`; workflow `deploy-staging.yml` chạy sau khi workflow Quality trên `main` thành công (hoặc chạy tay bằng `workflow_dispatch`) và kết nối SSH để gọi script triển khai; `deploy/scripts/deploy.sh` kéo image, đợi PostgreSQL/Redis healthy, chạy `migrate`, thay `backend`/`frontend`, kiểm `/api/health` và chỉ ghi `.current_tag` khi thành công; `rollback.sh` quay về tag trước đó, không tự hạ schema.
* `backup.sh` sao lưu PostgreSQL hằng ngày (cron 02:00 ICT), giữ 7 ngày.
* Vector nhúng trên staging dùng EmbeddingGemma-300m tự host (768 chiều), backend truy cập qua Cloudflare Tunnel; LLM qua gateway CobHub.
* **Staging đã triển khai và nghiệm thu đợt 1 ngày 13/12/2026** tại `https://focusflow.coftech.dev`, commit `6be66004fce3`, run `49086272395`: 4 container healthy, `/api/health` trả 200, TLS hợp lệ; đã diễn tập sao lưu – khôi phục và rollback (chi tiết trong `docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf`).
* Việc còn lại: bật lại chế độ Cloudflare Proxied, cài giám sát uptime, kiểm thử trên trình duyệt luồng đăng ký OTP và Google Calendar, và để người thứ hai tự dựng lại môi trường.

---

## 4. Lý do & Đánh đổi (Rationale & Trade-Offs)
* **Ít container hơn, cùng một image:** API, worker và scheduler dùng chung image và biến môi trường; gộp bằng Supervisord giảm bộ nhớ và số dịch vụ cần theo dõi trên máy ảo 4 GiB.
* **Không phát trùng tác vụ định kỳ (`ASR-02`, `ASR-05`):** chỉ có một chương trình `scheduler` trong một container `backend`, nên các tác vụ quét định kỳ không bị phát hai lần. Đánh đổi: không thể scale `worker` độc lập; khi cần, có thể tách lại `worker` thành container riêng mà không đổi mã nguồn.
* **Runtime không mock:** tránh bật nhầm adapter giả lập ở production và bảo đảm demo phản ánh hệ thống thật. Đánh đổi: mất khả năng demo hoàn toàn offline; rủi ro này được giảm bằng staging và video demo.
* **Máy ảo đơn thay vì PaaS/K8s:** chi phí thấp (khoảng 38 USD/tháng cho compute theo báo giá Azure), toàn quyền cấu hình Caddy, backup và rollback.

---

## 5. Hệ quả & Kiểm chứng (Consequences & Verification)
* **Tích cực:** Cùng một cấu hình Compose cho phát triển, E2E và staging; quy trình deploy, health check, rollback và backup đều có script trong repository.
* **Tiêu cực:** Không scale riêng `worker`; không còn chế độ demo offline.
* **Kiểm chứng:**
  - `docker compose -f docker-compose.prod.yml config` liệt kê đúng 4 dịch vụ chạy lâu dài (cộng `migrate` theo profile).
  - `supervisorctl status` trong container `backend` hiển thị `backend`, `worker`, `scheduler` ở trạng thái RUNNING.
  - Pipeline E2E chạy với `docker-compose.e2e.yml` và container `e2e-llm-stub`.
  - Sau mỗi lần deploy, `curl --fail https://<domain>/api/health` thành công và `.current_tag` được cập nhật.

---

## 6. Lịch sử thay đổi
| Phiên bản | Ngày | Thay đổi |
| :--- | :--- | :--- |
| v1.0 | 29/09/2026 | Quyết định ban đầu đóng gói bằng Docker Compose. |
| v2.0 | 25/10/2026 | 6 container (`worker`, `scheduler` tách riêng), Offline Defense Mode bằng adapter giả lập, Cloud PaaS cho UAT trên domain `.focusflow.vn`. |
| v3.1 | 18/12/2026 | Ghi nhận staging đã triển khai và nghiệm thu đợt 1 (13/12/2026) tại `focusflow.coftech.dev`; CD tự động sau Quality trên `main`; embedding tự host qua Cloudflare Tunnel (đã hợp nhất nội dung đề xuất phụ lục Azure VM staging vào ADR-006). |
| v3.0 | 14/12/2026 | Đồng bộ với mã nguồn: 4 container, backend chạy API/worker/scheduler bằng Supervisord; bỏ adapter giả lập khỏi runtime (PR #30), stub chỉ trong `backend/tests/`; staging trên máy ảo Azure với Caddy, domain `staging-focusflow.coftech.dev`; CSDL 37 bảng. |

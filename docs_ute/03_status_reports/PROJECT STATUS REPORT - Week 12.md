# PROJECT STATUS REPORT
## (BÁO CÁO TÌNH TRẠNG DỰ ÁN)

**Dự Án:** FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI  
**Kỳ Báo Cáo:** Tuần 12 - Từ ngày 13/11/2026 đến ngày 19/11/2026  
**Người Lập Báo Cáo:** Vũ Toàn Thắng (23110329) & Phan Đình Duẩn (23110192)  
**Gửi Đến:** ThS. Vũ Đình Bảo (Giảng viên Hướng dẫn — Khoa Công nghệ Thông tin, HCMUTE)  
**Ngày Gửi:** 20/11/2026  

---

### 1. EXECUTIVE SUMMARY (TỔNG QUAN ĐIỀU HÀNH)

Đánh giá tổng quan về "sức khỏe" dự án thông qua hệ thống đèn tín hiệu (RAG Status) sau khi đối chiếu kế hoạch WBS/Gantt và kết quả thực thi trong Tuần 12 (Chốt Phase 7 & Phase 8 — Milestone 3, đồng thời thực hiện AI Pipeline Hardening & Staging UAT sớm):

| Hạng mục | Trạng thái | Diễn giải ngắn gọn |
| :--- | :---: | :--- |
| **Tiến độ (Schedule)** | <span style="color:#2e7d32">●</span> **Green** | Hoàn thành đủ toàn bộ hạng mục cam kết Phase 7 & Phase 8 (`7.4`, `7.5`, `8.1`, `8.2`, `8.3`), chính thức khép lại **Milestone 3** đúng hạn. Đồng thời triển khai vượt tiến độ giai đoạn chuẩn bị Phase 9 & 10.1 thông qua đợt Staging UAT & remediation (`PR-1..PR-4`), AI Pipeline Hardening (`CofHub`, `DEF-17`, `Exp-13`) và Study Workspace Studio + bộ trang Public (`PR #7`, `PR #8`). |
| **Phạm vi (Scope)** | <span style="color:#2e7d32">●</span> **Green** | Bám sát yêu cầu chức năng trong SRS v1.3 và baseline WBS/Gantt. Giữ vững các bất biến kiến trúc Context-First Modular Monolith, Strict Apply Gate (không tự ghi đè `OfficialSchedule`), tách biệt AI Reasoning với Deterministic Scheduling Engine (`SpatioTemporalRuleEngine` v2) và hạch toán chi phí/hạn mức AI minh bạch (`DEF-17`). |
| **Chất lượng (Quality)** | <span style="color:#2e7d32">●</span> **Green** | Hệ thống kiểm thử tự động và kết quả sau đợt Staging UAT (`PR-1..PR-4`) đạt trạng thái xanh toàn diện: `719/719` backend tests, `446/446` frontend Vitest tests, `11/11` Playwright E2E regression, `mypy --strict` (0 lỗi/297 file), `lint-imports` (0 broken contracts), 0 OpenAPI drift, và `5/5` live CofHub Step 3. |
| **Rủi ro (Risk)** | <span style="color:#f57c00">●</span> **Amber** | Staging UAT đạt kết luận *Conditional Go for Closed Beta*, tuy nhiên vẫn còn 3 điểm rủi ro hạ tầng/kỹ thuật cần xử lý dứt điểm trong Tuần 13 trước khi mở UAT diện rộng: (1) cảnh báo sai lệch collation PostgreSQL (`PG-COLL-01`) cần re-init DB sạch; (2) thiếu domain HTTPS cố định / `EMBEDDING_API_KEY` cho live Google Calendar webhook & RAG; (3) tail latency (`36s`/`55s`) trên các goal khó 6 milestone (`hard_6` eval). |

**Chú thích:**
- <span style="color:#2e7d32">●</span> **Green (Xanh):** Ổn định, đúng tiến độ, không có vấn đề lớn cản trở.
- <span style="color:#f57c00">●</span> **Amber (Vàng):** Có rủi ro tiềm ẩn hoặc cần theo dõi sát trước khi chuyển giai đoạn.
- <span style="color:#c62828">●</span> **Red (Đỏ):** Vấn đề nghiêm trọng, trượt hạn hoặc có lỗi chặn cần sự can thiệp ngay lập tức từ cấp trên.

---

### 2. HOẠT ĐỘNG ĐÃ HOÀN THÀNH TRONG KỲ (ACCOMPLISHMENTS)

Tuần 12 ghi nhận việc hoàn tất đầy đủ các chức năng cốt lõi của Phase 7 & Phase 8 (Milestone 3), kết hợp triển khai sớm công tác gia cố hạ tầng AI, kiểm thử Staging UAT và nâng cấp giao diện không gian học tập:

#### A. Nhóm trọng tâm Phase 7 & Phase 8 (Theo kế hoạch WBS/Gantt — Hoàn thành đủ Milestone 3):

| ID | Công việc / Hạng mục | Người phụ trách | Kết quả | Ghi chú chi tiết |
| :---: | :--- | :---: | :---: | :--- |
| **7.4** | Hoàn thiện Pause Roadmap, Domino Shift, Adaptive Workload & Weekly Reschedule Budget [FR-PAUSE-001..002, FR-ADAPT-003; UC-12, UC-22, UC-24] | Vũ Toàn Thắng & Phan Đình Duẩn | Hoàn thành | Hiện thực đầy đủ use case tạm dừng/tiếp tục lộ trình (`PauseRoadmapUseCase`, `ResumeRoadmapUseCase`), thuật toán dời tịnh tiến bài học (`shift_incomplete_tasks_for_domino`), kiểm soát ngân sách dời lịch tuần (`deduct_overdue_reschedule_budget`) và tích hợp thao tác Pause/Resume trên Roadmap Hub. |
| **7.5** | Hoàn thiện Đồng bộ Lịch ngoại vi (Google Calendar OAuth, Webhook & WebCal/ICS) [FR-CALENDAR-001..003, FR-AVAIL-003; UC-17, UC-18] | Phan Đình Duẩn | Hoàn thành | Hoàn tất luồng Google Calendar OAuth (`calendar_router`), ràng buộc `MODE_B` khi lập lịch, cơ chế `webhook_router` chặn request giả mạo (`403`), mã hóa đối xứng token bằng Fernet và SSRF guard bảo vệ URL lịch ngoài; sẵn sàng kích hoạt live webhook khi có domain HTTPS staging. |
| **8.1** | Hoàn thiện Today Focus View, Dashboard định lượng & Phân hệ Analytics [FR-SESSION-001, FR-REPORT-001; UC-13, UC-19] | Phan Đình Duẩn & Vũ Toàn Thắng | Hoàn thành | Nối dữ liệu thực từ PostgreSQL qua `analytics_router` và `dashboard_summary` (17 endpoint mới trong PR-2), loại bỏ toàn bộ mock fallback, khắc phục lỗi lệch múi giờ người học (`BUG-08`) và hoàn thiện các màn hình `/dashboard`, `/analytics`, `/tasks`, `/schedule`. |
| **8.2** | Hoàn thiện AI Review, Weekly Reflection, Learner Memory, Skill Mastery & Prove Mode [FR-REPORT-002..003, FR-PROFILE-001; UC-20, UC-21, UC-25] | Vũ Toàn Thắng | Hoàn thành | Hoàn thiện luồng tổng kết tuần với AI (`Weekly Reflection`), trích xuất bộ nhớ người học có cấu trúc (`learner_memory`), cơ chế đánh giá năng lực `Prove Mode` (`PROVE_MODE_GRADER_PROMPT`) và tích hợp Weekly Review vào màn hình `/analytics`. |
| **8.3** | Hoàn thiện Quota Guard, Quản trị & Vòng đời tài khoản [FR-QUOTA-001..002, FR-ADM-001..003, FR-AUTH-004] | Phan Đình Duẩn | Hoàn thành | Triển khai atomic quota guard kết hợp Redis Lua + PostgreSQL (`ai_usage_logs`, đảm bảo `remaining_calls` không âm và trả `429 QUOTA_EXHAUSTED`), hoàn thiện vòng đời tài khoản/mật khẩu và adapter thanh toán `local_mock` phục vụ Closed Beta. |

#### B. Nhóm triển khai sớm & Ngoài kế hoạch (AI Hardening, Staging UAT & Product Polish):

| ID | Công việc / Hạng mục | Người phụ trách | Kết quả | Ghi chú chi tiết |
| :---: | :--- | :---: | :---: | :--- |
| **AI-H** | AI Pipeline Hardening, Deterministic Scheduling (`Exp-13`) & Hạch toán chi phí `DEF-17` | Vũ Toàn Thắng | Hoàn thành | Tối ưu CofHub (`gemini-3.8-flash-low`, compact schema + 1-shot repair), cô lập Google AI Studio Embedding (`768d` L2 norm), chạy song song Dual Critics + Tier 3 Judge (`8.0s`), nâng cấp `SpatioTemporalRuleEngine` v2 + `MilestoneEffortAllocator` (`target_utilization=0.85`), bổ sung migration `0013_ai_usage_audit_jsonb` (`AICostAccountingService`) và chạy scheduled eval tự động 7 ngày (`golden_18` pass@1 = `1.0`). |
| **UAT-1** | Staging UAT & Khắc phục toàn diện (`PR-1`..`PR-4` — Tiền đề Phase 9 & 10.1) | Vũ Toàn Thắng & Phan Đình Duẩn | Triển khai sớm | Hoàn thiện Execution context MVP (`Task`, `StudySession`, `DailyCheckin`, `TakeawayGuard`, `BacklogPriorityRanker`), khắc phục `BUG-01..BUG-13`, tách cấu hình Docker Staging (`focusflow-mailpit`, `DEBUG=False`, fix mobile `375px` & WCAG contrast). Kết quả kiểm thử sau PR-4: `719/719` backend tests, `446/446` FE Vitest, `11/11` Playwright E2E, `5/5` live CofHub Step 3 → đạt *Conditional Go for Closed Beta*. |
| **UX-1** | Tái thiết kế Study Workspace Studio (`PR #7`) & Bộ trang Public (`PR #8`) | Phan Đình Duẩn | Hoàn thành | Làm mới `/workspace` theo phong cách Studio với API sticky notes và studio config; xây dựng hoàn chỉnh Landing Page chuẩn kiến trúc SRS v1.3 cùng các trang `/how-it-works`, `/features`, `/pricing`, `/faq`. |

---

### 3. KẾ HOẠCH THỰC HIỆN KỲ TỚI (PLANNED ACTIVITIES)

Danh sách công việc dự kiến trong **Tuần 13 (từ 20/11/2026 đến 26/11/2026)** — Tập trung hoàn toàn vào **Phase 9 (Kiểm thử & NFR)** và **Phase 10 (Triển khai Staging & UAT ≥ 10 người dùng)**, kết hợp xử lý dứt điểm các rủi ro hạ tầng/eval trước khi đóng đồ án:

| ID | Công việc dự kiến | Người phụ trách | Deadline | Mức độ ưu tiên |
| :---: | :--- | :---: | :---: | :---: |
| **9.1** | **Unit & Integration Test Suite mở rộng:** Bổ sung độ phủ kiểm thử cho các luồng execution, adaptation, evaluation và API cốt lõi; duy trì 0 lỗi `mypy --strict`, `lint-imports` và 0 OpenAPI drift. | Phan Đình Duẩn | 24/11/2026 | High |
| **9.2** | **Kiểm thử Hiệu năng / Độ trễ NFR & Tối ưu `hard_6`:** Đo lường độ trễ AI workflow, scheduler và UI theo NFR; hoàn tất kiến trúc `dynamic-milestone-subjobs` để triệt tiêu timeout `36s`/`55s` trên bộ goal khó 6 milestone (`hard_6`). | Vũ Toàn Thắng | 26/11/2026 | High |
| **9.3** | **Kiểm thử Bảo mật toàn diện:** Audit IDOR trên toàn bộ tài nguyên theo `user_id`, kiểm tra SSRF/RAG `<untrusted_knowledge_context>`, prompt sanitization, rotation secret/token và vòng đời tài khoản. | Vũ Toàn Thắng | 26/11/2026 | High |
| **9.4** | **Đánh giá Accessibility, Responsive & Lighthouse:** Kiểm tra chuẩn WCAG, khả năng hiển thị responsive dải `375–1024px` và đạt ngưỡng Lighthouse Accessibility ≥ 90 trên các luồng chính. | Phan Đình Duẩn | 26/11/2026 | Medium |
| **10.1** | **Chuẩn hóa Môi trường Staging Docker Compose:** Re-init PostgreSQL clean DB để đóng hẳn cảnh báo `PG-COLL-01`, cấu hình secrets/HTTPS staging và chạy smoke test toàn hệ thống trước UAT. | Phan Đình Duẩn & Vũ Toàn Thắng | 25/11/2026 | High |
| **10.2** | **Tổ chức Closed Beta UAT (≥ 10 người dùng):** Triển khai phiên dùng thử thực tế cho tối thiểu 10 người học theo kịch bản đầy đủ `Roadmap – Session – Adapt`. | Vũ Toàn Thắng & Phan Đình Duẩn | 26/11/2026 | High |
| **10.3** | **Tổng hợp SUS, 5 KPI & Báo cáo khắc phục:** Thu thập khảo sát SUS, đo lường 5 KPI nghiệm thu và hoàn thiện danh sách hành động khắc phục sau UAT/NFR để chốt Milestone 4. | Vũ Toàn Thắng | 26/11/2026 | High |

---

### 4. QUẢN LÝ VẤN ĐỀ & RỦI RO (ISSUES & RISKS)

Theo dõi chặt chẽ các vấn đề đã đóng trong Tuần 12 và các rủi ro hạ tầng/kỹ thuật đang mở hướng tới UAT Closed Beta:

| Loại (Type) | Mô tả vấn đề / Rủi ro | Mức độ tác động | Kế hoạch giải quyết (Action Plan) | Người xử lý | Trạng thái |
| :---: | :--- | :---: | :--- | :---: | :---: |
| **Issue** | Lần chạy Staging UAT đầu tiên phát hiện thiếu router/use case Execution và lỗi im lặng SSE / timeout ở Step 3 (`BUG-01..BUG-13`). | Cao | Đã xử lý triệt để qua chuỗi `PR-1..PR-4`: bổ sung 17 endpoint Execution & Evaluation, `SseStreamError` + Retry CTA, Lua atomic idempotency, fix timezone `BUG-08` và mobile/WCAG (`BUG-09..13`). | Vũ Toàn Thắng & Phan Đình Duẩn | **Closed** |
| **Risk** | Sai lệch hạch toán chi phí AI khi retry/fallback và nguy cơ vượt hạn mức quota khi gửi đồng thời nhiều request. | Cao | Đã đóng qua `DEF-17` (`0013_ai_usage_audit_jsonb`, ghi nhận idempotent từng attempt qua `record_attempt_usage`) và cơ chế Redis Lua atomic quota guard. | Vũ Toàn Thắng | **Closed** |
| **Risk** | Tiến trình nền tự ý dời `OfficialSchedule` hoặc tấn công SSRF/giả mạo webhook từ đồng bộ lịch ngoại vi. | Cao | Kiểm soát bằng kiến trúc Strict Apply Gate, SSRF guard chặn IP nội bộ, mã hóa Fernet token và test xác thực chặn webhook giả mạo trả về `403`. | Vũ Toàn Thắng & Phan Đình Duẩn | **Controlled** |
| **Issue** | Cảnh báo sai lệch phiên bản glibc collation trên cơ sở dữ liệu PostgreSQL staging (`PG-COLL-01`). | Trung bình | Thực hiện re-init volume PostgreSQL sạch đồng nhất collation trước khi mở phiên Closed Beta trong hạng mục `10.1` (hạn `25/11/2026`). | Phan Đình Duẩn | **Open** |
| **Risk** | Tail latency (`36s`/`55s`) gây timeout trên các mục tiêu học phức tạp 6 milestone (`hard_6` eval hiện đạt `1/6`). | Cao | Triển khai nhánh `codex/dynamic-milestone-subjobs` để phân rã subjob động từng milestone kèm tiến độ SSE chi tiết trong hạng mục `9.2`. | Vũ Toàn Thắng | **Open** |
| **Risk** | Phụ thuộc cấu hình hạ tầng/secret bên ngoài (`EMBEDDING_API_KEY` cho RAG live, domain HTTPS cố định cho Google Calendar live push webhook). | Trung bình | Nạp đầy đủ biến môi trường/chứng chỉ HTTPS trên staging khi vận hành thực tế hoặc duy trì adapter fallback/mock an toàn có kiểm soát trong UAT (`10.1`). | Phan Đình Duẩn & Vũ Toàn Thắng | **Open** |

---

### 5. CÁC MỐC QUAN TRỌNG SẮP TỚI (UPCOMING MILESTONES)

Theo dõi các mốc bàn giao chính (Deliverables) đối chiếu với tiến độ kế hoạch tổng thể:

| Mốc sự kiện (Milestone) | Ngày theo kế hoạch | Ngày thực tế / Dự kiến | Trạng thái |
| :--- | :---: | :---: | :---: |
| **Hoàn thành Thiết kế Kiến trúc & Database Diagram (Milestone 2)** | 08/10/2026 | 08/10/2026 | Completed |
| **Hoàn thành Sprint 1: Nền tảng, Xác thực & Cấu hình thời gian rảnh (Milestone 2.5)** | 22/10/2026 | 22/10/2026 | Completed |
| **Đóng Sprint 2: AI Planning & Approval Gate (bao gồm 6.3)** | 30/10/2026 | 30/10/2026 | Completed |
| **Hoàn thành Lát cắt lõi Sprint 3: 7.1–7.3 (Study Workspace & Overdue Recovery)** | 12/11/2026 | 12/11/2026 | Completed |
| **Hoàn thành Toàn diện Phase 7 & Phase 8: Bộ chức năng cốt lõi MVP & Tích hợp AI (Milestone 3)** | 21/11/2026 | 20/11/2026 | **Completed** |
| **Hoàn thành Phase 9: Kiểm thử phần mềm & Đo lường NFRs (Milestone 3.5)** | 26/11/2026 | 26/11/2026 | **On-track** |
| **Hoàn thành Thử nghiệm UAT & Triển khai Staging (Milestone 4)** | 26/11/2026 | 26/11/2026 | **On-track** |

# PROJECT STATUS REPORT
## (BÁO CÁO TÌNH TRẠNG DỰ ÁN)

**Dự Án:** FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI  
**Kỳ Báo Cáo:** Tuần 15 - Từ ngày 05/12/2026 đến ngày 11/12/2026  
**Người Lập Báo Cáo:** Vũ Toàn Thắng (23110329) & Phan Đình Duẩn (23110192)  
**Gửi Đến:** ThS. Vũ Đình Bảo (Giảng viên Hướng dẫn — Khoa Công nghệ Thông tin, HCMUTE)  
**Ngày Gửi:** 11/12/2026  

---

### 1. EXECUTIVE SUMMARY (TỔNG QUAN ĐIỀU HÀNH)

Đánh giá tổng quan về "sức khỏe" dự án thông qua hệ thống đèn tín hiệu (RAG Status) tại kỳ tổng kết Tuần 15 — hoàn tất **Phase 12 — Milestone 6** (khắc phục toàn bộ điểm ưu tiên cao sau UAT, gia cố tuân thủ Bảo vệ dữ liệu cá nhân PDPL, hoàn thiện hồ sơ nộp, Slide, Video Demo và Bảo vệ trước Hội đồng — chính thức khép lại kế hoạch 15 tuần theo WBS/Gantt):

| Hạng mục | Trạng thái | Diễn giải ngắn gọn |
| :--- | :---: | :--- |
| **Tiến độ (Schedule)** | <span style="color:#2e7d32">●</span> **Green** | Hoàn thành `100%` các hạng mục Phase 12 (`12.0`–`12.4`) và chốt **Milestone 6** đúng hạn (`10/12/2026`), kết thúc trọn vẹn lộ trình 15 tuần của dự án FocusFlow. |
| **Phạm vi (Scope)** | <span style="color:#2e7d32">●</span> **Green** | Hoàn thiện đầy đủ phạm vi cam kết (`51` Use Cases, `40` bảng cơ sở dữ liệu, `10` ADR, `12` quy tắc nghiệp vụ cốt lõi) cùng gói nâng cấp tuân thủ Bảo vệ dữ liệu cá nhân (PDPL) và cơ chế vận hành thực tế. |
| **Chất lượng (Quality)** | <span style="color:#2e7d32">●</span> **Green** | Xác minh đóng toàn bộ lỗi Critical/Blocker (`0` lỗi tồn đọng); cổng kiểm thử backend đạt `1.614` ca (`95,79%` độ bao phủ module lõi), frontend `964/964` ca, hộp đen API `43/43`, E2E `31/31`; độ trễ AI Planning trên Azure đạt `p95 = 52,0s ≤ 60s` (`18/18` mục tiêu); UAT đạt `5/5` KPI (`TSR 94,0%`, `SUS 80,25`); staging Azure + Cloudflare duy trì `100%` khả dụng trong toàn bộ cửa sổ giám sát. |
| **Rủi ro (Risk)** | <span style="color:#2e7d32">●</span> **Green** | Các vấn đề kỹ thuật từ UAT/`EXP-19` và rủi ro trình diễn bảo vệ đã được đóng dứt điểm; các giới hạn mang tính tối ưu dài hạn (chi phí LLM/lộ trình và một vài tinh chỉnh UX mức nhẹ) được ghi nhận minh bạch trong phần Hướng phát triển của Báo cáo. |

**Chú thích:**
- <span style="color:#2e7d32">●</span> **Green (Xanh):** Ổn định, đúng tiến độ, không có vấn đề lớn cản trở.
- <span style="color:#f57c00">●</span> **Amber (Vàng):** Có rủi ro tiềm ẩn hoặc điều chỉnh nhẹ tiến độ có kiểm soát, cần theo dõi sát.
- <span style="color:#c62828">●</span> **Red (Đỏ):** Vấn đề nghiêm trọng, trượt hạn hoặc có lỗi chặn cần sự can thiệp ngay lập tức từ cấp trên.

---

### 2. HOẠT ĐỘNG ĐÃ HOÀN THÀNH TRONG KỲ (ACCOMPLISHMENTS)

Tuần 15 hoàn tất toàn bộ hạng mục khắc phục sau UAT, tuân thủ PDPL, hoàn thiện hồ sơ nộp và tổ chức bảo vệ thành công **Phase 12 — Milestone 6 (`12.0a`–`12.4`)**:

| ID | Công việc / Hạng mục | Người phụ trách | Kết quả | Ghi chú |
| :---: | :--- | :---: | :---: | :--- |
| **12.0a** | Khắc phục triệt để phát hiện UAT/EXP-19 & tối ưu độ trễ AI Planning đạt ngưỡng cam kết | Vũ Toàn Thắng & Phan Đình Duẩn | Hoàn thành | Bổ sung bộ lọc học liệu theo miền, chuỗi tìm kiếm đa tầng (Tavily → Exa → SearXNG → Gemini) và làm tròn thời lượng bội số 5 phút — kiểm chứng trên staging đạt `40/40` liên kết đúng miền kế toán (`0` liên kết CNTT nhiễu); sửa triệt để tràn ngang Tablet `768px` (`0px` tràn trên `9/9` màn hình ở `1280/768/375px`); tối ưu pipeline AI Planning trên Azure đạt `18/18` mục tiêu thành công, `p50 = 44,3s`, `p95 = 52,0s` (đạt ngưỡng cam kết `≤ 60s`). |
| **12.0b** | Hoàn thiện tuân thủ Bảo vệ dữ liệu cá nhân (PDPL), nâng cấp vận hành & kiểm chứng cuối kỳ | Vũ Toàn Thắng & Phan Đình Duẩn | Hoàn thành | Triển khai cổng đồng thuận PDPL, quyền xuất dữ liệu cá nhân và xóa tài khoản dạng cascade (chốt lược đồ `40` bảng), kèm bộ `5` tài liệu tuân thủ bản nháp theo Luật 91/2025/QH15 & NĐ 356/2025/NĐ-CP (DPIA Mẫu 09, CTIA Mẫu 10, SOP ứng phó sự cố, bảng lưu trữ); bổ sung điều kiện tiên quyết DAG cột mốc, tổng kết định kỳ tự động, phục hồi quá hạn bằng AI và tinh chỉnh giao diện (Geist typography, bố cục nhiệm vụ). Xác minh cổng chất lượng cuối kỳ: `1.614` ca kiểm thử backend đạt (`95,79%` bao phủ lõi), `import-linter` `0` vi phạm, `0` bí mật lộ, staging Azure + Cloudflare `100%` khả dụng trên UptimeRobot. |
| **12.1** | Thiết kế bộ Slide bảo vệ & dựng Video Demo toàn trình | Vũ Toàn Thắng | Hoàn thành | Hoàn thiện bộ slide thuyết trình khoa học và dựng video demo trọn vẹn chu trình 6 bước (*Understand → Plan → Schedule → Adapt → Learn → Improve*) trên môi trường vận hành thực tế làm tư liệu trình bày và phương án dự phòng. |
| **12.2** | Tổng duyệt thuyết trình, diễn tập Demo trực tiếp & Mock Q&A | Vũ Toàn Thắng & Phan Đình Duẩn | Hoàn thành | Diễn tập đầy đủ kịch bản thuyết trình đúng khung thời gian, chạy thử luồng demo trực tiếp trên `focusflow.coftech.dev` và chuẩn bị luận cứ phản biện cho các chủ đề kiến trúc Modular Monolith, AI Harness, kiểm thử, UAT và PDPL. |
| **12.3** | Tiếp thu góp ý GVHD, chốt Bản cam kết sản phẩm & phát hành bộ hồ sơ nộp | Phan Đình Duẩn & Vũ Toàn Thắng | Hoàn thành | Hoàn thiện bản nộp chính thức Báo cáo (`BaoCao-FocusFlow.docx/.pdf` kèm `37` hình minh họa, đồng bộ UML v4 và khảo sát `39` phiếu); chốt Bản cam kết sản phẩm & bộ metric (`51` UC, `40` bảng, `5/5` KPI); hoàn tất Mục 5.5–5.6 kê khai minh bạch Git & AI (tổng kết `112` commit thường / `142` commit tổng trong `13/13` tuần liên tiếp — Vũ Toàn Thắng `108` [76,1%], Phan Đình Duẩn `34` [23,9%]; `64` PR gồm `60` đã gộp, `4` đóng không gộp, `0` đang mở; `15` PR đã gộp có GitHub Review chính thức `APPROVED` và `30` PR có review/gộp chéo; kèm bản sao kho cũ `FocusFlow-legacy-history.bundle`). |
| **12.4** | Bảo vệ Đồ án tốt nghiệp trước Hội đồng & Hoàn tất đóng dự án (Project Closure) | Vũ Toàn Thắng & Phan Đình Duẩn | Hoàn thành | Trình bày kết quả nghiên cứu, demo trực tiếp hệ thống FocusFlow và hoàn tất đóng gói bàn giao trọn bộ sản phẩm (mã nguồn, hạ tầng triển khai, tài liệu thiết kế — kiểm thử — UAT và đầy đủ 15 báo cáo tiến độ tuần). |

---

### 3. KẾ HOẠCH THỰC HIỆN KỲ TỚI (PLANNED ACTIVITIES)

Tuần 15 đánh dấu việc hoàn tất và đóng kế hoạch 15 tuần của Đồ án theo WBS/Gantt. Bảng dưới đây ghi nhận các **hạng mục bàn giao sau bảo vệ và định hướng phát triển tiếp theo** cho giai đoạn mở rộng sản phẩm:

| ID | Công việc dự kiến | Người phụ trách | Deadline | Mức độ ưu tiên |
| :---: | :--- | :---: | :---: | :---: |
| **POST-1** | **Hiệu chỉnh & nộp lưu chiểu bản cuối:** Tiếp thu ý kiến đóng góp của Hội đồng (nếu có), hiệu chỉnh và nộp lưu chiểu bản cuối Báo cáo cùng kho mã nguồn theo quy định Khoa CNTT. | Vũ Toàn Thắng & Phan Đình Duẩn | Sau bảo vệ | High |
| **POST-2** | **Rà soát pháp lý hồ sơ tuân thủ PDPL:** Rà soát pháp lý chính thức bộ hồ sơ tuân thủ PDPL (DPIA Mẫu 09, CTIA Mẫu 10) trước khi mở rộng triển khai vận hành công khai. | Phan Đình Duẩn | Giai đoạn mở rộng | Medium |
| **POST-3** | **Tối ưu chi phí LLM & cải tiến UX giai đoạn tiếp theo:** Tối ưu chi phí gọi LLM trên mỗi lộ trình (từ `$0,0908` xuống mục tiêu `≤ $0,015`), giảm tỷ lệ dự phòng (fallback) ở tổng kết tháng và hoàn thiện các cải tiến UX nhỏ ghi nhận sau UAT (hỗ trợ đa ngôn ngữ cho mục tiêu tiếng Anh, phiên học siêu ngắn `< 30` phút, lối tắt di động). | Vũ Toàn Thắng & Phan Đình Duẩn | Giai đoạn mở rộng | Low |

---

### 4. QUẢN LÝ VẤN ĐỀ & RỦI RO (ISSUES & RISKS)

Tổng kết tình trạng đóng các vấn đề/rủi ro từ Tuần 14 và ghi nhận minh bạch các giới hạn tối ưu dài hạn đã được kiểm soát tại thời điểm đóng dự án:

| Loại (Type) | Mô tả vấn đề / Rủi ro | Mức độ tác động | Kế hoạch giải quyết (Action Plan) | Người xử lý | Trạng thái |
| :---: | :--- | :---: | :--- | :---: | :---: |
| **Issue** | Rò rỉ học liệu CNTT vào lộ trình phi-IT, tràn khung Tablet `768px` và độ trễ AI Planning vượt ngưỡng `60s`. | Cao | Đã xử lý triệt để trong `12.0a`: đạt `40/40` liên kết đúng miền kế toán (`0` nhiễu CNTT), `0px` tràn ngang trên `9/9` màn hình (`1280/768/375px`) và độ trễ AI Planning trên Azure đạt `p95 = 52,0s ≤ 60s` (`18/18` mục tiêu). | Vũ Toàn Thắng & Phan Đình Duẩn | **Closed** |
| **Risk** | Nguy cơ gián đoạn mạng/API LLM khi demo trực tiếp trước Hội đồng & yêu cầu hoàn thiện cơ chế/hồ sơ tuân thủ PDPL trước bàn giao. | Trung bình | Đã chuẩn bị đầy đủ Video Demo toàn trình dự phòng, diễn tập kịch bản chuyển đổi (`12.1`–`12.2`) và hoàn tất triển khai cổng đồng thuận, quyền xuất/xóa dữ liệu cùng bộ `5` tài liệu PDPL (`12.0b`). | Vũ Toàn Thắng & Phan Đình Duẩn | **Closed** |
| **Risk** | Chi phí LLM trung bình mỗi lộ trình (`$0,0908` trong `EXP-19`) cao hơn ngưỡng mục tiêu tối ưu dài hạn (`≤ $0,015`) và tỷ lệ dự phòng (fallback) ở tổng kết tháng (`38,5%`) cần cải thiện ở bản nâng cấp. | Thấp | Đã áp dụng quản trị hạn mức quota và theo dõi chi phí trên trang quản trị cấu hình AI (`/admin/ai-config`), đồng thời ghi nhận minh bạch vào phần Giới hạn & Hướng phát triển của Báo cáo (`POST-3`). | Vũ Toàn Thắng | **Controlled** |
| **Issue** | Một số điểm tinh chỉnh trải nghiệm mức nhẹ từ UAT (lối tắt mobile cấu hình giờ rảnh, hỗ trợ song ngữ EN/VI cho mục tiêu tiếng Anh, tối ưu phiên học `< 30` phút; `0` lỗi Critical/Blocker). | Thấp | Đã phân loại rõ ở mức cải tiến hậu đồ án và đưa vào backlog phát triển tiếp theo (`POST-3`), không ảnh hưởng nghiệm thu và vận hành cốt lõi. | Phan Đình Duẩn & Vũ Toàn Thắng | **Controlled** |

---

### 5. CÁC MỐC QUAN TRỌNG SẮP TỚI (UPCOMING MILESTONES)

Tổng kết toàn bộ các mốc bàn giao chính (Deliverables) trên suốt 15 tuần thực hiện dự án đối chiếu với kế hoạch tổng thể:

| Mốc sự kiện (Milestone) | Ngày theo kế hoạch | Ngày thực tế / Dự kiến | Trạng thái |
| :--- | :---: | :---: | :---: |
| **Hoàn thành Thiết kế Kiến trúc & Database Diagram (Milestone 2)** | 08/10/2026 | 08/10/2026 | Completed |
| **Hoàn thành Sprint 1: Nền tảng, Xác thực & Cấu hình thời gian rảnh (Milestone 2.5)** | 22/10/2026 | 22/10/2026 | Completed |
| **Đóng Sprint 2: AI Planning & Approval Gate (bao gồm 6.3)** | 30/10/2026 | 30/10/2026 | Completed |
| **Hoàn thành Lát cắt lõi Sprint 3: 7.1–7.3 (Study Workspace & Overdue Recovery)** | 12/11/2026 | 12/11/2026 | Completed |
| **Hoàn thành Toàn diện Phase 7 & Phase 8: Bộ chức năng cốt lõi MVP & Tích hợp AI (Milestone 3)** | 21/11/2026 | 20/11/2026 | Completed |
| **Hoàn thành Phase 9: Kiểm thử phần mềm, Bảo mật & Đánh giá NFRs (Milestone 3.5)** | 26/11/2026 | 26/11/2026 | Completed |
| **Hoàn thành Triển khai Dùng thử & UAT ≥ 10 người dùng, SUS & 5 KPI (Milestone 4)** | 26/11/2026 | 02/12/2026 | Completed |
| **Hoàn thành Bản thảo Báo cáo Đồ án tốt nghiệp & Đồng bộ Hồ sơ thiết kế (Phase 11 — Milestone 5)** | 03/12/2026 | 03/12/2026 | Completed |
| **Hoàn thiện sau UAT, Hồ sơ nộp & Bảo vệ trước Hội đồng (Phase 12 — Milestone 6)** | 10/12/2026 | 10/12/2026 | **Completed** |

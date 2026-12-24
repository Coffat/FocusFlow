# PROJECT STATUS REPORT
## (BÁO CÁO TÌNH TRẠNG DỰ ÁN)

**Dự Án:** FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI  
**Kỳ Báo Cáo:** Tuần 14 - Từ ngày 27/11/2026 đến ngày 04/12/2026  
**Người Lập Báo Cáo:** Vũ Toàn Thắng (23110329) & Phan Đình Duẩn (23110192)  
**Gửi Đến:** ThS. Vũ Đình Bảo (Giảng viên Hướng dẫn — Khoa Công nghệ Thông tin, HCMUTE)  
**Ngày Gửi:** 04/12/2026  

---

### 1. EXECUTIVE SUMMARY (TỔNG QUAN ĐIỀU HÀNH)

Đánh giá tổng quan về "sức khỏe" dự án thông qua hệ thống đèn tín hiệu (RAG Status) sau khi đối chiếu kế hoạch WBS/Gantt và kết quả thực thi trong Tuần 14 (Hoàn tất **Milestone 4** — triển khai Closed Beta trên Azure, tổ chức thử nghiệm người dùng thực tế UAT `n = 10` đạt `5/5` KPI & SUS — và hoàn thành **Phase 11 — Milestone 5** với bản thảo đầy đủ Báo cáo Đồ án tốt nghiệp):

| Hạng mục | Trạng thái | Diễn giải ngắn gọn |
| :--- | :---: | :--- |
| **Tiến độ (Schedule)** | <span style="color:#2e7d32">●</span> **Green** | Đã thu hồi hoàn toàn phần điều chỉnh nhẹ từ Tuần 13, hoàn thành đúng hạn **Milestone 4** (`02/12/2026`) và **Milestone 5** (`03/12/2026`), đưa dự án trở lại trạng thái đúng tiến độ trước tuần hoàn thiện và bảo vệ. |
| **Phạm vi (Scope)** | <span style="color:#2e7d32">●</span> **Green** | Bám sát yêu cầu trong SRS v1.3 và bản cam kết sản phẩm, bổ sung có kiểm soát các hạng mục vận hành thực tế cần thiết gồm quản trị cấu hình nhà cung cấp AI động (không dùng dữ liệu giả lập) và hoàn thiện cổng thanh toán PayOS VietQR. |
| **Chất lượng (Quality)** | <span style="color:#2e7d32">●</span> **Green** | Đạt **`5/5` KPI nghiệm thu** trong đợt UAT (`n = 10`: TSR `94,0%`, SUS `80,25/100`), vượt qua kiểm thử tải k6 (`20 VU`: `p95 = 16,9 ms`, `0` lỗi), đánh giá AI 5 tầng đa miền `EXP-19` và các cổng chất lượng CI (`0` vi phạm kiến trúc, `0` bí mật lộ). |
| **Rủi ro (Risk)** | <span style="color:#f57c00">●</span> **Amber** | Đóng thành công rủi ro quá tải công việc song song và rủi ro chưa tích hợp thanh toán từ Tuần 13; tuy nhiên còn 1 vấn đề tác động cao đang mở từ UAT và `EXP-19` (độ trễ AI Planning `p95 = 70,09s > 60s` vượt NFR, tràn khung Tablet `768px`, rò rỉ học liệu CNTT vào lộ trình phi-IT), đã được khoanh vùng để xử lý ngay trong hạng mục `12.0` đầu Tuần 15. |

**Chú thích:**
- <span style="color:#2e7d32">●</span> **Green (Xanh):** Ổn định, đúng tiến độ, không có vấn đề lớn cản trở.
- <span style="color:#f57c00">●</span> **Amber (Vàng):** Có rủi ro tiềm ẩn hoặc điều chỉnh nhẹ tiến độ có kiểm soát, cần theo dõi sát.
- <span style="color:#c62828">●</span> **Red (Đỏ):** Vấn đề nghiêm trọng, trượt hạn hoặc có lỗi chặn cần sự can thiệp ngay lập tức từ cấp trên.

---

### 2. HOẠT ĐỘNG ĐÃ HOÀN THÀNH TRONG KỲ (ACCOMPLISHMENTS)

Tuần 14 hoàn thành trọn vẹn khối lượng triển khai dùng thử, thử nghiệm người dùng thực tế **Milestone 4 (`10.1b`–`10.3`)** và soạn thảo hoàn chỉnh bản thảo báo cáo **Phase 11 — Milestone 5 (`11.1`–`11.5`)**:

| ID | Công việc / Hạng mục | Người phụ trách | Kết quả | Ghi chú |
| :---: | :--- | :---: | :---: | :--- |
| **10.1b** | Triển khai môi trường dùng thử (Closed Beta) trên Azure & vận hành CI/CD Staging | Phan Đình Duẩn & Vũ Toàn Thắng | Hoàn thành | Đưa hệ thống lên máy chủ Azure (`focusflow.coftech.dev`) bằng Docker Compose và Cloudflare HTTPS; cấu hình `8` mẫu email xác thực/thông báo, sao lưu định kỳ, giám sát UptimeRobot (`100%` khả dụng trong cửa sổ theo dõi) và gia cố pipeline CI/CD bảo mật (`gitleaks` `0` bí mật lộ, `import-linter` `0` vi phạm). |
| **10.1c** | Hoàn thiện vận hành thực tế: Quản trị AI động (Zero-Mock), PayOS VietQR & Bảo mật xác thực | Vũ Toàn Thắng & Phan Đình Duẩn | Hoàn thành | Loại bỏ hoàn toàn adapter giả lập khỏi mã nguồn vận hành; triển khai trang quản trị cấu hình nhà cung cấp AI động (mã hóa Fernet); hoàn thiện cổng thanh toán PayOS VietQR với giao diện tiếng Việt nhất quán; gia cố xác thực thuần HttpOnly Cookie và khắc phục lỗi cập nhật dấu thời gian cơ sở dữ liệu. |
| **10.2** | Tổ chức thử nghiệm người dùng thực tế (Closed Beta UAT, `n = 10`) & khảo sát nhu cầu (`39` phiếu) | Vũ Toàn Thắng & Phan Đình Duẩn | Hoàn thành | Mời `10` người học đa lĩnh vực (`2` CNTT, `8` phi-IT: IELTS, Kế toán, JLPT, Excel/Power BI, Digital Marketing, TOEIC, UI/UX, Agile/PMP) thực hiện trọn vẹn `5` tác vụ cốt lõi (`50` lượt) trên `3` khung màn hình (`1280px`, `768px`, `375px`); đồng thời hoàn tất khảo sát nhu cầu thực tế đạt `39` phiếu hợp lệ (vượt ngưỡng `≥ 30` phiếu). |
| **10.3** | Tổng hợp SUS, 5 KPI nghiệm thu, đánh giá AI 5 tầng (`EXP-19`) & chốt Milestone 4 | Vũ Toàn Thắng | Hoàn thành | Đạt **`5/5` KPI cam kết**: KPI-1 thời gian tạo lịch đầu tiên trung vị `4,88 phút` (`≤ 5,0 phút`), KPI-2 tỷ lệ hoàn thành nhiệm vụ `92,5%` (`49/53`, `≥ 80%`), KPI-3 tỷ lệ nhiệm vụ được xếp lịch `98,2%` (`2.485/2.530`, `≥ 95%`), KPI-4 TSR `94,0%` (`47/50`, `≥ 90%`), KPI-5 SUS trung bình `80,25/100` (trung vị `81,25`, `≥ 80`). Đánh giá AI 5 tầng `EXP-19` đạt `100%` ca biên (`20/20`), Prove Mode `TP 100% / FPR 0%`, `100%` cô lập prompt injection; kiểm thử tải k6 (`20 VU`: `p95 = 16,9 ms`, `Spike 80 VU`: `p95 = 198,0 ms`, `0` lỗi). |
| **11.1–11.5** | Hoàn thiện bản thảo Báo cáo Đồ án tốt nghiệp & đồng bộ hồ sơ thiết kế (Phase 11 — Milestone 5) | Vũ Toàn Thắng & Phan Đình Duẩn | Hoàn thành | Hoàn thành bản thảo đầy đủ `5` chương báo cáo (từ cơ sở lý thuyết SRL, phân tích thiết kế UML/SRS v1.3, hiện thực AI Harness đến thực nghiệm UAT/KPI); tổng hợp báo cáo kiểm thử (`1.009` unit BE, `964` unit FE, `166/167` tích hợp, `43/43` hộp đen API, `31/31` E2E, độ bao phủ module lõi `95,45%`), soạn thảo Mục 5.6 kê khai minh bạch & kiểm soát AI và phác thảo khung slide cùng kịch bản demo để hoàn thiện thiết kế và dựng video trong `12.1` theo đúng WBS Phase 12. |

---

### 3. KẾ HOẠCH THỰC HIỆN KỲ TỚI (PLANNED ACTIVITIES)

Danh sách công việc dự kiến trong **Tuần 15 (từ 05/12/2026 đến 11/12/2026)** — Hoàn tất **Phase 12 & Milestone 6**: xử lý triệt để các phát hiện sau UAT/EXP-19, hoàn thiện tuân thủ Bảo vệ dữ liệu cá nhân (PDPL), đóng gói hồ sơ nộp và bảo vệ Đồ án tốt nghiệp trước Hội đồng:

| ID | Công việc dự kiến | Người phụ trách | Deadline | Mức độ ưu tiên |
| :---: | :--- | :---: | :---: | :---: |
| **12.0** | **Khắc phục các phát hiện UAT/EXP-19 & gia cố tuân thủ Bảo vệ dữ liệu cá nhân (PDPL):** Bổ sung lọc học liệu theo miền phi-IT, sửa tràn ngang khung Tablet `768px`, tối ưu độ trễ AI Planning về ngưỡng `≤ 60s` và triển khai cổng đồng thuận, xuất/xóa dữ liệu cùng bộ hồ sơ tuân thủ PDPL. | Vũ Toàn Thắng & Phan Đình Duẩn | 06/12/2026 | High |
| **12.1** | **Thiết kế Slide bảo vệ & dựng Video Demo sản phẩm đầu-cuối:** Hoàn thiện bộ slide thuyết trình khoa học và dựng video demo trọn vẹn chu trình 6 bước trên môi trường thực tế làm tư liệu trình bày và phương án dự phòng. | Vũ Toàn Thắng | 07/12/2026 | High |
| **12.2** | **Tổng duyệt thuyết trình, diễn tập Demo trực tiếp & Mock Q&A:** Chạy thử toàn bộ kịch bản trình bày đúng khung thời gian, kiểm thử luồng demo trực tiếp trên Azure staging và chuẩn bị bộ câu hỏi phản biện chuyên môn. | Vũ Toàn Thắng & Phan Đình Duẩn | 08/12/2026 | High |
| **12.3** | **Tiếp thu góp ý GVHD, chốt Bản cam kết sản phẩm & đóng gói hồ sơ nộp chính thức:** Hiệu chỉnh bản cuối Báo cáo theo góp ý của GVHD, đồng bộ số liệu kiểm thử — UAT — UML và xuất trọn bộ hồ sơ nộp theo quy định Khoa CNTT. | Phan Đình Duẩn & Vũ Toàn Thắng | 09/12/2026 | High |
| **12.4** | **Bảo vệ Đồ án tốt nghiệp trước Hội đồng & Bàn giao đóng dự án:** Thuyết trình, demo trực tiếp hệ thống FocusFlow trước Hội đồng và hoàn tất thủ tục bàn giao, đóng dự án theo kế hoạch 15 tuần. | Vũ Toàn Thắng & Phan Đình Duẩn | 10/12/2026 | High |

---

### 4. QUẢN LÝ VẤN ĐỀ & RỦI RO (ISSUES & RISKS)

Theo dõi các vấn đề và rủi ro đã đóng trong Tuần 14 cùng các hạng mục phát sinh từ UAT/`EXP-19` cần xử lý dứt điểm trong Tuần 15:

| Loại (Type) | Mô tả vấn đề / Rủi ro | Mức độ tác động | Kế hoạch giải quyết (Action Plan) | Người xử lý | Trạng thái |
| :---: | :--- | :---: | :--- | :---: | :---: |
| **Risk** | Khối lượng công việc Tuần 14 tập trung cao khi triển khai song song thử nghiệm người dùng (`n = 10`) và hoàn thiện bản thảo báo cáo. | Trung bình | Đã triển khai staging sớm, phân công song song hợp lý giữa vận hành UAT và viết báo cáo, hoàn tất đúng hạn cả Milestone 4 và Milestone 5. | Vũ Toàn Thắng & Phan Đình Duẩn | **Closed** |
| **Risk** | Phạm vi bản dùng thử chưa tích hợp cổng thanh toán trực tuyến thật. | Thấp | Đã hoàn thiện tích hợp cổng thanh toán PayOS VietQR trên giao diện tiếng Việt nhất quán và kiểm thử đầy đủ cơ chế bảo mật webhook. | Phan Đình Duẩn & Vũ Toàn Thắng | **Closed** |
| **Issue** | Kết quả UAT và `EXP-19` ghi nhận rò rỉ học liệu CNTT vào một số lộ trình phi-IT, tràn khung ngang nhẹ trên màn hình Tablet `768px` và độ trễ AI Planning đợt đo đầu (`p95 = 70,09s`) vượt ngưỡng `≤ 60s`. | Cao | Ưu tiên xử lý ngay trong `12.0` đầu Tuần 15: thêm bộ lọc học liệu theo miền và chuỗi tìm kiếm đa tầng, chuẩn hóa bố cục responsive `768px`, tối ưu pipeline AI Planning trên Azure và đo kiểm lại đạt ngưỡng `≤ 60s`. | Vũ Toàn Thắng & Phan Đình Duẩn | **Open** |
| **Risk** | Nguy cơ gián đoạn mạng hoặc API LLM bên thứ ba khi demo trực tiếp trước Hội đồng, đồng thời cần hoàn thiện cơ chế kỹ thuật và bộ hồ sơ tuân thủ Luật Bảo vệ dữ liệu cá nhân (PDPL) trước bàn giao. | Trung bình | Dựng Video Demo dự phòng toàn trình và diễn tập sẵn kịch bản chuyển đổi trong `12.1`–`12.2`; hoàn tất cổng đồng thuận, quyền xuất/xóa dữ liệu và bộ tài liệu PDPL trong `12.0`. | Vũ Toàn Thắng & Phan Đình Duẩn | **Open** |

---

### 5. CÁC MỐC QUAN TRỌNG SẮP TỚI (UPCOMING MILESTONES)

Theo dõi các mốc bàn giao chính (Deliverables) đối chiếu với tiến độ kế hoạch tổng thể:

| Mốc sự kiện (Milestone) | Ngày theo kế hoạch | Ngày thực tế / Dự kiến | Trạng thái |
| :--- | :---: | :---: | :---: |
| **Hoàn thành Thiết kế Kiến trúc & Database Diagram (Milestone 2)** | 08/10/2026 | 08/10/2026 | Completed |
| **Hoàn thành Sprint 1: Nền tảng, Xác thực & Cấu hình thời gian rảnh (Milestone 2.5)** | 22/10/2026 | 22/10/2026 | Completed |
| **Đóng Sprint 2: AI Planning & Approval Gate (bao gồm 6.3)** | 30/10/2026 | 30/10/2026 | Completed |
| **Hoàn thành Lát cắt lõi Sprint 3: 7.1–7.3 (Study Workspace & Overdue Recovery)** | 12/11/2026 | 12/11/2026 | Completed |
| **Hoàn thành Toàn diện Phase 7 & Phase 8: Bộ chức năng cốt lõi MVP & Tích hợp AI (Milestone 3)** | 21/11/2026 | 20/11/2026 | Completed |
| **Hoàn thành Phase 9: Kiểm thử phần mềm, Bảo mật & Đánh giá NFRs (Milestone 3.5)** | 26/11/2026 | 26/11/2026 | Completed |
| **Hoàn thành Triển khai Dùng thử & UAT ≥ 10 người dùng, SUS & 5 KPI (Milestone 4)** | 26/11/2026 | 02/12/2026 | **Completed** |
| **Hoàn thành Bản thảo Báo cáo Đồ án tốt nghiệp & Đồng bộ Hồ sơ thiết kế (Phase 11 — Milestone 5)** | 03/12/2026 | 03/12/2026 | **Completed** |
| **Hoàn thiện sau UAT, Hồ sơ nộp & Bảo vệ trước Hội đồng (Phase 12 — Milestone 6)** | 10/12/2026 | 10/12/2026 *(Dự kiến)* | **On-track** |

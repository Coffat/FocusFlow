# Đề xuất sửa trích dẫn và mô tả mật mã

Trạng thái: **đề xuất**, chưa sửa SRS/ADR hoặc tự gán commit sửa. Đối soát 04/12/2026, nguồn phát hiện là audit rubric-v2-consistency/01 và 07; không coi mọi số liệu audit là đã tự đọc full paper.

| Vị trí hiện có | Vấn đề | Đề xuất / nguồn |
|---|---|---|
| docs/requirements/user-survey-and-benchmarking.md:481; các bản WBS liên quan | RFC 5545 gán sai tác giả | Dùng B. Desruisseaux (Ed.), Sep 2009, [RFC Editor](https://www.rfc-editor.org/rfc/rfc5545.html). Đã mở bản chuẩn và đối chiếu header |
| Cùng file:475 | DOI Science ghi aau7958 | Đề xuất aav7958 theo audit: [DOI](https://doi.org/10.1126/science.aav7958). Endpoint không đọc được trong phiên này; cần mở bản publisher/author và kiểm full text trước khi kết luận số liệu bỏ học |
| Cùng file:131,380,450 và business-goals-and-kpis.md:350 | 73,7% gán cho học qua tài nguyên online | Nguồn chính thức [SO Survey 2023](https://survey.stackoverflow.co/2023/) ghi tăng từ 70% lên 80%; không dùng số VS Code làm tỷ lệ tự học. Cần giữ đúng mẫu khảo sát và năm 2023 |
| user-survey-and-benchmarking.md:169,381 và business-goals-and-kpis.md:351 | 23m15s gán trực tiếp cho CHI'05 | Chưa đọc full paper trong phiên này; đề xuất tạm đánh dấu chưa xác minh, đối chiếu bài gốc trước. Không thay bằng số khác hoặc bài phỏng vấn thứ cấp mà vẫn gọi là số liệu từ paper |
| ADR-008:52,56 và docs/decisions/README.md | Fernet được gọi AES-256-GCM | [cryptography Fernet, Implementation](https://cryptography.io/en/latest/fernet/#implementation): AES-CBC với key AES 128 bit, PKCS7, HMAC-SHA256; khóa Fernet 32 byte không có nghĩa AES-256-GCM. Đã đọc tài liệu chính thức |

Khi nhóm duyệt: sửa đồng bộ bản MD/DOCX được nộp, gắn citation vào thân bài, lưu SHA sửa thực tế rồi kiểm git cat-file -e SHA^{commit}. Không lấy hash baseline/audit làm hash sửa trích dẫn.

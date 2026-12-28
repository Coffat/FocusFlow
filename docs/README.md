# Tài liệu FocusFlow (`docs/`)

Mục lục các nhóm tài liệu chính thức được quản lý trong repository FocusFlow.

| Thư mục / Tệp | Nội dung chính |
|---|---|
| [`srs/`](srs/) | Đặc tả yêu cầu phần mềm gốc ([`srs.md`](srs/srs.md) — SRS v1.3, nguồn chân lý nghiệp vụ UC-01..UC-28) và các đề xuất mở rộng (`proposals/`). |
| [`requirements/`](requirements/) | Yêu cầu bổ sung và tài liệu phân tích nghiệp vụ liên quan. |
| [`architecture/`](architecture/) | Kiến trúc hệ thống (arc42), mô hình C4, AI Learning Intelligence Harness và quy trình CI/CD. |
| [`decisions/`](decisions/) | Các Bản ghi Quyết định Kiến trúc (`ADR-001` đến `ADR-010`). |
| [`database/`](database/) | Thiết kế cơ sở dữ liệu, lược đồ vật lý (`schema.sql`) và từ điển dữ liệu (`data-dictionary.md`). |
| [`uml/`](uml/) | Mã nguồn sơ đồ UML (`.puml`, `.drawio`, `_style/`), đặc tả yêu cầu/use case, ERD và ma trận truy vết (`11-traceability.md`). |
| [`engineering/`](engineering/) | Chuẩn chất lượng engineering harness (`harness-quality.md`) và sổ theo dõi nợ kỹ thuật (`tech-debt-register.md`). |
| [`testing/`](testing/) | Kế hoạch kiểm thử (`test-plan.md`), báo cáo kiểm thử (`docs_ute/07_minh_chung/tai_lieu_pdf/test-report-2026-12.pdf`), danh mục ca kiểm thử/lỗi (`catalog/`, `docs_ute/07_minh_chung/tai_lieu_pdf/defect-log.pdf`), phân tích white-box, chỉ số chất lượng, UAT/SUS và kịch bản usability. |
| [`evidence/`](evidence/) | Tóm tắt và mục lục bằng chứng kiểm chứng hệ thống (`README.md` và các tệp dữ liệu nhẹ). |
| [`experiments/`](experiments/) | Báo cáo đánh giá thực nghiệm AI tiêu chuẩn ([lần đo mới nhất 25/12](../docs_ute/07_minh_chung/tai_lieu_pdf/exp_19_five_layer_eval_rerun_2026-12-25.pdf), [lần đầu 09/12](../docs_ute/07_minh_chung/tai_lieu_pdf/exp_19_five_layer_eval_report.pdf)). |
| [`operations/`](operations/) | Hướng dẫn vận hành và triển khai staging (`docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf`). |
| [`compliance/`](compliance/) | Tài liệu tuân thủ bảo vệ dữ liệu cá nhân (PDPL). |
| [`survey/`](survey/) | Dữ liệu khảo sát người dùng thực tế (`khao-sat-thuc-2026-12-22.csv`). |
| [`design.md`](design.md) | Tài liệu định hướng thiết kế giao diện và trải nghiệm người dùng. |
| [`ai-usage-log.md`](ai-usage-log.md) | Nhật ký kê khai và kiểm soát sử dụng AI trong quá trình phát triển. |

> **Lưu ý về tệp cục bộ / sinh tự động:** Các ảnh PNG render từ PlantUML (`docs/uml/**/*.png`), ảnh chụp màn hình nặng, nhật ký thực nghiệm cũ (`*.jsonl`, `scheduled_eval_7d/`) và các báo cáo tạm/một lần được lưu tại `docs/_local/` (đã được loại trừ trong `.gitignore`).

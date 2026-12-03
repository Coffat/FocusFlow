# Nhật ký sử dụng AI

## 03/12/2026 • Đợt cải tiến Rubric CNPM v2

Codex hỗ trợ đối chiếu kế hoạch refactor với mã nguồn, bổ sung test hồi quy, sửa lỗi và chạy cổng chất lượng cục bộ. Yêu cầu đầu vào gồm sáu lỗi BUG-W4, giữ schema hiện tại, dùng mock AI trong CI và giữ các quyết định cần duyệt trước các thay đổi bên ngoài repo.

| Đề xuất hoặc giả định đã kiểm | Kết quả thực tế | Bằng chứng |
|---|---|---|
| Baseline có 13 file được đánh dấu xóa | Working tree lúc bắt đầu có 12 file tài liệu ở trạng thái `D` | `git status --short` tại `ebe5467` |
| Chép cấu hình `@defer` từ Landing | Dùng `Manual` và render đầy đủ các block giúp test điều khiển việc tải | 19 test FAQ, Features và How It Works |
| Tăng coverage bằng test factory | Bổ sung test factory, thứ tự khởi tạo và nhánh solver để đo được 95,74% tổng hợp | Báo cáo coverage backend |
| Dashboard response tên `DashboardSummaryResponse` | OpenAPI sinh `DashboardSummaryResponseDTO` | `scripts/check-api-contract.sh` |
| Danh sách nợ kỹ thuật có 29 file | Kiểm kê mã viết tay ở working tree cho 28 file trên 1.000 dòng | [Tech Debt Register](engineering/tech-debt-register.md) |
| Workflow v2 đã ghi JSON khi chạy module | Module trước đây định nghĩa dữ liệu nhưng chưa in báo cáo; bổ sung đầu ra gồm 120 kịch bản | `backend/tests/ai_evals/golden_ai_workflows_v2.py` |

Các điểm trên ghi nhận sai lệch cụ thể giữa kế hoạch, đề xuất triển khai và repo. Chỉ ghi tên người review và hash khi có review và commit thực tế trên GitHub.

## Kiểm soát đầu ra

| Giai đoạn | Kiểm soát |
|---|---|
| Phạm vi | Đối chiếu SRS và mô tả lỗi trước khi sửa nghiệp vụ |
| Thiết kế | Kiểm ranh giới bounded context và hợp đồng dữ liệu |
| Hồi quy | Tái hiện trước khi vá, chạy lại đúng ca sau thay đổi |
| Chất lượng | Ruff, mypy, import-linter, Angular compiler, lint và Vitest |
| AI | Golden eval offline, kiểm quota và dữ liệu đầu vào theo từng tính năng |
| Phát hành | Bổ sung review chéo, smoke trên VPS và UAT theo bằng chứng phát sinh |

Mock AI phục vụ demo và CI. Các chỉ số đo năng lực Gemini từ thực nghiệm trước cần ghi rõ model, gateway, cấu hình, nguồn chi phí và điều kiện tái lập trong báo cáo thực nghiệm.

# FocusFlow — Bộ mô hình phân tích & thiết kế UML (v3.1, 22/12/2026)

Bộ sơ đồ được dựng lại theo quy trình 11 bước, mỗi sơ đồ **suy ra** từ bước trước (yêu cầu → use case → đặc tả → activity → domain → BCE → sequence → design class → ERD → state/kiến trúc → truy vết). Chuẩn: OMG UML 2.5.1, Cockburn (đặc tả), Larman (domain model, GRASP), Jacobson (BCE), ERD chân chim.

Nguồn: SRS `docs/srs/srs.md` (nội dung v1.9), đề xuất `docs/srs/proposals/2026-12-*.md`, code `backend/src/` và migration head `0028_drop_notification_prefs` (40 bảng).

## 1. Thành phần

| Bước | Thư mục | Nội dung | Số sơ đồ |
|---|---|---|---|
| 1. Yêu cầu | `01-requirements/requirements.md` | 50 FR, 12 NFR, 12 BUSR, 8 OS | — |
| 2. Use case | `02-use-case/` | `uc-00-overview` (use case mức tóm tắt) + `uc-01` … `uc-06` theo phân hệ | 7 |
| 3. Đặc tả | `03-specification/` | Danh mục 51 UC, mâu thuẫn tài liệu C1–C7, đặc tả Cockburn 6 phân hệ | — |
| 4. Activity | `04-activity/<phân hệ>/act-<UC>.puml` | 1 sơ đồ / UC, swimlane actor – hệ thống – hệ thống ngoài | 51 |
| 5. Domain | `05-domain/` | `domain-class-core.drawio`, `domain-class-support.drawio` (entity + enumeration, chia vùng) + context map; `domain-model.md` (bảng ứng viên → quyết định) | 3 |
| 6. BCE | `06-bce/<phân hệ>/bce-<UC>.puml` | Robustness 1 sơ đồ / UC (ICONIX) | 51 |
| 7. Sequence | `07-sequence/<phân hệ>/seq-<UC>.puml`, `grasp.md` | Mức thiết kế, tên lớp thật trong code; bảng GRASP | 51 |
| 8. Design class | `08-design-class/`, `patterns.md` | Kiến trúc lớp Hexagonal + 12 sơ đồ theo cụm chức năng (≤ 5 use case/sơ đồ); mẫu thiết kế | 13 |
| 9. ERD | `09-erd/`, `mapping.md` | Tổng quan mức context + 5 ERD chi tiết; ánh xạ, chuẩn hóa | 6 |
| 10. State & kiến trúc | `10-state-architecture/` | 10 state machine, component, deployment | 12 |
| 11. Truy vết | `11-traceability.md` | UC ↔ FR ↔ lớp ↔ bảng ↔ test, chỗ còn thiếu | — |

**Tổng: 194 sơ đồ** (192 PlantUML + 2 draw.io), mỗi file nguồn có `.png` cùng tên. Phân hệ: `01-account`, `02-planning`, `03-execution`, `04-evaluation`, `05-adaptation`, `06-administration`.

## 2. Quy ước

- **Use case**: actor chính trái, hệ thống ngoài phải; `⏱` = TimeEvent, nối actor thụ hưởng (không actor "Time"). `«include»` chỉ UC-PLAN-09; `«extend»` có extension point + điều kiện (PLAN-06 → PLAN-04, EXEC-06 → EXEC-02, EVAL-03 → EVAL-02).
- **Activity**: hình thoi chứa câu hỏi, guard `[..]` đặt trên cạnh ra; ≥ 3 nhánh dùng `switch`; trong một nhánh luồng chỉ đi một chiều giữa các swimlane (actor → hệ thống → hệ thống ngoài), đổi lane sau khi hội tụ; `partition "Một giao dịch"` = một `AsyncUnitOfWork`.
- **Bố cục**: use case xếp actor chính trái, actor phụ phải, đường vuông góc; BCE hình quạt actor → boundary → control → entity; design class xếp tầng UseCase → Service/Port → Domain.
- **Sequence**: Actor → UI → router (`boundary`) → `*UseCase` (`control`) → Entity / Domain Service → Port → hệ thống ngoài. Tên lớp khớp code; tên phương thức của Port là tên mức thiết kế (xem `07-sequence/grasp.md` §7.1).
- **Domain**: vẽ bằng draw.io; thuộc tính có kiểu, enumeration tách riêng, thoi đặc = composition, thoi rỗng = tham chiếu, chỉ ghi phương thức truy vấn nghiệp vụ; điều kiện dẫn xuất (OVERDUE, BLOCKED, STALLED, DORMANT) không thành lớp/cột.
- **ERD**: theo ORM/Alembic, không theo `docs/database/schema.sql`.
- Style chung: `_style/focusflow.iuml`.

## 3. Render lại

```bash
cd docs/uml && find . -name '*.puml' -print | xargs java -DPLANTUML_LIMIT_SIZE=8192 -jar ~/.plantuml/plantuml.jar -tpng
```

Cần Java 17+ và Graphviz. `PLANTUML_LIMIT_SIZE=8192` để ảnh rộng hơn 4096 px (vd. `seq-UC-EXEC-04`) không bị cắt. Thêm `-tsvg` để có ảnh vector.

## 4. Phát hiện cần chủ sở hữu tài liệu xử lý (không tự sửa — AGENTS §3, §8)

| # | Phát hiện | Tài liệu cần cập nhật |
|---|---|---|
| 1 | UC-EXEC-06 và UC-ADAPT-04 đã có use case backend. | — |
| 2 | 7 chức năng có code/đề xuất nhưng chưa có FR: đổi mật khẩu, thông báo, xuất dữ liệu, quyền riêng tư/đồng ý, review tháng, cấu hình AI, danh mục gói. | SRS §7 |
| 3 | Xóa tài khoản chấp nhận mật khẩu **hoặc** OTP; SRS chỉ nêu mật khẩu (C6). | SRS FR-PROFILE-002 |
| 4 | `schema.sql` đã có `user_consents`, `audit_logs`, `users.deleted_at` (C7). | — |
| 5 | SRS §3.2, §12 và một số tài liệu (`docs/architecture/*`, `docs/database/*`, `.agents/skills/srs-trace`, `.agents/skills/usecase-analyst`) còn trỏ đường dẫn UML cũ. | Thay bằng đường dẫn trong bảng §1 |

**Cập nhật 22/12/2026** — khớp lại với code và SRS v1.6: lưu trữ lộ trình không hủy Task và không phát event; Người học không có thao tác hủy đề xuất (bản không áp dụng vẫn là `DRAFT` tới khi bị thay thế); đúc kết còn nợ không có hạn 24 giờ; kết thúc phiên bình thường thì Task chưa xong giữ ngày học.

**Cập nhật 23/12/2026** — khớp với SRS v1.7: kết thúc phiên, kể cả dừng sớm, bắt buộc có đúc kết; thoát hoặc mất kết nối thì phiên đóng ở `CANCELLED` và chưa được tính; `pending_takeaway` chỉ gắn khi đạt OS-01 và không chặn phiên mới.

**Cập nhật 26/12/2026** — khớp với SRS v1.9 và mã nguồn: What-if không gọi LLM; UC-EXEC-06 và UC-ADAPT-04 đã có use case backend; lưu lộ trình thủ công tạo `DRAFT` rồi mới Apply; đổi giờ rảnh không tự sinh bản nháp; đặt lại mật khẩu bằng OTP hạn 5 phút; Tầng 3 timeout 10 giây; Domino Shift dùng Tầng 2 của UC-PLAN-09; bỏ tùy chọn bật/tắt email nhắc quá hạn vì hệ thống không có tùy chọn này; xuất dữ liệu có ghi `audit_logs`.

## 5. Lưu trữ

Các bộ sơ đồ cũ (`_archive/legacy`, `_archive/v2`, `_archive/v3-domain`) đã gỡ khỏi cây thư mục; xem lại trong lịch sử git tại commit `b729db84`.

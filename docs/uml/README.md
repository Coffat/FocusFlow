# FocusFlow — Bộ mô hình UML (v2, 12/2026)

Chuẩn: OMG UML 2.5.1 · Cockburn (đặc tả UC) · Larman/Evans (lớp miền). Nguồn nghiệp vụ: `docs/srs/srs-v1.3.md` (nội dung v1.4) và các đề xuất trong `docs/srs/proposals/`.

## 1. Thành phần

| Loại | Vị trí | Số lượng |
|---|---|---|
| Danh mục UC, actor, truy vết, mâu thuẫn tài liệu | `use-cases/use-case-catalog.md` | 48 UC, 8 actor |
| Đặc tả UC (Cockburn) | `use-cases/specifications/01-account.md` … `06-administration.md` | 6 file |
| Use Case Diagram | `use-cases/diagrams/uc-00-overview.puml` + `uc-01` … `uc-06` | 7 sơ đồ |
| Domain Class Diagram | `domain-model/domain-class-diagram.puml` (+ `domain-model.md`) | 1 sơ đồ |
| Activity Diagram | `activity/<phân hệ>/act-<UC>.puml` | 48 sơ đồ |
| Sequence Diagram | `sequence/<phân hệ>/seq-<UC>.puml` | 48 sơ đồ |
| Style dùng chung | `_style/focusflow.iuml` | — |

Mỗi `.puml` có ảnh `.png` cùng tên cạnh nó. Phân hệ: `01-account`, `02-planning`, `03-execution`, `04-evaluation`, `05-adaptation`, `06-administration`.

## 2. Quy ước

- **Use case**: actor chính bên trái, actor phụ (hệ thống ngoài) bên phải; đường nối không mũi tên (association). `⏱` = kích hoạt bởi TimeEvent, nối với actor thụ hưởng (SRS §3.1, không dùng actor “Time”). `<<include>>` chỉ dùng cho UC-PLAN-09; `<<extend>>` có extension point và điều kiện.
- **Activity**: swimlane theo actor / Hệ thống FocusFlow / hệ thống ngoài; mọi decision có guard đầy đủ; `partition` đánh dấu một giao dịch nguyên tử.
- **Sequence**: mức phân tích BCE — `boundary` (màn hình/endpoint), `control` (use case, engine, AI Harness), `entity` (đối tượng miền), `<<system>>` (hệ thống ngoài). Luồng AI dài chạy nền (Taskiq) và báo kết quả qua SSE; `ref` trỏ tới UC dùng chung.
- **Domain**: chỉ đối tượng nghiệp vụ và thuộc tính định nghĩa; chi tiết bảng nằm ở `docs/database/`.

## 3. Render lại

```bash
java -jar ~/.plantuml/plantuml.jar -tpng docs/uml/use-cases/diagrams/*.puml docs/uml/domain-model/*.puml docs/uml/activity/*/*.puml docs/uml/sequence/*/*.puml
```

Cần Java 17+ và Graphviz (`dot`). Thêm `-tsvg` nếu muốn ảnh vector.

## 4. Liên kết cần cập nhật trong SRS (không tự sửa — AGENTS §8)

| Vị trí SRS | Link cũ | Thay bằng |
|---|---|---|
| §3.2 NOTE | `docs/uml/use-case-specifications.md` (47 UC) | `docs/uml/use-cases/use-case-catalog.md` + `specifications/` (48 UC) |
| §3.2 NOTE | `docs/uml/use-cases/use-case-diagram.puml`, `uc-mod-0x-*.puml` | `docs/uml/use-cases/diagrams/uc-00…uc-06` |
| §12 | `docs/uml/class-diagrams/class-diagram.puml`, `images/FocusFlow_Class_Diagram.png` | `docs/uml/domain-model/domain-class-diagram.puml` |

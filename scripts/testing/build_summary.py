"""Export the short Vietnamese Word report using bundled python-docx."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    catalog = json.loads((ROOT / "docs/testing/catalog/test-catalog.json").read_text())
    defects = json.loads((ROOT / "docs/testing/catalog/defects.json").read_text())
    cleanup = json.loads(
        (ROOT / "docs/testing/catalog/cleanup-manifest.json").read_text()
    )
    coverage = ET.parse(ROOT / "artifacts/quality/coverage.xml").getroot()
    report = Document()
    section = report.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = section.left_margin = (
        section.right_margin
    ) = Inches(0.8)
    for name, size in (
        ("Normal", 12),
        ("Title", 18),
        ("Heading 1", 15),
        ("Heading 2", 13),
    ):
        style = report.styles[name]
        style.font.name, style.font.size = "Times New Roman", Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for attr in list(fonts.attrib):
            if attr.endswith("Theme"):
                del fonts.attrib[attr]
        for script in ("ascii", "hAnsi", "eastAsia", "cs"):
            fonts.set(qn(f"w:{script}"), "Times New Roman")
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.line_spacing = 1.08
    for border in report.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")

    def paragraph(text: str) -> None:
        report.add_paragraph(text)

    def table(
        headers: list[str], rows: list[list[object]], widths: list[float]
    ) -> None:
        grid = report.add_table(rows=1, cols=len(headers))
        grid.autofit = False
        grid.style = "Table Grid"
        for cell, label, width in zip(grid.rows[0].cells, headers, widths, strict=True):
            cell.text = label
            cell.width = Inches(width)
            for run in cell.paragraphs[0].runs:
                run.bold = True
        repeat = OxmlElement("w:tblHeader")
        grid.rows[0]._tr.get_or_add_trPr().append(repeat)
        for row in rows:
            for cell, value, width in zip(
                grid.add_row().cells, row, widths, strict=True
            ):
                cell.text = str(value)
                cell.width = Inches(width)
                for para in cell.paragraphs:
                    para.paragraph_format.space_after = Pt(3)
                    for run in para.runs:
                        run.font.size = Pt(10.5)
        for row in grid.rows:
            for cell in row.cells:
                margins = OxmlElement("w:tcMar")
                for edge in ("top", "left", "bottom", "right"):
                    elem = OxmlElement(f"w:{edge}")
                    elem.set(qn("w:w"), "65")
                    elem.set(qn("w:type"), "dxa")
                    margins.append(elem)
                cell._tc.get_or_add_tcPr().append(margins)

    report.add_paragraph("FocusFlow — Báo cáo kiểm thử tóm tắt", "Title")
    paragraph(
        "Ngày kiểm thử: 13/12/2026. Phạm vi: backend, frontend và các luồng đầu cuối; vai trò Learner, Administrator, Guest và tích hợp ngoại vi mô phỏng."
    )
    report.add_heading("1. Phạm vi và phương pháp", level=1)
    paragraph(
        f"Bộ testcase truy vết {len(catalog['use_cases'])} UC lõi theo docs/uml/use-case-specifications.md và 83 FR/BUSR/NFR/OS/EVAL theo SRS để đối chiếu. AGENTS.md/skill còn ghi 28 UC, cần cập nhật. File mẫu Group10 chỉ cung cấp phương pháp."
    )
    paragraph(
        "Blackbox áp dụng phân vùng tương đương, giá trị biên, bảng quyết định, chuyển trạng thái, kiểm tra quyền sở hữu, concurrency và lỗi tích hợp. Whitebox sử dụng unit/integration tests, CFG, độ phức tạp V(G), các input vectors cho basis paths và inventory định nghĩa–sử dụng biến."
    )
    vector_count = sum(len(g["witnesses"]) for g in catalog["whitebox_cfg"])
    path_count = sum(len(g["structural_paths"]) for g in catalog["whitebox_cfg"])
    table(
        ["Nội dung", "Số lượng", "Diễn giải"],
        [
            [
                "Blackbox chức năng",
                sum(c["requirement"].startswith("FR-") for c in catalog["blackbox"]),
                "Có dữ liệu, bước thực hiện, expected và ID truy vết.",
            ],
            [
                "NFR và UAT/benchmark",
                sum(
                    not c["requirement"].startswith("FR-") for c in catalog["blackbox"]
                ),
                "Bao gồm performance, bảo mật, responsive, a11y, SUS và chi phí.",
            ],
            [
                "Whitebox chuyên sâu",
                f"{vector_count} vectors / {path_count} paths",
                f"{len(catalog['whitebox_cfg'])} hàm; có expected/actual, trace và pytest node.",
            ],
            [
                "Automated inventory",
                len(catalog["automated_inventory"]),
                "Inventory từ source; không phải toàn bộ là test mới hoặc số executions.",
            ],
        ],
        [1.8, 1.4, 3.7],
    )
    paragraph(
        "Các ca blackbox trong Excel mặc định NOT RUN cho tới khi có bằng chứng đủ từng bước. Kết quả automated được ghi riêng theo JUnit; không tự gán PASS cho cả một yêu cầu từ một test xanh."
    )

    report.add_heading("2. Môi trường và kết quả thực thi", level=1)
    paragraph(
        "Môi trường QA tách biệt: PostgreSQL 16 pgvector (head 0023), Redis 7, Mailpit, HTTP LLM stub, Taskiq worker/scheduler và Chromium. Không gọi thanh toán thật. Host Python 3.14, container Python 3.12; frontend dùng Node bundled."
    )
    rows = []
    labels = {
        "backend.xml": "Backend unit + AI eval",
        "backend-perf.xml": "Backend performance riêng",
        "integration-verified.xml": "Backend integration",
        "e2e-effective.xml": "Playwright E2E (kết quả cuối theo node)",
    }
    for run in catalog["executions"]:
        rows.append(
            [
                labels.get(Path(run["artifact"]).name, Path(run["artifact"]).name),
                run.get("PASS", 0),
                run.get("FAIL", 0) + run.get("ERROR", 0),
                run.get("SKIPPED", 0),
            ]
        )
    frontend_log = (
        ROOT / "artifacts/quality/test-audit/frontend-final.log"
    ).read_text()
    frontend_result = re.search(r"Tests\s+(\d+) passed", frontend_log)
    if frontend_result is None:
        raise ValueError("Frontend result is missing; do not invent a pass count")
    rows.append(["Frontend unit/component", int(frontend_result[1]), 0, 0])
    table(["Bộ kiểm tra", "Pass", "Fail/Error", "Skipped"], rows, [3.6, 1.0, 1.2, 1.1])
    paragraph(
        "Frontend lint, production build và backend ruff/mypy/import-linter được kiểm tra qua quality gates; chi tiết lần chạy, warning và trạng thái cuối nằm trong gói bằng chứng. Test bị skip không được tính là pass."
    )
    paragraph(
        f"Coverage XML của ba module lõi: statement {float(coverage.get('line-rate', '0')):.2%}; branch {float(coverage.get('branch-rate', '0')):.2%}. Gate pytest-cov hiện kiểm tỷ lệ gộp statement + branch, không tương đương gate branch>=95% cho từng module."
    )
    table(
        ["Module lõi", "Statement", "Branch"],
        [
            [
                str(c.get("filename")).split("/")[-1],
                f"{float(c.get('line-rate', '0')):.2%}",
                f"{float(c.get('branch-rate', '0')):.2%}",
            ]
            for c in coverage.iter("class")
        ],
        [4.4, 1.25, 1.25],
    )

    report.add_heading("3. Defect và giới hạn kiểm chứng", level=1)
    for defect in defects:
        if defect["status"] == "OPEN":
            paragraph(f"{defect['id']} ({defect['severity']}): {defect['title']}.")
    paragraph(
        "70 vectors kiểm đủ 54 paths của 19 CFG ở mức statement; AND/OR và callee không mở rộng. Chưa chứng minh all-condition/all-DU-paths toàn hệ thống; LLM thật, uptime, SUS và chi phí cần dữ liệu thực tế."
    )

    report.add_heading("4. Dọn bộ test và tài liệu bàn giao", level=1)
    counts = {
        action: sum(row["action"] == action for row in cleanup)
        for action in ("MOVE", "SPLIT", "DEDUP", "DELETE")
    }
    paragraph(
        f"Đã ghi manifest cho {counts['MOVE']} thao tác chuyển/đổi tên, {counts['SPLIT']} thao tác tách test cần hạ tầng, {counts['DEDUP']} bản sao helper được dùng chung và {counts['DELETE']} package rỗng được xóa. Giữ regression/assertions và các thay đổi sẵn có của người dùng; chỉ gộp helper trùng hoặc xóa package rỗng."
    )
    paragraph(
        "Excel kèm theo chứa chi tiết testcase, traceability, CFG/DU, defects và manifest dọn test. README tại docs/testing hướng dẫn chạy lại; PSV/JSON và scripts/testing dùng để tái tạo bản xuất."
    )
    paragraph(
        f"Snapshot: commit {catalog['commit'][:12]} với thay đổi chưa commit. SHA256 SRS và đặc tả 47 UC lưu trong catalogue. Defect sản phẩm chưa sửa; chưa kết luận nghiệm thu."
    )
    footer = section.footer.paragraphs[0]
    footer.add_run("FocusFlow QA — 13/12/2026    ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    output = (
        ROOT
        / "docs/testing/outputs/focusflow-qa-2026-12-13/FocusFlow-BaoCaoKiemThu-TomTat.docx"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    report.save(output)
    print(output)


if __name__ == "__main__":
    main()

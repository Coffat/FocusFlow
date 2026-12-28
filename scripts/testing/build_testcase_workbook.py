"""Xuất FocusFlow-Testcases.xlsx: mỗi ca một trang theo template Testcase_01.

Dữ liệu lấy nguyên từ docs/testing/catalog/test-catalog.json, không chạy lại ca nào.
Cần openpyxl. Cách dùng (từ gốc repo):
    python scripts/testing/build_testcase_workbook.py --template "<template.xlsx>" --output <tệp.xlsx>
"""

from __future__ import annotations

import argparse
import json
import math
import re
from copy import copy
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.hyperlink import Hyperlink

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "docs/testing/catalog/test-catalog.json"
TEAM = "Nhóm FocusFlow"
THANG, DUAN = "Vũ Toàn Thắng", "Phan Đình Duẩn"
STATUSES = ("Pass", "Fail", "Not Executed")
FIRST_STEP, LAST_STEP = 18, 23

# Lỗi tách chữ có sẵn trong catalog; chỉ sửa phần mô tả, không sửa kết quả thực tế.
TYPOS = [
    ("Re direct", "Redirect"), ("re direct", "redirect"), ("tab le", "table"),
    ("OA uth", "OAuth"), ("Web Cal", "WebCal"), ("Argon 2 id", "Argon2id"),
    ("Key board", "Keyboard"), ("dia log", "dialog"), ("IP v 4 IP v 6", "IPv4, IPv6"),
    ("P 95", "P95"), ("vàexpire", "và expire"), ("Sweeperexpire", "Sweeper expire"),
]  # fmt: skip
# Nhãn kỹ thuật theo Phụ lục A của TC2.5.
TECHNIQUES = {
    "Decision table": "DT", "State transition": "ST", "Concurrency": "Đồng thời",
    "Security": "Bảo mật", "Idempotency": "Lũy đẳng", "Failure injection": "Tiêm lỗi",
    "Performance": "Hiệu năng", "Monitoring": "Giám sát", "UI matrix": "Ma trận UI",
    "Accessibility": "A11y", "Contract matrix": "Hợp đồng API", "Regression": "Hồi quy",
}  # fmt: skip


def tester_of(requirement: str, uc: str, technique: str, source: str) -> str:
    """Người phụ trách theo Bảng 1.11 và Bảng 6.3 của báo cáo."""
    if source:  # hộp trắng: theo context phụ trách
        return DUAN if re.search(r"src/(account|execution)/", source) else THANG
    if technique in ("Security", "Performance") or requirement.startswith(("NFR-AI", "EVAL-")):
        return THANG  # bảo mật, hiệu năng, đánh giá AI, tổng hợp KPI
    if technique in ("UI matrix", "Accessibility", "Monitoring"):
        return DUAN  # giao diện, khả năng tiếp cận, staging
    if uc == "UC-ADAPT-01":
        return DUAN  # dashboard, báo cáo tiến độ
    return THANG if uc.startswith(("UC-PLAN", "UC-ADAPT")) else DUAN


def fix(text: str) -> str:
    for wrong, right in TYPOS:
        text = re.sub(r"(?<!\w)" + re.escape(wrong), right, text)
    return text


def split(text: str) -> list[str]:
    return [part.strip() for part in re.split(r";\s+|\n", text) if part.strip()]


def compact(value: object) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def load_cases(catalog: dict) -> list[dict]:
    cases = []
    for raw in catalog["blackbox"]:
        items = split(fix(raw["preconditions_data"]))
        # Mục có giá trị cụ thể (số, email, URL, phép gán) là dữ liệu; còn lại là tiền điều kiện.
        data = [i for i in items if re.search(r"\d|@|=|://", i)]
        results = raw["step_results"] or []
        if len(results) > 1:
            steps = [(r["detail"], r["expected"], r["actual"], r["status"]) for r in results]
        else:
            steps = [(s, None, None, None) for s in split(fix(raw["steps"]))]
        cases.append({
            "id": raw["id"], "requirement": raw["requirement"], "uc": raw["uc"],
            "title": fix(raw["title"]), "priority": raw["priority"],
            "technique": TECHNIQUES.get(raw["technique"], raw["technique"]),
            "pre": [i for i in items if i not in data], "data": data, "steps": steps,
            "expected": fix(raw["expected"]), "actual": raw["actual"], "status": raw["status"],
            "date": raw["date_tested"], "evidence": raw["evidence"],
            "tester": tester_of(raw["requirement"], raw["uc"], raw["technique"], ""),
        })  # fmt: skip
    for graph in catalog["whitebox_cfg"]:
        for w in graph.get("witnesses") or []:
            cases.append({
                "id": w["id"], "requirement": "Hộp trắng", "uc": "—",
                "title": f"{w['symbol']} – đường {w['path']}", "priority": "—",
                "technique": "Đường cơ sở", "pre": split(w["preconditions"]),
                "data": [
                    f"Đầu vào: {compact(w['inputs'])}",
                    f"Đường {w['path']}: {' → '.join(w['node_sequence'])}",
                    f"Mã nguồn: {graph['source']}",
                ],
                "steps": [(f"Chạy {w['symbol']} với đầu vào {compact(w['inputs'])}", None, None, None)],
                "expected": compact(w["expected"]), "actual": compact(w["actual"]),
                "status": w["status"], "date": w["date_tested"], "evidence": w["evidence"],
                "tester": tester_of("", "", "", graph["source"]),
            })  # fmt: skip
    for number, case in enumerate(cases, 1):
        case["tc"] = f"TC_{number:03}"
        case["reviewer"] = DUAN if case["tester"] == THANG else THANG
        assert case["status"] in STATUSES
        assert len(case["steps"]) <= 6 and len(case["pre"]) <= 5 and len(case["data"]) <= 5
    return cases


def lines(text: object, width: int) -> int:
    return sum(max(1, math.ceil(len(p) / width)) for p in str(text or "").split("\n"))


THIN = Side(style="thin")


def box(sheet, area: str) -> None:
    """Kẻ khung quanh vùng gộp; openpyxl làm mất viền của các ô không phải ô neo."""
    rows = list(sheet[area])
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            cell.border = Border(
                top=THIN if i == 0 else None, bottom=THIN if i == len(rows) - 1 else None,
                left=THIN if j == 0 else None, right=THIN if j == len(row) - 1 else None,
            )  # fmt: skip


def put(sheet, address: str, value: object) -> None:
    cell = sheet[address]
    cell.value = value
    if isinstance(value, str) and value.startswith("="):
        cell.data_type = "s"
    alignment = copy(cell.alignment)
    alignment.wrap_text = True
    cell.alignment = alignment


def fill_case(sheet, case: dict) -> None:
    for area in [str(m) for m in sheet.merged_cells.ranges]:
        if re.match(r"[DFI](1[89]|2[0-3]):", area):
            sheet.unmerge_cells(area)
    for row in range(9, 14):
        for column in "ABFG":
            sheet[f"{column}{row}"].value = None
    for row in range(FIRST_STEP, LAST_STEP + 1):
        for column in "ABDFI":
            sheet[f"{column}{row}"].value = None

    put(sheet, "C1", case["tc"])
    put(sheet, "F1", f"{case['title']}\nMã: {case['id']} | Yêu cầu: {case['requirement']} | "
        f"Use case: {case['uc']} | Kỹ thuật: {case['technique']} | Ưu tiên: {case['priority']}")  # fmt: skip
    put(sheet, "C2", TEAM)
    put(sheet, "F2", case["reviewer"])
    put(sheet, "C6", case["tester"])
    put(sheet, "F6", datetime.strptime(case["date"], "%d/%m/%Y") if case["date"] else None)
    put(sheet, "J6", case["status"])
    put(sheet, "H6", sheet["H6"].value)
    for column, target, items in (("A", "B", case["pre"]), ("F", "G", case["data"])):
        for offset, text in enumerate(items):
            sheet[f"{column}{9 + offset}"].value = offset + 1
            put(sheet, f"{target}{9 + offset}", text)
    if len(case["data"]) == 5:
        sheet.merge_cells("G13:K13") if "G13:K13" not in map(str, sheet.merged_cells.ranges) else None
        box(sheet, "G13:K13")

    count = len(case["steps"])
    shared = case["steps"][0][1] is None  # catalog chỉ ghi một kết quả chung cho cả ca
    end = FIRST_STEP + count - 1
    for offset, (detail, expected, actual, status) in enumerate(case["steps"]):
        row = FIRST_STEP + offset
        sheet[f"A{row}"].value = offset + 1
        put(sheet, f"B{row}", detail)
        if not shared:
            put(sheet, f"D{row}", expected)
            put(sheet, f"F{row}", actual)
            put(sheet, f"I{row}", status)
    if shared:
        put(sheet, f"D{FIRST_STEP}", case["expected"])
        put(sheet, f"F{FIRST_STEP}", case["actual"])
        put(sheet, f"I{FIRST_STEP}", case["status"])
    blocks = [(FIRST_STEP, end)] if shared else [(r, r) for r in range(FIRST_STEP, end + 1)]
    blocks += [(r, r) for r in range(end + 1, LAST_STEP + 1)]
    for top, bottom in blocks:
        for left, right in ("DE", "FH", "IK"):
            area = f"{left}{top}:{right}{bottom}"
            sheet.merge_cells(area)
            box(sheet, area)
        for column in "DF":
            sheet[f"{column}{top}"].alignment = Alignment(vertical="top", wrap_text=True)
        sheet[f"I{top}"].font = copy(sheet[f"D{FIRST_STEP}"].font)
        sheet[f"I{top}"].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Số ký tự mỗi dòng ước theo bề rộng cột gốc (Arial 8).
    sheet.row_dimensions[1].height = max(26, 11.5 * lines(sheet["F1"].value, 95) + 4)
    sheet.row_dimensions[6].height = 26
    for row in range(9, 14):
        need = max(lines(sheet[f"B{row}"].value, 46), lines(sheet[f"G{row}"].value, 78))
        sheet.row_dimensions[row].height = max(15.75, 11.5 * need + 4)
    heights = {}
    for offset, (detail, expected, actual, _) in enumerate(case["steps"]):
        need = max(lines(detail, 30), lines(expected, 30), lines(actual, 44))
        heights[FIRST_STEP + offset] = max(24, 11.5 * need + 4)
    if shared:
        need = 11.5 * max(lines(case["expected"], 30), lines(case["actual"], 44)) + 6
        extra = max(0, need - sum(heights.values())) / count
        heights = {row: height + extra for row, height in heights.items()}
    for row, height in heights.items():
        sheet.row_dimensions[row].height = min(409, height)

    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = 9
    sheet.page_setup.fitToWidth = sheet.page_setup.fitToHeight = 1
    sheet.sheet_properties.pageSetUpPr.fitToPage = True


def table(sheet, title: str, head: list[str], rows: list[list], widths: list[int]) -> None:
    grid = Border(THIN, THIN, THIN, THIN)
    sheet["A1"].value = title
    sheet["A1"].font = Font(name="Arial", size=12, bold=True)
    for j, (name, width) in enumerate(zip(head, widths, strict=True), 1):
        cell = sheet.cell(3, j, name)
        cell.font = Font(name="Arial", size=8, bold=True)
        cell.fill = PatternFill("solid", fgColor="EDEDED")
        cell.border = grid
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sheet.column_dimensions[cell.column_letter].width = width
    for i, row in enumerate(rows, 4):
        for j, value in enumerate(row, 1):
            cell = sheet.cell(i, j, value)
            cell.font = Font(name="Arial", size=8)
            cell.border = grid
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(value, datetime):
                cell.number_format = "d/m/yyyy"
        sheet.row_dimensions[i].height = 11.5 * max(
            lines(v, max(4, int(w * 1.15))) for v, w in zip(row, widths, strict=True)
        ) + 4  # fmt: skip
    sheet.freeze_panes = "B4"
    sheet.auto_filter.ref = f"A3:{sheet.cell(3, len(head)).column_letter}{len(rows) + 3}"
    sheet.print_title_rows = "3:3"
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = 9
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True


def link(cell, tc: str) -> None:
    cell.hyperlink = Hyperlink(ref=cell.coordinate, location=f"'{tc}'!A1")
    cell.font = Font(name="Arial", size=8, color="0563C1", underline="single")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    catalog = json.loads(CATALOG.read_text())
    cases = load_cases(catalog)
    book = load_workbook(args.template)
    base = book["Testcase_01"]
    for name in book.sheetnames:
        if name != base.title:
            del book[name]
    for name in list(book.defined_names):
        del book.defined_names[name]

    overview, listing = book.create_sheet("Tổng quan"), book.create_sheet("Danh mục")
    by_requirement, by_uc = book.create_sheet("Truy vết yêu cầu"), book.create_sheet("Truy vết use case")

    rows = []
    for case in cases:
        evidence = case["evidence"]
        # Catalog lưu danh sách bằng chứng dưới dạng chuỗi "['a', 'b']".
        evidence = "\n".join(re.findall(r"'([^']+)'", str(evidence))) or str(evidence or "")
        date = datetime.strptime(case["date"], "%d/%m/%Y") if case["date"] else None
        rows.append([case["tc"], case["id"], case["requirement"], case["uc"], case["title"],
                     case["technique"], case["priority"], case["status"], date,
                     case["tester"], case["reviewer"], evidence])  # fmt: skip
    table(listing, "Danh mục test case", ["Test Case ID", "Mã trong catalog", "Yêu cầu", "Use case",
          "Tên ca", "Kỹ thuật", "Ưu tiên", "Kết quả", "Ngày chạy", "Người chạy", "Người review", "Bằng chứng"],
          rows, [11, 26, 16, 13, 42, 12, 8, 13, 11, 16, 16, 55])  # fmt: skip
    for i, case in enumerate(cases, 4):
        link(listing.cell(i, 1), case["tc"])

    number = {case["id"]: case["tc"] for case in cases}
    for sheet, title, key in (
        (by_requirement, "Truy vết yêu cầu – test case", "requirements"),
        (by_uc, "Truy vết use case – test case (47 use case tại 14/12/2026)", "use_cases"),
    ):
        table(sheet, title, ["Mã", "Nội dung", "Số ca", "Test case"],
              [[r["id"], r["title"], len(r["cases"]), ", ".join(number[c] for c in r["cases"])]
               for r in catalog[key]], [18, 70, 8, 70])  # fmt: skip

    last = len(cases) + 3
    requirement = f"'Danh mục'!$C$4:$C${last}"
    groups = [
        ("Hộp đen (chức năng)", "FR-…", f'{requirement},"FR-*"'),
        ("Phi chức năng, UAT, đánh giá", "NFR-…, EVAL-…", f'{requirement},"<>FR-*",{requirement},"<>Hộp trắng"'),
        ("Hộp trắng", "WB-PATH-…", f'{requirement},"Hộp trắng"'),
    ]
    summary = [
        [name, code]
        + [f"=COUNTIFS('Danh mục'!$H$4:$H${last},{c}$3,{where})" for c in "CDE"]
        + [f"=SUM(C{i}:E{i})"]
        for i, (name, code, where) in enumerate(groups, 4)
    ]
    summary.append(["Tổng", ""] + [f"=SUM({c}4:{c}6)" for c in "CDEF"])
    table(overview, "FocusFlow – Bộ test case", ["Nhóm", "Mã", *STATUSES, "Tổng"],
          summary, [30, 24, 12, 12, 14, 12])  # fmt: skip
    overview.auto_filter.ref = None
    overview.freeze_panes = None
    for i in range(4, 8):
        overview.row_dimensions[i].height = 16
        for j in range(3, 7):
            overview.cell(i, j).alignment = Alignment(horizontal="center", vertical="center")
        if i == 7:
            for j in range(1, 7):
                overview.cell(i, j).font = Font(name="Arial", size=8, bold=True)
    notes = [
        f"Xuất từ docs/testing/catalog/test-catalog.json ngày {datetime.now():%d/%m/%Y}. Không chạy lại ca nào khi xuất.",
        "TC_001 – TC_246 trùng số thứ tự trong Phụ lục A của TC2.5. Pass = Đạt, Fail = Không đạt, Not Executed = Chưa chạy.",
        "Kết quả là kết quả tại ngày ghi trong từng ca. Lỗi đã sửa sau đó xem ở TC2.5, mục defect.",
        "Người chạy là người phụ trách phần đó theo Bảng 1.11 và Bảng 6.3 của báo cáo; thành viên còn lại review. Ca Not Executed ghi người được giao, chưa chạy.",
        "Ca nhiều bước dùng chung một ô kết quả khi catalog chỉ ghi kết quả cho cả ca.",
    ]
    for i, note in enumerate(notes, 9):
        overview.merge_cells(f"A{i}:F{i}")
        overview[f"A{i}"].value = note
        overview[f"A{i}"].font = Font(name="Arial", size=8)
        overview[f"A{i}"].alignment = Alignment(wrap_text=True, vertical="top")
        overview.row_dimensions[i].height = 26

    for case in cases:
        sheet = book.copy_worksheet(base)
        sheet.title = case["tc"]
        fill_case(sheet, case)
    del book[base.title]
    book.active = 0
    for sheet in book:
        sheet.sheet_view.tabSelected = sheet.title == "Tổng quan"
    book.properties.creator = TEAM
    book.properties.lastModifiedBy = TEAM
    book.properties.title = "FocusFlow – Bộ test case"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    book.save(args.output)
    print(f"{len(cases)} ca -> {args.output}")


if __name__ == "__main__":
    main()

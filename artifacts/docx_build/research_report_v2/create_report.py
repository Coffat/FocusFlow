from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path("/Users/vuthang/Documents/FocusFlow")
REFERENCE = ROOT / "docs_ute/03_status_reports/PROJECT STATUS REPORT - Week 11.docx"
OUTPUT = ROOT / "artifacts/docx_output/bao_cao_muc_tieu_va_tinh_thuc_tien_focusflow.docx"


def clear_document_body(doc: Document) -> None:
    body = doc._element.body
    section_properties = body.sectPr
    for child in list(body):
        if child is not section_properties:
            body.remove(child)


def set_font(run, size: float = 12, bold: bool = False, italic: bool = False) -> None:
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:fill"), fill)
    tc_pr.append(shade)


def set_cell_margins(cell, top=100, start=110, bottom=100, end=110) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    margins = tc_pr.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tc_pr.append(margins)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def add_paragraph(doc: Document, text: str, *, indent=True, italic=False) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_after = Pt(7)
    if indent:
        p.paragraph_format.first_line_indent = Inches(0.3)
    run = p.add_run(text)
    set_font(run, 12, italic=italic)


def add_section(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(13)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_font(run, 15, bold=True)


def add_subsection(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_font(run, 12, bold=True)


def add_numbered_item(doc: Document, number: int, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.28)
    p.paragraph_format.first_line_indent = Inches(-0.2)
    p.paragraph_format.line_spacing = 1.28
    p.paragraph_format.space_after = Pt(5)
    lead = p.add_run(f"{number}. ")
    set_font(lead, 12, bold=True)
    body = p.add_run(text)
    set_font(body, 12)


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = qn(f"w:{edge}")
        node = borders.find(tag)
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "6")
        node.set(qn("w:color"), "A6A6A6")


def add_mapping_table(doc: Document) -> None:
    table = doc.add_table(rows=1, cols=3)
    table.autofit = False
    set_table_borders(table)
    widths = [Inches(1.55), Inches(2.35), Inches(2.6)]
    headers = ["Vấn đề nghiên cứu", "Nguyên tắc xử lý", "Cơ sở hiện thực"]
    for index, text in enumerate(headers):
        cell = table.rows[0].cells[index]
        cell.width = widths[index]
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_shading(cell, "D9E2F3")
        set_cell_margins(cell)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(text)
        set_font(run, 10.5, bold=True)

    header_pr = table.rows[0]._tr.get_or_add_trPr()
    marker = OxmlElement("w:tblHeader")
    marker.set(qn("w:val"), "true")
    header_pr.append(marker)

    rows = [
        (
            "Mục tiêu lớn khó chuyển thành hành động học cụ thể.",
            "Tách lộ trình thành Goal, Roadmap, Milestone, Task và quan hệ tiên quyết.",
            "Planning context; các route Roadmap và kiểm tra DAG ở backend.",
        ),
        (
            "Kế hoạch dễ vỡ khi quỹ thời gian hoặc lịch bận thay đổi.",
            "Tách Roadmap khỏi Schedule; kiểm tra Availability và đề xuất tái lập lịch trước khi áp dụng.",
            "ScheduleProposal, OfficialSchedule và các route availability/schedule.",
        ),
        (
            "Timer, ghi chú và tiến độ bị tách khỏi nhiệm vụ học.",
            "Gắn phiên học, checklist, ghi chú và heartbeat vào lifecycle của Task.",
            "Execution context; Study Workspace và route Study Session.",
        ),
        (
            "AI có thể tạo đề xuất không phù hợp hoặc làm người học mất quyền kiểm soát.",
            "AI chỉ suy luận và sinh draft; ràng buộc cứng do thuật toán kiểm tra; người học Apply.",
            "LLMProviderPort, validation gate, ScheduleProposal DRAFT và Apply route.",
        ),
    ]
    for row_index, values in enumerate(rows):
        cells = table.add_row().cells
        for index, value in enumerate(values):
            cell = cells[index]
            cell.width = widths[index]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index % 2 == 1:
                set_cell_shading(cell, "F4F7FB")
            set_cell_margins(cell)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.12
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            run = paragraph.add_run(value)
            set_font(run, 10.2)


doc = Document(REFERENCE)
clear_document_body(doc)
section = doc.sections[0]
section.top_margin = Inches(0.82)
section.bottom_margin = Inches(0.82)
section.left_margin = Inches(1.0)
section.right_margin = Inches(1.0)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
normal.font.size = Pt(12)

title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.paragraph_format.space_after = Pt(6)
title.paragraph_format.keep_with_next = True
run = title.add_run("BÁO CÁO NỘI DUNG NGHIÊN CỨU")
set_font(run, 21, bold=True)

subtitle = doc.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
subtitle.paragraph_format.space_after = Pt(20)
subtitle.paragraph_format.keep_with_next = True
run = subtitle.add_run("MỤC TIÊU TÍNH THỰC TIỄN VÀ VẤN ĐỀ NGHIÊN CỨU")
set_font(run, 16, bold=True)

metadata = [
    ("Đề tài: ", "FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI"),
    ("Phạm vi báo cáo: ", "Làm rõ mục tiêu, tính thực tiễn và sự hiểu biết về vấn đề nghiên cứu"),
    ("Người thực hiện: ", "Vũ Toàn Thắng (23110329) và Phan Đình Duẩn (23110192)"),
    ("Giảng viên hướng dẫn: ", "ThS. Vũ Đình Bảo — Khoa Công nghệ Thông tin, HCMUTE"),
    ("Ngày lập: ", "20/11/2026"),
]
for label, value in metadata:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    lead = p.add_run(label)
    set_font(lead, 12, bold=True)
    content = p.add_run(value)
    set_font(content, 12)

add_section(doc, "1. PHẠM VI VÀ ĐỊNH HƯỚNG NGHIÊN CỨU")
add_paragraph(doc, "FocusFlow là hệ thống hỗ trợ người tự học chuyển mục tiêu học tập thành lộ trình, thời gian biểu và hoạt động thực thi có thể theo dõi. Đề tài tập trung vào người học cá nhân có quỹ thời gian biến động, cần một cách quản lý liên tục từ xác định mục tiêu, lập kế hoạch, sắp lịch, thực hiện phiên học đến phản tư và điều chỉnh. Đây không phải là một chatbot đơn lẻ, công cụ lịch tổng quát hay hệ thống chấm điểm kiến thức chuyên môn.")
add_paragraph(doc, "Khung nghiên cứu thống nhất chu trình Understand → Plan → Schedule → Adapt → Learn → Improve với ba pha học tập tự điều chỉnh của Zimmerman: Forethought, Performance và Self-Reflection. Trong đó, Roadmap trả lời câu hỏi học gì và theo thứ tự nào; Schedule trả lời học khi nào; Learner Model lưu giữ đặc điểm, hành vi và phản hồi học tập để hỗ trợ cá nhân hóa xuyên suốt nhiều lộ trình.")

add_section(doc, "2. MỤC TIÊU CỦA ĐỀ TÀI")
add_subsection(doc, "2.1. Mục tiêu tổng quát")
add_paragraph(doc, "Phân tích, thiết kế, phát triển và đánh giá một hệ thống web hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI; hệ thống phải giúp người học duy trì một chu trình học tập có cấu trúc, khả thi về thời gian và có khả năng phục hồi khi kế hoạch bị gián đoạn, đồng thời bảo đảm người học luôn kiểm soát lịch học chính thức.")
add_subsection(doc, "2.2. Mục tiêu cụ thể")
for number, item in enumerate([
    "Xác định các khó khăn thực tế của người tự học, đặc biệt là phân rã mục tiêu lớn, phân mảnh công cụ, xung đột thời gian và đứt gãy kế hoạch khi có biến cố.",
    "Thiết kế mô hình nghiệp vụ tách biệt Roadmap, Schedule và Learner Model để thay đổi quỹ thời gian hoặc lịch bận không làm mất cấu trúc lộ trình và dữ liệu học tập cá nhân.",
    "Xây dựng các chức năng cốt lõi gồm quản lý mục tiêu và lộ trình, cấu hình thời gian rảnh, tạo và xem xét đề xuất lịch học, không gian thực thi phiên học, quản lý task, theo dõi tiến độ và phân tích kết quả học tập.",
    "Tích hợp AI cho các tác vụ cần suy luận ngữ nghĩa như làm rõ mục tiêu, phân rã lộ trình và đề xuất phục hồi; dùng các quy tắc xác định để kiểm tra ràng buộc thời gian, chồng lấn lịch và quan hệ tiên quyết.",
    "Đánh giá hệ thống bằng kiểm thử chức năng, kiểm thử tự động, đánh giá khả dụng với người dùng thử nghiệm và các chỉ số về khả năng hoàn thành tác vụ, mức độ bám sát lịch, tiến độ và trải nghiệm sử dụng.",
], start=1):
    add_numbered_item(doc, number, item)

add_section(doc, "3. TÍNH THỰC TIỄN CỦA ĐỀ TÀI")
add_paragraph(doc, "Người tự học hiện thường phải kết hợp nhiều công cụ: chatbot để lấy gợi ý, lịch để giữ khung giờ, ứng dụng Pomodoro để tập trung, ghi chú để lưu kiến thức và bảng task để theo dõi tiến độ. Các công cụ này đáp ứng từng nhu cầu riêng lẻ nhưng không duy trì cùng một trạng thái học tập. Khi lỡ một phiên học, người học phải tự xác định phần việc bị ảnh hưởng, tự dời lịch và tự bảo toàn thứ tự kiến thức; việc này làm tăng tải nhận thức và giảm khả năng quay lại kế hoạch.")
add_paragraph(doc, "FocusFlow giải quyết trực tiếp khoảng trống đó bằng cách liên kết lộ trình, task, lịch học, phiên học và phản hồi trong cùng một hệ thống. Tính thực tiễn không nằm ở việc tự động hóa mọi quyết định, mà ở việc giảm thao tác thủ công và cung cấp đề xuất có kiểm soát. Đề xuất do AI sinh ra chỉ ở trạng thái draft; lịch chỉ trở thành OfficialSchedule sau khi người học xem xét và thực hiện Apply. Vì vậy, hệ thống vẫn phù hợp với bối cảnh học tập cá nhân có thay đổi thường xuyên và yêu cầu quyền tự chủ cao.")

add_section(doc, "4. SỰ HIỂU BIẾT VỀ VẤN ĐỀ NGHIÊN CỨU")
add_paragraph(doc, "Vấn đề nghiên cứu là sự đứt đoạn giữa ý định học tập dài hạn và hành động học tập hằng ngày, không đơn thuần là thiếu một ứng dụng tạo lịch. Một lộ trình chỉ có nội dung nhưng thiếu khả năng xếp vào thời gian rảnh sẽ không thể thực hiện; một lịch có nhiều khung giờ nhưng bỏ qua trình tự tiên quyết lại không bảo đảm hiệu quả học; và một đề xuất AI không có cơ chế kiểm định có thể làm người học mất niềm tin hoặc gây xáo trộn lịch đã cam kết.")
add_paragraph(doc, "Do đó, thiết kế của đề tài phân tách rõ phần AI Reasoning và Deterministic Scheduling. AI được dùng cho các nhiệm vụ cần hiểu ngữ cảnh; các ràng buộc cứng như quỹ thời gian rảnh, chồng lấn lịch, đồ thị phụ thuộc và điều kiện áp dụng lịch được kiểm tra bằng mã nguồn xác định. Cách phân tách này vừa tận dụng khả năng hỗ trợ của AI, vừa bảo đảm tính giải thích được, tính kiểm soát và khả năng kiểm thử của hệ thống.")
add_mapping_table(doc)

add_section(doc, "5. CƠ SỞ HIỆN THỰC VÀ HƯỚNG ĐÁNH GIÁ")
add_paragraph(doc, "Mã nguồn hiện tại đã tổ chức backend theo bốn bounded context account, planning, execution và evaluation, cùng shared kernel; các router API bao phủ account, availability, planning/roadmaps, execution/tasks/sessions và evaluation/analytics. Ở giao diện, các feature đã được tách theo dashboard, roadmaps, workspace, schedule, tasks, analytics, profile, settings và admin. Đây là cơ sở để kiểm chứng chu trình nghiệp vụ từ lập kế hoạch đến thực thi và phản tư, thay vì chỉ trình diễn từng màn hình độc lập.")
add_paragraph(doc, "Các điểm kỹ thuật cần được đánh giá gồm: tính đúng đắn của các ràng buộc lịch và quan hệ tiên quyết; việc AI chỉ tạo ScheduleProposal ở trạng thái DRAFT trước bước Apply; độ bền của phiên học thông qua heartbeat; tính nhất quán của dữ liệu tiến độ và phân tích; khả năng bảo vệ dữ liệu người dùng. Việc đánh giá UAT và các chỉ số định lượng chỉ được kết luận sau khi có dữ liệu thử nghiệm thực tế; báo cáo này không coi mục tiêu hoặc thiết kế là kết quả thực nghiệm đã đạt được.")

add_section(doc, "6. KẾT LUẬN")
add_paragraph(doc, "Mục tiêu của FocusFlow là xây dựng một hệ thống tự học thích ứng có thể biến mục tiêu thành hành động học hằng ngày, hỗ trợ người học thực hiện và phục hồi kế hoạch khi có thay đổi. Đề tài có tính thực tiễn vì tập trung vào các điểm đứt gãy thường gặp của quá trình tự học và đề xuất một cơ chế tích hợp, có kiểm soát giữa AI, thuật toán lập lịch và quyết định của người học. Các mục tiêu được xác định theo hướng có thể thiết kế, hiện thực và đánh giá bằng các tiêu chí kỹ thuật và trải nghiệm người dùng cụ thể.")

doc.core_properties.title = "Báo cáo mục tiêu và tính thực tiễn đề tài FocusFlow"
doc.core_properties.subject = "Mục tiêu, tính thực tiễn và vấn đề nghiên cứu"
doc.core_properties.author = "Vũ Toàn Thắng; Phan Đình Duẩn"
doc.save(OUTPUT)

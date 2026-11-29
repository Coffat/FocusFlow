from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

OUTPUT = "/Users/vuthang/Documents/FocusFlow/artifacts/docx_output/muc_tieu_va_tinh_thuc_tien_de_tai_focusflow.docx"


def set_font(run, size=12, bold=False):
    run.font.name = "Arial"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def set_cell_margins(cell, top=100, start=120, bottom=100, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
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


def add_body(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.first_line_indent = Inches(0.28)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(text)
    set_font(r)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.25
    r = p.add_run(text)
    set_font(r)
    return p


doc = Document()
section = doc.sections[0]
section.page_width = Inches(8.5)
section.page_height = Inches(11)
section.top_margin = Inches(0.8)
section.bottom_margin = Inches(0.8)
section.left_margin = Inches(0.9)
section.right_margin = Inches(0.9)

normal = doc.styles["Normal"]
normal.font.name = "Arial"
normal._element.rPr.rFonts.set(qn("w:ascii"), "Arial")
normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Arial")
normal.font.size = Pt(12)

# LibreOffice may preserve a colored bottom border from Word's built-in Title
# style; remove it so the title remains plain black typography.
title_style_ppr = doc.styles["Title"]._element.get_or_add_pPr()
for border in title_style_ppr.findall(qn("w:pBdr")):
    title_style_ppr.remove(border)

title = doc.add_paragraph(style="Title")
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.paragraph_format.space_after = Pt(8)
r = title.add_run("Mục tiêu đề tài và tính thực tiễn nghiên cứu")
set_font(r, size=18, bold=True)

subtitle = doc.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
subtitle.paragraph_format.space_after = Pt(20)
r = subtitle.add_run("Đề tài FocusFlow Learning Intelligence Harness")
set_font(r, size=12, bold=True)

intro = doc.add_paragraph()
intro.paragraph_format.space_after = Pt(16)
intro.paragraph_format.line_spacing = 1.35
intro.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
r = intro.add_run(
    "Đề tài hướng đến việc thiết kế và phát triển một hệ thống quản lý học tập cá nhân hóa có tích hợp AI, "
    "giúp người học xác định mục tiêu, lập kế hoạch, sắp xếp lịch học, theo dõi quá trình thực hiện và điều chỉnh "
    "chiến lược học tập dựa trên dữ liệu cá nhân. Trọng tâm của nghiên cứu là chuyển các nhu cầu tự học thường gặp "
    "thành một quy trình hỗ trợ rõ ràng, có thể triển khai và đánh giá được."
)
set_font(r)

h1 = doc.add_paragraph(style="Heading 1")
h1.paragraph_format.space_before = Pt(4)
h1.paragraph_format.space_after = Pt(8)
r = h1.add_run("1 Mục tiêu của đề tài")
set_font(r, size=14, bold=True)

add_body(doc, "Mục tiêu tổng quát của đề tài là xây dựng FocusFlow như một hệ thống hỗ trợ tự học cá nhân hóa, kết hợp AI với cơ chế lập lịch xác định nhằm giúp người học quản lý việc học một cách chủ động, có kế hoạch và có khả năng tự điều chỉnh.")

h2 = doc.add_paragraph(style="Heading 2")
h2.paragraph_format.space_before = Pt(6)
h2.paragraph_format.space_after = Pt(6)
r = h2.add_run("Mục tiêu cụ thể")
set_font(r, size=12, bold=True)

for item in [
    "Phân tích nhu cầu, khó khăn và hành vi tự học của người học; từ đó xác định các yêu cầu chức năng và phi chức năng cần thiết cho hệ thống.",
    "Thiết kế mô hình Roadmap, Schedule và Learner Model để tách biệt rõ nội dung cần học, thời điểm học và đặc điểm học tập cá nhân.",
    "Xây dựng chức năng tạo kế hoạch học tập, đề xuất lịch học, theo dõi tiến độ, nhận diện nhiệm vụ quá hạn và hỗ trợ điều chỉnh lịch theo các ràng buộc do người học xác nhận.",
    "Tích hợp AI theo hướng hỗ trợ phân tích và đề xuất, trong khi các ràng buộc lịch học, thời lượng và quy tắc kiểm tra được xử lý bằng cơ chế xác định để bảo đảm tính minh bạch và kiểm soát.",
    "Đánh giá tính khả dụng và hiệu quả hỗ trợ của hệ thống thông qua các tiêu chí như mức độ hoàn thành kế hoạch, khả năng theo dõi tiến độ, thời gian thao tác và phản hồi của người dùng thử nghiệm."
]:
    add_bullet(doc, item)

h1 = doc.add_paragraph(style="Heading 1")
h1.paragraph_format.space_before = Pt(12)
h1.paragraph_format.space_after = Pt(8)
r = h1.add_run("2 Tính thực tiễn của đề tài")
set_font(r, size=14, bold=True)

add_body(doc, "Trong bối cảnh học tập trực tuyến và tự học ngày càng phổ biến, người học thường gặp khó khăn khi xác định thứ tự ưu tiên, phân bổ thời gian, duy trì kỷ luật và điều chỉnh kế hoạch khi điều kiện cá nhân thay đổi. Các công cụ hiện có thường chỉ đáp ứng từng phần, chẳng hạn ghi chú, quản lý công việc hoặc lịch cá nhân, nhưng chưa liên kết chặt chẽ mục tiêu học tập, tiến độ thực hiện và phản hồi cải thiện trong cùng một quy trình.")

add_body(doc, "FocusFlow có tính thực tiễn vì trực tiếp hỗ trợ chu trình tự điều chỉnh học tập: hiểu nhu cầu, lập kế hoạch, sắp xếp thời gian, thực hiện, phản hồi và cải thiện. Hệ thống cho phép người học giữ quyền quyết định với các đề xuất do AI tạo ra; lịch chính thức chỉ được áp dụng sau khi người học xác nhận. Cách tiếp cận này phù hợp với nhu cầu sử dụng thực tế, đồng thời hạn chế rủi ro phụ thuộc hoàn toàn vào AI.")

h1 = doc.add_paragraph(style="Heading 1")
h1.paragraph_format.space_before = Pt(12)
h1.paragraph_format.space_after = Pt(8)
r = h1.add_run("3 Sự hiểu biết về vấn đề nghiên cứu")
set_font(r, size=14, bold=True)

add_body(doc, "Vấn đề nghiên cứu không chỉ là tạo thêm một ứng dụng lập lịch, mà là giải quyết sự đứt đoạn giữa mục tiêu học tập dài hạn và hành động học tập hằng ngày. Một kế hoạch có thể hợp lý về nội dung nhưng không khả thi về thời gian; ngược lại, một lịch học dày đặc có thể không phù hợp với năng lực, mức độ thành thạo hoặc hoàn cảnh của người học. Vì vậy, đề tài xem Roadmap, Schedule và Learner Model là ba thực thể độc lập nhưng liên kết với nhau.")

table = doc.add_table(rows=1, cols=3)
table.style = "Table Grid"
table.autofit = False
widths = [Inches(1.45), Inches(2.15), Inches(3.0)]
headers = ["Khía cạnh", "Vấn đề cần giải quyết", "Hướng xử lý trong đề tài"]
for idx, text in enumerate(headers):
    cell = table.rows[0].cells[idx]
    cell.width = widths[idx]
    set_cell_shading(cell, "1F4E78")
    set_cell_margins(cell)
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    set_font(run, size=10, bold=True)
    run.font.color.rgb = RGBColor(255, 255, 255)

# Mark the first row as a repeating table header for Word and screen readers.
header_tr_pr = table.rows[0]._tr.get_or_add_trPr()
header_marker = OxmlElement("w:tblHeader")
header_marker.set(qn("w:val"), "true")
header_tr_pr.append(header_marker)

rows = [
    ("Mục tiêu", "Người học khó chuyển mục tiêu lớn thành các bước học cụ thể.", "Tạo Roadmap theo chủ đề, thứ tự ưu tiên và ước lượng công sức."),
    ("Thời gian", "Kế hoạch dễ mất tính khả thi khi lịch rảnh thay đổi.", "Tối ưu Schedule dựa trên khoảng thời gian khả dụng và các ràng buộc rõ ràng."),
    ("Cá nhân hóa", "Cùng một nội dung không phù hợp với mọi người học.", "Duy trì Learner Model về hồ sơ, mức độ thành thạo và dữ liệu phản hồi."),
    ("Kiểm soát AI", "Đề xuất tự động có thể không đúng với bối cảnh cá nhân.", "AI chỉ tạo đề xuất; người học xem xét và xác nhận trước khi áp dụng."),
]
for row_index, values in enumerate(rows):
    cells = table.add_row().cells
    for idx, value in enumerate(values):
        cells[idx].width = widths[idx]
        if row_index % 2 == 1:
            set_cell_shading(cells[idx], "EAF2F8")
        set_cell_margins(cells[idx])
        p = cells[idx].paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.1
        run = p.add_run(value)
        set_font(run, size=10)

h1 = doc.add_paragraph(style="Heading 1")
h1.paragraph_format.space_before = Pt(12)
h1.paragraph_format.space_after = Pt(8)
r = h1.add_run("4 Kết quả kỳ vọng")
set_font(r, size=14, bold=True)

add_body(doc, "Kết quả kỳ vọng là một nguyên mẫu hệ thống có thể hỗ trợ người học xây dựng lộ trình, nhận đề xuất lịch học phù hợp, theo dõi mức độ hoàn thành và nhận phản hồi để điều chỉnh phương pháp học. Về mặt nghiên cứu, đề tài làm rõ cách kết hợp AI với các quy tắc xác định trong bài toán cá nhân hóa học tập, bảo đảm đề xuất có ích nhưng vẫn minh bạch, kiểm soát được và phù hợp với quyết định của người học.")

doc.core_properties.title = "Mục tiêu đề tài và tính thực tiễn nghiên cứu"
doc.core_properties.subject = "FocusFlow Learning Intelligence Harness"
doc.core_properties.author = ""
doc.save(OUTPUT)

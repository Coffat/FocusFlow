from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

SOURCE = Path("/Users/vuthang/Documents/FocusFlow/artifacts/docx_output/bao_cao_muc_tieu_hien_trang_va_boi_canh_focusflow.docx")
OUTPUT = Path("/Users/vuthang/Documents/FocusFlow/artifacts/docx_output/FocusFlow_MucTieu_da_cap_nhat_nguon.docx")


def clear_body(doc):
    body = doc._element.body
    sect_pr = body.sectPr
    for child in list(body):
        if child is not sect_pr:
            body.remove(child)


def set_font(run, size=12, bold=False, italic=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:cs"), "Times New Roman")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)


def add_heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(7 if level == 1 else 4)
    p.paragraph_format.keep_with_next = True
    set_font(p.add_run(text), 15 if level == 1 else 12.5, bold=True)


def add_body(doc, text, citation=""):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.first_line_indent = Inches(0.3)
    set_font(p.add_run(text), 12)
    if citation:
        set_font(p.add_run(" " + citation), 12)


def add_bullet(doc, label, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.22)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(5)
    set_font(p.add_run("• "), 12, bold=True)
    set_font(p.add_run(label), 12, bold=True)
    set_font(p.add_run(text), 12)


def add_numbered(doc, number, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.22)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(5)
    set_font(p.add_run(f"{number}. "), 12, bold=True)
    set_font(p.add_run(text), 12)


def shade(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), color)
    tc_pr.append(shd)


def cell_margins(cell, top=90, start=110, bottom=90, end=110):
    tc_pr = cell._tc.get_or_add_tcPr()
    margins = tc_pr.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tc_pr.append(margins)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        el = margins.find(qn(f"w:{side}"))
        if el is None:
            el = OxmlElement(f"w:{side}")
            margins.append(el)
        el.set(qn("w:w"), str(value))
        el.set(qn("w:type"), "dxa")


def set_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        edge_el = borders.find(qn(f"w:{edge}"))
        if edge_el is None:
            edge_el = OxmlElement(f"w:{edge}")
            borders.append(edge_el)
        edge_el.set(qn("w:val"), "single")
        edge_el.set(qn("w:sz"), "6")
        edge_el.set(qn("w:color"), "A6A6A6")


def add_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.autofit = False
    set_borders(table)
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.width = widths[i]
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        shade(cell, "D9E2F3")
        cell_margins(cell)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(header), 10.2, bold=True)
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    marker = OxmlElement("w:tblHeader")
    marker.set(qn("w:val"), "true")
    tr_pr.append(marker)
    for row_index, row in enumerate(rows):
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cell = cells[i]
            cell.width = widths[i]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index % 2:
                shade(cell, "F4F7FB")
            cell_margins(cell)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = 1.1
            p.paragraph_format.space_after = Pt(0)
            set_font(p.add_run(value), 10)
    return table


doc = Document(SOURCE)
clear_body(doc)
normal_style = doc.styles["Normal"]
normal_style.font.name = "Times New Roman"
normal_style._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
normal_style._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
normal_style._element.rPr.rFonts.set(qn("w:cs"), "Times New Roman")
normal_style.font.italic = False
sec = doc.sections[0]
sec.top_margin = Inches(0.82)
sec.bottom_margin = Inches(0.82)
sec.left_margin = Inches(1.0)
sec.right_margin = Inches(1.0)

title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.paragraph_format.space_after = Pt(6)
set_font(title.add_run("BÁO CÁO NỘI DUNG NGHIÊN CỨU"), 21, bold=True)
subtitle = doc.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
subtitle.paragraph_format.space_after = Pt(20)
set_font(subtitle.add_run("MỤC TIÊU BỐI CẢNH VÀ HIỆN TRẠNG ĐỀ TÀI"), 16, bold=True)

for label, value in [
    ("Đề tài: ", "FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI"),
    ("Phạm vi báo cáo: ", "Mục tiêu, bối cảnh nghiên cứu, hiện trạng, khoảng trống và nhu cầu người dùng"),
    ("Người thực hiện: ", "Vũ Toàn Thắng (23110329) và Phan Đình Duẩn (23110192)"),
    ("Giảng viên hướng dẫn: ", "ThS. Vũ Đình Bảo — Khoa Công nghệ Thông tin, HCMUTE"),
    ("Ngày cập nhật: ", "20/11/2026"),
]:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    set_font(p.add_run(label), 12, bold=True)
    set_font(p.add_run(value), 12)

add_heading(doc, "1. PHƯƠNG PHÁP VÀ PHẠM VI TỔNG HỢP THÔNG TIN")
add_body(doc, "Phần bối cảnh và hiện trạng trong báo cáo này được tổng hợp từ các công bố học thuật đã bình duyệt và báo cáo của tổ chức quốc tế, thay vì diễn giải từ định nghĩa hay yêu cầu nội bộ của dự án. Các nguồn được chọn gồm nghiên cứu nền tảng về Self-Regulated Learning (SRL), một tổng quan hệ thống về SRL trong môi trường số, một phân tích gộp về can thiệp SRL trong học trực tuyến và báo cáo Global Education Monitoring của UNESCO. Những nguồn này được dùng để xác định xu hướng, vấn đề và nhu cầu chung; chúng không được sử dụng để suy diễn rằng mọi người học đều có cùng hành vi hoặc hiệu quả.", "[1]–[4]")
add_body(doc, "Các nội dung dành riêng cho FocusFlow được đặt ở phần mục tiêu và hướng tiếp cận giải pháp. Chúng được mô tả là đề xuất thiết kế cần kiểm chứng, không phải bằng chứng về hiện trạng thị trường hoặc kết quả đã đạt được. Phân biệt này giúp báo cáo giữ được ranh giới giữa căn cứ nghiên cứu, yêu cầu hệ thống và giả thuyết đánh giá.")

add_heading(doc, "2. BỐI CẢNH NGHIÊN CỨU")
add_heading(doc, "2.1. Tự học trong môi trường số", level=2)
add_body(doc, "Sự phổ biến của tài nguyên số giúp người học tiếp cận kiến thức thuận tiện hơn, nhưng khả năng tiếp cận không tự bảo đảm năng lực hay kết quả học tập. UNESCO lưu ý rằng tự học bằng tài nguyên số có thể thuận tiện, song không đồng nghĩa với việc người học chắc chắn đạt năng lực cao hơn; người học vẫn cần cấu trúc, cơ hội thực hành và hỗ trợ phù hợp. Điều này đặt ra nhu cầu về các công cụ không chỉ cung cấp nội dung mà còn hỗ trợ tổ chức và duy trì quá trình học.", "[4]")
add_body(doc, "Trong giáo dục trực tuyến và kết hợp, người học thường có mức tự chủ cao hơn về thời điểm, cách thức và nhịp độ học. Tổng quan hệ thống năm 2025 của Faza và Lestari trên 121 công trình cho thấy các chiến lược quan trọng của SRL gồm đặt mục tiêu, lập kế hoạch, quản lý thời gian, theo dõi, tìm kiếm hỗ trợ và tự phản tư. Tổng quan cũng ghi nhận công nghệ có thể hỗ trợ phản hồi cá nhân hóa và học tập tự chủ, song việc triển khai còn gặp những rào cản về nguồn lực, kỹ thuật và khả năng thích nghi của người dùng.", "[2]")

add_heading(doc, "2.2. Cơ sở lý thuyết Self-Regulated Learning", level=2)
add_body(doc, "Theo Zimmerman, tự điều chỉnh học tập không phải là một năng lực cố định mà là quá trình người học chủ động định hướng suy nghĩ, cảm xúc và hành vi để đạt mục tiêu học tập. Khung SRL thường tổ chức quá trình này thành ba pha liên kết: Forethought (đặt mục tiêu và lập kế hoạch), Performance (thực hiện và giám sát) và Self-Reflection (đánh giá, điều chỉnh). Vì vậy, một hệ thống hỗ trợ tự học cần hỗ trợ xuyên suốt chu trình thay vì chỉ tập trung vào một chức năng đơn lẻ như tạo danh sách việc cần làm hoặc hiển thị lịch.", "[1]")
add_body(doc, "Kết quả phân tích gộp của Guntur và Purnomo trên 15 nghiên cứu về môi trường học trực tuyến và blended learning cho thấy các can thiệp SRL có tác động ở mức vừa phải đến kết quả học tập. Kết luận phù hợp ở đây là SRL có cơ sở nghiên cứu để trở thành định hướng thiết kế; tuy nhiên, hiệu quả của một hệ thống cụ thể vẫn phải được đo bằng dữ liệu thử nghiệm của chính hệ thống đó.", "[3]")

add_heading(doc, "3. HIỆN TRẠNG QUY TRÌNH TỰ HỌC")
add_body(doc, "Dựa trên các thành phần cốt lõi của SRL trong tài liệu nghiên cứu, quy trình tự học có thể được mô tả như một vòng lặp gồm: xác định mục tiêu, lập kế hoạch, tổ chức nguồn lực và thời gian, thực hiện, theo dõi tiến độ, phản tư và điều chỉnh. Bảng dưới đây là mô hình tổng hợp từ nghiên cứu, không phải mô tả về quy trình riêng của FocusFlow.", "[1]–[3]")
add_table(doc,
    ["Giai đoạn", "Hoạt động tự điều chỉnh", "Nguy cơ khi thiếu hỗ trợ"],
    [
        ("Xác định mục tiêu", "Xác định mục tiêu học, mức độ ưu tiên, tiêu chí hoàn thành và phạm vi kiến thức cần đạt.", "Mục tiêu quá chung hoặc quá tải; khó chọn điểm bắt đầu và khó tự đánh giá mức tiến bộ."),
        ("Lập kế hoạch", "Chia mục tiêu thành nhiệm vụ, sắp thứ tự, ước lượng thời lượng và bố trí nguồn lực.", "Kế hoạch không khả thi, thiếu thứ tự hợp lý hoặc không phù hợp quỹ thời gian cá nhân."),
        ("Thực hiện và giám sát", "Quản lý thời gian, mức tập trung, tiến độ, chiến lược học và tìm kiếm hỗ trợ khi cần.", "Khó duy trì nhịp học, bỏ qua tín hiệu quá tải hoặc không phát hiện sớm sự lệch kế hoạch."),
        ("Phản tư và điều chỉnh", "Đánh giá kết quả, xác định nguyên nhân chưa đạt, cập nhật chiến lược và kế hoạch tiếp theo.", "Lặp lại cách học kém hiệu quả; khi bị gián đoạn dễ bỏ dở thay vì quay lại kế hoạch."),
    ],
    [Inches(1.3), Inches(3.05), Inches(2.05)],
)

add_heading(doc, "4. HẠN CHẾ CỦA CÁC CÁCH HỖ TRỢ HIỆN CÓ")
add_body(doc, "Nghiên cứu gần đây về SRL số cho thấy công nghệ giáo dục, nền tảng học trực tuyến, AI và learning analytics đều có thể hỗ trợ người học, nhưng các chiến lược, công nghệ, lợi ích và thách thức thường được nghiên cứu hoặc triển khai tách rời. Đây là một khoảng trống đáng chú ý: người học cần một quy trình liên kết giữa mục tiêu, hành động, theo dõi và phản tư, thay vì chỉ có thêm một nguồn nội dung hoặc một công cụ đơn chức năng.", "[2]")
add_table(doc,
    ["Loại hỗ trợ", "Giá trị chính", "Giới hạn cần lưu ý trong nghiên cứu"],
    [
        ("Nguồn học liệu số", "Mở rộng khả năng tiếp cận kiến thức và học theo nhịp cá nhân.", "Tiếp cận tài nguyên không tự bảo đảm năng lực; người học vẫn cần cấu trúc, thực hành và phản hồi."),
        ("Lịch và danh sách công việc", "Hỗ trợ ghi nhớ mốc thời gian, phân bổ việc và theo dõi hoàn thành.", "Chỉ quản lý thời gian hoặc task chưa đủ để đại diện cho mục tiêu, chiến lược, tiến độ nhận thức và phản tư."),
        ("Trợ lý AI", "Có thể hỗ trợ giải thích, gợi ý, phản hồi cá nhân hóa và tạo nội dung ban đầu.", "Cần kiểm tra độ tin cậy, tính phù hợp với bối cảnh người học và cơ chế để người học giữ quyền ra quyết định."),
        ("Learning analytics", "Có thể cung cấp dữ liệu về hành vi, tiến độ và phản hồi.", "Dữ liệu chỉ có ý nghĩa khi liên hệ với mục tiêu học và được giải thích cẩn trọng; không nên thay thế đánh giá của người học."),
    ],
    [Inches(1.4), Inches(2.55), Inches(2.45)],
)
add_body(doc, "Bảng trên mô tả giới hạn ở cấp độ chức năng và thiết kế, không phải kết luận rằng một sản phẩm thương mại cụ thể không hiệu quả. Muốn khẳng định mức độ khó khăn, hành vi hoặc ưu tiên của nhóm người học mục tiêu tại HCMUTE, đề tài cần khảo sát và/hoặc UAT trên mẫu người dùng phù hợp.")

add_heading(doc, "5. NHU CẦU NGƯỜI DÙNG RÚT RA TỪ NGHIÊN CỨU")
add_bullet(doc, "Hỗ trợ đặt mục tiêu và lập kế hoạch: ", "Người học cần chuyển mục tiêu dài hạn thành các bước học có thể thực hiện, theo dõi và phản tư. Đây là nhóm chiến lược cốt lõi được nêu trong các nghiên cứu về SRL. [1]–[3]")
add_bullet(doc, "Hỗ trợ quản lý nguồn lực: ", "Người học cần quản lý thời gian, môi trường học, mức nỗ lực và việc tìm kiếm hỗ trợ; các yếu tố này đặc biệt quan trọng trong môi trường có tính tự chủ cao. [2], [3]")
add_bullet(doc, "Phản hồi và theo dõi có ý nghĩa: ", "Dữ liệu tiến độ nên giúp người học hiểu trạng thái học tập và lựa chọn điều chỉnh, thay vì chỉ hiển thị số lần thao tác hoặc thời lượng. [2]")
add_bullet(doc, "Quyền kiểm soát và tính minh bạch: ", "Khi dùng AI hoặc tự động hóa, người học cần biết đề xuất dựa trên thông tin nào, có thể sửa hoặc từ chối đề xuất và không bị thay đổi kế hoạch một cách khó giải thích. Đây là yêu cầu thiết kế rút ra từ nguyên tắc tự điều chỉnh và trách nhiệm của người học đối với mục tiêu của mình. [1]")

add_heading(doc, "6. MỤC TIÊU CỦA ĐỀ TÀI")
add_heading(doc, "6.1. Mục tiêu tổng quát", level=2)
add_body(doc, "Phân tích, thiết kế, phát triển và đánh giá một hệ thống web hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI. Hệ thống hướng đến việc giúp người học chuyển mục tiêu thành kế hoạch khả thi, theo dõi việc thực hiện, phản tư và điều chỉnh theo dữ liệu; đồng thời giữ quyền kiểm soát của người học đối với lịch học chính thức.")
add_heading(doc, "6.2. Mục tiêu cụ thể", level=2)
for i, text in enumerate([
    "Mô hình hóa chu trình tự điều chỉnh học tập thành các thành phần nghiệp vụ có thể thiết kế, triển khai và đánh giá.",
    "Xây dựng cơ chế hỗ trợ tạo lộ trình, lập lịch theo quỹ thời gian, thực thi phiên học, theo dõi tiến độ và phản tư.",
    "Kết hợp AI cho tác vụ cần suy luận ngữ nghĩa với các quy tắc xác định để kiểm tra ràng buộc thời gian, chồng lấn và quan hệ tiên quyết.",
    "Thiết kế cơ chế đề xuất và xác nhận thay đổi, bảo đảm AI không tự áp lịch học khi chưa có thao tác của người học.",
    "Đánh giá kỹ thuật và UAT bằng chỉ số được xác định trước; chỉ kết luận hiệu quả sau khi có dữ liệu thử nghiệm hợp lệ.",
], start=1):
    add_numbered(doc, i, text)

add_heading(doc, "7. HƯỚNG TIẾP CẬN GIẢI PHÁP CỦA FOCUSFLOW")
add_body(doc, "Từ khoảng trống nghiên cứu trên, FocusFlow đề xuất tách Roadmap (học gì và theo thứ tự nào), Schedule (học khi nào) và Learner Model (người học cần hỗ trợ như thế nào). Đây là hướng thiết kế của đề tài, không phải mô tả hiện trạng bên ngoài. AI được dùng để hỗ trợ suy luận và tạo bản đề xuất; các ràng buộc lịch học cần được kiểm tra bằng thuật toán xác định, còn lịch chính thức chỉ được tạo sau khi người học xem xét và xác nhận.")
add_body(doc, "Các giả thuyết thiết kế cần kiểm chứng gồm: quy trình tích hợp có giúp giảm ma sát khi lập kế hoạch; đề xuất lịch có phù hợp với quỹ thời gian; việc kết hợp phiên học, tiến độ và phản tư có giúp người học hiểu tình trạng của mình; và cơ chế kiểm soát có làm người dùng tin tưởng, hoàn thành tác vụ tốt hơn hay không. Những câu hỏi này thuộc phạm vi UAT và không được kết luận chỉ từ thiết kế hoặc mã nguồn.")

add_heading(doc, "8. TÀI LIỆU THAM KHẢO")
references = [
    "[1] Zimmerman, B. J. (2002). Becoming a Self-Regulated Learner: An Overview. Theory Into Practice, 41(2), 64–70. https://doi.org/10.1207/S15430421TIP4102_2",
    "[2] Faza, A., & Lestari, I. A. (2025). Self-Regulated Learning in the Digital Age: A Systematic Review of Strategies, Technologies, Benefits, and Challenges. International Review of Research in Open and Distributed Learning, 26(2), 25–58. ERIC EJ1477329. https://eric.ed.gov/?id=EJ1477329",
    "[3] Guntur, M., & Purnomo, Y. W. (2024). A Meta-Analysis of Self-Regulated Learning Interventions Studies on Learning Outcomes in Online and Blended Environments. Online Learning, 28(3), 563–584. https://doi.org/10.24059/olj.v28i3.4025",
    "[4] UNESCO. (2023). Global Education Monitoring Report 2023: Technology in education: A tool on whose terms? https://unesdoc.unesco.org/ark:/48223/pf0000385723",
    "[5] FocusFlow Engineering Team. Software Requirements Specification v1.3. Tài liệu nội bộ dự án, docs/srs/srs-v1.3.md.",
]
for ref in references:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.25)
    p.paragraph_format.first_line_indent = Inches(-0.25)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.15
    set_font(p.add_run(ref), 10.5)

doc.core_properties.title = "FocusFlow Mục tiêu Bối cảnh và Hiện trạng có nguồn tham khảo"
doc.core_properties.subject = "Báo cáo nghiên cứu với nguồn tài liệu học thuật và tổ chức uy tín"
doc.save(OUTPUT)

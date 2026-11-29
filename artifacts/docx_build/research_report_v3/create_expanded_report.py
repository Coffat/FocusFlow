from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path("/Users/vuthang/Documents/FocusFlow")
SOURCE = ROOT / "artifacts/docx_output/bao_cao_muc_tieu_va_tinh_thuc_tien_focusflow.docx"
OUTPUT = ROOT / "artifacts/docx_output/bao_cao_muc_tieu_hien_trang_va_boi_canh_focusflow.docx"


def clear_body(doc: Document) -> None:
    body = doc._element.body
    section_properties = body.sectPr
    for child in list(body):
        if child is not section_properties:
            body.remove(child)


def font(run, size=12, bold=False, italic=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)


def section(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.keep_with_next = True
    font(p.add_run(text), 15, bold=True)


def subsection(doc: Document, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    font(p.add_run(text), 12.5, bold=True)


def body(doc: Document, text: str, indent=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_after = Pt(7)
    if indent:
        p.paragraph_format.first_line_indent = Inches(0.3)
    font(p.add_run(text), 12)


def bullet(doc: Document, label: str, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.28)
    p.paragraph_format.first_line_indent = Inches(-0.2)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(5)
    font(p.add_run("• "), 12, bold=True)
    font(p.add_run(label), 12, bold=True)
    font(p.add_run(text), 12)


def numbered(doc: Document, number: int, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.22)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(5)
    font(p.add_run(f"{number}. "), 12, bold=True)
    font(p.add_run(text), 12)


def cell_shading(cell, color: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    element = OxmlElement("w:shd")
    element.set(qn("w:fill"), color)
    tc_pr.append(element)


def cell_margins(cell, top=95, start=110, bottom=95, end=110):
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


def table_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = borders.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "6")
        node.set(qn("w:color"), "A6A6A6")


def add_table(doc: Document, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.autofit = False
    table_borders(table)
    for index, text in enumerate(headers):
        cell = table.rows[0].cells[index]
        cell.width = widths[index]
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        cell_shading(cell, "D9E2F3")
        cell_margins(cell)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        font(p.add_run(text), 10.5, bold=True)
    header_pr = table.rows[0]._tr.get_or_add_trPr()
    marker = OxmlElement("w:tblHeader")
    marker.set(qn("w:val"), "true")
    header_pr.append(marker)
    for row_index, row in enumerate(rows):
        cells = table.add_row().cells
        for index, text in enumerate(row):
            cell = cells[index]
            cell.width = widths[index]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index % 2:
                cell_shading(cell, "F4F7FB")
            cell_margins(cell)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = 1.1
            p.paragraph_format.space_after = Pt(0)
            font(p.add_run(text), 10.2)
    return table


doc = Document(SOURCE)
clear_body(doc)
document_section = doc.sections[0]
document_section.top_margin = Inches(0.82)
document_section.bottom_margin = Inches(0.82)
document_section.left_margin = Inches(1.0)
document_section.right_margin = Inches(1.0)

title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.paragraph_format.space_after = Pt(6)
title.paragraph_format.keep_with_next = True
font(title.add_run("BÁO CÁO NỘI DUNG NGHIÊN CỨU"), 21, bold=True)
subtitle = doc.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
subtitle.paragraph_format.space_after = Pt(20)
subtitle.paragraph_format.keep_with_next = True
font(subtitle.add_run("MỤC TIÊU HIỆN TRẠNG VÀ BỐI CẢNH ĐỀ TÀI"), 16, bold=True)

for label, value in [
    ("Đề tài: ", "FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI"),
    ("Phạm vi báo cáo: ", "Mục tiêu, bối cảnh, hiện trạng, hạn chế giải pháp và nhu cầu người dùng"),
    ("Người thực hiện: ", "Vũ Toàn Thắng (23110329) và Phan Đình Duẩn (23110192)"),
    ("Giảng viên hướng dẫn: ", "ThS. Vũ Đình Bảo — Khoa Công nghệ Thông tin, HCMUTE"),
    ("Ngày lập: ", "20/11/2026"),
]:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    font(p.add_run(label), 12, bold=True)
    font(p.add_run(value), 12)

section(doc, "1. TÓM TẮT VẤN ĐỀ NGHIÊN CỨU")
body(doc, "Đề tài FocusFlow nghiên cứu bài toán hỗ trợ tự học trong điều kiện người học phải tự xác định mục tiêu, lựa chọn học liệu, phân bổ thời gian và duy trì động lực. Trọng tâm không phải là tạo thêm một công cụ ghi chú, lịch hay chatbot, mà là xây dựng một hệ thống điều phối chu trình học tập cá nhân từ mục tiêu dài hạn đến hành động hằng ngày, có khả năng theo dõi, phản tư và phục hồi kế hoạch khi bối cảnh thay đổi.")
body(doc, "Bài toán được tiếp cận theo chu trình Understand → Plan → Schedule → Adapt → Learn → Improve và mô hình học tập tự điều chỉnh của Zimmerman. Đề tài tách ba lớp quyết định: Roadmap xác định nội dung và thứ tự học; Schedule xác định thời điểm thực hiện; Learner Model lưu giữ thông tin hồ sơ, phản hồi và mức độ thành thạo để phục vụ cá nhân hóa. Sự tách biệt này là điều kiện để thay đổi lịch rảnh hoặc một biến cố không làm mất cấu trúc học tập đã hình thành.")

section(doc, "2. BỐI CẢNH VÀ HIỆN TRẠNG")
subsection(doc, "2.1. Bối cảnh tự học và tái đào tạo kỹ năng")
body(doc, "Tự học và tái đào tạo kỹ năng, đặc biệt trong lập trình, công nghệ mới, ngoại ngữ và chứng chỉ chuyên môn, ngày càng diễn ra ngoài khuôn khổ lớp học có lịch cố định. Người học thường vừa học vừa đi làm hoặc học chính khóa; quỹ thời gian rảnh không ổn định, mục tiêu đa dạng và thiếu người hướng dẫn theo sát. Do đó, một mục tiêu như học Backend trong ba tháng hay ôn chứng chỉ trong tám tuần chỉ có giá trị khi được chuyển thành các nhiệm vụ có thứ tự, có thời lượng và phù hợp với thời gian thực tế của từng cá nhân.")
body(doc, "Qua tài liệu định nghĩa bài toán và nghiên cứu đối sánh của đề tài, hiện trạng phổ biến là người học phải ghép nhiều công cụ rời rạc: chatbot để hỏi lộ trình, lịch điện tử để giữ khung giờ, ứng dụng Pomodoro để tập trung, ứng dụng ghi chú để lưu kiến thức và bảng task để theo dõi tiến độ. Dữ liệu giữa các công cụ không tạo thành một vòng đời thống nhất; người học phải tự đóng vai trò điều phối viên của chính quá trình học.")

subsection(doc, "2.2. Quy trình tự học hiện tại")
add_table(doc,
    ["Bước", "Thao tác và công cụ thường dùng", "Vấn đề phát sinh"],
    [
        ("1. Xác định mục tiêu", "Người học tự đặt mục tiêu hoặc tìm tư vấn trên chatbot, diễn đàn, video.", "Mục tiêu thường rộng; thiếu tiêu chí đầu ra, trình độ đầu vào và hạn thời gian rõ ràng."),
        ("2. Tìm học liệu", "Tìm khóa học, tài liệu, lộ trình mẫu trên web; lưu trong ghi chú hoặc bookmark.", "Nguồn phân tán; khó đánh giá thứ tự học, độ tin cậy và sự phù hợp với mục tiêu cá nhân."),
        ("3. Phân rã kế hoạch", "Tự chia nội dung thành việc cần làm qua Notion, Todoist, Trello hoặc bảng tính.", "Task thường là danh sách phẳng, không gắn với quan hệ tiên quyết, thời lượng hay năng lực hiện tại."),
        ("4. Sắp lịch", "Chuyển task sang Google Calendar hoặc lịch cá nhân, tự kéo thả khung giờ.", "Lịch tĩnh, không tự đối chiếu quỹ thời gian rảnh hoặc lịch bận; một lần bỏ lỡ có thể làm dồn kế hoạch."),
        ("5. Thực thi", "Dùng ứng dụng Pomodoro, ghi chú, checklist và tài liệu ở các cửa sổ riêng.", "Chuyển đổi ngữ cảnh nhiều; dữ liệu thời gian học, task hoàn thành và ghi chú không liên kết."),
        ("6. Theo dõi và phản tư", "Tick task, tự nhìn lại lịch hoặc tổng hợp thủ công cuối tuần.", "Thiếu dữ liệu nhất quán để biết vì sao kế hoạch lệch, phần nào khó hoặc cần điều chỉnh."),
        ("7. Xử lý gián đoạn", "Tự kéo thả từng task, bỏ bớt task hoặc bắt đầu lại một kế hoạch mới.", "Tốn thời gian, dễ phá vỡ thứ tự kiến thức và làm giảm động lực quay lại học."),
    ],
    [Inches(0.8), Inches(2.65), Inches(2.95)],
)

subsection(doc, "2.3. Các hạn chế của phương pháp và giải pháp hiện tại")
body(doc, "Các giải pháp phổ biến có giá trị riêng nhưng phần lớn tối ưu từng lát cắt. ChatGPT hoặc Claude hỗ trợ gợi ý và giải thích, nhưng kết quả thường là văn bản thụ động, không tự gắn với lịch rảnh, tiến độ thực thi và vòng đời task. Google Calendar quản lý thời gian tốt nhưng không hiểu logic học tập, đặc biệt là quan hệ tiên quyết giữa các bài học. Notion và Obsidian mạnh về lưu trữ tri thức nhưng đòi hỏi người dùng tự thiết kế cấu trúc và không chủ động đưa họ vào phiên học. Todoist, Trello hoặc bảng tính theo dõi task tốt nhưng không có cơ chế phục hồi kế hoạch học khi task bị quá hạn.")
body(doc, "Các công cụ tự động hóa lịch như Reclaim.ai hoặc Motion giải quyết xung đột thời gian trong bối cảnh công việc, nhưng không được thiết kế để bảo toàn cấu trúc sư phạm của lộ trình học. Nếu hệ thống tự ý đổi lịch mà không bảo toàn task tiền đề, không phân biệt một lộ trình với các lộ trình khác, hoặc không hiển thị tác động thay đổi, người học có thể mất quyền kiểm soát. Vì vậy, đề tài không xem tự động hóa tuyệt đối là mục tiêu mà áp dụng nguyên tắc Human-in-the-Loop: AI tạo đề xuất, hệ thống kiểm tra ràng buộc và người học chủ động Apply.")

section(doc, "3. NHU CẦU CỦA NGƯỜI DÙNG")
subsection(doc, "3.1. Nhu cầu chức năng")
for label, text in [
    ("Làm rõ mục tiêu và tạo lộ trình: ", "Người học cần biến mục tiêu mơ hồ thành Milestone và Task có thứ tự, thời lượng ước tính, điều kiện tiên quyết và tiêu chí hoàn thành."),
    ("Lập lịch theo hoàn cảnh thực tế: ", "Người học cần khai báo quỹ thời gian rảnh, lịch bận và hạn chót để hệ thống đề xuất lịch khả thi thay vì một kế hoạch lý tưởng hóa."),
    ("Thực thi trong một không gian thống nhất: ", "Người học cần mở phiên học, dùng timer, checklist, ghi chú và ghi nhận takeaway mà không phải chuyển qua nhiều ứng dụng."),
    ("Phục hồi có kiểm soát: ", "Khi bỏ lỡ buổi học hoặc tạm dừng, người học cần biết task nào bị ảnh hưởng, xem phương án phục hồi và giữ quyền xác nhận thay đổi lịch."),
    ("Theo dõi và phản tư: ", "Người học cần biết mức độ hoàn thành, mức độ bám lịch, thời gian tập trung và các tín hiệu khó khăn để cải thiện chiến lược học."),
]:
    bullet(doc, label, text)

subsection(doc, "3.2. Nhu cầu về chất lượng và độ tin cậy")
for label, text in [
    ("Tính minh bạch: ", "Mọi đề xuất do AI tạo ra phải được hiển thị dưới dạng đề xuất có thể xem xét, chỉnh sửa hoặc từ chối; không tự ghi đè lịch chính thức."),
    ("Tính đúng đắn: ", "Lịch học phải tôn trọng quỹ thời gian rảnh, tránh chồng lấn và bảo toàn quan hệ tiên quyết trước khi được áp dụng."),
    ("Tính liên tục: ", "Dữ liệu task, phiên học, ghi chú và tiến độ phải được lưu nhất quán để người học có thể tiếp tục sau khi gián đoạn."),
    ("Tính dễ dùng và khả dụng: ", "Luồng tạo lộ trình, bắt đầu phiên học và điều chỉnh lịch phải rõ ràng, responsive, hỗ trợ tiếp cận và không tạo thêm tải nhận thức."),
    ("An toàn dữ liệu và kiểm soát chi phí AI: ", "Thông tin cá nhân, token tích hợp và dữ liệu lịch cần được bảo vệ; mọi lời gọi AI phải có hạn ngạch, theo dõi và phương án thao tác thủ công khi dịch vụ không sẵn sàng."),
]:
    bullet(doc, label, text)

section(doc, "4. MỤC TIÊU CỦA ĐỀ TÀI")
subsection(doc, "4.1. Mục tiêu tổng quát")
body(doc, "Phân tích, thiết kế, phát triển và đánh giá một hệ thống web hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI. Hệ thống cần giúp người học biến mục tiêu thành kế hoạch khả thi, thực hiện học tập có theo dõi, phục hồi kế hoạch khi có gián đoạn và cải thiện chiến lược học trên cơ sở dữ liệu; đồng thời bảo đảm người học luôn kiểm soát lịch học chính thức.")
subsection(doc, "4.2. Mục tiêu cụ thể")
for index, text in enumerate([
    "Xác định và mô hình hóa các rào cản của người tự học: rào cản phân rã mục tiêu, phân mảnh công cụ và đứt gãy kế hoạch khi có biến cố.",
    "Thiết kế mô hình Roadmap, Schedule và Learner Model độc lập nhưng liên kết để hỗ trợ thay đổi lịch rảnh mà không phải tái tạo toàn bộ lộ trình.",
    "Xây dựng luồng quản lý mục tiêu, lộ trình, task, thời gian rảnh, đề xuất lịch, lịch chính thức, phiên học, ghi chú, check-in và dữ liệu phân tích.",
    "Tích hợp AI trong các tác vụ cần suy luận ngữ nghĩa; áp dụng cổng kiểm tra xác định cho cấu trúc dữ liệu, thời lượng, quan hệ tiên quyết, chồng lấn lịch và quyền sở hữu tài nguyên.",
    "Thiết kế cơ chế phục hồi gồm phát hiện quá hạn, tạm dừng, đề xuất tái lập lịch và ghi nhận thay đổi, theo nguyên tắc không tự dời OfficialSchedule khi chưa có thao tác xác nhận của người học.",
    "Kiểm thử và đánh giá hệ thống bằng các thước đo kỹ thuật và UAT; các ngưỡng mục tiêu được xác định trước, còn kết quả thực nghiệm chỉ được kết luận sau khi thu thập dữ liệu hợp lệ.",
], start=1):
    numbered(doc, index, text)

section(doc, "5. CÁCH TIẾP CẬN GIẢI QUYẾT VẤN ĐỀ")
body(doc, "FocusFlow phân tách rạch ròi AI Reasoning và Deterministic Scheduling. AI hỗ trợ làm rõ mục tiêu, phân rã lộ trình, gợi ý chiến lược phục hồi và phản tư. Các ràng buộc cứng như số giờ rảnh, khung giờ, chồng lấn, thứ tự DAG và quy tắc áp dụng lịch được kiểm tra bằng mã nguồn xác định. Nhờ đó, hệ thống không phụ thuộc hoàn toàn vào câu trả lời của mô hình ngôn ngữ và có thể kiểm thử được các quy tắc quan trọng.")
add_table(doc,
    ["Thành phần", "Vai trò trong nghiên cứu", "Nguyên tắc kiểm soát"],
    [
        ("Roadmap", "Mô tả học gì, theo thứ tự nào; gồm Goal, Milestone, Task và quan hệ tiên quyết.", "Giữ cấu trúc học tập; không bị thay thế chỉ vì thời gian rảnh thay đổi."),
        ("Schedule", "Mô tả học khi nào; gồm ScheduleProposal, OfficialSchedule và các khối lịch.", "AI chỉ tạo DRAFT; Apply của người học mới ghi lịch chính thức sau kiểm tra."),
        ("Learner Model", "Lưu hồ sơ, bộ nhớ học tập, phản hồi và mức độ thành thạo xuyên nhiều lộ trình.", "Dữ liệu được cập nhật có kiểm soát theo vòng đời học tập, không suy diễn tùy tiện."),
        ("Study Workspace", "Hỗ trợ thực thi phiên học qua timer, checklist, ghi chú, heartbeat và takeaway.", "Gắn dữ liệu thực thi với task và phiên học để có cơ sở phân tích, phản tư."),
        ("Evaluation and Adaptation", "Tổng hợp tiến độ, bằng chứng học tập, phát hiện quá hạn và hỗ trợ phục hồi.", "Không tự dời lịch quá hạn; phương án thay đổi phải có đề xuất và sự chấp thuận phù hợp."),
    ],
    [Inches(1.25), Inches(3.0), Inches(2.15)],
)

section(doc, "6. CƠ SỞ HIỆN THỰC VÀ KẾ HOẠCH ĐÁNH GIÁ")
body(doc, "Mã nguồn hiện tại cho thấy hệ thống đã được tổ chức theo bốn bounded context account, planning, execution và evaluation, dùng shared kernel cho các năng lực chung. Backend có các router cho account, availability, planning/roadmaps, execution/tasks/sessions và evaluation/analytics; frontend có các feature dashboard, roadmaps, workspace, schedule, tasks, analytics, profile, settings và admin. Cấu trúc này tạo cơ sở kỹ thuật để kiểm chứng chu trình từ lập kế hoạch, thực thi đến đánh giá thay vì chỉ trình diễn các chức năng rời rạc.")
body(doc, "Kế hoạch đánh giá phân biệt hai lớp. Lớp kỹ thuật kiểm tra các ràng buộc của lịch, quyền sở hữu dữ liệu, trạng thái draft/apply, độ bền phiên học và tính nhất quán của dữ liệu. Lớp hiệu quả sử dụng được đánh giá qua UAT, với các chỉ số mục tiêu đã xác định trong tài liệu KPI: thời gian khởi tạo lộ trình, tỷ lệ hoàn thành task trong phiên, tỷ lệ bám sát lộ trình, tỷ lệ hoàn thành tác vụ và điểm SUS. Các ngưỡng như thời gian tạo lộ trình không quá 5 phút, tỷ lệ hoàn thành tác vụ tối thiểu 90% và SUS tối thiểu 80 là tiêu chí nghiệm thu dự kiến, không phải kết quả đã được tuyên bố đạt.")

section(doc, "7. PHẠM VI VÀ GIỚI HẠN")
body(doc, "Đề tài tập trung vào tự học cá nhân và điều phối lộ trình học tập, không thay thế hệ thống LMS, không chấm bài chuyên môn tự động và không cấp chứng chỉ. AI là thành phần hỗ trợ ra quyết định, không phải chủ thể tự áp lịch hoặc học thay người dùng. Các tính năng tích hợp ngoài như lịch và thanh toán chỉ được đánh giá trong phạm vi thiết kế, adapter hoặc môi trường mô phỏng theo quy định của dự án; mọi kết luận về hiệu quả với người dùng phải dựa trên dữ liệu UAT thực tế.")

section(doc, "8. TÀI LIỆU CĂN CỨ")
for text in [
    "FocusFlow — Problem Definition & Requirements Discovery Document, docs/requirements/problem-definition.md.",
    "FocusFlow — Khảo sát Nhu cầu Tự học & Nghiên cứu Đối sánh Giải pháp, docs/requirements/user-survey-and-benchmarking.md.",
    "FocusFlow — Business Goals & KPI, docs/requirements/business-goals-and-kpis.md.",
    "Software Requirements Specification v1.3, docs/srs/srs-v1.3.md.",
    "PROJECT STATUS REPORT — Week 11, docs_ute/03_status_reports/PROJECT STATUS REPORT - Week 11.docx.",
    "Mã nguồn hiện thực: backend/src và frontend/src/app.",
]:
    bullet(doc, "", text)

doc.core_properties.title = "Báo cáo mục tiêu hiện trạng và bối cảnh đề tài FocusFlow"
doc.core_properties.subject = "Báo cáo kỹ thuật về mục tiêu, hiện trạng và bối cảnh nghiên cứu"
doc.save(OUTPUT)

from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

SOURCE = Path("/Users/vuthang/Documents/FocusFlow/artifacts/docx_output/FocusFlow_MucTieu_da_cap_nhat_nguon.docx")
OUTPUT = Path("/Users/vuthang/Documents/FocusFlow/artifacts/docx_output/FocusFlow_MucTieu_ban_nop_giang_vien.docx")


def set_font(run, size=12, bold=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = False
    run.font.color.rgb = RGBColor(0, 0, 0)


def replace(doc, index, text, size=12, bold=False):
    paragraph = doc.paragraphs[index]
    paragraph.clear()
    set_font(paragraph.add_run(text), size=size, bold=bold)


doc = Document(SOURCE)

# Keep the report structure while replacing meta commentary with a formal
# submission voice from the student team.
replace(doc, 0, "BÁO CÁO NỘI DUNG NGHIÊN CỨU", size=21, bold=True)
replace(doc, 1, "MỤC TIÊU BỐI CẢNH VÀ HIỆN TRẠNG ĐỀ TÀI", size=16, bold=True)
replace(doc, 3, "Nội dung báo cáo: Mục tiêu, bối cảnh nghiên cứu, hiện trạng, khoảng trống và nhu cầu người học", size=12)
replace(doc, 6, "Ngày lập: 20/11/2026", size=12)

replace(doc, 7, "1. TỔNG QUAN VỀ ĐỀ TÀI", size=15, bold=True)
replace(doc, 8, "Nhóm thực hiện lựa chọn nghiên cứu bài toán hỗ trợ tự học trong môi trường số, nơi người học cần chủ động xác định mục tiêu, tổ chức thời gian, theo dõi tiến độ và điều chỉnh chiến lược học tập. Các nghiên cứu về Self-Regulated Learning cho thấy đặt mục tiêu, lập kế hoạch, quản lý thời gian, theo dõi và tự phản tư là những thành tố quan trọng đối với quá trình học tự chủ. [1]–[3]", size=12)
replace(doc, 9, "Trên cơ sở đó, đề tài FocusFlow được định hướng như một hệ thống hỗ trợ người học liên kết mục tiêu, kế hoạch, lịch học, hoạt động thực hiện và phản tư trong một chu trình thống nhất. Giải pháp đề xuất của nhóm thực hiện được xây dựng nhằm hỗ trợ quá trình tự điều chỉnh học tập; hiệu quả của giải pháp sẽ được kiểm chứng thông qua đánh giá kỹ thuật và thử nghiệm với người dùng.", size=12)

replace(doc, 18, "Từ cơ sở lý thuyết SRL, nhóm thực hiện xác định quá trình tự học là một vòng lặp gồm xác định mục tiêu, lập kế hoạch, tổ chức nguồn lực và thời gian, thực hiện, theo dõi tiến độ, phản tư và điều chỉnh. Bảng dưới đây trình bày các hoạt động chủ yếu cùng những rủi ro có thể phát sinh khi người học thiếu công cụ hỗ trợ phù hợp. [1]–[3]", size=12)
replace(doc, 20, "Các nghiên cứu về SRL trong môi trường số cho thấy công nghệ giáo dục, nền tảng học trực tuyến, trợ lý AI và learning analytics có thể hỗ trợ người học. Tuy nhiên, các thành phần này thường được khai thác tách rời; vì vậy, việc liên kết mục tiêu, hành động, theo dõi và phản tư thành một quy trình thống nhất vẫn là yêu cầu cần được quan tâm trong thiết kế hệ thống hỗ trợ tự học. [2]", size=12)
replace(doc, 21, "Từ phân tích trên, nhóm thực hiện xác định nhu cầu cần có một giải pháp hỗ trợ ở cấp độ quy trình, thay vì chỉ bổ sung một chức năng đơn lẻ. Mức độ khó khăn, hành vi và ưu tiên của nhóm người học mục tiêu sẽ được xác nhận bằng khảo sát và thử nghiệm người dùng trong giai đoạn đánh giá của đề tài.", size=12)
replace(doc, 22, "5. NHU CẦU CỦA NGƯỜI HỌC", size=15, bold=True)
replace(doc, 23, "Hỗ trợ đặt mục tiêu và lập kế hoạch: Người học cần chuyển mục tiêu dài hạn thành các bước học có thể thực hiện, theo dõi và phản tư. Đây là nhóm chiến lược cốt lõi trong nghiên cứu về SRL. [1]–[3]", size=12)
replace(doc, 24, "Hỗ trợ quản lý nguồn lực: Người học cần quản lý thời gian, môi trường học, mức nỗ lực và việc tìm kiếm hỗ trợ; các yếu tố này đặc biệt quan trọng trong môi trường có tính tự chủ cao. [2], [3]", size=12)
replace(doc, 25, "Phản hồi và theo dõi có ý nghĩa: Dữ liệu tiến độ cần giúp người học nhận diện trạng thái học tập và lựa chọn điều chỉnh phù hợp, thay vì chỉ phản ánh số lần thao tác hoặc thời lượng. [2]", size=12)
replace(doc, 26, "Quyền kiểm soát và tính minh bạch: Khi sử dụng AI hoặc cơ chế tự động hóa, người học cần có khả năng xem xét, chỉnh sửa hoặc từ chối đề xuất và không bị thay đổi kế hoạch theo cách khó giải thích. [1]", size=12)

replace(doc, 29, "Nhóm thực hiện đặt mục tiêu phân tích, thiết kế, phát triển và đánh giá một hệ thống web hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI. Hệ thống hướng đến việc hỗ trợ người học chuyển mục tiêu thành kế hoạch khả thi, theo dõi việc thực hiện, phản tư và điều chỉnh theo dữ liệu; đồng thời bảo đảm người học giữ quyền kiểm soát đối với lịch học chính thức.", size=12)
replace(doc, 36, "7. ĐỊNH HƯỚNG GIẢI PHÁP", size=15, bold=True)
replace(doc, 37, "Từ các khoảng trống đã phân tích, nhóm thực hiện đề xuất tách ba thành phần: Roadmap nhằm xác định nội dung và thứ tự học; Schedule nhằm xác định thời điểm học; và Learner Model nhằm lưu giữ thông tin cần thiết để hỗ trợ cá nhân hóa. AI được sử dụng cho các tác vụ cần suy luận và tạo đề xuất; các ràng buộc lịch học được kiểm tra bằng thuật toán xác định. Lịch chính thức chỉ được tạo sau khi người học xem xét và xác nhận.", size=12)
replace(doc, 38, "Nhóm thực hiện xác định các nội dung cần kiểm chứng gồm: mức độ thuận tiện khi lập kế hoạch; mức độ phù hợp của đề xuất lịch với quỹ thời gian; khả năng hỗ trợ người học theo dõi và phản tư; và mức độ tin cậy của cơ chế kiểm soát đề xuất. Các nội dung này sẽ được đánh giá bằng kiểm thử kỹ thuật và UAT; kết luận chỉ được đưa ra trên cơ sở dữ liệu thử nghiệm hợp lệ.", size=12)

# Keep the bibliography compact and prevent a lone reference from spilling to a
# mostly empty final page.
for index in range(40, 45):
    paragraph = doc.paragraphs[index]
    for run in paragraph.runs:
        set_font(run, size=10)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0

doc.core_properties.title = "Báo cáo mục tiêu bối cảnh và hiện trạng đề tài FocusFlow"
doc.save(OUTPUT)

"""Sinh SRS-FocusFlow.docx/.pdf"""
import json, os, re
from khuon import Doc, OUT, SRC, para
from dac_ta import UC, AC, MOI, NHANH
BCT = json.load(open(SRC + "/du_lieu/bcT.json"))
T = lambda p: next(v for k, v in BCT.items() if k.startswith(p))
REQ = open(os.path.abspath(OUT + "/../../docs/uml/01-requirements/requirements.md"), encoding="utf8").read()
MAT = open(os.path.abspath(OUT + "/../../docs/uml/11-traceability.md"), encoding="utf8").read()
SD = "/SDD-FocusFlow.docx"
d = Doc("Đặc tả yêu cầu phần mềm (SRS) – FocusFlow", ["TÀI LIỆU ĐẶC TẢ YÊU CẦU PHẦN MỀM", "(SOFTWARE REQUIREMENTS SPECIFICATION – SRS)"])
d.front.append(para("DANH MỤC CHỮ VIẾT TẮT", 1059))
ab = [r for r in T("DANH MỤC CHỮ VIẾT TẮT")[1:]]
for x in (["BUSR", "Business Rule – quy tắc nghiệp vụ trong SRS"], ["FR", "Functional Requirement – yêu cầu chức năng"], ["OS", "Operational Specification – thông số vận hành trong SRS"], ["OTP", "One-Time Password – mã dùng một lần"], ["SDD", "Software Design Description – tài liệu thiết kế phần mềm"], ["WRLS", "Chỉ số North Star về buổi học hữu ích trong tuần, định nghĩa ở FR-REPORT-001"]):
    if not any(r[0] == x[0] for r in ab): ab.append(x)
ab = [r for r in ab if r[0] not in ("GVHD", "GVPB", "KPI", "PR", "CI/CD", "SUS")]; ab.sort(key=lambda r: r[0])
b0 = d.b; d.b = []; d.table("", ["Chữ viết tắt", "Ý nghĩa"], ab, [2200, 6872]); d.front += d.b; d.b = b0

# ---------------------------------------------------------------- 1
d.h1("GIỚI THIỆU")
d.h2("Mục đích tài liệu")
d.p("Tài liệu này đặc tả yêu cầu của FocusFlow, hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng có tích hợp AI. Tài liệu trả lời câu hỏi hệ thống phải làm gì, cho ai và khi nào thì được coi là đạt. Cách hệ thống được thiết kế để đáp ứng các yêu cầu đó nằm trong tài liệu thiết kế phần mềm (SDD-FocusFlow) đi kèm.",
    "Tài liệu là một phần hồ sơ nộp của tiểu luận chuyên ngành. Số hiệu use case, bảng và quy tắc trùng với báo cáo FocusFlow. Nội dung đã được đối chiếu với mã nguồn tại commit 15c02fc8 trên nhánh main" + (f", cộng với ba use case mới trên nhánh {NHANH}" if MOI else "") + "; chỗ nào thiết kế và mã nguồn khác nhau đều được ghi rõ ở Mục 7.4.")
d.h2("Phạm vi sản phẩm")
d.p("FocusFlow là ứng dụng web giúp người tự học đi từ một mục tiêu lớn đến lịch học từng ngày, học trong một không gian tập trung và điều chỉnh kế hoạch khi không theo kịp. Phạm vi gồm sáu phân hệ:")
d.ul("**Tài khoản và gói dịch vụ:** đăng ký, đăng nhập, hồ sơ, thời gian rảnh, bộ nhớ người học, thông báo, hạn ngạch AI, nâng cấp gói, quyền riêng tư.",
     "**Lập kế hoạch lộ trình:** làm rõ mục tiêu, nạp tài liệu, sinh cột mốc, tạo đề xuất lịch, thử nhịp học khác, kiểm định và áp dụng lịch.",
     "**Thực thi học tập và lịch ngoại vi:** Tiêu điểm hôm nay, phiên học tập trung, dời lịch, chia nhỏ nhiệm vụ, đồng bộ Google Calendar, WebCal và tệp .ics.",
     "**Đánh giá học tập:** báo cáo tiến độ, bài kiểm tra cột mốc, ôn tập, đánh giá tuần và tháng.",
     "**Thích ứng:** tạm dừng, tiếp tục, phục hồi công việc quá hạn, khởi động lại lộ trình gián đoạn, cảnh báo quá hạn.",
     "**Quản trị:** người dùng, gói và hạn ngạch, đối soát thanh toán, giám sát vận hành, cấu hình AI và danh mục gói.")
d.p("Bảng 1.1 liệt kê các hạng mục nằm ngoài phạm vi.")
d.table("Các hạng mục ngoài phạm vi", T("Bảng 1.6.")[0], T("Bảng 1.6.")[1:], [800, 4136, 4136], center=(0,))
d.h2("Đối tượng đọc")
d.ul("**Giảng viên hướng dẫn và hội đồng:** đối chiếu phạm vi, tiêu chí chấp nhận với sản phẩm chạy thật.", "**Nhóm phát triển:** căn cứ để thiết kế, lập trình và xác định khi nào một chức năng hoàn thành.", "**Người kiểm thử:** nguồn để viết ca kiểm thử từ tiêu chí Given/When/Then ở Chương 4.")
d.h2("Tài liệu tham chiếu")
d.table("Tài liệu tham chiếu", ["Tài liệu", "Vị trí", "Vai trò"], [
    ["SRS v1.8 (baseline CCB gần nhất: v1.4, 05/11/2026)", "docs/srs/srs.md", "Nguồn chân lý về nghiệp vụ: 28 use case cấp yêu cầu, FR, NFR, BUSR"],
    ["Bộ tài liệu UML", "docs/uml/", "Danh mục 51 use case chi tiết, sơ đồ, ma trận truy vết"],
    ["ADR-001 đến ADR-010", "docs/decisions/", "Nguồn chân lý về quyết định kỹ thuật"],
    ["Báo cáo tiểu luận FocusFlow", "docs_ute/04_bao_cao/BaoCao-FocusFlow.docx", "Khảo sát nhu cầu, kết quả kiểm thử, triển khai và thực nghiệm"],
    ["Tài liệu thiết kế (SDD)", "docs_ute/06_srs_sdd/SDD-FocusFlow.docx", "Kiến trúc, dữ liệu, lớp, tuần tự, API"]], [3000, 3272, 2800], 22)
d.h2("Quy ước")
d.ul("Mã use case có dạng UC-<phân hệ>-<số>, ví dụ UC-PLAN-05. Mã UC-01 đến UC-28 là use case cấp yêu cầu của SRS gốc.", "“Hệ thống” là FocusFlow. Task là nhiệm vụ học tập, Milestone là cột mốc, Backlog là danh sách nhiệm vụ chưa có ngày học, Apply là thao tác áp dụng bản đề xuất.",
     "Luồng thay thế và ngoại lệ đánh số theo bước gốc: 3a là nhánh của bước 3.", "Tên trạng thái, tên bảng và mã lỗi viết đúng như trong mã nguồn.", "Tiêu chí chấp nhận viết theo mẫu Given (điều kiện) – When (thao tác) – Then (kết quả).")

# ---------------------------------------------------------------- 2
d.h1("MÔ TẢ TỔNG QUAN")
d.h2("Bối cảnh sản phẩm")
d.p("FocusFlow là một ứng dụng web phục vụ hai nhóm người dùng và giao tiếp với các hệ thống bên ngoài như Hình 2.1. Hệ thống hoạt động theo chu trình sáu bước Understand → Plan → Schedule → Adapt → Learn → Improve, khớp với ba pha của mô hình học tập tự điều chỉnh (Forethought, Performance, Self-Reflection).")
d.fig("bc-4-1-ngu-canh", "Sơ đồ ngữ cảnh của hệ thống FocusFlow", 14)
d.p("Ba khái niệm sau được tách riêng, và mọi yêu cầu trong tài liệu đều dựa trên cách tách này:")
d.ul("**Roadmap – học gì, theo thứ tự nào:** cột mốc, nhiệm vụ, công sức ước lượng và quan hệ tiên quyết. AI tham gia ở phần này.", "**Schedule – học khi nào:** các khối lịch đặt vào ngày giờ cụ thể. Phần này do bộ lập lịch tất định tính; đổi giờ rảnh chỉ phải xếp lại lịch, không tạo lại Roadmap.", "**Learner Model – người học học như thế nào:** thói quen, mục ghi nhớ và mức thành thạo khái niệm, được giữ qua nhiều lộ trình.")
d.h2("Mô hình quy trình nghiệp vụ")
d.p("Quy trình chính đi từ mục tiêu học tập đến lịch học chính thức (Hình 2.2). Có hai điểm quyết định đều thuộc về người học: duyệt cột mốc trước khi AI phân rã nhiệm vụ, và Apply trước khi lịch có hiệu lực. AI chỉ làm phần suy luận ngữ nghĩa; việc xếp lịch và kiểm tra ràng buộc cứng do bộ lập lịch tất định đảm nhận.")
d.fig("bc-3-1-quy-trinh-tong-the", "Quy trình tổng thể từ mục tiêu đến lịch học chính thức", 18)
d.p("Lưu ý khi đọc Hình 2.2: người học không áp dụng thì bản đề xuất vẫn giữ trạng thái DRAFT. Bản nháp chỉ chuyển DISCARDED khi có bản mới thay thế hoặc khi dữ liệu lập lịch thay đổi.",
    "Quy trình thứ hai xử lý khi người học không theo kịp lịch. Tác vụ định kỳ quét nhiệm vụ quá hạn theo múi giờ của từng người, gửi cảnh báo và không tự dời ngày học (UC-ADAPT-05, Hình {hinh:act-UC-ADAPT-05}). Người học chọn tạm dừng lộ trình (UC-ADAPT-01), dời thủ công (UC-EXEC-02), chia nhỏ nhiệm vụ bị dời nhiều lần (UC-EXEC-06) hoặc yêu cầu AI đề xuất phục hồi (UC-ADAPT-03, Hình {hinh:act-UC-ADAPT-03}). Khi đã bỏ học từ 7 ngày, người học khởi động lại lộ trình (UC-ADAPT-04). Đề xuất phục hồi và khởi động lại vẫn là bản nháp và chỉ có hiệu lực khi Apply.")
d.table("Các bước của quy trình chính và use case tương ứng", ["Bước", "Người thực hiện", "Kết quả", "Use case"], [
    ["1. Nhập mục tiêu, làm rõ", "Người học, AI", "Goal, Roadmap INITIALIZED, ngữ cảnh làm rõ", "UC-PLAN-01"], ["2. Nạp tài liệu (tùy chọn)", "Người học", "Nguồn INDEXED, các đoạn tri thức", "UC-PLAN-02"],
    ["3. Sinh và duyệt cột mốc", "AI đề xuất, người học duyệt", "Milestone APPROVED", "UC-PLAN-03"], ["4. Phân rã nhiệm vụ, xếp lịch", "AI phân rã, bộ lập lịch xếp", "ScheduleProposal DRAFT", "UC-PLAN-04, UC-PLAN-09"],
    ["5. Xem, sửa, Apply", "Người học", "OfficialSchedule, Roadmap ACTIVE", "UC-PLAN-05"], ["6. Học theo lịch", "Người học", "Phiên học, đúc kết, tiến độ", "UC-EXEC-01, 03, 04, 05"],
    ["7. Kiểm chứng và phản tư", "Người học, AI", "Cột mốc PROVEN, đánh giá tuần", "UC-EVAL-02, UC-EVAL-04"], ["8. Điều chỉnh khi trễ", "Người học, AI", "Bản nháp phục hồi, khởi động lại hoặc lịch tịnh tiến", "UC-ADAPT-01 đến 04, UC-EXEC-06"]], [2500, 2000, 2772, 1800], 22)
d.h2("Tác nhân")
d.p("Hệ thống có 8 tác nhân. Người học và Quản trị viên kế thừa tác nhân trừu tượng Người dùng đã đăng ký; bốn hệ thống bên ngoài là tác nhân phụ.")
d.table("Danh sách tác nhân", T("Bảng 3.1.")[0], T("Bảng 3.1.")[1:], [1100, 2500, 2000, 3472], 22)
d.h2("Ràng buộc, giả định và phụ thuộc")
d.ul("**Ràng buộc sản phẩm:** AI chỉ tạo bản đề xuất; chỉ thao tác Apply của người học mới ghi lịch chính thức. Hệ thống không tự dời ngày học khi quá hạn.",
     "**Ràng buộc kỹ thuật:** backend Python 3.12, FastAPI, SQLAlchemy 2.0 bất đồng bộ; frontend Angular 21; PostgreSQL 16 với pgvector; Redis; đóng gói 4 container Docker Compose.",
     "**Ràng buộc pháp lý:** người dùng xác nhận đủ 16 tuổi, đồng ý điều khoản và chính sách bảo mật; có quyền xuất và xóa dữ liệu cá nhân.",
     "**Giả định:** người học có trình duyệt hiện đại và kết nối mạng; tự khai báo thời gian rảnh trung thực.",
     "**Tuân thủ chuẩn:** RFC 5545 (iCalendar), OAuth 2.0 (kết nối lịch), GDPR Điều 17 (xóa dữ liệu cá nhân).",
     "**Giới hạn:** không có ứng dụng native, tính năng cộng đồng hay LMS đầy đủ (Bảng 1.1).",
     "**Phụ thuộc:** nhà cung cấp LLM và dịch vụ embedding, PayOS, Google (đăng nhập, Calendar), máy chủ SMTP. Khi AI không khả dụng, người học vẫn lập kế hoạch thủ công được (UC-PLAN-07).")
d.h2("Đặc điểm người dùng")
d.table("Đặc điểm người dùng", ["Nhóm", "Đặc điểm", "Hệ quả đối với yêu cầu"], [
    ["Người học", "Tự học, quỹ thời gian hạn hẹp, dùng máy tính và điện thoại, không giả định có kỹ năng kỹ thuật hay lập kế hoạch", "Giao diện tiếng Việt, responsive, tiếp cận được; đề xuất AI phải được Apply"],
    ["Quản trị viên", "Vận hành nền tảng, hiểu gói cước, hạn ngạch và đối soát", "Chức năng tách theo RBAC, phiên tuyệt đối 8 giờ"],
    ["Khách", "Chưa có tài khoản", "Chỉ đăng ký, đăng nhập, đặt lại mật khẩu"]], [1600, 3936, 3536], 22)
d.h2("Mức ưu tiên và phân bổ yêu cầu")
d.p("Mức ưu tiên suy ra từ phân tầng tính năng trong SRS (Mục 2.4 của docs/srs/srs.md). Phân hạng cho nhóm nền tảng là đề xuất, cần chủ sở hữu sản phẩm xác nhận.")
d.table("Mức ưu tiên yêu cầu", ["Mức", "Phạm vi"], [
    ["M1 – Bắt buộc", "Trọng tâm cốt lõi và nền tảng vận hành: tài khoản, mục tiêu, lập kế hoạch, thời gian rảnh, lịch, nhiệm vụ, phiên học, thích ứng, tạm dừng, lịch ngoại vi, báo cáo, an toàn AI, hạn ngạch, quản trị, hồ sơ"],
    ["M2 – Nên có", "Nạp tài liệu (RAG), What-if, Reset Ritual, ôn tập thông minh, phân tích lỗi sai, phản tư tuần"],
    ["Hoãn (Phase 5+)", "Tối ưu đa mục tiêu, huấn luyện viên chủ động, chiến lược học động, gợi ý học liệu, đánh giá thích ứng, tín hiệu kiệt sức; không thuộc nghiệm thu"]], [2200, 6872], 22)

# ---------------------------------------------------------------- 3
d.h1("YÊU CẦU CHỨC NĂNG VÀ USE CASE")
d.h2("Danh sách yêu cầu chức năng")
fr = [[c.strip() for c in l.strip("| \n").split(" | ")] for l in REQ.split("\n") if re.match(r"\| FR-(?!X)", l)]
assert len(fr) == 50
CTX = {"FR-ADAPT-003": "Ngắt mạch STALLED, chống trì hoãn, khởi động lại sau gián đoạn (Reset Ritual)", "FR-TASK-001": "Quản lý Task, chia nhỏ (micro-stepping), đánh dấu hoàn thành", "FR-PLAN-002": "Tách sinh Roadmap (AI) và xếp schedule_blocks (tất định), mô phỏng What-if", "FR-REPORT-001": "Báo cáo tiến độ định lượng, chỉ số North Star WRLS"}
d.p(f"SRS có {len(fr)} yêu cầu chức năng, tất cả đều được gán cho ít nhất một use case (Bảng 3.1).")
d.table("Yêu cầu chức năng", ["Mã", "Yêu cầu", "Phân hệ", "Use case"], [[r[0], CTX.get(r[0], r[1]), r[2], r[3]] for r in fr], [2050, 3622, 1400, 2000], 22)
d.h2("Sơ đồ use case")
d.p("Hình 3.1 cho thấy tác nhân và sáu phân hệ; các hình tiếp theo vẽ use case của từng phân hệ. Biểu tượng đồng hồ đánh dấu use case do hệ thống chạy định kỳ.")
for n, c in (("uc-00-overview", "Sơ đồ use case tổng quan"), ("uc-01-account", "Use case phân hệ Tài khoản và gói dịch vụ"), ("uc-02-planning", "Use case phân hệ Lập kế hoạch lộ trình"), ("uc-03-execution", "Use case phân hệ Thực thi học tập và lịch ngoại vi"), ("uc-04-evaluation", "Use case phân hệ Đánh giá học tập"), ("uc-05-adaptation", "Use case phân hệ Thích ứng"), ("uc-06-administration", "Use case phân hệ Quản trị")): d.fig(n, c, 19)
d.h2("Danh mục use case và mức độ hiện thực")
d.p("Danh mục gồm 51 use case: 21 cốt lõi (CL) và 30 hỗ trợ (HT). Cột SRS ghi use case cấp yêu cầu tương ứng. Cả 51 use case đều có trong mã nguồn." + (f" Ba use case ghi “Nhánh mới” (UC-PLAN-06, UC-EXEC-06, UC-ADAPT-04) đã có backend, giao diện và kiểm thử trên nhánh {NHANH}, chưa gộp vào main." if MOI else "") + " Tiêu chí chấp nhận của cả 51 use case nằm trong bảng đặc tả ở Chương 4.")
rows, nx = [], {}
for r in T("Bảng 3.2.")[1:]:
    if len(r) == 1 or not r[0].startswith("UC-"): rows.append([r[0].replace("–", "–")]); continue
    nx[r[0]] = r; rows.append([r[0], r[1], r[2], "—" if not r[3].strip() or r[3].startswith("—") else r[3], "Nhánh mới" if r[0] in MOI else "Đã có"])
assert len(nx) == 51
d.table("Danh mục 51 use case", ["Mã", "Tên use case", "Loại", "SRS", "Mã nguồn"], rows, [1650, 4122, 700, 1400, 1200], 22, center=(2,))

# ---------------------------------------------------------------- 4
d.h1("ĐẶC TẢ CHI TIẾT USE CASE")
d.p("Chương này đặc tả đủ 51 use case theo một mẫu thống nhất. Dòng “Tiêu chí chấp nhận” là điều kiện để nghiệm thu use case. Luồng xử lý được viết theo hành vi của mã nguồn hiện tại.")
PH = [("ACC", "Phân hệ 1 – Tài khoản và gói dịch vụ"), ("PLAN", "Phân hệ 2 – Lập kế hoạch lộ trình"), ("EXEC", "Phân hệ 3 – Thực thi học tập và lịch ngoại vi"), ("EVAL", "Phân hệ 4 – Đánh giá học tập"), ("ADAPT", "Phân hệ 5 – Thích ứng"), ("ADM", "Phân hệ 6 – Quản trị")]
for k, t in PH:
    d.h2(t)
    for u in [x for x in UC if x.split("-")[1] == k]:
        x = UC[u]; kv = x["kv"]; d.h3(f"{u} {x['ten']}")
        act = "; ".join(f"{a} ({l})" for a, l in ((kv.get("Actor chính"), "chính"), (kv.get("Actor thụ hưởng"), "thụ hưởng"), (kv.get("Actor phụ"), "phụ")) if a) or "Được use case khác gọi"
        R = [["Mục tiêu", kv.get("Mục tiêu", "")], ["Tác nhân", act]]
        if "extend" in kv.get("Mức", "") or "include" in kv.get("Mức", ""): R.append(["Quan hệ", re.sub(r"^(User-Goal|Subfunction) — ", "", kv["Mức"])])
        if x["nen"] or kv.get("Trigger"): R.append(["Kích hoạt", kv.get("Trigger", "")])
        for a in ("Đầu vào", "Đầu ra", "Tiền điều kiện", "Đảm bảo tối thiểu", "Đảm bảo thành công"):
            if kv.get(a): R.append([a, kv[a]])
        L = x["luong"]; R.append(["Luồng chính", L.get("Luồng chính", [])])
        if x["ext"]: R.append(["Điểm mở rộng", x["ext"]])
        for a, b in (("Luồng thay thế", "Luồng thay thế"), ("Luồng ngoại lệ", "Ngoại lệ")):
            if L.get(a): R.append([b, L[a]])
        if x["br"]: R.append(["Quy tắc", x["br"].split(" · ")])
        R.append(["Tiêu chí chấp nhận", re.sub(r"\b(Given|When|Then)\b", r"**\1**", AC[u])])
        R.append(["Truy vết", x["tv"]])
        if u in MOI: R.append(["Trạng thái", f"Đã hiện thực trên nhánh {NHANH}, chưa gộp vào main."])
        d.table(f"Đặc tả use case {u} {x['ten']}", ["Mục", "Nội dung"], R, [1900, 7172], 22, split=True)

# ---------------------------------------------------------------- 5
d.h1("SƠ ĐỒ HOẠT ĐỘNG")
d.p("Chương này vẽ luồng hoạt động của 21 use case cốt lõi và ba use case hỗ trợ có nhiều nhánh xử lý (Mục 5.7). Mỗi làn (swimlane) là một bên tham gia; hình thoi là điểm rẽ nhánh; nút có dấu chéo là kết thúc bất thường. Sơ đồ dài được tách thành nhiều phần; vòng tròn (A), (B) nối điểm dừng của phần trước với điểm bắt đầu của phần sau.")
from collections import OrderedDict
CORE = OrderedDict([("ACC-01", "Email được xác minh bằng OTP trước khi tạo tài khoản."), ("ACC-02", "Phiên được cấp theo vai trò; refresh token xoay vòng."), ("ACC-06", "Đổi giờ rảnh không tự thay đổi lịch chính thức."),
    ("PLAN-01", "Hệ thống chỉ hỏi những khoảng trống thông tin thật sự ảnh hưởng tới kế hoạch."), ("PLAN-03", "Kết quả AI được kiểm định tất định và tự sửa tối đa 2 vòng."), ("PLAN-04", "AI phân rã nhiệm vụ, bộ lập lịch tất định đặt vào ngày giờ."), ("PLAN-05", "Kiểm định lại ở backend rồi ghi lịch trong một giao dịch."), ("PLAN-07", "Con đường không dùng AI, vẫn đi qua kiểm định và Apply."), ("PLAN-09", "Ba tầng kiểm định; Tầng 3 lỗi không chặn kết quả."),
    ("EXEC-01", "Chọn nhiệm vụ tiêu điểm theo múi giờ người học."), ("EXEC-03", "Hoàn thành nhiệm vụ cuối cùng làm lộ trình COMPLETED."), ("EXEC-04", "Phiên học chuẩn, tín hiệu duy trì mỗi 60 giây, đúc kết bắt buộc."), ("EXEC-05", "Phiên tối thiểu 10 phút để giữ nhịp học."),
    ("EVAL-01", "Số liệu tính từ phiên học và nhiệm vụ, không dùng AI."), ("EVAL-02", "AI ra đề và chấm ngữ nghĩa, mã nguồn quyết định đạt hay không."), ("EVAL-04", "Số liệu tính trước, AI chỉ diễn đạt."),
    ("ADAPT-01", "Tịnh tiến lịch bằng Domino Shift."), ("ADAPT-02", "Ba chế độ tiếp tục: sớm, đúng hạn, muộn."), ("ADAPT-03", "AI chọn chiến lược, bộ xếp lịch đặt lại khối giờ."), ("ADAPT-05", "Chỉ gắn cờ và gửi cảnh báo."), ("ADM-04", "Số liệu vận hành và AI ở mức tổng hợp.")])
assert len(CORE) == 21
for k, t in PH:
    cs = [c for c in CORE if c.split("-")[0] == k]
    d.h2(t)
    for c in cs: d.figp(f"act-UC-{c}", f"Sơ đồ hoạt động UC-{c} {UC['UC-' + c]['ten']}", None, [f"**UC-{c}.** {CORE[c]}"], ngang=False, tru=5.5 if c == "ACC-01" else 1.0 if c == cs[0] else 0)

d.h2("Ba use case hỗ trợ nhiều nhánh")
for c, t in (("PLAN-06", "Chỉ chạy bộ xếp lịch, không gọi LLM; giả định không được lưu."), ("EXEC-06", "AI chỉ gợi ý; các bước được lưu sau khi người học xác nhận."), ("ADAPT-04", "AI chọn cách bắt đầu lại, luật và bộ xếp lịch quyết định phần còn lại.")):
    d.figp(f"act-UC-{c}", f"Sơ đồ hoạt động UC-{c} {UC['UC-' + c]['ten']}", None, [f"**UC-{c}.** {t}"], ngang=False, tru=1.0 if c == "PLAN-06" else 0)

# ---------------------------------------------------------------- 6
d.h1("QUY TẮC NGHIỆP VỤ VÀ VÒNG ĐỜI TRẠNG THÁI")
d.h2("Quy tắc nghiệp vụ")
use = dict(re.findall(r"^\| (BUSR-\d+|OS-\d+) \| .*? \| ([^|]*?) \|$", REQ, re.M)); ose = dict(re.findall(r"^\| (OS-\d+) \| (.*?) \| [^|]*? \|$", REQ, re.M))
d.p("Bảng 6.1 là 12 quy tắc nghiệp vụ cốt lõi. Các quy tắc này được kiểm tra bằng mã tất định ở backend, không giao cho LLM.")
clr = lambda s: re.sub(r"\bstate ", "vòng đời ", s)
d.table("Quy tắc nghiệp vụ cốt lõi", ["Mã", "Tên quy tắc", "Nội dung", "Áp dụng ở"], [r + [clr(use.get(r[0], ""))] for r in T("Bảng 3.3.")[1:]], [1250, 1900, 4022, 1900], 22)
d.p("Các thông số vận hành ở Bảng 6.2 quy định ngưỡng cụ thể.")
ose["OS-05"] = "Token WebCal sinh ngẫu nhiên 32 byte, chỉ lưu SHA-256"
d.table("Thông số vận hành", ["Mã", "Nội dung", "Áp dụng ở"], [[k, v, clr(use.get(k, ""))] for k, v in ose.items()], [1000, 5472, 2600], 22)
d.p("Bảng 6.3 gom các ngưỡng số được dùng trong quy tắc kiểm tra. Đây là giá trị trong mã nguồn.")
d.table("Các ngưỡng nghiệp vụ", ["Đối tượng", "Ngưỡng", "Use case"], [
    ["Mật khẩu", "Tối thiểu 8 ký tự, có chữ hoa, chữ thường, số và ký tự đặc biệt", "UC-ACC-01, 03, 04"], ["Mã OTP", "6 chữ số, hiệu lực 300 giây, gửi lại sau 60 giây", "UC-ACC-01, 03, 09"], ["Phiên đăng nhập", "Access token 15 phút; refresh token 7 ngày với người học, 8 giờ với quản trị viên", "UC-ACC-02"],
    ["Thời gian rảnh", "Mode A: 0,5–14 giờ/ngày; Mode B: mỗi khung từ 30 phút, tổng từ 1 giờ/tuần, không chồng nhau", "UC-ACC-06"], ["Gói dịch vụ", "FREE: 3 lộ trình ACTIVE, 30 lượt AI/tháng; PREMIUM: 15 lộ trình, 300 lượt/tháng", "UC-ACC-10, 12"], ["Giá Premium mặc định", "99.000 đồng/30 ngày; 990.000 đồng/365 ngày", "UC-ACC-10, UC-ADM-06"],
    ["Thời lượng nhiệm vụ", "AI sinh 30–120 phút; tạo thủ công 15–240 phút", "UC-PLAN-04, 07, 10"], ["Tệp tài liệu", "Tối đa 20 MB; PDF, DOCX, TXT, Markdown", "UC-PLAN-02"], ["Soft Overflow", "Tối đa 30 phút, chỉ nhiệm vụ cuối ngày ở Mode B, phải xác nhận", "UC-PLAN-05, 09"],
    ["Dời lịch", "3 lượt quá hạn/tuần mỗi lộ trình; nhiệm vụ dời 3 lần thành STALLED", "UC-EXEC-02, UC-ADAPT-03"], ["Phiên học", "Tín hiệu mỗi 60 giây; tự đóng sau 5 phút mất tín hiệu; MVS từ 10 phút; ngưỡng dừng sớm 50% thời lượng", "UC-EXEC-04, 05, 07"], ["Đúc kết", "30–5.000 ký tự, từ 6 từ khác nhau, trùng đề bài dưới 85%", "UC-EXEC-04, 05"],
    ["Bài kiểm tra cột mốc", "3 câu, trọng số 40/30/30; đạt khi tổng ≥ 70 và mỗi vai trò ≥ 40%; làm lại sau 24 giờ", "UC-EVAL-02"], ["Ôn tập", "Nhiệm vụ REVISION dài 20 phút", "UC-EVAL-03"], ["Mô phỏng What-if", "30–480 phút/ngày; không tốn lượt AI", "UC-PLAN-06"], ["Chia nhỏ nhiệm vụ", "Từ 60 phút, hoặc STALLED và từ 30 phút; 2–3 bước, mỗi bước 15–30 phút; tốn 1 lượt AI", "UC-EXEC-06"], ["Lộ trình gián đoạn", "DORMANT từ 7 ngày không học; tuần học nhẹ tối đa 30 phút/ngày; tải giảm trong 14 ngày; bớt phạm vi giữ ít nhất 40% khối lượng; tốn 1 lượt AI", "UC-ADAPT-04"], ["Hồ sơ thói quen", "Cần từ 3 phiên hoàn thành để hết Cold Start", "UC-ADAPT-06"]], [1900, 5272, 1900], 22)
d.h2("Vòng đời trạng thái")
d.p("Mười đối tượng có vòng đời trạng thái. Mỗi bước chuyển ngoài các bước đã vẽ đều bị từ chối.")
ST = [("st-01-roadmap", "lộ trình (Roadmap)", "Lộ trình mới ở INITIALIZED và chỉ thành ACTIVE sau lần Apply đầu tiên. Hoàn thành mọi nhiệm vụ không bị hủy thì chuyển COMPLETED. ARCHIVED là chỉ đọc. DORMANT là điều kiện dẫn xuất của lộ trình ACTIVE, không lưu thành trạng thái."),
    ("st-02-task", "nhiệm vụ (Task)", "CSDL lưu bốn trạng thái TODO, IN_PROGRESS, COMPLETED, CANCELLED. OVERDUE, BLOCKED và STALLED là điều kiện dẫn xuất khi đọc, không lưu thành trạng thái."),
    ("st-03-study-session", "phiên học (StudySession)", "Kết thúc phiên, kể cả dừng sớm, bắt buộc có đúc kết hợp lệ. Phiên dừng sớm được phân định theo OS-01: có nhiệm vụ xong hoặc đủ ngưỡng thời lượng thì PARTIAL_COMPLETED, ngược lại CANCELLED. Thoát phiên hoặc mất kết nối quá 5 phút thì CANCELLED; bổ sung đúc kết cho phiên đạt OS-01 thì thành PARTIAL_COMPLETED."),
    ("st-04-schedule-proposal", "đề xuất lịch (ScheduleProposal)", "Chỉ bản DRAFT mới Apply được. Bản nháp thông thường mới sẽ thay bản cũ; bản nháp ôn tập không chiếm chỗ bản nháp thông thường."),
    ("st-05-milestone", "cột mốc (Milestone)", "Trạng thái tiến độ và trạng thái kiểm chứng tách riêng. IN_PROGRESS và COMPLETED được tính từ trạng thái các nhiệm vụ khi đọc, CSDL chỉ lưu PENDING và APPROVED."),
    ("st-06-milestone-proof", "bài kiểm tra cột mốc (MilestoneProof)", "Bản ghi chỉ được tạo khi AI đã sinh đủ câu hỏi, nên AI lỗi không để lại bài dở."),
    ("st-07-payment-transaction", "giao dịch thanh toán (PaymentTransaction)", "Giao dịch chuyển PAID qua webhook đã kiểm chữ ký hoặc qua đối soát của quản trị viên."),
    ("st-08-ai-quota-reservation", "giữ chỗ hạn ngạch AI (AIQuotaReservation)", "Giữ chỗ trước khi gọi LLM; chỉ COMMITTED mới tính vào lượt đã dùng."),
    ("st-09-knowledge-source", "nguồn tài liệu (KnowledgeSource)", "Nội dung nghi độc hại bị cách ly (QUARANTINED), không được đưa vào truy xuất."),
    ("st-10-learner-memory-item", "mục ghi nhớ (LearnerMemoryItem)", "Mục do hệ thống suy luận chờ người học xác nhận; mục bị từ chối không được dùng làm ngữ cảnh AI.")]
for i, (n, t, s) in enumerate(ST):
    ds = [f"**{t[0].upper() + t[1:]}.** {s}"]
    if i < 3: d.figp(n, f"Vòng đời trạng thái của {t}", None, ds)
    else: d.port(); d.p(*ds, giu=True); d.fig(n, f"Vòng đời trạng thái của {t}", 14)

# ---------------------------------------------------------------- 7
d.h1("YÊU CẦU PHI CHỨC NĂNG, GIAO DIỆN NGOÀI VÀ TRUY VẾT")
d.h2("Yêu cầu phi chức năng định lượng")
d.p("Bảng 7.1 có 12 yêu cầu phi chức năng, mỗi yêu cầu có ngưỡng đo được và cách kiểm chứng. Kết quả đo thực tế nằm ở Chương 6, 7 và 8 của báo cáo FocusFlow.")
d.table("Yêu cầu phi chức năng định lượng", T("Bảng 3.9.")[0], T("Bảng 3.9.")[1:], [2050, 1800, 3272, 1950], 22)
d.p("Bảng 7.2 bổ sung các thuộc tính độ tin cậy, khả bảo trì và khả chuyển.")
d.table("Yêu cầu về độ tin cậy, bảo trì và khả chuyển", ["Mã", "Yêu cầu", "Ngưỡng", "Cách kiểm chứng"], [
    ["NFR-REL-001", "Xử lý lũy đẳng", "Sự kiện hoặc webhook gửi lặp chỉ tạo một lần thay đổi trạng thái", "Integration test gửi lặp"],
    ["NFR-REL-002", "Không treo hạn ngạch AI", "100% giữ chỗ kết thúc ở COMMITTED, RELEASED hoặc EXPIRED", "Integration test nhánh lỗi và hết hạn"],
    ["NFR-MNT-001", "Cổng chất lượng mã", "ruff 0 lỗi, mypy --strict 0 lỗi, lint-imports 0 hợp đồng bị phá", "Kiểm tra nhật ký CI"],
    ["NFR-MNT-002", "Tiến hóa lược đồ", "Mọi thay đổi qua migration Alembic có upgrade và downgrade", "Chạy upgrade/downgrade, đối chiếu lược đồ"],
    ["NFR-PORT-001", "Triển khai bằng container", "Khởi chạy bằng một lệnh Docker Compose, cấu hình qua biến môi trường", "Trình diễn trên môi trường sạch"],
    ["NFR-PORT-002", "Đổi nhà cung cấp AI", "Đổi bằng cấu hình, không sửa mã nghiệp vụ", "Trình diễn và kiểm thử adapter"]], [2050, 1800, 3272, 1950], 22)
d.h2("Yêu cầu giao diện bên ngoài")
d.table("Giao diện với hệ thống bên ngoài", ["Giao diện", "Giao thức và dữ liệu", "Yêu cầu"], [
    ["Giao diện người dùng", "Web, tiếng Việt, 375–1024 px trở lên, hỗ trợ dark mode", "Mọi màn hình có trạng thái tải, trống, lỗi; Lighthouse Accessibility ≥ 90"],
    ["API backend", "REST JSON dưới /api/v1, mô tả bằng OpenAPI; SSE cho tác vụ AI dài", "Xác thực bằng cookie HttpOnly; lỗi trả mã máy đọc được và thông báo tiếng Việt"],
    ["Nhà cung cấp LLM", "HTTPS qua LiteLLM, đầu ra JSON theo schema", "Tối đa 60 giây mỗi lượt; lỗi không trừ hạn ngạch; đổi nhà cung cấp không sửa mã"],
    ["PayOS", "Tạo đơn VietQR; webhook HMAC-SHA256", "Từ chối chữ ký sai; xử lý lũy đẳng"], ["Google Calendar", "OAuth 2.0, freeBusy, đồng bộ sự kiện, thông báo đẩy", "Token mã hóa Fernet; thay đổi từ lịch ngoài không tự sửa lịch học"],
    ["Ứng dụng lịch", "WebCal và tệp .ics theo RFC 5545", "Chỉ xuất lịch chính thức; token chỉ lưu SHA-256"], ["Dịch vụ email", "SMTP, gửi qua hàng đợi nền", "Lỗi email không làm hỏng giao dịch nghiệp vụ"]], [1800, 3636, 3636], 22)
d.h2("Ma trận truy vết")
d.p("Bảng 7.4 nối từng use case với yêu cầu, lớp xử lý chính, bảng dữ liệu và tệp kiểm thử tìm được theo tên trong backend/tests. Dấu “—” nghĩa là chưa tìm thấy tệp theo tên, không khẳng định là chưa có kiểm thử.")
REN = [("Availability, Hybrid", "AvailabilityProfile, Hybrid"), ("UserConsent", "UserConsentRecord"), ("AIReview", "WeeklyReview"), (", PaymentPolicy", ""), (", SessionPolicy", ""), ("SplitTaskWithAIUseCase (đề xuất)", "SuggestMicroStepsUseCase, SplitTaskUseCase"), ("InitiateResetRitualUseCase (đề xuất)", "InitiateResetRitualUseCase, ExecuteResetRitualUseCase"), ("(Initiate/Execute ScheduleProposalGeneration, WHAT_IF)", "SimulateWhatIfUseCase"), ("**", ""), ("users, audit_logs", "users")]
mt = []
for l in MAT.split("\n"):
    if re.match(r"\| UC-", l):
        c = [x.strip() for x in l.strip("| ").split(" | ")]
        for a, b in REN: c = [x.replace(a, b) for x in c]
        if c[0] == "UC-PLAN-07": c[3], c[4] = "Milestone, ScheduleProposal", "milestones, schedule_proposals"
        if c[0] == "UC-EXEC-06": c[4] = "tasks, task_dependencies, schedule_blocks, schedule_change_logs"
        if c[0] in ("UC-PLAN-06", "UC-ADAPT-04"): c[5] = "test_schedule_scenarios, test_scenarios_and_micro_steps_postgres_e2e"
        if c[0] == "UC-EXEC-06": c[5] = "test_micro_steps, test_scenarios_and_micro_steps_postgres_e2e"
        if c[0] == "UC-ACC-13": c[4] = "nhiều bảng (chỉ đọc)"
        c = [re.sub(r"[/,](?=\S)", lambda m: m[0] + "\u200b", x) for x in c]; mt.append([c[0], c[1], c[2], c[4], re.sub("_", "_\u200b", c[5])])
assert len(mt) == 51
d.land(); d.table("Ma trận truy vết yêu cầu – thiết kế – kiểm thử", ["Use case", "Yêu cầu", "Lớp xử lý chính", "Bảng dữ liệu", "Kiểm thử"], mt, [1500, 2700, 4000, 2803, 3000], 20); d.port()
d.h2("Khác biệt đã biết giữa đặc tả và mã nguồn")
d.p("Khi đối chiếu, nhóm ghi nhận các khác biệt sau. Tài liệu này mô tả theo mã nguồn; SRS gốc và ADR chưa được sửa.")
d.table("Khác biệt giữa SRS, thiết kế và mã nguồn", ["STT", "Nội dung", "Mã nguồn hiện tại", "Đề nghị"], [[str(i + 1)] + r for i, r in enumerate([
    ["Sơ đồ UML của UC-PLAN-06 gọi LLM", "Chỉ chạy bộ xếp lịch, không tốn lượt AI", "Sửa bộ UML"], ["UC-EXEC-06: hoàn lượt AI khi người học hủy", "Lượt AI được tính khi gợi ý thành công, dù người học không lưu", "Sửa bộ UML"], ["UC-ADAPT-04: học 15–30 phút/ngày ở tuần đầu", "Tối đa 30 phút/ngày, vì khối lịch ngắn nhất là 30 phút; phải DORMANT mới khởi động lại được", "Ghi rõ vào SRS"],
    ["Lưu lộ trình thủ công thì ACTIVE ngay", "Tạo bản nháp DRAFT, người học phải Apply", "Sửa SRS theo mã nguồn vì nhất quán với BUSR-02"], ["Đổi giờ rảnh thì tự tạo bản nháp tối ưu lại", "Người học bấm tối ưu lại; không tốn lượt AI", "Sửa SRS"], ["Người học bật/tắt email nhắc quá hạn", "Chưa có tùy chọn này", "Bổ sung chức năng hoặc sửa SRS"],
    ["Đặt lại mật khẩu bằng liên kết", "Dùng OTP hạn 5 phút", "Sửa SRS"], ["Tầng 3 kiểm định tối đa 5 giây", "10 giây", "Sửa SRS"], ["Domino Shift đi qua UC-PLAN-09", "Dùng bộ kiểm tra riêng trong DominoShiftOrchestrator", "Ghi vào SRS và ADR-009"], ["Xuất dữ liệu cá nhân có ghi audit", "Chưa ghi audit_logs", "Bổ sung vào mã nguồn"]])], [800, 2950, 2972, 2350], 22, center=(0,))
d.h2("Kiểm chứng yêu cầu")
d.p("Mỗi yêu cầu được coi là đạt khi phương pháp kiểm chứng đã được thực hiện và tiêu chí chấp nhận thỏa mãn. Kết quả đo nằm trong báo cáo, không ghi trong tài liệu này.")
d.table("Phương pháp kiểm chứng", ["Phương pháp", "Cách thực hiện", "Áp dụng chính"], [
    ["Test", "Unit, integration, E2E, AI eval, kiểm thử tải", "FR, hiệu năng, bảo mật, độ tin cậy, AI"], ["Analysis", "Tính chỉ số từ dữ liệu đo và khảo sát", "Tiêu chí đánh giá EVAL, độ sẵn sàng"],
    ["Inspection", "Rà soát mã, cấu hình, nhật ký CI", "Secret, mật khẩu, bảo trì, ràng buộc thiết kế"], ["Demonstration", "Vận hành hệ thống để quan sát", "Giao diện, khả chuyển"]], [1800, 3872, 3400], 22)
d.h2("Đối chiếu với ISO/IEC/IEEE 29148:2018")
d.p("Tài liệu được biên soạn theo khung nội dung SRS của chuẩn. Bảng dưới là tự đối chiếu của nhóm, không phải chứng nhận tuân thủ.")
d.table("Đối chiếu hạng mục nội dung", ["Hạng mục", "Vị trí trong tài liệu"], [
    ["Mục đích, phạm vi, tham chiếu", "Chương 1"], ["Bối cảnh sản phẩm, chức năng, đặc điểm người dùng", "Chương 2, 3"], ["Giới hạn, giả định, phụ thuộc, mức ưu tiên", "Chương 1, 2"],
    ["Yêu cầu chức năng, quy tắc, trạng thái", "Chương 3–6"], ["Hiệu năng, khả dụng, bảo mật, độ tin cậy, bảo trì, khả chuyển", "Chương 7"], ["Ràng buộc thiết kế, tuân thủ chuẩn", "Chương 2"],
    ["Yêu cầu dữ liệu", "SDD-FocusFlow"], ["Giao diện ngoại vi, truy vết, kiểm chứng", "Chương 7"]], [5272, 3800], 22)
if __name__ == "__main__": d.build("SRS-FocusFlow")

"""Vẽ Hình 3.6–3.9 (máy trạng thái), dùng chung bộ vẽ và cỡ in với hinh-4-x-thiet-ke.py.

Chạy: uv run --no-project --with pillow python hinh-3-x-trang-thai.py [thư mục xuất]
"""
import importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

spec = importlib.util.spec_from_file_location("ve", Path(__file__).with_name("hinh-4-x-thiet-ke.py"))
ve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ve)
BLUE, GREEN, ORANGE, GREY, LINE = ve.BLUE, ve.GREEN, ve.ORANGE, ve.GREY, ve.LINE
RED, NOTE = ("#FCEBEA", "#B3403A"), ("#FFFBEB", "#B8651B")


class Fig(ve.Fig):
    def start(self, x, y):
        self.a.append(f'<circle cx="{x}" cy="{y}" r="8" fill="{LINE}"/>')

    def end(self, x, y):
        self.a.append(f'<circle cx="{x}" cy="{y}" r="9.5" fill="#fff" stroke="{LINE}" stroke-width="1.5"/>'
                      f'<circle cx="{x}" cy="{y}" r="5.5" fill="{LINE}"/>')

    def left(self, x, y, s):
        self.label(x, y, s, anchor="start", bg=False)

    def right(self, x, y, s):
        self.label(x, y, s, anchor="end", bg=False)

    def note(self, x, y, w, title, rows, col=0):
        """Ghi chú: tiêu đề và các dòng; col > 0 thì tách (tên, nội dung) thành hai cột."""
        self.rect(x, y, w, 30 + 18 * len(rows), NOTE, 4, 1.2)
        self.text(x + 12, y + 19, title, 12.5, True, "start", NOTE[1], maxw=w - 20)
        for i, r in enumerate(rows):
            yy = y + 38 + 18 * i
            if col:
                self.text(x + 12, yy, r[0], 12, True, "start")
                r = r[1]
            self.text(x + 12 + col, yy, r, 12, anchor="start", maxw=w - col - 20)


def roadmap():
    f = Fig("hinh-3-6-trang-thai-roadmap", 392)
    f.start(62, 10); f.line([(62, 18), (62, 61)]); f.left(70, 32, "Tạo mục tiêu")
    f.box(2, 62, 120, 54, "INITIALIZED", ["Đang thiết lập"], BLUE)
    f.line([(122, 89), (214, 89)]); f.label(167, 54, "Apply hoặc\nlưu lịch\nthủ công", bg=False)
    f.box(215, 62, 176, 54, "ACTIVE", ["Đang học"], GREEN)
    f.line([(391, 80), (462, 80)]); f.label(426, 58, "Xong 100%\nnhiệm vụ", bg=False)
    f.box(463, 62, 120, 54, "COMPLETED", ["Đã hoàn thành"], GREY)
    f.line([(523, 62), (523, 21)]); f.end(523, 11)
    f.line([(240, 116), (240, 205)]); f.right(233, 154, "Tạm dừng hoặc\nhạ gói vượt trần")
    f.line([(290, 206), (290, 117)]); f.left(297, 154, "Tiếp tục hoặc\nhết hạn dừng")
    f.box(215, 206, 120, 54, "PAUSED", ["Tạm dừng"], ORANGE)
    for x, y in ((62, 116), (275, 260), (381, 116)):
        f.line([(x, y), (x, 331)]); f.left(x + 7, 300, "Lưu trữ")
    f.box(2, 332, 440, 54, "ARCHIVED", ["Đã lưu trữ, chỉ xem lại"], GREY)
    f.line([(442, 359), (512, 359)]); f.end(523, 359)
    f.line([(391, 103), (440, 103), (440, 176)], dash=True, end=None)
    f.note(408, 176, 175, "Cờ DORMANT", ["Đang ACTIVE nhưng", "đã 7 ngày không có", "phiên học hợp lệ"])
    return f


def task():
    f = Fig("hinh-3-7-trang-thai-task", 606)
    f.start(108, 10); f.line([(108, 18), (108, 49)]); f.left(116, 34, "Apply đề xuất hoặc tạo thủ công")
    f.group(2, 50, 214, 224, "TODO: chưa học", BLUE)
    f.box(18, 80, 182, 72, "Đã xếp lịch", ["Có ngày học"], ve.WHITE)
    f.box(18, 206, 182, 54, "Backlog", ["Chưa có ngày học"], ve.WHITE)
    f.line([(70, 152), (70, 205)]); f.right(64, 176, "Gỡ\nlịch")
    f.line([(110, 206), (110, 153)]); f.left(117, 183, "Xếp lịch lại")
    f.box(423, 80, 160, 180, "IN_PROGRESS", ["Đang học", "trong một phiên"], ORANGE)
    f.line([(200, 98), (422, 98)]); f.label(320, 91, "Bắt đầu phiên học", bg=False)
    f.line([(423, 136), (201, 136)]); f.label(320, 129, "Hết phiên, chưa xong", bg=False)
    f.line([(423, 233), (201, 233)]); f.label(320, 211, "Dừng sớm, thoát hoặc\nmất kết nối, chưa xong", bg=False)
    f.box(190, 340, 200, 54, "COMPLETED", ["Đã xong, có thể mở lại"], GREEN)
    f.line([(100, 274), (100, 367), (189, 367)]); f.left(107, 312, "Hoàn thành")
    f.line([(205, 340), (205, 275)]); f.left(212, 312, "Bỏ đánh dấu")
    f.line([(450, 260), (450, 367), (391, 367)]); f.right(443, 312, "Hoàn thành")
    f.line([(30, 274), (30, 449)]); f.left(37, 412, "Hủy hoặc có kế\nhoạch thay thế")
    f.line([(510, 260), (510, 449)]); f.right(503, 412, "Hủy hoặc có kế\nhoạch thay thế")
    f.box(2, 450, 530, 48, "CANCELLED", ["Đã hủy, không mở lại"], RED)
    f.line([(532, 474), (561, 474)]); f.end(572, 474)
    f.note(2, 516, 581, "Cờ tính khi truy vấn, không lưu thành trạng thái", [
        ("OVERDUE", "Đã qua ngày học mà nhiệm vụ chưa xong"),
        ("STALLED", "Đã dời lịch vì quá hạn từ 3 lần trở lên"),
        ("BLOCKED", "Nhiệm vụ tiên quyết chưa hoàn thành nên chưa thể bắt đầu")], 78)
    return f


def session():
    f = Fig("hinh-3-8-trang-thai-phien-hoc", 462)
    f.start(286, 10); f.line([(286, 18), (286, 49)]); f.left(294, 34, "Bắt đầu phiên thường hoặc MVS")
    f.box(196, 50, 180, 54, "IN_PROGRESS", ["Đang học"], ORANGE)
    f.line([(196, 77), (72, 77), (72, 249)]); f.left(79, 150, "Kết thúc phiên,\nđã nhập Takeaway\n(từ 30 ký tự)")
    f.line([(286, 104), (286, 153)]); f.left(294, 132, "Dừng sớm, đã nhập Takeaway")
    f.line([(376, 77), (553, 77), (553, 249)]); f.label(466, 54, "Thoát hoặc mất\nkết nối quá 5 phút", bg=False)
    f.a.append(f'<path d="M286,154 L304,172 L286,190 L268,172 z" fill="{NOTE[0]}" stroke="{NOTE[1]}" stroke-width="1.5"/>')
    f.line([(286, 190), (286, 249)]); f.left(294, 224, "Đạt ngưỡng")
    f.line([(304, 172), (493, 172), (493, 249)]); f.label(400, 165, "Không đạt ngưỡng", bg=False)
    f.box(2, 250, 140, 54, "COMPLETED", ["Hoàn thành"], GREEN)
    f.box(196, 250, 180, 54, "PARTIAL_COMPLETED", ["Hoàn thành một phần"], BLUE)
    f.box(463, 250, 120, 54, "CANCELLED", ["Không tính kết quả"], RED)
    f.line([(463, 265), (377, 265)], dash=True); f.label(420, 282, "Bù Takeaway,\nđủ ngưỡng", bg=False)
    f.line([(72, 304), (72, 344), (275, 344)]); f.line([(523, 304), (523, 344), (297, 344)])
    f.line([(286, 304), (286, 333)]); f.end(286, 344)
    f.note(2, 372, 581, "Đạt ngưỡng khi có ít nhất một trong ba điều kiện", [
        "•  Có ít nhất 1 nhiệm vụ đã hoàn thành trong phiên",
        "•  Phiên thường: học từ 50% thời lượng dự kiến",
        "•  Phiên MVS: học từ 10 phút"])
    return f


def proposal():
    f = Fig("hinh-3-9-trang-thai-proposal", 336)
    f.start(86, 10); f.line([(86, 18), (86, 59)]); f.left(94, 40, "Đề xuất lịch vượt qua kiểm định")
    f.box(2, 60, 168, 160, "DRAFT", ["Bản nháp,", "chưa đổi lịch"], ORANGE)
    f.line([(170, 88), (389, 88)]); f.label(279, 81, "Người học bấm Apply", bg=False)
    f.label(279, 105, "và kiểm định lại đạt", bg=False)
    f.line([(170, 192), (389, 192)]); f.label(279, 185, "Có bản nháp mới thay thế", bg=False)
    f.label(279, 209, "hoặc dữ liệu lập lịch thay đổi", bg=False)
    f.box(390, 60, 150, 56, "APPLIED", ["Thành lịch chính thức"], GREEN)
    f.box(390, 164, 150, 56, "DISCARDED", ["Bị loại, lịch giữ nguyên"], GREY)
    for y in (88, 192):
        f.line([(540, y), (563, y)]); f.end(574, y)
    f.line([(56, 220), (56, 250), (116, 250), (116, 221)]); f.left(126, 246, "Người học chỉnh sửa bản nháp")
    f.note(2, 270, 581, "Quy tắc", ["Mỗi lộ trình có tối đa một bản nháp, không tính bản nháp chèn phiên ôn tập"])
    f.h = 322
    return f


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(Fig.render, [roadmap(), task(), session(), proposal()]))

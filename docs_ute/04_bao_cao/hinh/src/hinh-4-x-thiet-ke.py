"""Vẽ 10 hình Chương 4 đúng cỡ in (585 px = 15,5 cm) nên chữ trong hình không bị thu nhỏ.

Chạy: python3 hinh-4-x-thiet-ke.py [thư mục xuất]   (cần Pillow và Chrome/Chromium, biến CHROME)
"""
import glob
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

from PIL import ImageFont

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
CHROME = os.environ.get("CHROME") or next(iter(sorted(glob.glob(os.path.expanduser(
    "~/Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")), reverse=True)), "") \
    or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FD = "/System/Library/Fonts/Supplemental/"
W = 585
INK, LINE, MUTED = "#0F172A", "#334155", "#475569"
BLUE, GREEN, ORANGE, PURPLE, GREY, WHITE = (
    ("#E3EDFB", "#2B5CA8"), ("#E4F5E9", "#2E7D4F"), ("#FDEFDD", "#B8651B"),
    ("#F0E8FB", "#7446A8"), ("#EEF2F6", "#64748B"), ("#FFFFFF", "#64748B"))


def tw(s, size, bold=False):
    return ImageFont.truetype(FD + ("Arial Bold.ttf" if bold else "Arial.ttf"), 100).getlength(s) * size / 100


class Fig:
    def __init__(self, name, h, w=W):
        self.name, self.h, self.w = name, h, w
        self.a, self.top = [], []          # top: nhãn luôn nằm trên đường nối

    def text(self, x, y, s, size=12, bold=False, anchor="middle", color=INK, maxw=None, italic=False, bg=False):
        w = tw(s, size, bold)
        if maxw and w > maxw + .5:
            print(f"  !! {self.name}: '{s}' rộng {w:.0f} > {maxw:.0f}")
        x0 = x - (w / 2 if anchor == "middle" else w if anchor == "end" else 0)
        if x0 < -1 or x0 + w > self.w + 1:
            print(f"  !! {self.name}: '{s}' tràn khung hình")
        t = (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}"'
             f'{" font-weight=\'700\'" if bold else ""}{" font-style=\'italic\'" if italic else ""}>{escape(s)}</text>')
        if bg:
            t = f'<rect x="{x0-3}" y="{y-size+1}" width="{w+6}" height="{size+1}" fill="{bg if isinstance(bg, str) else "#fff"}"/>' + t
        (self.top if bg else self.a).append(t)

    def rect(self, x, y, w, h, c=WHITE, r=6, sw=1.3, dash=None):
        self.a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c[0]}" stroke="{c[1]}" '
                      f'stroke-width="{sw}"{f" stroke-dasharray=\'{dash}\'" if dash else ""}/>')

    def box(self, x, y, w, h, title, lines=(), c=WHITE, ts=13, ls=12, lh=16):
        """Hộp có tiêu đề đậm và vài dòng mô tả, căn giữa cả hai chiều."""
        titles = title.split("\n")
        self.rect(x, y, w, h, c)
        total = lh * (len(titles) + len(lines))
        if total > h - 4:
            print(f"  !! {self.name}: hộp '{title}' thiếu chiều cao")
        yy = y + (h - total) / 2 + lh * .76
        for t in titles:
            self.text(x + w / 2, yy, t, ts, True, maxw=w - 8); yy += lh
        for t in lines:
            self.text(x + w / 2, yy, t, ls, maxw=w - 8, color="#1E293B"); yy += lh

    def group(self, x, y, w, h, title, c, size=13, tx=10):
        self.rect(x, y, w, h, c, 8, 1.5)
        self.text(x + tx, y + 18, title, size, True, "start", c[1], maxw=w - tx - 6)

    def line(self, pts, dash=False, start=None, end="arr", color=LINE, sw=1.5):
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        self.a.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"'
                      f'{" stroke-dasharray=\'6 4\'" if dash else ""}'
                      f'{f" marker-start=\'url(#{start})\'" if start else ""}{f" marker-end=\'url(#{end})\'" if end else ""}/>')

    def label(self, x, y, s, size=12, anchor="middle", color=INK, bg=True, lh=14.5):
        for i, t in enumerate(s.split("\n")):
            self.text(x, y + i * lh, t, size, anchor=anchor, color=color, bg=bg)

    def svg(self):
        def mk(i, body, w=10, h=10, rx=9, ry=5):
            return (f'<marker id="{i}" viewBox="0 0 {w} {h}" refX="{rx}" refY="{ry}" markerWidth="{w}" markerHeight="{h}" '
                    f'markerUnits="userSpaceOnUse" orient="auto-start-reverse">{body}</marker>')
        defs = (mk("arr", f'<path d="M0,1 L10,5 L0,9 z" fill="{LINE}"/>')
                + mk("open", f'<path d="M1,1 L9,5 L1,9" fill="none" stroke="{LINE}" stroke-width="1.5"/>')
                + mk("dia", f'<path d="M0,5 L8,0.5 L16,5 L8,9.5 z" fill="{LINE}"/>', 16, 10, 16)
                + mk("diaw", f'<path d="M1,5 L8,1 L15,5 L8,9 z" fill="#fff" stroke="{LINE}" stroke-width="1.3"/>', 16, 10, 15)
                + mk("one", f'<path d="M8,1 V11" stroke="{LINE}" stroke-width="1.5"/>', 14, 12, 14, 6)
                + mk("many", f'<path d="M4,6 L14,1 M4,6 L14,11" stroke="{LINE}" stroke-width="1.5" fill="none"/>', 14, 12, 14, 6))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="Arial"><defs>{defs}</defs>'
                f'<rect width="100%" height="100%" fill="#fff"/>{"".join(self.a)}{"".join(self.top)}</svg>')

    def render(self):
        with tempfile.TemporaryDirectory() as t:
            page = Path(t, "f.html")
            page.write_text(f'<!doctype html><meta charset="utf-8"><style>body{{margin:0}}svg{{display:block}}</style>{self.svg()}', "utf-8")
            subprocess.run([CHROME, "--headless", "--hide-scrollbars", "--force-device-scale-factor=4",
                            f"--user-data-dir={t}/p", f"--window-size={self.w},{self.h}",
                            f"--screenshot={OUT / (self.name + '.png')}", page.as_uri()],
                           check=True, capture_output=True, timeout=50)


def f1():
    f = Fig("hinh-4-1-ngu-canh", 400)
    f.box(212, 6, 136, 388, "FocusFlow", ["Ứng dụng web", "lập kế hoạch và", "thực thi lộ trình", "tự học"], BLUE, 16, 12.5, 19)
    for y, t, ls, lab, inward in ((34, "Người học", [], "Lập kế hoạch,\nhọc, đánh giá", True),
                                  (170, "Quản trị viên", [], "Quản trị,\ncấu hình AI", True),
                                  (306, "Ứng dụng lịch", ["Google, Apple,", "Outlook"], "Đọc lịch\nWebCal", True)):
        f.box(2, y, 112, 60, t, ls, GREEN if not ls else GREY)
        f.line([(114, y + 30), (211, y + 30)]); f.label(162, y + 8, lab, bg=False)
    rows = [("Dịch vụ LLM", "Sinh nội dung\nhọc tập"), ("Dịch vụ\nvector nhúng", "Tạo vector\ncho học liệu"),
            ("Google", "Đăng nhập,\nđồng bộ lịch"), ("PayOS", None), ("Máy chủ email", "Mã OTP,\nnhắc quá hạn")]
    for i, (t, lab) in enumerate(rows):
        y = 10 + i * 80
        f.box(471, y, 112, 60, t, ["Lịch và tài khoản"] if t == "Google" else ["Thanh toán"] if t == "PayOS" else [], GREY)
        if lab:
            f.line([(348, y + 30), (470, y + 30)]); f.label(408, y + 8, lab, bg=False)
        else:
            f.line([(348, y + 18), (470, y + 18)]); f.label(408, y + 12, "Tạo đơn", bg=False)
            f.line([(471, y + 44), (349, y + 44)]); f.label(408, y + 38, "Báo kết quả", bg=False)
    return f


def f2():
    f = Fig("hinh-4-2-thanh-phan", 590)
    f.box(20, 4, 390, 48, "Frontend Angular", ["Giao diện, trạng thái, gọi API"], GREEN)
    f.group(2, 92, 581, 392, "Backend FastAPI", ("#F8FAFC", "#64748B"))
    f.line([(215, 52), (215, 121)]); f.label(223, 78, "REST và SSE", anchor="start")
    f.box(20, 122, 390, 46, "API", ["Xác thực, chống CSRF, giới hạn tần suất, router"], BLUE)
    f.line([(215, 168), (215, 201)])
    f.group(20, 202, 390, 100, "Bốn bounded context", ("#FFFFFF", "#2B5CA8"))
    for i, (t, d) in enumerate((("account", "Tài khoản"), ("planning", "Kế hoạch"), ("execution", "Học tập"), ("evaluation", "Đánh giá"))):
        f.box(30 + i * 94, 230, 88, 60, t, [d], BLUE)
    f.group(20, 344, 390, 126, "shared_kernel", ORANGE)
    f.line([(150, 302), (150, 371)]); f.line([(315, 302), (315, 371)])
    f.label(150, 327, "gọi AI"); f.label(315, 327, "lưu dữ liệu, sự kiện")
    f.box(32, 372, 152, 84, "AI Harness", ["Đường gọi AI", "duy nhất"])
    f.box(204, 372, 194, 84, "Hạ tầng dùng chung", ["Giao dịch, outbox,", "workflow, SSE"])
    f.box(444, 122, 106, 64, "Scheduler", ["Phát tác vụ", "định kỳ"], PURPLE)
    f.box(444, 220, 106, 64, "Worker", ["Chạy tác vụ", "nền"], PURPLE)
    f.line([(444, 252), (411, 252)])
    f.box(20, 530, 176, 56, "Dịch vụ ngoài", ["LLM, Google, PayOS, email"], GREY, ls=11.5)
    f.box(222, 530, 150, 56, "PostgreSQL", ["Dữ liệu và vector"], GREY)
    f.box(430, 530, 150, 56, "Redis", ["Hàng đợi, trạng thái"], GREY)
    f.line([(108, 456), (108, 529)]); f.line([(290, 456), (290, 529)])
    f.line([(380, 456), (380, 548), (429, 548)]); f.label(385, 508, "đẩy job", anchor="start")
    f.line([(490, 529), (490, 285)]); f.label(490, 400, "nhận job")
    f.line([(550, 154), (566, 154), (566, 529)])
    return f


def f3():
    f = Fig("hinh-4-4-luc-giac", 440)
    L = [("presentation", ["Router, tác vụ nền, lắp ghép phụ thuộc"], BLUE),
         ("infrastructure", ["Repository, adapter LLM, Redis, tải URL an toàn"], ORANGE),
         ("application", ["Use case và khai báo các cổng giao tiếp"], PURPLE),
         ("domain", ["Roadmap, ScheduleProposal, bộ lập lịch", "Python thuần, không truy cập bên ngoài"], GREEN)]
    for i, (t, ls, c) in enumerate(L):
        f.box(64, 4 + i * 114, 330, 72 if i < 3 else 84, t, ls, c, 15, 12.5, 19)
    for i, lab in enumerate(("lắp adapter", "hiện thực cổng", "dùng mô hình miền")):
        f.line([(229, 76 + i * 114), (229, 117 + i * 114)]); f.label(238, 101 + i * 114, lab, anchor="start", bg=False)
    f.line([(64, 40), (24, 40), (24, 268), (63, 268)]); f.label(34, 152, "gọi\nuse case", bg=True)
    f.box(462, 232, 121, 72, "public_api", ["Cổng chỉ đọc"], GREY, 14, 12, 18)
    f.line([(462, 268), (395, 268)])
    f.box(462, 118, 121, 72, "Context khác", [], ("#FFFFFF", "#64748B"), 13)
    f.line([(522, 190), (522, 231)]); f.label(522, 214, "đọc dữ liệu")
    f.label(522, 378, "Mũi tên chỉ\nchiều phụ thuộc", 12, color=MUTED, bg=False)
    return f


def f4():
    f = Fig("hinh-4-3-ban-do-ngu-canh", 466)
    for t, x, y, ls, c in (("account", 212, 4, ["Tài khoản, gói cước,", "Learner Model"], BLUE),
                           ("evaluation", 2, 196, ["Kiểm tra cột mốc,", "đánh giá định kỳ"], PURPLE),
                           ("planning", 227, 196, ["Mục tiêu, lộ trình,", "lịch học"], GREEN),
                           ("execution", 453, 196, ["Nhiệm vụ,", "phiên học"], ORANGE)):
        f.box(x, y, 160 if t == "account" else 130, 84, t, ls, c, 15, 12.5, 19)
    f.line([(262, 196), (262, 89)]); f.label(254, 134, "thời gian rảnh,\nhạn ngạch", anchor="end", bg=False)
    f.line([(322, 195), (322, 89)], True, start="arr"); f.label(330, 134, "đổi thời gian rảnh,\náp dụng lịch", anchor="start", bg=False)
    f.line([(67, 196), (67, 46), (211, 46)]); f.label(67, 102, "gói cước,\nbộ nhớ người học")
    f.line([(518, 196), (518, 46), (373, 46)], True); f.label(514, 102, "phiên hoàn thành,\nnhiệm vụ quá hạn")
    f.line([(132, 226), (226, 226)]); f.label(177, 205, "cột mốc,\nlịch học", bg=False)
    f.line([(132, 256), (226, 256)], True); f.label(179, 271, "kết quả kiểm\ntra, đánh giá", bg=False)
    f.line([(453, 238), (358, 238)]); f.label(407, 217, "lộ trình,\nlịch học", bg=False)
    f.line([(92, 280), (92, 312), (490, 312), (490, 281)]); f.label(292, 306, "phiên học, minh chứng", bg=False)
    f.line([(42, 280), (42, 344), (540, 344), (540, 281)], True); f.label(292, 338, "kết quả kiểm tra cột mốc", bg=False)
    f.box(2, 368, 581, 48, "shared_kernel", ["Outbox, workflow, AI Harness: dùng chung cho cả bốn context"], GREY, lh=18)
    f.line([(60, 446), (110, 446)]); f.label(118, 450, "Gọi qua Query Port", anchor="start", bg=False)
    f.line([(330, 446), (380, 446)], True); f.label(388, 450, "Sự kiện qua outbox", anchor="start", bg=False)
    return f


def f5():
    f = Fig("hinh-4-5-ai-harness", 706)
    f.box(110, 4, 210, 40, "Use case cần gọi AI", [], GREEN)
    f.group(2, 72, 426, 414, "AI Harness", BLUE, 14)
    f.line([(215, 44), (215, 101)])
    S = [("1. Giữ chỗ hạn ngạch", "Hết hạn ngạch thì dừng ngay"),
         ("2. Lắp ráp ngữ cảnh", "Prompt mẫu, hồ sơ người học, học liệu đã làm sạch"),
         ("3. Gọi mô hình", "Tự ngắt khi nhà cung cấp lỗi liên tục"),
         ("4. Kiểm tra đầu ra", "Đúng lược đồ dữ liệu mới được dùng"),
         ("5. Quyết toán và ghi log", "Thành công thì trừ hạn ngạch, lỗi thì hoàn lại")]
    for i, (t, d) in enumerate(S):
        f.box(45, 102 + i * 76, 340, 52, t, [d], ts=13.5, ls=12.5, lh=18)
        if i < 4:
            f.line([(215, 154 + i * 76), (215, 177 + i * 76)])
    f.box(468, 254, 115, 52, "Nhà cung cấp\nLLM", [], GREY)
    f.line([(385, 280), (467, 280)], start="arr")
    f.box(468, 406, 115, 52, "PostgreSQL", ["Token, chi phí"], GREY)
    f.line([(385, 432), (467, 432)])
    f.group(2, 516, 581, 112, "Cổng kiểm duyệt ba tầng, dùng khi sinh lịch học", ORANGE, 14)
    f.line([(215, 458), (215, 515)]); f.label(223, 506, "kết quả hợp lệ", anchor="start")
    for i, (t, d) in enumerate((("Tầng 1", ["Lược đồ và giới hạn"]), ("Tầng 2", ["Thời gian, thứ tự, hạn"]), ("Tầng 3", ["AI đánh giá sư phạm"]))):
        f.box(18 + i * 194, 544, 160, 68, t, d, lh=18, ts=13.5, ls=12.5)
        if i < 2:
            f.line([(178 + i * 194, 578), (211 + i * 194, 578)])
    f.box(376, 662, 207, 40, "Bản nháp đề xuất lịch", [], GREEN)
    f.line([(486, 612), (486, 661)])
    f.label(180, 662, "Tầng 1 hoặc 2 không đạt:\nAI sửa lại, tối đa 2 vòng", 12.5, color=MUTED, bg=False, lh=17)
    return f


def f6():
    f = Fig("hinh-4-6-erd-tong-quan", 640)

    def ent(x, y, w, t, names, cols, c, key=()):
        rows = -(-len(names) // cols); h = 34 + rows * 19 + 6
        f.rect(x, y, w, h, (WHITE[0], c[1]), 6, 1.5)
        f.a.append(f'<path d="M{x},{y+27} V{y+6} q0,-6 6,-6 H{x+w-6} q6,0 6,6 V{y+27} z" fill="{c[0]}" stroke="{c[1]}" stroke-width="1.5"/>')
        f.text(x + 10, y + 18, t, 13.5, True, "start", c[1]); f.text(x + w - 10, y + 18, f"{len(names)} bảng", 12, anchor="end", color=c[1])
        for i, n in enumerate(names):
            f.text(x + 10 + (i // rows) * ((w - 10) / cols), y + 46 + (i % rows) * 19, n, 11.8, n in key, "start", maxw=(w - 10) / cols - 4)
        return h
    ent(16, 4, 553, "account", ["users", "learner_profiles", "learner_memory_items", "learner_concept_masteries", "user_consents",
        "availabilities", "availability_slots", "calendar_connections", "webcal_tokens", "notifications",
        "ai_quotas", "ai_quota_reservations", "ai_usage_logs", "payment_transactions", "billing_plan_versions"], 3, BLUE, ("users",))
    ent(40, 212, 306, "planning", ["goals", "roadmaps", "milestones", "official_schedules", "schedule_proposals",
        "schedule_blocks", "knowledge_sources", "knowledge_chunks", "learning_concepts", "concept_prerequisites"], 2, GREEN, ("roadmaps",))
    ent(420, 212, 134, "execution", ["tasks", "task_dependencies", "study_sessions", "session_tasks", "study_notes"], 1, ORANGE, ("tasks",))
    ent(40, 430, 262, "shared_kernel", ["workflow_runs", "workflow_step_executions", "ai_provider_configs",
        "outbox_events", "processed_events", "audit_logs"], 1, GREY)
    ent(400, 430, 154, "evaluation", ["milestone_proofs", "ai_reviews", "pause_records", "schedule_change_logs"], 1, PURPLE)
    k = dict(start="one", end="many", dash=True)
    f.line([(193, 139), (193, 212)], **k); f.label(193, 180, "users")
    f.line([(487, 139), (487, 212)], **k); f.label(487, 180, "users")
    f.line([(26, 139), (26, 490), (40, 490)], **k); f.line([(563, 139), (563, 500), (554, 500)], **k)
    f.line([(346, 250), (420, 250)], **k); f.label(383, 243, "roadmaps", 11.5)
    f.line([(420, 318), (346, 318)], **k); f.label(383, 311, "tasks", 11.5)
    f.line([(130, 347), (130, 430)], **k); f.label(130, 392, "goals, roadmaps")
    f.line([(300, 347), (300, 400), (346, 400), (346, 490), (400, 490)], **k); f.label(300, 378, "roadmaps")
    f.line([(487, 347), (487, 430)], **k); f.label(487, 392, "tasks")
    f.line([(60, 616), (110, 616)], **k)
    f.label(120, 620, "Một – nhiều; nhãn trên đường là bảng được tham chiếu.", 12, "start", MUTED, False)
    return f


def f7():
    """Khớp backend/src/planning/domain/models: stereotype, kiểu dữ liệu, chiều tham chiếu theo khóa ID."""
    f = Fig("hinh-4-7-lop-mien-planning", 704)
    S, LH = 11, 15
    A, B, C = (1, 166), (204, 166), (407, 177)          # (x, rộng) của ba cột
    ROOT, ENT, VO = "«aggregate root»", "«entity»", "«value object»"

    def cls(col, y, st, t, attrs, ops, c):
        x, w = col; h = 37 + LH * len(attrs) + 6 + (LH * len(ops) + 6 if ops else 0)
        f.rect(x, y, w, h, (WHITE[0], c[1]), 5, 1.4)
        f.a.append(f'<path d="M{x},{y+35} V{y+5} q0,-5 5,-5 H{x+w-5} q5,0 5,5 V{y+35} z" fill="{c[0]}" stroke="{c[1]}" stroke-width="1.4"/>')
        f.text(x + w / 2, y + 13, st, 10.5, color=MUTED); f.text(x + w / 2, y + 28, t, 12.5, True, maxw=w - 6); yy = y + 48
        for a in attrs:
            f.text(x + 7, yy, a, S, anchor="start", maxw=w - 10); yy += LH
        if ops:
            f.a.append(f'<path d="M{x},{yy-9} H{x+w}" stroke="{c[1]}"/>'); yy += 6
            for a in ops:
                f.text(x + 7, yy, a, S, anchor="start", maxw=w - 10); yy += LH
        return y + h
    Y2, Y3, Y4 = 230, 456, 606
    g = cls(A, 2, ROOT, "Goal", ["+ title: str", "+ raw_description: str [0..1]", "+ target_date: date [0..1]", "+ status: enum"],
            ["+ update_clarification()", "+ mark_completed()", "+ archive()"], GREEN)
    s = cls(A, Y2, ENT, "KnowledgeSource", ["+ goal_id: UUID", "+ source_type: enum", "+ source_uri: str [0..1]", "+ ingestion_status: enum"],
            ["+ mark_processing()", "+ mark_indexed()", "+ mark_failed()", "+ quarantine()"], GREEN)
    cls(A, Y3, ENT, "KnowledgeChunk", ["+ chunk_index: int", "+ content: str", "+ token_count: int", "+ embedding: float[*]"], [], GREEN)
    r = cls(B, 2, ROOT, "Roadmap", ["+ goal_id: UUID", "+ status: enum", "+ target_date: date [0..1]", "+ weekly_reschedule_used: int"],
            ["+ activate()", "+ pause()", "+ complete()", "+ archive()"], BLUE)
    m = cls(B, Y2, ENT, "Milestone", ["+ sequence_order: int", "+ learning_outcomes: str[*]", "+ required_concepts: str[*]",
            "+ status: enum", "+ proof_status: enum"], ["+ approve()", "+ mark_completed()", "+ record_proof_result()"], BLUE)
    c = cls(B, Y3, ENT, "LearningConcept", ["+ concept_id: str", "+ title: str", "+ difficulty_level: str"], [], GREEN)
    cls(B, Y4, VO, "ConceptPrerequisiteEdge", ["+ relation_type: enum", "+ rationale: str"], [], GREEN)
    cls(C, 2, ROOT, "ScheduleProposal", ["+ roadmap_id: UUID", "+ proposal_type: enum", "+ proposal_data: dict", "+ status: enum", "+ applied_at: datetime [0..1]"],
        ["+ mark_applied()", "+ mark_discarded()"], ORANGE)
    o = cls(C, Y2, ROOT, "OfficialSchedule", ["+ roadmap_id: UUID", "+ total_sessions: int", "+ total_planned_minutes: int", "+ recovery_window_days: int",
            "+ activated_at: datetime"], ["+ apply_metrics()"], ORANGE)
    cls(C, Y3, ROOT, "ScheduleBlock", ["+ official_schedule_id: UUID", "+ task_id: UUID [0..1]", "+ block_type: str", "+ block_date: date",
        "+ start_time: datetime", "+ end_time: datetime", "+ is_protected: bool", "+ status: str"],
        ["+ mark_synced()", "+ mark_pending_review()", "+ mark_external_deleted()"], ORANGE)

    def rel(pts, near, far, pn, pf, start=None, end="open"):
        f.line(pts, start=start, end=end)
        f.text(*pn[:2], near, S, anchor=pn[2]); f.text(*pf[:2], far, S, anchor=pf[2])
    al, ar, bl, br, cl = 167, 203, 204, 370, 407
    # Mũi tên đi từ lớp giữ khóa ID sang lớp được tham chiếu.
    rel([(bl, 60), (al + 1, 60)], "0..*", "1", (bl - 3, 54, "end"), (al + 4, 54, "start"))
    rel([(cl, 60), (br + 1, 60)], "0..*", "1", (cl - 3, 54, "end"), (br + 4, 54, "start"))
    rel([(cl, 292), (389, 292), (389, 130), (br + 1, 130)], "0..1", "1", (cl - 2, 306, "end"), (br + 4, 124, "start"))
    rel([(84, Y2), (84, g + 1)], "0..*", "1", (91, Y2 - 5, "start"), (91, g + 14, "start"))
    rel([(84, s), (84, Y3)], "1", "0..*", (93, s + 14, "start"), (91, Y3 - 5, "start"), "dia", None)
    rel([(287, r), (287, Y2)], "1", "0..*", (296, r + 14, "start"), (294, Y2 - 5, "start"), "dia", None)
    rel([(287, m), (287, Y3 - 1)], "0..*", "0..*", (294, m + 14, "start"), (294, Y3 - 5, "start"))
    rel([(495, Y3), (495, o + 1)], "0..*", "1", (502, Y3 - 5, "start"), (502, o + 14, "start"))
    for x, role, side in ((250, "source", "end"), (324, "prerequisite", "start")):
        d = -7 if side == "end" else 7
        rel([(x, Y4), (x, c + 1)], "0..*", "1", (x + d, Y4 - 5, side), (x + d, c + 14, side))
        f.text(x + d, (c + Y4) / 2 + 5, role, S, anchor=side, italic=True)
    # Chú giải: góc trái dưới, phần còn trống.
    for i, (t, q) in enumerate((("Lộ trình: học gì", BLUE), ("Lịch học: học khi nào", ORANGE), ("Mục tiêu và tri thức", GREEN))):
        f.rect(4, 592 + i * 21, 15, 15, q, 3); f.text(29, 604 + i * 21, t, 11.5, anchor="start")
    f.line([(4, 667), (32, 667)], start="dia", end=None); f.text(40, 671, "Hợp thành", 11.5, anchor="start")
    f.line([(4, 688), (31, 688)], end="open"); f.text(40, 692, "Tham chiếu bằng ID", 11.5, anchor="start")
    return f


class Seq(Fig):
    def __init__(self, name, h, parts):
        super().__init__(name, h); self.n = 0; self.y = 66
        step = (W - 88) / (len(parts) - 1); self.x = [44 + i * step for i in range(len(parts))]
        for x, (t, c) in zip(self.x, parts):
            self.a.append(f'<path d="M{x},44 V{h-4}" stroke="#94A3B8" stroke-width="1.2" stroke-dasharray="4 4"/>')
            self.box(x - 43, 2, 86, 42, t, [], c, 12.5, lh=15)

    def _num(self, x, y):
        self.n += 1
        self.top.append(f'<circle cx="{x}" cy="{y}" r="8.5" fill="#1F3864"/>')
        self.top.append(f'<text x="{x}" y="{y+3.6}" font-size="10" font-weight="700" text-anchor="middle" fill="#fff">{self.n}</text>')

    def msg(self, i, j, s, dash=False, bg="#fff"):
        ls = s.split("\n"); self.y += 14.5 * len(ls) + 5
        a, b = self.x[i], self.x[j]; d = 1 if b > a else -1
        self.line([(a + d * 9, self.y), (b - d, self.y)], dash, end="open" if dash else "arr"); 
        self.label((a + b) / 2 + d * 3, self.y - 7 - 14.5 * (len(ls) - 1), s, bg=bg); self._num(a, self.y); self.y += 9

    def own(self, i, s, bg="#fff"):
        ls = s.split("\n"); self.y += 13; x = self.x[i]
        self.line([(x + 9, self.y), (x + 26, self.y), (x + 26, self.y + 20), (x + 2, self.y + 20)]); self._num(x, self.y)
        self.label(x + 32, self.y + (14 if len(ls) == 1 else 7), s, anchor="start", bg=bg); self.y += 31

    def frame(self, y0, title, c, x0=1, x1=W - 1):
        self.a.insert(0, f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{self.y-y0+6}" rx="5" fill="{c[0]}" stroke="{c[1]}" stroke-width="1.4"/>')
        self.text(x0 + 8, y0 + 16, title, 12.5, True, "start", c[1], bg=c[0]); self.y += 16


OK, KO, LOOP = ("#EFF9F2", "#2E7D4F"), ("#FDF1F0", "#B4413A"), ("#FFF7EC", "#B8651B")


def f8():
    f = Seq("hinh-4-8-tuan-tu-de-xuat", 762, [("Người học", GREEN), ("Giao diện", BLUE), ("API", BLUE), ("Worker", PURPLE), ("AI Harness", ORANGE), ("Cơ sở\ndữ liệu", GREY)])
    f.y = 50
    f.msg(0, 1, "Tạo đề xuất"); f.msg(1, 2, "Gửi yêu cầu"); f.msg(2, 5, "Kiểm tra hạn ngạch, tạo job")
    f.msg(2, 3, "Đẩy job nền"); f.msg(2, 1, "Trả mã job", True); f.msg(1, 2, "Mở luồng SSE")
    f.msg(3, 5, "Đọc thời gian rảnh"); f.msg(3, 4, "Phân rã\nnhiệm vụ"); f.msg(4, 5, "Giữ chỗ\nhạn ngạch")
    f.own(4, "Gọi LLM"); f.msg(4, 3, "Danh sách\nnhiệm vụ", True)
    y = f.y + 2; f.y += 20; f.own(3, "Xếp lịch và kiểm định;\nchưa đạt thì AI sửa lại", LOOP[0]); f.frame(y, "Lặp tối đa 3 lần", LOOP, 215)
    y = f.y - 6; f.y += 8
    f.msg(3, 4, "Trừ hạn ngạch", bg=OK[0]); f.msg(3, 5, "Lưu bản nháp đề xuất", bg=OK[0]); f.msg(3, 1, "Báo hoàn tất", True, OK[0])
    f.msg(1, 0, "Hiện đề xuất", True, OK[0]); f.frame(y, "Kiểm định đạt", OK)
    y = f.y - 6; f.y += 8
    f.msg(3, 4, "Hoàn hạn ngạch", bg=KO[0]); f.msg(3, 1, "Báo thất bại", True, KO[0]); f.msg(1, 0, "Gợi ý thử lại", True, KO[0])
    f.frame(y, "Không đạt, lỗi AI, hết hạn ngạch hoặc quá 55 giây", KO)
    f.h = int(f.y); return f


def f9():
    f = Seq("hinh-4-9-tuan-tu-apply", 640, [("Người học", GREEN), ("Giao diện", BLUE), ("API", BLUE), ("Use case\náp dụng", PURPLE), ("Bộ kiểm\nđịnh", ORANGE), ("Cơ sở\ndữ liệu", GREY)])
    f.y = 50
    f.msg(0, 1, "Chọn Áp dụng"); f.msg(1, 2, "Gửi yêu cầu"); f.msg(2, 3, "Thực thi")
    f.msg(3, 5, "Khóa lộ trình, đề xuất, lịch"); f.msg(3, 4, "Kiểm định\nlần cuối"); f.msg(4, 3, "Kết quả", True)
    y = f.y + 2; f.y += 28
    f.msg(3, 2, "Từ chối", True, KO[0]); f.msg(2, 1, "Mã lỗi, lý do", True, KO[0]); f.msg(1, 0, "Báo lỗi hoặc\nhỏi xác nhận", True, KO[0])
    f.frame(y, "Không hợp lệ hoặc cần người học xác nhận", KO)
    y = f.y - 6; f.y += 14; y2 = f.y; f.y += 18
    f.msg(3, 5, "Ghi lịch chính thức", bg=LOOP[0]); f.msg(3, 5, "Ghi nhật ký thay đổi", bg=LOOP[0])
    f.msg(3, 5, "Cập nhật đề xuất, lộ trình", bg=LOOP[0]); f.msg(3, 5, "Ghi sự kiện, commit", bg=LOOP[0])
    inner = (y2, f.y); f.y += 12
    f.msg(3, 2, "Thành công", True, OK[0]); f.msg(2, 1, "Lịch đã áp dụng", True, OK[0]); f.msg(1, 0, "Mở lịch học", True, OK[0])
    end = f.y; f.y = inner[1]; f.frame(y2, "Một giao dịch duy nhất", LOOP, 268, W - 8); f.y = end
    f.frame(y, "Hợp lệ", OK)
    f.h = int(f.y); return f


def f10():
    f = Fig("hinh-4-10-trien-khai", 610)
    f.box(12, 4, 140, 50, "Người dùng", ["Trình duyệt"], GREEN)
    f.box(222, 4, 150, 50, "GitHub Actions", ["Kiểm thử, build"], PURPLE)
    f.box(443, 4, 140, 50, "GHCR", ["Kho image"], PURPLE)
    f.line([(372, 29), (442, 29)]); f.label(407, 22, "đẩy image", bg=False)
    f.group(2, 108, 581, 420, "Máy ảo Azure", ("#F8FAFC", "#64748B"), 14, 96)
    f.line([(82, 54), (82, 139)]); f.label(82, 86, "HTTPS")
    f.line([(297, 54), (297, 139)]); f.label(297, 86, "SSH")
    f.line([(513, 54), (513, 139)]); f.label(513, 86, "kéo image")
    f.box(18, 140, 128, 58, "Caddy", ["Proxy HTTPS"], BLUE)
    f.box(222, 140, 345, 58, "Script triển khai", ["Cập nhật, kiểm tra sức khỏe, quay lui, sao lưu"], PURPLE)
    f.group(14, 236, 557, 278, "Docker Compose", ("#FFFFFF", "#2B5CA8"), 13, 84)
    f.line([(82, 198), (82, 299)])
    f.box(26, 300, 128, 64, "frontend", ["Nginx, Angular"], BLUE)
    f.box(222, 300, 150, 140, "backend", ["API", "Worker", "Scheduler"], BLUE, 13.5, 12.5, 20)
    f.line([(154, 332), (221, 332)]); f.label(187, 325, "/api", bg=False)
    f.box(432, 264, 128, 56, "migrate", ["Chạy một lần"], GREY)
    f.line([(496, 198), (496, 263)]); f.label(496, 222, "chạy trước backend")
    f.box(432, 352, 128, 56, "postgres", ["Dữ liệu, vector"], ORANGE)
    f.box(432, 440, 128, 56, "redis", ["Hàng đợi"], ORANGE)
    f.line([(496, 320), (496, 351)])
    f.line([(372, 380), (431, 380)]); f.line([(372, 420), (400, 420), (400, 468), (431, 468)])
    f.box(142, 558, 310, 48, "Dịch vụ ngoài", ["LLM, vector nhúng, Google, PayOS, email"], GREY)
    f.line([(297, 440), (297, 557)])
    return f


if __name__ == "__main__":
    figs = [g() for g in (f1, f2, f3, f4, f5, f6, f7, f8, f9, f10)]
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(Fig.render, figs))

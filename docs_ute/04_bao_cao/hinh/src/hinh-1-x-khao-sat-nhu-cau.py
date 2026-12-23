import csv, collections, sys, textwrap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

src, out = sys.argv[1], sys.argv[2]
rows = list(csv.reader(open(src, encoding="utf-8-sig")))[1:]
N = len(rows)

plt.rcParams.update({
    "font.family": "Arial", "font.size": 11.5, "axes.edgecolor": "#c8c8c8",
    "axes.labelcolor": "#191919", "xtick.color": "#666666", "ytick.color": "#191919",
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.bottom": False,
})
BLUE, ORANGE, AQUA, GRAY, LIGHT = "#257de0", "#f47230", "#00b894", "#a6a6a6", "#d9d9d9"
TXT, TXT2 = "#191919", "#666666"


def count(col, order):
    c = collections.Counter(r[col] for r in rows)
    return [(k, c.get(k, 0)) for k in order]


def wrap(s, w):
    return "\n".join(textwrap.wrap(s, w))


def hbar(ax, data, colors, title, w=28, xmax=None):
    labels = [wrap(k, w) for k, _ in data][::-1]
    vals = [v for _, v in data][::-1]
    cols = (colors if isinstance(colors, list) else [colors] * len(vals))[::-1]
    bars = ax.barh(labels, vals, color=cols, height=0.62, edgecolor="white", linewidth=2)
    xmax = xmax or max(vals) * 1.45
    ax.set_xlim(0, xmax)
    for b, v in zip(bars, vals):
        ax.text(b.get_width() + xmax * 0.015, b.get_y() + b.get_height() / 2,
                f"{v} ({v / N * 100:.1f}%)".replace(".", ","), va="center", fontsize=11, color=TXT)
    ax.set_xticks([])
    ax.tick_params(axis="y", length=0)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=TXT, pad=8)


def save(fig, name):
    fig.text(0.01, 0.005, f"Nguồn: Khảo sát Google Form Q01–Q11, n = {N} phiếu hợp lệ (03–04/12, 18/12 và 22/12/2026).",
             fontsize=9.5, color=TXT2)
    fig.savefig(f"{out}/{name}", dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# Hình 1.1 — thói quen tự học (Q02, Q03, Q04)
fig, axes = plt.subplots(1, 3, figsize=(10.4, 3.5))
hbar(axes[0], count(2, ["0 ngày", "1–2 ngày", "3–4 ngày", "5–7 ngày"]), BLUE, "Số ngày tự học/tuần (Q02)", xmax=29)
hbar(axes[1], count(3, ["Không có hoạt động tự học trong 4 tuần qua", "Không bao giờ", "Hiếm khi", "Thỉnh thoảng",
                       "Thường xuyên", "Luôn luôn"]), BLUE, "Mức lập kế hoạch trước (Q03)", w=16, xmax=28)
hbar(axes[2], count(4, ["Tôi không lên lịch tự học trong thời gian này", "0 buổi", "1–2 buổi", "3–5 buổi",
                       "6 buổi trở lên"]), BLUE, "Số buổi bỏ/dời trong 4 tuần (Q04)", w=16, xmax=25)
fig.tight_layout(w_pad=2.5)
save(fig, "hinh-1-1-thoi-quen-tu-hoc.png")

# Hình 1.2 — trở ngại lớn nhất (Q05), tô màu theo vấn đề nghiệp vụ
q5 = count(5, ["Khó duy trì hoặc quay lại sau khi gián đoạn",
               "Không biết nên bắt đầu hoặc học tiếp nội dung nào",
               "Khó biết mình đã tiến bộ tới đâu",
               "Khó sắp xếp thời gian học",
               "Khó tìm tài liệu phù hợp",
               "Tôi không gặp trở ngại đáng kể",
               "Khác / Chưa đủ trải nghiệm để đánh giá"])
cmap = [ORANGE, BLUE, GRAY, GRAY, GRAY, LIGHT, LIGHT]
fig, ax = plt.subplots(figsize=(8.6, 2.9))
hbar(ax, q5, cmap, "Trở ngại lớn nhất khi tự học (Q05)", w=52, xmax=16)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=BLUE, label="VĐ1 – Khó phân rã mục tiêu"),
                   Patch(color=ORANGE, label="VĐ3 – Đứt gãy khi gián đoạn"),
                   Patch(color=GRAY, label="Nhu cầu bổ trợ (tiến độ, tài liệu, thời gian)"),
                   Patch(color=LIGHT, label="Không có trở ngại / Khác")],
          loc="upper left", bbox_to_anchor=(-0.62, -0.02), ncol=4, frameon=False, fontsize=10, handlelength=1.2)
fig.tight_layout()
save(fig, "hinh-1-2-tro-ngai-tu-hoc.png")

# Hình 1.3 — công cụ hiện dùng (Q06) và mức đáp ứng (Q07)
fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.0), gridspec_kw={"width_ratios": [1, 1]})
q6 = collections.Counter(r[6] for r in rows).most_common()
hbar(axes[0], q6, BLUE, "Công cụ quản lý tự học (Q06)", w=22, xmax=14)
q7 = count(7, ["Chưa có cách quản lý để đánh giá", "2 – Ít đáp ứng", "3 – Đáp ứng một phần", "4 – Đáp ứng khá tốt",
               "5 – Đáp ứng rất tốt"])
hbar(axes[1], q7, [GRAY, BLUE, BLUE, BLUE, BLUE], "Mức đáp ứng của cách hiện tại (Q07)", w=22, xmax=25)
fig.tight_layout(w_pad=3)
save(fig, "hinh-1-3-cong-cu-va-muc-dap-ung.png")

# Hình 1.4 — tính năng ưu tiên (Q08) và yếu tố quyết định dùng AI (Q10)
fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.0))
q8 = collections.Counter(r[8] for r in rows).most_common()
hbar(axes[0], q8, BLUE, "Tính năng được ưu tiên nhất (Q08)", w=28, xmax=17)
q10 = collections.Counter(r[10] for r in rows).most_common()
hbar(axes[1], q10, BLUE, "Yếu tố ảnh hưởng nhất khi dùng AI (Q10)", w=28, xmax=19)
fig.tight_layout(w_pad=3)
save(fig, "hinh-1-4-uu-tien-va-niem-tin-ai.png")
print("ok", N)

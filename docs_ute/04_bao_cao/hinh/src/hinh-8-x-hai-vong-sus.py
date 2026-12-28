"""Vẽ Hình 8.1–8.3 từ hai tệp xuất Google Form: Vòng 1 (đo lại) và Vòng 2.

Dùng: python hinh-8-x-hai-vong-sus.py <vong-1-do-lai.csv> <vong-2.csv> <thư mục xuất>
"""
import csv, sys, textwrap, statistics as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

src1, src2, out = sys.argv[1:4]
plt.rcParams.update({
    "font.family": "Arial", "font.size": 11.5, "axes.edgecolor": "#c8c8c8",
    "xtick.color": "#191919", "ytick.color": "#191919",
    "axes.spines.top": False, "axes.spines.right": False,
})
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TXT, TXT2 = "#191919", "#666666"
SRC = "Nguồn: Google Form “Đánh giá trải nghiệm sử dụng FocusFlow”, Vòng 1 (đo lại) P21–P30 và Vòng 2 P11–P20."


def load(path):
    rows = sorted(list(csv.reader(open(path, encoding="utf-8-sig")))[1:], key=lambda r: r[1])
    ans = [[int(c.split()[0]) for c in r[5:15]] for r in rows]
    return rows, ans


def contrib(a):
    return [(a[i] - 1) if i % 2 == 0 else (5 - a[i]) for i in range(10)]


def save(fig, name):
    fig.text(0.01, -0.01, SRC, fontsize=9.5, color=TXT2)
    fig.savefig(f"{out}/{name}", dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def vi(x, n=1):
    return f"{x:.{n}f}".replace(".", ",")


R1, A1 = load(src1)
R2, A2 = load(src2)
DEV = {"Máy tính": BLUE, "Máy tính bảng": ORANGE, "Điện thoại": AQUA}

# Hình 8.1
fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.9), sharey=True)
for ax, rows, ans, title in ((axes[0], R1, A1, "Vòng 1 (đo lại, 23/12)"), (axes[1], R2, A2, "Vòng 2 (24/12)")):
    s = [sum(contrib(a)) * 2.5 for a in ans]
    bars = ax.bar([r[1] for r in rows], s, color=[DEV[r[3]] for r in rows], width=0.66)
    for b, v in zip(bars, s):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.2, vi(v), ha="center", fontsize=9.5, color=TXT, zorder=4,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
    ax.axhline(80, color=TXT, linestyle="--", linewidth=1, zorder=3)
    ax.set_title(f"{title}: trung bình {vi(st.mean(s), 2)}", loc="left", fontsize=12, fontweight="bold", color=TXT, pad=10)
    ax.set_ylim(0, 108)
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    ax.yaxis.grid(True, color="#ececec")
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", length=0)
    print(title, "TB", st.mean(s), "trung vị", st.median(s), "SD", round(st.stdev(s), 2), min(s), max(s), sum(v >= 80 for v in s))
    print("  theo câu", [round(st.mean(c), 2) for c in zip(*map(contrib, ans))])
    for k in DEV:
        g = [v for v, r in zip(s, rows) if r[3] == k]
        if g:
            print("  ", k, len(g), round(st.mean(g), 2))
axes[0].set_ylabel("Điểm SUS (0–100)")
fig.legend(handles=[Patch(color=DEV[k], label=k) for k in DEV] + [plt.Line2D([], [], color=TXT, ls="--", lw=1, label="Ngưỡng KPI-5 = 80")],
           loc="lower center", bbox_to_anchor=(0.5, 0.02), ncol=4, frameon=False, fontsize=10, handlelength=1.4)
fig.tight_layout(rect=(0, 0.09, 1, 1), w_pad=2)
save(fig, "hinh-8-1-sus-theo-nguoi-tham-gia.png")


def grouped(ax, labels, v1, v2, xmax, fmt):
    y = range(len(labels))
    for off, vals, col in ((-0.2, v1, BLUE), (0.2, v2, ORANGE)):
        ax.barh([i + off for i in y], vals, height=0.36, color=col)
        for i, v in zip(y, vals):
            ax.text(v + xmax * 0.012, i + off, fmt(v), va="center", fontsize=9.5, color=TXT)
    ax.set_yticks(list(y), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, xmax)
    ax.tick_params(axis="y", length=0)
    ax.set_axisbelow(True)


LEG = [Patch(color=BLUE, label="Vòng 1 (đo lại)"), Patch(color=ORANGE, label="Vòng 2")]

# Hình 8.2
items = ["Q1 Muốn dùng thường xuyên", "Q2 Phức tạp hơn mức cần (*)", "Q3 Dễ sử dụng",
         "Q4 Cần người kỹ thuật hỗ trợ (*)", "Q5 Chức năng phối hợp tốt", "Q6 Thiếu nhất quán (*)",
         "Q7 Người khác học nhanh", "Q8 Khó sử dụng (*)", "Q9 Tự tin khi dùng", "Q10 Cần học nhiều trước (*)"]
c1, c2 = ([st.mean(c) for c in zip(*map(contrib, a))] for a in (A1, A2))
fig, ax = plt.subplots(figsize=(8.8, 5.2))
grouped(ax, items, c1, c2, 4.4, vi)
ax.set_xticks([0, 1, 2, 3, 4])
ax.xaxis.grid(True, color="#ececec")
ax.set_xlabel("Điểm đóng góp trung bình (0 = xấu nhất, 4 = tốt nhất); (*) câu tiêu cực, đã đảo thang")
fig.legend(handles=LEG, loc="lower center", bbox_to_anchor=(0.5, 0.02), ncol=2, frameon=False, fontsize=10)
fig.tight_layout(rect=(0, 0.07, 1, 1))
save(fig, "hinh-8-2-sus-theo-cau-hoi.png")

# Hình 8.3: mã hóa thủ công, mỗi người một chủ đề ở mỗi câu; xem docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-1-do-lai.pdf, docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf
useful = [("Lộ trình, lịch hợp thời gian cá nhân", 5, 2), ("AI hoạt động tốt, biết hỏi lại", 1, 3),
          ("Rõ ràng, linh hoạt khi bận", 3, 0), ("Không gian học tập", 1, 1),
          ("Gom nhiều công cụ, quy trình hợp lý", 0, 2), ("Công cụ cần thiết, khá tốt", 0, 2)]
fix = [("Tạo lộ trình nhanh hơn", 4, 0), ("Nhiệm vụ chưa xếp được lịch", 1, 0),
       ("Giao diện trên điện thoại, máy tính bảng", 0, 5), ("Không có đề nghị", 5, 5)]
fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.4))
for ax, data, title in ((axes[0], useful, "Điều hữu ích nhất"), (axes[1], fix, "Điều muốn sửa")):
    assert sum(d[1] for d in data) == sum(d[2] for d in data) == 10
    grouped(ax, ["\n".join(textwrap.wrap(d[0], 24)) for d in data], [d[1] for d in data], [d[2] for d in data], 6, str)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=TXT, pad=8)
fig.legend(handles=LEG, loc="lower center", bbox_to_anchor=(0.5, 0.02), ncol=2, frameon=False, fontsize=10)
fig.tight_layout(rect=(0, 0.08, 1, 1), w_pad=3)
save(fig, "hinh-8-3-chu-de-cau-hoi-mo.png")

import csv, sys, textwrap, statistics as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

src, out = sys.argv[1], sys.argv[2]
rows = list(csv.reader(open(src, encoding="utf-8")))[1:]
N = len(rows)
plt.rcParams.update({
    "font.family": "Arial", "font.size": 11.5, "axes.edgecolor": "#c8c8c8",
    "xtick.color": "#191919", "ytick.color": "#191919",
    "axes.spines.top": False, "axes.spines.right": False,
})
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#a6a6a6"
TXT, TXT2 = "#191919", "#666666"
SRC = f"Nguồn: Google Form “Đánh giá trải nghiệm sử dụng FocusFlow — Vòng 1”, n = {N} người tham gia (P01–P10)."


def lv(x):
    return int(x.split()[0])


def sus(a):
    return sum((a[i] - 1) if i % 2 == 0 else (5 - a[i]) for i in range(10)) * 2.5


def save(fig, name):
    fig.text(0.01, 0.005, SRC, fontsize=9.5, color=TXT2)
    fig.savefig(f"{out}/{name}", dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


answers = [[lv(c) for c in r[5:15]] for r in rows]
scores = [sus(a) for a in answers]
dev_color = {"Máy tính": BLUE, "Máy tính bảng": ORANGE, "Điện thoại": AQUA}
dev_label = {"Máy tính": "Máy tính (1280 px)", "Máy tính bảng": "Máy tính bảng (768 px)", "Điện thoại": "Điện thoại (375 px)"}

# Hình 8.1 — điểm SUS theo người tham gia
fig, ax = plt.subplots(figsize=(9.2, 3.6))
ids = [r[1] for r in rows]
bars = ax.bar(ids, scores, color=[dev_color[r[3]] for r in rows], width=0.6, edgecolor="white", linewidth=2)
for b, s in zip(bars, scores):
    ax.text(b.get_x() + b.get_width() / 2, s + 1.2, f"{s:.1f}".replace(".", ","), ha="center", fontsize=10.5, color=TXT)
ax.axhline(80, color=TXT, linestyle="--", linewidth=1)
ax.text(len(ids) - 0.45, 81, "Ngưỡng KPI-5 = 80", ha="right", va="bottom", fontsize=10, color=TXT)
m = st.mean(scores)
ax.set_ylim(0, 100)
ax.set_yticks([0, 20, 40, 60, 80, 100])
ax.yaxis.grid(True, color="#ececec")
ax.set_axisbelow(True)
ax.tick_params(axis="x", length=0)
ax.set_ylabel("Điểm SUS (0–100)")
ax.legend(handles=[Patch(color=dev_color[k], label=dev_label[k]) for k in ["Máy tính", "Máy tính bảng", "Điện thoại"]],
          loc="upper left", bbox_to_anchor=(0, -0.08), ncol=3, frameon=False, fontsize=10, handlelength=1.2)
fig.tight_layout()
save(fig, "hinh-8-1-sus-theo-nguoi-tham-gia.png")

# Hình 8.2 — điểm đóng góp trung bình từng câu SUS (0–4, cao hơn = tốt hơn)
items = ["Q1 Muốn dùng thường xuyên", "Q2 Phức tạp hơn mức cần (*)", "Q3 Dễ sử dụng",
         "Q4 Cần người kỹ thuật hỗ trợ (*)", "Q5 Chức năng phối hợp tốt", "Q6 Thiếu nhất quán (*)",
         "Q7 Người khác học nhanh", "Q8 Khó sử dụng (*)", "Q9 Tự tin khi dùng", "Q10 Cần học nhiều trước (*)"]
contrib = [st.mean([(a[i] - 1) if i % 2 == 0 else (5 - a[i]) for a in answers]) for i in range(10)]
fig, ax = plt.subplots(figsize=(8.4, 4.2))
cols = [BLUE if i % 2 == 0 else ORANGE for i in range(10)]
b = ax.barh(items[::-1], contrib[::-1], color=cols[::-1], height=0.62, edgecolor="white", linewidth=2)
for bar, c in zip(b, contrib[::-1]):
    ax.text(c + 0.05, bar.get_y() + bar.get_height() / 2, f"{c:.1f}".replace(".", ","), va="center", fontsize=10.5, color=TXT)
ax.set_xlim(0, 4.4)
ax.set_xticks([0, 1, 2, 3, 4])
ax.xaxis.grid(True, color="#ececec")
ax.set_axisbelow(True)
ax.tick_params(axis="y", length=0)
ax.spines["left"].set_color("#c8c8c8")
ax.set_xlabel("Điểm đóng góp trung bình (0 = xấu nhất, 4 = tốt nhất)")
ax.legend(handles=[Patch(color=BLUE, label="Câu phát biểu tích cực"),
                   Patch(color=ORANGE, label="Câu phát biểu tiêu cực (*), đã đảo thang")],
          loc="upper left", bbox_to_anchor=(0, -0.14), ncol=2, frameon=False, fontsize=10, handlelength=1.2)
fig.tight_layout()
save(fig, "hinh-8-2-sus-theo-cau-hoi.png")

# Hình 8.3 — chủ đề từ câu hỏi mở (mã hóa thủ công, một người có thể thuộc nhiều chủ đề)
useful = [("Lộ trình chia nhỏ, hợp lý, phiên học vừa sức", 5),   # P04, P06, P07, P09, P10
          ("Công cụ trong phiên học (Takeaway, Scratchpad, Hôm nay học gì)", 3),  # P02, P05, P08
          ("Thích ứng lịch (Domino Shift, khung giờ cố định, WebCal)", 2)]  # P01, P03
pain = [("Tràn ngang giao diện ở 768 px", 3),            # P03, P07, P10
        ("Thuật ngữ khó hiểu (Mode A/B, Anh–Việt pha trộn)", 3),  # P06, P09, P10
        ("Nhãn Bản nháp ở Bước 4 chưa rõ", 2),            # P01, P05
        ("Khó tìm mục Thời gian rảnh trên điện thoại", 2),  # P02, P09
        ("Thiếu nút Tạm dừng ở trang chi tiết lộ trình", 1),  # P09
        ("Không rõ chỗ nhập Takeaway khi dừng sớm", 1),   # P08
        ("Tài liệu gợi ý sai lĩnh vực", 1),               # P04
        ("Câu hỏi làm rõ quá dài", 1)]                    # P07


def hbar(ax, data, color, title, xmax, h=0.62):
    labels = ["\n".join(textwrap.wrap(k, 30)) for k, _ in data][::-1]
    vals = [v for _, v in data][::-1]
    bb = ax.barh(labels, vals, color=color, height=h, edgecolor="white", linewidth=2)
    for bar, v in zip(bb, vals):
        ax.text(v + 0.08, bar.get_y() + bar.get_height() / 2, f"{v}/{N}", va="center", fontsize=10.5, color=TXT)
    ax.set_xlim(0, xmax)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=TXT, pad=8)


fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.6), gridspec_kw={"width_ratios": [1, 1.25]})
hbar(axes[0], useful, BLUE, "Điều hữu ích nhất", 6.5, h=0.34)
hbar(axes[1], pain, ORANGE, "Bước gây bối rối hoặc mất thời gian", 4.2)
fig.tight_layout(w_pad=3)
save(fig, "hinh-8-3-chu-de-cau-hoi-mo.png")
print("ok", N, st.mean(scores))

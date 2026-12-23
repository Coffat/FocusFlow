"""Vẽ Hình 7.1 (pipeline CI/CD), dùng chung bộ vẽ và cỡ in với hinh-4-x-thiet-ke.py.

Nguồn: .github/workflows/{quality,deploy-staging}.yml, deploy/scripts/{deploy,rollback}.sh
Chạy: uv run --no-project --with pillow python hinh-7-1-pipeline.py [thư mục xuất]
"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("ve", Path(__file__).with_name("hinh-4-x-thiet-ke.py"))
ve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ve)
BLUE, GREEN, ORANGE, PURPLE, GREY, WHITE = ve.BLUE, ve.GREEN, ve.ORANGE, ve.PURPLE, ve.GREY, ve.WHITE
RED, PANEL = ("#FCEBEA", "#B3403A"), "#F8FAFC"


def diamond(f, x, y, w, h, s):
    f.a.append(f'<polygon points="{x},{y+h/2} {x+w/2},{y} {x+w},{y+h/2} {x+w/2},{y+h}" '
               f'fill="{ORANGE[0]}" stroke="{ORANGE[1]}" stroke-width="1.3"/>')
    f.text(x + w / 2, y + h / 2 + 4.5, s, 12.5, True)


def pipeline():
    # Cao 590 px để hình nằm vừa phần còn lại của trang đầu Chương 7.
    f = ve.Fig("hinh-7-1-pipeline", 590)
    f.box(102, 2, 380, 30, "Push lên main, Pull Request hoặc chạy tay", c=PURPLE)

    # Workflow 1
    f.group(2, 46, 581, 297, "1. Workflow Quality", (PANEL, "#2B5CA8"))
    f.line([(292, 32), (292, 71)])
    f.group(12, 72, 561, 131, "Bảy job chạy song song", (WHITE[0], "#64748B"), 12.5)
    for i, (t, d) in enumerate((("secrets", "Quét lộ bí mật"), ("dependencies", "Quét thư viện"),
                                ("duplication", "Báo cáo mã trùng"), ("build-images", "Build, quét image"))):
        f.box(22 + i * 137, 97, 130, 39, t, [d], GREY if t == "duplication" else BLUE)
    for i, (t, d) in enumerate((("backend", ["Lint, kiểu, kiến trúc,", "migration, kiểm thử"]),
                                ("frontend", ["Hợp đồng API, lint,", "kiểm thử, build"]),
                                ("e2e", ["Playwright trên", "Docker Compose"]))):
        f.box(22 + i * 183, 142, 175, 54, t, d, BLUE)
    f.line([(97, 203), (97, 222)])
    diamond(f, 22, 223, 150, 52, "Cả 7 job đạt?")
    f.line([(172, 249), (211, 249)]); f.label(191, 242, "Có", bg=False)
    diamond(f, 212, 223, 150, 52, "Push lên main?")
    f.line([(362, 249), (401, 249)]); f.label(381, 242, "Có", bg=False)
    f.box(402, 222, 160, 54, "publish-images", ["Đẩy image đã quét", "lên GHCR"], GREEN)
    for x, t, d, c in ((22, "Dừng", "Không phát hành", RED), (212, "Kết thúc", "Chỉ kiểm tra", GREY)):
        f.line([(x + 75, 275), (x + 75, 296)]); f.label(x + 83, 289, "Không", anchor="start", bg=False)
        f.box(x, 297, 150, 39, t, [d], c)

    # Workflow 2, tự chạy khi Quality thành công
    f.group(2, 377, 581, 178, "2. Workflow Deploy staging", (PANEL, "#2E7D4F"), tx=92)
    f.line([(482, 276), (482, 360), (81, 360), (81, 408)])
    f.label(282, 364, "Quality thành công, tự kích hoạt")
    y, h, m, y2 = 409, 54, 436, 496
    f.box(22, y, 118, h, "Kéo image", ["Theo tag commit,", "qua SSH"], BLUE)
    f.line([(140, m), (159, m)])
    f.box(160, y, 112, h, "Migration", ["Cập nhật schema"], BLUE)
    f.line([(272, m), (313, m)]); f.label(292, m - 7, "Đạt", bg=False)
    f.box(314, y, 112, h, "Thay container", ["backend,", "frontend"], BLUE)
    f.line([(426, m), (447, m)])
    f.box(448, y, 124, h, "Kiểm tra", ["/api/health"], BLUE)
    f.line([(81, y2), (81, y + h + 1)])
    f.box(22, y2, 118, 53, "Chạy tay", ["Chọn tag đã", "đạt Quality"], PURPLE)
    f.line([(216, y + h), (216, y2 - 1)]); f.label(224, 483, "Lỗi", anchor="start", bg=False)
    f.box(154, y2, 124, 53, "Dừng, báo lỗi", ["Ứng dụng giữ", "bản đang chạy"], RED)
    f.line([(474, y + h), (474, 479), (363, 479), (363, y2 - 1)]); f.label(418, 475, "Lỗi", bg=False)
    f.box(292, y2, 142, 53, "Báo lỗi", ["Khôi phục image", "trước đó, nếu có"], RED)
    f.line([(518, y + h), (518, y2 - 1)]); f.label(526, 483, "Đạt", anchor="start", bg=False)
    f.box(448, y2, 124, 53, "Hoàn tất", ["Ghi tag hiện tại"], GREEN)

    f.rect(2, 562, 581, 26, ("#FFFBEB", "#B8651B"), 4, 1.2)
    f.text(12, 579, "Rollback thủ công:", 12, True, "start", "#B8651B")
    f.text(126, 579, "chạy tay workflow 2, đưa image về tag trước, giữ nguyên schema", 12, anchor="start", maxw=450)
    return f


if __name__ == "__main__":
    pipeline().render()

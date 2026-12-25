# Giải trình lịch sử Git, Số liệu đối chiếu và Bản sao kho cũ — FocusFlow

- **Kho mã nguồn chính:** `https://github.com/Coffat/FocusFlow`
- **Nhóm thực hiện:** Vũ Toàn Thắng (`Coffat`, 23110329) — Phan Đình Duẩn (`Dinh-Duan`, 23110192)
- **Thời điểm chốt số liệu đối chiếu:** `24/12/2026` (commit `HEAD` trên `origin/main`: `15c02fc8`, gồm 69 PR với 65 PR đã gộp, 0 đang mở, kèm 2 commit tích hợp tính năng thích ứng mới nhất sau PR `#69` là `31f64f87` và `15c02fc8`)

---

## 1. Số liệu thật trên GitHub (`Coffat/FocusFlow`)

| Chỉ số | Số liệu thật | Chi tiết đối chiếu |
|---|---|---|
| **Tổng commit trên nhánh `main`** | **149 commits** | **119** commit thường (non-merge) + **30** commit merge; liên tục **13/13 tuần** (`29/09/2026 – 24/12/2026`, `2026-W40..W52`) |
| **Tỉ lệ commit thật — Vũ Toàn Thắng (`Coffat`)** | **112 / 149 (75,2%)** | **102 / 119** commit thường (**85,7%**) + **10 / 30** commit merge (**33,3%**) |
| **Tỉ lệ commit thật — Phan Đình Duẩn (`Dinh-Duan`)** | **37 / 149 (24,8%)** | **17 / 119** commit thường (**14,3%**) + **20 / 30** commit merge (**66,7%**) |
| **Tổng số Pull Request** | **69 PR** | **65** đã gộp (Merged), **4** đóng không gộp (`#9, #10, #14, #57`), **0** đang mở. Theo tác giả: `Coffat` **58 PR** (54 đã gộp, 4 đóng), `Dinh-Duan` **11 PR** (11 đã gộp); kèm 2 commit tích hợp tính năng thích ứng sau PR `#69` (`31f64f87`, `15c02fc8`) |
| **Số PR có GitHub Review chính thức (`APPROVED`, reviewer ≠ author)** | **15 / 65 PR đã gộp (23,1%)** | Gồm các PR `#15–#28` và `#37` |
| **Số PR có review hoặc gộp chéo từ thành viên còn lại** | **33 / 65 PR đã gộp (50,8%)** | Bao gồm 15 PR có GitHub Review chính thức và các PR được thành viên còn lại trực tiếp thực hiện merge commit |
| **Phân loại Conventional Commits (trên 119 commit thường)** | 111 chuẩn / 8 khác | `feat` 34, `docs` 23, `fix` 17, `test` 12, `chore` 11, `style` 8, `refactor` 4, `perf` 1, `ci` 1, khác 8 (`refine` 1, `docs,scripts` 1, 6 tiêu đề PR `#53, #54, #56, #65, #66, #69`) |

> **Giải thích sự khác biệt giữa tỉ lệ commit code và tỉ lệ đóng góp tổng thể 50% / 50%:** Tỉ lệ phân công 50%/50% trong Bảng 1.11 tính trên toàn bộ khối lượng dự án (khảo sát 39 sinh viên, đặc tả 51 Use Cases, sơ đồ UML v4, 15 báo cáo tiến độ tuần, 5 tài liệu tuân thủ PDPL, điều phối UAT `n = 10`, biên tập hồ sơ và lập trình). Nhiều đầu việc tài liệu, khảo sát và UAT của Phan Đình Duẩn được gộp theo từng đợt bàn giao nên số lượng commit ít hơn số commit chỉnh sửa mã nguồn chi tiết của Vũ Toàn Thắng.

---

## 2. Lý do và ngày dựng lại lịch sử Git

Trong quá trình phát triển dự án, nhánh `main` có **2 mốc dựng lại lịch sử** được ghi nhận minh bạch như sau:

1. **Lần 1 — Ngày `03/12/2026` (mốc `PR #15`, tách khỏi chuỗi `PR #1–#13`):**
   - **Lý do kỹ thuật:** Trong giai đoạn đầu phát triển nhanh (tháng 11/2026, chuỗi `PR #1–#13`), lịch sử `main` còn lẫn nhiều commit thử nghiệm/WIP, cấu trúc thư mục chưa phân tách rạch ròi theo kiến trúc Context-First Modular Monolith, và ở đợt quét bảo mật đầu tiên (`gitleaks`, ghi nhận trong `TC2.4`) phát hiện **15 cảnh báo chuỗi giống khóa API (`generic-api-key`)** trong lịch sử commit cũ. Nhóm dựng lại nhánh `main` sạch theo cấu trúc module và quy ước Conventional Commits (`PR #15–#28`), bảo đảm toàn bộ lịch sử nhánh chính mới đạt `0` cảnh báo `gitleaks`.
2. **Lần 2 — Ngày `22/12/2026` (mốc sau `PR #53`, giữa `backup/main-rewrite` và `backup/main-target`):**
   - **Lý do kỹ thuật:** Trước giai đoạn đóng gói nộp bài cuối kỳ (đồng bộ bản vá `CVE-2026-150312` của `pypdf 7.0.1`, dữ liệu khảo sát thật và sơ đồ UML v4), nhóm thử nén gọn lại lịch sử `main` (`backup/main-rewrite`, 88 commits), nhưng nhận thấy việc rút gọn làm lệch chuỗi tích hợp với các PR đang theo dõi. Nhóm quyết định giữ nhánh tích hợp đầy đủ (`backup/main-target`, 139 commits) làm `main` và tiếp tục gộp tuần tự bình thường qua PR (`#54–#69`) mà không viết lại lịch sử thêm.

---

## 3. Bản sao kho cũ và hướng dẫn kiểm chứng

Toàn bộ các mốc lịch sử trước khi dựng lại đã được đóng gói nguyên vẹn vào tệp **`FocusFlow-legacy-history.bundle`** (nộp kèm thư mục minh chứng ngoài GitHub do kích thước `189 MB` vượt giới hạn `100 MB/tệp` của GitHub).

| Nhánh lưu trong bundle | Commit đỉnh (SHA) | Số commit | Phạm vi lịch sử lưu giữ |
|---|---:|---:|---|
| `legacy-pr1-to-pr13` | `8367d916` | Toàn bộ chuỗi đời 1 | Lịch sử gốc từ khởi tạo đến hết `PR #13` (`30/11/2026`, trước lần dựng lại `03/12/2026`) |
| `legacy-pr15-to-pr53` | `0dcb406c` | Toàn bộ chuỗi đời 2 | Lịch sử liền mạch từ `PR #15` (`03/12/2026`) đến hết `PR #53` (`21/12/2026`) |
| `backup-main-rewrite` | `a80a0175` | 88 | Bản nén gọn thử nghiệm ngày `22/12/2026` (`22:35 +0700`) |
| `backup-main-target` | `2b300bad` | 139 | Bản tích hợp đầy đủ ngày `22/12/2026` (`22:49 +0700`, ngay trước `PR #62`) |

### Lệnh kiểm chứng độc lập cho Giảng viên
```bash
# 1. Xác minh tính toàn vẹn của tệp bản sao kho cũ
git bundle verify FocusFlow-legacy-history.bundle

# 2. Tạo bản clone đọc trực tiếp toàn bộ 4 nhánh lịch sử cũ
git clone FocusFlow-legacy-history.bundle FocusFlow-legacy-inspect
cd FocusFlow-legacy-inspect
git branch -a

# 3. Xem lịch sử từng mốc cũ
git log --oneline origin/legacy-pr1-to-pr13
git log --oneline origin/legacy-pr15-to-pr53
```

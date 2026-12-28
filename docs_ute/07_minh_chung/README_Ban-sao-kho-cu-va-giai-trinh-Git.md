# Giải trình lịch sử Git, Số liệu đối chiếu và Bản sao kho cũ — FocusFlow

- **Kho mã nguồn chính:** `https://github.com/Coffat/FocusFlow`
- **Nhóm thực hiện:** Vũ Toàn Thắng (`Coffat`, 23110329) — Phan Đình Duẩn (`Dinh-Duan`, 23110192)
- **Thời điểm chốt số liệu đối chiếu:** `25/12/2026` (commit `HEAD` trên `origin/main`: `46b73c31`, gồm 76 PR với 72 đã gộp, 4 đóng không gộp, 0 đang mở)

---

## 1. Số liệu thật trên GitHub (`Coffat/FocusFlow`)

| Chỉ số | Số liệu thật | Chi tiết đối chiếu |
|---|---|---|
| **Tổng commit trên nhánh `main`** | **151 commits** | **121** commit thường (non-merge) + **30** commit merge; liên tục **13/13 tuần** (`29/09/2026 – 25/12/2026`, `2026-W40..W52`) |
| **Tỉ lệ commit thật — Vũ Toàn Thắng (`Coffat`)** | **113 / 151 (74,8%)** | **103 / 121** commit thường (**85,1%**) + **10 / 30** commit merge (**33,3%**) |
| **Tỉ lệ commit thật — Phan Đình Duẩn (`Dinh-Duan`)** | **38 / 151 (25,2%)** | **18 / 121** commit thường (**14,9%**) + **20 / 30** commit merge (**66,7%**) |
| **Tổng số Pull Request** | **76 PR** | **72** đã gộp (Merged), **4** đóng không gộp (`#9, #10, #14, #57`), **0** đang mở. Theo tác giả: `Coffat` **64 PR** (60 đã gộp, 4 đóng), `Dinh-Duan` **12 PR** (12 đã gộp) |
| **Số PR có GitHub Review chính thức (`APPROVED`, reviewer ≠ author)** | **15 / 72 PR đã gộp (20,8%)** | Gồm các PR `#15–#28` và `#37` |
| **Số PR có review hoặc gộp chéo từ thành viên còn lại** | **34 / 72 PR đã gộp (47,2%)** | Bao gồm 15 PR có GitHub Review chính thức và các PR được thành viên còn lại trực tiếp thực hiện merge commit |
| **Phân loại Conventional Commits (trên 121 commit thường)** | 112 chuẩn / 9 khác | `feat` 34, `docs` 24, `fix` 17, `test` 12, `chore` 11, `style` 8, `refactor` 4, `perf` 1, `ci` 1, khác 9 (`refine` 1, `docs,scripts` 1, 7 tiêu đề PR `#53, #54, #56, #65, #66, #69, #70`) |

> **Giải thích sự khác biệt giữa tỉ lệ commit code và tỉ lệ đóng góp tổng thể 50% / 50%:** Tỉ lệ phân công 50%/50% trong Bảng 1.11 tính trên toàn bộ khối lượng dự án (khảo sát 39 sinh viên, đặc tả 51 Use Cases, sơ đồ UML v4, 15 báo cáo tiến độ tuần, 5 tài liệu tuân thủ PDPL, điều phối UAT `n = 10`, biên tập hồ sơ và lập trình). Nhiều đầu việc tài liệu, khảo sát và UAT của Phan Đình Duẩn được gộp theo từng đợt bàn giao nên số lượng commit ít hơn số commit chỉnh sửa mã nguồn chi tiết của Vũ Toàn Thắng.

---

## 2. Lý do và ngày dựng lại lịch sử Git

Trong quá trình phát triển dự án, nhánh `main` có **2 mốc dựng lại lịch sử** được ghi nhận minh bạch như sau:

1. **Lần 1 — Ngày `03/12/2026` (mốc `PR #15`, tách khỏi chuỗi `PR #1–#13`):**
   - **Lý do kỹ thuật:** Trong giai đoạn đầu phát triển nhanh (tháng 11/2026, chuỗi `PR #1–#13`), lịch sử `main` còn lẫn nhiều commit thử nghiệm/WIP, cấu trúc thư mục chưa phân tách rạch ròi theo kiến trúc Context-First Modular Monolith, và ở đợt quét bảo mật đầu tiên (`gitleaks`, ghi nhận trong `TC2.4`) phát hiện **15 cảnh báo chuỗi giống khóa API (`generic-api-key`)** trong lịch sử commit cũ. Nhóm dựng lại nhánh `main` sạch theo cấu trúc module và quy ước Conventional Commits (`PR #15–#28`), bảo đảm toàn bộ lịch sử nhánh chính mới đạt `0` cảnh báo `gitleaks`.
2. **Lần 2 — Ngày `22–23/12/2026` (mốc sau `PR #60`, giữa `backup/main-rewrite` và `backup/main-target`):**
   - **Lý do kỹ thuật:** Trước giai đoạn đóng gói nộp bài cuối kỳ (đồng bộ bản vá `CVE-2026-150312` của `pypdf`, dữ liệu khảo sát thật và sơ đồ UML), nhóm thử nén gọn lại lịch sử `main` (`backup/main-rewrite`, 88 commits), nhưng nhận thấy việc rút gọn làm lệch chuỗi tích hợp với các PR đang theo dõi. Ngày `23/12/2026`, nhóm khôi phục `main` về lịch sử đầy đủ 138 commits tại `PR #60` (`b729db84`), gộp `PR #61` rồi cập nhật lại chính commit này một lần (`6cd7fe4f`, 139 commits). Từ `PR #62` đến `PR #76`, `main` chỉ nhận thay đổi qua Pull Request, không có thêm lần ghi đè lịch sử nào.

---

## 3. Bản sao kho cũ và hướng dẫn kiểm chứng

Toàn bộ các mốc lịch sử trước khi dựng lại đã được đóng gói nguyên vẹn vào tệp **`FocusFlow-legacy-history.bundle`** (đặt cùng thư mục với tệp README này, không đưa lên GitHub do kích thước `189 MB` vượt giới hạn `100 MB/tệp` của GitHub).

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

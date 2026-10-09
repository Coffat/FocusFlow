# Kế hoạch hoàn thiện FocusFlow trước bảo vệ (thực hiện ngay)

Nguyên tắc: 0 bảng DB mới, 0 migration mới; tái dùng luồng ScheduleProposal/Outbox/Admin có sẵn; mọi thay đổi đi qua **branch + PR thật, 1 người viết, 1 người review chéo** (GitHub tự ghi thời gian thật). Không sửa tác giả/ngày của commit cũ, không tạo commit/PR hồi tố.

## Phân công (theo WBS Excel)
- **Thắng:** thuật toán/planning (Reset Ritual, What-if), bảo mật, hiệu năng, secret, SUS/KPI.
- **Duẩn:** execution/session, account (Admin, Quota, GDPR), WebCal, A11y, staging Docker.
- Review chéo: người không viết PR là người approve.

## Lịch và PR
| Ngày | PR | Nội dung | Viết | Review |
|---|---|---|---|---|
| 03–04/12 | chore/repo-hygiene | Xử lý 76 file đang thay đổi, xoá file dư (danh sách dưới), commit các file tài liệu đã soạn, làm sạch chuỗi secret trong 5 file đang tracked | Thắng | Duẩn |
| 03–04/12 | fix/ci-green | `@defer` spec FE, test `public_api` factories, coverage BE ≥ 95% | Duẩn | Thắng |
| 04/12 | fix/w4-bugs | BUG-W4-01..05 (test tái hiện trước, sửa sau), `tasks.py` về Use Case | Thắng | Duẩn |
| 04–05/12 | feat/micro-stepping | `MockLLMAdapter` dùng cho `LLM_PROVIDER=mock`, 2 endpoint preview/apply, nút FE | Duẩn | Thắng |
| 05/12 | feat/gdpr-delete | `POST /account/delete`, ẩn danh PII, outbox archive roadmap, FE | Duẩn | Thắng |
| 05–06/12 | feat/reset-ritual | `reset_ritual_count`, `POST_FAILURE_RESET`, endpoint + modal | Thắng | Duẩn |
| 06/12 | feat/what-if | `WHAT_IF_SIMULATION`, endpoint, mục "Mô phỏng thử" | Thắng | Duẩn |
| 06–07/12 | feat/admin-users | Admin list/lock/tier/quota + panel FE | Duẩn | Thắng |
| 07/12 | docs/sync | schema.sql từ Alembic head thực tế (0017), SRS/UC cập nhật 5 tính năng, mục "Giới hạn & tính tái lập" (nêu rõ biểu giá $0.75/$3.75 khác báo cáo exp_15..18) | Thắng | Duẩn |
| 07–08/12 | chore/staging | Docker Compose staging chạy local, smoke test, UAT trên staging | Duẩn | Thắng |
| 08–09/12 | — | Tổng duyệt, slide, video demo, Gemini chính thức chỉ cho UAT + 1 lần benchmark | cả hai | |

Cắt so với plan cũ: VPS/Caddy/Sentry, jscpd ≤ 3%, script verify_docs_sync (làm nếu còn giờ).

## Mỗi tính năng (tóm tắt kỹ thuật)
- **Micro-stepping:** preview không ghi DB; apply trong 1 UoW, task cha `cancel()`, task con có `parent_task_id`, nối DAG, `DagCycleValidator`.
- **GDPR delete:** xác nhận mật khẩu, chặn Admin tự xoá, `is_locked=True` + email ẩn danh, giữ `payment_transactions`, revoke token.
- **Reset Ritual:** 3 strategy, tái dùng `_build_reoptimized_draft_proposal`, tăng `reset_ritual_count` khi apply.
- **What-if:** solver tất định, không tốn quota, trả proposal DRAFT + `diff_summary`.
- **Admin users:** không tự khoá, không khoá Admin khác, `monthly_limit >= used + reserved`, audit log không PII.
- Sau mỗi PR backend: `scripts/check-api-contract.sh` rồi `npm run api:gen`.

## Dọn file (đề xuất, chờ bạn xác nhận từng nhóm trước khi xoá)
- `scratch/`, `outputs/`, `artifacts/docx_build/`, `artifacts/docx_output/`, mọi `.DS_Store`, `scripts/grant_unlimited_quota.py`, `.agents/rules/rule.md`.
- Thêm vào `.gitignore`: `scratch/`, `outputs/`, `artifacts/`, `.DS_Store`.
- Tài liệu trùng (database-schema-design.md, .puml/.drawio trùng, thư mục audit cũ): chỉ xoá sau khi SRS/schema đã đồng bộ.

## Git: xử lý secret (không giả lập lịch sử)
1. Thu hồi khoá trên Google Cloud Console, chụp màn hình.
2. Xoá chuỗi secret khỏi 5 file đang tracked, commit qua PR.
3. Backup mirror, rồi `git filter-repo --replace-text` chỉ thay chuỗi secret (giữ tác giả, ngày, nội dung).
4. `gitleaks detect --log-opts="--all"` phải sạch.
5. `git push --force` chỉ sau khi bạn đồng ý rõ ràng; báo Duẩn clone lại repo.
6. Từ đây: branch `feat/*` `fix/*` `docs/*` → PR → review chéo → squash merge.

## Việc cần người thật
Chữ ký GVHD, UAT ≥ 10 người, tiểu luận, slide/vấn đáp, thu hồi khoá trên Google Cloud.

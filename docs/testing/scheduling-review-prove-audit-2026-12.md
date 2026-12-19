# Báo cáo Kiểm tra & Đối chiếu SRS: Domino Shift, Gián đoạn, Dời/Tối ưu lịch, Review & Prove Mode

- **Ngày kiểm tra**: 2026-12-16
- **Chế độ kiểm tra**: Audit-only (không chỉnh sửa mã nguồn ứng dụng; dựng stack E2E cô lập + kiểm thử đơn vị/tích hợp + đối chiếu mã nguồn với `docs/srs/srs-v1.3.md` & `docs/srs/proposals/2026-12-srs-v1.4-outcome-loop.md`)
- **Thư mục ảnh minh chứng**: [`docs/testing/evidence/audit-2026-12/`](evidence/audit-2026-12/) (16 ảnh chụp UI thật ở độ phân giải `1280×800`)

---

## 1. Tóm tắt điều hành (Executive Summary)

| Hạng mục kiểm tra | Phạm vi SRS / Proposal | Trạng thái tổng thể | Điểm nổi bật & Vấn đề chính |
|---|---|---|---|
| **1. Thuật toán Domino Shift** | `UC-22`, `BUSR-07`, `FR-PAUSE-001/002`, Proposal v1.4 | **Đạt lõi thuật toán, có lỗi UI/Bypass** | Bảo toàn thứ tự tương đối, khóa ngày trước pause & task `is_protected`, phát hiện chu trình DAG, xác nhận Soft Overflow `409`, không tăng `reschedule_count`. Tuy nhiên **tab Lịch sử hiển thị nhầm Tạm dừng thành "Tiếp tục"**, `PATCH /roadmaps/{id}` bỏ qua Domino Shift, và 3 action deadline overrun ở SRS v1.3 chưa tồn tại (đã chuyển theo v1.4). |
| **2. Xử lý gián đoạn phiên học** | `UC-14`, `UC-15`, `UC-16`, `BUSR-09`, `OS-01`, `OS-07`, `FR-SESSION-001..003` | **Cần khắc phục 2 bug High** | Timer theo mốc `Date.now()`, Focus Shield, Heartbeat 60s chịu lỗi offline, sweeper >5 phút và `pending_takeaway` + `TakeawayGuard` hoạt động. Nhưng **tạm dừng >5 phút bị sweeper đóng nhầm thành abandoned**, **sweeper & `resolve_pending_takeaway` vi phạm OS-01 cho phiên MVS**, thiếu Outbox event khi cứu phiên, chưa hết hạn 24h, và banner Focus Shield bị lỗi tương phản chữ ở nền tối. |
| **3. Dời lịch & Tối ưu lịch** | `UC-08`, `UC-11..13`, `UC-23..25`, `BUSR-02..06`, `FR-TASK-002`, `FR-ADAPT-001..003` | **Đạt phần tất định, lệch lớn ở UC-23** | `Task.reschedule`, `STALLED >= 3` (3 phương án can thiệp), Overdue Sweeper không sửa `scheduled_date`, `SpatioTemporalRuleEngine` (Hard Ceiling vs Soft Overflow `≤30p`), và `SCHEDULE_ONLY_REOPTIMIZE` (0 AI credit, DRAFT trước khi Apply) đều chuẩn. Tuy nhiên **UC-23 `InitiateOverdueRecoveryUseCase` không gọi LLM/quota, không kiểm precondition, và khi Apply lại reset `reschedule_count = 0` mà không trừ ngân sách tuần**. |
| **4. Vòng lặp Review (Tuần / Tháng / Ôn tập)** | `UC-20`, `UC-21`, `BUSR-12`, `FR-REPORT-001..003`, Proposal v1.4 | **Đạt logic phân tích, có lỗi transaction ở Revision** | `WeeklyReview` + reset ngân sách dời lịch tuần qua Outbox, bộ lọc chống khen ngược xu hướng (`contradicts_trend`), `MonthlyReview` và Leitner `(1, 3, 7, 14, 30)` ngày + `REVISION_INSERT` 20 phút chạy tốt. Tuy nhiên **`IncrementalRevisionApplier.apply` không chặn bản nháp `DISCARDED`, thiếu `async with self._uow:` / `FOR UPDATE` / `ScheduleChangeLog`**, và nút `"Cập nhật đánh giá tháng"` trả về bản cũ. |
| **5. Chấm điểm Prove Mode** | `UC-19`, `UC-20`, Proposal v1.4 | **Đạt chuẩn rất tốt** | Tách 3 vai trò `CONCEPTUAL` (40) / `EXAMPLE` (30) / `APPLICATION` (30), ngưỡng đậu `≥ 70` và mỗi vai trò `≥ 40%`, cap `25%` khi lạc đề, tối thiểu `15` ký tự, cooldown `24h`, cập nhật `MasteryPolicy` và gắn cờ `FLAGGED_SHALLOW` cho `StudyNote` hoạt động chặt chẽ; fail-closed `503` khi AI chấm điểm gián đoạn. |

### Kết quả chạy kiểm thử tự động

| Bộ kiểm thử | Lệnh / Phạm vi | Kết quả |
|---|---|---|
| **Backend Static Gates** | `ruff check .`, `ruff format --check .`, `mypy --strict src` (389 files), `lint-imports` (5 contracts) | **PASS** (Exit 0, 0 broken contracts) |
| **Backend Unit & AI Evals** | `tests/unit/evaluation/`, `execution/`, `planning/`, `test_mastery_policy.py`, `tests/ai_evals/` | **1017 passed, 0 failed, 0 skipped** (69.56s) |
| **Backend Postgres Integration (Targeted)** | 9 file integration test cho Prove Mode, Periodic Review, Quota, Pause Records, Planning Safety, Reoptimize, Revision, Execution E2E | **22 passed, 0 failed, 0 skipped** (12.02s) |
| **Frontend Static & Vitest** | `pnpm exec ng lint` & `ng test --watch=false` (chạy bằng `node@24`; `node@26` mặc định lỗi `libllhttp.9.4.dylib`) | **PASS — 132 test files, 982 passed, 0 failed** (6.49s) |
| **Playwright E2E có sẵn (trên stack cô lập + stub LLM)** | `data-consistency.spec.ts` (10/10), `study-session-integrity.spec.ts` (1/1), `prove-webcal-admin.spec.ts` (1/3) | **12/14 passed, 2 failed** (`FE-FUNC-01` & `FE-MOCK-02`, chi tiết mục 7) |
| **Kiểm thử Live LLM (`backend/.env`, `LLM_BASE_URL` rỗng)** | `generate-jobs` & `submit` Prove Mode, Weekly/Monthly Review | **Fail-closed đúng thiết kế** (`503 AI_GRADING_UNAVAILABLE` cho chấm điểm; fallback tất định `202` cho sinh câu hỏi & review khi thiếu `LLM_BASE_URL` cho gateway cobhub) |

---

## 2. Bảng tổng hợp lỗi & sai lệch (Findings Ledger)

| Mã | Mức độ | Nhóm | Mô tả vấn đề | Vị trí mã nguồn |
|---|---|---|---|---|
| **F-01** | **High** | Dời / Tối ưu lịch | `InitiateOverdueRecoveryUseCase` (UC-23 / `AI_RECOVERY`) không gọi LLM hay trừ AI quota, không kiểm tra điều kiện `reschedule_count < 3` / ngân sách tuần, và khi Apply thì `sync_official_schedule_tasks` tạo lại task với `reschedule_count = 0` mà không trừ `weekly_reschedule_used`. | [`proposal_management_use_cases.py#L2624-L2718`](../../backend/src/planning/application/use_cases/proposal_management_use_cases.py#L2624-L2718), [`schedule_sync_adapter.py#L286`](../../backend/src/execution/infrastructure/adapters/schedule_sync_adapter.py#L286) |
| **F-02** | **High** | Gián đoạn | Tạm dừng phiên học trên Workspace dừng gửi heartbeat (`!this.isRunning()`), khiến `sweep_abandoned_study_sessions` tự động đóng phiên đang `PAUSED` sau 5 phút; người học bấm Tiếp tục/Hoàn tất sau đó bị lỗi `409 INVALID_SESSION_STATE`. | [`workspace-session.service.ts#L926`](../../frontend/src/app/core/services/workspace-session.service.ts#L926), [`tasks.py#L69-L111`](../../backend/src/execution/presentation/tasks.py#L69-L111) |
| **F-03** | **High** | Gián đoạn | Sweeper & `StudySession.resolve_pending_takeaway` vi phạm chuẩn `OS-01` cho MVS: (1) Sweeper gắn `PARTIAL_COMPLETED` cho phiên MVS `>= 10p` dù chưa có Key Takeaway; (2) điều kiện `>= 50% planned_minutes` không lọc `session_mode == "STANDARD"` nên MVS `5/10p` cũng bị tính `PARTIAL_COMPLETED`; (3) `ResolvePendingTakeawayUseCase` không phát `StudySessionCompletedEvent` nên SRL profile không được cập nhật. | [`tasks.py#L95-L103`](../../backend/src/execution/presentation/tasks.py#L95-L103), [`study_session.py#L514-L518`](../../backend/src/execution/domain/models/study_session.py#L514-L518), [`session_use_cases.py#L681-L685`](../../backend/src/execution/application/use_cases/session_use_cases.py#L681-L685) |
| **F-04** | **High** | Review / Ôn tập | `IncrementalRevisionApplier.apply` chỉ chặn `APPLIED`, **không từ chối `DISCARDED`**; cả `ProposeRevisionBlockUseCase` và `IncrementalRevisionApplier.apply` đều không bọc `async with self._uow:` / khóa `FOR UPDATE`, và không ghi `ScheduleChangeLog`. | [`revision_use_cases.py#L183-L196`](../../backend/src/planning/application/use_cases/revision_use_cases.py#L183-L196), [`revision_use_cases.py#L322-L419`](../../backend/src/planning/application/use_cases/revision_use_cases.py#L322-L419) |
| **F-05** | **Medium** | Domino Shift | **Lịch sử thay đổi lịch gán nhầm nhãn Tạm dừng thành "Tiếp tục (Tự động điều chỉnh lịch)"** do `PauseRoadmapUseCase` lưu `trigger_type="DOMINO_SHIFT"` và `action="ROADMAP_PAUSED"` trong `diff_payload`, trong khi repository & FE map `DOMINO_SHIFT` thành nhãn Resume. *(Đã tái hiện trên UI — xem ảnh 02).* | [`roadmap_management_use_cases.py#L465-L476`](../../backend/src/planning/application/use_cases/roadmap_management_use_cases.py#L465-L476), [`schedule_change_history_repository.py#L118-L124`](../../backend/src/planning/infrastructure/repositories/schedule_change_history_repository.py#L118-L124), [`schedule.model.ts#L264-L268`](../../frontend/src/app/features/schedule/models/schedule.model.ts#L264-L268) |
| **F-06** | **Medium** | Domino Shift | `PATCH /api/v1/roadmaps/{roadmap_id}` (`UpdateRoadmapUseCase`) cho phép đổi `status` sang `PAUSED`/`ACTIVE` trực tiếp mà không kiểm tra phiên học đang chạy, không chạy Domino Shift, không cập nhật `PauseRecord`, không ghi `ScheduleChangeLog`. | [`planning_schemas.py#L166-L171`](../../backend/src/planning/presentation/schemas/planning_schemas.py#L166-L171), [`roadmap_management_use_cases.py#L208-L232`](../../backend/src/planning/application/use_cases/roadmap_management_use_cases.py#L208-L232) |
| **F-07** | **Medium** | Gián đoạn (UI) | Banner cảnh báo Focus Shield (`[data-testid="focus-return-banner"]`) bị lỗi tương phản ở nền tối Workspace: `text-amber-950` đè lên `text-amber-100` trên nền `bg-amber-950/80` khiến chữ gần như tàng hình. *(Đã tái hiện — xem ảnh 05).* | [`workspace.component.ts#L222-L247`](../../frontend/src/app/features/workspace/workspace.component.ts#L222-L247) |
| **F-08** | **Medium** | Gián đoạn | Chưa cài đặt giới hạn **24 giờ** cho `pending_takeaway` theo `UC-16`/`OS-01`; phiên treo chặn tạo phiên mới vô thời hạn. Ngoài ra FE modal Early Stop bắt buộc nhập Takeaway hợp lệ dù BE cho phép `early_stop=True` không cần takeaway. | [`sqlalchemy_study_session_repository.py#L132-L145`](../../backend/src/execution/infrastructure/repositories/sqlalchemy_study_session_repository.py#L132-L145), [`workspace-finalize-modal.component.ts#L314-L318`](../../frontend/src/app/features/workspace/ui/workspace-finalize-modal.component.ts#L314-L318) |
| **F-09** | **Medium** | Tối ưu lịch | Khi người học đổi Availability (`HandleAvailabilityUpdatedEventUseCase`), hệ thống đánh dấu drift và hủy bản nháp cũ nhưng **chưa tự sinh bản nháp `SCHEDULE_ONLY_REOPTIMIZE` mới** như mô tả sự kiện tự thích ứng (người học phải tự bấm nút). | [`availability_outbox_consumer.py#L74-L111`](../../backend/src/planning/application/use_cases/availability_outbox_consumer.py#L74-L111) |
| **F-10** | **Medium** | Review | Nút `"Cập nhật đánh giá tháng"` trên UI gọi `POST /monthly-reviews/generate-jobs`, nhưng `GenerateMonthlyReviewUseCase` kiểm tra tồn tại kỳ hiện tại và trả nguyên bản cũ (no-op). | [`analytics-monthly-review-card.component.ts#L38`](../../frontend/src/app/features/analytics/ui/analytics-monthly-review-card.component.ts#L38), [`periodic_review.py#L348-L359`](../../backend/src/evaluation/application/use_cases/periodic_review.py#L348-L359) |
| **F-11** | **Medium** | Prove Mode (E2E) | `prove-webcal-admin.spec.ts` (`FE-FUNC-01`) fail trên UI vì khi hoàn thành task duy nhất của roadmap, roadmap tự chuyển sang `COMPLETED` khiến `isReadOnlyRoadmap()` ẩn nút `open-prove-mode-btn` ở tab `Lịch học`. | [`roadmap-page.component.html#L2110`](../../frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html#L2110), [`prove-webcal-admin.spec.ts`](../../frontend/e2e/prove-webcal-admin.spec.ts) |
| **F-12** | **Gap / Spec** | Domino Shift | 3 hành động xử lý quá hạn ở SRS v1.3 (`EXTEND_DEADLINE`, `COMPRESS_DURATION`, `PUSH_TO_BACKLOG`) không được triển khai; hệ thống hiện dùng cơ chế cảnh báo + 2 nút `"Tối ưu lại lịch (bản nháp)"` và `"Tăng giờ rảnh"` theo Proposal v1.4. | [`domino-outcome-notice.component.ts#L18-L45`](../../frontend/src/app/shared/components/domino-outcome-notice/domino-outcome-notice.component.ts#L18-L45), [`2026-12-srs-v1.4-outcome-loop.md#L12`](../srs/proposals/2026-12-srs-v1.4-outcome-loop.md#L12) |
| **F-13** | **Low** | Tổng hợp nhỏ | (a) `TaskRescheduleDialogComponent` dùng `new Date().toISOString().slice(0, 10)` (ngày UTC) thay vì ngày local; (b) `Pause` form dùng ngày browser thay vì `User.timezone`; (c) `create_weekly_review` fallback `IntegrityError` thiếu `cycle=cycle`; (d) `SubmitMilestoneProofUseCase` tính cooldown `24h` nếu tất cả câu trả lời `< 15` ký tự khi gọi API trực tiếp; (e) `Pause` vs `StartStudySession` có cửa sổ race nhẹ vì `verify_roadmap_writable` không khóa `FOR UPDATE` và không chặn `PAUSED`. | Xem chi tiết trong từng mục bên dưới |

---

## 3. Chi tiết kiểm tra: Thuật toán Domino Shift

### Các bất biến đã xác minh đạt chuẩn
1. **4 chế độ dịch lịch (`PAUSE`, `EARLY_RESUME`, `ON_TIME_RESUME`, `LATE_RESUME`)**:
   - `PauseRoadmapUseCase` ([`roadmap_management_use_cases.py#L436-L448`](../../backend/src/planning/application/use_cases/roadmap_management_use_cases.py#L436-L448)) đặt `anchor_date = pause_end_date + 1` và loại trừ khoảng `[pause_start_date, pause_end_date]`.
   - `ResumeRoadmapUseCase` ([`#L716-L755`](../../backend/src/planning/application/use_cases/roadmap_management_use_cases.py#L716-L755)) phân nhánh chính xác: `today <= pause_end_date` → `EARLY_RESUME` (chỉ chế độ này được phép kéo lịch sớm hơn ngày gốc); `today == pause_end_date + 1` → `ON_TIME_RESUME`; `today > pause_end_date + 1` hoặc thiếu `PauseRecord` → `LATE_RESUME` (cả hai chỉ đẩy tiến tới `max(today, orig_date)`).
2. **Bảo toàn thứ tự tương đối & ràng buộc DAG**:
   - `DominoShiftEngine` ([`domino_shift_engine.py#L644-L674`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L644-L674)) sắp xếp topo bằng thuật toán Kahn + min-heap theo `(orig_date, orig_start_min or -1, sequence_in_task, unit_id)` và cưỡng chế `order_floor` cho các unit không khóa ([`#L765`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L765), [`#L881`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L881)).
   - `_detect_dag_cycle` ([`#L308-L375`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L308-L375)) chặn cả self-loop lẫn multi-node cycle và trả `422 ProposalValidationGateError`.
3. **Bảo vệ task cố định (`is_protected` / trước pause / `IN_PROGRESS`) & Lan truyền hủy ghim**:
   - Task trước `pause_start_date` hoặc `IN_PROGRESS` được giữ nguyên vị trí trong `base_state` và truyền `fixed_pred_bounds` xuống task kế sau ([`#L462-L541`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L462-L541)).
   - Vòng lặp tự thích ứng ([`#L748-L929`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L748-L929)) gỡ ghim (`unpin_due_to_dag`) nếu task cố định vi phạm ràng buộc tiền đề, và dùng `_collect_pinned_transitive_successors` ([`#L378-L396`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L378-L396)) để đẩy đồng bộ các hậu duệ bị ảnh hưởng.
4. **Hard Ceiling vs Soft Overflow (`≤ 30` phút) & Bảo vệ phiên học đang chạy**:
   - Mode A khóa trần cứng `min(quota, daily_workload_cap_minutes)` ([`#L987-L998`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L987-L998)). Mode B chạy Pass 1 (0 tràn) rồi Pass 2 (`0 < overflow ≤ 30p` ở slot cuối cùng của ngày sớm nhất không có task sau đè lên, [`#L1251-L1348`](../../backend/src/evaluation/domain/services/domino_shift_engine.py#L1251-L1348)).
   - `DominoShiftOrchestrator` ([`domino_shift_orchestrator.py#L603-L645`](../../backend/src/planning/application/services/domino_shift_orchestrator.py#L603-L645)) chạy lại `run_tier2_gate` và trả `409 SOFT_OVERFLOW_CONFIRMATION_REQUIRED` nếu chưa có `confirm_soft_overflow=True`.
   - `PauseRoadmapUseCase` chặn pause bằng `409 ACTIVE_STUDY_SESSION_BLOCKS_PAUSE` nếu đang có phiên học `IN_PROGRESS` ([`roadmap_management_use_cases.py#L419-L427`](../../backend/src/planning/application/use_cases/roadmap_management_use_cases.py#L419-L427)).
   - `ExecutionScheduleSyncAdapter.apply_domino_task_schedule_updates` ([`schedule_sync_adapter.py#L374-L415`](../../backend/src/execution/infrastructure/adapters/schedule_sync_adapter.py#L374-L415)) giữ nguyên `reschedule_count` và ghi `counts_toward_budget=False`.

### Ảnh minh chứng Domino Shift

![Drawer Tạm dừng lộ trình](evidence/audit-2026-12/01-domino-pause-drawer.png)
*Ảnh 01 — Drawer `Điều chỉnh thời khóa biểu` (tab `Tạm dừng`) với ngày bắt đầu `16/12/2026`, ngày kết thúc `17/12/2026` và lý do tạm dừng.*

![Bug hiển thị sai nhãn Pause trong Lịch sử](evidence/audit-2026-12/02-domino-pause-history-bug.png)
*Ảnh 02 (**Tái hiện Bug F-05**) — Ngay sau khi tạm dừng `Python Backend Mastery` (nền trái hiện `1 tạm dừng`), tab `Lịch sử` hiển thị hành động là **"Tiếp tục (Tự động điều chỉnh lịch)"** kèm lý do `"Nghỉ ôn thi cuối kỳ 2 ngày"`.*

![Xác nhận Soft Overflow 409 khi Resume](evidence/audit-2026-12/03-domino-soft-overflow-409.png)
*Ảnh 03 — Chặn `409 SOFT_OVERFLOW_CONFIRMATION_REQUIRED` khi tiếp tục lộ trình ở `MODE_B`: hiển thị rõ các nhiệm vụ tràn `+15 phút`, checkbox xác nhận và nút `"Xác nhận nới giờ & Tiếp tục lộ trình"`.*

![Cảnh báo trễ hạn Domino Outcome Notice](evidence/audit-2026-12/04-domino-outcome-notice.png)
*Ảnh 04 — Banner `DominoOutcomeNoticeComponent` cảnh báo `"Python Backend Mastery" sẽ trễ hạn sau khi dời lịch` (dự kiến xong `18/12/2026` so với hạn `17/12/2026`, dư `0.8 giờ`), cung cấp 2 hành động `[Tối ưu lại lịch (bản nháp)]` và `[Tăng giờ rảnh]`.*

---

## 4. Chi tiết kiểm tra: Xử lý gián đoạn phiên học

### Các bất biến đã xác minh đạt chuẩn
- **Độ chính xác đồng hồ & chống gian lận thời gian**: `WorkspaceSessionService` tính thời gian trôi qua từ `Date.now() - startedAt - currentPausedMs` ([`workspace-session.service.ts#L858-L918`](../../frontend/src/app/core/services/workspace-session.service.ts#L858-L918)) và đồng bộ lại khi `visibilitychange`; backend chặn `actual_minutes` trong khoảng `[0, min(1440, elapsed_from_started_at + 5)]` ([`study_session.py#L417-L429`](../../backend/src/execution/domain/models/study_session.py#L417-L429)).
- **MVS (`10–15` phút) & Standard**: Backend kiểm tra `10 <= planned_minutes <= 15` cho MVS ([`session_use_cases.py#L315-L336`](../../backend/src/execution/application/use_cases/session_use_cases.py#L315-L336)); giữ chỉ mục duy nhất `uq_study_sessions_user_active` (`WHERE status = 'IN_PROGRESS'`) chống mở 2 phiên song song ([`session_orm.py#L49-L54`](../../backend/src/execution/infrastructure/orm/session_orm.py#L49-L54)).
- **Heartbeat 60s chịu lỗi mạng & Tự động đóng phiên treo (`> 5m`)**: `sendHeartbeat` không làm sập phiên học khi mất mạng mà đánh dấu `offline`/`error` để người dùng học tiếp ([`workspace-session.service.ts#L595-L623`](../../frontend/src/app/core/services/workspace-session.service.ts#L595-L623)). Sweeper `sweep_abandoned_study_sessions` dùng `FOR UPDATE SKIP LOCKED`, đặt `pending_takeaway = True` và trả task chưa xong về backlog mà **không tăng `reschedule_count`** ([`tasks.py#L54-L176`](../../backend/src/execution/presentation/tasks.py#L54-L176)).
- **`TakeawayGuard`**: Backend kiểm tra đủ 8 điều kiện chất lượng (tối thiểu 30 ký tự, ≤ 5000 ký tự, ≥ 6 từ phân biệt, có chữ cái, không lặp >5 ký tự liên tiếp, ≥ 6 ký tự duy nhất, tỉ lệ đa dạng từ ≥ 0.40, độ trùng lặp token với tiêu đề < 85% — [`takeaway_guard.py#L27-L121`](../../backend/src/execution/domain/services/takeaway_guard.py#L27-L121)).

### Sai lệch đáng lưu ý
- **Bug F-02 (Tạm dừng > 5 phút bị đóng phiên)**: Vì `PAUSED` chỉ tồn tại ở client (`isRunning = false`) và tắt heartbeat, sweeper coi phiên đang tạm dừng là mất kết nối sau 5 phút và đóng phiên ngầm.
- **Bug F-03 (OS-01 cho MVS & thiếu sự kiện Outbox)**: Sweeper xét `actual_minutes >= 10` → `PARTIAL_COMPLETED` khi chưa có Takeaway; và nhánh `>= 0.5 * planned_minutes` ở cả sweeper lẫn `resolve_pending_takeaway` quên lọc `session_mode == "STANDARD"`. Khi cứu phiên qua `ResolvePendingTakeawayUseCase`, hệ thống không phát `StudySessionCompletedEvent`.
- **Chi tiết nhỏ thêm**: Reload trang khi đang dùng tab `Đếm xuôi (Stopwatch)` hoặc đang `Tạm dừng` sẽ khôi phục về Pomodoro và mất `pausedMs` vì backend chưa lưu `timer_mode` và thời lượng pause.

### Ảnh minh chứng Xử lý gián đoạn

![Workspace Focus Shield Banner](evidence/audit-2026-12/05-workspace-focus-shield.png)
*Ảnh 05 (**Tái hiện Bug F-07**) — Phiên học đang chạy (`59:59`, `STANDARD · Đã đồng bộ`) cùng banner Focus Shield ở phía trên; có thể thấy chữ nâu đậm trên nền nâu tối bị mất tương phản nghiêm trọng.*

![Modal Kết thúc sớm phiên học](evidence/audit-2026-12/06-workspace-early-stop-modal.png)
*Ảnh 06 — Modal `Xác nhận Kết thúc sớm phiên học` hiển thị điểm tập trung `92/100`, checkbox xác nhận dừng sớm, bộ đếm `TakeawayGuard` (`0/30 ký tự · 0/6 từ phân biệt`), mức độ tự tin và Daily Check-in.*

![Pending Takeaway chặn phiên học mới](evidence/audit-2026-12/07-workspace-pending-takeaway.png)
*Ảnh 07 — Sau khi giả lập mất heartbeat `> 5` phút và chạy `sweep_abandoned_study_sessions` (`SWEPT: 1`), Workspace khóa không cho mở phiên mới và hiển thị thẻ `CẦN BỔ SUNG GHI CHÚ RÚT RA` (`pending_takeaway`) để người học giải trình trước khi mở khóa.*

---

## 5. Chi tiết kiểm tra: Dời lịch & Tối ưu lại lịch

### Các bất biến đã xác minh đạt chuẩn
- **Dời lịch thủ công & Chống lặp (`STALLED >= 3`)**: `Task.is_overdue` là trạng thái suy dẫn, Overdue Sweeper ghi chú rõ `# INVARIANT: NEVER mutate Task.scheduled_date` ([`tasks.py#L217`](../../backend/src/execution/presentation/tasks.py#L217)). `Task.reschedule` ([`task.py#L189-L231`](../../backend/src/execution/domain/models/task.py#L189-L231)) tăng `reschedule_count` và trừ `weekly_reschedule_used` chỉ khi task đang quá hạn; khi `reschedule_count >= 3` sẽ khóa dời lịch thông thường và ép chọn 1 trong 3 hướng can thiệp.
- **Lập lịch tất định & Cô lập bản nháp**: `SpatioTemporalRuleEngine` ([`spatio_temporal_engine.py#L239-L300`](../../backend/src/planning/domain/services/spatio_temporal_engine.py#L239-L300)) phân loại task không thể tách (`EXPLICIT_DTO` / regex / `THEORY` & `REVIEW`), giữ Hard Ceiling ở Mode A, Soft Overflow `≤ 30p` chỉ ở task cuối ngày ở Mode B, và dùng peak period làm tie-breaker mềm. `ReoptimizeScheduleProposalUseCase` ([`proposal_management_use_cases.py#L2562-L2621`](../../backend/src/planning/application/use_cases/proposal_management_use_cases.py#L2562-L2621)) sinh `ScheduleProposal(DRAFT)` loại `SCHEDULE_ONLY_REOPTIMIZE` tốn **0 lượt AI**, không chạm `OfficialSchedule` cho tới khi người học bấm Áp dụng.

### Lỗ hổng lớn: UC-23 `InitiateOverdueRecoveryUseCase` (F-01)
- Trong [`proposal_management_use_cases.py#L2624-L2718`](../../backend/src/planning/application/use_cases/proposal_management_use_cases.py#L2624-L2718), endpoint phục hồi quá hạn (`AI_RECOVERY`) hiện chạy lại `_build_reoptimized_draft_proposal(..., only_overdue_and_incomplete=True)` bằng engine tất định chứ **không gọi LLM**, **không trừ AI quota**, và **không kiểm tra precondition `reschedule_count < 3` / `weekly_reschedule_used < budget`**. Khi Apply, `sync_official_schedule_tasks` tạo lại task với `reschedule_count = 0` khiến người học có thể dùng `AI_RECOVERY` để vượt rào chống trì hoãn.

### Ảnh minh chứng Dời lịch & Tối ưu lịch

![Dialog Dời lịch thủ công](evidence/audit-2026-12/08-task-reschedule-dialog.png)
*Ảnh 08 — Dialog dời lịch thủ công trên `/tasks` cho phép chọn ngày/giờ mới, tùy chọn nới ≤30 phút cuối ngày hoặc đưa về Hàng chờ.*

![Can thiệp nhiệm vụ Đình trệ 3 lần](evidence/audit-2026-12/09-task-stalled-intervention.png)
*Ảnh 09 — Nhiệm vụ bị đánh dấu `Đình trệ (3)`: nút `Cam kết & Dời lịch` bị khóa cho tới khi tích xác nhận cam kết học lại, đi kèm 2 phương án còn lại là `Đưa vào Hàng chờ` và `Hủy nhiệm vụ`.*

![Bản nháp tối ưu lại lịch 0 lượt AI](evidence/audit-2026-12/10-schedule-reoptimize-and-overdue.png)
*Ảnh 10 — Trang lộ trình mở thẳng tab `Bản nháp` sau khi kích hoạt `Tối ưu lại lịch (0 lượt AI)` từ Drawer điều phối lịch, kèm thông báo xác nhận tạo bản nháp thành công.*

---

## 6. Chi tiết kiểm tra: Vòng lặp Review (Tuần, Tháng, Ôn tập ngắt quãng)

### Các bất biến đã xác minh đạt chuẩn
- **Weekly & Monthly Review**: `review_insights.py` ([`#L47-L267`](../../backend/src/evaluation/domain/services/review_insights.py#L47-L267)) tính xu hướng (`±10%`), phân loại bottleneck theo thứ tự ưu tiên (`NO_PRACTICE` → `OVERDUE` → `LOW_ADHERENCE` → `PENDING_REMEDIATION` → `LOW_MASTERY` → `NONE`), đo `followup_rate_pct` từ cam kết tuần trước, và dùng `contradicts_trend` chặn lời khen nếu xu hướng đang giảm (`DOWN`).
- **Reset ngân sách tuần qua Outbox**: Khi hoàn thành Weekly Review, `WeeklyReviewCompletedEvent` đi qua `outbox_events` → `HandleWeeklyReviewCompletedEventUseCase` đặt `weekly_reschedule_used = 0` ([`weekly_review_outbox_consumer.py#L1-L68`](../../backend/src/planning/application/use_cases/weekly_review_outbox_consumer.py#L1-L68)).
- **Spaced Revision (`Leitner` + `REVISION_INSERT`)**: `MasteryPolicy` ([`mastery_policy.py#L47-L158`](../../backend/src/account/domain/services/mastery_policy.py#L47-L158)) áp dụng chu kỳ `(1, 3, 7, 14, 30)` ngày (`fail = 1` ngày), trộn điểm có trọng số (`min_new_weight = 0.35`). `ProposeRevisionBlockUseCase` tìm khung trống 20 phút trong 14 ngày tới và tạo `DRAFT` `REVISION_INSERT` tách biệt khỏi khóa duy nhất của lịch chính.

### Sai lệch đáng lưu ý
- **Bug F-04 (`IncrementalRevisionApplier.apply`)**: Không từ chối bản nháp đã `DISCARDED`, không mở transaction context `async with self._uow:` / `FOR UPDATE`, và không ghi `ScheduleChangeLog`.
- **Bug F-10 (Nút `"Cập nhật đánh giá tháng"`)**: Trả lại bản đánh giá tháng đã lưu thay vì tái tổng hợp dữ liệu mới trong tháng.

### Ảnh minh chứng Review Loops

![Tab Đánh giá tuần](evidence/audit-2026-12/11-weekly-review-tab.png)
*Ảnh 11 — Tab `Đánh giá tuần` trong Báo cáo học tập sau khi điền 3 câu hỏi phản tư và tạo bản Đánh giá Tuần lưu vào kho lưu trữ.*

![Chi tiết Đánh giá tuần & Card Đánh giá tháng](evidence/audit-2026-12/12-monthly-review-card.png)
*Ảnh 12 — Hiển thị `ĐIỂM MẠNH`, `ĐIỂM NGHẼN`, `ĐỀ XUẤT HÀNH ĐỘNG`, thông báo đã đặt lại ngân sách dời lịch tuần, và thẻ `Đánh giá tháng 12/2026` với nút `Cập nhật đánh giá tháng`.*

![Năng lực học tập & Đề xuất buổi ôn tập 20 phút](evidence/audit-2026-12/13-mastery-due-reviews-revision.png)
*Ảnh 13 — Tab `Năng lực học tập` hiển thị danh sách `Đến hạn ôn tập (2)`, cảnh báo ảo tưởng năng lực (`+64% Lệch tự tin`) và hộp thoại xác nhận chèn buổi ôn tập ngắt quãng 20 phút (`REVISION_INSERT`) chỉ áp dụng khi người học đồng ý.*

---

## 7. Chi tiết kiểm tra: Chấm điểm Prove Mode & Mastery Loop

### Các bất biến đã xác minh đạt chuẩn
1. **Sinh câu hỏi 3 vai trò & Chống lộ đáp án**: `ROLE_MAX_POINTS` cố định ở server: `CONCEPTUAL: 40`, `EXAMPLE: 30`, `APPLICATION: 30` ([`prove_mode_policy.py#L42-L46`](../../backend/src/evaluation/domain/services/prove_mode_policy.py#L42-L46)); `GenerateMilestoneProofUseCase` đóng transaction đọc trước khi gọi LLM, loại bỏ `assessment_focus`/`concept_keys` khỏi payload trả FE, và fallback sang bộ câu hỏi tất định nếu AI gặp sự cố.
2. **Quy tắc chấm điểm do Server sở hữu**:
   - Câu trả lời trống hoặc `< 15` ký tự tự động nhận `0` điểm và **không gửi lên LLM** ([`prove_mode.py#L560-L574`](../../backend/src/evaluation/application/use_cases/prove_mode.py#L560-L574)).
   - Câu trả lời bị đánh dấu không đúng trọng tâm (`not is_addressed`) bị giới hạn trần `25%` điểm tối đa của vai trò đó (`10/40`, `7/30`).
   - Điều kiện đạt chuẩn: `total_score >= 70` **VÀ** tất cả mọi vai trò phải đạt `>= 40%` (`every_role_demonstrated`).
   - Sau mỗi lần trượt, `ProveAttemptPolicy` kích hoạt cooldown **24 giờ** trước khi được kiểm tra lại.
3. **Lan truyền kết quả sang Roadmap, StudyNote & Quota**:
   - `MilestoneProofGradedEvent` qua Outbox cập nhật `milestones.proof_status` (`PROVEN` được giữ vĩnh viễn, không bị hạ cấp) và cập nhật `study_notes` thành `FLAGGED_SHALLOW` nếu `alignment_flag` thuộc `{SUPERFICIAL, OFF_TOPIC, CONTRADICTORY}` **ngay cả khi đạt Prove Mode**.
   - `AIExecutionManager` đảm bảo vòng đời quota `RESERVED` → `COMMITTED` / `RELEASED` tách transaction độc lập; khi LLM chấm điểm lỗi, hệ thống fail-closed trả `503 AI_GRADING_UNAVAILABLE`, hoàn trả quota và giữ nguyên câu trả lời của người học.

### Ghi nhận thêm từ E2E & Live LLM
- **E2E `prove-webcal-admin.spec.ts` (2 failed)**:
  - `FE-FUNC-01` fail vì `seedAppliedRoadmap` chỉ có 1 task; khi hoàn thành task đó, roadmap tự chuyển sang `COMPLETED`, khiến `roadmapService.isReadOnlyRoadmap()` ẩn nút `open-prove-mode-btn` ở tab `Lịch học` ([`roadmap-page.component.html#L2110`](../../frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html#L2110)).
  - `FE-MOCK-02` fail ở bước kiểm tra accessibility của dialog xoay vòng token WebCal (`alertdialog` chưa gắn tiêu đề làm accessible name).
- **Kiểm thử Live LLM khi cấu hình từ `backend/.env` (`LLM_BASE_URL` rỗng)**:
  - `LiteLLMAdapter._validate_provider_config()` kiểm tra bắt buộc `LLM_BASE_URL` cho gateway cobhub nên từ chối gọi mạng (fail-closed, không bịa điểm). Kết quả thực tế đo được: `proofs/generate-jobs` trả `202` (fallback tất định), `proofs/{id}/submit` trả `503 AI_GRADING_UNAVAILABLE`, `weekly-reviews/generate-jobs` và `monthly-reviews/generate-jobs` trả `202` (fallback tất định). *(Lưu ý: file `.env` ở thư mục gốc có thiết lập `LLM_BASE_URL`, còn `backend/.env` đang để trống biến này.)*

### Ảnh minh chứng Prove Mode

![Câu hỏi Prove Mode 3 vai trò](evidence/audit-2026-12/14-prove-mode-questions.png)
*Ảnh 14 — Hộp thoại `Kiểm tra kiến thức` hiển thị đủ 3 câu hỏi (`CONCEPTUAL`, `EXAMPLE`, `APPLICATION`) và thanh kéo độ tự tin.*

![Kết quả Prove Mode FAIL 16/100](evidence/audit-2026-12/15-prove-mode-fail-result.png)
*Ảnh 15 — Kết quả chấm **CẦN ÔN TẬP THÊM (`16/100`)**: hiển thị độ lệch tự đánh giá `0.64`, các nhãn lỗ hổng (`Thiếu luyện tập`, `Hiểu sai bản chất`), gợi ý khắc phục và nút `"Đề xuất buổi ôn tập bù"` 20 phút.*

![Kết quả Prove Mode PASS 100/100](evidence/audit-2026-12/16-prove-mode-pass-result.png)
*Ảnh 16 — Kết quả chấm **ĐÃ ĐẠT CHUẨN (`100/100`)**: độ lệch tự đánh giá `-0.15`, chi tiết từng vai trò `40/40`, `30/30`, `30/30` và toast xác nhận mở khóa xác thực cho chặng.*

---

## 8. Đề xuất ưu tiên khắc phục

1. **P0 — Fix `InitiateOverdueRecoveryUseCase` (F-01)**: Yêu cầu kiểm tra ngân sách/ngưỡng stalled, gọi AI qua `AIExecutionManager` (hoặc đổi tên/loại bỏ khỏi `AI_RECOVERY` nếu giữ cơ chế tất định), và giữ nguyên `reschedule_count` / trừ `weekly_reschedule_used` khi Apply.
2. **P0 — Fix `IncrementalRevisionApplier.apply` & `ProposeRevisionBlockUseCase` (F-04)**: Bổ sung `async with self._uow:`, khóa `FOR UPDATE`, kiểm tra `proposal.status == DRAFT` (từ chối `DISCARDED`), và ghi `ScheduleChangeLog`.
3. **P0 — Fix Sweeper & MVS OS-01 (F-02, F-03)**: Duy trì heartbeat nhẹ hoặc trạng thái `PAUSED` phía backend cho phiên đang tạm dừng; siết điều kiện `session_mode == "STANDARD"` cho nhánh 50% và yêu cầu Takeaway trước khi `PARTIAL_COMPLETED` cho MVS; phát `StudySessionCompletedEvent` khi cứu phiên qua `ResolvePendingTakeawayUseCase`.
4. **P1 — Fix UI/API Domino Shift & Focus Shield (F-05, F-06, F-07)**: Phân biệt action `"ROADMAP_PAUSED"` trong `formatChangeActionVi` / history query; chặn hoặc điều hướng `PATCH /roadmaps/{id}` qua `PauseRoadmapUseCase`/`ResumeRoadmapUseCase`; sửa tương phản màu chữ banner Focus Shield ở dark scene.
5. **P1 — Đồng bộ UI/Spec (F-08, F-09, F-10, F-11)**: Bổ sung hết hạn 24h cho `pending_takeaway`, tự tạo `DRAFT` `SCHEDULE_ONLY_REOPTIMIZE` khi đổi Availability (hoặc cập nhật spec), cho phép tái sinh đánh giá tháng khi bấm `"Cập nhật đánh giá tháng"`, và kiểm tra lại quyền mở Prove Mode trên roadmap vừa hoàn thành task cuối (`FE-FUNC-01`).

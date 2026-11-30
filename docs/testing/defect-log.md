# Nhật ký lỗi FocusFlow

| ID | Tái hiện | Kiểm thử hồi quy | Trạng thái |
|---|---|---|---|
| BUG-W4-01 | Lịch đích FocusFlow xuất hiện trong danh sách nguồn FreeBusy sau OAuth hoặc từ dữ liệu đã lưu | `test_handle_google_calendar_oauth_callback_use_case` và `test_weekly_availability_snapshot_mode_b_with_external_busy_blocks` | Đã kiểm bằng adapter giả lập Google |
| BUG-W4-02 | Lúc 00:05 tại Việt Nam, task của hôm qua theo giờ địa phương bị bỏ sót hoặc ca xuyên đêm còn chạy bị cảnh báo | `test_overdue_uses_learner_day_and_exempts_ongoing_overnight_task` | Đã kiểm bằng đồng hồ cố định |
| BUG-W4-03 | Sweeper đưa task về backlog nhưng không đồng bộ lịch của task | `test_sweep_abandoned_session_sets_pending_takeaway_and_returns_incomplete_tasks_to_backlog` | Đã kiểm lời gọi qua Planning port |
| BUG-W4-04 | Ca 23:00–02:00 chồng ca 01:00–03:00 ngày kế tiếp | `test_mode_b_checks_overnight_overlap_across_days` | Đã kiểm giao ngày, giao tuần và hai ca kề nhau |
| BUG-W4-05 | Client khai thời lượng vượt thời gian trôi qua hoặc gửi Key Takeaway vượt 5.000 ký tự | `test_rejects_reported_time_more_than_five_minutes_ahead`, `test_rejects_oversized_takeaway_note` | Đã kiểm validation domain |
| BUG-W4-06 | Dashboard nháy trạng thái trống khi đang tải và khi API trả 503 | `DashboardComponent`, kịch bản đang tải → lỗi → thử lại | Đã kiểm bằng Vitest |

Các thay đổi ở trên thuộc working tree sau baseline `ebe5467`. Bổ sung hash từ PR thực tế sau khi merge. Ghi lỗi UAT khi có ca tái hiện, người xác minh và bằng chứng xác nhận sau sửa.

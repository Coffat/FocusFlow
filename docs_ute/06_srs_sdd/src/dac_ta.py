"""51 đặc tả use case: đọc từ docs/uml/03-specification, sửa các điểm lệch với code, thêm tiêu chí Given/When/Then."""
import glob, os, re
from khuon import OUT
U = os.path.abspath(OUT + "/../../docs/uml/03-specification")

# (mã, đoạn trong nguồn, đoạn thay theo code). Mỗi mục đều phải khớp, nếu không sẽ báo lỗi.
SUA = [
("UC-ACC-01", "Tài khoản `ACTIVE`, `role", "Tài khoản được tạo và không bị khóa, `role"),
("UC-ACC-01", "1. Khách nhập họ tên, email, mật khẩu, xác nhận mật khẩu, múi giờ.", "1. Khách nhập họ tên, email, mật khẩu, múi giờ; đồng ý điều khoản, chính sách bảo mật và xác nhận đủ 16 tuổi."),
("UC-ACC-01", "7. HT băm mật khẩu (Argon2id), tạo tài khoản và hạn ngạch AI ban đầu.", "7. HT băm mật khẩu (Argon2id), tạo tài khoản, hạn ngạch AI ban đầu và bản ghi đồng ý `user_consents`."),
("UC-ACC-01", "4. HT sinh mã xác minh (OTP)", "4. HT sinh mã xác minh (OTP 6 số, hiệu lực 5 phút)"),
("UC-ACC-02", "**Luồng thay thế**\n", "**Luồng thay thế**\n- 1a. Người dùng chọn “Đăng nhập với Google”: HT xác thực với Google, tạo tài khoản nếu email chưa có, rồi tới bước 4.\n"),
("UC-ACC-03", "sinh mã OTP hạn 15 phút", "sinh mã OTP hạn 5 phút"),
("UC-ACC-03", "hết hạn sau 15 phút.", "hết hạn sau 5 phút, sai quá số lần cho phép thì phải xin mã mới."),
("UC-ACC-03", "5. HT xác minh mã.", "5. HT xác minh mã và cấp token đặt lại hạn 10 phút."),
("UC-ACC-04", "các phiên khác bị thu hồi. |", "mọi phiên làm mới (refresh token) bị thu hồi. |"),
("UC-ACC-04", "3. HT kiểm tra độ mạnh mật khẩu mới và khác mật khẩu cũ.", "3. HT kiểm tra độ mạnh mật khẩu mới."),
("UC-ACC-04", "4. HT lưu mật khẩu mới, thu hồi các phiên khác, ghi audit.", "4. HT lưu mật khẩu mới (Argon2id), thu hồi mọi refresh token và gửi email xác nhận."),
("UC-ACC-05", "Họ tên, múi giờ IANA, tùy chọn thông báo, cấu hình không gian học được lưu;", "Họ tên, múi giờ IANA và cấu hình không gian học được lưu;"),
("UC-ACC-05", "múi giờ, bật/tắt loại email nhắc nhở, cấu hình đồng hồ học.", "múi giờ; cấu hình không gian học lưu qua API riêng `/sessions/studio-config`."),
("UC-ACC-06", "được phát để tối ưu lại **chỉ Schedule** (không tạo lại Roadmap).", "được phát; các bản nháp cũ được tính lại tính khả thi. Người học tự chọn tối ưu lại **chỉ Schedule** (không tạo lại Roadmap)."),
("UC-ACC-06", "“AvailabilityUpdated”", "`AvailabilityUpdatedEvent`"),
("UC-ACC-06", "UC-PLAN-04 luồng 1b", "UC-PLAN-04 luồng 1a"),
("UC-ADAPT-01", "UC-PLAN-04 luồng 1b", "UC-PLAN-04 luồng 1a"),
("UC-ACC-07", "HT yêu cầu xác nhận, xóa mục suy luận, đặt hồ sơ về Cold Start.", "HT yêu cầu xác nhận rồi đặt hồ sơ ghi nhớ về Cold Start."),
("UC-ACC-09", "PII bị ẩn danh, `status = DELETED`;", "PII bị ẩn danh, `deleted_at` được ghi;"),
("UC-ACC-09", "giao dịch thanh toán được giữ ở dạng ẩn danh; phiên bị thu hồi.", "giao dịch thanh toán được giữ ở dạng ẩn danh; phiên bị thu hồi; ghi `audit_logs`."),
("UC-ACC-09", "ẩn danh PII, hủy công việc tương lai, vô hiệu WebCal và kết nối lịch, ẩn danh liên kết giao dịch thanh toán.", "ẩn danh PII, xóa dữ liệu cá nhân, ghi rút lại đồng ý, ghi audit và phát `AccountDeletedEvent`; các context khác nhận sự kiện để dọn dữ liệu. Token Google được thu hồi sau giao dịch."),
("UC-ACC-10", "3. Người học chọn Premium và cổng thanh toán.", "3. Người học chọn gói Premium 30 ngày hoặc 365 ngày, thanh toán bằng VietQR (PayOS)."),
("UC-ACC-12", "2. HT đặt `used_calls = 0` và hạn mức theo gói hiện tại.", "2. HT đặt `used_calls = 0`, không cộng dồn lượt chưa dùng."),
("UC-ACC-13", "Tệp JSON gồm hồ sơ, thời gian rảnh, bộ nhớ người học, lộ trình, Task, phiên học, đánh giá, giao dịch, đồng ý đã cấp; sự kiện ghi `audit_logs`.", "Tệp JSON (schema 1.1) gồm tài khoản, cài đặt riêng tư, lịch sử đồng ý, hồ sơ thói quen, bộ nhớ người học, thời gian rảnh, lộ trình, Task, phiên học và số liệu tổng hợp."),
("UC-ACC-13", "4. HT ghi audit và trả tệp để tải về.", "4. HT trả tệp để tải về."),
("UC-ACC-13", "Vượt giới hạn tần suất xuất:", "Vượt giới hạn 5 lần/giờ:"),
("UC-ACC-14", "`learner_memory_items` suy luận bị xóa và hồ sơ về Cold Start; audit được ghi.", "`learner_memory_items` và `learner_concept_masteries` bị xóa hẳn, có ghi `audit_logs`."),
("UC-ACC-14", "(vd. cá nhân hóa bằng AI, email nhắc nhở).", "(cá nhân hóa bằng bộ nhớ AI, phân tích, hạn chế xử lý)."),
("UC-ACC-14", "HT yêu cầu xác nhận, xóa mục bộ nhớ và đặt hồ sơ về Cold Start, ghi audit.", "HT yêu cầu xác nhận, xóa toàn bộ mục bộ nhớ và mức thành thạo khái niệm, ghi audit."),
("UC-PLAN-01", "2. HT kiểm tra mô tả 10–500 ký tự, ngày mục tiêu ở tương lai, trần lộ trình `ACTIVE`.", "2. HT kiểm tra tên mục tiêu 1–255 ký tự, quỹ giờ 0,5–80 giờ/tuần và trần lộ trình `ACTIVE`."),
("UC-PLAN-02", "(PDF/DOCX/TXT ≤ 20 MB)", "(PDF/DOCX/TXT/Markdown ≤ 20 MB)"),
("UC-PLAN-02", "6. HT chuyển nguồn sang `INDEXED` và thông báo cho Người học.", "6. HT chuyển nguồn sang `INDEXED`; Người học thấy trạng thái mới khi xem danh sách nguồn."),
("UC-PLAN-02", "**Luồng thay thế**\n- 3a. Trùng mã băm với nguồn đã có: HT dùng lại nguồn cũ; kết thúc thành công.\n- 1a. Người học xóa một nguồn: HT xóa nguồn và các đoạn của nó.\n", ""),
("UC-PLAN-04", "- 1a. Kích hoạt từ thay đổi thời gian rảnh (UC-ACC-06): HT bỏ qua bước 3", "- 1a. Người học chọn “Tối ưu lại lịch” (thường sau khi đổi thời gian rảnh, UC-ACC-06): HT bỏ qua bước 3"),
("UC-PLAN-05", "(từ UC-PLAN-04/06, UC-ADAPT-03/04, UC-EVAL-03)", "(từ UC-PLAN-04, 06, 07, UC-ADAPT-03, 04, UC-EVAL-03)"),
("UC-PLAN-07", "Roadmap `ACTIVE` và `OfficialSchedule` hợp lệ; không tiêu hạn ngạch AI.", "Cột mốc và `ScheduleProposal(DRAFT)` thủ công hợp lệ được lưu; Roadmap `ACTIVE` sau khi Người học Apply (UC-PLAN-05); không tiêu hạn ngạch AI."),
("UC-PLAN-07", "4. Người học chọn “Lưu và kích hoạt”.", "4. Người học chọn “Lưu”."),
("UC-PLAN-07", "6. HT lưu Roadmap, Milestones, Tasks, `OfficialSchedule`; chuyển Roadmap `ACTIVE`.", "6. HT lưu Milestones và `ScheduleProposal(DRAFT)`.\n7. Người học áp dụng bản nháp qua UC-PLAN-05; khi đó `OfficialSchedule` được ghi và Roadmap chuyển `ACTIVE`."),
("UC-PLAN-08", "4. HT kiểm tra lộ trình chưa ở trạng thái kết thúc và ngày mục tiêu ở tương lai.", "4. HT kiểm tra lộ trình chưa ở trạng thái kết thúc và ngày mục tiêu không trước ngày bắt đầu."),
("UC-PLAN-08", "4b. Ngày mục tiêu ở quá khứ:", "4b. Ngày mục tiêu trước ngày bắt đầu:"),
("UC-PLAN-09", "UC-PLAN-04, 05, 07, 10, UC-EXEC-02, UC-ADAPT-01..04.", "UC-PLAN-04, 05, 07, 10 và UC-EXEC-02. Bản nháp của UC-PLAN-06, UC-ADAPT-03, 04 được kiểm ràng buộc cứng khi tạo và kiểm đủ khi Apply. Domino Shift (UC-ADAPT-01/02) dùng bộ kiểm tra năng lực riêng trong DominoShiftOrchestrator."),
("UC-PLAN-09", "   5. Số lộ trình `ACTIVE` không vượt trần gói (OS-02).\n", ""),
("UC-PLAN-09", "timeout ≤ 5 giây", "timeout 10 giây"),
("UC-PLAN-09", "- 1a / 2a. Bất kỳ vi phạm Tầng 1–2: trả về `FAIL` với mã lỗi (`VALIDATION_OVERLOAD`, `ERR_DAG_VIOLATION`, `ERR_CYCLIC_DEPENDENCY`, `PLAN_INFEASIBLE`…).", "- 1a / 2a. Có vi phạm ở Tầng 1–2: gộp vi phạm của cả hai tầng, trả về `FAIL` với mã lỗi, ví dụ MODE_A_DAILY_QUOTA_EXCEEDED, OUTSIDE_AVAILABILITY_SLOT, TASK_TIME_OVERLAP, DEPENDENCY_CYCLE_DETECTED, DEPENDENCY_TEMPORAL_ORDER_VIOLATION, PLAN_INFEASIBLE."),
("UC-PLAN-10", "chu trình `ERR_CYCLIC_DEPENDENCY`)", "chu trình DEPENDENCY_CYCLE_DETECTED)"),
("UC-EXEC-01", "- 3b. Lộ trình đang `DORMANT` (≥ 7 ngày không học): HT ẩn cảnh báo đỏ, mời thực hiện UC-ADAPT-04.\n- 3c.", "- 3b."),
("UC-EXEC-02", "HT khóa dời tự do, đưa ra 3 lựa chọn: chia nhỏ bằng AI (UC-EXEC-06) / Cam kết ngày mới (phiên ≥ 15 phút; hoàn thành đúng cam kết thì `reschedule_count = 0`) / đưa về Backlog.", "HT khóa dời tự do, đưa ra 3 lựa chọn: chia nhỏ (UC-EXEC-06), cam kết ngày mới (`allow_stalled_commitment`, đặt lại `reschedule_count = 0`) hoặc đưa về Backlog."),
("UC-EXEC-02", "- 3b. Vi phạm DAG hoặc quá tải: HT giữ ngày cũ, hiển thị lý do; quay lại bước 1.", "- 3b. Vi phạm DAG, trùng lịch hoặc quá tải: HT giữ ngày cũ, hiển thị lý do; quay lại bước 1.\n- 4a. Task quá hạn mà lộ trình đã hết 3 lượt dời trong tuần: HT từ chối (RESCHEDULE_BUDGET_EXHAUSTED)."),
("UC-EXEC-03", "**Luồng ngoại lệ**\n", "**Luồng ngoại lệ**\n- 2b. Task tiền đề bắt buộc chưa xong: HT từ chối (TASK_BLOCKED), nêu Task còn thiếu.\n"),
("UC-EXEC-04", "Task chưa xong trở về `TODO`, không phạt.", "Task chưa xong không bị phạt."),
("UC-EXEC-05", "7. HT đóng phiên `PARTIAL_COMPLETED` (hoặc `COMPLETED` nếu đã xong mọi Task), Task chưa xong về Backlog.", "7. HT đóng phiên: học đủ phiên thì `COMPLETED`; dừng sớm nhưng đủ 10 phút và có đúc kết hợp lệ thì `PARTIAL_COMPLETED`, Task chưa xong về Backlog."),
("UC-EXEC-05", "Phiên `MVS` ≥ 10 phút có đúc kết hợp lệ được tính `PARTIAL_COMPLETED` (ngày có mặt hợp lệ cho Plan Adherence và WRLS).", "Phiên `MVS` ≥ 10 phút có đúc kết hợp lệ được ghi nhận (`COMPLETED` hoặc `PARTIAL_COMPLETED`)."),
("UC-EXEC-08", "HT thu hồi token, xóa kết nối; lịch", "HT dừng kênh nhận thông báo và chuyển kết nối sang `REVOKED`; lịch"),
("UC-EXEC-09", "TimeEvent định kỳ **hoặc** thông báo thay đổi (push) từ Google.", "Thông báo thay đổi (push) từ Google **hoặc** đối soát định kỳ mỗi 6 giờ."),
("UC-EXEC-09", "Khoảng bận được cập nhật bằng `syncToken`; Task chính thức bị trùng được đánh dấu để Người học xử lý; lịch học chính thức được đẩy sang Google (chỉ Official Schedule).", "Thay đổi từ Google được nhận bằng `syncToken`; khối học bị sửa giờ ở lịch ngoài được đánh dấu PENDING_REVIEW để Người học xử lý; giờ bận (freeBusy) được trừ khỏi năng lực rảnh khi xếp lịch; lịch chính thức được đẩy sang Google."),
("UC-EXEC-09", "3. HT cập nhật khoảng bận và `syncToken`.", "3. HT bỏ qua thay đổi do chính mình ghi, đối chiếu phần còn lại với `schedule_blocks` và lưu `syncToken` mới."),
("UC-EXEC-09", "4. HT phát sự kiện thay đổi năng lực rảnh; lịch xung đột chỉ được đề xuất tối ưu lại dưới dạng DRAFT (không tự sửa lịch chính thức).", "4. Khối học bị dời giờ ở lịch ngoài được gắn PENDING_REVIEW; HT không tự sửa ngày học. Khối đã hoàn thành luôn được giữ."),
("UC-EVAL-02", "`MilestoneProofGraded`", "`MilestoneProofGradedEvent`"),
("UC-EVAL-02", "trạng thái đúc kết được cập nhật qua sự kiện.", "trạng thái đúc kết được cập nhật."),
("UC-EVAL-04", "9. HT lưu đánh giá, chốt hạn ngạch, phát sự kiện để cập nhật bộ nhớ người học.", "9. HT lưu đánh giá, chốt hạn ngạch, cập nhật bộ nhớ người học và phát `WeeklyReviewCompletedEvent` (đặt lại ngân sách dời lịch tuần)."),
("UC-EVAL-04", "**Luồng ngoại lệ**\n", "**Luồng thay thế**\n- 1a. Tuần đã có đánh giá: HT hiển thị bản đã lưu, không tạo trùng.\n- 1b. Tiến trình nền tự tạo đánh giá cho lộ trình đủ điều kiện, có tính hạn ngạch.\n\n**Luồng ngoại lệ**\n"),
("UC-EVAL-05", "3. HT yêu cầu Nhà cung cấp LLM diễn đạt nhận xét (có giữ chỗ hạn ngạch).", "3. HT yêu cầu Nhà cung cấp LLM diễn đạt nhận xét từ số liệu đã tính (có giữ chỗ hạn ngạch); lỗi AI thì dùng văn bản tất định."),
("UC-ADAPT-01", "4. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**.", "4. HT kiểm tra trần giờ rảnh và khung giờ của lịch mới (bộ kiểm tra trong DominoShiftOrchestrator)."),
("UC-ADAPT-01", "**Luồng ngoại lệ**\n", "**Luồng ngoại lệ**\n- 1a. Lộ trình đang có phiên học chạy: HT từ chối, yêu cầu kết thúc phiên trước.\n"),
("UC-ADAPT-02", "4. HT chạy Domino Shift theo chế độ và thực hiện **UC-PLAN-09 Kiểm định lịch học**.", "4. HT chạy Domino Shift theo chế độ và kiểm tra trần giờ rảnh, khung giờ của lịch mới."),
("UC-ADAPT-03", "còn ngân sách dời lịch tuần (3 lượt) hoặc thuộc trường hợp miễn trừ; còn hạn ngạch.", "còn ngân sách dời lịch tuần (3 lượt); không có Task `STALLED`; còn hạn ngạch."),
("UC-ADAPT-03", "cho cửa sổ trượt 7–14 ngày,", "cho cửa sổ phục hồi 14 ngày,"),
("UC-ADAPT-03", "2. HT xác định Task quá hạn và chuỗi Task hậu kế bị ảnh hưởng trong cửa sổ 7–14 ngày.", "2. HT xác định các Task quá hạn của lộ trình."),
("UC-ADAPT-03", "4. HT giữ chỗ hạn ngạch; Nhà cung cấp LLM đề xuất chiến lược phục hồi (vd. giảm tải ngày, chia nhỏ).", "4. HT giữ chỗ 1 lượt hạn ngạch; Nhà cung cấp LLM chỉ chọn chiến lược phục hồi, không đặt ngày giờ (tối đa 40 giây)."),
("UC-ADAPT-03", "5. Bộ lập lịch tất định xếp lại Task, ưu tiên khung phục hồi (Recovery Window), giữ tối thiểu xáo trộn 48 giờ tới.", "5. Bộ xếp lịch tất định xếp lại Task theo chiến lược, tải nhẹ trong cửa sổ phục hồi 14 ngày."),
("UC-ADAPT-03", "6. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**.", "6. HT kiểm tra ràng buộc cứng của lịch mới; UC-PLAN-09 chạy lại đầy đủ khi Apply."),
("UC-ADAPT-03", "- 2a. Task `STALLED` trong tập: HT tách riêng, đề nghị can thiệp 3 nhánh (UC-EXEC-02 luồng 1a).", "- 2a. Có Task `STALLED`: HT từ chối, yêu cầu xử lý các Task đó trước (UC-EXEC-02 luồng 1a)."),
("UC-ADAPT-03", "HT bật chế độ chống trì hoãn, chỉ cho dời thủ công có lý do hoặc phiên MVS; kết thúc.", "HT từ chối (RESCHEDULE_BUDGET_EXHAUSTED); Người học vẫn có thể học phiên MVS hoặc đưa Task về Backlog; kết thúc."),
("UC-ADAPT-03", "- 6a. Vi phạm sau 2 lần thử / timeout 55 giây:", "- 6a. AI lỗi, quá thời gian hoặc không xếp được lịch:"),
("UC-ADAPT-03", "bởi tiến trình nền.", "(tính theo `budget_week_start`) và sau khi hoàn tất đánh giá tuần."),
("UC-ADAPT-05", "khi có Task quá hạn hoặc lộ trình bị gián đoạn, mà", "khi có Task quá hạn, mà"),
("UC-ADAPT-05", "TimeEvent 00:05 hằng ngày theo múi giờ của từng Người học.", "TimeEvent quét mỗi 15 phút (phút 5, 20, 35, 50); “hôm nay” tính theo múi giờ của từng Người học."),
("UC-ADAPT-05", "email + thông báo trong ứng dụng được gửi (nếu Người học bật);", "email và thông báo trong ứng dụng được gửi;"),
("UC-ADAPT-05", "1. HT chọn Người học vừa qua mốc 00:05 theo múi giờ của họ.", "1. Đến lượt quét, HT xác định “hôm nay” theo múi giờ của từng Người học."),
("UC-ADAPT-05", "3. HT xác định thêm lộ trình `DORMANT`.\n4. HT kiểm tra tùy chọn nhận email của Người học.\n5. HT yêu cầu Dịch vụ email gửi danh sách Task quá hạn / cảnh báo gián đoạn và tạo thông báo trong ứng dụng.\n6.", "3. HT phát `OverdueTaskAlertEvent` qua outbox.\n4. Consumer của account gửi email danh sách Task quá hạn và tạo thông báo trong ứng dụng.\n5."),
("UC-ADAPT-05", "- 4a. Người học tắt email: chỉ tạo thông báo trong ứng dụng.\n", ""),
("UC-ADAPT-05", "- 5a. Dịch vụ email lỗi:", "- 4a. Dịch vụ email lỗi:"),
("UC-ADAPT-06", "TimeEvent hằng ngày (00:15) và các sự kiện học tập (phiên học, Prove, đánh giá tuần).", "Sự kiện `StudySessionCompletedEvent` sau mỗi phiên học; bộ nhớ còn được bổ sung từ Prove và đánh giá định kỳ."),
("UC-ADAPT-06", "- 2a. Chưa đủ cỡ mẫu:", "- 2a. Chưa đủ 3 phiên học hoàn thành:"),
("UC-ADM-01", "Trạng thái tài khoản `LOCKED`/`ACTIVE` được cập nhật;", "Cờ `is_locked` của tài khoản được cập nhật;"),
("UC-ADM-01", "2. HT hiển thị danh sách (email, họ tên,", "2. HT hiển thị danh sách (email và họ tên đã che,"),
("UC-ADM-01", "**Luồng ngoại lệ**\n", "**Luồng thay thế**\n- 2a. Quản trị viên cần xem email, họ tên đầy đủ: phải nhập lý do, thao tác được ghi audit.\n\n**Luồng ngoại lệ**\n"),
("UC-ADM-01", "- 3a. Quản trị viên tự khóa chính mình: HT từ chối.\n- 6a. Tài khoản đã `DELETED`: HT từ chối.", "- 3a. Quản trị viên khóa chính mình hoặc khóa quản trị viên khác: HT từ chối (403)."),
("UC-ADM-02", "3. HT kiểm tra giá trị hợp lệ (hạn mức ≥ số lượt đã dùng, gói hợp lệ).", "3. HT kiểm tra giá trị hợp lệ (hạn mức 1–1000 và không nhỏ hơn số lượt đã dùng cộng đang giữ chỗ)."),
("UC-ADM-03", "chọn “Đối soát với cổng” cho giao dịch `PENDING`/`EXPIRED`.", "chọn “Đối soát với cổng” cho giao dịch chưa `PAID`."),
("UC-ADM-03", "- 3a. Quản trị viên chọn “Hủy đơn” cho đơn `PENDING`: HT chuyển `CANCELLED`, ghi audit.", "- 3a. Quản trị viên xác nhận thủ công giao dịch PENDING/EXPIRED/FAILED/CANCELLED đã nhận tiền: nhập lý do và mã tham chiếu ngân hàng; HT chuyển `PAID`, cấp quyền lợi, ghi audit."),
("UC-ADM-05", "**Luồng thay thế**\n", "**Luồng thay thế**\n- 1a. Quản trị viên chọn khôi phục một phiên bản cũ: HT tạo phiên bản mới có nội dung bản cũ; tiếp bước 7.\n"),
("UC-ADM-06", "**Luồng thay thế**\n- 1a. Quản trị viên chọn “Khôi phục” một phiên bản cũ: HT tạo phiên bản mới có nội dung bản cũ; tiếp bước 5.\n\n", ""),
("UC-PLAN-06", "tại `Cấu hình kịch bản`, điều kiện: Người học chọn “Mô phỏng What-if”.", "tại `Cấu hình kịch bản`, điều kiện: Người học chọn “Thử nhịp học khác”."),
("UC-PLAN-06", "| Actor phụ | Nhà cung cấp LLM |\n", ""),
("UC-PLAN-06", "Lộ trình đã có lịch chính thức hoặc Milestones `APPROVED`.", "Lộ trình `ACTIVE`, còn Task chưa xong."),
("UC-PLAN-06", "1. Người học chọn “Mô phỏng What-if” và nhập giả định (giờ rảnh/ngày, ngày mục tiêu mới).", "1. Người học chọn “Thử nhịp học khác”, nhập số phút học mỗi ngày (30–480) và/hoặc ngày mục tiêu mới."),
("UC-PLAN-06", "2. HT tính năng lực rảnh theo giả định (không lưu giả định vào cấu hình thật).", "2. HT dựng giờ rảnh theo giả định, không lưu vào cấu hình thật. Mode A thay hạn mức các ngày rảnh; Mode B giới hạn số phút trong các khung đã khai báo."),
("UC-PLAN-06", "3. HT chạy UC-PLAN-04 từ bước 3 với loại `WHAT_IF_SIMULATION`.", "3. Bộ xếp lịch tất định xếp lại các Task chưa xong và lưu bản nháp `WHAT_IF_SIMULATION`. HT không gọi LLM và không trừ lượt AI."),
("UC-PLAN-06", "4. HT hiển thị chênh lệch: ngày hoàn thành dự kiến, độ trượt, chỉ số khả thi.", "4. HT hiển thị ngày xong hiện tại, ngày xong dự kiến, độ lệch, số ngày trước hạn và số bài chưa có chỗ."),
("UC-PLAN-06", "- 4a. Người học muốn dùng kịch bản: thực hiện UC-PLAN-05.", "- 1a. Đang có bản nháp loại khác chưa áp dụng: HT báo 409 (UNAPPLIED_DRAFT_EXISTS), chỉ thay khi Người học đồng ý.\n- 4a. Người học muốn dùng kịch bản: thực hiện UC-PLAN-05; HT kiểm định lại với giờ rảnh thật và chỉ khi đó mới lưu ngày mục tiêu mới.\n- 4b. Kịch bản cần nhiều giờ hơn giờ rảnh thật: HT khóa nút Áp dụng, mời cập nhật giờ rảnh trước.\n\n**Luồng ngoại lệ**\n- 1b. Không nhập giả định nào, hoặc ngày mục tiêu không sau hôm nay: HT từ chối, không tạo bản nháp."),
("UC-EXEC-06", "Task chưa hoàn thành, ≥ 60 phút hoặc `STALLED`; còn hạn ngạch.", "Task `TODO`, từ 60 phút, hoặc `STALLED` và từ 30 phút; chưa có bước nhỏ nào đang mở; còn hạn ngạch."),
("UC-EXEC-06", "2–3 Task con (`parent_task_id` = Task gốc), mỗi Task ≤ 30 phút, giữ phụ thuộc; lịch vẫn hợp lệ.", "2–3 Task con (`parent_task_id` = Task gốc), mỗi Task 15–30 phút, nối tiếp nhau và giữ phụ thuộc cũ; không buổi học nào khác bị dời; không trừ ngân sách dời lịch."),
("UC-EXEC-06", "1. Người học chọn “Chia nhỏ bằng AI”.", "1. Người học chọn “Chia nhỏ”."),
("UC-EXEC-06", "3. HT kiểm tra kết quả (số lượng, thời lượng ≤ 30 phút, tổng hợp lý).", "3. HT kiểm tra kết quả (số bước, thời lượng 15–30 phút), rút ngắn nếu tổng vượt thời lượng Task, rồi chốt hạn ngạch."),
("UC-EXEC-06", "6. HT tạo Task con, kế thừa phụ thuộc, chốt hạn ngạch.", "6. HT tạo Task con, đặt lần lượt vào khung giờ sắp tới của chính Task gốc, nối lại phụ thuộc và ghi nhật ký thay đổi lịch.\n7. Phần chưa chia từ 15 phút trở lên ở lại Task gốc với `reschedule_count = 0`; ít hơn 15 phút thì Task gốc chuyển `CANCELLED`."),
("UC-EXEC-06", "**Luồng ngoại lệ**\n", "**Luồng thay thế**\n- 6a. Khung giờ của Task gốc không đủ chỗ: các bước còn lại về Backlog.\n\n**Luồng ngoại lệ**\n- 1a. Task không đủ điều kiện hoặc đã được chia: HT từ chối (TASK_NOT_SPLITTABLE, TASK_ALREADY_SPLIT), không gọi AI.\n"),
("UC-EXEC-06", "- 3a. Kết quả không hợp lệ sau 2 lần thử / timeout: HT giải phóng giữ chỗ, báo lỗi.", "- 3a. AI lỗi, quá 30 giây hoặc kết quả sai lược đồ: HT giải phóng giữ chỗ, báo lỗi (AI_UNAVAILABLE)."),
("UC-EXEC-06", "- 5a. Người học hủy: không tạo gì, giải phóng giữ chỗ.", "- 5a. Người học hủy: không tạo gì; lượt AI của lần gợi ý đã dùng không được hoàn."),
("UC-ADAPT-04", "(≥ 7 ngày không có phiên hợp lệ, trừ ngày `PAUSED`).", "(từ 7 ngày không có hoạt động học, trừ ngày tạm dừng; chưa học lần nào thì tính từ ngày bắt đầu lộ trình); còn Task chưa xong; còn hạn ngạch."),
("UC-ADAPT-04", "xóa cờ `DORMANT`, `reset_ritual_count + 1`.", "lộ trình hết `DORMANT`, `reset_ritual_count + 1`."),
("UC-ADAPT-04", "1. HT hiển thị thông điệp giải tỏa tâm lý thay cho các thẻ quá hạn.", "1. HT hiển thị lời mời khởi động lại ở trang lộ trình, không trách móc."),
("UC-ADAPT-04", "3. Người học chọn hướng: *Khởi động nhẹ 7 ngày* hoặc *Thu hẹp phạm vi*.", "3. Người học chọn hướng: tuần học nhẹ (7 ngày đầu tối đa 30 phút/ngày) hoặc bớt phạm vi (đưa một số cột mốc ra sau); có thể đặt ngày mục tiêu mới."),
("UC-ADAPT-04", "4. HT giữ chỗ hạn ngạch; Nhà cung cấp LLM đề xuất kế hoạch theo hướng đã chọn; bộ lập lịch tất định xếp lịch.", "4. HT giữ chỗ 1 lượt; Nhà cung cấp LLM chọn mức tải 14 ngày đầu, độ dài buổi và cột mốc nên để sau (tối đa 40 giây). HT kiểm tra lựa chọn bằng luật: không cột mốc nào còn lại phụ thuộc cột mốc để sau, giữ ít nhất 40% khối lượng. Bộ xếp lịch tất định đặt khối giờ."),
("UC-ADAPT-04", "5. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**, lưu `ScheduleProposal(DRAFT)` và hiển thị.", "5. HT kiểm tra ràng buộc cứng, lưu `ScheduleProposal(DRAFT, POST_FAILURE_RESET)`, chốt hạn ngạch và hiển thị."),
("UC-ADAPT-04", "6. Người học áp dụng qua UC-PLAN-05; HT xóa cờ `DORMANT`, tăng `reset_ritual_count`.", "6. Người học áp dụng qua UC-PLAN-05; HT tăng `reset_ritual_count`, lưu ngày mục tiêu mới, đưa Task của cột mốc để sau về Backlog. Không trừ ngân sách dời lịch tuần."),
("UC-ADAPT-04", "**Luồng ngoại lệ**\n", "**Luồng ngoại lệ**\n- 3b. Chọn bớt phạm vi khi chỉ còn một cột mốc hoặc các cột mốc phụ thuộc nhau: HT từ chối (NO_MILESTONE_TO_DEFER), gợi ý tuần học nhẹ.\n"),
("UC-ADAPT-04", "HT giải phóng giữ chỗ, đề nghị dời thủ công (UC-EXEC-02) hoặc thử lại.", "HT giải phóng giữ chỗ, lịch giữ nguyên; Người học thử lại hoặc dời thủ công (UC-EXEC-02)."),
]

NHANH = "feat/what-if-reset-microstep"
# Use case có mã nguồn trên NHANH nhưng chưa gộp vào main. Gộp xong thì để rỗng: MOI = () rồi dựng lại hai tài liệu.
MOI = ("UC-PLAN-06", "UC-EXEC-06", "UC-ADAPT-04")

AC = {
"UC-ACC-01": "Given khách nhập email chưa dùng và mật khẩu đủ mạnh. When nhập đúng mã OTP trong 5 phút. Then tài khoản LEARNER, gói FREE, 30 lượt AI được tạo và phiên đăng nhập được cấp. When email đã tồn tại. Then hệ thống từ chối và không tạo tài khoản.",
"UC-ACC-02": "Given tài khoản hợp lệ. When đăng nhập đúng. Then nhận access token 15 phút và refresh token trong cookie HttpOnly. When sai mật khẩu. Then báo lỗi chung, không nói trường nào sai. When tài khoản bị khóa. Then trả 403.",
"UC-ACC-03": "Given email bất kỳ. When yêu cầu đặt lại. Then thông báo luôn giống nhau dù email có tồn tại hay không. When nhập đúng OTP trong 5 phút và mật khẩu mới đạt chuẩn. Then mật khẩu được đổi và mọi phiên cũ bị thu hồi.",
"UC-ACC-04": "Given người dùng đã đăng nhập. When nhập sai mật khẩu hiện tại. Then mật khẩu không đổi. When nhập đúng và mật khẩu mới đạt chuẩn. Then mật khẩu mới có hiệu lực và refresh token cũ không dùng được nữa.",
"UC-ACC-05": "Given người học ở trang hồ sơ. When lưu múi giờ không thuộc danh mục IANA hoặc họ tên ngắn hơn 2 ký tự. Then hệ thống từ chối. When dữ liệu hợp lệ. Then múi giờ mới được dùng để tính “hôm nay”.",
"UC-ACC-06": "Given người học chọn Mode B. When thêm hai khung giờ chồng nhau, kể cả khung qua nửa đêm. Then hệ thống từ chối và chỉ rõ khung bị chồng. When cấu hình hợp lệ. Then cấu hình được lưu và lịch chính thức không tự đổi.",
"UC-ACC-07": "Given danh sách mục ghi nhớ của chính người học. When từ chối một mục. Then mục đó không còn được đưa vào ngữ cảnh AI. When đặt lại mà chưa xác nhận. Then hệ thống từ chối.",
"UC-ACC-08": "Given có thông báo chưa đọc. When mở một thông báo hoặc chọn “Đánh dấu tất cả đã đọc”. Then trạng thái đã đọc và số chưa đọc được cập nhật. When id thuộc người khác. Then trả 404.",
"UC-ACC-09": "Given người học còn giao dịch PENDING. When xóa tài khoản. Then hệ thống từ chối. When không còn giao dịch chờ và mật khẩu hoặc OTP đúng. Then PII bị ẩn danh, phiên bị thu hồi và không đăng nhập lại được.",
"UC-ACC-10": "Given người học gói FREE. When tạo đơn Premium. Then có một đơn PENDING hạn 15 phút kèm mã VietQR. When tạo lại khi đơn còn hạn. Then nhận lại đơn cũ, không tạo đơn thứ hai.",
"UC-ACC-11": "Given một đơn PENDING. When webhook có chữ ký HMAC-SHA256 đúng. Then đơn PAID và tài khoản PREMIUM. When webhook đó gửi lại. Then quyền lợi không cộng lần hai. When chữ ký sai. Then bị từ chối và gói không đổi.",
"UC-ACC-12": "Given ngày 01 của tháng. When tác vụ định kỳ chạy. Then used_calls = 0. Given Premium đã hết hạn và có hơn 3 lộ trình ACTIVE. When hạ cấp. Then giữ 3 lộ trình có hạn sớm nhất, phần còn lại PAUSED.",
"UC-ACC-13": "Given người học đã đăng nhập. When xuất dữ liệu. Then tệp JSON chỉ chứa dữ liệu của mình, không có mật khẩu băm hay token. When xuất quá 5 lần trong một giờ. Then trả 429.",
"UC-ACC-14": "Given trang Quyền riêng tư. When đổi một lựa chọn đồng ý. Then một bản ghi user_consents mới được thêm, bản cũ giữ nguyên. When xóa bộ nhớ AI. Then mục ghi nhớ và mức thành thạo bị xóa, có dòng audit_logs.",
"UC-PLAN-01": "Given người học FREE đã có 3 lộ trình ACTIVE. When tạo mục tiêu mới. Then bị từ chối. Given còn chỗ. When tạo mục tiêu. Then có Goal và Roadmap INITIALIZED, tối đa 3 câu hỏi làm rõ; nếu AI lỗi thì hạn ngạch không bị trừ.",
"UC-PLAN-02": "Given một mục tiêu. When nạp URL trỏ tới địa chỉ IP nội bộ hoặc tệp lớn hơn 20 MB. Then hệ thống từ chối. When nạp tệp PDF hợp lệ. Then nguồn chuyển PENDING rồi INDEXED và có các đoạn tri thức.",
"UC-PLAN-03": "Given mục tiêu đã làm rõ và còn hạn ngạch. When yêu cầu sinh cột mốc. Then nhận danh sách có thứ tự liên tục, không trùng khái niệm, có trạng thái tiến trình. When AI lỗi hoặc quá thời gian. Then hạn ngạch được hoàn lại.",
"UC-PLAN-04": "Given cột mốc APPROVED. When tạo đề xuất. Then chỉ có ScheduleProposal ở trạng thái DRAFT, lịch chính thức không đổi. When đổi giờ rảnh rồi chọn tối ưu lại. Then có bản nháp mới mà không gọi LLM.",
"UC-PLAN-05": "Given một đề xuất DRAFT. When Apply mà lịch vượt trần giờ rảnh. Then bị từ chối kèm danh sách vi phạm, lịch chính thức không đổi. When Apply bản đã bị thay thế. Then nhận 409. When có Soft Overflow. Then phải xác nhận mới ghi lịch.",
"UC-PLAN-06": "Given lộ trình ACTIVE. When thử 60 phút/ngày. Then nhận bản nháp WHAT_IF_SIMULATION có ngày xong hiện tại và dự kiến; lịch chính thức, giờ rảnh và used_calls không đổi. When còn bản nháp loại khác chưa áp dụng. Then trả 409 cho tới khi người học đồng ý thay.",
"UC-PLAN-07": "Given người học đã hết hạn ngạch AI. When tự nhập cột mốc và nhiệm vụ hợp lệ rồi lưu. Then có bản nháp DRAFT, used_calls không đổi. When có nhiệm vụ ngoài khoảng 15–240 phút. Then bị từ chối.",
"UC-PLAN-08": "Given một lộ trình ACTIVE. When lưu trữ. Then trạng thái ARCHIVED, chỉ đọc và không còn chiếm chỗ khi xếp lộ trình khác. When sửa lộ trình ARCHIVED. Then bị từ chối.",
"UC-PLAN-09": "Given một lịch dự kiến. When tổng phút trong ngày vượt hạn mức Mode A, hai nhiệm vụ trùng giờ hoặc phụ thuộc có chu trình. Then trả FAIL kèm mã vi phạm. When Tầng 3 lỗi. Then kết quả Tầng 1–2 vẫn được dùng.",
"UC-PLAN-10": "Given lộ trình đang chạy. When thêm phụ thuộc tạo thành chu trình. Then bị từ chối. When hủy một nhiệm vụ chưa xong. Then nhiệm vụ CANCELLED và khối lịch của nó được giải phóng.",
"UC-EXEC-01": "Given người học ở múi giờ khác Việt Nam. When mở trang chủ. Then “hôm nay” tính theo múi giờ của họ, nhiệm vụ BLOCKED không được chọn làm tiêu điểm. When phiên trước còn thiếu đúc kết. Then hệ thống mời bổ sung nhưng vẫn cho mở phiên mới.",
"UC-EXEC-02": "Given một nhiệm vụ chưa xong. When dời sang trước nhiệm vụ tiền đề hoặc vào khung trùng lịch. Then ngày cũ được giữ và lý do hiển thị. When dời hợp lệ. Then có một dòng schedule_change_logs.",
"UC-EXEC-03": "Given nhiệm vụ còn tiền đề bắt buộc chưa xong. When đánh dấu hoàn thành. Then bị từ chối. When hoàn thành nhiệm vụ cuối cùng. Then lộ trình chuyển COMPLETED.",
"UC-EXEC-04": "Given phiên đang chạy. When trình duyệt ở tab khác 10 phút. Then đồng hồ vẫn đúng vì tính theo mốc thời gian. When kết thúc với đúc kết dưới 30 ký tự. Then bị từ chối. When dừng sớm mà chưa có đúc kết. Then bị từ chối (422), phiên vẫn IN_PROGRESS. When dừng sớm với đúc kết hợp lệ và đã học từ 50% thời lượng. Then PARTIAL_COMPLETED. When thoát phiên. Then phiên chưa kết thúc và chưa được tính.",
"UC-EXEC-05": "Given phiên MVS. When dừng sớm sau 10 phút với đúc kết hợp lệ. Then PARTIAL_COMPLETED. When dừng ở phút thứ 6 với đúc kết hợp lệ. Then CANCELLED nhưng số phút vẫn được lưu.",
"UC-EXEC-06": "Given nhiệm vụ 90 phút chưa bắt đầu. When xin gợi ý. Then nhận 2–3 bước, mỗi bước 15–30 phút, chưa có gì được lưu. When xác nhận 2 bước 30 phút. Then có 2 nhiệm vụ con và nhiệm vụ gốc còn 30 phút. When nhiệm vụ 45 phút chưa STALLED. Then bị từ chối.",
"UC-EXEC-07": "Given phiên mất tín hiệu hơn 5 phút. When tác vụ quét chạy. Then phiên đóng ở CANCELLED tại nhịp cuối, nhiệm vụ dở về Backlog; cờ pending_takeaway chỉ bật khi đạt OS-01. When bổ sung đúc kết hợp lệ. Then PARTIAL_COMPLETED. When mở phiên mới. Then được phép và cờ được xóa.",
"UC-EXEC-08": "Given người học đồng ý cấp quyền trên Google. When quay lại với state hợp lệ. Then kết nối ACTIVE và refresh token được mã hóa Fernet. When state sai hoặc hết hạn (300 giây). Then không tạo kết nối.",
"UC-EXEC-09": "Given kết nối ACTIVE. When khối học bị dời giờ trên Google. Then khối được gắn PENDING_REVIEW, scheduled_date không tự đổi. When syncToken hết hiệu lực. Then đồng bộ lại toàn phần.",
"UC-EXEC-10": "Given có lịch chính thức. When tạo liên kết WebCal. Then URL chỉ hiện một lần và CSDL chỉ lưu SHA-256. When đặt lại token. Then URL cũ trả 404. When tải .ics. Then tệp chỉ có lịch chính thức, không có bản nháp.",
"UC-EVAL-01": "Given đã có phiên học. When mở báo cáo. Then số giờ tập trung và tỷ lệ hoàn thành khớp dữ liệu phiên học, nhiệm vụ. When lọc theo lộ trình của người khác. Then trả 404.",
"UC-EVAL-02": "Given mọi nhiệm vụ của cột mốc đã xong. When tổng điểm ≥ 70 và mỗi vai trò ≥ 40%. Then cột mốc PROVEN. When không đạt. Then NEEDS_REVIEW và phải chờ 24 giờ mới làm lại với câu hỏi mới.",
"UC-EVAL-03": "Given một khái niệm đến hạn ôn. When chọn “Lên lịch ôn”. Then có bản nháp REVISION_INSERT với nhiệm vụ 20 phút ở khung trống sớm nhất, lịch chính thức chưa đổi. When không còn khung trống. Then báo lý do.",
"UC-EVAL-04": "Given một tuần đã có dữ liệu. When tạo đánh giá. Then số liệu do hệ thống tính, nhận xét không mâu thuẫn số liệu và lịch không đổi. When tạo lại cùng tuần. Then nhận bản đã lưu. When AI lỗi. Then vẫn có nhận xét tất định.",
"UC-EVAL-05": "Given một tháng có dữ liệu. When tạo đánh giá tháng. Then có so sánh với tháng trước và tỷ lệ giữ cam kết. When tạo lại cùng tháng. Then nhận bản đã lưu, không gọi lại LLM.",
"UC-ADAPT-01": "Given lộ trình ACTIVE. When tạm dừng từ A đến B. Then nhiệm vụ chưa xong được tịnh tiến ra sau B, giữ thứ tự, reschedule_count không tăng. When không xếp được vì vượt năng lực. Then lộ trình giữ ACTIVE và lịch cũ.",
"UC-ADAPT-02": "Given lộ trình PAUSED. When tiếp tục trước ngày B. Then lịch được kéo sớm và giữ thứ tự. When đã đạt trần lộ trình ACTIVE. Then bị từ chối và lộ trình giữ PAUSED.",
"UC-ADAPT-03": "Given lộ trình có nhiệm vụ quá hạn và còn ngân sách tuần. When yêu cầu phục hồi. Then nhận bản nháp trong cửa sổ 14 ngày, ngân sách chưa bị trừ. When Apply. Then trừ 1 lượt và tăng reschedule_count. When hết ngân sách. Then bị từ chối.",
"UC-ADAPT-04": "Given lộ trình không có hoạt động học từ 7 ngày. When chọn tuần học nhẹ. Then có bản nháp POST_FAILURE_RESET với 7 ngày đầu không quá 30 phút/ngày. When Apply. Then reset_ritual_count tăng 1. When mới gián đoạn 5 ngày. Then bị từ chối (ROADMAP_NOT_DORMANT), không tốn lượt AI.",
"UC-ADAPT-05": "Given nhiệm vụ có scheduled_date trước hôm nay theo múi giờ người học. When tác vụ quét chạy. Then có cảnh báo và email, scheduled_date giữ nguyên. Given lộ trình PAUSED. Then không có cảnh báo.",
"UC-ADAPT-06": "Given người học có dưới 3 phiên hoàn thành. When tổng hợp. Then hồ sơ giữ trạng thái Cold Start. When sự kiện phiên học gửi lại. Then hồ sơ không bị tính hai lần.",
"UC-ADM-01": "Given tài khoản không phải ADMIN. When gọi API quản trị. Then trả 403. When quản trị viên khóa một người học. Then is_locked = true và phiên của người đó bị thu hồi. When tự khóa mình. Then bị từ chối.",
"UC-ADM-02": "Given người dùng đã dùng 20 lượt. When đặt hạn mức 10. Then bị từ chối. When hạ PREMIUM xuống FREE khi có 5 lộ trình ACTIVE. Then còn 3 lộ trình ACTIVE theo hạn sớm nhất.",
"UC-ADM-03": "Given giao dịch EXPIRED nhưng cổng báo đã thu tiền. When đối soát. Then giao dịch PAID và Premium được cấp một lần. When giao dịch đã PAID. Then thao tác bị từ chối.",
"UC-ADM-04": "Given quản trị viên mở Dashboard. When chọn khoảng thời gian. Then thấy số liệu người dùng, AI, doanh thu ở mức tổng hợp. When có lượt gọi thiếu giá. Then chi phí được ghi là chưa đầy đủ.",
"UC-ADM-05": "Given cấu hình đang chạy. When lưu với phiên bản đã cũ. Then trả 409. When xem cấu hình. Then khóa API chỉ hiện 4 ký tự cuối. When URL trỏ vào mạng nội bộ. Then bị từ chối.",
"UC-ADM-06": "Given một đơn đã tạo với giá cũ. When quản trị viên đổi giá gói. Then đơn cũ giữ plan_snapshot, đơn mới dùng giá mới. When hai người cùng lưu. Then người sau nhận 409.",
}


def _load():
    raw = {}
    for f in sorted(glob.glob(U + "/0[1-6]-*.md")):
        for blk in re.split(r"\n(?=## UC-)", open(f, encoding="utf8").read()):
            m = re.match(r"## (UC-[A-Z]+-\d+) — (.*)", blk)
            if m: raw[m[1]] = blk
    for uc, a, b in SUA:
        assert a in raw[uc], (uc, a[:80])
        raw[uc] = raw[uc].replace(a, b, 1)
    out = {}
    for uc, s in raw.items():
        s = re.sub(r"\n(?=\s+\d+\. )", "\n", s); d = {"ma": uc, "ten": re.sub(r"[«»⏱]|subfunction", "", re.match(r"## \S+ — (.*)", s)[1]).strip(), "nen": "⏱" in s.split("\n")[0]}
        s = re.sub(r"\bHT\b", "Hệ thống", s).replace("`<<extend>>`", "«extend»").replace("`<<include>>`", "«include»").replace("∧", "và")
        s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", s)
        d["kv"] = {k.strip(): v.strip() for k, v in re.findall(r"^\| ([^|]+?) \| (.*?) \|$", s, re.M) if k.strip() not in ("Mục",)}
        sec = {}
        for t, b in re.findall(r"\*\*(Luồng chính|Luồng thay thế|Luồng ngoại lệ)\*\*[^\n]*\n(.*?)(?=\n\*\*|\n---|\Z)", s, re.S):
            ls = [l for l in b.split("\n") if l.strip()]
            sec[t] = [re.sub(r"^- ", "", l.strip()) if not re.match(r"\s{2,}\d", l) else "    2." + l.strip() for l in ls]
        d["luong"] = sec
        m = re.search(r"\*\*Extension point\*\*: (.*)", s); d["ext"] = m[1] if m else ""
        m = re.search(r"\*\*Business Rules\*\*: (.*)", s); d["br"] = m[1] if m else ""
        m = re.search(r"\*\*Truy vết\*\*: (.*)", s); d["tv"] = m[1] if m else ""
        d["tv"] = re.sub(r"\*\*Ghi chú\*\*.*|\(mâu thuẫn C\d[^)]*\)|\(C\d\)", "", d["tv"]).replace("TODO(spec)", "chưa có trong SRS v1.3, đề nghị bổ sung").strip(" .")
        d["tv"] = re.sub(r"^\W*chưa", "Chưa", d["tv"])
        out[uc] = d
    assert len(out) == 51 and set(AC) == set(out), set(out) ^ set(AC)
    return out


UC = _load()
if __name__ == "__main__":
    for u in ("UC-PLAN-09", "UC-ADAPT-05"): print(UC[u])

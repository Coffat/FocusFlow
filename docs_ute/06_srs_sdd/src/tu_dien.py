"""Từ điển dữ liệu: cấu trúc cột lấy từ metadata SQLAlchemy (orm.json), mô tả lấy từ data-dictionary.md và bổ sung."""
import json, re
from khuon import SRC
ORM = {k: v for k, v in json.load(open(SRC + "/du_lieu/orm.json")).items() if not k.startswith("pg_")}
DD = json.load(open(SRC + "/du_lieu/dd.json"))
CH = {"user_id": "Người dùng sở hữu bản ghi", "created_at": "Thời điểm tạo", "updated_at": "Thời điểm cập nhật gần nhất", "id": "Khóa chính"}
def c(s):
    s = re.sub(r"[`*$]|\\text|\\", "", s or "")
    s = re.sub(r"\s*\((?:chk|uq|ix|idx|fk)_\w+\)", "", s); s = re.sub(r"\s*\(Trigger [^)]*\)|\s*\((?:Cross|Intra)-Context[^)]*\)|(?:Cross|Intra)-Context FK[^.]*\.?", "", s)
    return re.sub(r"\s+", " ", s).strip(" .")

PUR = {"notifications": "Thông báo trong ứng dụng của người học, sinh từ sự kiện miền", "user_consents": "Lịch sử đồng ý xử lý dữ liệu, chỉ thêm mới", "billing_plan_versions": "Các phiên bản danh mục gói và giá do quản trị viên cấu hình",
"audit_logs": "Nhật ký thao tác quản trị và thao tác nhạy cảm", "ai_provider_configs": "Các phiên bản cấu hình nhà cung cấp LLM; mỗi lúc một bản có hiệu lực", "calendar_connections": "Kết nối OAuth hai chiều với Google Calendar",
"ai_usage_logs": "Nhật ký từng lượt gọi LLM: nghiệp vụ, token, độ trễ, chi phí, kết quả", "ai_reviews": "Đánh giá định kỳ tuần, tháng: số liệu tất định, nhận xét, phản tư và cam kết của người học", "tasks": "Nhiệm vụ học tập; estimated_minutes là công sức ước lượng, thời lượng xếp lịch nằm ở schedule_blocks",
"schedule_blocks": "Khối thời gian cụ thể của một nhiệm vụ trên lịch; một nhiệm vụ có thể có nhiều khối", "learner_memory_items": "Mục ghi nhớ về người học theo 4 nhóm và 3 mức nhận thức, kèm độ tin cậy và xác nhận", "milestone_proofs": "Các lần làm bài kiểm tra cột mốc: đề, câu trả lời, điểm và kết quả",
"study_sessions": "Phiên học chuẩn hoặc MVS, tín hiệu duy trì, cờ thiếu đúc kết và check-in cuối phiên", "study_notes": "Ghi chú nháp, đúc kết và ghi chú chung của người học", "outbox_events": "Sự kiện miền ghi cùng giao dịch nghiệp vụ, chờ chuyển tiếp", "processed_events": "Dấu vết sự kiện đã xử lý, bảo đảm mỗi handler chỉ xử lý một lần",
"workflow_runs": "Trạng thái bền vững của quy trình AI nhiều bước", "workflow_step_executions": "Điểm kiểm tra của từng bước trong một quy trình", "schedule_proposals": "Bản nháp đề xuất lịch do AI, bộ lập lịch hoặc người học tạo", "official_schedules": "Lịch chính thức đang áp dụng của lộ trình và cấu hình chống vỡ lịch",
"roadmaps": "Lộ trình học tập, vòng đời và ngân sách dời lịch tuần", "milestones": "Cột mốc theo thứ tự của lộ trình và trạng thái kiểm chứng", "webcal_tokens": "Token nguồn lịch WebCal, chỉ lưu bản băm SHA-256", "payment_transactions": "Đơn nâng cấp Premium và kết quả đối soát", "knowledge_sources": "Tài liệu và URL người học nạp cho một mục tiêu",
"knowledge_chunks": "Đoạn văn bản tách từ tài liệu, phục vụ truy xuất lai toàn văn và ngữ nghĩa", "learner_profiles": "Hồ sơ thói quen học tổng hợp từ phiên học", "ai_quotas": "Hạn ngạch lượt gọi AI theo tháng, có bộ đếm giữ chỗ", "ai_quota_reservations": "Từng lượt giữ chỗ hạn ngạch hai pha", "learner_concept_masteries": "Mức thành thạo từng khái niệm qua nhiều lộ trình và lịch ôn",
"schedule_change_logs": "Nhật ký các lần thay đổi lịch", "learning_concepts": "Danh mục khái niệm chuẩn hóa để lập cột mốc và đối chiếu", "concept_prerequisites": "Quan hệ tiên quyết giữa các khái niệm", "pause_records": "Các đợt tạm dừng và số ngày đã tịnh tiến", "availability_slots": "Các khung giờ rảnh trong tuần kèm mức năng lượng",
"session_tasks": "Nhiệm vụ được học trong một phiên", "goals": "Mục tiêu học tập gốc của người học", "users": "Tài khoản, vai trò, gói, múi giờ và lựa chọn riêng tư", "availabilities": "Cấu hình thời gian rảnh Mode A hoặc Mode B", "task_dependencies": "Quan hệ phụ thuộc giữa các nhiệm vụ cùng lộ trình"}
P = lambda t, s: {f"{t}.{k.strip()}": v.strip() for k, v in (x.split("=", 1) for x in s.strip().split("\n"))}
NEW = {**P("calendar_connections", """sync_token=syncToken của Google cho lần đồng bộ gia tăng kế tiếp
channel_id=Mã kênh nhận thông báo đẩy
resource_id=Mã tài nguyên Google gắn với kênh
channel_token_hash=Bản băm token xác thực kênh
channel_expiration=Thời điểm kênh hết hạn, tác vụ nền gia hạn trước
source_calendars_json=Các lịch nguồn dùng để đọc giờ bận
sync_metadata_json=Dữ liệu phụ của quá trình đồng bộ
provider=Nhà cung cấp lịch; mã nguồn hiện chỉ có Google
external_calendar_id=Lịch đích, mặc định primary
oauth_refresh_token_encrypted=Refresh token OAuth mã hóa Fernet"""), **P("learner_memory_items", """memory_key=Khóa nhận định, duy nhất theo người dùng
value=Nội dung nhận định
category=Nhóm: PROFILE, BEHAVIORAL, KNOWLEDGE, INTERACTION
epistemic_level=Mức nhận thức
confidence=Độ tin cậy từ 0 đến 1
evidence=Bằng chứng làm cơ sở cho nhận định
observation_started_at=Bắt đầu khoảng quan sát
observation_ended_at=Kết thúc khoảng quan sát
status=Trạng thái xác nhận của người học"""), **P("learner_concept_masteries", """concept_key=Khóa khái niệm
mastery_score=Điểm thành thạo từ 0 đến 1
last_evidence_type=Loại bằng chứng gần nhất
review_interval_days=Khoảng cách ôn hiện tại (ngày)
consecutive_passes=Số lần đạt liên tiếp
next_review_at=Thời điểm nên ôn lại"""), **P("notifications", """event_id=Sự kiện nguồn, dùng để chống tạo trùng
notification_type=Loại: OVERDUE_TASK, SCHEDULE_APPLIED, SESSION_COMPLETED, BILLING_UPGRADED, BILLING_DOWNGRADED
title=Tiêu đề
content=Nội dung
resource_url=Đường dẫn tới tài nguyên liên quan
is_read=Đã đọc hay chưa
read_at=Thời điểm đọc"""), **P("user_consents", """purpose=Mục đích xử lý dữ liệu
granted=Đồng ý hoặc rút lại
policy_version=Phiên bản chính sách tại thời điểm chọn
source=Nơi ghi nhận
ip_hash=Bản băm địa chỉ IP
user_agent=Trình duyệt khi ghi nhận"""), **P("users", """email=Email đăng nhập, duy nhất không phân biệt hoa thường
password_hash=Mật khẩu băm Argon2id
full_name=Họ tên hiển thị
timezone=Múi giờ IANA, căn cứ để tính “hôm nay”
role=Vai trò
tier=Gói dịch vụ
premium_expires_at=Hạn gói Premium
is_locked=Tài khoản bị quản trị viên khóa
learner_memory_enabled=Cho phép dùng bộ nhớ người học để cá nhân hóa
analytics_consent_enabled=Đồng ý phân tích sử dụng
processing_restricted=Yêu cầu hạn chế xử lý dữ liệu
age_verified_16_plus=Đã xác nhận đủ 16 tuổi
privacy_policy_version=Phiên bản chính sách đã đồng ý
deleted_at=Thời điểm xóa, ẩn danh tài khoản"""), **P("ai_usage_logs", """action_type=Nghiệp vụ gọi AI
model_name=Mô hình đã xử lý
error_code=Mã lỗi đã chuẩn hóa
idempotency_key=Khóa lũy đẳng của từng lượt thử
audit_metadata=Dữ liệu kiểm toán chi phí: mô hình yêu cầu và thực tế, phiên bản giá, mức đầy đủ của số liệu"""), **P("webcal_tokens", """token_hash=Bản băm SHA-256 của token 32 byte ngẫu nhiên
oauth_refresh_token_encrypted=Cột dự phòng, token mã hóa Fernet
external_calendar_id=Cột dự phòng, mã lịch ngoài
rotated_at=Thời điểm đặt lại token gần nhất"""), **P("payment_transactions", """transaction_ref=Mã đơn hàng duy nhất
gateway_provider=Cổng thanh toán; mã nguồn hiện chỉ có PayOS
payment_method=Phương thức thanh toán
plan_code=Mã gói
plan_snapshot=Ảnh chụp giá và quyền lợi lúc tạo đơn
checkout_url=Liên kết trang thanh toán
qr_code_url=Liên kết ảnh QR
qr_code_data=Chuỗi dữ liệu VietQR
provider_order_id=Mã đơn phía cổng
provider_txn_id=Mã giao dịch phía cổng
payment_instructions=Thông tin chuyển khoản hiển thị cho người học
failure_reason=Lý do thất bại
late_payment_reconciled=Đã ghi nhận thanh toán đến muộn
manual_reconciled=Đã xác nhận thủ công
bank_ref_code=Mã tham chiếu ngân hàng khi xác nhận thủ công
reconciliation_reason=Lý do xác nhận thủ công
reconciled_by_admin_id=Quản trị viên thực hiện
reconciled_at=Thời điểm đối soát
expires_at=Hạn thanh toán, 15 phút sau khi tạo"""), **P("billing_plan_versions", """version=Số phiên bản, khóa chính
catalog=Danh mục gói: giá, thời hạn, quyền lợi
updated_by=Quản trị viên cập nhật"""), **P("audit_logs", """actor_user_id=Người thực hiện
target_user_id=Người dùng bị tác động
action=Mã hành động
resource_type=Loại tài nguyên
resource_id=Mã tài nguyên
reason=Lý do do người thực hiện nhập
metadata_json=Dữ liệu bổ sung, không chứa secret"""), **P("ai_provider_configs", """provider=Nhà cung cấp
model=Mô hình mặc định
base_url=Địa chỉ API
api_key_encrypted=Khóa API mã hóa Fernet
api_key_last4=4 ký tự cuối để hiển thị
model_low=Mô hình cho tác vụ nhẹ
model_medium=Mô hình cho tác vụ trung bình
model_high=Mô hình cho tác vụ nặng
input_price_per_million=Giá 1 triệu token đầu vào
cached_input_price_per_million=Giá 1 triệu token đầu vào có cache
output_price_per_million=Giá 1 triệu token đầu ra
thinking_control=Cách điều khiển mức suy luận
is_active=Bản đang có hiệu lực
version=Số phiên bản, dùng cho khóa lạc quan
updated_by_user_id=Quản trị viên cập nhật"""), **P("ai_reviews", """period_start=Ngày bắt đầu chu kỳ
period_end=Ngày kết thúc chu kỳ
milestone_id=Cột mốc được đánh giá, khi chu kỳ là MILESTONE
quantitative_summary=Số liệu tất định của chu kỳ: phút học, số phiên, tuân thủ kế hoạch, quá hạn
strengths_feedback=Nhận xét điểm mạnh
bottlenecks_feedback=Nhận xét điểm nghẽn
action_recommendations=Đề xuất hành động
action_items=Các cam kết cho kỳ tới
action_followup=Kết quả theo dõi cam kết kỳ trước
user_reflection_payload=Câu hỏi và câu trả lời phản tư
model_used=Mô hình đã dùng để viết nhận xét
generated_at=Thời điểm tạo đánh giá"""), **P("milestone_proofs", """status=Trạng thái bài; mã nguồn chỉ dùng READY, PASSED, NEEDS_REVIEW
questions=Danh sách 3 câu hỏi
answers=Câu trả lời của người học
score=Tổng điểm 0–100
confidence=Độ tin cậy của kết quả chấm, 0–1
corrective_action=Gợi ý khắc phục
submitted_at=Thời điểm nộp
attempt_no=Lần làm thứ mấy
question_meta=Vai trò, trọng số và đáp án tham chiếu của từng câu, không gửi cho client
question_scores=Điểm từng câu
answer_evidence=Trích dẫn trong câu trả lời làm căn cứ chấm
mistake_taxonomy_json=Lỗi sai theo 4 nhóm: MISSING_FOUNDATION, CONCEPT_MISCONCEPTION, PROCESS_ERROR, LACK_OF_PRACTICE
takeaway_alignment=Kết quả đối chiếu đúc kết với nội dung nhiệm vụ
grounding_snapshot=Dữ liệu nền dùng để ra đề, chấm
next_attempt_allowed_at=Thời điểm được làm lại
graded_at=Thời điểm chấm"""), **P("tasks", """estimated_minutes=Công sức ước lượng, 15–240 phút
parent_task_id=Nhiệm vụ gốc, có giá trị khi nhiệm vụ là bước nhỏ tạo từ UC-EXEC-06
concept_id=Khái niệm liên quan
learning_resources_json=Trích dẫn học liệu
scheduled_date=Ngày học; để trống nghĩa là ở Backlog
reschedule_count=Số lần dời; từ 3 thì STALLED
task_kind=Loại nhiệm vụ: học hoặc ôn tập"""), **P("roadmaps", """goal_id=Mục tiêu nguồn
planning_metadata=Dữ liệu phụ của quá trình lập kế hoạch
weekly_reschedule_budget=Số lượt dời quá hạn tối đa mỗi tuần
last_study_activity_at=Lần học hợp lệ gần nhất
reset_ritual_count=Số lần khởi động lại sau gián đoạn (UC-ADAPT-04)"""), **P("milestones", """phase_name=Tên giai đoạn
phase_order=Thứ tự giai đoạn
learning_outcomes=Kết quả học tập kỳ vọng
completion_criteria=Tiêu chí hoàn thành
estimated_effort_minutes=Công sức ước lượng
required_concepts=Khái niệm cần có
unverified_concepts=Khái niệm chưa đối chiếu được với danh mục
prerequisite_milestone_ids=Các cột mốc tiên quyết
sequence_order=Thứ tự trong lộ trình"""), **P("schedule_proposals", """proposal_type=Loại đề xuất: khởi tạo, chỉ tối ưu lịch, phục hồi, ôn tập, thủ công, mô phỏng What-if, khởi động lại
original_proposal_data=Bản gốc trước khi người học chỉnh, để đo tỷ lệ sửa
pedagogical_warnings=Góp ý sư phạm từ Tầng 3
user_edit_count=Số lần người học chỉnh sửa"""), **P("schedule_blocks", """is_protected=Khối được giữ nguyên khi tối ưu lại
external_calendar_event_id=Mã sự kiện trên Google Calendar
etag=Phiên bản sự kiện phía Google
sync_status=Trạng thái đồng bộ khối
last_synced_at=Lần đồng bộ gần nhất
placement_rationale=Lý do đặt khối vào khung giờ này"""), **P("learner_profiles", """optimal_focus_duration_mins=Thời lượng tập trung phù hợp (phút)
peak_productivity_slots=Khung giờ có tỷ lệ hoàn thành cao
estimation_bias_factor=Tỷ lệ thời gian thực tế trên ước lượng
weekly_completion_rate=Tỷ lệ hoàn thành trong tuần (%)
total_completed_sessions=Tổng số phiên hoàn thành
is_cold_start=Chưa đủ dữ liệu, dưới 3 phiên hoàn thành"""), **P("schedule_change_logs", """trigger_type=Nguồn gây thay đổi
disruption_category=Nguyên nhân gián đoạn do người học hoặc hệ thống ghi
diff_payload=Trạng thái trước và sau thay đổi
counts_toward_budget=Có tính vào ngân sách dời lịch tuần hay không"""), **P("availabilities", """daily_quotas=Số giờ học từng ngày trong tuần, dùng cho Mode A
mode=Chế độ khai báo
calendar_integration_mode=Mức tích hợp lịch ngoài"""), **P("availability_slots", """day_of_week=Ngày trong tuần, 0 là Thứ Hai
end_day_offset=1 nếu khung kéo qua nửa đêm
slot_type=Khung cho phép hoặc khung cố định
energy_level=Mức năng lượng tự khai báo"""), **P("study_sessions", """actual_minutes=Số phút học thực tế
last_heartbeat_at=Tín hiệu duy trì gần nhất
session_mode=Phiên chuẩn hoặc tối thiểu
pending_takeaway=Còn thiếu đúc kết
checkin_time_sufficiency=Check-in: đủ thời gian hay không
checkin_perceived_difficulty=Check-in: độ khó cảm nhận
checkin_focus_level=Check-in: mức tập trung"""), **P("study_notes", """content=Nội dung; đúc kết từ 30 ký tự
self_confidence=Mức tự tin 1–5
ai_evidence_score=Điểm chất lượng bằng chứng do AI chấm
alignment_flag=Mức khớp của đúc kết với nội dung nhiệm vụ"""), **P("goals", """raw_description=Mô tả mong muốn, nền tảng và bối cảnh
clarification_context=Ngữ cảnh làm rõ: dữ kiện, khoảng trống, giả định
prior_knowledge_level=Trình độ hiện tại"""), **P("task_dependencies", """predecessor_id=Nhiệm vụ phải xong trước
successor_id=Nhiệm vụ phụ thuộc
is_mandatory=Bắt buộc xong trước hay chỉ khuyến nghị"""), **P("official_schedules", """roadmap_id=Lộ trình, mỗi lộ trình một lịch chính thức
total_sessions=Tổng số phiên theo kế hoạch lúc áp dụng
total_planned_minutes=Tổng số phút theo kế hoạch lúc áp dụng
daily_workload_cap_minutes=Trần phút học mỗi ngày
stability_weight=Trọng số giữ nguyên lịch cũ khi tối ưu lại
recovery_window_days=Cửa sổ phân bổ lại phần quá hạn (ngày)
buffer_minutes_per_week=Phút dự phòng mỗi tuần"""), **P("processed_events", "event_id=Sự kiện đã xử lý\nhandler_name=Tên trình xử lý"), **P("outbox_events", """status=Trạng thái chuyển tiếp
aggregate_type=Loại đối tượng phát sinh sự kiện
event_type=Loại sự kiện miền
correlation_id=Mã truy vết từ yêu cầu HTTP tới tác vụ nền
published_at=Thời điểm chuyển tiếp thành công"""), **P("workflow_step_executions", "workflow_run_id=Quy trình cha\nai_usage_log_id=Lượt gọi LLM của bước này, nếu có\nstep_name=Tên bước"), **P("knowledge_sources", "goal_id=Mục tiêu dùng tài liệu này\nsource_type=Định dạng nguồn\nsource_uri=Nơi lưu tệp hoặc URL đã qua kiểm tra SSRF\ncontent_hash=SHA-256 của nội dung gốc\nprovenance_metadata=Thông tin nguồn gốc: số trang, kích thước, tên miền"), **P("pause_records", "pause_start_date=Ngày bắt đầu tạm dừng\npause_end_date=Ngày kết thúc tạm dừng\nshifted_days=Số ngày tạm dừng, tính cả hai đầu"), **P("session_tasks", "session_id=Phiên học\ntask_id=Nhiệm vụ")}
USED = set()


def mota(t, x):
    n = x["n"]; k = f"{t}.{n}"
    if k in NEW: USED.add(k); s = NEW[k]
    elif n in CH: s = CH[n]
    else:
        s = c(DD["D"].get(t, {}).get(n)); assert s, k
        s = re.sub(r"\s*\((?:ON DELETE|chk_|uq_|UC-\d|Migration)[^)]*\)?", "", s); s = re.sub(r",?\s*chk_\w+|\s*\(\w+ >=? \w+[^)]*\)", "", s).replace("trỏ về", "tới").strip(" ,(.;")
    for ck in ORM[t]["checks"]:
        m = re.fullmatch(rf"{n} IN \((.*)\)", ck)
        if m:
            v = [y.strip(" '") for y in m[1].split(",")]
            if not all(y in s for y in v): s += ": " + ", ".join(v)
    return s


def rang_buoc(t, x):
    r = []
    if x["pk"]: r.append("PK")
    for f in x["fk"]: r.append("FK → " + re.sub(r"\.id$", "", f if isinstance(f, str) else str(f)))
    if x["uq"] or [x["n"]] in ORM[t]["uq"]: r.append("UNIQUE")
    if not x["null"] and not x["pk"]: r.append("NOT NULL")
    return ", ".join(r)


def kiem_tra(t):
    """Ràng buộc nhiều cột và CHECK không phải liệt kê."""
    o = ["UNIQUE (" + ", ".join(u) + ")" for u in ORM[t]["uq"] if len(u) > 1]
    o += [k for k in ORM[t]["checks"] if not re.fullmatch(r"\w+ IN \(.*?\)", k) and len(k) < 175]
    return "; ".join(dict.fromkeys(o))


if __name__ == "__main__":
    assert len(ORM) == 40 and set(PUR) == set(ORM), set(PUR) ^ set(ORM)
    n = 0
    for t, v in ORM.items():
        print("##", t, "|", kiem_tra(t))
        for x in v["cols"]: n += 1; m = mota(t, x); print("  ", x["n"], x["t"], "|", rang_buoc(t, x), "|", m) if len(m) > 110 or "chk" in m or "UC-" in m else None
    print(n, "cột; mô tả không dùng:", set(NEW) - USED)

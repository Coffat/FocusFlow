"""Sơ đồ tuần tự của các use case cốt lõi, theo trình tự gọi thật trong backend/src. Chạy: python3 tuan_tu.py"""
import os, re
OUT = os.path.dirname(os.path.abspath(__file__))
def w(name, parts, body):
    icon = {"A": "actor", "B": "boundary", "C": "control", "D": "database", "P": "participant", "Q": "queue"}
    L = ["@startuml " + name, "!include _style.iuml", "hide footbox", "autonumber", "skinparam maxMessageSize 210"]
    for p in parts.strip().splitlines():
        k, a, t = p.strip().split("|"); L.append(f'{icon[k]} "{t}" as {a}')
    st, out = [], []
    for l in body.strip().splitlines():
        t = l.strip(); ind = l[: len(l) - len(l.lstrip())]
        m = re.match(r"(\w+) -> (\w+) :", t)
        if m:
            out += [l, f"{ind}activate {m[2]}"]; st.append((m[1], m[2]))
        elif re.match(r"return\b", t):
            a, b = st.pop(); out += [f"{ind}{b} --> {a} :{t[6:]}" if t[6:].strip() else "", f"{ind}deactivate {b}"]
        elif t.startswith("deactivate"):
            x = t.split()[1]
            if st and st[-1][1] == x: st.pop(); out.append(l)
        else: out.append(l)
    if st: print(name, "còn mở", st)
    out += [f"deactivate {b}" for _, b in reversed(st)]
    body = "\n".join(x for x in out if x)
    body = re.sub(r"(?ms)^ *[rh]?note\b[^\n:]*$.*?^ *end ?[rh]?note *$\n?|^ *[rh]?note\b[^\n]*:[^\n]*$\n?", "", body)
    open(f"{OUT}/{name}.puml", "w").write("\n".join(L) + "\n" + body.strip() + "\n@enduml\n")

w("tt-01-dang-nhap", """A|U|Người dùng
B|R|auth_router
C|LG|LoginUseCase
C|RF|RefreshTokenUseCase
P|UR|UserRepositoryPort
P|PH|PasswordHasher
P|TP|TokenProviderPort
P|RT|RefreshTokenRepositoryPort""", """
U -> R : POST /auth/login (email, mật khẩu)
R -> LG : execute(command)
LG -> UR : find_by_email(email)
return User hoặc None
LG -> PH : verify_password(...)
return đúng / sai
alt sai email hoặc mật khẩu
  LG --> R : InvalidCredentialsError
  R --> U : 401
else tài khoản bị khóa
  LG --> R : AccountLockedError
  R --> U : 403
else hợp lệ
  LG -> TP : create_access_token, create_refresh_token,\\nhash_token
  return cặp token
  LG -> RT : lưu băm refresh token theo family_id
  return
  return kết quả đăng nhập
  R --> U : 200 + cookie HttpOnly
end
deactivate R
== Làm mới phiên (xoay vòng refresh token) ==
U -> R : POST /auth/refresh
R -> RF : execute(command)
RF -> TP : hash_token(refresh_token)
return băm
RF -> RT : inspect_refresh_token_atomic(băm)
return trạng thái token
alt token đã bị dùng lại
  RF --> R : InvalidTokenError\\n(cả family đã bị thu hồi)
  R --> U : 401
else hợp lệ
  RF -> UR : tải người dùng, kiểm tra khóa
  return User
  RF -> TP : create_access_token, create_refresh_token
  return cặp token mới
  RF -> RT : rotate_refresh_token_atomic(cũ, mới)
  return
  return cặp token mới
  R --> U : 200 + cookie mới
end
""")

w("tt-02-thoi-gian-ranh", """A|U|Người học
B|R|availability router
C|UC|UpdateAvailability\\nUseCase
P|AP|AvailabilityProfile
P|RP|Availability\\nRepositoryPort
P|W|OutboxRepositoryPort\\n+ AsyncUnitOfWork
Q|O|Outbox relay
C|H|HandleAvailabilityUpdated\\nEventUseCase
P|PR|ScheduleProposal\\nRepositoryPort""", """
U -> R : PUT /availabilities/me
R -> UC : execute(user_id, request)
UC -> RP : get_by_user_id(user_id)
return AvailabilityProfile
UC -> AP : update_schedule(...)
note right of AP : kiểm bất biến 0,5–14 giờ/ngày,\\nkhung giờ không chồng lấn
return thêm AvailabilityUpdatedEvent
UC -> RP : save(profile)
return
UC -> W : collect_events_from(profile), commit()
return dữ liệu + outbox cùng giao dịch
return AvailabilityResponseDTO
return 200 OK
== Bất đồng bộ (planning) ==
O -> H : AvailabilityUpdatedEvent
H -> W : is_event_processed(event_id)
return chưa xử lý
loop mỗi lộ trình chưa kết thúc
  H -> H : tính lại chỉ số khả thi
  return
  opt chỉ số thay đổi
    H -> PR : discard_existing_drafts(roadmap_id)
    return
  end
end
H -> W : mark_event_processed, commit()
return
return
note over U, R : Người học tự chọn tối ưu lại lịch qua\\nPOST /roadmaps/{id}/reoptimize-schedule (0 lượt AI)
""")

w("tt-03-webhook-thanh-toan", """P|G|Cổng PayOS
B|R|billing_router
P|AD|PayOSPaymentAdapter
C|UC|SettlePayment\\nTransactionUseCase
P|PT|PaymentTransaction\\nRepositoryPort
P|TX|PaymentTransaction
P|UR|UserRepositoryPort
P|OB|OutboxRepositoryPort
P|W|AsyncUnitOfWork""", """
G -> R : POST /account/billing/webhooks/payos
R -> AD : verify_webhook(payload)
return sự kiện đã xác thực chữ ký
alt chữ ký sai
  R --> G : 401
else chữ ký đúng
  R -> UC : execute_gateway_event(event)
  UC -> PT : find_by_ref_for_update(mã đơn)
  return giao dịch (khóa dòng)
  UC -> TX : ensure_amount(số tiền, tiền tệ),\\nsettle_from_gateway(...)
  return đã đổi sang PAID / đã PAID / lỗi miền
  alt giao dịch đã PAID (webhook trùng)
    UC --> R : không đổi gì (lũy đẳng)
  else sai số tiền / chuyển trạng thái không hợp lệ
    UC --> R : lỗi miền
    R --> G : 422 / 409
  else hợp lệ
    UC -> PT : save(giao dịch)
    return
    UC -> UR : find_by_id_for_update, upgrade_user_to_premium
    return
    UC -> OB : add_events(UserUpgradedToPremiumEvent)
    return
    UC -> W : commit()
    return
    return
    R --> G : 200 OK
  end
end
""")

w("tt-04-tao-muc-tieu", """A|U|Người học
B|R|planning router
C|CG|CreateGoalAnd\\nRoadmapUseCase
C|CQ|GenerateClarification\\nQuestionsUseCase
C|SA|SubmitClarification\\nAnswersUseCase
P|GA|InformationGap\\nAnalyzer
P|Q|QuotaFacadePort
C|AI|AIExecutionManager
P|DB|Repository + UoW""", """
U -> R : gửi mục tiêu, hạn hoàn thành
R -> CG : execute(...)
CG -> DB : count_active_by_user_id(user_id)
return số lộ trình ACTIVE
note right of CG : vượt trần gói (3 / 15) thì từ chối
CG -> DB : lưu Goal, Roadmap(INITIALIZED), commit()
return
return goal, roadmap
return 201
U -> R : POST /roadmaps/goals/{id}/clarify-questions
R -> CQ : execute(...)
CQ -> DB : đọc Goal, bộ nhớ người học, thời gian rảnh
return
CQ -> GA : analyze, select_question_gaps
return khoảng trống thông tin
alt không còn gì phải hỏi
  CQ -> DB : lưu trạng thái NOT_REQUIRED, commit()
  return
  CQ --> R : không cần làm rõ (0 lượt AI)
else cần hỏi
  CQ -> Q : reserve_quota
  return reservation_id
  CQ -> AI : execute(sinh câu hỏi)
  return câu hỏi đã qua kiểm tra schema
  CQ -> Q : commit_reservation (lỗi: release_reservation)
  return
  CQ -> DB : lưu phiên làm rõ, commit()
  return
  return câu hỏi
end
return 200
U -> R : POST /roadmaps/goals/{id}/clarify-answers
R -> SA : execute(...)
SA -> DB : Goal.update_clarification, cập nhật bộ nhớ, commit()
return
return
return 200
""")

w("tt-05-sinh-cot-moc", """A|U|Người học
B|R|planning router
C|IN|InitiateMilestone\\nGenerationUseCase
P|Q|QuotaFacadePort
P|S|SseJobPort\\n(Redis)
Q|T|Taskiq worker
C|EX|ExecuteMilestone\\nGenerationUseCase
C|AI|AIExecutionManager
P|DB|Repository + UoW""", """
U -> R : POST /roadmaps/{id}/milestones/generate-jobs
R -> IN : execute(...)
IN -> Q : reserve_quota
return reservation_id
IN -> S : create_job, append_event
return job_id
IN -> DB : commit()
return
return job_id
R ->> T : execute_ai_roadmap_generation
deactivate T
return 202 + job_id
U -> S : mở luồng SSE theo job_id
deactivate S
T -> EX : execute(job_id, ...)
EX -> DB : đọc Goal, Roadmap, thời gian rảnh thực tế
return
EX -> AI : execute_stream(sinh cột mốc)
return danh sách cột mốc đúng schema
EX -> S : append_event(tiến độ)
return
alt thành công
  EX -> DB : save_many(cột mốc PENDING),\\ndiscard_existing_drafts
  return
  EX -> Q : commit_reservation
  return
  EX -> DB : commit()
  return
  EX -> S : append_event(hoàn tất)
  return
else lỗi hoặc quá thời gian
  EX -> DB : rollback()
  return
  EX -> Q : release_reservation
  return
end
return
U -> R : POST /roadmaps/{id}/milestones/approve
R -> DB : kiểm tra khả thi, Milestone.approve, commit()
return
return 200 (hoặc 409 nếu thiếu năng lực thời gian)
""")

w("tt-06-sinh-de-xuat", """A|U|Người học
B|R|planning router
C|IN|InitiateSchedule\\nProposalGeneration
P|Q|QuotaFacadePort
Q|T|Taskiq worker
C|EX|ExecuteSchedule\\nProposalGeneration
C|DE|MilestoneScoped\\nTaskDecomposer
C|VG|ProposalValidation\\nGateOrchestrator
P|DB|Repository + UoW""", """
U -> R : POST /roadmaps/{id}/proposals/generate-jobs
R -> IN : execute(...)
IN -> Q : reserve_quota
return reservation_id
return job_id
R ->> T : đưa job vào hàng đợi
deactivate T
return 202 + job_id
T -> EX : execute(job_id, ...)
EX -> DB : đọc Roadmap, cột mốc đã duyệt, hồ sơ,\\nlịch của lộ trình khác, thời gian rảnh thực tế
return
EX -> DE : decompose_and_validate(...)
note right of DE : AI phân rã nhiệm vụ theo từng cột mốc;\\nbộ xếp lịch tất định đặt khối giờ
DE -> VG : kiểm định Tầng 1 + Tầng 2 (tự sửa nếu lỗi),\\nTầng 3 tư vấn
return ValidationGateResultDTO
return kết quả hợp nhất
alt đạt
  EX -> DB : discard_existing_drafts,\\nlưu ScheduleProposal(DRAFT)
  return
  EX -> Q : commit_reservation
  return
  EX -> DB : ghi workflow run, commit()
  return
  EX --> U : SSE: hoàn tất
else PlanInfeasibleError / ProposalValidationGateError
  EX -> DB : rollback()
  return
  EX -> Q : release_reservation
  return
  EX --> U : SSE: lý do thất bại
end
deactivate EX
""")

w("tt-07-ap-dung", """A|U|Người học
B|R|planning router
C|AP|ApplySchedule\\nProposalUseCase
C|RV|IncrementalRevision\\nApplier
C|VG|ProposalValidation\\nGateOrchestrator
P|EX|ExecutionSchedule\\nSyncPort
P|DB|Repository + UoW
P|CA|CalendarSync\\nFacadePort""", """
U -> R : POST .../proposals/{id}/apply\\n(các cờ xác nhận, idempotency_key)
R -> AP : execute(...)
AP -> DB : đọc Roadmap, ScheduleProposal theo user_id
return
alt REVISION_INSERT
  AP -> RV : apply(...)
  RV -> DB : chèn task ôn tập và block, mark_applied, commit()
  return
  return
  AP --> R : kết quả
else đã áp dụng hoặc bị thay thế
  AP --> R : kết quả cũ (lũy đẳng) hoặc ProposalSupersededError (409)
else bản nháp DRAFT
  AP -> DB : thời gian rảnh và lịch bận mới nhất
  return
  AP -> VG : validate_proposal(...)
  return vi phạm, phút tràn, cảnh báo
  alt vi phạm cứng
    AP --> R : ProposalValidationGateError (422)
  else xung đột lịch bận / chưa xác nhận PARTIAL, tràn mềm
    AP --> R : 409, kèm thông tin cần xác nhận
  else hợp lệ
    AP -> DB : khóa dòng, tạo hoặc cập nhật OfficialSchedule,\\nRoadmap.activate, trừ ngân sách nếu AI_RECOVERY
    return
    AP -> EX : sync_official_schedule_tasks(...)
    return
    AP -> DB : lưu ScheduleBlock, mark_applied,\\nnhật ký đổi lịch, sự kiện outbox, commit()
    return
    AP -> CA : sync_schedule_blocks_to_google(...)
    return sau commit
    return ApplyScheduleProposalResult
  end
end
return 200 / 409 / 422
""")

w("tt-08-kiem-dinh", """C|C|Use case gọi
C|VG|ProposalValidation\\nGateOrchestrator
P|T1|Tầng 1\\n(schema)
P|T2|Tầng 2\\n(ràng buộc cứng)
P|SR|SpatioTemporal\\nRuleEngine
P|DG|DagCycleValidator
P|T3|Tầng 3\\n(LLM tư vấn)""", """
C -> VG : validate_proposal(proposal_data, availability, ...)
VG -> T1 : run_tier1_gate
return vi phạm schema
VG -> T2 : run_tier2_gate
alt Mode A
  T2 -> SR : validate_mode_a_quota
  return vi phạm hạn mức ngày
else Mode B
  T2 -> SR : validate_mode_b_slots
  return vi phạm khung giờ, phút tràn
end
T2 -> DG : kiểm tra chu trình và thứ tự thời gian
return vi phạm phụ thuộc
return vi phạm cứng, cảnh báo tràn
VG -> VG : gộp vi phạm của Tầng 1 và Tầng 2,\\ntính tỷ lệ xếp được
return
alt có vi phạm cứng hoặc tỷ lệ xếp được < 0,25
  VG --> C : không đạt + danh sách mã vi phạm
else tràn ≤ 30 phút, chưa xác nhận
  VG --> C : cần xác nhận tràn mềm
else đạt phần cứng
  VG -> T3 : run_tier3_pedagogical_judge (timeout 10 s)
  return nhận xét sư phạm
  note right of T3 : chỉ tư vấn; lỗi hoặc timeout\\nkhông chặn đề xuất
  VG --> C : ValidationGateResultDTO (đạt)
end
deactivate VG
""")

w("tt-09-phien-hoc", """A|U|Người học
B|R|sessions router
C|UC|Start / Heartbeat /\\nFinalize use case
P|TG|TakeawayGuard
P|SS|StudySession
P|ST|StudySession\\nRepositoryPort
P|TK|TaskRepositoryPort
P|BR|PlanningExecution\\nBridgePort
P|W|AsyncUnitOfWork""", """
U -> R : POST /sessions/start (task_ids, session_mode)
R -> UC : StartStudySessionUseCase.execute
UC -> ST : get_active_for_user,\\nget_latest_pending_takeaway_for_user
return
UC -> TK : list_by_ids, list_dependencies_by_roadmap_ids
return
alt đang có phiên / task bị khóa
  UC --> R : ActiveSessionExistsError hoặc TaskBlockedError
else hợp lệ
  UC -> SS : dismiss_pending_takeaway(now)\\nnếu phiên trước còn thiếu đúc kết
  return
  UC -> ST : lưu phiên IN_PROGRESS, upsert_session_task
  return
  UC -> TK : lưu Task.mark_in_progress
  return
  UC -> W : commit()
  return
end
return StudySessionViewDTO
return 201
loop mỗi 60 giây
  U -> R : POST /sessions/{id}/heartbeat
  R -> UC : HeartbeatStudySessionUseCase.execute
  UC -> SS : record_heartbeat(now, actual_minutes)
  return
  UC -> ST : lưu phiên, ghi chú nháp; commit
  return
  return
  return 200
end
U -> R : POST /sessions/{id}/finalize
R -> UC : FinalizeStudySessionUseCase.execute
UC -> TG : validate(takeaway, task_title, ...)
return đạt, hoặc TakeawayValidationFailedError\\n(422, phiên vẫn IN_PROGRESS)
UC -> SS : finalize(...)
return COMPLETED / PARTIAL_COMPLETED / CANCELLED
UC -> TK : Task.complete hoặc return_to_backlog
return
UC -> BR : sync_task_lifecycle_to_blocks,\\nrecord_study_activity_and_check_completion
return
UC -> ST : lưu đúc kết, phiên
return
UC -> W : collect_events_from, commit()
return
return StudySessionViewDTO
return 200
""")

w("tt-10-phien-gian-doan", """Q|T|Taskiq scheduler\\n(mỗi phút)
C|SW|sweep_abandoned\\n_study_sessions
D|DB|PostgreSQL
A|U|Người học
B|R|sessions router
C|RS|ResolvePending\\nTakeawayUseCase
P|TG|TakeawayGuard""", """
T -> SW : kích hoạt
SW -> DB : phiên IN_PROGRESS, tín hiệu cuối > 5 phút\\n(FOR UPDATE SKIP LOCKED)
return danh sách phiên
loop mỗi phiên
  SW -> SW : interrupted_session_qualifies
  note right of SW : đạt nếu MVS ≥ 10 phút,\\nhoặc ≥ 50% thời lượng, hoặc có task đã xong
  return
  SW -> DB : đóng phiên CANCELLED,\\npending_takeaway = kết quả trên,\\ntrả task về backlog,\\nStudySessionAbandonedEvent vào outbox
  return
end
SW -> DB : commit
return
return
== Lần mở ứng dụng kế tiếp ==
U -> R : POST /sessions/{id}/resolve-takeaway
R -> RS : execute(...)
RS -> TG : validate(takeaway, ...)
return đạt / không đạt
RS -> DB : lưu đúc kết, resolve_pending_takeaway\\n(→ PARTIAL_COMPLETED), commit
return
return StudySessionViewDTO
return 200
""")

w("tt-11-kiem-tra-cot-moc", """A|U|Người học
B|R|evaluation router
C|GE|GenerateMilestone\\nProofUseCase
C|SU|SubmitMilestone\\nProofUseCase
P|AT|ProveAttemptPolicy
P|SC|ProveScoringPolicy
C|AI|AIExecutionManager
P|DB|Repository + UoW""", """
U -> R : POST /evaluation/milestones/{id}/proofs/generate-jobs
R -> GE : execute(...)
GE -> DB : get_milestone, get_milestone_evidence
return
GE -> AT : decide(...)
return cho phép / lý do chặn
alt bị chặn (chưa xong task, còn cooldown 24 giờ, đã đạt...)
  GE --> R : ProveAttemptBlockedError
  R --> U : 409
else được phép
  GE -> AI : execute(sinh câu hỏi) — giữ và chốt quota
  return câu hỏi + đáp án chuẩn
  opt AI lỗi hoặc dữ liệu sai
    GE -> GE : dùng bộ câu hỏi tất định
    deactivate GE
  end
  GE -> DB : create_proof,\\nMilestoneProofOpenedEvent vào outbox, commit
  return
  return đề bài (không kèm đáp án chuẩn)
  R --> U : 202 + đề bài
end
deactivate R
U -> R : POST .../proofs/{proof_id}/submit
R -> SU : execute(...)
SU -> DB : get_owned_proof
return bài kiểm tra
SU -> SC : is_answered (mỗi câu ≥ 15 ký tự)
return
SU -> AI : execute(chấm từng câu theo rubric)
return điểm thô từng câu
SU -> SC : grade(...)
note right of SC : thang 40/30/30; đạt khi tổng ≥ 70\\nvà mỗi phần ≥ 40%
return ProveVerdict
SU -> DB : save_proof, cập nhật mức thành thạo,\\nMilestoneProofGradedEvent vào outbox, commit
return
return kết quả
return 200
""")

w("tt-12-danh-gia-tuan", """A|U|Người học
B|R|evaluation router
C|UC|GenerateWeekly\\nReviewUseCase
C|PL|_PeriodicReview\\nPipeline
P|MQ|WeeklyExecution\\nMetricsQueryPort
C|AI|AIExecutionManager
P|DB|Repository + UoW
Q|O|Outbox relay
C|H|HandleWeeklyReview\\nCompletedEventUseCase""", """
U -> R : POST /evaluation/weekly-reviews/generate-jobs\\n(phản tư, cam kết)
R -> UC : execute(user_id, request)
UC -> PL : chạy đường ống
PL -> MQ : số liệu phiên học, task trong tuần
return
PL -> DB : đánh giá kỳ trước
return
PL -> PL : tính xu hướng, điểm nghẽn, cam kết cũ;\\ndựng bản nhận xét tất định
return
PL -> AI : execute(diễn đạt nhận xét)
return bản nhận xét
note right of PL : AI lỗi hoặc mâu thuẫn số liệu:\\ndùng bản tất định
PL -> DB : lưu ai_reviews, cập nhật bộ nhớ,\\nWeeklyReviewCompletedEvent vào outbox, commit
return
return
return kết quả
return 202
O -> H : WeeklyReviewCompletedEvent
H -> DB : đặt lại ngân sách dời lịch tuần
return
return
note over U, H : Đánh giá không thay đổi lịch học (BUSR-12)
""")

w("tt-13-tam-dung", """A|U|Người học
B|R|planning router
C|PA|PauseRoadmap\\nUseCase
C|DO|DominoShift\\nOrchestrator
P|BR|ExecutionSchedule\\nSyncPort
P|DE|DominoShiftEngine
P|RM|Roadmap
P|EV|PauseRecordPort,\\nScheduleChangeLogPort
P|DB|Repository + UoW""", """
U -> R : POST /roadmaps/{id}/pause (ngày, lý do)
R -> PA : execute(...)
PA -> BR : has_active_study_session
return
alt đang có phiên học
  PA --> R : ActiveStudySessionBlocksPauseError
  R --> U : 409
else
  PA -> DO : execute(...)
  DO -> BR : get_tasks_for_roadmaps, phụ thuộc
  return
  DO -> DB : khối lịch hiện có, thời gian rảnh thực tế
  return
  DO -> DE : compute_shift(...)
  return ngày mới (reschedule_count giữ nguyên)
  opt tràn mềm chưa xác nhận
    DO --> R : SoftOverflowConfirmationRequiredError (409)
  end
  DO -> DB : save_all(ScheduleBlock)
  return
  DO -> BR : apply_domino_task_schedule_updates
  return
  return DominoShiftExecutionSummary
  PA -> RM : pause(...)
  return PAUSED
  PA -> EV : create_active_pause, log_schedule_change
  return
  PA -> DB : commit()
  return
  return PauseResumeRoadmapResult
  R --> U : 200
end
deactivate R
""")

w("tt-14-phuc-hoi-qua-han", """A|U|Người học
B|R|planning router
C|IN|InitiateOverdue\\nRecoveryUseCase
P|Q|QuotaFacadePort
Q|T|Taskiq worker
C|EX|ExecuteOverdue\\nRecoveryUseCase
C|AI|AIExecutionManager
P|SO|Bộ xếp lịch tất định
P|DB|Repository + UoW""", """
U -> R : POST /roadmaps/{id}/overdue-revise-jobs
R -> IN : execute(...)
IN -> DB : đọc Roadmap, task quá hạn
return
IN -> IN : ensure_recovery_allowed(roadmap, tasks, today)
return
IN -> Q : reserve_quota (1 lượt)
return reservation_id
IN -> DB : commit()
return
return job_id
R ->> T : đưa job vào hàng đợi
deactivate T
return 202 + job_id
T -> EX : execute(...)
EX -> AI : execute(chọn chiến lược, timeout 40 s)
note right of AI : AI chỉ chọn chiến lược,\\nkhông tự đặt ngày giờ
return chiến lược phục hồi
EX -> SO : build_reoptimized_draft_proposal(AI_RECOVERY)
return khối lịch mới
alt thành công
  EX -> DB : lưu ScheduleProposal(DRAFT)
  return
  EX -> Q : commit_reservation
  return
  EX --> U : SSE: hoàn tất, chờ người học Apply
else lỗi
  EX -> DB : rollback()
  return
  EX -> Q : release_reservation
  return
  EX --> U : SSE: thất bại, lịch giữ nguyên
end
deactivate EX
""")

w("tt-15-canh-bao-qua-han", """Q|T|Taskiq scheduler\\n(phút 5, 20, 35, 50)
C|SW|sweep_overdue_tasks\\n_and_anti_loop
D|DB|PostgreSQL
Q|O|relay_pending\\n_outbox_events
C|N|PersistNotification\\nUseCase
P|M|EmailServicePort
A|U|Người học""", """
T -> SW : kích hoạt
SW -> DB : người học đang ở 00:05–00:20 giờ địa phương
return
SW -> DB : task chưa xong, scheduled_date < hôm nay,\\nlộ trình ACTIVE
return
opt bắt đầu tuần mới
  SW -> DB : đặt lại ngân sách dời lịch tuần
  return
end
SW -> DB : OverdueTaskAlertEvent (một lần/người/ngày),\\nTaskStalledThresholdReachedEvent nếu dời ≥ 3 lần;\\ncommit
note right of DB : scheduled_date không bị thay đổi (BUSR-06)
return
return
O -> DB : đọc outbox_events chưa phát
return
O -> N : OverdueTaskAlertEvent
N -> DB : create_idempotent(thông báo)
return
return
O -> M : gửi email nhắc quá hạn
M --> U : email
deactivate M
""")

w("tt-16-what-if", """A|U|Người học
B|R|planning router
C|W|SimulateWhatIf\\nUseCase
P|SC|ScheduleScenario
P|SO|Bộ xếp lịch tất định
P|DB|Repository + UoW""", """
U -> R : POST /roadmaps/{id}/what-if-simulations\\n(daily_minutes, target_date)
R -> W : execute(...)
W -> DB : đọc Roadmap [đúng chủ sở hữu], bản nháp hiện có
return
alt không ACTIVE, thiếu giả định, ngày mục tiêu đã qua,\\nhoặc còn bản nháp loại khác chưa áp dụng
  W --> R : 422 hoặc 409 (UNAPPLIED_DRAFT_EXISTS)
else hợp lệ
  W -> SO : build_reoptimized_draft_proposal\\n(WHAT_IF_SIMULATION, scenario)
  SO -> SC : shape(giờ rảnh thật)
  return giờ rảnh theo giả định (không lưu)
  SO -> SO : xếp lại task chưa xong, kiểm tra ràng buộc cứng
  return
  SO -> SC : summarize(ScenarioOutcome)
  return ngày xong hiện tại, ngày xong dự kiến, độ lệch
  SO -> DB : lưu ScheduleProposal(DRAFT)
  return
  return bản nháp
end
return
note over W, SO : Không gọi LLM, không giữ chỗ hạn ngạch
return 201 + so sánh; lịch chính thức không đổi
""")

w("tt-17-khoi-dong-lai", """A|U|Người học
B|R|planning router
C|IN|InitiateReset\\nRitualUseCase
P|DR|RoadmapDormancy\\nReader
P|Q|QuotaFacadePort
Q|T|Taskiq worker
C|EX|ExecuteReset\\nRitualUseCase
C|AI|AIExecutionManager
P|SO|Bộ xếp lịch tất định
P|DB|Repository + UoW""", """
U -> R : POST /roadmaps/{id}/reset-ritual-jobs\\n(strategy, disruption_category, target_date?)
R -> IN : execute(...)
IN -> DR : read(roadmap, now)
return is_dormant, idle_days
IN -> IN : ensure_reset_allowed(...)
return
IN -> Q : reserve_quota (1 lượt)
return reservation_id
return job_id
R ->> T : đưa job vào hàng đợi
deactivate T
return 202 + job_id
T -> EX : execute(...)
EX -> EX : kiểm tra lại điều kiện
return
EX -> AI : execute(reset-ritual-coach, timeout 40 s)
note right of AI : AI chọn mức tải, độ dài buổi,\\nchặng nên để sau
return ResetPlanLLMOutput
opt RESCOPE
  EX -> EX : choose_deferred_milestones(...)
  return chặng để sau, đã kiểm phụ thuộc
end
EX -> SO : build_reoptimized_draft_proposal\\n(POST_FAILURE_RESET, scenario)
SO -> DB : lưu ScheduleProposal(DRAFT)
return
SO -> Q : commit_reservation
return
return bản nháp
alt thành công
  EX --> U : SSE: hoàn tất, chờ người học Apply
else lỗi ở bất kỳ bước nào
  EX -> DB : rollback()
  return
  EX -> Q : release_reservation
  return
  EX --> U : SSE: thất bại, lịch giữ nguyên
end
deactivate EX
""")

w("tt-18-chia-nho", """A|U|Người học
B|R|execution router
C|SG|SuggestMicroSteps\\nUseCase
C|AI|AIExecutionManager
C|SP|SplitTaskUseCase
P|T|Task
P|DB|Repository + UoW
P|BR|PlanningExecution\\nBridgePort""", """
U -> R : POST /tasks/{id}/micro-step-suggestions
R -> SG : execute(user_id, task_id)
SG -> DB : đọc Task
return
SG -> T : ensure_can_split()
return
SG -> AI : execute(task-micro-stepper, timeout 30 s)
note right of AI : RESERVE, gọi LLM,\\nCOMMIT hoặc RELEASE
return 2–3 bước, mỗi bước 15–30 phút
return MicroStepSuggestionDTO
return 200, chưa lưu gì
U -> U : xem, sửa các bước
return
U -> R : POST /tasks/{id}/micro-steps
R -> SP : execute(user_id, task_id, steps)
SP -> DB : khóa Task (FOR UPDATE)
return
SP -> T : hand_over_to_steps(phút của các bước)
return còn phần dư hay không
SP -> BR : đọc khối lịch của chính Task
return các khung giờ sắp tới
SP -> SP : place_in_order(bước, khung giờ)
return
SP -> DB : lưu bước nhỏ, Task gốc, phụ thuộc
return
SP -> BR : sync_task_lifecycle_to_blocks(...)
return
SP -> DB : ghi schedule_change_logs; commit()
return
return SplitTaskResultDTO
return 201 + các bước và Task gốc
""")

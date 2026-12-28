# Bước 11 — Ma trận truy vết

> Yêu cầu → Use case → Activity / Sequence → Lớp chính → Bảng → Bằng chứng kiểm thử.
> Cột **Kiểm thử** chỉ ghi tệp tìm thấy theo tên trong `backend/tests/` (19/12/2026); "—" nghĩa là **chưa tìm thấy theo tên**, không có nghĩa là chắc chắn chưa có test. Mọi UC có activity `04-activity/<phân hệ>/act-<UC>.puml`, BCE `06-bce/<phân hệ>/bce-<UC>.puml` và sequence `07-sequence/<phân hệ>/seq-<UC>.puml`.

## 11.1 Ma trận

| UC | Yêu cầu | Control (UseCase) chính | Entity / Domain Service | Bảng | Kiểm thử |
|---|---|---|---|---|---|
| UC-ACC-01 | FR-AUTH-001 | RequestRegisterOtpUseCase, VerifyRegisterOtpUseCase | User, PasswordHasher | users, ai_quotas | test_otp_auth_workflow, test_registration_otp_policy |
| UC-ACC-02 | FR-AUTH-002, FR-ADM-001 | LoginUseCase, RefreshTokenUseCase, GoogleAuthUseCase | User, SessionPolicy | users | test_auth_workflow, test_auth_cookie_and_jwt_hardening, test_google_auth_api, test_admin_session_and_audit |
| UC-ACC-03 | FR-AUTH-004 | Request/Verify/ConfirmPasswordReset* | User | users | test_*password_reset* |
| UC-ACC-04 | FR-AUTH-005 | ChangePasswordUseCase | User | users | — |
| UC-ACC-05 | FR-AUTH-003 | UpdateProfileUseCase | User | users | test_account_core_endpoints_and_weekly_snapshot |
| UC-ACC-06 | FR-AVAIL-001..003 | UpdateAvailabilityUseCase | Availability, HybridAvailabilityRuleEngine | availabilities, availability_slots | test_availability_api, test_hybrid_availability_rule_engine, test_mode_a_quota_validation |
| UC-ACC-07 | FR-PROFILE-001 | Update/Reset/ListLearnerMemoryUseCase | LearnerMemoryItem | learner_memory_items | test_learner_memory, test_learner_memory_scope |
| UC-ACC-08 | FR-NOTIF-001 | ListNotificationsUseCase, MarkNotificationRead* | Notification | notifications | test_notifications_integration |
| UC-ACC-09 | FR-PROFILE-002 | DeleteAccountUseCase | User | users, payment_transactions, outbox_events | test_delete_account_use_case, test_account_deleted_consumer |
| UC-ACC-10 | FR-QUOTA-002 | CreateBillingCheckoutUseCase | PaymentTransaction | payment_transactions, billing_plan_versions | test_billing_integration, test_billing_hardening |
| UC-ACC-11 | FR-QUOTA-002, BUSR-11 | SettlePaymentTransactionUseCase | PaymentTransaction, PaymentPolicy | payment_transactions, users, ai_quotas | test_billing_webhook_security, test_payment_policy |
| UC-ACC-12 | FR-QUOTA-001/002, OS-02/04 | ResetMonthlyAIQuota, DowngradeExpiredPremiumUsers, ExpirePendingPayments, ExpireStaleQuotaReservations | AIQuota, AIQuotaReservation | ai_quotas, ai_quota_reservations | test_quota_sweeper_integration, test_quota_reservation_property, test_*downgrade* |
| UC-ACC-13 | FR-PRIVACY-001 | ExportAccountDataUseCase | User (+ Query Port) | nhiều bảng (đọc), audit_logs | test_*export* |
| UC-ACC-14 | FR-PRIVACY-002 | AcceptConsents, UpdatePrivacySettings, PurgeAiMemory | UserConsent | user_consents, audit_logs | — |
| UC-PLAN-01 | FR-GOAL-001/002, BUSR-01 | CreateGoalAndRoadmap, GenerateClarificationQuestions, SubmitClarificationAnswers | Goal, Roadmap | goals, roadmaps | test_ai_roadmap_clarification |
| UC-PLAN-02 | FR-GOAL-003 | CreateKnowledgeSource, IngestKnowledgeSource | KnowledgeSource | knowledge_sources, knowledge_chunks | test_*knowledge* (5 tệp) |
| UC-PLAN-03 | FR-PLAN-001 | Initiate/ExecuteMilestoneGeneration, ApproveMilestones | Milestone | milestones | test_*milestone* (7 tệp), test_multi_wave_long_roadmap |
| UC-PLAN-04 | FR-PLAN-002, FR-AI-001/002 | Initiate/ExecuteScheduleProposalGeneration | ScheduleProposal, SpatioTemporalRuleEngine | schedule_proposals | test_roadmap_schedule_separation, test_skills_and_task_decomposer |
| UC-PLAN-05 | FR-PLAN-003, BUSR-02/04, OS-03 | ApplyScheduleProposalUseCase | ScheduleProposal, OfficialSchedule, Roadmap | official_schedules, schedule_blocks, schedule_change_logs | test_*apply* (2 tệp), test_weekly_schedule_invariants |
| UC-PLAN-06 | FR-PLAN-002 | SimulateWhatIfUseCase | ScheduleProposal | schedule_proposals | test_schedule_scenarios, test_scenarios_and_micro_steps_postgres_e2e |
| UC-PLAN-07 | FR-PLAN-004 | SaveManualRoadmapPlanUseCase | Milestone, ScheduleProposal | milestones, schedule_proposals | test_roadmaps_and_ai_planning_api |
| UC-PLAN-08 | FR-PLAN-006 | List/Get/Update/ArchiveRoadmap | Roadmap | roadmaps | test_roadmaps_and_ai_planning_api |
| UC-PLAN-09 | FR-PLAN-005, BUSR-03/05, FR-TASK-003 | ProposalValidationGateOrchestrator | SpatioTemporalRuleEngine, DagCycleValidator | — (không ghi) | test_*validation_gate* (2 tệp), test_pr_d_scheduler_calendar_allocator |
| UC-PLAN-10 | FR-TASK-001/003 | CreateManualTask, UpdateTask, Add/DeleteTaskDependency | Task, DagCycleValidator | tasks, task_dependencies | — |
| UC-EXEC-01 | FR-SCHEDULE-001, FR-SESSION-001 | GetTodayFocus, GetWeeklySchedule, GetBacklogTasks | Task, BacklogPriorityRanker | tasks | test_weekly_schedule_invariants |
| UC-EXEC-02 | FR-SCHEDULE-001, FR-TASK-002, FR-ADAPT-003 | RescheduleTask, BatchMoveToBacklog | Task | tasks, schedule_change_logs | — |
| UC-EXEC-03 | FR-TASK-001 | CompleteTask, ReopenTask | Task | tasks | — |
| UC-EXEC-04 | FR-SESSION-001..003, OS-01 | Start/Heartbeat/FinalizeStudySession | StudySession, TakeawayGuard | study_sessions, session_tasks, study_notes | test_session_decision_table, test_*takeaway* |
| UC-EXEC-05 | FR-SESSION-001, OS-01 | Start/FinalizeStudySession (MVS) | StudySession | study_sessions | test_session_decision_table |
| UC-EXEC-06 | FR-TASK-001, FR-ADAPT-003 | SuggestMicroStepsUseCase, SplitTaskUseCase | Task | tasks, task_dependencies, schedule_blocks, schedule_change_logs | test_micro_steps, test_scenarios_and_micro_steps_postgres_e2e |
| UC-EXEC-07 | FR-SESSION-003, OS-07 | sweep_abandoned_study_sessions, ResolvePendingTakeaway | StudySession | study_sessions | test_*abandoned* |
| UC-EXEC-08 | FR-CALENDAR-002 | Initiate/HandleGoogleCalendarOAuth*, Disconnect* | CalendarConnection | calendar_connections | test_calendar_oauth_security |
| UC-EXEC-09 | FR-AVAIL-003, FR-CALENDAR-002, BUSR-08 | ProcessGoogleCalendarWebhook, ReconcileCalendarConnections, SyncScheduleBlocksToGoogle | CalendarConnection | calendar_connections, schedule_blocks | test_calendar_sync, test_calendar_two_way_sync |
| UC-EXEC-10 | FR-CALENDAR-001..003, OS-05 | ExportUserCalendarIcs, RotateWebcalToken, GetWebcalIcsFeed | WebcalToken, IcsBuilder | webcal_tokens | test_*webcal*, test_*ics* |
| UC-EVAL-01 | FR-REPORT-001 | GetAnalyticsSummary, GetEvidenceTimeline | — (Query Port) | đọc nhiều bảng | test_account_core_endpoints_and_weekly_snapshot |
| UC-EVAL-02 | FR-REPORT-003 | Generate/SubmitMilestoneProof | MilestoneProof, ProveAttemptPolicy, ProveScoringPolicy | milestone_proofs | test_*prove* (7 tệp) |
| UC-EVAL-03 | FR-REPORT-003 | ProposeRevisionBlockUseCase | ScheduleProposal | schedule_proposals | test_revision_proposal_postgres_e2e |
| UC-EVAL-04 | FR-REPORT-002, BUSR-12 | GenerateWeeklyReviewUseCase | AIReview, ReviewInsights | ai_reviews | test_periodic_review_v2, test_review_insights |
| UC-EVAL-05 | FR-REPORT-004 | GenerateMonthlyReviewUseCase | AIReview | ai_reviews | test_monthly_review_eval |
| UC-ADAPT-01 | FR-PAUSE-001/002, BUSR-07 | PauseRoadmapUseCase, DominoShiftOrchestrator | Roadmap, DominoShiftEngine | roadmaps, pause_records, tasks | test_*pause* (3), test_*domino* (3) |
| UC-ADAPT-02 | FR-PAUSE-001/002 | ResumeRoadmapUseCase | Roadmap, PauseRecord | roadmaps, pause_records | test_*resume* (2) |
| UC-ADAPT-03 | FR-ADAPT-001..003 | InitiateOverdueRecoveryUseCase | Roadmap, Task | schedule_proposals | test_*overdue* (2), test_planning_budget_pause_history_and_weekly_review |
| UC-ADAPT-04 | FR-ADAPT-003 | InitiateResetRitualUseCase, ExecuteResetRitualUseCase | Roadmap | schedule_proposals, roadmaps | test_schedule_scenarios, test_scenarios_and_micro_steps_postgres_e2e |
| UC-ADAPT-05 | FR-ADAPT-001, BUSR-06 | sweep_overdue_tasks_and_anti_loop, PersistNotification | Task | tasks, notifications, outbox_events | test_*overdue* |
| UC-ADAPT-06 | FR-PROFILE-001 | AggregateSrlProfileUseCase | LearnerProfile | learner_profiles | test_*srl_profile* |
| UC-ADM-01 | FR-ADM-002, BUSR-11 | AdminListUsers, AdminSetUserLock, AdminRevealUserPii | User | users, audit_logs | test_admin_users_use_cases, test_admin_role_guard |
| UC-ADM-02 | FR-ADM-002, OS-04 | AdminChangeUserTier, AdminUpdateUserQuota | User, AIQuota | users, ai_quotas | test_admin_users_use_cases |
| UC-ADM-03 | FR-ADM-002 | AdminGatewayReconcile, AdminReconcilePayment | PaymentTransaction | payment_transactions | test_admin_gateway_reconcile |
| UC-ADM-04 | FR-ADM-003 | AdminGetOperationsDashboard, ComputeAdminAIQualityTelemetry, AdminInspectOutbox | — | ai_usage_logs, payment_transactions, outbox_events | test_admin_dashboard_use_case, test_admin_telemetry_endpoint_integration |
| UC-ADM-05 | FR-ADM-004 | admin_ai_config_router, AIConfigResolver | AIProviderConfig | ai_provider_configs | test_*ai_config* |
| UC-ADM-06 | FR-ADM-005 | AdminUpdateBillingCatalogUseCase | BillingPlanVersion | billing_plan_versions | test_admin_catalog_and_outbox |

## 11.2 Kiểm tra độ phủ

| Tiêu chí | Kết quả |
|---|---|
| Mọi FR trong SRS có UC | ✅ 50/50 FR (bảng `01-requirements`) |
| Mọi UC có đặc tả | ✅ 51/51 (`03-specification/`) |
| Mọi UC có activity | ✅ 51/51 |
| Mọi UC có BCE | ✅ 51/51 |
| Mọi UC có sequence | ✅ 51/51 |
| Mọi thông điệp gửi tới UseCase/Entity/Domain Service có phương thức ở design class | ✅ cho các lớp vẽ trong `08-design-class`; Port chỉ vẽ phương thức chính |
| Mọi entity domain có bảng | ✅ (Value object `DailyCheckin` → cột; `TaskDependency`, `SessionTask`, `ConceptPrerequisite` → bảng trung gian) |
| Mọi bảng có entity | ✅ trừ bảng kỹ thuật (`outbox_events`, `processed_events`, `workflow_runs`, `workflow_step_executions`) — chỉ ở design/ERD |
| Mọi lớp có trạng thái có state machine | ✅ 10 lớp; chưa vẽ `PauseRecord`, `CalendarConnection`, `WorkflowRun` (trạng thái đơn giản) |

## 11.3 Chỗ còn thiếu (cần chủ sở hữu quyết định)

1. UC-EXEC-06 và UC-ADAPT-04 đã có use case backend; sơ đồ và đặc tả đã cập nhật theo mã nguồn.
2. **7 yêu cầu bổ sung** đã được cấp mã FR trong SRS v1.8 (`FR-AUTH-005`, `FR-NOTIF-001`, `FR-PRIVACY-001..002`, `FR-REPORT-004`, `FR-ADM-004..005`).
3. **Test theo tên chưa thấy** cho UC-ACC-04, UC-ACC-14, UC-PLAN-10, UC-EXEC-02, UC-EXEC-03 — cần rà theo nội dung test, có thể đã được phủ trong test tích hợp.
4. `docs/database/schema.sql` đã có `user_consents`, `audit_logs`, `users.deleted_at`.

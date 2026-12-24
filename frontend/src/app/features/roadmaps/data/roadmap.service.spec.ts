import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Subject } from 'rxjs';
import { mapRawTasksToProposedItems, RoadmapService } from './roadmap.service';
import { AiSseService, AiStreamChunkEvent } from '@core/services/ai-sse.service';
import { AppToastService } from '@core/services/app-toast.service';
import { API_ENDPOINTS } from '@core/constants/api-endpoints';
import {
  ApplyScheduleProposalResponse,
  MilestoneListResponse,
  RoadmapDetailResponse,
  RoadmapResponse,
  ScheduleProposalResponse,
  SseJobTicketResponse,
} from '../models/roadmap.model';

describe('RoadmapService (WBS 6.3 AI Planning & Approval Store)', () => {
  it('khởi tạo nhiệm vụ mới không kèm học liệu giả', () => {
    service.addEditableTask({ title: 'Học kiến trúc' });
    expect(service.editableTasks()[0].learning_resources).toEqual([]);
    expect(service.proposalDirty()).toBe(true);
  });

  it('không tạo nguồn học liệu giả khi phản hồi AI thiếu URL', () => {
    const tasks = mapRawTasksToProposedItems([{
      task_id: 'task-1',
      title: 'Học kiến trúc',
      estimated_minutes: 60,
      learning_resources: [{ title: 'Nguồn không hợp lệ' }],
    }]);
    expect(tasks[0].learning_resources).toEqual([]);
    expect(tasks[0].scheduled_date).toBeNull();
  });

  let service: RoadmapService;
  let httpTesting: HttpTestingController;
  let aiSseService: AiSseService;

  const mockRoadmap: RoadmapResponse = {
    id: '018f0000-0000-7000-8000-000000000001',
    user_id: '018f0000-0000-7000-8000-000000000099',
    goal_id: '018f0000-0000-7000-8000-000000000010',
    title: 'Lộ trình FastAPI & Angular 21',
    description: 'Xây dựng hệ thống Modular Monolith',
    status: 'INITIALIZED',
    start_date: '2026-11-02',
    target_date: '2026-12-30',
    weekly_reschedule_budget: 3,
    weekly_reschedule_used: 0,
    weekly_reschedule_remaining: 3,
    is_dormant: false,
    idle_days: 0,
    reset_ritual_count: 0,
    created_at: '2026-10-30T08:00:00Z',
    updated_at: '2026-10-30T08:00:00Z',
    goal: {
      id: '018f0000-0000-7000-8000-000000000010',
      user_id: '018f0000-0000-7000-8000-000000000099',
      title: 'Lộ trình FastAPI & Angular 21',
      raw_description: 'Xây dựng hệ thống Modular Monolith',
      target_date: '2026-12-30',
      status: 'ACTIVE',
      prior_knowledge_level: 'BEGINNER',
      clarification_context: null,
      created_at: '2026-10-30T08:00:00Z',
      updated_at: '2026-10-30T08:00:00Z',
    },
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        RoadmapService,
        AiSseService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    service = TestBed.inject(RoadmapService);
    httpTesting = TestBed.inject(HttpTestingController);
    aiSseService = TestBed.inject(AiSseService);
  });

  afterEach(() => {
    service.closeActiveStream();
    httpTesting.verify();
  });

  it('tạo mới Goal & Roadmap (UC-07) và kích hoạt phỏng vấn chẩn đoán AI (FR-GOAL-002)', () => {
    service.createRoadmap({
      title: 'Lộ trình FastAPI & Angular 21',
      description: 'Xây dựng hệ thống Modular Monolith',
      goal_title: 'Lộ trình FastAPI & Angular 21',
      goal_description: 'Xây dựng hệ thống Modular Monolith',
      prior_knowledge_level: 'BEGINNER',
      start_date: '2026-11-02',
      target_date: '2026-12-30',
    });

    const req = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.BASE);
    expect(req.request.method).toBe('POST');
    expect(req.request.withCredentials).toBe(true);
    expect(req.request.body.prior_knowledge_level).toBe('BEGINNER');
    req.flush(mockRoadmap);

    const clarifyReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.CLARIFY_QUESTIONS(mockRoadmap.goal_id)
    );
    expect(clarifyReq.request.method).toBe('POST');
    clarifyReq.flush({
      questions: [
        {
          question_id: 'q1',
          text: 'Bạn đã từng học lập trình Python trước đây chưa?',
          question_type: 'single_choice',
          options: [
            { id: 'none', label: 'Chưa từng' },
            { id: 'basic', label: 'Đã học cơ bản' },
            { id: 'advanced', label: 'Thành thạo' },
          ],
        },
      ],
    });

    expect(service.roadmaps().length).toBe(1);
    expect(service.selectedRoadmapDetail()?.id).toBe(mockRoadmap.id);
    expect(service.activeStep()).toBe(1);
    expect(service.clarificationQuestions().length).toBe(1);
    expect(service.successMessage()).toContain('Đã khởi tạo');
  });

  it('hỗ trợ trả lời phỏng vấn chẩn đoán hoặc bỏ qua (FR-GOAL-002)', () => {
    service.submitClarificationAnswers(mockRoadmap.goal_id, [
      { question_id: 'q1', question_text: 'Python?', answer: 'Đã học cơ bản' },
    ]);
    expect(service.isSubmittingAnswers()).toBe(true);

    const ansReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.CLARIFY_ANSWERS(mockRoadmap.goal_id)
    );
    expect(ansReq.request.method).toBe('POST');
    expect(ansReq.request.body.answers[0].answer).toBe('Đã học cơ bản');
    ansReq.flush({
      goal_id: mockRoadmap.goal_id,
      clarification_context: 'Học viên đã có nền tảng Python cơ bản.',
      message: 'Updated',
    });

    expect(service.isSubmittingAnswers()).toBe(false);
    expect(service.clarificationContext()).toBe('Học viên đã có nền tảng Python cơ bản.');
    expect(service.activeStep()).toBe(2);

    // Test skip clarification
    service.setActiveStep(1);
    service.skipClarification();
    expect(service.activeStep()).toBe(1);
    expect(service.clarificationStatus()).toBe('ERROR');
  });

  it('sinh Cột mốc bằng AI qua 2-Stage SSE, theo dõi retry và phê duyệt Cột mốc (FR-PLAN-001)', () => {
    const stream$ = new Subject<AiStreamChunkEvent<unknown>>();
    vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(stream$.asObservable());

    service.selectedRoadmapDetail.set({
      ...mockRoadmap,
      milestones: [],
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: null,
    });

    service.generateMilestonesWithAi(mockRoadmap.id);

    const postReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS(mockRoadmap.id)
    );
    expect(postReq.request.method).toBe('POST');
    expect(postReq.request.headers.has('Idempotency-Key')).toBe(true);
    expect(postReq.request.body.generation_strategy).toBe('FULL_SCOPE');

    const ticket: SseJobTicketResponse = {
      job_id: '018f0000-0000-7000-8000-000000000111',
      reservation_id: '018f0000-0000-7000-8000-000000000222',
      roadmap_id: mockRoadmap.id,
      job_type: 'MILESTONE_GEN',
      status: 'RESERVED',
      stream_url: '/api/v1/roadmaps/jobs/018f0000-0000-7000-8000-000000000111/stream',
      jobId: '018f0000-0000-7000-8000-000000000111',
      reservationId: '018f0000-0000-7000-8000-000000000222',
      streamUrl: '/api/v1/roadmaps/jobs/018f0000-0000-7000-8000-000000000111/stream',
    };
    postReq.flush(ticket);

    // Emit stage -> validation_retry -> completed
    stream$.next({
      eventType: 'stage',
      stage: 'STREAMING',
      progress: 35,
      deltaText: 'Đang phân rã cột mốc...',
    });
    expect(service.sseProgress().isStreaming).toBe(true);
    expect(service.sseProgress().progress).toBe(35);

    stream$.next({
      eventType: 'validation_retry',
      stage: 'VALIDATING_TIER_1_2_3',
      progress: 65,
      retry_attempt: 1,
      deltaText: 'Tự động điều chỉnh cấu trúc cột mốc #1',
    });
    expect(service.sseProgress().retryCount).toBe(1);

    const generatedMilestones = [
      {
        id: 'ms-1',
        roadmap_id: mockRoadmap.id,
        sequence_order: 1,
        title: 'Chặng 1: Domain Model',
        description: 'Thiết kế Aggregate',
        estimated_effort_minutes: 60,
        status: 'PENDING',
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      },
      {
        id: 'ms-2',
        roadmap_id: mockRoadmap.id,
        sequence_order: 2,
        title: 'Chặng 2: Use Cases & Ports',
        description: 'Xây dựng tầng Application',
        estimated_effort_minutes: 60,
        status: 'PENDING',
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      },
      {
        id: 'ms-3',
        roadmap_id: mockRoadmap.id,
        sequence_order: 3,
        title: 'Chặng 3: Presentation & UI',
        description: 'Kết nối OpenAPI & Angular 21',
        estimated_effort_minutes: 60,
        status: 'PENDING',
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      },
    ];

    stream$.next({
      eventType: 'completed',
      stage: 'COMPLETED',
      progress: 100,
      payload: {
        roadmap_id: mockRoadmap.id,
        milestones: generatedMilestones,
      },
    });
    stream$.complete();

    const detailReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockRoadmap.id));
    detailReq.flush({
      ...mockRoadmap,
      milestones: generatedMilestones,
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: null,
    } satisfies RoadmapDetailResponse);

    expect(service.sseProgress().isStreaming).toBe(false);
    expect(service.milestones().length).toBe(3);
    expect(service.areMilestonesApproved()).toBe(false);

    // Reorder milestone and approve
    service.moveEditableMilestone(1, 'UP');
    expect(service.editableMilestones()[0].title).toBe('Chặng 2: Use Cases & Ports');
    expect(service.editableMilestones()[0].sequence_order).toBe(1);

    service.approveMilestones(mockRoadmap.id);
    const approveReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockRoadmap.id)
    );
    expect(approveReq.request.method).toBe('POST');

    const approvedList: MilestoneListResponse = {
      roadmap_id: mockRoadmap.id,
      milestones: generatedMilestones.map(m => ({ ...m, status: 'APPROVED' })),
    };
    approveReq.flush(approvedList);

    expect(service.areMilestonesApproved()).toBe(true);
    expect(service.activeStep()).toBe(3);
  });

  it('hiển thị lỗi timeout thực từ server thay vì báo mất kết nối SSE', () => {
    const stream$ = new Subject<AiStreamChunkEvent<unknown>>();
    vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(stream$.asObservable());

    service.generateMilestonesWithAi(mockRoadmap.id);
    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS(mockRoadmap.id))
      .flush({
        job_id: 'job-timeout-1',
        reservation_id: 'reservation-timeout-1',
        roadmap_id: mockRoadmap.id,
        job_type: 'MILESTONE_GEN',
        status: 'RESERVED',
        stream_url: '/api/v1/roadmaps/jobs/job-timeout-1/stream',
        jobId: 'job-timeout-1',
        reservationId: 'reservation-timeout-1',
        streamUrl: '/api/v1/roadmaps/jobs/job-timeout-1/stream',
      } satisfies SseJobTicketResponse);

    stream$.next({
      eventType: 'failed',
      stage: 'FAILED',
      progress: 100,
      code: 'AI_GATEWAY_TIMEOUT',
      message: 'AI mất quá nhiều thời gian phản hồi. Vui lòng thử lại.',
    });
    stream$.complete();

    expect(service.errorMessage()).toBe(
      'AI mất quá nhiều thời gian phản hồi. Vui lòng thử lại.'
    );
    expect(service.sseProgress().isStreaming).toBe(false);
    expect(service.sseProgress().stage).toBe('FAILED');
  });

  it('sinh Đề xuất Lịch học AI (UC-08) qua 2-Stage SSE và chỉnh sửa nhiệm vụ với updateProposal (UC-12)', () => {
    const stream$ = new Subject<AiStreamChunkEvent<unknown>>();
    vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(stream$.asObservable());

    service.generateScheduleProposalWithAi(mockRoadmap.id);

    const postReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSALS_GENERATE_JOBS(mockRoadmap.id)
    );
    expect(postReq.request.method).toBe('POST');
    expect(postReq.request.headers.has('Idempotency-Key')).toBe(true);

    postReq.flush({
      job_id: 'job-prop-1',
      reservation_id: 'res-prop-1',
      roadmap_id: mockRoadmap.id,
      job_type: 'SCHEDULE_PROPOSAL_GEN',
      status: 'RESERVED',
      stream_url: '/api/v1/roadmaps/jobs/job-prop-1/stream',
      jobId: 'job-prop-1',
      reservationId: 'res-prop-1',
      streamUrl: '/api/v1/roadmaps/jobs/job-prop-1/stream',
    } satisfies SseJobTicketResponse);

    const mockProposal: ScheduleProposalResponse = {
      id: 'prop-ai-1',
      roadmap_id: mockRoadmap.id,
      user_id: mockRoadmap.user_id,
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL',
      scheduled_tasks_count: 1,
      unscheduled_tasks_count: 0,
      tasks: [
        {
          task_id: 't-1',
          milestone_id: 'ms-1',
          title: 'Xây dựng Validation Gate',
          task_type: 'PRACTICE',
          estimated_minutes: 60,
          scheduled_date: '2026-11-02',
          scheduled_start: '2026-11-02T19:30:00Z',
          scheduled_end: '2026-11-02T20:30:00Z',
        },
      ],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [],
      advisory_warnings: [],
      diff_summary: {
        preserved_completed_tasks_count: 1,
        replaceable_pending_tasks_count: 0,
        inserted_tasks_count: 1,
      },
      proposal_data: {},
      applied_at: null,
      created_at: '2026-10-30T08:00:00Z',
      updated_at: '2026-10-30T08:00:00Z',
    };

    stream$.next({
      eventType: 'completed',
      stage: 'COMPLETED',
      progress: 100,
      payload: { proposal_id: mockProposal.id },
    });
    stream$.complete();

    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.PROPOSALS_CURRENT(mockRoadmap.id))
      .flush(mockProposal);
    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockRoadmap.id)).flush({
      ...mockRoadmap,
      milestones: [],
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: mockProposal,
    });

    expect(service.currentProposal()?.id).toBe('prop-ai-1');
    expect(service.editableTasks().length).toBe(1);
    expect(service.editableTasks()[0].scheduled_start).toBe('19:30');

    // Edit task duration to 90 minutes and save via updateProposal
    service.updateEditableTask(0, { estimated_minutes: 90 });
    service.updateProposal(mockRoadmap.id, mockProposal.id);

    const putReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSAL_UPDATE(mockRoadmap.id, mockProposal.id)
    );
    expect(putReq.request.method).toBe('PUT');
    expect(putReq.request.body.tasks[0].estimated_minutes).toBe(90);

    putReq.flush({
      ...mockProposal,
      tasks: [
        {
          ...mockProposal.tasks![0],
          estimated_minutes: 90,
        },
      ],
    });

    expect(service.editableTasks()[0].estimated_minutes).toBe(90);
    expect(service.successMessage()).toBe('Đã kiểm tra và lưu bản nháp đề xuất lịch học!');
  });

  it('kiểm soát chặt chẽ cổng Soft Overflow (BUSR-04) trước khi cho phép Apply ScheduleProposal', () => {
    const proposalWithSoftOverflow: ScheduleProposalResponse = {
      id: 'prop-001',
      roadmap_id: mockRoadmap.id,
      user_id: mockRoadmap.user_id,
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: true,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL',
      scheduled_tasks_count: 1,
      unscheduled_tasks_count: 0,
      tasks: [
        {
          task_id: 'task-1',
          milestone_id: 'ms-1',
          title: 'Thực hành Spatio-Temporal Engine',
          task_type: 'PRACTICE',
          estimated_minutes: 90,
          scheduled_date: '2026-11-02',
          scheduled_start: '20:15',
          scheduled_end: '21:45',
        },
      ],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [
        {
          task_index: 0,
          task_title: 'Thực hành Spatio-Temporal Engine',
          scheduled_date: '2026-11-02',
          overflow_minutes: 15,
          message: 'Nhiệm vụ cuối ngày vượt khung giờ 15 phút (≤ 30 phút cho phép).',
        },
      ],
      advisory_warnings: [],
      diff_summary: {
        preserved_completed_tasks_count: 2,
        replaceable_pending_tasks_count: 1,
        inserted_tasks_count: 1,
      },
      proposal_data: {},
      applied_at: null,
      created_at: '2026-10-30T08:00:00Z',
      updated_at: '2026-10-30T08:00:00Z',
    };

    service.selectedRoadmapDetail.set({
      ...mockRoadmap,
      milestones: [
        {
          id: 'ms-1',
          roadmap_id: mockRoadmap.id,
          sequence_order: 1,
          title: 'Chặng 1',
          description: null,
          estimated_effort_minutes: 60,
          status: 'APPROVED',
          created_at: '2026-10-30T08:00:00Z',
          updated_at: '2026-10-30T08:00:00Z',
        },
      ],
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: proposalWithSoftOverflow,
    });

    service.loadCurrentProposal(mockRoadmap.id);
    const getPropReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSALS_CURRENT(mockRoadmap.id)
    );
    getPropReq.flush(proposalWithSoftOverflow);

    expect(service.hasSoftOverflow()).toBe(true);
    expect(service.confirmSoftOverflow()).toBe(false);
    // Gate must block Apply until checkbox is confirmed
    expect(service.canApplyProposal()).toBe(false);

    service.setConfirmSoftOverflow(true);
    expect(service.canApplyProposal()).toBe(true);

    // Apply proposal with confirm_soft_overflow = true
    service.applyProposal(mockRoadmap.id, proposalWithSoftOverflow.id);
    const applyReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSAL_APPLY(mockRoadmap.id, proposalWithSoftOverflow.id)
    );
    expect(applyReq.request.method).toBe('POST');
    expect(applyReq.request.body).toEqual({
      confirm_soft_overflow: true,
      confirm_warnings: false,
      confirm_partial_schedule: false,
    });

    const applyResponse: ApplyScheduleProposalResponse = {
      roadmap_id: mockRoadmap.id,
      roadmap_status: 'ACTIVE',
      official_schedule_id: 'sched-001',
      proposal_id: proposalWithSoftOverflow.id,
      proposal_status: 'APPLIED',
      total_sessions: 1,
      total_planned_minutes: 90,
      preserved_completed_tasks_count: 2,
      replaced_tasks_count: 1,
      inserted_tasks_count: 1,
      affected_tasks_count: 1,
      total_shifted_minutes: 90,
      trigger_type: 'INITIAL_APPLY',
      calendar_sync_status: 'NOT_CONNECTED',
      backlog_unscheduled_tasks_count: 0,
      official_schedule: {
        id: 'sched-001',
        roadmap_id: mockRoadmap.id,
        total_sessions: 1,
        total_planned_minutes: 90,
        buffer_minutes_per_week: 60,
        recovery_window_days: 7,
        daily_workload_cap_minutes: 180,
        stability_weight: 0.8,
        activated_at: '2026-10-30T08:30:00Z',
        created_at: '2026-10-30T08:30:00Z',
        updated_at: '2026-10-30T08:30:00Z',
      },
    };
    applyReq.flush(applyResponse);

    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockRoadmap.id)).flush({
      ...mockRoadmap,
      status: 'ACTIVE',
      milestones: [],
      official_schedule: applyResponse.official_schedule,
      scheduled_tasks: [],
      current_draft_proposal: null,
    });
    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.BASE).flush([
      { ...mockRoadmap, status: 'ACTIVE' },
    ]);

    expect(service.activeStep()).toBe(4);
    expect(service.lastApplyResult()?.roadmap_status).toBe('ACTIVE');
  });

  it('hỗ trợ Lập kế hoạch thủ công (UC-09) và Lưu trữ lộ trình (UC-10)', () => {
    service.selectedRoadmapDetail.set({
      ...mockRoadmap,
      milestones: [],
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: null,
    });

    service.addEditableMilestone('Chặng thủ công 1', 'Tự học');
    service.enableManualPlanningMode();
    expect(service.manualPlanningMode()).toBe(true);
    expect(service.activeStep()).toBe(3);
    expect(service.editableTasks().length).toBe(1);

    service.updateEditableTask(0, {
      title: 'Tự đọc chương 1',
      estimated_minutes: 75,
    });

    service.saveManualPlan(mockRoadmap.id);

    const manualReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSALS_MANUAL(mockRoadmap.id)
    );
    expect(manualReq.request.method).toBe('POST');
    expect(manualReq.request.body.tasks[0].title).toBe('Tự đọc chương 1');
    expect(manualReq.request.body.tasks[0].estimated_minutes).toBe(75);

    const savedManualProposal: ScheduleProposalResponse = {
      id: 'prop-manual-1',
      roadmap_id: mockRoadmap.id,
      user_id: mockRoadmap.user_id,
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL',
      scheduled_tasks_count: 1,
      unscheduled_tasks_count: 0,
      tasks: [
        {
          task_id: 'task-manual-1',
          milestone_id: 'ms-1',
          title: 'Tự đọc chương 1',
          task_type: 'PRACTICE',
          estimated_minutes: 75,
          scheduled_date: '2026-11-02',
          scheduled_start: '19:30',
          scheduled_end: '20:45',
        },
      ],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [],
      advisory_warnings: [],
      diff_summary: {
        preserved_completed_tasks_count: 0,
        replaceable_pending_tasks_count: 0,
        inserted_tasks_count: 1,
      },
      proposal_data: {},
      applied_at: null,
      created_at: '2026-10-30T09:00:00Z',
      updated_at: '2026-10-30T09:00:00Z',
    };
    manualReq.flush(savedManualProposal);

    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockRoadmap.id)).flush({
      ...mockRoadmap,
      milestones: [],
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: savedManualProposal,
    });

    expect(service.currentProposal()?.id).toBe('prop-manual-1');
    expect(service.successMessage()).toBe('Đã lưu kế hoạch học tập thủ công không tốn lượt AI!');

    // Archive roadmap (UC-10)
    service.archiveRoadmap(mockRoadmap.id);
    const archiveReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.ARCHIVE(mockRoadmap.id));
    expect(archiveReq.request.method).toBe('POST');
    archiveReq.flush({ ...mockRoadmap, status: 'ARCHIVED' });

    expect(service.selectedRoadmapDetail()?.status).toBe('ARCHIVED');
    expect(service.isReadOnlyRoadmap()).toBe(true);
  });

  it('xử lý 409 SCOPE_APPROVAL_REQUIRED -> xác nhận FIT_CAPACITY đúng phiên bản -> 200 OK và areMilestonesApproved() === true dù cột mốc hoãn vẫn PENDING', () => {
    const msList = [
      {
        id: 'ms-1',
        roadmap_id: mockRoadmap.id,
        sequence_order: 1,
        title: 'Chặng 1: Nền tảng cốt lõi',
        description: 'Trong phạm vi',
        estimated_effort_minutes: 180,
        status: 'PENDING',
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      },
      {
        id: 'ms-2',
        roadmap_id: mockRoadmap.id,
        sequence_order: 2,
        title: 'Chặng 2: Mở rộng nâng cao',
        description: 'Hoãn lại',
        estimated_effort_minutes: 240,
        status: 'PENDING',
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      },
    ];
    service.selectedRoadmapDetail.set({
      ...mockRoadmap,
      milestones: msList,
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: null,
    });
    service.milestones.set(msList);
    service.activeStep.set(2);

    const conflictPrelim = {
      status: 'FIT_CAPACITY_REQUIRES_APPROVAL',
      scope_proposal_version: 1,
      scope_proposal_hash: 'hash-v1',
      requires_learner_approval: true,
      scope_approval_status: 'PENDING_LEARNER_APPROVAL',
      hard_packable_capacity_minutes: 240,
      soft_target_capacity_minutes: 204,
      estimated_total_minutes: 420,
      normalized_planned_total_minutes: 180,
      kept_scope: [
        {
          sequence_order: 1,
          milestone_id: 'ms-1',
          title: 'Chặng 1: Nền tảng cốt lõi',
          estimated_effort_minutes: 180,
          normalized_planned_effort_minutes: 180,
        },
      ],
      deferred_scope: [
        {
          sequence_order: 2,
          milestone_id: 'ms-2',
          title: 'Chặng 2: Mở rộng nâng cao',
          estimated_effort_minutes: 240,
        },
      ],
      feasibility_reasons: [],
    };

    service.approveMilestones(mockRoadmap.id);
    const firstReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockRoadmap.id));
    expect(firstReq.request.body).toEqual({
      confirmed_scope_proposal_version: null,
      accept_fit_capacity: false,
    });
    firstReq.flush(
      {
        code: 'SCOPE_APPROVAL_REQUIRED',
        message: 'Cần xác nhận phạm vi FIT_CAPACITY phiên bản v1.',
        detail: 'Cần xác nhận phạm vi FIT_CAPACITY phiên bản v1.',
        scope_proposal_version: 1,
        scope_proposal_hash: 'hash-v1',
        preliminary_feasibility: conflictPrelim,
      },
      { status: 409, statusText: 'Conflict' }
    );

    expect(service.activeStep()).toBe(2);
    expect(service.requiresScopeApproval()).toBe(true);
    expect(service.scopeProposalVersion()).toBe(1);
    expect(service.keptScope().length).toBe(1);
    expect(service.deferredScope().length).toBe(1);
    expect(service.areMilestonesApproved()).toBe(false);
    expect(service.scopeApprovalConflict()?.code).toBe('SCOPE_APPROVAL_REQUIRED');

    // Confirm FIT_CAPACITY v1
    service.approveMilestones(mockRoadmap.id, undefined, {
      confirmedScopeProposalVersion: 1,
      acceptFitCapacity: true,
    });
    const confirmReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockRoadmap.id));
    expect(confirmReq.request.body).toEqual({
      confirmed_scope_proposal_version: 1,
      accept_fit_capacity: true,
    });
    confirmReq.flush({
      roadmap_id: mockRoadmap.id,
      milestones: [
        { ...msList[0], status: 'APPROVED' },
        { ...msList[1], status: 'PENDING' },
      ],
      // Omit scope_approval_status to also verify local fallback update
      preliminary_feasibility: {
        ...conflictPrelim,
      },
    } satisfies MilestoneListResponse);

    expect(service.scopeApprovalConflict()).toBeNull();
    expect(service.isFitCapacityApproved()).toBe(true);
    expect(service.requiresScopeApproval()).toBe(false);
    expect(service.areMilestonesApproved()).toBe(true);
    expect(service.activeStep()).toBe(3);
  });

  it('mở lại lộ trình đã phê duyệt FIT_CAPACITY sẽ điều hướng thẳng sang Bước 3 và chặn double-submit khi đang phê duyệt', () => {
    const detail: RoadmapDetailResponse = {
      ...mockRoadmap,
      milestones: [
        {
          id: 'ms-1',
          roadmap_id: mockRoadmap.id,
          sequence_order: 1,
          title: 'Chặng 1',
          description: null,
          estimated_effort_minutes: 180,
          status: 'APPROVED',
          created_at: '2026-10-30T08:00:00Z',
          updated_at: '2026-10-30T08:00:00Z',
        },
        {
          id: 'ms-2',
          roadmap_id: mockRoadmap.id,
          sequence_order: 2,
          title: 'Chặng 2 (hoãn)',
          description: null,
          estimated_effort_minutes: 240,
          status: 'PENDING',
          created_at: '2026-10-30T08:00:00Z',
          updated_at: '2026-10-30T08:00:00Z',
        },
      ],
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: null,
      preliminary_feasibility: {
        status: 'FIT_CAPACITY_REQUIRES_APPROVAL',
        scope_proposal_version: 2,
        requires_learner_approval: true,
        scope_approval_status: 'APPROVED_BY_LEARNER',
        approved_scope_version: 2,
        kept_scope: [{ sequence_order: 1, milestone_id: 'ms-1', title: 'Chặng 1', estimated_effort_minutes: 180 }],
        deferred_scope: [{ sequence_order: 2, milestone_id: 'ms-2', title: 'Chặng 2 (hoãn)', estimated_effort_minutes: 240 }],
        feasibility_reasons: [],
      },
    };

    service.loadRoadmapDetail(mockRoadmap.id);
    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockRoadmap.id)).flush(detail);

    expect(service.isFitCapacityApproved()).toBe(true);
    expect(service.areMilestonesApproved()).toBe(true);
    expect(service.activeStep()).toBe(3);

    // Double-submit guard
    service.approveMilestones(mockRoadmap.id);
    service.approveMilestones(mockRoadmap.id);
    const reqs = httpTesting.match(API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockRoadmap.id));
    expect(reqs.length).toBe(1);
    reqs[0].flush(
      {
        code: 'SCOPE_APPROVAL_REQUIRED',
        message: 'Phiên bản phạm vi đã thay đổi sang v3.',
        detail: 'Phiên bản phạm vi đã thay đổi sang v3.',
        scope_proposal_version: 3,
        preliminary_feasibility: {
          status: 'FIT_CAPACITY_REQUIRES_APPROVAL',
          scope_proposal_version: 3,
          requires_learner_approval: true,
          scope_approval_status: 'PENDING_LEARNER_APPROVAL',
          kept_scope: [],
          deferred_scope: [],
          feasibility_reasons: [],
        },
      },
      { status: 409, statusText: 'Conflict' }
    );

    expect(service.scopeProposalVersion()).toBe(3);
    expect(service.isApprovingMilestones()).toBe(false);
    expect(service.requiresScopeApproval()).toBe(true);
  });

  it('xử lý 409 PRELIMINARY_UNSCHEDULABLE khi sinh proposal bằng AI', () => {
    service.generateScheduleProposalWithAi(mockRoadmap.id);
    const req = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSALS_GENERATE_JOBS(mockRoadmap.id)
    );
    req.flush(
      {
        code: 'PRELIMINARY_UNSCHEDULABLE',
        message: 'Quỹ giờ rảnh không đủ cho cột mốc nền tảng đầu tiên.',
        detail: 'Quỹ giờ rảnh không đủ cho cột mốc nền tảng đầu tiên.',
        hard_packable_capacity_minutes: 60,
        preliminary_feasibility: {
          status: 'PRELIMINARY_UNSCHEDULABLE',
          scope_proposal_version: 0,
          requires_learner_approval: false,
          scope_approval_status: 'NOT_REQUIRED',
          hard_packable_capacity_minutes: 60,
          kept_scope: [],
          deferred_scope: [],
          feasibility_reasons: [
            {
              code: 'PRELIMINARY_UNSCHEDULABLE',
              message: 'Quỹ thời gian khả dụng (60 phút) không đủ cho cột mốc đầu tiên (tối thiểu 180 phút).',
            },
          ],
          adjustment_options: {
            is_approximate: true,
            estimated_earliest_target_date_range: { min_date: '2026-12-10', max_date: '2026-12-20' },
            recommended_additional_weekly_minutes: 120,
          },
        },
      },
      { status: 409, statusText: 'Conflict' }
    );

    expect(service.isPreliminaryUnschedulable()).toBe(true);
    expect(service.areMilestonesApproved()).toBe(false);
    expect(service.scopeApprovalConflict()?.code).toBe('PRELIMINARY_UNSCHEDULABLE');
    expect(service.sseProgress().stage).toBe('FAILED');
  });

  it('không nuốt thông báo lỗi khi SSE failed gửi error rỗng "" và ghi nhận lastErrorCode + lastFailedStage để thử lại', () => {
    const stream$ = new Subject<AiStreamChunkEvent<unknown>>();
    vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(stream$.asObservable());

    service.generateMilestonesWithAi(mockRoadmap.id);
    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS(mockRoadmap.id))
      .flush({
        job_id: 'job-empty-err-1',
        reservation_id: 'res-empty-err-1',
        roadmap_id: mockRoadmap.id,
        job_type: 'MILESTONE_GEN',
        status: 'RESERVED',
        stream_url: '/api/v1/roadmaps/jobs/job-empty-err-1/stream',
        jobId: 'job-empty-err-1',
        reservationId: 'res-empty-err-1',
        streamUrl: '/api/v1/roadmaps/jobs/job-empty-err-1/stream',
      } satisfies SseJobTicketResponse);

    stream$.next({
      eventType: 'failed',
      stage: 'FAILED',
      progress: 100,
      code: 'AI_EXECUTION_ERROR',
      error: '',
      message: '',
    });
    stream$.complete();

    expect(service.errorMessage()).toBe(
      'Tiến trình sinh lộ trình bằng AI thất bại. Vui lòng thử lại hoặc lập kế hoạch thủ công.'
    );
    expect(service.sseProgress().isStreaming).toBe(false);
    expect(service.sseProgress().stage).toBe('FAILED');
    expect(service.sseProgress().message).toBe('Tiến trình AI gặp lỗi.');
    expect(service.lastErrorCode()).toBe('AI_EXECUTION_ERROR');
    expect(service.lastFailedStage()).toBe('MILESTONES');

    const retrySpy = vi.spyOn(service, 'generateMilestonesWithAi');
    service.retryFailedAiGeneration();
    expect(retrySpy).toHaveBeenCalledWith(mockRoadmap.id);
    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS(mockRoadmap.id))
      .flush({
        job_id: 'job-retry-2',
        reservation_id: 'res-retry-2',
        roadmap_id: mockRoadmap.id,
        job_type: 'MILESTONE_GEN',
        status: 'RESERVED',
        stream_url: '/api/v1/roadmaps/jobs/job-retry-2/stream',
        jobId: 'job-retry-2',
        reservationId: 'res-retry-2',
        streamUrl: '/api/v1/roadmaps/jobs/job-retry-2/stream',
      } satisfies SseJobTicketResponse);
    service.closeActiveStream();
  });

  it('gửi Idempotency-Key khi applyProposal, giữ nguyên key khi thử lại cùng đề xuất và xử lý đủ các mã xung đột 409', () => {
    const baseProposal: ScheduleProposalResponse = {
      id: 'prop-409-1',
      roadmap_id: mockRoadmap.id,
      user_id: mockRoadmap.user_id,
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL',
      scheduled_tasks_count: 1,
      unscheduled_tasks_count: 0,
      tasks: [
        {
          task_id: 'task-1',
          milestone_id: 'ms-1',
          title: 'Học kiểm thử',
          task_type: 'PRACTICE',
          estimated_minutes: 60,
          scheduled_date: '2026-11-02',
          scheduled_start: '19:30',
          scheduled_end: '20:30',
        },
      ],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [],
      advisory_warnings: [],
      diff_summary: {},
      proposal_data: {},
      applied_at: null,
      created_at: '2026-10-30T08:00:00Z',
      updated_at: '2026-10-30T08:00:00Z',
    };

    service.currentProposal.set(baseProposal);
    service.editableTasks.set([
      {
        task_id: 'task-1',
        milestone_id: 'ms-1',
        milestone_sequence_order: 1,
        title: 'Học kiểm thử',
        task_type: 'PRACTICE',
        estimated_minutes: 60,
        scheduled_date: '2026-11-02',
        scheduled_start: '19:30',
        scheduled_end: '20:30',
        learning_resources: [],
        prerequisite_ids: [],
      },
    ]);

    // 1. Network/500 failure then retry reuses exact same Idempotency-Key
    service.applyProposal(mockRoadmap.id, baseProposal.id);
    const attempt1 = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSAL_APPLY(mockRoadmap.id, baseProposal.id)
    );
    const key1 = attempt1.request.headers.get('Idempotency-Key');
    expect(key1).toBeTruthy();
    attempt1.flush({ message: '' }, { status: 503, statusText: 'Service Unavailable' });
    expect(service.errorMessage()).toBe('Không thể áp dụng đề xuất lịch học vào Lịch học Chính thức.');

    service.applyProposal(mockRoadmap.id, baseProposal.id);
    const attempt2 = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSAL_APPLY(mockRoadmap.id, baseProposal.id)
    );
    expect(attempt2.request.headers.get('Idempotency-Key')).toBe(key1);
    attempt2.flush(
      {
        code: 'JUDGE_REVIEW_CONFIRMATION_REQUIRED',
        message: 'Cần xác nhận lưu ý sư phạm trước khi áp dụng.',
        judge_status: 'NEEDS_REVIEW',
        advisory_warnings: ['Mật độ buổi cuối tuần cao.'],
      },
      { status: 409, statusText: 'Conflict' }
    );

    expect(service.lastErrorCode()).toBe('JUDGE_REVIEW_CONFIRMATION_REQUIRED');
    expect(service.needsJudgeConfirmation()).toBe(true);
    expect(service.canApplyProposal()).toBe(false);
    service.setConfirmWarnings(true);
    expect(service.canApplyProposal()).toBe(true);

    // 2. 409 PARTIAL_SCHEDULE_CONFIRMATION_REQUIRED
    service.applyProposal(mockRoadmap.id, baseProposal.id);
    const attempt3 = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSAL_APPLY(mockRoadmap.id, baseProposal.id)
    );
    attempt3.flush(
      {
        code: 'PARTIAL_SCHEDULE_CONFIRMATION_REQUIRED',
        message: 'Cần xác nhận giữ phần chưa xếp lịch trong Backlog.',
      },
      { status: 409, statusText: 'Conflict' }
    );
    expect(service.lastErrorCode()).toBe('PARTIAL_SCHEDULE_CONFIRMATION_REQUIRED');
    expect(service.isPartialSchedule()).toBe(true);
    expect(service.canApplyProposal()).toBe(false);
    service.setConfirmPartialSchedule(true);
    expect(service.canApplyProposal()).toBe(true);

    // 3. 409 FRESH_CALENDAR_CONFLICT_DETECTED
    service.applyProposal(mockRoadmap.id, baseProposal.id);
    const attempt4 = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSAL_APPLY(mockRoadmap.id, baseProposal.id)
    );
    attempt4.flush(
      {
        code: 'FRESH_CALENDAR_CONFLICT_DETECTED',
        message: 'Phát hiện xung đột mới với Google Calendar.',
        conflicts: [{ task_id: 'task-1', conflict_source: 'GOOGLE_CALENDAR_BUSY' }],
      },
      { status: 409, statusText: 'Conflict' }
    );
    expect(service.lastErrorCode()).toBe('FRESH_CALENDAR_CONFLICT_DETECTED');
    expect(service.freshCalendarConflicts().length).toBe(1);

    // 4. 409 PROPOSAL_SUPERSEDED
    service.applyProposal(mockRoadmap.id, baseProposal.id);
    const attempt5 = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.PROPOSAL_APPLY(mockRoadmap.id, baseProposal.id)
    );
    attempt5.flush(
      {
        code: 'PROPOSAL_SUPERSEDED',
        message: 'Bản nháp đã bị thay thế.',
      },
      { status: 409, statusText: 'Conflict' }
    );
    expect(service.lastErrorCode()).toBe('PROPOSAL_SUPERSEDED');
    expect(service.currentProposal()?.status).toBe('SUPERSEDED');
    expect(service.canApplyProposal()).toBe(false);
  });

  it('hiển thị thông báo Vòng 2 và giữ nguyên Bước 1 khi submitClarificationAnswers trả về WAITING_FOLLOW_UP', () => {
    service.setActiveStep(1);
    service.clarificationQuestions.set([
      {
        question_id: 'q1',
        id: 'q1',
        text: 'Mục tiêu ưu tiên của bạn là gì?',
        question: 'Mục tiêu ưu tiên của bạn là gì?',
        placeholder: '',
        question_type: 'text',
        options: [],
        question_purpose: 'Xác định trọng tâm',
        expected_answer_format: 'text',
        diagnostic_dimension: 'GOAL',
      },
    ]);

    service.submitClarificationAnswers(mockRoadmap.goal_id, [
      { question_id: 'q1', question_text: 'Mục tiêu ưu tiên của bạn là gì?', answer: 'Backend API' },
    ]);

    const ansReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.CLARIFY_ANSWERS(mockRoadmap.goal_id)
    );
    ansReq.flush({
      goal_id: mockRoadmap.goal_id,
      session_id: 'sess-round-2',
      round: 2,
      status: 'WAITING_FOLLOW_UP',
      clarification_context: 'Đã ghi nhận ưu tiên Backend API.',
      questions: [
        {
          question_id: 'q2',
          text: 'Bạn đã từng dùng PostgreSQL chưa?',
          question_type: 'single_choice',
          options: [{ id: 'yes', label: 'Rồi' }],
        },
      ],
      message: 'Follow-up needed',
    });

    expect(service.activeStep()).toBe(1);
    expect(service.clarificationRound()).toBe(2);
    expect(service.clarificationStatus()).toBe('WAITING_FOLLOW_UP');
    expect(service.successMessage()).toBe(
      'Đã ghi nhận vòng 1. Vui lòng trả lời câu hỏi làm rõ bổ sung (Vòng 2) bên dưới.'
    );
    expect(service.clarificationQuestions().length).toBe(1);
  });

  it('lưu active job vào sessionStorage khi khởi chạy SSE và xóa sạch khi hoàn tất hoặc lỗi (AUD-MED-07)', () => {
    const sseSubject = new Subject<AiStreamChunkEvent<Record<string, unknown>>>();
    const saveSpy = vi.spyOn(aiSseService, 'saveActiveJob');
    const clearSpy = vi.spyOn(aiSseService, 'clearActiveJob');
    vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(sseSubject.asObservable());

    service.generateMilestonesWithAi(mockRoadmap.id);

    const jobReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS(mockRoadmap.id)
    );
    const ticket: SseJobTicketResponse = {
      job_id: 'job-f5-1',
      reservation_id: 'res-f5-1',
      roadmap_id: mockRoadmap.id,
      job_type: 'MILESTONES',
      status: 'RESERVED',
      stream_url: '/api/v1/roadmaps/jobs/job-f5-1/stream',
      jobId: 'job-f5-1',
      reservationId: 'res-f5-1',
      streamUrl: '/api/v1/roadmaps/jobs/job-f5-1/stream',
    };
    jobReq.flush(ticket);

    expect(saveSpy).toHaveBeenCalledWith(mockRoadmap.id, 'MILESTONES', {
      jobId: 'job-f5-1',
      streamUrl: '/api/v1/roadmaps/jobs/job-f5-1/stream',
    });

    sseSubject.next({
      eventType: 'completed',
      stage: 'COMPLETED',
      progress: 100,
      payload: { milestones: [] },
    });
    sseSubject.complete();

    expect(clearSpy).toHaveBeenCalledWith(mockRoadmap.id, 'MILESTONES');

    // Completion triggers loadRoadmapDetail
    const detailReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockRoadmap.id));
    detailReq.flush({
      ...mockRoadmap,
      milestones: [],
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: null,
    } satisfies RoadmapDetailResponse);
  });

  it('khởi động lại lộ trình bằng một job có Idempotency-Key rồi mở bản nháp để xem', () => {
    const stream = new Subject<AiStreamChunkEvent<Record<string, unknown>>>();
    const saveSpy = vi.spyOn(aiSseService, 'saveActiveJob');
    vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(stream.asObservable());
    const done = vi.fn();
    const payload = {
      strategy: 'LIGHT_REBOOT', disruption_category: 'LEGITIMATE_HEALTH', target_date: null,
    } as const;

    service.startResetRitual(mockRoadmap.id, payload, done);
    service.startResetRitual(mockRoadmap.id, payload, done); // double click: one job only
    const job = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.RESET_RITUAL(mockRoadmap.id));
    expect(job.request.body).toEqual(payload);
    expect(job.request.headers.get('Idempotency-Key')).toBeTruthy();
    job.flush({ job_id: 'job-reset', stream_url: '/stream' });
    expect(saveSpy).toHaveBeenCalledWith(mockRoadmap.id, 'PROPOSAL', {
      jobId: 'job-reset', streamUrl: '/stream', isReset: true,
    });
    expect(done).not.toHaveBeenCalled();

    stream.next({ eventType: 'completed', stage: 'COMPLETED', progress: 100 });
    expect(service.isResetJob()).toBe(true);
    expect(service.activeStep()).toBe(4);
    expect(done).toHaveBeenCalledOnce();
    httpTesting.match(() => true);
  });

  it('báo lý do khi chưa thể khởi động lại lộ trình', () => {
    service.startResetRitual(mockRoadmap.id, {
      strategy: 'RESCOPE', disruption_category: 'AVOIDANCE', target_date: null,
    });
    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.RESET_RITUAL(mockRoadmap.id))
      .flush(
        { code: 'NO_MILESTONE_TO_DEFER', message: 'Hãy chọn tuần học nhẹ.' },
        { status: 422, statusText: 'Unprocessable' }
      );
    expect(service.errorMessage()).toBe('Hãy chọn tuần học nhẹ.');
    expect(service.lastFailedStage()).toBe('PROPOSAL');
    expect(service.sseProgress().isStreaming).toBe(false);
  });

  it('tự động nối lại luồng SSE đang chạy khi loadRoadmapDetail chạy lại sau F5 (AUD-MED-07)', () => {
    const sseSubject = new Subject<AiStreamChunkEvent<Record<string, unknown>>>();
    vi.spyOn(aiSseService, 'getActiveJob').mockImplementation((roadmapId, stage) =>
      roadmapId === mockRoadmap.id && stage === 'PROPOSAL'
        ? {
            jobId: 'job-prop-f5',
            streamUrl: '/api/v1/roadmaps/jobs/job-prop-f5/stream',
            roadmapId,
            stage,
            startedAt: Date.now(),
          }
        : null
    );
    const clearSpy = vi.spyOn(aiSseService, 'clearActiveJob');
    const observeSpy = vi
      .spyOn(aiSseService, 'observeJobStream')
      .mockReturnValue(sseSubject.asObservable());

    service.loadRoadmapDetail(mockRoadmap.id);

    const detailReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockRoadmap.id));
    detailReq.flush({
      ...mockRoadmap,
      milestones: [],
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: null,
    } satisfies RoadmapDetailResponse);

    expect(observeSpy).toHaveBeenCalledWith('/api/v1/roadmaps/jobs/job-prop-f5/stream');
    expect(service.sseProgress().isStreaming).toBe(true);

    sseSubject.next({
      eventType: 'failed',
      stage: 'FAILED',
      progress: 100,
      error: 'AI failed',
    });
    sseSubject.complete();

    expect(clearSpy).toHaveBeenCalledWith(mockRoadmap.id, 'PROPOSAL');
    expect(service.sseProgress().isStreaming).toBe(false);
    expect(service.sseProgress().stage).toBe('FAILED');
  });

  it('tích lũy streamingMilestones từ SSE chunk milestone_preview, reset khi validation_retry và xóa sạch khi completed', () => {
    const stream$ = new Subject<AiStreamChunkEvent<unknown>>();
    vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(stream$.asObservable());

    service.generateMilestonesWithAi(mockRoadmap.id);
    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS(mockRoadmap.id))
      .flush({
        job_id: 'job-preview-1',
        reservation_id: 'res-preview-1',
        roadmap_id: mockRoadmap.id,
        job_type: 'MILESTONE_GEN',
        status: 'RESERVED',
        stream_url: '/api/v1/roadmaps/jobs/job-preview-1/stream',
        jobId: 'job-preview-1',
        reservationId: 'res-preview-1',
        streamUrl: '/api/v1/roadmaps/jobs/job-preview-1/stream',
      } satisfies SseJobTicketResponse);

    stream$.next({
      eventType: 'chunk',
      stage: 'STREAMING',
      progress: 38,
      deltaText: 'Đang dựng cột mốc #1: Cú pháp Python',
      payload: {
        kind: 'milestone_preview',
        streamed_count: 1,
        milestone: {
          sequence_order: 1,
          phase_order: 1,
          phase_name: 'Nền tảng',
          title: 'Cú pháp Python',
          description: 'Biến và vòng lặp',
          estimated_effort_minutes: 180,
        },
      },
    });
    // Duplicate sequence_order 1 should update in place, not duplicate
    stream$.next({
      eventType: 'chunk',
      stage: 'STREAMING',
      progress: 41,
      payload: {
        kind: 'milestone_preview',
        streamed_count: 1,
        milestone: {
          sequence_order: 1,
          phase_order: 1,
          phase_name: 'Nền tảng',
          title: 'Cú pháp Python cơ bản',
          description: 'Biến và vòng lặp',
          estimated_effort_minutes: 240,
        },
      },
    });

    expect(service.streamingMilestones().length).toBe(1);
    expect(service.streamingMilestones()[0].title).toBe('Cú pháp Python cơ bản');
    expect(service.streamingMilestones()[0].phase_name).toBe('Nền tảng');

    // validation_retry must reset streamingMilestones
    stream$.next({
      eventType: 'validation_retry',
      stage: 'VALIDATING_TIER_1_2_3',
      progress: 55,
      retry_attempt: 1,
    });
    expect(service.streamingMilestones().length).toBe(0);
    expect(service.sseProgress().message).toContain('kiểm định lại');

    // completed must clear streamingMilestones & sync phase_name/phase_order
    const finalMilestones = [
      {
        id: 'ms-final-1',
        roadmap_id: mockRoadmap.id,
        sequence_order: 1,
        phase_order: 1,
        phase_name: 'Nền tảng Python',
        title: 'Cú pháp & Kiểu dữ liệu',
        description: 'Mô tả chi tiết',
        estimated_effort_minutes: 240,
        learning_outcomes: ['Viết script Python sạch'],
        completion_criteria: 'Hoàn thành 5 bài tập',
        required_concepts: ['python_basics'],
        unverified_concepts: [],
        prerequisite_milestone_ids: [],
        status: 'PENDING',
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      },
    ];
    stream$.next({
      eventType: 'completed',
      stage: 'COMPLETED',
      progress: 100,
      payload: { milestones: finalMilestones },
    });
    stream$.complete();

    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockRoadmap.id)).flush({
      ...mockRoadmap,
      milestones: finalMilestones,
      official_schedule: null,
      scheduled_tasks: [],
      current_draft_proposal: null,
    } satisfies RoadmapDetailResponse);

    expect(service.streamingMilestones().length).toBe(0);
    expect(service.editableMilestones()[0].phase_name).toBe('Nền tảng Python');
    expect(service.editableMilestones()[0].phase_order).toBe(1);
    expect(service.editableMilestones()[0].estimated_effort_minutes).toBe(240);
  });

  it('saveMilestones gửi đầy đủ estimated_effort_minutes, phase_name, phase_order và các trường sư phạm; addEditableMilestone mặc định 120 phút', () => {
    service.addEditableMilestone('Cột mốc mới', 'Mô tả mới');
    expect(service.editableMilestones()[0].estimated_effort_minutes).toBe(120);

    service.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        phase_name: 'Giai đoạn Nền tảng',
        phase_order: 1,
        title: 'Cú pháp Python',
        description: 'Nắm vững kiểu dữ liệu',
        estimated_effort_minutes: 360,
        learning_outcomes: ['Sử dụng list/dict thành thạo'],
        completion_criteria: 'Pass quiz 80%',
        required_concepts: ['variables', 'collections'],
        unverified_concepts: ['pattern_matching'],
        prerequisite_milestone_ids: [],
      },
    ]);

    service.saveMilestones(mockRoadmap.id);
    const putReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES(mockRoadmap.id));
    expect(putReq.request.method).toBe('PUT');
    expect(putReq.request.body.milestones).toEqual([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        phase_name: 'Giai đoạn Nền tảng',
        phase_order: 1,
        title: 'Cú pháp Python',
        description: 'Nắm vững kiểu dữ liệu',
        estimated_effort_minutes: 360,
        learning_outcomes: ['Sử dụng list/dict thành thạo'],
        completion_criteria: 'Pass quiz 80%',
        required_concepts: ['variables', 'collections'],
        unverified_concepts: ['pattern_matching'],
        prerequisite_milestone_ids: [],
      },
    ]);

    putReq.flush({
      roadmap_id: mockRoadmap.id,
      milestones: [
        {
          id: 'ms-1',
          roadmap_id: mockRoadmap.id,
          sequence_order: 1,
          phase_name: 'Giai đoạn Nền tảng',
          phase_order: 1,
          title: 'Cú pháp Python',
          description: 'Nắm vững kiểu dữ liệu',
          estimated_effort_minutes: 360,
          learning_outcomes: ['Sử dụng list/dict thành thạo'],
          completion_criteria: 'Pass quiz 80%',
          required_concepts: ['variables', 'collections'],
          unverified_concepts: ['pattern_matching'],
          prerequisite_milestone_ids: [],
          status: 'PENDING',
          created_at: '2026-10-30T08:00:00Z',
          updated_at: '2026-10-30T08:00:00Z',
        },
      ],
    } satisfies MilestoneListResponse);

    expect(service.editableMilestones()[0].estimated_effort_minutes).toBe(360);
    expect(service.editableMilestones()[0].phase_name).toBe('Giai đoạn Nền tảng');
  });

  it('addEditableMilestone chèn ngay sau cột mốc cuối của giai đoạn đích và đánh lại sequence_order liên tục (M3)', () => {
    service.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        phase_order: 1,
        phase_name: 'Nền tảng',
        title: 'M1',
        description: '',
        estimated_effort_minutes: 120,
      },
      {
        id: 'ms-2',
        milestone_id: 'ms-2',
        sequence_order: 2,
        phase_order: 1,
        phase_name: 'Nền tảng',
        title: 'M2',
        description: '',
        estimated_effort_minutes: 120,
      },
      {
        id: 'ms-3',
        milestone_id: 'ms-3',
        sequence_order: 3,
        phase_order: 2,
        phase_name: 'Thực hành',
        title: 'M3',
        description: '',
        estimated_effort_minutes: 180,
      },
      {
        id: 'ms-4',
        milestone_id: 'ms-4',
        sequence_order: 4,
        phase_order: 3,
        phase_name: 'Dự án cuối khóa',
        title: 'M4',
        description: '',
        estimated_effort_minutes: 240,
      },
    ]);

    service.addEditableMilestone('M2.5 (mới trong Phase 1)', 'Bổ sung nền tảng', {
      phase_order: 1,
      phase_name: 'Nền tảng',
      estimated_effort_minutes: 150,
    });

    const list = service.editableMilestones();
    expect(list.map(m => m.title)).toEqual([
      'M1',
      'M2',
      'M2.5 (mới trong Phase 1)',
      'M3',
      'M4',
    ]);
    expect(list.map(m => m.sequence_order)).toEqual([1, 2, 3, 4, 5]);
    expect(list[2].phase_order).toBe(1);
    expect(list[2].phase_name).toBe('Nền tảng');
    expect(list[3].phase_order).toBe(2);

    // Up/Down swap works cleanly inside Phase 1
    service.moveEditableMilestone(2, 'UP');
    expect(service.editableMilestones().map(m => m.title)).toEqual([
      'M1',
      'M2.5 (mới trong Phase 1)',
      'M2',
      'M3',
      'M4',
    ]);
    expect(service.editableMilestones().map(m => m.sequence_order)).toEqual([1, 2, 3, 4, 5]);

    service.moveEditableMilestone(1, 'DOWN');
    expect(service.editableMilestones().map(m => m.title)).toEqual([
      'M1',
      'M2',
      'M2.5 (mới trong Phase 1)',
      'M3',
      'M4',
    ]);

    // Adding a non-existent phase appends at the end and keeps contiguous sequence_order
    service.addEditableMilestone('M5 (Phase 4 mới)', 'Giai đoạn mới', {
      phase_order: 4,
      phase_name: 'Mở rộng',
    });
    expect(service.editableMilestones().map(m => m.title)).toEqual([
      'M1',
      'M2',
      'M2.5 (mới trong Phase 1)',
      'M3',
      'M4',
      'M5 (Phase 4 mới)',
    ]);
    expect(service.editableMilestones().map(m => m.sequence_order)).toEqual([1, 2, 3, 4, 5, 6]);
  });

  it('removeResourceFromTask và setTaskResources xóa đúng tài liệu kể cả khi có URL lỗi/trùng lặp hoặc #knowledge-source-<uuid> phía trước (M2)', () => {
    service.editableTasks.set([
      {
        task_id: 'task-res-1',
        milestone_id: 'ms-1',
        milestone_sequence_order: 1,
        title: 'Task tài nguyên',
        task_type: 'PRACTICE',
        estimated_minutes: 60,
        learning_resources: [
          { title: 'Bad JS', url: 'javascript:alert(1)', type: 'DOCS', description: null },
          { title: 'Bad Anchor', url: '#other', type: 'DOCS', description: null },
          { title: 'Python Docs', url: 'https://docs.python.org/3/', type: 'DOCS', description: null },
          { title: 'Python Docs Dup', url: 'https://DOCS.PYTHON.ORG/3', type: 'DOCS', description: null },
          {
            title: 'Lecture.pdf',
            url: '#knowledge-source-123e4567-e89b-12d3-a456-426614174000',
            type: 'USER_UPLOAD',
            description: null,
          },
          { title: 'FastAPI Docs', url: 'https://fastapi.tiangolo.com/', type: 'DOCS', description: null },
        ],
        prerequisite_ids: [],
      },
    ]);

    // Normalized order: 0 = Python Docs, 1 = Lecture.pdf, 2 = FastAPI Docs
    service.removeResourceFromTask(0, 2);
    expect(service.editableTasks()[0].learning_resources).toEqual([
      { title: 'Python Docs', url: 'https://docs.python.org/3/', type: 'DOCS', description: null },
      {
        title: 'Lecture.pdf',
        url: '#knowledge-source-123e4567-e89b-12d3-a456-426614174000',
        type: 'USER_UPLOAD',
        description: null,
      },
    ]);

    // Remove internal knowledge source by canonical URL
    service.removeResourceFromTask(0, '#knowledge-source-123E4567-E89B-12D3-A456-426614174000');
    expect(service.editableTasks()[0].learning_resources).toEqual([
      { title: 'Python Docs', url: 'https://docs.python.org/3/', type: 'DOCS', description: null },
    ]);

    // setTaskResources replaces full list cleanly and marks proposal dirty
    service.proposalDirty.set(false);
    service.setTaskResources(0, [
      {
        title: 'Notes.md',
        url: '#knowledge-source-abcdef12-3456-7890-abcd-ef1234567890',
        type: 'USER_UPLOAD',
        description: null,
      },
    ]);
    expect(service.proposalDirty()).toBe(true);
    expect(service.editableTasks()[0].learning_resources).toEqual([
      {
        title: 'Notes.md',
        url: '#knowledge-source-abcdef12-3456-7890-abcd-ef1234567890',
        type: 'USER_UPLOAD',
        description: null,
      },
    ]);
  });

  it('removeEditableMilestone dọn sạch prerequisite_milestone_ids trỏ tới cột mốc đã xóa và đánh số lại sequence_order', () => {
    service.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        title: 'Cột mốc 1',
        description: null,
        estimated_effort_minutes: 60,
        prerequisite_milestone_ids: [],
      },
      {
        id: 'ms-2',
        milestone_id: 'ms-2-alt',
        sequence_order: 2,
        title: 'Cột mốc 2',
        description: null,
        estimated_effort_minutes: 90,
        prerequisite_milestone_ids: ['ms-1'],
      },
      {
        id: 'ms-3',
        milestone_id: 'ms-3',
        sequence_order: 3,
        title: 'Cột mốc 3',
        description: null,
        estimated_effort_minutes: 120,
        prerequisite_milestone_ids: ['ms-1', 'ms-2', 'ms-2-alt'],
      },
    ]);

    service.removeEditableMilestone(1);

    const remaining = service.editableMilestones();
    expect(remaining.map(m => m.id)).toEqual(['ms-1', 'ms-3']);
    expect(remaining.map(m => m.sequence_order)).toEqual([1, 2]);
    expect(remaining[1].prerequisite_milestone_ids).toEqual(['ms-1']);
  });

  it('loadTaskProgress đếm task hoàn thành theo từng lộ trình từ API danh sách task', () => {
    expect(service.taskProgress()).toBeNull();
    service.loadTaskProgress();
    httpTesting.expectOne(API_ENDPOINTS.TASKS.LIST).flush([
      { roadmap_id: 'rm-1', status: 'COMPLETED' },
      { roadmap_id: 'rm-1', status: 'SCHEDULED' },
      { roadmap_id: 'rm-1', status: 'IN_PROGRESS' },
      { roadmap_id: 'rm-2', status: 'COMPLETED' },
    ]);

    expect(service.taskProgress()?.get('rm-1')).toEqual({ completedTasks: 1, totalTasks: 3 });
    expect(service.taskProgress()?.get('rm-2')).toEqual({ completedTasks: 1, totalTasks: 1 });
  });

  it('loadTaskProgress lỗi thì để tiến độ là chưa biết, không báo 0/0', () => {
    service.loadTaskProgress();
    httpTesting
      .expectOne(API_ENDPOINTS.TASKS.LIST)
      .flush('lỗi', { status: 500, statusText: 'Internal Server Error' });

    expect(service.taskProgress()).toBeNull();
  });

  it('báo rõ tệp đính kèm bị máy chủ từ chối thay vì im lặng bỏ qua', () => {
    const warn = vi.spyOn(TestBed.inject(AppToastService), 'warn');
    let uploaded: unknown[] | undefined;
    service
      .uploadKnowledgeAttachments('goal-1', [
        { id: 'a', kind: 'FILE', title: 'de-cuong.md', file: new File(['#'], 'de-cuong.md') },
        { id: 'b', kind: 'URL', title: 'Docker Docs', url: 'https://docs.docker.com' },
      ])
      .subscribe(result => (uploaded = result));

    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.KNOWLEDGE_FILES('goal-1'))
      .flush({ message: 'Định dạng tệp không hợp lệ.' }, { status: 422, statusText: 'Unprocessable' });
    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.KNOWLEDGE_URLS('goal-1')).flush({ id: 'src-1' });

    expect(uploaded).toEqual([{ id: 'src-1' }]);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(warn.mock.calls[0][1]).toContain('de-cuong.md');
    expect(warn.mock.calls[0][1]).toContain('Định dạng tệp không hợp lệ.');
    expect(warn.mock.calls[0][1]).not.toContain('Docker Docs');
  });

  it('không cảnh báo khi mọi tài liệu đính kèm tải lên thành công', () => {
    const warn = vi.spyOn(TestBed.inject(AppToastService), 'warn');
    service
      .uploadKnowledgeAttachments('goal-1', [
        { id: 'b', kind: 'URL', title: 'Docker Docs', url: 'https://docs.docker.com' },
      ])
      .subscribe();
    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.KNOWLEDGE_URLS('goal-1')).flush({ id: 'src-1' });
    expect(warn).not.toHaveBeenCalled();
  });
});

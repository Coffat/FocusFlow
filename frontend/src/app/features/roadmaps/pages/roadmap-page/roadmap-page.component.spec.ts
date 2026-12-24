import { describe, it, expect, beforeEach, vi } from 'vitest';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter, Router, ActivatedRoute } from '@angular/router';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { ConfirmationService } from 'primeng/api';
import { signal } from '@angular/core';
import { of, Subject } from 'rxjs';
import { RoadmapPageComponent } from './roadmap-page.component';
import { RoadmapService } from '../../data/roadmap.service';
import { AiSseService, AiStreamChunkEvent } from '@core/services/ai-sse.service';
import { API_ENDPOINTS } from '@core/constants/api-endpoints';
import {
  RoadmapDetailResponse,
  ScheduleProposalResponse,
  SseJobTicketResponse,
} from '../../models/roadmap.model';
import { createDefaultSchedule } from '@core/services/availability.service';
import { AppToastService } from '@core/services/app-toast.service';
import { CalendarIntegrationService } from '@core/services/calendar-integration.service';
import { AuthService } from '@core/services/auth.service';

describe('RoadmapPageComponent (WBS 6.3 3-Step AI Planning & Approval Workspace)', () => {
  let component: RoadmapPageComponent;
  let fixture: ComponentFixture<RoadmapPageComponent>;
  let service: RoadmapService;
  let httpTesting: HttpTestingController;
  let mockCalendarService: {
    connection: ReturnType<typeof signal<any>>;
    isConnected: ReturnType<typeof signal<boolean>>;
    isLoading: ReturnType<typeof signal<boolean>>;
    loadStatus: ReturnType<typeof vi.fn>;
    connectGoogleCalendar: ReturnType<typeof vi.fn>;
    disconnectGoogleCalendar: ReturnType<typeof vi.fn>;
    checkUrlCallback: ReturnType<typeof vi.fn>;
  };

  const mockDetail: RoadmapDetailResponse = {
    id: '018f0000-0000-7000-8000-000000000001',
    user_id: '018f0000-0000-7000-8000-000000000099',
    goal_id: '018f0000-0000-7000-8000-000000000010',
    title: 'Lộ trình Kiến trúc Lục giác & AI Planning',
    description: 'Tuần 9 WBS 6.1 - 6.3',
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
      title: 'Lộ trình Kiến trúc Lục giác & AI Planning',
      raw_description: 'Tuần 9 WBS 6.1 - 6.3',
      target_date: '2026-12-30',
      status: 'ACTIVE',
      prior_knowledge_level: 'BEGINNER',
      clarification_context: null,
      created_at: '2026-10-30T08:00:00Z',
      updated_at: '2026-10-30T08:00:00Z',
    },
    milestones: [
      {
        id: 'ms-1',
        roadmap_id: '018f0000-0000-7000-8000-000000000001',
        sequence_order: 1,
        title: 'Chặng 1: Cổng kiểm định 3 tầng',
        description: 'Tier 1, Tier 2, Tier 3',
        estimated_effort_minutes: 60,
        status: 'PENDING',
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      },
    ],
    official_schedule: null,
    scheduled_tasks: [],
    current_draft_proposal: null,
  };

  beforeEach(async () => {
    mockCalendarService = {
      connection: signal({ connected: false, provider: 'GOOGLE', sync_status: 'IDLE' }),
      isConnected: signal(false),
      isLoading: signal(false),
      loadStatus: vi.fn().mockReturnValue(of({ connected: false, provider: 'GOOGLE', sync_status: 'IDLE' })),
      connectGoogleCalendar: vi.fn(),
      disconnectGoogleCalendar: vi.fn(),
      checkUrlCallback: vi.fn(),
    };

    await TestBed.configureTestingModule({
      imports: [RoadmapPageComponent],
      providers: [
        RoadmapService,
        ConfirmationService,
        provideNoopAnimations(),
        provideRouter([{ path: 'availability', component: RoadmapPageComponent }]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: CalendarIntegrationService, useValue: mockCalendarService },
        { provide: AuthService, useValue: { currentUser: signal(null), userTimezone: () => 'Asia/Ho_Chi_Minh' } },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(RoadmapPageComponent);
    component = fixture.componentInstance;
    service = TestBed.inject(RoadmapService);
    httpTesting = TestBed.inject(HttpTestingController);
    fixture.detectChanges();

    // Flush initial loadRoadmaps() on ngOnInit
    const listReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.BASE);
    listReq.flush([mockDetail]);
    const detailReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockDetail.id));
    detailReq.flush(mockDetail);
    const availReq = httpTesting.expectOne(API_ENDPOINTS.SETTINGS.AVAILABILITY);
    availReq.flush({
      id: '018f0000-0000-7000-8000-000000000055',
      user_id: mockDetail.user_id,
      mode: 'MODE_A',
      calendar_integration_mode: 'NONE',
      min_session_minutes: 30,
      weekly_schedule: createDefaultSchedule(),
      total_weekly_hours: 16.0,
      updated_at: '2026-10-30T08:00:00Z',
    });
    fixture.detectChanges();
  });

  afterEach(() => {
    httpTesting.verify();
  });

  it('tạm dừng rồi tiếp tục lộ trình ngay tại trang chi tiết và tải lại dữ liệu (UC-22)', () => {
    const el = fixture.nativeElement as HTMLElement;
    component.detailRouteId.set(mockDetail.id);
    service.selectedRoadmapDetail.set({ ...mockDetail, status: 'ACTIVE' });
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="detail-resume-roadmap-btn"]')).toBeNull();
    el.querySelector<HTMLButtonElement>('[data-testid="detail-pause-roadmap-btn"]')!.click();
    fixture.detectChanges();
    const dialogs = component.lifecycleDialogs();
    expect(dialogs.pauseDialogOpen()).toBe(true);
    expect(dialogs.pauseRoadmapTitle()).toBe(mockDetail.title);

    dialogs.onConfirmPause();
    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.PAUSE(mockDetail.id))
      .flush({ ...mockDetail, status: 'PAUSED' });
    httpTesting
      .expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockDetail.id))
      .flush({ ...mockDetail, status: 'PAUSED' });
    fixture.detectChanges();

    expect(dialogs.pauseDialogOpen()).toBe(false);
    expect(el.querySelector('[data-testid="detail-pause-roadmap-btn"]')).toBeNull();
    el.querySelector<HTMLButtonElement>('[data-testid="detail-resume-roadmap-btn"]')!.click();
    expect(dialogs.adaptationModalOpen()).toBe(true);
    expect(dialogs.adaptationRoadmapId()).toBe(mockDetail.id);
  });

  it('không tải lại chi tiết sau khi tạm dừng nếu bản nháp có chỉnh sửa chưa lưu', () => {
    component.detailRouteId.set(mockDetail.id);
    vi.spyOn(component, 'hasPendingChanges').mockReturnValue(true);

    component.onLifecycleCompleted(null);

    httpTesting.expectNone(API_ENDPOINTS.ROADMAPS.DETAIL(mockDetail.id));
  });

  it('hiển thị tiêu đề tạo mới thay cho tiêu đề của lộ trình đã chọn', () => {
    component.showCreateForm.set(true);
    fixture.detectChanges();

    const title = (fixture.nativeElement as HTMLElement).querySelector('h1');
    expect(title?.textContent?.trim()).toBe('Tạo lộ trình');
  });

  it('nối đúng các nhánh cột mốc và đồng bộ lựa chọn với lịch chính thức', () => {
    const root = mockDetail.milestones![0];
    const milestones = [
      root,
      { ...root, id: 'sql', title: 'SQL', sequence_order: 2, prerequisite_milestone_ids: [root.id] },
      { ...root, id: 'api', title: 'API', sequence_order: 3, prerequisite_milestone_ids: [root.id] },
      { ...root, id: 'final', title: 'Dự án', sequence_order: 4, prerequisite_milestone_ids: ['sql', 'api'] },
    ];
    const scheduledTasks = [
      {
        task_id: 'task-final-1',
        roadmap_id: mockDetail.id,
        milestone_id: 'final',
        title: 'Triển khai dự án cuối khóa',
        description: 'Ghép nối SQL và REST API thành dịch vụ hoàn chỉnh.',
        estimated_minutes: 90,
        scheduled_date: '2026-11-15',
        scheduled_start: '2026-11-15T19:30:00Z',
        scheduled_end: '2026-11-15T21:00:00Z',
        status: 'IN_PROGRESS',
      },
    ];
    component.detailRouteId.set(mockDetail.id);
    service.milestones.set(milestones);
    service.selectedRoadmapDetail.set({
      ...mockDetail,
      status: 'ACTIVE',
      milestones,
      scheduled_tasks: scheduledTasks,
    });
    service.setActiveStep(4);
    component.scheduleView.set('official');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const svg = el.querySelector('[data-testid="roadmap-tree-svg"]');
    expect(svg).toBeTruthy();
    // Official mode with 4 milestones starts collapsed: 4 milestone DAG edges
    expect(svg?.querySelectorAll('path.tree-edge--milestone')).toHaveLength(4);
    expect(svg?.querySelectorAll('path')).toHaveLength(4);
    expect(el.querySelector('[data-testid="task-node-task-final-1"]')).toBeNull();

    // Click milestone node -> opens PrimeNG node detail dialog with milestone prerequisites & child tasks
    el.querySelector<HTMLButtonElement>('[data-testid="milestone-node-final"]')?.click();
    fixture.detectChanges();
    expect(component.officialMilestoneId()).toBe('final');
    expect(component.detailDialogVisible()).toBe(true);
    const milestoneDialog = document.querySelector('[data-testid="dialog-milestone-view"]');
    expect(milestoneDialog).toBeTruthy();
    expect(milestoneDialog?.textContent).toContain('SQL');
    expect(milestoneDialog?.textContent).toContain('API');
    expect(milestoneDialog?.textContent).toContain('Triển khai dự án cuối khóa');

    // Expand final milestone on demand via bottom pill toggle -> 1 task-branch edge appears, click task node
    el.querySelector<HTMLButtonElement>('[data-testid="milestone-toggle-final"]')?.click();
    fixture.detectChanges();
    expect(svg?.querySelectorAll('path')).toHaveLength(5);
    el.querySelector<HTMLButtonElement>('[data-testid="task-node-task-final-1"]')?.click();
    fixture.detectChanges();
    expect(component.detailDialogVisible()).toBe(true);
    const taskDialog = document.querySelector('[data-testid="dialog-task-view"]');
    expect(taskDialog).toBeTruthy();
    expect(taskDialog?.textContent).toContain('Ghép nối SQL và REST API');
    component.detailDialogVisible.set(false);
    fixture.detectChanges();

    // Open Management Dialog -> renders 4 planning tabs & official schedule panel
    el.querySelector<HTMLButtonElement>('[data-testid="open-management-dialog-btn"]')?.click();
    fixture.detectChanges();
    expect(component.managementDialogOpen()).toBe(true);
    expect(document.querySelector('.roadmap-management-dialog[role="dialog"]')).toBeTruthy();
    expect(document.querySelector('[data-testid="step-tab-1"]')).toBeTruthy();
    expect(document.querySelector('[data-testid="step-tab-4"]')).toBeTruthy();
    expect(document.querySelector('[data-testid="official-milestone-group-4"]')).toBeTruthy();
    // Ngày chỉ có YYYY-MM-DD phải giữ nguyên, không lùi một ngày ở múi giờ UTC+7
    expect(el.querySelector('time[datetime="2026-12-30"]')?.textContent).toBe('30/12/2026');
    expect(document.querySelector('time[datetime="2026-11-15"]')?.textContent).toBe('15/11/2026');
    component.managementDialogOpen.set(false);
    fixture.detectChanges();

    // Fallback sequential edges when prerequisite_milestone_ids is empty
    const sequentialMilestones = [
      { ...root, id: 'seq-1', title: 'Chặng 1', sequence_order: 1, prerequisite_milestone_ids: [] },
      { ...root, id: 'seq-2', title: 'Chặng 2', sequence_order: 2, prerequisite_milestone_ids: [] },
      { ...root, id: 'seq-3', title: 'Chặng 3', sequence_order: 3, prerequisite_milestone_ids: [] },
    ];
    service.milestones.set(sequentialMilestones);
    service.selectedRoadmapDetail.set({
      ...mockDetail,
      status: 'ACTIVE',
      milestones: sequentialMilestones,
      scheduled_tasks: [],
    });
    fixture.detectChanges();
    expect(el.querySelectorAll('[data-testid="roadmap-tree-svg"] path.tree-edge--milestone')).toHaveLength(2);

    // Self-loop / invalid links do not crash or wipe out valid edges
    const mixedInvalidMilestones = [
      { ...root, id: 'inv-1', title: 'Gốc', sequence_order: 1, prerequisite_milestone_ids: ['inv-1'] },
      { ...root, id: 'inv-2', title: 'Tiếp theo', sequence_order: 2, prerequisite_milestone_ids: ['inv-1', 'missing-id'] },
    ];
    service.milestones.set(mixedInvalidMilestones);
    service.selectedRoadmapDetail.set({
      ...mockDetail,
      status: 'ACTIVE',
      milestones: mixedInvalidMilestones,
      scheduled_tasks: [],
    });
    fixture.detectChanges();
    expect(el.querySelectorAll('[data-testid="roadmap-tree-svg"] path.tree-edge--milestone')).toHaveLength(1);
    expect(el.querySelector('.tree-notice')?.textContent).toContain('không hợp lệ');

    // Empty milestones state renders floating onboarding card with "Thiết lập cột mốc"
    service.milestones.set([]);
    service.selectedRoadmapDetail.set({
      ...mockDetail,
      status: 'INITIALIZED',
      milestones: [],
      scheduled_tasks: [],
    });
    fixture.detectChanges();
    expect(el.querySelector('[data-testid="roadmap-tree-canvas"]')).toBeNull();
    const emptyCard = el.querySelector('[data-testid="canvas-empty-onboarding-card"]');
    expect(emptyCard).toBeTruthy();
    const setupBtn = el.querySelector<HTMLButtonElement>('[data-testid="canvas-setup-milestones-btn"]');
    expect(setupBtn?.textContent).toContain('Thiết lập cột mốc');
    setupBtn?.click();
    fixture.detectChanges();
    expect(component.managementDialogOpen()).toBe(true);
    expect(service.activeStep()).toBe(2);
  });


  it('hiển thị đầy đủ 4 tab bước lập kế hoạch với thuộc tính A11y chuẩn', () => {
    service.setActiveStep(1);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const tablist = compiled.querySelector('[role="tablist"]');
    expect(tablist).toBeTruthy();

    const step1Tab = compiled.querySelector('[data-testid="step-tab-1"]');
    expect(step1Tab?.getAttribute('aria-selected')).toBe('true');
    expect(compiled.querySelector('[data-testid="step-tab-2"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="step-tab-3"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="step-tab-4"]')).toBeTruthy();

    const step1Panel = compiled.querySelector('[data-testid="step-1-panel"]');
    expect(step1Panel).toBeTruthy();
  });

  it('cho phép chọn prior_knowledge_level và tạo mới Goal & Roadmap trực tiếp từ form ở Bước 1', () => {
    service.setActiveStep(1);
    fixture.detectChanges();

    const createSpy = vi.spyOn(service, 'createRoadmap');
    component.toggleCreateForm();
    fixture.detectChanges();

    component.newGoalTitle.set('Chinh phục AI Evaluation Harness');
    component.newGoalDescription.set('Kiểm thử 5 Golden Datasets');
    component.newStartDate.set('2026-11-02');
    component.newTargetDate.set('2026-12-15');

    const compiled = fixture.nativeElement as HTMLElement;
    const intermediateBtn = compiled.querySelector(
      '[data-testid="knowledge-level-INTERMEDIATE"]'
    ) as HTMLButtonElement;
    expect(intermediateBtn).toBeTruthy();
    intermediateBtn.click();
    fixture.detectChanges();

    expect(component.newPriorKnowledgeLevel()).toBe('INTERMEDIATE');

    const submitBtn = compiled.querySelector(
      '[data-testid="submit-create-roadmap-btn"]'
    ) as HTMLButtonElement;
    submitBtn.click();

    expect(createSpy).toHaveBeenCalledWith({
      title: 'Chinh phục AI Evaluation Harness',
      description: 'Kiểm thử 5 Golden Datasets',
      goal_title: 'Chinh phục AI Evaluation Harness',
      goal_description: 'Kiểm thử 5 Golden Datasets',
      prior_knowledge_level: 'INTERMEDIATE',
      start_date: '2026-11-02',
      target_date: '2026-12-15',
    });

    const postReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.BASE);
    postReq.flush({
      ...mockDetail,
      id: 'rm-new-2',
      goal_id: 'g-new-2',
      title: 'Chinh phục AI Evaluation Harness',
    });

    const clarifyReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.CLARIFY_QUESTIONS('g-new-2')
    );
    clarifyReq.flush({
      questions: [
        {
          question_id: 'q1',
          text: 'Mức độ nắm vững Pydantic v2 của bạn?',
          question_type: 'single_choice',
          options: [
            { id: 'unknown', label: 'Chưa rõ' },
            { id: 'basic', label: 'Cơ bản' },
            { id: 'deep', label: 'Chuyên sâu' },
          ],
        },
      ],
    });
    fixture.detectChanges();

    expect(compiled.querySelector('[data-testid="clarification-questionnaire-card"]')).toBeTruthy();
  });

  it('cho phép trả lời phỏng vấn chẩn đoán và chuyển sang Bước 2', () => {
    service.setActiveStep(1);
    service.clarificationQuestions.set([
      {
        question_id: 'q-test-1',
        id: 'q-test-1',
        text: 'Bạn đã quen thuộc với Hexagonal Architecture chưa?',
        question: 'Bạn đã quen thuộc với Hexagonal Architecture chưa?',
        placeholder: 'Chọn một đáp án',
        question_type: 'single_choice',
        options: [
          { id: 'none', label: 'Chưa từng' },
          { id: 'concept', label: 'Đã biết khái niệm' },
          { id: 'production', label: 'Đã triển khai thực tế' },
        ],
        question_purpose: 'Đánh giá kinh nghiệm kiến trúc',
        expected_answer_format: 'text',
        diagnostic_dimension: 'EXPERIENCE',
      },
    ]);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const optBtn = compiled.querySelector(
      '[data-testid="question-0-opt-1"]'
    ) as HTMLButtonElement;
    expect(optBtn).toBeTruthy();
    optBtn.click();
    fixture.detectChanges();

    expect(component.userAnswers()['q-test-1']).toBe('Đã biết khái niệm');

    const submitClarifyBtn = compiled.querySelector(
      '[data-testid="submit-clarification-btn"]'
    ) as HTMLButtonElement;
    expect(submitClarifyBtn).toBeTruthy();
    submitClarifyBtn.click();

    const ansReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.CLARIFY_ANSWERS(mockDetail.goal_id)
    );
    expect(ansReq.request.method).toBe('POST');
    expect(ansReq.request.body.answers[0].answer).toBe('Đã biết khái niệm');
    ansReq.flush({
      goal_id: mockDetail.goal_id,
      clarification_context: 'Học viên đã biết khái niệm Hexagonal Architecture.',
      message: 'Updated',
    });
    fixture.detectChanges();

    expect(service.activeStep()).toBe(2);
  });

  it('cho phép bấm Bỏ qua phỏng vấn (Skip) để lưu trạng thái SKIPPED qua API và chuyển thẳng sang Bước 2', () => {
    service.setActiveStep(1);
    service.clarificationQuestions.set([
      {
        question_id: 'q-skip-1',
        id: 'q-skip-1',
        text: 'Câu hỏi tùy chọn?',
        question: 'Câu hỏi tùy chọn?',
        placeholder: 'Chọn đáp án',
        question_type: 'single_choice',
        options: [
          { id: 'a', label: 'A' },
          { id: 'b', label: 'B' },
        ],
        question_purpose: 'Thăm dò sở thích',
        expected_answer_format: 'text',
        diagnostic_dimension: 'PREFERENCE',
      },
    ]);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const skipBtn = compiled.querySelector(
      '[data-testid="skip-clarification-btn"]'
    ) as HTMLButtonElement;
    expect(skipBtn).toBeTruthy();
    skipBtn.click();

    const skipReq = httpTesting.expectOne(
      API_ENDPOINTS.ROADMAPS.CLARIFY_SKIP(mockDetail.goal_id)
    );
    expect(skipReq.request.method).toBe('POST');
    expect(skipReq.request.body).toEqual({
      session_id: null,
      skipped_question_ids: ['q-skip-1'],
    });
    skipReq.flush({
      goal_id: mockDetail.goal_id,
      status: 'SKIPPED',
      clarification_context: '{"status":"SKIPPED"}',
      unresolved_assumptions: ['Giả định trình độ BEGINNER'],
      message: 'Clarification survey skipped and assumptions recorded',
    });
    fixture.detectChanges();

    expect(service.activeStep()).toBe(2);
  });

  it('cho phép thêm/sửa cột mốc và bấm Phê duyệt Cột mốc ở Bước 2', () => {
    service.setActiveStep(2);
    fixture.detectChanges();

    const approveSpy = vi.spyOn(service, 'approveMilestones');
    const compiled = fixture.nativeElement as HTMLElement;

    const addBtn = compiled.querySelector('[data-testid="add-milestone-btn"]') as HTMLButtonElement;
    addBtn.click();
    fixture.detectChanges();

    expect(service.editableMilestones().length).toBe(2);

    const approveBtn = compiled.querySelector(
      '[data-testid="approve-milestones-btn"]'
    ) as HTMLButtonElement;
    approveBtn.click();

    expect(approveSpy).toHaveBeenCalledWith(mockDetail.id);
    const req = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockDetail.id));
    req.flush({
      roadmap_id: mockDetail.id,
      milestones: [
        {
          ...mockDetail.milestones![0],
          status: 'APPROVED',
        },
      ],
    });
    fixture.detectChanges();

    expect(service.activeStep()).toBe(3);
  });

  it('hiển thị danh sách nhiệm vụ theo Cột mốc và tài liệu học ở Bước 3, chuyển sang Bước 4 khi bấm xác nhận', () => {
    service.milestones.set([
      {
        ...mockDetail.milestones![0],
        status: 'APPROVED',
      },
    ]);
    service.editableTasks.set([
      {
        task_id: 'task-step3-1',
        milestone_id: mockDetail.milestones![0].id,
        milestone_sequence_order: 1,
        title: 'Nhiệm vụ Bước 3',
        description: 'Chi tiết nhiệm vụ',
        task_type: 'PRACTICE',
        learning_objective: 'Nắm vững kiến thức thực hành',
        completion_criteria: 'Viết unit test pass 100%',
        learning_resources: [
          {
            title: 'Tài liệu kiến trúc Clean Architecture',
            url: 'https://example.com/clean-arch',
            type: 'ARTICLE',
            description: 'Đọc chương 1-3',
          },
        ],
        estimated_minutes: 60,
        scheduled_date: '2026-11-02',
        scheduled_start: '19:00',
        scheduled_end: '20:00',
        prerequisite_ids: [],
      },
    ]);
    service.setActiveStep(3);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="milestone-task-group-0"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="task-learning-resources"]')).toBeTruthy();

    const confirmBtn = compiled.querySelector(
      '[data-testid="confirm-tasks-to-step-4-btn"]'
    ) as HTMLButtonElement;
    expect(confirmBtn).toBeTruthy();
    confirmBtn.click();
    fixture.detectChanges();

    expect(service.activeStep()).toBe(4);
  });

  it('hiển thị cảnh báo Soft Overflow ở Bước 4 và khóa nút Apply cho đến khi người học tích xác nhận', () => {
    const draftProposal: ScheduleProposalResponse = {
      id: 'prop-soft-1',
      roadmap_id: mockDetail.id,
      user_id: mockDetail.user_id,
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
          title: 'Ôn tập chuyên sâu Mode B',
          estimated_minutes: 90,
          scheduled_date: '2026-11-02',
          scheduled_start: '20:20',
          scheduled_end: '21:50',
          task_type: 'PRACTICE',
          learning_objective: 'Ôn tập',
          completion_criteria: 'Hoàn thành bài ôn',
          learning_resources: [],
        },
      ],
      schedule_blocks: [
        {
          task_id: 'task-1',
          sequence_in_task: 1,
          block_date: '2026-11-02',
          scheduled_start: '2026-11-02T20:20:00Z',
          scheduled_end: '2026-11-02T21:05:00Z',
          scheduled_duration_minutes: 45,
        },
        {
          task_id: 'task-1',
          sequence_in_task: 2,
          block_date: '2026-11-03',
          scheduled_start: '2026-11-03T20:20:00Z',
          scheduled_end: '2026-11-03T21:05:00Z',
          scheduled_duration_minutes: 45,
        },
      ],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [
        {
          task_index: 0,
          task_title: 'Ôn tập chuyên sâu Mode B',
          scheduled_date: '2026-11-02',
          overflow_minutes: 20,
          message: 'Tràn 20 phút cuối ngày.',
        },
      ],
      advisory_warnings: [],
      diff_summary: {
        preserved_completed_tasks_count: 3,
        replaceable_pending_tasks_count: 1,
        inserted_tasks_count: 1,
      },
      proposal_data: {},
      applied_at: null,
      created_at: '2026-10-30T08:00:00Z',
      updated_at: '2026-10-30T08:00:00Z',
    };

    service.milestones.set([
      {
        ...mockDetail.milestones![0],
        status: 'APPROVED',
      },
    ]);
    service.currentProposal.set(draftProposal);
    service.editableTasks.set([
      {
        task_id: 'task-1',
        milestone_id: 'ms-1',
        milestone_sequence_order: 1,
        title: 'Ôn tập chuyên sâu Mode B',
        description: null,
        task_type: 'PRACTICE',
        learning_objective: 'Ôn tập chuyên sâu',
        completion_criteria: 'Xong bài kiểm tra',
        learning_resources: [],
        estimated_minutes: 90,
        scheduled_date: '2026-11-02',
        scheduled_start: '20:20',
        scheduled_end: '21:50',
        prerequisite_ids: [],
      },
    ]);
    service.setActiveStep(4);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const warningPanel = compiled.querySelector('[data-testid="soft-overflow-warning-panel"]');
    expect(warningPanel).toBeTruthy();
    expect(compiled.querySelectorAll('[data-testid="proposal-schedule-blocks"] tbody tr').length).toBe(2);

    const applyBtn = compiled.querySelector('[data-testid="apply-proposal-btn"]') as HTMLButtonElement;
    expect(applyBtn.disabled).toBe(true);

    // Check confirmation checkbox
    const checkbox = compiled.querySelector(
      '[data-testid="confirm-soft-overflow-checkbox"]'
    ) as HTMLInputElement;
    checkbox.checked = true;
    checkbox.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    expect(service.confirmSoftOverflow()).toBe(true);
    expect(applyBtn.disabled).toBe(false);
  });

  it('cho biết buổi nào giữ nguyên, buổi nào được dời và vì sao khi dời lịch', () => {
    const draft = (movedTasks: unknown[]) =>
      ({
        id: 'prop-reopt',
        roadmap_id: mockDetail.id,
        user_id: 'u-1',
        proposal_type: 'SCHEDULE_ONLY_REOPTIMIZE',
        status: 'DRAFT',
        tasks: [],
        schedule_blocks: [
          { task_id: 't-1', sequence_in_task: 1, scheduled_duration_minutes: 45 },
          { task_id: 'pinned', sequence_in_task: 1, scheduled_duration_minutes: 90 },
        ],
        dependencies: [],
        violations: [],
        soft_overflow_warnings: [],
        advisory_warnings: [],
        diff_summary: {
          preserved_completed_tasks_count: 0,
          replaceable_pending_tasks_count: 45,
          inserted_tasks_count: 45,
          unchanged_tasks_count: 45 - movedTasks.length,
          moved_tasks: movedTasks,
          recovery: {
            strategy_title: 'Học bù nhẹ nhàng',
            placement_rationale: 'Bạn bận đột xuất nên giữ nhịp cũ.',
            daily_load_percent: 80,
            light_load_relaxed: false,
            session_minutes: 25,
            window_days: 14,
            window_minutes_before: 600,
            window_minutes_after: 690,
            deadline_slip_days: 0,
            weekly_reschedules_left_after_apply: 2,
            next_session_start: '2026-12-28T19:00:00',
          },
        },
        proposal_data: {},
        applied_at: null,
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      }) as unknown as NonNullable<ReturnType<typeof service.currentProposal>>;
    service.currentProposal.set(
      draft([
        {
          task_id: 't-1',
          title: 'Viết Dockerfile',
          old_start: '2026-12-26T08:30:00',
          new_start: '2026-12-28T19:00:00',
          reason: 'OUTSIDE_AVAILABILITY',
        },
      ])
    );
    service.setActiveStep(4);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const text = (id: string) => root.querySelector(`[data-testid="${id}"]`)?.textContent ?? '';
    expect(text('diff-unchanged-count')).toContain('44 buổi');
    expect(text('diff-moved-count')).toContain('1 buổi');
    expect(text('moved-sessions-list')).toContain('T7 26/12, 08:30');
    expect(text('moved-sessions-list')).toContain('T2 28/12, 19:00');
    expect(text('moved-sessions-list')).toContain('Giờ cũ không còn rảnh');
    expect(text('recovery-strategy')).toContain('Học bù nhẹ nhàng');
    expect(text('recovery-duration')).toBe('45 phút');
    expect(text('recovery-strategy')).not.toContain('25 phút');
    expect(text('recovery-strategy')).toContain('10 giờ → 11,5 giờ');
    expect(text('recovery-strategy')).toContain('Không bị lùi');
    expect(root.querySelector('[data-testid="diff-replaced-count"]')).toBeNull();

    service.currentProposal.set(draft([]));
    fixture.detectChanges();
    expect(root.querySelector('[data-testid="recovery-duration"]')).toBeNull();
    expect(text('no-session-moved')).toContain('không cần dời buổi nào');
  });

  it('chỉ mời bắt đầu lại khi lộ trình đang học đã bị gián đoạn', () => {
    const root = fixture.nativeElement as HTMLElement;
    const notice = () => root.querySelector('[data-testid="dormant-notice"]');
    component.detailRouteId.set(mockDetail.id);
    service.selectedRoadmapDetail.set({ ...mockDetail, status: 'ACTIVE', is_dormant: false });
    fixture.detectChanges();
    expect(notice()).toBeNull();

    service.selectedRoadmapDetail.set({
      ...mockDetail, status: 'ACTIVE', is_dormant: true, idle_days: 9,
    });
    fixture.detectChanges();
    expect(notice()?.textContent).toContain('9 ngày');
    root.querySelector<HTMLButtonElement>('[data-testid="open-reset-ritual-btn"]')!.click();
    expect(component.resetDialogOpen()).toBe(true);
  });

  it('hiển thị Lịch học Chính thức (OfficialSchedule) theo từng Cột mốc ở Bước 4 và đóng SSE khi destroy', () => {
    const closeSpy = vi.spyOn(service, 'closeActiveStream');

    service.selectedRoadmapDetail.set({
      ...mockDetail,
      status: 'ACTIVE',
      official_schedule: {
        id: 'off-1',
        roadmap_id: mockDetail.id,
        total_sessions: 1,
        total_planned_minutes: 60,
        buffer_minutes_per_week: 60,
        recovery_window_days: 7,
        daily_workload_cap_minutes: 180,
        stability_weight: 0.8,
        activated_at: '2026-10-30T10:00:00Z',
        created_at: '2026-10-30T10:00:00Z',
        updated_at: '2026-10-30T10:00:00Z',
      },
      scheduled_tasks: [
        {
          task_id: 'task-off-1',
          roadmap_id: mockDetail.id,
          milestone_id: 'ms-1',
          title: 'Phiên học chính thức #1',
          estimated_minutes: 60,
          scheduled_date: '2026-11-02',
          scheduled_start: '2026-11-02T19:30:00Z',
          scheduled_end: '2026-11-02T20:30:00Z',
          status: 'PENDING',
          roadmap_target_date: '2026-12-30',
        },
      ],
    });
    service.setActiveStep(4);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="official-total-sessions"]')?.textContent).toContain(
      '1 phiên học'
    );
    expect(
      compiled.querySelector('[data-testid="official-task-item-task-off-1"]')?.textContent
    ).toContain('Phiên học chính thức #1');

    fixture.destroy();
    expect(closeSpy).toHaveBeenCalled();
  });

  describe('Onboarding Modal Cấu hình Rảnh lai (FR-PLAN-001)', () => {
    beforeEach(() => {
      // Simulate unconfigured user profile (id is null, not saved yet)
      component.availabilityService.profile.set({
        id: null,
        user_id: mockDetail.user_id,
        mode: 'MODE_A',
        calendar_integration_mode: 'NONE',
        min_session_minutes: 30,
        weekly_schedule: createDefaultSchedule(),
        total_weekly_hours: 16.0,
        updated_at: '2026-10-30T08:00:00Z',
      });
      fixture.detectChanges();
    });

    it('mở Onboarding Modal khi người dùng chưa có cấu hình rảnh và click "+ Tạo Mục tiêu & Lộ trình mới"', () => {
      component.toggleCreateForm();
      fixture.detectChanges();

      expect(component.showOnboardingModal()).toBe(true);
      expect(component.showCreateForm()).toBe(false);

      const compiled = fixture.nativeElement as HTMLElement;
      const modal = compiled.querySelector('[data-testid="availability-onboarding-modal"]');
      expect(modal).toBeTruthy();

      const modalTitle = modal?.querySelector('#onboarding-modal-title');
      expect(modalTitle?.textContent).toContain('Thiết lập Nguồn Thời gian Rảnh cho AI');

      // Close modal
      const closeBtn = modal?.querySelector('[data-testid="close-onboarding-modal-btn"]') as HTMLButtonElement;
      expect(closeBtn).toBeTruthy();
      closeBtn.click();
      fixture.detectChanges();

      expect(component.showOnboardingModal()).toBe(false);
    });

    it('liên kết Google Calendar: đổi mode sang CONNECTED, gọi PUT API, đóng modal và mở form tạo lộ trình', () => {
      component.toggleCreateForm();
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const connectBtn = compiled.querySelector(
        '[data-testid="onboard-connect-google-btn"]'
      ) as HTMLButtonElement;
      expect(connectBtn).toBeTruthy();

      connectBtn.click();

      const putReq = httpTesting.expectOne(API_ENDPOINTS.SETTINGS.AVAILABILITY);
      expect(putReq.request.method).toBe('PUT');
      expect(putReq.request.body.calendar_integration_mode).toBe('CONNECTED');

      putReq.flush({
        id: 'avail-connected-id',
        user_id: mockDetail.user_id,
        mode: 'MODE_A',
        calendar_integration_mode: 'CONNECTED',
        min_session_minutes: 30,
        weekly_schedule: createDefaultSchedule(),
        total_weekly_hours: 16.0,
        updated_at: '2026-10-30T08:00:00Z',
      });
      fixture.detectChanges();

      expect(component.showOnboardingModal()).toBe(false);
      expect(component.showCreateForm()).toBe(true);
      expect(component.roadmapService.successMessage()).toBe('Đã liên kết Google Calendar thành công!');
    });

    it('chọn Preset Busy Pro: áp dụng 13.5h, gọi PUT API, đóng modal và mở form tạo lộ trình', () => {
      component.toggleCreateForm();
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const presetBtn = compiled.querySelector(
        '[data-testid="onboard-preset-busy-pro"]'
      ) as HTMLButtonElement;
      expect(presetBtn).toBeTruthy();

      presetBtn.click();

      const putReq = httpTesting.expectOne(API_ENDPOINTS.SETTINGS.AVAILABILITY);
      expect(putReq.request.method).toBe('PUT');

      putReq.flush({
        id: 'avail-busy-pro-id',
        user_id: mockDetail.user_id,
        mode: 'MODE_A',
        calendar_integration_mode: 'NONE',
        min_session_minutes: 30,
        weekly_schedule: component.availabilityService.weeklySchedule(),
        total_weekly_hours: 13.5,
        updated_at: '2026-10-30T08:00:00Z',
      });
      fixture.detectChanges();

      expect(component.availabilityService.totalWeeklyHours()).toBe(13.5);
      expect(component.showOnboardingModal()).toBe(false);
      expect(component.showCreateForm()).toBe(true);
      expect(component.roadmapService.successMessage()).toBe('Đã áp dụng mẫu quỹ giờ rảnh thành công!');
    });

    it('chọn Preset Uni Student: áp dụng 15.5h, gọi PUT API, đóng modal và mở form tạo lộ trình', () => {
      component.toggleCreateForm();
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const presetBtn = compiled.querySelector(
        '[data-testid="onboard-preset-uni-student"]'
      ) as HTMLButtonElement;
      expect(presetBtn).toBeTruthy();

      presetBtn.click();

      const putReq = httpTesting.expectOne(API_ENDPOINTS.SETTINGS.AVAILABILITY);
      expect(putReq.request.method).toBe('PUT');

      putReq.flush({
        id: 'avail-student-id',
        user_id: mockDetail.user_id,
        mode: 'MODE_A',
        calendar_integration_mode: 'NONE',
        min_session_minutes: 30,
        weekly_schedule: component.availabilityService.weeklySchedule(),
        total_weekly_hours: 15.5,
        updated_at: '2026-10-30T08:00:00Z',
      });
      fixture.detectChanges();

      expect(component.availabilityService.totalWeeklyHours()).toBe(15.5);
      expect(component.showOnboardingModal()).toBe(false);
      expect(component.showCreateForm()).toBe(true);
    });

    it('chọn Preset Bootcamper: áp dụng 36.0h, gọi PUT API, đóng modal và mở form tạo lộ trình', () => {
      component.toggleCreateForm();
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const presetBtn = compiled.querySelector(
        '[data-testid="onboard-preset-bootcamper"]'
      ) as HTMLButtonElement;
      expect(presetBtn).toBeTruthy();

      presetBtn.click();

      const putReq = httpTesting.expectOne(API_ENDPOINTS.SETTINGS.AVAILABILITY);
      expect(putReq.request.method).toBe('PUT');

      putReq.flush({
        id: 'avail-bootcamp-id',
        user_id: mockDetail.user_id,
        mode: 'MODE_A',
        calendar_integration_mode: 'NONE',
        min_session_minutes: 30,
        weekly_schedule: component.availabilityService.weeklySchedule(),
        total_weekly_hours: 36.0,
        updated_at: '2026-10-30T08:00:00Z',
      });
      fixture.detectChanges();

      expect(component.availabilityService.totalWeeklyHours()).toBe(36.0);
      expect(component.showOnboardingModal()).toBe(false);
      expect(component.showCreateForm()).toBe(true);
    });

    it('hiển thị nút quay lại Danh mục Lộ trình (/roadmaps)', () => {
      const compiled = fixture.nativeElement as HTMLElement;
      const backBtn = compiled.querySelector('[data-testid="back-to-roadmaps-hub"]') as HTMLAnchorElement;
      expect(backBtn).toBeTruthy();
      expect(backBtn.getAttribute('routerLink') || backBtn.getAttribute('href')).toContain('/roadmaps');
      expect(backBtn.textContent).toContain('Danh mục Lộ trình');
    });

    it('tự động mở form tạo lộ trình và dọn query param khi queryParam có autoOpen=true', () => {
      const route = TestBed.inject(ActivatedRoute);
      const router = TestBed.inject(Router);
      const navigateSpy = vi.spyOn(router, 'navigate').mockResolvedValue(true);

      vi.spyOn(route.snapshot.queryParamMap, 'get').mockImplementation((k: string) => {
        if (k === 'autoOpen') return 'true';
        return null;
      });
      route.snapshot.queryParams = { autoOpen: 'true' };

      vi.spyOn(component.availabilityService, 'hasConfiguredAvailability').mockReturnValue(true);

      component.ngOnInit();

      httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.BASE).flush([mockDetail]);
      httpTesting.expectOne(API_ENDPOINTS.SETTINGS.AVAILABILITY).flush({
        id: '018f0000-0000-7000-8000-000000000055',
        user_id: mockDetail.user_id,
        mode: 'MODE_A',
        calendar_integration_mode: 'NONE',
        min_session_minutes: 30,
        weekly_schedule: createDefaultSchedule(),
        total_weekly_hours: 16.0,
        updated_at: '2026-10-30T08:00:00Z',
      });

      expect(component.showCreateForm()).toBe(true);
      expect(navigateSpy).toHaveBeenCalledWith([], {
        relativeTo: route,
        queryParams: {},
        replaceUrl: true,
      });
    });

    it('khi Google Calendar isConnected === true (dù chưa có profile lịch rảnh), hasConfiguredAvailability và checkPrerequisites trả về true và mở form tạo lộ trình', () => {
      component.availabilityService.profile.set(null);
      mockCalendarService.isConnected.set(true);

      expect(component.availabilityService.hasConfiguredAvailability()).toBe(true);

      component.toggleCreateForm();

      const req = httpTesting.expectOne(API_ENDPOINTS.SETTINGS.AVAILABILITY);
      req.flush(null);
      fixture.detectChanges();

      expect(component.showOnboardingModal()).toBe(false);
      expect(component.showCreateForm()).toBe(true);
    });
  });

  describe('FIT_CAPACITY & PRELIMINARY_UNSCHEDULABLE (DEF-05)', () => {
    it('hiển thị FIT_CAPACITY scope panel khi 409 SCOPE_APPROVAL_REQUIRED -> xác nhận checkbox -> 200 OK -> mở khóa Bước 3 dù cột mốc hoãn vẫn PENDING', () => {
      const twoMilestones = [
        {
          id: 'ms-1',
          roadmap_id: mockDetail.id,
          sequence_order: 1,
          title: 'Chặng 1: Nền tảng cốt lõi',
          description: 'Core',
          estimated_effort_minutes: 180,
          status: 'PENDING',
          created_at: '2026-10-30T08:00:00Z',
          updated_at: '2026-10-30T08:00:00Z',
        },
        {
          id: 'ms-2',
          roadmap_id: mockDetail.id,
          sequence_order: 2,
          title: 'Chặng 2: Mở rộng chuyên sâu',
          description: 'Deferred',
          estimated_effort_minutes: 240,
          status: 'PENDING',
          created_at: '2026-10-30T08:00:00Z',
          updated_at: '2026-10-30T08:00:00Z',
        },
      ];
      service.loadRoadmapDetail(mockDetail.id);
      httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockDetail.id)).flush({
        ...mockDetail,
        milestones: twoMilestones,
      });
      fixture.detectChanges();

      expect(service.activeStep()).toBe(2);

      const compiled = fixture.nativeElement as HTMLElement;
      const approveBtn = compiled.querySelector('[data-testid="approve-milestones-btn"]') as HTMLButtonElement;
      approveBtn.click();

      const conflictPrelim = {
        status: 'FIT_CAPACITY_REQUIRES_APPROVAL',
        scope_proposal_version: 1,
        scope_proposal_hash: 'hash-v1',
        requires_learner_approval: true,
        scope_approval_status: 'PENDING_LEARNER_APPROVAL',
        hard_packable_capacity_minutes: 240,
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
            title: 'Chặng 2: Mở rộng chuyên sâu',
            estimated_effort_minutes: 240,
          },
        ],
        feasibility_reasons: [],
      };

      const firstReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockDetail.id));
      firstReq.flush(
        {
          code: 'SCOPE_APPROVAL_REQUIRED',
          message: 'Cần xác nhận thu gọn phạm vi FIT_CAPACITY phiên bản v1.',
          detail: 'Cần xác nhận thu gọn phạm vi FIT_CAPACITY phiên bản v1.',
          scope_proposal_version: 1,
          preliminary_feasibility: conflictPrelim,
        },
        { status: 409, statusText: 'Conflict' }
      );
      fixture.detectChanges();

      // Still on Step 2, FIT_CAPACITY panel is rendered with kept/deferred/version
      expect(service.activeStep()).toBe(2);
      expect(compiled.querySelector('[data-testid="fit-capacity-scope-panel"]')).toBeTruthy();
      expect(compiled.querySelector('[data-testid="scope-proposal-version-badge"]')?.textContent).toContain('v1');
      expect(compiled.querySelector('[data-testid="kept-scope-list"]')?.textContent).toContain('Chặng 1: Nền tảng cốt lõi');
      expect(compiled.querySelector('[data-testid="deferred-scope-list"]')?.textContent).toContain('Chặng 2: Mở rộng chuyên sâu');
      expect(compiled.querySelector('[data-testid="milestone-scope-badge-0"]')?.textContent).toContain('Trong phạm vi giữ lại');
      expect(compiled.querySelector('[data-testid="milestone-scope-badge-1"]')?.textContent).toContain('Tạm hoãn sau');

      const confirmApproveBtn = compiled.querySelector(
        '[data-testid="confirm-fit-capacity-approve-btn"]'
      ) as HTMLButtonElement;
      expect(confirmApproveBtn.disabled).toBe(true);

      const checkbox = compiled.querySelector('[data-testid="confirm-fit-capacity-checkbox"]') as HTMLInputElement;
      checkbox.click();
      fixture.detectChanges();
      expect(confirmApproveBtn.disabled).toBe(false);

      // Simulate stale version mismatch 409 bumping v1 -> v2
      confirmApproveBtn.click();
      const staleReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockDetail.id));
      staleReq.flush(
        {
          code: 'SCOPE_APPROVAL_REQUIRED',
          message: 'Phiên bản phạm vi đã cập nhật lên v2.',
          detail: 'Phiên bản phạm vi đã cập nhật lên v2.',
          scope_proposal_version: 2,
          preliminary_feasibility: {
            ...conflictPrelim,
            scope_proposal_version: 2,
          },
        },
        { status: 409, statusText: 'Conflict' }
      );
      fixture.detectChanges();

      expect(compiled.querySelector('[data-testid="scope-proposal-version-badge"]')?.textContent).toContain('v2');
      const checkboxAfterStale = compiled.querySelector('[data-testid="confirm-fit-capacity-checkbox"]') as HTMLInputElement;
      expect(checkboxAfterStale.checked).toBe(false);
      expect(confirmApproveBtn.disabled).toBe(true);

      // Re-confirm v2 and succeed 200 OK
      checkboxAfterStale.click();
      fixture.detectChanges();
      confirmApproveBtn.click();

      const okReq = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockDetail.id));
      expect(okReq.request.body).toEqual({
        confirmed_scope_proposal_version: 2,
        accept_fit_capacity: true,
      });
      okReq.flush({
        roadmap_id: mockDetail.id,
        milestones: [
          { ...twoMilestones[0], status: 'APPROVED' },
          { ...twoMilestones[1], status: 'PENDING' },
        ],
        preliminary_feasibility: {
          ...conflictPrelim,
          scope_proposal_version: 2,
          scope_approval_status: 'APPROVED_BY_LEARNER',
          approved_scope_version: 2,
        },
      });
      fixture.detectChanges();

      expect(service.areMilestonesApproved()).toBe(true);
      expect(service.activeStep()).toBe(3);
      expect(compiled.querySelector('[data-testid="step-3-panel"]')).toBeTruthy();
      expect(compiled.querySelector('[data-testid="unapproved-milestones-guard"]')).toBeNull();
    });

    it('hiển thị PRELIMINARY_UNSCHEDULABLE alert với lý do & gợi ý điều chỉnh và khóa nút phê duyệt', () => {
      service.setActiveStep(2);
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const approveBtn = compiled.querySelector('[data-testid="approve-milestones-btn"]') as HTMLButtonElement;
      approveBtn.click();

      const req = httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_APPROVE(mockDetail.id));
      req.flush(
        {
          code: 'PRELIMINARY_UNSCHEDULABLE',
          message: 'Quỹ thời gian khả dụng không đủ cho cột mốc nền tảng đầu tiên.',
          detail: 'Quỹ thời gian khả dụng không đủ cho cột mốc nền tảng đầu tiên.',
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
                message: 'Quỹ thời gian khả dụng (60 phút) không đủ cho cột mốc đầu tiên (180 phút).',
              },
            ],
            adjustment_options: {
              is_approximate: true,
              estimated_earliest_target_date_range: { min_date: '2026-12-20', max_date: '2027-01-05' },
              recommended_additional_weekly_minutes: 150,
            },
          },
        },
        { status: 409, statusText: 'Conflict' }
      );
      fixture.detectChanges();

      const alert = compiled.querySelector('[data-testid="preliminary-unschedulable-alert"]');
      expect(alert).toBeTruthy();
      expect(alert?.textContent).toContain('Quỹ thời gian khả dụng (60 phút) không đủ');
      expect(alert?.textContent).toContain('2026-12-20');
      expect(approveBtn.disabled).toBe(true);
    });
  });

  describe('PR-1: SSE Error UX, Retry/Resume CTA & Apply Checkboxes/Idempotency', () => {
    it('hiển thị banner lỗi fallback tiếng Việt và nút Thử lại khi SSE failed gửi error rỗng "", bấm Thử lại kích hoạt sinh lại đúng stage', () => {
      const aiSseService = TestBed.inject(AiSseService);
      const stream$ = new Subject<AiStreamChunkEvent<unknown>>();
      vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(stream$.asObservable());

      service.setActiveStep(2);
      fixture.detectChanges();

      service.generateMilestonesWithAi(mockDetail.id);
      httpTesting
        .expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS(mockDetail.id))
        .flush({
          job_id: 'job-err-ui-1',
          reservation_id: 'res-err-ui-1',
          roadmap_id: mockDetail.id,
          job_type: 'MILESTONE_GEN',
          status: 'RESERVED',
          stream_url: '/api/v1/roadmaps/jobs/job-err-ui-1/stream',
          jobId: 'job-err-ui-1',
          reservationId: 'res-err-ui-1',
          streamUrl: '/api/v1/roadmaps/jobs/job-err-ui-1/stream',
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
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const errorAlert = compiled.querySelector('[data-testid="roadmap-error-alert"]');
      expect(errorAlert).toBeTruthy();
      expect(errorAlert?.textContent).toContain('Tiến trình sinh lộ trình bằng AI thất bại');

      const retryBtn = compiled.querySelector(
        '[data-testid="roadmap-retry-ai-btn"]'
      ) as HTMLButtonElement;
      expect(retryBtn).toBeTruthy();
      expect(retryBtn.textContent).toContain('Thử lại');

      const generateSpy = vi.spyOn(service, 'generateMilestonesWithAi');
      retryBtn.click();
      fixture.detectChanges();

      expect(generateSpy).toHaveBeenCalledWith(mockDetail.id);
      httpTesting
        .expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS(mockDetail.id))
        .flush({
          job_id: 'job-err-ui-2',
          reservation_id: 'res-err-ui-2',
          roadmap_id: mockDetail.id,
          job_type: 'MILESTONE_GEN',
          status: 'RESERVED',
          stream_url: '/api/v1/roadmaps/jobs/job-err-ui-2/stream',
          jobId: 'job-err-ui-2',
          reservationId: 'res-err-ui-2',
          streamUrl: '/api/v1/roadmaps/jobs/job-err-ui-2/stream',
        } satisfies SseJobTicketResponse);
      service.closeActiveStream();
    });

    it('hiển thị nút Thử lại trên Bước 3/4 khi sinh đề xuất lịch học SSE thất bại và kích hoạt generateScheduleProposalWithAi', () => {
      const aiSseService = TestBed.inject(AiSseService);
      const stream$ = new Subject<AiStreamChunkEvent<unknown>>();
      vi.spyOn(aiSseService, 'observeJobStream').mockReturnValue(stream$.asObservable());

      service.milestones.set([{ ...mockDetail.milestones![0], status: 'APPROVED' }]);
      service.setActiveStep(3);
      fixture.detectChanges();

      service.generateScheduleProposalWithAi(mockDetail.id);
      httpTesting
        .expectOne(API_ENDPOINTS.ROADMAPS.PROPOSALS_GENERATE_JOBS(mockDetail.id))
        .flush({
          job_id: 'job-prop-err-1',
          reservation_id: 'res-prop-err-1',
          roadmap_id: mockDetail.id,
          job_type: 'SCHEDULE_PROPOSAL_GEN',
          status: 'RESERVED',
          stream_url: '/api/v1/roadmaps/jobs/job-prop-err-1/stream',
          jobId: 'job-prop-err-1',
          reservationId: 'res-prop-err-1',
          streamUrl: '/api/v1/roadmaps/jobs/job-prop-err-1/stream',
        } satisfies SseJobTicketResponse);

      stream$.next({
        eventType: 'failed',
        stage: 'FAILED',
        progress: 100,
        error: '',
      });
      stream$.complete();
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      expect(compiled.querySelector('[data-testid="roadmap-error-alert"]')?.textContent).toContain(
        'Tiến trình sinh lộ trình bằng AI thất bại'
      );
      const retryBtn = compiled.querySelector(
        '[data-testid="roadmap-retry-ai-btn"]'
      ) as HTMLButtonElement;
      expect(retryBtn).toBeTruthy();

      const retrySpy = vi.spyOn(service, 'generateScheduleProposalWithAi');
      retryBtn.click();
      expect(retrySpy).toHaveBeenCalledWith(mockDetail.id);
      httpTesting
        .expectOne(API_ENDPOINTS.ROADMAPS.PROPOSALS_GENERATE_JOBS(mockDetail.id))
        .flush({
          job_id: 'job-prop-err-2',
          reservation_id: 'res-prop-err-2',
          roadmap_id: mockDetail.id,
          job_type: 'SCHEDULE_PROPOSAL_GEN',
          status: 'RESERVED',
          stream_url: '/api/v1/roadmaps/jobs/job-prop-err-2/stream',
          jobId: 'job-prop-err-2',
          reservationId: 'res-prop-err-2',
          streamUrl: '/api/v1/roadmaps/jobs/job-prop-err-2/stream',
        } satisfies SseJobTicketResponse);
      service.closeActiveStream();
    });

    it('hiển thị checkbox xác nhận Judge Review & Partial Schedule trên Bước 4 và đính kèm Idempotency-Key khi bấm Apply', () => {
      const proposal: ScheduleProposalResponse = {
        id: 'prop-confirm-1',
        roadmap_id: mockDetail.id,
        user_id: mockDetail.user_id,
        status: 'DRAFT',
        is_valid: true,
        has_soft_overflow: false,
        judge_status: 'NEEDS_REVIEW',
        is_partial_schedule: true,
        feasibility_verdict: 'PARTIAL_OVER_CAPACITY',
        schedule_completeness_status: 'PARTIAL',
        scheduled_tasks_count: 1,
        unscheduled_tasks_count: 1,
        unscheduled_tasks: [
          {
            task_id: 't-backlog-1',
            title: 'Nhiệm vụ đưa vào Backlog',
            task_type: 'PRACTICE',
            estimated_minutes: 60,
            unscheduled_reason: 'OVER_CAPACITY',
          },
        ],
        tasks: [
          {
            task_id: 'task-1',
            milestone_id: 'ms-1',
            title: 'Nhiệm vụ chính',
            estimated_minutes: 60,
            scheduled_date: '2026-11-02',
            scheduled_start: '19:30',
            scheduled_end: '20:30',
            task_type: 'PRACTICE',
          },
        ],
        dependencies: [],
        violations: [],
        soft_overflow_warnings: [],
        advisory_warnings: ['Cần xem lại mật độ học cuối tuần.'],
        diff_summary: {},
        proposal_data: {},
        applied_at: null,
        created_at: '2026-10-30T08:00:00Z',
        updated_at: '2026-10-30T08:00:00Z',
      };

      service.milestones.set([{ ...mockDetail.milestones![0], status: 'APPROVED' }]);
      service.currentProposal.set(proposal);
      service.editableTasks.set([
        {
          task_id: 'task-1',
          milestone_id: 'ms-1',
          milestone_sequence_order: 1,
          title: 'Nhiệm vụ chính',
          task_type: 'PRACTICE',
          estimated_minutes: 60,
          scheduled_date: '2026-11-02',
          scheduled_start: '19:30',
          scheduled_end: '20:30',
          learning_resources: [],
          prerequisite_ids: [],
        },
      ]);
      service.setActiveStep(4);
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const applyBtn = compiled.querySelector('[data-testid="apply-proposal-btn"]') as HTMLButtonElement;
      expect(applyBtn.disabled).toBe(true);

      const judgeCheckbox = compiled.querySelector(
        '[data-testid="confirm-warnings-checkbox"]'
      ) as HTMLInputElement;
      const partialCheckbox = compiled.querySelector(
        '[data-testid="confirm-partial-schedule-checkbox"]'
      ) as HTMLInputElement;
      expect(judgeCheckbox).toBeTruthy();
      expect(partialCheckbox).toBeTruthy();

      judgeCheckbox.checked = true;
      judgeCheckbox.dispatchEvent(new Event('change'));
      fixture.detectChanges();
      expect(applyBtn.disabled).toBe(true);

      partialCheckbox.checked = true;
      partialCheckbox.dispatchEvent(new Event('change'));
      fixture.detectChanges();
      expect(applyBtn.disabled).toBe(false);

      applyBtn.click();

      const applyReq = httpTesting.expectOne(
        API_ENDPOINTS.ROADMAPS.PROPOSAL_APPLY(mockDetail.id, proposal.id)
      );
      expect(applyReq.request.headers.get('Idempotency-Key')).toBeTruthy();
      expect(applyReq.request.body).toEqual({
        confirm_soft_overflow: false,
        confirm_warnings: true,
        confirm_partial_schedule: true,
      });
      applyReq.flush({
        roadmap_id: mockDetail.id,
        roadmap_status: 'ACTIVE',
        official_schedule_id: 'sched-1',
        proposal_id: proposal.id,
        proposal_status: 'APPLIED',
        total_sessions: 1,
        total_planned_minutes: 60,
        preserved_completed_tasks_count: 0,
        replaced_tasks_count: 0,
        inserted_tasks_count: 1,
        affected_tasks_count: 1,
        total_shifted_minutes: 60,
        trigger_type: 'INITIAL_APPLY',
        calendar_sync_status: 'NOT_CONNECTED',
        backlog_unscheduled_tasks_count: 1,
        official_schedule: {
          id: 'sched-1',
          roadmap_id: mockDetail.id,
          total_sessions: 1,
          total_planned_minutes: 60,
          buffer_minutes_per_week: 60,
          recovery_window_days: 7,
          daily_workload_cap_minutes: 180,
          stability_weight: 0.8,
          activated_at: '2026-10-30T10:00:00Z',
          created_at: '2026-10-30T10:00:00Z',
          updated_at: '2026-10-30T10:00:00Z',
        },
      });
      httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.DETAIL(mockDetail.id)).flush(mockDetail);
      httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.BASE).flush([mockDetail]);
    });

    it('hiển thị nhãn Gửi câu trả lời ở Vòng 1 và banner/nút Vòng 2 khi status là WAITING_FOLLOW_UP (BUG-12)', () => {
      service.setActiveStep(1);
      service.clarificationRound.set(1);
      service.clarificationStatus.set('WAITING_ANSWER');
      service.clarificationQuestions.set([
        {
          question_id: 'q-r1',
          id: 'q-r1',
          text: 'Mục tiêu chính của bạn?',
          question: 'Mục tiêu chính của bạn?',
          placeholder: '',
          question_type: 'text',
          options: [],
          question_purpose: '',
          expected_answer_format: 'text',
          diagnostic_dimension: 'GOAL',
        },
      ]);
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const submitBtn = compiled.querySelector('[data-testid="submit-clarification-btn"]');
      expect(submitBtn?.textContent).toContain('Gửi câu trả lời');
      expect(compiled.querySelector('[data-testid="clarification-round-2-banner"]')).toBeNull();

      service.clarificationRound.set(2);
      service.clarificationStatus.set('WAITING_FOLLOW_UP');
      fixture.detectChanges();

      expect(compiled.querySelector('[data-testid="clarification-round-2-badge"]')?.textContent).toContain('Vòng 2');
      expect(compiled.querySelector('[data-testid="clarification-round-2-banner"]')?.textContent).toContain('Vòng 2');
      expect(submitBtn?.textContent).toContain('Xác nhận & Hoàn tất chẩn đoán');
    });

    it('áp dụng đầy đủ cấu trúc chống tràn ngang 375px cho hero, portfolio-select và SSE pipeline steps (BUG-10)', () => {
      service.sseProgress.set({
        stage: 'STREAMING',
        progress: 45,
        message: 'Đang sinh lộ trình...',
        retryCount: 0,
        isStreaming: true,
      });
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      expect(compiled.querySelector('.roadmap-workspace')).toBeTruthy();
      expect(compiled.querySelector('.ff-page-header')).toBeTruthy();
      expect(compiled.querySelector('.header-toolbar')).toBeTruthy();
      expect(compiled.querySelector('.portfolio-select')).toBeTruthy();

      const pipeline = compiled.querySelector('.sse-pipeline-steps');
      expect(pipeline).toBeTruthy();
      const dividers = pipeline?.querySelectorAll('.hidden.sm\\:block');
      expect(dividers?.length).toBe(3);
    });

    it('hiển thị lỗi inline khi tạo lộ trình thiếu tiêu đề và xóa lỗi khi nhập tiêu đề', () => {
      service.setActiveStep(1);
      component.toggleCreateForm();
      component.newGoalTitle.set('   ');
      fixture.detectChanges();

      const submitBtn = fixture.nativeElement.querySelector(
        '[data-testid="submit-create-roadmap-btn"]'
      ) as HTMLButtonElement;
      expect(submitBtn.disabled).toBe(false);
      submitBtn.click();
      fixture.detectChanges();

      expect(component.createTitleError()).toContain('tiêu đề');
      expect(
        fixture.nativeElement.querySelector('[data-testid="create-roadmap-title-error"]')
      ).toBeTruthy();

      component.onNewGoalTitleChange('Học TypeScript');
      fixture.detectChanges();
      expect(component.createTitleError()).toBeNull();
    });

    it('hỏi xác nhận ConfirmDialog khi onArchiveRoadmap và phản ánh proposalDirty qua hasPendingChanges', () => {
      const confirmationService = TestBed.inject(ConfirmationService);
      const confirmSpy = vi.spyOn(confirmationService, 'confirm');

      component.onArchiveRoadmap(mockDetail.id);
      expect(confirmSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          header: 'Lưu trữ lộ trình học?',
          acceptButtonStyleClass: 'p-button-danger',
        })
      );

      expect(component.hasPendingChanges()).toBe(false);
      service.proposalDirty.set(true);
      expect(component.hasPendingChanges()).toBe(true);
    });

    it('bắn toast success khi lưu tài nguyên học tập vào nhiệm vụ qua ff-task-resource-list', () => {
      const appToast = TestBed.inject(AppToastService);
      const successSpy = vi.spyOn(appToast, 'success');

      service.milestones.set([
        {
          ...mockDetail.milestones![0],
          status: 'APPROVED',
        },
      ]);
      service.editableTasks.set([
        {
          task_id: 't-res-1',
          milestone_id: 'ms-1',
          milestone_sequence_order: 1,
          title: 'Task tài nguyên',
          task_type: 'PRACTICE',
          estimated_minutes: 45,
          learning_resources: [],
          prerequisite_ids: [],
        },
      ]);
      service.setActiveStep(3);
      fixture.detectChanges();

      component.onAddTaskResource(0, {
        title: 'Tài liệu Angular',
        url: 'https://angular.dev',
        type: 'DOCS',
        description: null,
      });
      fixture.detectChanges();

      expect(successSpy).toHaveBeenCalledWith(
        'Đã thêm tài liệu học tập',
        expect.stringContaining('Tài liệu Angular')
      );
      expect(service.editableTasks()[0].learning_resources?.length).toBe(1);
    });

    it('hiển thị tài liệu tải lên (#knowledge-source-<uuid>) không phải liên kết và xóa đúng tài nguyên khi có mục lỗi/trùng phía trước', () => {
      service.milestones.set([
        {
          ...mockDetail.milestones![0],
          status: 'APPROVED',
        },
      ]);
      service.editableTasks.set([
        {
          task_id: 't-rag-1',
          milestone_id: 'ms-1',
          milestone_sequence_order: 1,
          title: 'Task kèm tài liệu RAG',
          task_type: 'PRACTICE',
          estimated_minutes: 60,
          learning_resources: [
            {
              title: 'Unsafe JS',
              url: 'javascript:alert(1)',
              type: 'DOCS',
              description: null,
            },
            {
              title: 'Invalid Anchor',
              url: '#other',
              type: 'DOCS',
              description: null,
            },
            {
              title: 'Python Docs',
              url: 'https://docs.python.org/3/',
              type: 'DOCS',
              description: null,
            },
            {
              title: 'Python Docs Duplicate',
              url: 'https://DOCS.PYTHON.ORG/3',
              type: 'DOCS',
              description: null,
            },
            {
              title: 'Bai-giang-tuan-1.pdf',
              url: '#knowledge-source-123e4567-e89b-12d3-a456-426614174000',
              type: 'USER_UPLOAD',
              description: null,
            },
            {
              title: 'FastAPI Docs',
              url: 'https://fastapi.tiangolo.com/',
              type: 'DOCS',
              description: null,
            },
          ],
          prerequisite_ids: [],
        },
      ]);
      service.setActiveStep(3);
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const resourceListEl = compiled.querySelector('[data-testid="task-learning-resources-0"]') as HTMLElement;
      expect(resourceListEl).toBeTruthy();

      const internalDoc = resourceListEl.querySelector('[data-testid="resource-item-internal"]') as HTMLElement | null;
      expect(internalDoc).toBeTruthy();
      expect(internalDoc?.querySelector('a')).toBeNull();
      expect(internalDoc?.textContent).toContain('Bai-giang-tuan-1.pdf');
      expect(internalDoc?.textContent).toContain('Tài liệu đã tải lên');

      // Remove index 2 in normalized list (FastAPI Docs) -> must NOT delete Python Docs or Bai-giang-tuan-1.pdf
      const removeFastApiBtn = resourceListEl.querySelector(
        '[data-testid="remove-resource-btn-2"]'
      ) as HTMLButtonElement | null;
      expect(removeFastApiBtn?.getAttribute('aria-label')).toBe('Xóa tài liệu FastAPI Docs');
      removeFastApiBtn?.click();
      fixture.detectChanges();

      expect(service.editableTasks()[0].learning_resources).toEqual([
        {
          title: 'Python Docs',
          url: 'https://docs.python.org/3/',
          type: 'DOCS',
          description: null,
        },
        {
          title: 'Bai-giang-tuan-1.pdf',
          url: '#knowledge-source-123e4567-e89b-12d3-a456-426614174000',
          type: 'USER_UPLOAD',
          description: null,
        },
      ]);
      expect(service.proposalDirty()).toBe(true);
    });

    it('nhóm các cột mốc chính thức theo Giai đoạn (Phase -> Milestone), hiển thị tài liệu chỉ trên Task và không hiển thị trên Milestone', () => {
      const phasedMilestones = [
        {
          ...mockDetail.milestones![0],
          id: 'ms-p1',
          sequence_order: 1,
          phase_order: 1,
          phase_name: 'Nền tảng Python',
          title: 'Cú pháp & Kiểu dữ liệu',
          status: 'APPROVED',
        },
        {
          ...mockDetail.milestones![0],
          id: 'ms-p2',
          sequence_order: 2,
          phase_order: 2,
          phase_name: 'Lập trình Bất đồng bộ',
          title: 'Asyncio & Coroutines',
          status: 'APPROVED',
        },
      ];

      service.milestones.set(phasedMilestones);
      service.selectedRoadmapDetail.set({
        ...mockDetail,
        status: 'ACTIVE',
        milestones: phasedMilestones,
        official_schedule: {
          id: 'off-phase-1',
          roadmap_id: mockDetail.id,
          total_sessions: 2,
          total_planned_minutes: 120,
          buffer_minutes_per_week: 60,
          recovery_window_days: 7,
          daily_workload_cap_minutes: 180,
          stability_weight: 0.8,
          activated_at: '2026-10-30T10:00:00Z',
          created_at: '2026-10-30T10:00:00Z',
          updated_at: '2026-10-30T10:00:00Z',
        },
        scheduled_tasks: [
          {
            task_id: 'task-p1',
            roadmap_id: mockDetail.id,
            milestone_id: 'ms-p1',
            title: 'Thực hành Type Hints',
            description: 'Áp dụng typing cho các hàm cốt lõi.',
            estimated_minutes: 60,
            scheduled_date: '2026-11-02',
            status: 'PENDING',
            learning_resources: [
              {
                title: 'Python Typing Docs',
                url: 'https://docs.python.org/3/library/typing.html',
                type: 'DOCS',
                description: null,
              },
            ],
          },
          {
            task_id: 'task-p2',
            roadmap_id: mockDetail.id,
            milestone_id: 'ms-p2',
            title: 'Xây dựng Event Loop',
            estimated_minutes: 60,
            scheduled_date: '2026-11-03',
            status: 'PENDING',
            learning_resources: [],
          },
        ],
      });
      service.setActiveStep(4);
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const phase1 = compiled.querySelector('[data-testid="official-phase-group-1"]') as HTMLElement;
      const phase2 = compiled.querySelector('[data-testid="official-phase-group-2"]') as HTMLElement;
      expect(phase1).toBeTruthy();
      expect(phase2).toBeTruthy();
      expect(phase1.textContent).toContain('Nền tảng Python');
      expect(phase2.textContent).toContain('Lập trình Bất đồng bộ');

      // Task renders ff-task-resource-list
      const taskResources = compiled.querySelector('[data-testid="official-task-resources-task-p1"]');
      expect(taskResources?.querySelector('ff-task-resource-list')).toBeTruthy();
      expect(taskResources?.textContent).toContain('Python Typing Docs');

      // Zero resources rendered directly on Milestones (every ff-task-resource-list inside official schedule is inside a task item)
      const officialCard = compiled.querySelector('[data-testid="official-schedule-card"]') as HTMLElement;
      const allResourceLists = Array.from(officialCard.querySelectorAll('ff-task-resource-list'));
      expect(allResourceLists.length).toBe(1);
      expect(allResourceLists.every((el) => Boolean(el.closest('[data-testid^="official-task-item-"]')))).toBe(true);

      // Collapsing Phase 1 hides its milestones
      const toggleBtn = compiled.querySelector('[data-testid="toggle-official-phase-1"]') as HTMLButtonElement;
      expect(toggleBtn.getAttribute('aria-expanded')).toBe('true');
      toggleBtn.click();
      fixture.detectChanges();
      expect(toggleBtn.getAttribute('aria-expanded')).toBe('false');
      expect(compiled.querySelector('[data-testid="official-milestone-group-1"]')).toBeNull();
    });
  });
});

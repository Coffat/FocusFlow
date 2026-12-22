import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { provideAnimationsAsync } from '@angular/platform-browser/animations/async';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { ScheduleProposalDialogComponent } from './schedule-proposal-dialog.component';
import { RoadmapService } from '../../../services/roadmap.service';
import type { MilestoneResponse } from '../../../models/roadmap.model';
import {
  CalendarConnectionResponseDTO,
  CalendarIntegrationService,
} from '../../../../../core/services/calendar-integration.service';
import { AvailabilityService } from '../../../../../core/services/availability.service';
import { components } from '../../../../../core/api/schema';

type AvailabilityResponseDTO = components['schemas']['AvailabilityResponseDTO'];

describe('ScheduleProposalDialogComponent', () => {
  let component: ScheduleProposalDialogComponent;
  let fixture: ComponentFixture<ScheduleProposalDialogComponent>;
  let roadmapService: RoadmapService;
  let mockCalendarService: {
    isConnected: ReturnType<typeof signal<boolean>>;
    connection: ReturnType<typeof signal<CalendarConnectionResponseDTO | null>>;
    loadStatus: ReturnType<typeof vi.fn>;
  };
  let mockAvailabilityService: {
    profile: ReturnType<typeof signal<AvailabilityResponseDTO | null>>;
  };

  beforeEach(async () => {
    mockCalendarService = {
      isConnected: signal(false),
      connection: signal<CalendarConnectionResponseDTO | null>({
        connected: false,
        provider: 'GOOGLE',
        sync_status: 'NOT_CONNECTED',
      }),
      loadStatus: vi.fn(() =>
        of({
          connected: false,
          provider: 'GOOGLE',
          sync_status: 'NOT_CONNECTED',
        })
      ),
    };
    mockAvailabilityService = {
      profile: signal<AvailabilityResponseDTO | null>(null),
    };

    await TestBed.configureTestingModule({
      imports: [ScheduleProposalDialogComponent],
      providers: [
        RoadmapService,
        { provide: CalendarIntegrationService, useValue: mockCalendarService },
        { provide: AvailabilityService, useValue: mockAvailabilityService },
        provideAnimationsAsync(),
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(ScheduleProposalDialogComponent);
    component = fixture.componentInstance;
    roadmapService = TestBed.inject(RoadmapService);
    fixture.detectChanges();
  });

  it('hiển thị chế độ Cây lộ trình (TREE) mặc định, cho phép thêm phiên học mới và xem ở chế độ Danh sách', () => {
    const compiled = fixture.nativeElement as HTMLElement;
    expect(component.viewMode()).toBe('TREE');
    expect(compiled.querySelector('[data-testid="zero-hard-violations-badge"]')).toBeNull();
    expect(compiled.querySelector('[data-testid="schedule-diff-summary"]')).toBeNull();

    const addBtn = compiled.querySelector('[data-testid="add-task-btn"]') as HTMLButtonElement;
    addBtn.click();
    fixture.detectChanges();

    expect(roadmapService.editableTasks().length).toBe(1);
    expect(compiled.querySelector('[data-testid="schedule-tree-view"]')).toBeTruthy();
    expect(compiled.querySelector('ff-roadmap-tree-canvas')).toBeTruthy();

    const timelineBtn = compiled.querySelector(
      '[data-testid="view-mode-timeline-btn"]'
    ) as HTMLButtonElement;
    timelineBtn.click();
    fixture.detectChanges();

    expect(component.viewMode()).toBe('TIMELINE');
    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeTruthy();
  });

  it('hiển thị mặc định Cây lộ trình với đường nối SVG và cho phép mở dialog chỉnh sửa/xóa phiên học ở chế độ bản nháp', () => {
    const sampleMilestones: MilestoneResponse[] = [
      {
        id: 'ms-1',
        roadmap_id: 'rm-1',
        sequence_order: 1,
        phase_name: 'Nền tảng',
        title: 'Kiến trúc Hexagonal',
        description: 'Nắm vững Domain và Ports.',
        estimated_effort_minutes: 120,
        status: 'APPROVED',
        prerequisite_milestone_ids: [],
        learning_outcomes: ['Tách biệt Domain khỏi Infrastructure'],
        completion_criteria: 'Hoàn thành mô hình Aggregate',
        created_at: '2026-11-01T00:00:00Z',
        updated_at: '2026-11-01T00:00:00Z',
      },
      {
        id: 'ms-2',
        roadmap_id: 'rm-1',
        sequence_order: 2,
        phase_name: 'Thực chiến',
        title: 'Triển khai FastAPI Router',
        description: 'Xây dựng REST và SSE.',
        estimated_effort_minutes: 90,
        status: 'APPROVED',
        prerequisite_milestone_ids: ['ms-1'],
        learning_outcomes: ['Đảm bảo OpenAPI 3.1'],
        completion_criteria: 'Test tích hợp xanh',
        created_at: '2026-11-01T00:00:00Z',
        updated_at: '2026-11-01T00:00:00Z',
      },
    ];
    roadmapService.milestones.set(sampleMilestones);
    roadmapService.editableTasks.set([
      {
        task_id: 't-1',
        milestone_id: 'ms-1',
        milestone_sequence_order: 1,
        title: 'Thiết kế Aggregate Root',
        estimated_minutes: 60,
        scheduled_date: '2026-11-16',
        scheduled_start: '19:00',
        scheduled_end: '20:00',
        task_type: 'PRACTICE',
      },
      {
        task_id: 't-2',
        milestone_id: 'ms-2',
        milestone_sequence_order: 2,
        title: 'Viết endpoint SSE',
        estimated_minutes: 45,
        scheduled_date: '2026-11-18',
        scheduled_start: '20:00',
        scheduled_end: '20:45',
        task_type: 'THEORY',
      },
    ]);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(component.viewMode()).toBe('TREE');
    expect(compiled.querySelector('[data-testid="schedule-tree-view"]')).toBeTruthy();
    expect(compiled.querySelector('ff-roadmap-tree-canvas')).toBeTruthy();
    const svg = compiled.querySelector('[data-testid="roadmap-tree-svg"]');
    expect(svg).toBeTruthy();
    expect(svg?.querySelectorAll('path.tree-edge').length).toBeGreaterThan(0);

    // Click milestone node opens detail dialog for milestone
    const msBtn = compiled.querySelector<HTMLButtonElement>('[data-testid="milestone-node-ms-1"]')!;
    expect(msBtn).toBeTruthy();
    msBtn.click();
    fixture.detectChanges();

    expect(component.detailDialogVisible()).toBe(true);
    expect(component.selectedTreeNodeId()).toBe('ms-1');
    expect(compiled.querySelector('[data-testid="dialog-milestone-view"]')).toBeTruthy();

    // Click task node opens detail dialog in draft edit mode
    const taskBtn = compiled.querySelector<HTMLButtonElement>('[data-testid="task-node-t-1"]')!;
    expect(taskBtn).toBeTruthy();
    taskBtn.click();
    fixture.detectChanges();

    expect(component.selectedTreeNodeId()).toBe('t-1');
    expect(compiled.querySelector('[data-testid="dialog-task-view"]')).toBeTruthy();

    const titleInput = compiled.querySelector<HTMLInputElement>(
      '[data-testid="draft-task-title-input"]'
    )!;
    titleInput.value = 'Thiết kế Aggregate Root (Đã sửa)';
    titleInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(roadmapService.editableTasks()[0].title).toBe('Thiết kế Aggregate Root (Đã sửa)');

    const minutesInput = compiled.querySelector<HTMLInputElement>(
      '[data-testid="draft-task-minutes-input"]'
    )!;
    minutesInput.value = '90';
    minutesInput.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(roadmapService.editableTasks()[0].estimated_minutes).toBe(90);

    const dateInput = compiled.querySelector<HTMLInputElement>(
      '[data-testid="draft-task-date-input"]'
    )!;
    dateInput.value = '2026-11-20';
    dateInput.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(roadmapService.editableTasks()[0].scheduled_date).toBe('2026-11-20');

    const typeSelect = compiled.querySelector<HTMLSelectElement>(
      '[data-testid="draft-task-type-select"]'
    )!;
    typeSelect.value = 'REVIEW';
    typeSelect.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(roadmapService.editableTasks()[0].task_type).toBe('REVIEW');

    // Remove task from draft dialog updates RoadmapService and returns target to parent milestone
    const removeBtn = compiled.querySelector<HTMLButtonElement>(
      '[data-testid="draft-task-remove-btn"]'
    )!;
    removeBtn.click();
    fixture.detectChanges();

    expect(roadmapService.editableTasks().length).toBe(1);
    expect(roadmapService.editableTasks()[0].task_id).toBe('t-2');
    expect(component.activeDetailTarget()).toEqual({ kind: 'milestone', id: 'ms-1' });
  });

  it('khi xóa phiên học cuối cùng của cột mốc tổng hợp (milestones rỗng), activeDetailTarget giữ nguyên null và đóng dialog', () => {
    roadmapService.milestones.set([]);
    roadmapService.editableMilestones.set([]);
    roadmapService.editableTasks.set([
      {
        task_id: 'synth-t-1',
        milestone_id: null,
        milestone_sequence_order: 1,
        title: 'Phiên học duy nhất của chặng tổng hợp',
        estimated_minutes: 45,
        scheduled_date: '2026-11-16',
        task_type: 'PRACTICE',
      },
    ]);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const treeViewport = compiled.querySelector('[data-testid="roadmap-tree-canvas"]');
    expect(treeViewport?.classList.contains('tree-viewport--fill')).toBe(true);

    // Open synthetic task in detail dialog
    const taskBtn = compiled.querySelector<HTMLButtonElement>('[data-testid="task-node-synth-t-1"]')!;
    expect(taskBtn).toBeTruthy();
    taskBtn.click();
    fixture.detectChanges();

    expect(component.detailDialogVisible()).toBe(true);
    expect(component.activeDetailTarget()).toEqual({
      kind: 'task',
      milestoneId: 'draft-ms-1',
      taskId: 'synth-t-1',
    });

    // Delete the last task in the synthetic milestone
    const removeBtn = compiled.querySelector<HTMLButtonElement>(
      '[data-testid="draft-task-remove-btn"]'
    )!;
    expect(removeBtn).toBeTruthy();
    removeBtn.click();
    fixture.detectChanges();

    expect(roadmapService.editableTasks().length).toBe(0);
    expect(component.activeDetailTarget()).toBeNull();
    expect(component.detailDialogVisible()).toBe(false);
  });

  it('hiển thị trạng thái đang tạo lịch nền và trạng thái khôi phục khi gặp lỗi', () => {
    roadmapService.sseProgress.set({
      stage: 'STREAMING',
      progress: 45,
      message: 'Đang kiểm định tính khả thi và xếp khung giờ rảnh...',
      retryCount: 0,
      isStreaming: true,
    });
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const liveBox = compiled.querySelector('[data-testid="step4-live-progress-box"]');
    expect(liveBox).toBeTruthy();
    expect(liveBox?.textContent).toContain('45%');
    expect(liveBox?.textContent).toContain('1. Phân rã bài học');
    expect(liveBox?.textContent).toContain('4. Hoàn thiện đề xuất');

    roadmapService.sseProgress.set({
      stage: 'FAILED',
      progress: 0,
      message: 'Quá thời gian xử lý.',
      retryCount: 0,
      isStreaming: false,
    });
    fixture.detectChanges();

    expect(compiled.querySelector('[data-testid="step4-error-recovery-box"]')).toBeTruthy();
    const retrySpy = vi.fn();
    const manualSpy = vi.fn();
    component.generateProposal.subscribe(retrySpy);
    component.manualScheduleFallback.subscribe(manualSpy);

    (compiled.querySelector('[data-testid="step4-retry-btn"]') as HTMLButtonElement).click();
    expect(retrySpy).toHaveBeenCalledOnce();

    (compiled.querySelector('[data-testid="step4-manual-fallback-btn"]') as HTMLButtonElement).click();
    expect(manualSpy).toHaveBeenCalledOnce();
  });

  it('yêu cầu tích chọn xác nhận Soft Overflow trước khi cho phép bấm Apply Schedule', () => {
    roadmapService.currentProposal.set({
      id: 'prop-1',
      roadmap_id: 'rm-1',
      user_id: 'usr-1',
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: true,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL' as const,
      scheduled_tasks_count: 0,
      unscheduled_tasks_count: 0,
      tasks: [],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [
        {
          task_index: 0,
          task_title: 'Phiên học tối',
          scheduled_date: '2026-11-15',
          overflow_minutes: 15,
          message: 'Tràn 15 phút cuối ngày',
        },
      ],
      advisory_warnings: [],
      diff_summary: {
        preserved_completed_tasks_count: 2,
        replaceable_pending_tasks_count: 1,
        inserted_tasks_count: 3,
      },
      proposal_data: {},
      applied_at: null,
      created_at: '2026-11-12T00:00:00Z',
      updated_at: '2026-11-12T00:00:00Z',
    });
    roadmapService.setConfirmSoftOverflow(false);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="soft-overflow-warning-box"]')).toBeTruthy();

    const applyBtn = compiled.querySelector('[data-testid="apply-proposal-btn"]') as HTMLButtonElement;
    expect(applyBtn.disabled).toBe(true);

    component.onToggleSoftOverflow(true);
    fixture.detectChanges();
    expect(applyBtn.disabled).toBe(false);

    const applySpy = vi.fn();
    component.applyProposal.subscribe(applySpy);
    applyBtn.click();
    expect(applySpy).toHaveBeenCalledWith(true);
  });

  it('hỗ trợ chuyển đổi giữa chế độ Danh sách (TIMELINE) và Lịch Tuần (CALENDAR), hiển thị tài liệu đính kèm và nguồn lịch', () => {
    roadmapService.currentProposal.set({
      id: 'prop-cal-1',
      roadmap_id: 'rm-1',
      user_id: 'usr-1',
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL' as const,
      scheduled_tasks_count: 0,
      unscheduled_tasks_count: 0,
      availability_source_metadata: {
        source_type: 'GOOGLE_CALENDAR',
        calendar_connected: true,
        busy_intervals_count: 4,
      },
      tasks: [],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [],
      advisory_warnings: [],
      diff_summary: {},
      proposal_data: {},
      applied_at: null,
      created_at: '2026-11-12T00:00:00Z',
      updated_at: '2026-11-12T00:00:00Z',
    });
    roadmapService.editableTasks.set([
      {
        task_id: 't-1',
        milestone_id: 'ms-1',
        milestone_sequence_order: 1,
        title: 'Thiết kế Aggregate Root',
        estimated_minutes: 60,
        scheduled_date: '2026-11-16',
        scheduled_start: '19:00',
        scheduled_end: '20:00',
        task_type: 'PRACTICE',
        resources: [
          {
            title: 'DDD Reference Guide',
            url: 'https://domainlanguage.com/ddd/',
            type: 'DOCS',
          },
        ],
      },
    ]);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(component.viewMode()).toBe('TREE');
    expect(compiled.querySelector('[data-testid="schedule-tree-view"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="availability-source-badge"]')?.textContent).toContain(
      'Google Calendar (đã trừ 4 khoảng bận)'
    );

    const timelineBtn = compiled.querySelector(
      '[data-testid="view-mode-timeline-btn"]'
    ) as HTMLButtonElement;
    timelineBtn.click();
    fixture.detectChanges();

    expect(component.viewMode()).toBe('TIMELINE');
    expect(compiled.querySelector('[data-testid="schedule-timeline-list-view"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="task-resources-list-0"]')?.textContent).toContain(
      'DDD Reference Guide'
    );

    const calBtn = compiled.querySelector('[data-testid="view-mode-calendar-btn"]') as HTMLButtonElement;
    calBtn.click();
    fixture.detectChanges();

    expect(component.viewMode()).toBe('CALENDAR');
    expect(compiled.querySelector('[data-testid="schedule-calendar-weekly-view"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="weekly-schedule-group-1"]')?.textContent).toContain(
      'Thiết kế Aggregate Root'
    );
    const weeklyResources = compiled.querySelector('[data-testid="weekly-task-resources-0"]');
    expect(weeklyResources?.querySelector('ff-task-resource-list')).toBeTruthy();
    expect(weeklyResources?.textContent).toContain('DDD Reference Guide');

    const treeBtn = compiled.querySelector('[data-testid="view-mode-tree-btn"]') as HTMLButtonElement;
    treeBtn.click();
    fixture.detectChanges();

    expect(component.viewMode()).toBe('TREE');
    expect(treeBtn.getAttribute('aria-selected')).toBe('true');
    expect(compiled.querySelector('[data-testid="schedule-tree-view"]')).toBeTruthy();
  });

  it('hiển thị hộp cảnh báo unscheduled_tasks (AC-07) và yêu cầu xác nhận khi judge_status là REVIEW_PENDING hoặc NEEDS_REVIEW', () => {
    roadmapService.currentProposal.set({
      id: 'prop-partial-1',
      roadmap_id: 'rm-1',
      user_id: 'usr-1',
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'REVIEW_PENDING',
      is_partial_schedule: true,
      feasibility_verdict: 'PARTIAL_OVER_CAPACITY',
      schedule_completeness_status: 'PARTIAL',
      scheduled_tasks_count: 1,
      unscheduled_tasks_count: 1,
      unscheduled_tasks: [
        {
          task_id: 't-unsched-1',
          title: 'Bài tập nâng cao bị tràn deadline',
          task_type: 'PRACTICE',
          estimated_minutes: 90,
          unscheduled_reason: 'OVER_CAPACITY',
        },
      ],
      feasibility: {
        status: 'PARTIAL',
        required_minutes: 150,
        available_minutes: 60,
        scheduled_minutes: 60,
        schedulable_ratio: 0.4,
        unscheduled_minutes: 90,
        reason_codes: ['DEADLINE_CAPACITY_EXCEEDED'],
        recommended_actions: ['KEEP_BACKLOG'],
      },
      tasks: [],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [],
      advisory_warnings: ['Mật độ kiến thức tuần cuối khá cao.'],
      diff_summary: {},
      proposal_data: {},
      applied_at: null,
      created_at: '2026-11-12T00:00:00Z',
      updated_at: '2026-11-12T00:00:00Z',
    });
    roadmapService.editableTasks.set([
      {
        task_id: 't-sched-1',
        title: 'Bài học đã xếp lịch',
        task_type: 'PRACTICE',
        estimated_minutes: 60,
        scheduled_date: '2026-11-16',
        scheduled_start: '19:00',
        scheduled_end: '20:00',
      },
    ]);
    roadmapService.setConfirmWarnings(false);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const unschedBox = compiled.querySelector('[data-testid="unscheduled-tasks-warning-box"]');
    expect(unschedBox).toBeTruthy();
    expect(unschedBox?.textContent).toContain('Bài tập nâng cao bị tràn deadline');
    expect(unschedBox?.textContent).toContain('Hàng chờ');

    const pendingBadge = compiled.querySelector('[data-testid="judge-status-review-pending-badge"]');
    expect(pendingBadge).toBeTruthy();
    expect(pendingBadge?.textContent).toContain('Chưa hoàn tất kiểm tra sư phạm tự động');
    expect(compiled.querySelector('[data-testid="judge-status-passed-badge"]')).toBeNull();

    const applyBtn = compiled.querySelector('[data-testid="apply-proposal-btn"]') as HTMLButtonElement;
    expect(applyBtn.disabled).toBe(true);

    component.onToggleConfirmWarnings(true);
    component.onToggleConfirmPartialSchedule(true);
    fixture.detectChanges();
    expect(applyBtn.disabled).toBe(false);
  });

  it('chặn Apply khi INFEASIBLE và cho phép yêu cầu AI tạo lại Roadmap theo quỹ giờ', () => {
    roadmapService.currentProposal.set({
      id: 'prop-infeasible-1',
      roadmap_id: 'rm-1',
      user_id: 'usr-1',
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL' as const,
      scheduled_tasks_count: 0,
      unscheduled_tasks_count: 1,
      feasibility: {
        status: 'INFEASIBLE',
        required_minutes: 600,
        available_minutes: 120,
        scheduled_minutes: 120,
        schedulable_ratio: 0.2,
        unscheduled_minutes: 480,
        reason_codes: ['SCHEDULABLE_RATIO_BELOW_25_PERCENT'],
        recommended_actions: ['REGENERATE_ROADMAP_FIT_CAPACITY'],
      },
      tasks: [],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [],
      advisory_warnings: [],
      diff_summary: {},
      proposal_data: {},
      applied_at: null,
      created_at: '2026-11-12T00:00:00Z',
      updated_at: '2026-11-12T00:00:00Z',
    });
    const regenerateSpy = vi.fn();
    component.regenerateRoadmapFitCapacity.subscribe(regenerateSpy);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="infeasible-plan-alert"]')).toBeTruthy();
    expect((compiled.querySelector('[data-testid="apply-proposal-btn"]') as HTMLButtonElement).disabled).toBe(true);

    (compiled.querySelector('[data-testid="fit-capacity-regenerate-btn"]') as HTMLButtonElement).click();
    expect(regenerateSpy).toHaveBeenCalledOnce();
  });

  it('hiển thị đúng nhãn nguồn giờ rảnh cho Google Calendar (0 khoảng bận), gián đoạn, và giờ rảnh cá nhân', () => {
    const baseProposal = {
      id: 'prop-src-1',
      roadmap_id: 'rm-1',
      user_id: 'usr-1',
      status: 'DRAFT' as const,
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED' as const,
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL' as const,
      scheduled_tasks_count: 0,
      unscheduled_tasks_count: 0,
      tasks: [],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [],
      advisory_warnings: [],
      diff_summary: {},
      proposal_data: {},
      applied_at: null,
      created_at: '2026-11-12T00:00:00Z',
      updated_at: '2026-11-12T00:00:00Z',
    };

    roadmapService.currentProposal.set({
      ...baseProposal,
      availability_source_metadata: {
        source_type: 'GOOGLE_CALENDAR',
        calendar_connected: true,
        busy_intervals_count: 0,
      },
    });
    fixture.detectChanges();
    expect(component.availabilitySourceLabel()).toBe('Google Calendar (đã đồng bộ)');

    roadmapService.currentProposal.set({
      ...baseProposal,
      availability_source_metadata: {
        source_type: 'MANUAL',
        calendar_connected: false,
        google_sync_status: 'FAILED_OR_EXPIRED',
      },
    });
    fixture.detectChanges();
    expect(component.availabilitySourceLabel()).toBe(
      'Google Calendar gián đoạn (đang dùng giờ rảnh dự phòng)'
    );

    roadmapService.currentProposal.set({
      ...baseProposal,
      availability_source_metadata: {
        source_type: 'MANUAL',
        calendar_connected: false,
      },
    });
    fixture.detectChanges();
    expect(component.availabilitySourceLabel()).toBe('Giờ rảnh cá nhân');
  });

  describe('nhiệm vụ bị tách thành nhiều phiên', () => {
    const block = (sequence: number, date: string, start: string, end: string) => ({
      task_id: 't-split',
      sequence_in_task: sequence,
      block_date: date,
      scheduled_start: `${date}T${start}:00+07:00`,
      scheduled_end: `${date}T${end}:00+07:00`,
      scheduled_duration_minutes: 50,
    });

    beforeEach(() => {
      roadmapService.currentProposal.set({
        id: 'prop-split',
        roadmap_id: 'rm-1',
        user_id: 'usr-1',
        status: 'DRAFT',
        is_valid: true,
        has_soft_overflow: false,
        judge_status: 'PASSED',
        is_partial_schedule: false,
        feasibility_verdict: 'VERIFIED_FEASIBLE',
        schedule_completeness_status: 'FULL' as const,
        scheduled_tasks_count: 1,
        unscheduled_tasks_count: 0,
        tasks: [],
        schedule_blocks: [
          block(2, '2026-12-25', '19:45', '20:35'),
          block(1, '2026-12-24', '20:40', '21:30'),
        ],
        dependencies: [],
        violations: [],
        soft_overflow_warnings: [],
        advisory_warnings: [],
        diff_summary: {},
        proposal_data: {},
        applied_at: null,
        created_at: '2026-12-22T00:00:00Z',
        updated_at: '2026-12-22T00:00:00Z',
      });
      roadmapService.editableTasks.set([
        {
          task_id: 't-split',
          title: 'Quản lý tag',
          estimated_minutes: 100,
          scheduled_date: '2026-12-24',
          scheduled_start: '20:40',
          scheduled_end: '20:35',
          task_type: 'PRACTICE',
        },
      ]);
    });

    const text = (id: string) => {
      fixture.detectChanges();
      return (fixture.nativeElement as HTMLElement).querySelector(`[data-testid="${id}"]`)?.textContent?.trim();
    };

    it('Danh sách hiển thị đủ ngày giờ của từng phiên', () => {
      component.viewMode.set('TIMELINE');
      expect(text('task-timeslot-badge-0')).toBe(
        'T5 24/12, 20:40 – 21:30 · T6 25/12, 19:45 – 20:35'
      );
    });

    it('Lịch Tuần đặt từng phiên vào đúng ngày với thời lượng riêng', () => {
      const days = component.weeklyBreakdown()[0].days;
      expect(days.map(d => [d.date, d.totalMinutes, d.sessions[0].timeSlotLabel])).toEqual([
        ['2026-12-24', 50, '20:40 – 21:30'],
        ['2026-12-25', 50, '19:45 – 20:35'],
      ]);
      component.viewMode.set('CALENDAR');
      const week = text('weekly-schedule-group-1');
      expect(week).toContain('Phần 2/2 · ');
      expect(week).not.toContain('20:40 – 20:35');
    });

    it('Cây lộ trình nhận đủ các phiên của nhiệm vụ', () => {
      expect(component.treeMilestones()[0].tasks[0].splitSessionsLabel).toBe(
        'T5 24/12, 20:40 – 21:30 · T6 25/12, 19:45 – 20:35'
      );
    });

    it('sau khi sửa tay thì theo nhiệm vụ, không dùng các phiên cũ và không hiện giờ kết thúc sai', () => {
      component.onTaskDateChange(0, '2026-12-28');
      component.viewMode.set('TIMELINE');
      expect(text('task-timeslot-badge-0')).toBe('2026-12-28 • từ 20:40');
    });
  });

  it('ưu tiên kiểm tra CalendarIntegrationService.isConnected() khi currentProposal là null hoặc thiếu availability_source_metadata', () => {
    roadmapService.currentProposal.set(null);
    mockCalendarService.isConnected.set(true);
    fixture.detectChanges();

    expect(component.isGoogleCalendarSource()).toBe(true);
    expect(component.availabilitySourceLabel()).toBe('Google Calendar (đã đồng bộ)');

    roadmapService.currentProposal.set({
      id: 'prop-no-meta-1',
      roadmap_id: 'rm-1',
      user_id: 'usr-1',
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL' as const,
      scheduled_tasks_count: 0,
      unscheduled_tasks_count: 0,
      tasks: [],
      dependencies: [],
      violations: [],
      soft_overflow_warnings: [],
      advisory_warnings: [],
      diff_summary: {},
      proposal_data: {},
      applied_at: null,
      created_at: '2026-11-12T00:00:00Z',
      updated_at: '2026-11-12T00:00:00Z',
    });
    fixture.detectChanges();

    expect(component.isGoogleCalendarSource()).toBe(true);
    expect(component.availabilitySourceLabel()).toBe('Google Calendar (đã đồng bộ)');
  });
});

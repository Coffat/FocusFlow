import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Subject } from 'rxjs';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { MilestoneApprovalDialogComponent } from './milestone-approval-dialog.component';
import { RoadmapService } from '../../../services/roadmap.service';
import { AiSseService, AiStreamChunkEvent } from '../../../../../core/services/ai-sse.service';
import { API_ENDPOINTS } from '../../../../../core/constants/api-endpoints';
import { SseJobTicketResponse } from '../../../models/roadmap.model';

describe('MilestoneApprovalDialogComponent', () => {
  let component: MilestoneApprovalDialogComponent;
  let fixture: ComponentFixture<MilestoneApprovalDialogComponent>;
  let roadmapService: RoadmapService;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [MilestoneApprovalDialogComponent],
      providers: [RoadmapService, provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    fixture = TestBed.createComponent(MilestoneApprovalDialogComponent);
    component = fixture.componentInstance;
    roadmapService = TestBed.inject(RoadmapService);
    fixture.detectChanges();
  });

  it('cho phép thêm cột mốc mới, chỉnh sửa và xóa cột mốc', () => {
    expect(roadmapService.editableMilestones().length).toBe(0);

    const compiled = fixture.nativeElement as HTMLElement;
    const addBtn = compiled.querySelector('[data-testid="add-milestone-btn"]') as HTMLButtonElement;
    addBtn.click();
    fixture.detectChanges();

    expect(roadmapService.editableMilestones().length).toBe(1);
    expect(compiled.querySelector('[data-testid="editable-milestone-card-0"]')).toBeTruthy();

    component.onTitleChange(0, 'Chặng 1: Kiến trúc Hexagonal');
    fixture.detectChanges();
    expect(roadmapService.editableMilestones()[0].title).toBe('Chặng 1: Kiến trúc Hexagonal');

    component.onRemoveMilestone(0);
    fixture.detectChanges();
    expect(roadmapService.editableMilestones().length).toBe(0);
  });

  it('phát sự kiện generateMilestones và approveMilestones khi người dùng bấm nút', () => {
    const genSpy = vi.fn();
    const approveSpy = vi.fn();
    component.generateMilestones.subscribe(genSpy);
    component.approveMilestones.subscribe(approveSpy);

    const compiled = fixture.nativeElement as HTMLElement;
    const genBtn = compiled.querySelector('[data-testid="generate-milestones-btn"]') as HTMLButtonElement;
    genBtn.click();
    expect(genSpy).toHaveBeenCalled();

    const approveBtn = compiled.querySelector('[data-testid="approve-milestones-btn"]') as HTMLButtonElement;
    approveBtn.click();
    expect(approveSpy).toHaveBeenCalled();
  });

  it('hiển thị màn hình loading tối giản và thanh tiến trình khi AI đang stream 2-Stage SSE', () => {
    roadmapService.sseProgress.set({
      stage: 'STREAMING',
      progress: 35,
      message: 'Đang trích xuất cây khái niệm từ Knowledge Graph...',
      retryCount: 0,
      isStreaming: true,
    });
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const streamContainer = compiled.querySelector('[data-testid="milestones-stream-generating-state"]');
    expect(streamContainer).toBeTruthy();

    const stageBadge = compiled.querySelector('[data-testid="stream-stage-hero-badge"]');
    const statusMessage = compiled.querySelector('[data-testid="stream-status-message"]');
    expect(stageBadge?.textContent).toContain('Giai đoạn 1/2: Thiết kế cột mốc');
    expect(streamContainer?.textContent).toContain('Đang kiến trúc chuỗi cột mốc học tập...');
    expect(statusMessage?.textContent).toContain('Đang trích xuất cây khái niệm từ Knowledge Graph...');

    // Vô hiệu hóa nút Lưu & Phê duyệt khi đang stream, nhưng giữ nút Quay lại Bước 2 hoạt động
    const backBtn = compiled.querySelector('[data-testid="milestone-back-btn"]') as HTMLButtonElement;
    const saveBtn = compiled.querySelector('[data-testid="save-milestones-btn"]') as HTMLButtonElement;
    const approveBtn = compiled.querySelector('[data-testid="approve-milestones-btn"]') as HTMLButtonElement;
    expect(backBtn.disabled).toBe(false);
    expect(saveBtn.disabled).toBe(true);
    expect(approveBtn.disabled).toBe(true);

    // Đã loại bỏ hoàn toàn các skeleton card nhấp nháy giả tạo và hộp đen terminal
    const skeletonCards = streamContainer?.querySelectorAll('.animate-pulse');
    expect(skeletonCards?.length).toBe(0);

    // Chuyển sang Giai đoạn 2 và kiểm tra fallback khi message rỗng
    roadmapService.sseProgress.set({
      stage: 'VALIDATING_TIER_1_2_3',
      progress: 75,
      message: '',
      retryCount: 0,
      isStreaming: true,
    });
    fixture.detectChanges();

    expect(stageBadge?.textContent).toContain('Giai đoạn 2/2: Cân đối thời lượng');
    expect(statusMessage?.textContent).toContain(
      'Hệ thống đang cấu trúc hóa các chuyên đề và cân đối thời lượng học tập tối ưu.'
    );
  });

  it('cho phép mở rộng và nhập ngữ cảnh bổ sung cho AI', () => {
    expect(component.isContextExpanded()).toBe(false);

    const compiled = fixture.nativeElement as HTMLElement;
    const toggleBtn = compiled.querySelector('[data-testid="toggle-context-btn"]') as HTMLButtonElement;
    toggleBtn.click();
    fixture.detectChanges();

    expect(component.isContextExpanded()).toBe(true);

    const contextInput = compiled.querySelector(
      '[data-testid="milestone-additional-context-input"]'
    ) as HTMLTextAreaElement;
    expect(contextInput).toBeTruthy();

    component.additionalContext.set('Tập trung các bài tập thực hành FastAPI');
    fixture.detectChanges();

    const genSpy = vi.fn();
    component.generateMilestones.subscribe(genSpy);

    const genBtn = compiled.querySelector('[data-testid="generate-milestones-btn"]') as HTMLButtonElement;
    genBtn.click();

    expect(genSpy).toHaveBeenCalledWith('Tập trung các bài tập thực hành FastAPI');
  });

  it('đọc estimated_effort_minutes từ milestone thay vì fallback cứng 24h', () => {
    roadmapService.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        title: 'Chặng 1',
        description: 'Mô tả',
        estimated_effort_minutes: 180,
      },
      {
        id: 'ms-2',
        milestone_id: 'ms-2',
        sequence_order: 2,
        title: 'Chặng 2',
        description: 'Mô tả',
        estimated_effort_minutes: 300,
      },
    ]);
    fixture.detectChanges();

    expect(component.getMilestoneHours(0)).toBe(3);
    expect(component.getMilestoneHours(1)).toBe(5);
    expect(component.totalEstimatedHours()).toBe(8);

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="total-estimated-hours-badge"]')?.textContent).toContain('8h');
  });

  it('hiển thị FIT_CAPACITY scope panel và phát approveFitCapacity & regenerateFitCapacity trong dialog', () => {
    roadmapService.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        title: 'Chặng 1: Giữ lại',
        description: 'Core',
        estimated_effort_minutes: 180,
      },
      {
        id: 'ms-2',
        milestone_id: 'ms-2',
        sequence_order: 2,
        title: 'Chặng 2: Hoãn lại',
        description: 'Deferred',
        estimated_effort_minutes: 240,
      },
    ]);
    roadmapService.preliminaryFeasibility.set({
      status: 'FIT_CAPACITY_REQUIRES_APPROVAL',
      scope_proposal_version: 2,
      requires_learner_approval: true,
      scope_approval_status: 'PENDING_LEARNER_APPROVAL',
      hard_packable_capacity_minutes: 240,
      estimated_total_minutes: 420,
      normalized_planned_total_minutes: 180,
      kept_scope: [
        { sequence_order: 1, milestone_id: 'ms-1', title: 'Chặng 1: Giữ lại', estimated_effort_minutes: 180 },
      ],
      deferred_scope: [
        { sequence_order: 2, milestone_id: 'ms-2', title: 'Chặng 2: Hoãn lại', estimated_effort_minutes: 240 },
      ],
      feasibility_reasons: [],
    });
    fixture.detectChanges();

    const approveFitSpy = vi.fn();
    const regenFitSpy = vi.fn();
    component.approveFitCapacity.subscribe(approveFitSpy);
    component.regenerateFitCapacity.subscribe(regenFitSpy);

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="fit-capacity-scope-panel"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="scope-proposal-version-badge"]')?.textContent).toContain('v2');
    expect(compiled.querySelector('[data-testid="dialog-milestone-scope-badge-0"]')?.textContent).toContain('Giữ lại');
    expect(compiled.querySelector('[data-testid="dialog-milestone-scope-badge-1"]')?.textContent).toContain('Hoãn lại (PENDING)');

    const checkbox = compiled.querySelector('[data-testid="confirm-fit-capacity-checkbox"]') as HTMLInputElement;
    checkbox.click();
    fixture.detectChanges();

    (compiled.querySelector('[data-testid="confirm-fit-capacity-approve-btn"]') as HTMLButtonElement).click();
    expect(approveFitSpy).toHaveBeenCalledWith(2);

    (compiled.querySelector('[data-testid="regenerate-fit-capacity-btn"]') as HTMLButtonElement).click();
    expect(regenFitSpy).toHaveBeenCalledOnce();
  });

  it('hiển thị cảnh báo PRELIMINARY_UNSCHEDULABLE và khóa nút phê duyệt trong dialog', () => {
    roadmapService.preliminaryFeasibility.set({
      status: 'PRELIMINARY_UNSCHEDULABLE',
      scope_proposal_version: 0,
      requires_learner_approval: false,
      scope_approval_status: 'NOT_REQUIRED',
      hard_packable_capacity_minutes: 30,
      kept_scope: [],
      deferred_scope: [],
      feasibility_reasons: [
        { code: 'PRELIMINARY_UNSCHEDULABLE', message: 'Không đủ quỹ giờ cho cột mốc 1.' },
      ],
    });
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="preliminary-unschedulable-alert"]')).toBeTruthy();
    expect((compiled.querySelector('[data-testid="approve-milestones-btn"]') as HTMLButtonElement).disabled).toBe(true);
  });

  it('nhóm cột mốc theo cây 2 tầng Phase -> Milestone có thể thu gọn/mở rộng và fallback danh sách phẳng cho dữ liệu cũ', () => {
    roadmapService.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        phase_order: 1,
        phase_name: 'Nền tảng Python',
        title: 'Cú pháp & Kiểu dữ liệu',
        description: 'Biến, kiểu dữ liệu, cấu trúc điều khiển',
        estimated_effort_minutes: 180,
      },
      {
        id: 'ms-2',
        milestone_id: 'ms-2',
        sequence_order: 2,
        phase_order: 1,
        phase_name: 'Nền tảng Python',
        title: 'Hàm & Module',
        description: 'Tổ chức mã nguồn',
        estimated_effort_minutes: 120,
      },
      {
        id: 'ms-3',
        milestone_id: 'ms-3',
        sequence_order: 3,
        phase_order: 2,
        phase_name: 'Lập trình hướng đối tượng & Async',
        title: 'OOP & Typing',
        description: 'Class, dataclass, typing',
        estimated_effort_minutes: 240,
      },
    ]);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="milestones-phase-tree"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="milestone-phase-group-1"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="milestone-phase-group-2"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="milestone-phase-count-1"]')?.textContent).toContain('2 cột mốc');
    expect(compiled.querySelector('[data-testid="milestone-phase-hours-1"]')?.textContent).toContain('5h');
    expect(compiled.querySelector('[data-testid="milestone-phase-hours-2"]')?.textContent).toContain('4h');

    // Toggle collapse Phase 1 and check aria-expanded
    const toggle1 = compiled.querySelector('[data-testid="milestone-phase-toggle-1"]') as HTMLButtonElement;
    expect(toggle1.getAttribute('aria-expanded')).toBe('true');
    toggle1.click();
    fixture.detectChanges();
    expect(toggle1.getAttribute('aria-expanded')).toBe('false');
    expect(compiled.querySelector('[data-testid="editable-milestone-card-0"]')).toBeNull();
    expect(compiled.querySelector('[data-testid="editable-milestone-card-2"]')).toBeTruthy();

    // Legacy flat fallback when phase_name is null
    roadmapService.editableMilestones.set([
      {
        id: 'legacy-1',
        milestone_id: 'legacy-1',
        sequence_order: 1,
        phase_name: null,
        phase_order: null,
        title: 'Cột mốc cũ 1',
        description: 'Không có phase',
        estimated_effort_minutes: 180,
      },
    ]);
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="milestones-phase-tree"]')).toBeNull();
    expect(compiled.querySelector('[data-testid="milestones-flat-list"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="editable-milestone-card-0"]')).toBeTruthy();
  });

  it('ghi trực tiếp giờ chỉnh sửa vào editableMilestones, giữ đúng giờ sau khi đổi thứ tự/xóa, làm tròn tổng sạch và không hiển thị tài nguyên trên Cột mốc', () => {
    roadmapService.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        title: 'Cột mốc A',
        description: 'Mô tả A',
        estimated_effort_minutes: 198, // 3.3h
      },
      {
        id: 'ms-2',
        milestone_id: 'ms-2',
        sequence_order: 2,
        title: 'Cột mốc B',
        description: 'Mô tả B',
        estimated_effort_minutes: 198, // 3.3h
      },
      {
        id: 'ms-3',
        milestone_id: 'ms-3',
        sequence_order: 3,
        title: 'Cột mốc C',
        description: 'Mô tả C',
        estimated_effort_minutes: 198, // 3.3h
      },
    ]);
    fixture.detectChanges();

    // 3.3 + 3.3 + 3.3 = 9.9 (not 9.899999999999999)
    expect(component.totalEstimatedHours()).toBe(9.9);

    // Edit Cột mốc A to 7.5h (450m)
    component.onMilestoneHoursChange(0, 7.5);
    fixture.detectChanges();
    expect(roadmapService.editableMilestones()[0].estimated_effort_minutes).toBe(450);
    expect(component.getMilestoneHours(0)).toBe(7.5);

    // Reorder Cột mốc A DOWN -> now at index 1; its 7.5h must move WITH it
    component.onMoveMilestone(0, 'DOWN');
    fixture.detectChanges();
    expect(roadmapService.editableMilestones()[1].title).toBe('Cột mốc A');
    expect(component.getMilestoneHours(1)).toBe(7.5);
    expect(roadmapService.editableMilestones()[0].title).toBe('Cột mốc B');
    expect(component.getMilestoneHours(0)).toBe(3.3);

    // Delete index 0 (Cột mốc B) -> Cột mốc A shifts to index 0 and keeps 7.5h
    component.onRemoveMilestone(0);
    fixture.detectChanges();
    expect(roadmapService.editableMilestones()[0].title).toBe('Cột mốc A');
    expect(component.getMilestoneHours(0)).toBe(7.5);

    // Adding a new milestone defaults to 120 minutes (2h), never silent 24h
    component.onAddMilestone();
    fixture.detectChanges();
    const lastIdx = roadmapService.editableMilestones().length - 1;
    expect(roadmapService.editableMilestones()[lastIdx].estimated_effort_minutes).toBe(120);
    expect(component.getMilestoneHours(lastIdx)).toBe(2);

    // Verify ZERO learning resource UI elements on Milestone cards
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('ff-task-resource-list')).toBeNull();
    expect(compiled.querySelector('[data-testid*="resource"]')).toBeNull();
  });

  it('hiển thị preview từng cột mốc ngay khi đang stream SSE (progressive preview theo Phase)', () => {
    const httpTesting = TestBed.inject(HttpTestingController);
    const aiSse = TestBed.inject(AiSseService);
    const stream$ = new Subject<AiStreamChunkEvent<unknown>>();
    vi.spyOn(aiSse, 'observeJobStream').mockReturnValue(stream$.asObservable());

    roadmapService.generateMilestonesWithAi('rm-stream-1');
    httpTesting.expectOne(API_ENDPOINTS.ROADMAPS.MILESTONES_GENERATE_JOBS('rm-stream-1')).flush({
      job_id: 'job-stream-1',
      reservation_id: 'res-stream-1',
      roadmap_id: 'rm-stream-1',
      job_type: 'MILESTONE_GEN',
      status: 'RESERVED',
      stream_url: '/api/v1/roadmaps/jobs/job-stream-1/stream',
      jobId: 'job-stream-1',
      reservationId: 'res-stream-1',
      streamUrl: '/api/v1/roadmaps/jobs/job-stream-1/stream',
    } satisfies SseJobTicketResponse);

    stream$.next({
      eventType: 'chunk',
      stage: 'STREAMING',
      progress: 40,
      deltaText: 'Đang dựng cột mốc #1: Biến & Kiểu dữ liệu',
      payload: {
        kind: 'milestone_preview',
        streamed_count: 1,
        milestone: {
          sequence_order: 1,
          phase_order: 1,
          phase_name: 'Nền tảng Python',
          title: 'Biến & Kiểu dữ liệu',
          description: 'Hiểu các kiểu dữ liệu cơ bản trong Python',
          estimated_effort_minutes: 180,
        },
      },
    });
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="streaming-milestones-preview"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="streaming-phase-group-1"]')?.textContent).toContain('Nền tảng Python');
    expect(compiled.querySelector('[data-testid="streaming-milestone-card-1"]')?.textContent).toContain('Biến & Kiểu dữ liệu');
    expect(compiled.querySelector('[data-testid="streaming-milestones-count-badge"]')?.textContent).toContain('1 cột mốc');

    roadmapService.closeActiveStream();
    httpTesting.verify();
  });

  it('bấm nút + trên Giai đoạn 1 chèn cột mốc mới ngay cuối Giai đoạn 1 với sequence_order liên tục và Up/Down hoạt động mượt trong Giai đoạn 1 (M3)', () => {
    roadmapService.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        phase_order: 1,
        phase_name: 'Nền tảng Python',
        title: 'Cú pháp cơ bản',
        description: '',
        estimated_effort_minutes: 120,
      },
      {
        id: 'ms-2',
        milestone_id: 'ms-2',
        sequence_order: 2,
        phase_order: 1,
        phase_name: 'Nền tảng Python',
        title: 'Hàm & Module',
        description: '',
        estimated_effort_minutes: 120,
      },
      {
        id: 'ms-3',
        milestone_id: 'ms-3',
        sequence_order: 3,
        phase_order: 2,
        phase_name: 'FastAPI Cốt lõi',
        title: 'Router & Dependency Injection',
        description: '',
        estimated_effort_minutes: 180,
      },
      {
        id: 'ms-4',
        milestone_id: 'ms-4',
        sequence_order: 4,
        phase_order: 3,
        phase_name: 'Triển khai & Kiểm thử',
        title: 'Docker & Pytest',
        description: '',
        estimated_effort_minutes: 180,
      },
    ]);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const addPhase1Btn = compiled.querySelector(
      '[data-testid="phase-add-milestone-btn-1"]'
    ) as HTMLButtonElement | null;
    expect(addPhase1Btn).toBeTruthy();
    addPhase1Btn?.click();
    fixture.detectChanges();

    const afterAdd = roadmapService.editableMilestones();
    expect(afterAdd).toHaveLength(5);
    expect(afterAdd.map(m => m.sequence_order)).toEqual([1, 2, 3, 4, 5]);
    expect(afterAdd[2].phase_order).toBe(1);
    expect(afterAdd[2].phase_name).toBe('Nền tảng Python');
    expect(afterAdd[3].title).toBe('Router & Dependency Injection');
    expect(afterAdd[3].sequence_order).toBe(4);
    expect(afterAdd[4].title).toBe('Docker & Pytest');
    expect(afterAdd[4].sequence_order).toBe(5);
    expect(compiled.querySelector('[data-testid="milestone-phase-count-1"]')?.textContent).toContain(
      '3 cột mốc'
    );

    const insertedTitle = afterAdd[2].title;
    // Move the newly inserted milestone UP inside Phase 1 (index 2 -> index 1)
    const upBtn = compiled.querySelector('[data-testid="milestone-up-btn-2"]') as HTMLButtonElement | null;
    expect(upBtn).toBeTruthy();
    upBtn?.click();
    fixture.detectChanges();

    expect(roadmapService.editableMilestones()[1].title).toBe(insertedTitle);
    expect(roadmapService.editableMilestones()[2].title).toBe('Hàm & Module');
    expect(roadmapService.editableMilestones().map(m => m.sequence_order)).toEqual([1, 2, 3, 4, 5]);

    // Move it back DOWN inside Phase 1 (index 1 -> index 2)
    const downBtn = compiled.querySelector('[data-testid="milestone-down-btn-1"]') as HTMLButtonElement | null;
    expect(downBtn).toBeTruthy();
    downBtn?.click();
    fixture.detectChanges();

    expect(roadmapService.editableMilestones()[1].title).toBe('Hàm & Module');
    expect(roadmapService.editableMilestones()[2].title).toBe(insertedTitle);
    expect(roadmapService.editableMilestones().map(m => m.sequence_order)).toEqual([1, 2, 3, 4, 5]);
  });

  it('hiển thị gợi ý căn chỉnh cam kết (không chặn phê duyệt) khi tổng giờ < 50% cam kết Bước 1, tự ẩn khi chỉnh tăng giờ hoặc ở trạng thái FIT_CAPACITY/UNSCHEDULABLE, và phát prompt mở rộng chiều sâu khi bấm nút', () => {
    fixture.componentRef.setInput('targetCapacityHours', 288);
    roadmapService.preliminaryFeasibility.set({
      status: 'FULL_SCOPE_FEASIBLE',
      scope_proposal_version: 1,
      requires_learner_approval: false,
      scope_approval_status: 'NOT_REQUIRED',
      hard_packable_capacity_minutes: 61200,
      kept_scope: [],
      deferred_scope: [],
      feasibility_reasons: [],
      commitment_utilization_ratio: 0.27,
      commitment_alignment_status: 'SIGNIFICANTLY_UNDER_COMMITMENT',
    });
    roadmapService.editableMilestones.set([
      {
        id: 'ms-1',
        milestone_id: 'ms-1',
        sequence_order: 1,
        title: 'Chặng 1: Nền tảng',
        description: 'Kiến thức cốt lõi',
        estimated_effort_minutes: 2400, // 40h
      },
      {
        id: 'ms-2',
        milestone_id: 'ms-2',
        sequence_order: 2,
        title: 'Chặng 2: Thực hành',
        description: 'Dự án nhỏ',
        estimated_effort_minutes: 2250, // 37.5h -> total 77.5h (< 50% of 288h)
      },
    ]);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const advisory = compiled.querySelector('[data-testid="commitment-under-allocation-advisory"]');
    expect(advisory).toBeTruthy();
    expect(advisory?.getAttribute('role')).toBe('status');
    expect(advisory?.getAttribute('aria-live')).toBe('polite');
    expect(advisory?.textContent).toContain('77.5h');
    expect(advisory?.textContent).toContain('288h');
    expect(advisory?.textContent).toContain('~27%');

    // Non-blocking: nút Phê duyệt vẫn hoạt động bình thường
    const approveBtn = compiled.querySelector('[data-testid="approve-milestones-btn"]') as HTMLButtonElement;
    expect(approveBtn.disabled).toBe(false);

    // Clicking CTA emits Vietnamese expansion instruction referencing 288h
    const genSpy = vi.fn();
    component.generateMilestones.subscribe(genSpy);
    const expandBtn = compiled.querySelector(
      '[data-testid="expand-depth-to-commitment-btn"]'
    ) as HTMLButtonElement;
    expect(expandBtn).toBeTruthy();
    expandBtn.click();
    expect(genSpy).toHaveBeenCalledOnce();
    const emittedPrompt = genSpy.mock.calls[0][0] as string;
    expect(emittedPrompt).toContain('288h');
    expect(emittedPrompt).toContain('Mở rộng chiều sâu');

    // Reactively hides when user edits milestone hours up to >= 50% of 288h (144h)
    component.onMilestoneHoursChange(1, 120); // 40h + 120h = 160h >= 144h
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="commitment-under-allocation-advisory"]')).toBeNull();

    // Lower hours back below 50% -> reappears
    component.onMilestoneHoursChange(1, 37.5);
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="commitment-under-allocation-advisory"]')).toBeTruthy();

    // Hidden when status is FIT_CAPACITY_REQUIRES_APPROVAL
    roadmapService.preliminaryFeasibility.set({
      status: 'FIT_CAPACITY_REQUIRES_APPROVAL',
      scope_proposal_version: 2,
      requires_learner_approval: true,
      scope_approval_status: 'PENDING_LEARNER_APPROVAL',
      hard_packable_capacity_minutes: 6000,
      kept_scope: [],
      deferred_scope: [],
      feasibility_reasons: [],
    });
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="commitment-under-allocation-advisory"]')).toBeNull();

    // Hidden when status is PRELIMINARY_UNSCHEDULABLE
    roadmapService.preliminaryFeasibility.set({
      status: 'PRELIMINARY_UNSCHEDULABLE',
      scope_proposal_version: 0,
      requires_learner_approval: false,
      scope_approval_status: 'NOT_REQUIRED',
      hard_packable_capacity_minutes: 30,
      kept_scope: [],
      deferred_scope: [],
      feasibility_reasons: [],
    });
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="commitment-under-allocation-advisory"]')).toBeNull();
  });

  it('phân biệt màu sắc badge Quỹ giờ rảnh: trung tính khi dư dả (>= cam kết) và cảnh báo khi chặt hơn cam kết', () => {
    fixture.componentRef.setInput('targetCapacityHours', 288);
    fixture.componentRef.setInput('backendHardCapacityHours', 1020);
    fixture.detectChanges();

    const compiled = fixture.nativeElement as HTMLElement;
    const comfortableBadge = compiled.querySelector(
      '[data-testid="backend-hard-capacity-badge"]'
    ) as HTMLElement;
    expect(comfortableBadge).toBeTruthy();
    expect(comfortableBadge.getAttribute('data-capacity-tone')).toBe('comfortable');
    expect(comfortableBadge.className).not.toContain('--warning');
    expect(comfortableBadge.className).not.toContain('amber');
    expect(comfortableBadge.textContent).toContain('1020h');

    // When hard capacity is tighter than target commitment
    fixture.componentRef.setInput('backendHardCapacityHours', 180);
    fixture.detectChanges();

    const tighterBadge = compiled.querySelector(
      '[data-testid="backend-hard-capacity-badge"]'
    ) as HTMLElement;
    expect(tighterBadge).toBeTruthy();
    expect(tighterBadge.getAttribute('data-capacity-tone')).toBe('tighter');
    expect(tighterBadge.className).toContain('--warning');
    expect(tighterBadge.textContent).toContain('180h');
  });
});

import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideZonelessChangeDetection } from '@angular/core';
import { provideAnimationsAsync } from '@angular/platform-browser/animations/async';
import { provideRouter } from '@angular/router';
import type { MilestoneResponse } from '../../../models/roadmap.model';
import { RoadmapNodeDetailDialogComponent } from './roadmap-node-detail-dialog.component';
import {
  RoadmapTreeMilestoneNode,
  RoadmapTreeTaskNode,
} from '../shared/roadmap-tree.models';

function buildSampleMilestones(): RoadmapTreeMilestoneNode[] {
  const m1: MilestoneResponse = {
    id: 'm1',
    roadmap_id: 'rm-1',
    sequence_order: 1,
    phase_name: 'Nền tảng',
    title: 'Kiến trúc Python & Async',
    description: 'Nắm vững asyncio và typing strict.',
    estimated_effort_minutes: 180,
    status: 'COMPLETED',
    prerequisite_milestone_ids: [],
    learning_outcomes: ['Hiểu event loop', 'Viết coroutine chuẩn'],
    completion_criteria: 'Vượt qua bài kiểm tra cuối chặng',
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
  };

  const m2: MilestoneResponse = {
    id: 'm2',
    roadmap_id: 'rm-1',
    sequence_order: 2,
    phase_name: 'Thực chiến',
    title: 'Xây dựng API FastAPI',
    description: 'Thiết kế router, schema và kiểm thử.',
    estimated_effort_minutes: 240,
    status: 'IN_PROGRESS',
    prerequisite_milestone_ids: ['m1'],
    learning_outcomes: ['Tạo REST endpoint chuẩn OpenAPI'],
    completion_criteria: 'Chạy xanh bộ test pytest',
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
  };

  const t1: RoadmapTreeTaskNode = {
    id: 't1',
    milestoneId: 'm2',
    title: 'Thiết kế Pydantic v2 Schema',
    description: 'Tách DTO request và response.',
    estimatedMinutes: 60,
    status: 'IN_PROGRESS',
    statusLabel: 'Đang học',
    taskType: 'PRACTICE',
    taskTypeLabel: 'Thực hành',
    scheduledDate: '2026-11-08',
    scheduledStart: '19:30',
    scheduledEnd: '20:30',
    learningObjective: 'Nắm chặt validation với Pydantic v2',
    completionCriteria: '0 lỗi mypy strict',
    learningResources: [
      {
        title: 'FastAPI Docs',
        url: 'https://fastapi.tiangolo.com/',
        type: 'DOCS',
        description: 'Tài liệu chính thức',
      },
    ],
    prerequisiteIds: [],
    draftIndex: 0,
  };

  const t2: RoadmapTreeTaskNode = {
    id: 't2',
    milestoneId: 'm2',
    title: 'Hoàn tất bài kiểm tra đơn vị',
    description: 'Viết test case cơ bản.',
    estimatedMinutes: 45,
    status: 'COMPLETED',
    statusLabel: 'Đã hoàn thành',
    scheduledDate: '2026-11-09',
    learningResources: [],
    prerequisiteIds: [],
    draftIndex: 1,
  };

  return [
    {
      id: 'm1',
      milestone: m1,
      tasks: [],
      completedTaskCount: 0,
      totalTaskCount: 0,
      statusLabel: 'Đã hoàn thành',
      proveStatus: 'PASSED',
      proveScore: 90,
    },
    {
      id: 'm2',
      milestone: m2,
      tasks: [t1, t2],
      completedTaskCount: 1,
      totalTaskCount: 2,
      statusLabel: 'Đang học',
      proveStatus: 'NEEDS_REVIEW',
      proveScore: 65,
    },
  ];
}

describe('RoadmapNodeDetailDialogComponent', () => {
  let fixture: ComponentFixture<RoadmapNodeDetailDialogComponent>;
  let component: RoadmapNodeDetailDialogComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [RoadmapNodeDetailDialogComponent],
      providers: [
        provideZonelessChangeDetection(),
        provideAnimationsAsync(),
        provideRouter([]),
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(RoadmapNodeDetailDialogComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('milestones', buildSampleMilestones());
  });

  it('hiển thị chi tiết cột mốc, chuyển sang cột mốc tiên quyết, phát sự kiện Prove Mode và mở phiên học con', () => {
    fixture.componentRef.setInput('mode', 'official');
    fixture.componentRef.setInput('hasOfficialSchedule', true);
    component.activeTarget.set({ kind: 'milestone', id: 'm2' });
    component.visible.set(true);
    fixture.detectChanges();

    const root: HTMLElement = fixture.nativeElement;
    expect(root.querySelector('[data-testid="dialog-milestone-view"]')).toBeTruthy();
    expect(root.querySelector('[data-testid="dialog-node-title"]')?.textContent).toContain(
      'Xây dựng API FastAPI',
    );

    // Prove Mode button emits openProveMode
    const proveSpy = vi.fn();
    component.openProveMode.subscribe(proveSpy);
    const proveBtn = root.querySelector<HTMLButtonElement>('[data-testid="dialog-prove-mode-btn"]');
    expect(proveBtn).toBeTruthy();
    proveBtn!.click();
    expect(proveSpy).toHaveBeenCalledWith({
      milestoneId: 'm2',
      title: 'Xây dựng API FastAPI',
    });

    // Clicking prerequisite chip switches activeTarget to m1
    const prereqBtn = root.querySelector<HTMLButtonElement>('[data-testid="dialog-prereq-m1"]');
    expect(prereqBtn).toBeTruthy();
    prereqBtn!.click();
    fixture.detectChanges();
    expect(component.activeTarget()).toEqual({ kind: 'milestone', id: 'm1' });
    expect(root.querySelector('[data-testid="dialog-node-title"]')?.textContent).toContain(
      'Kiến trúc Python & Async',
    );

    // Switch back to m2 and click child task t1
    component.activeTarget.set({ kind: 'milestone', id: 'm2' });
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[data-testid="dialog-milestone-task-t1"]')!.click();
    fixture.detectChanges();

    expect(component.activeTarget()).toEqual({
      kind: 'task',
      milestoneId: 'm2',
      taskId: 't1',
    });
    expect(root.querySelector('[data-testid="dialog-task-view"]')).toBeTruthy();
  });

  it('hiển thị phiên học chính thức với tài liệu, nút quay lại và ẩn nút Vào phiên học khi readOnly hoặc COMPLETED', () => {
    fixture.componentRef.setInput('mode', 'official');
    fixture.componentRef.setInput('canStartWorkspace', true);
    fixture.componentRef.setInput('readOnly', false);
    component.activeTarget.set({ kind: 'task', milestoneId: 'm2', taskId: 't1' });
    component.visible.set(true);
    fixture.detectChanges();

    const root: HTMLElement = fixture.nativeElement;
    expect(root.querySelector('[data-testid="ff-task-resource-list"]')).toBeTruthy();
    expect(root.querySelector('[data-testid="dialog-start-workspace-btn"]')).toBeTruthy();

    // Hide CTA when readOnly = true
    fixture.componentRef.setInput('readOnly', true);
    fixture.detectChanges();
    expect(root.querySelector('[data-testid="dialog-start-workspace-btn"]')).toBeNull();

    // Hide CTA when task is COMPLETED
    fixture.componentRef.setInput('readOnly', false);
    component.activeTarget.set({ kind: 'task', milestoneId: 'm2', taskId: 't2' });
    fixture.detectChanges();
    expect(root.querySelector('[data-testid="dialog-start-workspace-btn"]')).toBeNull();

    // Back button returns to parent milestone
    root.querySelector<HTMLButtonElement>('[data-testid="dialog-back-to-milestone"]')!.click();
    fixture.detectChanges();
    expect(component.activeTarget()).toEqual({ kind: 'milestone', id: 'm2' });
  });

  it('cho phép chỉnh sửa nội tuyến phiên học ở chế độ bản nháp (draft) và phát đầy đủ sự kiện cập nhật/xóa', () => {
    fixture.componentRef.setInput('mode', 'draft');
    fixture.componentRef.setInput('readOnly', false);
    component.activeTarget.set({ kind: 'task', milestoneId: 'm2', taskId: 't1' });
    component.visible.set(true);
    fixture.detectChanges();

    const titleSpy = vi.fn();
    const typeSpy = vi.fn();
    const minutesSpy = vi.fn();
    const dateSpy = vi.fn();
    const removeSpy = vi.fn();

    component.taskTitleChange.subscribe(titleSpy);
    component.taskTypeChange.subscribe(typeSpy);
    component.taskMinutesChange.subscribe(minutesSpy);
    component.taskDateChange.subscribe(dateSpy);
    component.taskRemove.subscribe(removeSpy);

    const root: HTMLElement = fixture.nativeElement;
    const titleInput = root.querySelector<HTMLInputElement>('[data-testid="draft-task-title-input"]')!;
    const typeSelect = root.querySelector<HTMLSelectElement>('[data-testid="draft-task-type-select"]')!;
    const minutesInput = root.querySelector<HTMLInputElement>('[data-testid="draft-task-minutes-input"]')!;
    const dateInput = root.querySelector<HTMLInputElement>('[data-testid="draft-task-date-input"]')!;
    const removeBtn = root.querySelector<HTMLButtonElement>('[data-testid="draft-task-remove-btn"]')!;

    expect(root.querySelector('[data-testid="draft-task-pomodoro-count"]')?.textContent).toContain(
      '3 Pomodoro',
    );

    titleInput.value = 'Tiêu đề mới';
    titleInput.dispatchEvent(new Event('input'));
    expect(titleSpy).toHaveBeenCalledWith({ draftIndex: 0, title: 'Tiêu đề mới' });

    typeSelect.value = 'PROJECT';
    typeSelect.dispatchEvent(new Event('change'));
    expect(typeSpy).toHaveBeenCalledWith({ draftIndex: 0, taskType: 'PROJECT' });

    // Clamps out-of-range minutes to 240 and syncs DOM input value immediately
    minutesInput.value = '300';
    minutesInput.dispatchEvent(new Event('change'));
    expect(minutesSpy).toHaveBeenCalledWith({ draftIndex: 0, estimatedMinutes: 240 });
    expect(minutesInput.value).toBe('240');

    // Clamps below-minimum minutes to 15 and syncs DOM input value immediately
    minutesInput.value = '5';
    minutesInput.dispatchEvent(new Event('change'));
    expect(minutesSpy).toHaveBeenCalledWith({ draftIndex: 0, estimatedMinutes: 15 });
    expect(minutesInput.value).toBe('15');

    dateInput.value = '2026-11-12';
    dateInput.dispatchEvent(new Event('change'));
    expect(dateSpy).toHaveBeenCalledWith({ draftIndex: 0, scheduledDate: '2026-11-12' });

    removeBtn.click();
    fixture.detectChanges();
    expect(removeSpy).toHaveBeenCalledWith(0);
    expect(component.activeTarget()).toEqual({ kind: 'milestone', id: 'm2' });
  });

  it('vẫn cho Kiểm tra kiến thức khi lộ trình đã hoàn thành (readOnly=true, canProve=true)', () => {
    fixture.componentRef.setInput('milestones', buildSampleMilestones());
    fixture.componentRef.setInput('mode', 'official');
    fixture.componentRef.setInput('hasOfficialSchedule', true);
    fixture.componentRef.setInput('readOnly', true);
    fixture.componentRef.setInput('canProve', true);
    component.activeTarget.set({ kind: 'milestone', id: 'm2' });
    component.visible.set(true);
    fixture.detectChanges();

    const proveSpy = vi.fn();
    component.openProveMode.subscribe(proveSpy);
    const root: HTMLElement = fixture.nativeElement;
    root.querySelector<HTMLButtonElement>('[data-testid="dialog-prove-mode-btn"]')!.click();
    expect(proveSpy).toHaveBeenCalledOnce();
  });

  it('ẩn nút Kiểm tra kiến thức (Prove Mode) khi canProve=false nhưng vẫn giữ badge kết quả nếu có, và ẩn toàn bộ mục nếu chưa có kết quả', () => {
    const sample = buildSampleMilestones();
    const mWithoutProve: RoadmapTreeMilestoneNode = {
      ...sample[0],
      id: 'm3',
      milestone: { ...sample[0].milestone, id: 'm3', sequence_order: 3, title: 'Chưa kiểm tra' },
      proveStatus: null,
      proveScore: null,
    };
    fixture.componentRef.setInput('milestones', [...sample, mWithoutProve]);
    fixture.componentRef.setInput('mode', 'official');
    fixture.componentRef.setInput('hasOfficialSchedule', true);
    fixture.componentRef.setInput('readOnly', true);
    fixture.componentRef.setInput('canProve', false);
    component.activeTarget.set({ kind: 'milestone', id: 'm2' });
    component.visible.set(true);
    fixture.detectChanges();

    const root: HTMLElement = fixture.nativeElement;
    const proveSection = root.querySelector('[data-testid="dialog-prove-section"]');
    expect(proveSection).toBeTruthy();
    expect(proveSection?.textContent).toContain('65%');
    expect(root.querySelector('[data-testid="dialog-prove-mode-btn"]')).toBeNull();

    // When canProve=false and milestone has no proveStatus, hide Prove section completely
    component.activeTarget.set({ kind: 'milestone', id: 'm3' });
    fixture.detectChanges();
    expect(root.querySelector('[data-testid="dialog-prove-section"]')).toBeNull();
    expect(root.querySelector('[data-testid="dialog-prove-mode-btn"]')).toBeNull();
  });

  it('không ghi đè activeTarget nếu parent handler đã xóa target hoặc đóng dialog khi xóa phiên học bản nháp', () => {
    fixture.componentRef.setInput('mode', 'draft');
    fixture.componentRef.setInput('readOnly', false);
    component.activeTarget.set({ kind: 'task', milestoneId: 'm2', taskId: 't1' });
    component.visible.set(true);
    fixture.detectChanges();

    component.taskRemove.subscribe(() => {
      component.activeTarget.set(null);
      component.visible.set(false);
    });

    const root: HTMLElement = fixture.nativeElement;
    root.querySelector<HTMLButtonElement>('[data-testid="draft-task-remove-btn"]')!.click();
    fixture.detectChanges();

    expect(component.activeTarget()).toBeNull();
    expect(component.visible()).toBe(false);
  });
});

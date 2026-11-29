import { ComponentFixture, TestBed } from '@angular/core/testing';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { ProposalTaskTreeComponent } from './proposal-task-tree.component';
import {
  EditableProposedTaskItem,
  MilestoneResponse,
  ProposalTaskBlockView,
} from '../../../models/roadmap.model';

function createMilestones(): MilestoneResponse[] {
  return [
    {
      id: 'ms-1',
      roadmap_id: 'rm-1',
      sequence_order: 1,
      phase_order: 1,
      phase_name: 'Nền tảng',
      title: 'HTTP & RESTful API',
      description: 'Hiểu sâu giao thức HTTP',
      estimated_effort_minutes: 180,
      learning_outcomes: ['Nắm vững HTTP/2', 'Thiết kế chuẩn REST'],
      status: 'APPROVED',
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
    },
    {
      id: 'ms-2',
      roadmap_id: 'rm-1',
      sequence_order: 2,
      phase_order: 2,
      phase_name: 'Hiệu năng',
      title: 'Caching & Redis',
      description: 'Tối ưu tốc độ phản hồi',
      estimated_effort_minutes: 90,
      learning_outcomes: ['Triển khai Cache-Aside'],
      status: 'APPROVED',
      created_at: '2026-11-01T00:00:00Z',
      updated_at: '2026-11-01T00:00:00Z',
    },
  ];
}

function createTasks(): EditableProposedTaskItem[] {
  return [
    {
      task_id: 't-1',
      milestone_id: 'ms-1',
      milestone_sequence_order: 1,
      title: 'Giao thức HTTP/2 & Status',
      description: 'Tổng quan giao thức',
      task_type: 'THEORY',
      estimated_minutes: 60,
      scheduled_date: '2026-11-30',
      scheduled_start: '19:00',
      scheduled_end: '20:00',
      prerequisite_ids: [],
      covered_outcome_ids: ['LO-1'],
      learning_resources: [
        {
          title: 'MDN HTTP Guide',
          url: 'https://developer.mozilla.org/en-US/docs/Web/HTTP',
          type: 'DOCS',
          description: null,
        },
      ],
    },
    {
      task_id: 't-2',
      milestone_id: 'ms-1',
      milestone_sequence_order: 1,
      title: 'Xây dựng REST API & JWT',
      task_type: 'PROJECT',
      estimated_minutes: 120,
      scheduled_date: '2026-11-30',
      scheduled_start: '20:30',
      scheduled_end: '20:00',
      prerequisite_ids: ['t-1'],
      learning_resources: [],
    },
    {
      task_id: 't-3',
      milestone_id: 'ms-2',
      milestone_sequence_order: 2,
      title: 'Cấu hình Redis Cluster',
      task_type: 'PRACTICE',
      estimated_minutes: 90,
      scheduled_date: null,
      scheduled_start: null,
      scheduled_end: null,
      unscheduled_reason: 'OVER_CAPACITY',
      prerequisite_ids: ['t-1'],
      learning_resources: [],
    },
  ];
}

describe('ProposalTaskTreeComponent', () => {
  let component: ProposalTaskTreeComponent;
  let fixture: ComponentFixture<ProposalTaskTreeComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ProposalTaskTreeComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(ProposalTaskTreeComponent);
    component = fixture.componentInstance;

    const blocks = new Map<string, ProposalTaskBlockView[]>([
      [
        't-2',
        [
          {
            sequenceInTask: 1,
            blockDate: '2026-11-30',
            startTime: '20:30',
            endTime: '21:30',
            durationMinutes: 60,
          },
          {
            sequenceInTask: 2,
            blockDate: '2026-12-01',
            startTime: '19:00',
            endTime: '20:00',
            durationMinutes: 60,
          },
        ],
      ],
    ]);

    fixture.componentRef.setInput('milestones', createMilestones());
    fixture.componentRef.setInput('tasks', createTasks());
    fixture.componentRef.setInput('taskBlocksByTaskId', blocks);
    fixture.detectChanges();
  });

  it('ẩn Slide-over Drawer theo mặc định và hỗ trợ thu gọn/mở rộng cột mốc, Mở tất cả / Thu gọn', () => {
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('[data-testid="task-inspector-drawer"]')).toBeNull();
    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeTruthy();

    // Collapse all -> hides task pills and shows "+N nhiệm vụ" badge
    (compiled.querySelector('[data-testid="task-tree-collapse-all-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeNull();
    expect(compiled.querySelector('[data-testid="tree-milestone-collapsed-count-ms-1"]')?.textContent).toContain(
      '+2 nhiệm vụ'
    );

    // Toggle M1 back open
    (compiled.querySelector('[data-testid="tree-milestone-toggle-ms-1"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeTruthy();

    // Expand all
    (compiled.querySelector('[data-testid="task-tree-expand-all-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="proposed-task-card-2"]')).toBeTruthy();
  });

  it('hỗ trợ tìm kiếm, lọc theo task_type và lọc Chưa xếp lịch', () => {
    const compiled = fixture.nativeElement as HTMLElement;

    // Filter by THEORY
    (compiled.querySelector('[data-testid="task-tree-filter-theory"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="proposed-task-card-1"]')).toBeNull();
    expect(compiled.querySelector('[data-testid="proposed-task-card-2"]')).toBeNull();

    // Filter by Chưa xếp lịch
    (compiled.querySelector('[data-testid="task-tree-filter-unscheduled"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeNull();
    expect(compiled.querySelector('[data-testid="proposed-task-card-2"]')).toBeTruthy();

    // Reset and search by keyword
    (compiled.querySelector('[data-testid="task-tree-reset-filters-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    component.onSearchInput('Redis');
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="proposed-task-card-2"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeNull();
  });

  it('mở Slide-over Drawer khi bấm nhiệm vụ, phát taskChange khi chỉnh sửa, nhảy tới tiên quyết và đóng bằng Escape', () => {
    const compiled = fixture.nativeElement as HTMLElement;
    const changeSpy = vi.fn();
    component.taskChange.subscribe(changeSpy);

    // Collapse M1, open task #3 (index 2, in M2, which has prerequisite t-1 in M1)
    component.toggleMilestone('ms-1');
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeNull();

    (compiled.querySelector('[data-testid="proposed-task-card-2"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    const drawer = compiled.querySelector('[data-testid="task-inspector-drawer"]');
    expect(drawer).toBeTruthy();
    expect(compiled.querySelector('[data-testid="inspector-unscheduled-alert"]')).toBeTruthy();

    // Edit title, minutes, and date -> emits taskChange
    const titleInput = compiled.querySelector('[data-testid="inspector-task-title-input"]') as HTMLInputElement;
    titleInput.value = 'Cấu hình Redis Sentinel';
    titleInput.dispatchEvent(new Event('input'));

    const minutesInput = compiled.querySelector('[data-testid="inspector-task-minutes-input"]') as HTMLInputElement;
    minutesInput.value = '75';
    minutesInput.dispatchEvent(new Event('input'));

    const dateInput = compiled.querySelector('[data-testid="inspector-task-date-input"]') as HTMLInputElement;
    dateInput.value = '2026-12-03';
    dateInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(changeSpy).toHaveBeenCalledWith({ index: 2, patch: { title: 'Cấu hình Redis Sentinel' } });
    expect(changeSpy).toHaveBeenCalledWith({ index: 2, patch: { estimated_minutes: 75 } });
    expect(changeSpy).toHaveBeenCalledWith({ index: 2, patch: { scheduled_date: '2026-12-03' } });

    // Click prerequisite chip t-1 -> auto-expands M1 and selects t-1 in drawer!
    const prereqChip = compiled.querySelector('[data-testid="inspector-prereq-chip-t-1"]') as HTMLButtonElement;
    expect(prereqChip).toBeTruthy();
    prereqChip.click();
    fixture.detectChanges();

    expect(component.selectedTaskId()).toBe('t-1');
    expect(component.expandedMilestoneIds().has('ms-1')).toBe(true);
    expect(compiled.querySelector('[data-testid="proposed-task-card-0"]')).toBeTruthy();
    expect(compiled.querySelector('[data-testid="inspector-covered-outcomes"]')?.textContent).toContain('LO-1');

    // Press Escape -> closes drawer
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect(compiled.querySelector('[data-testid="task-inspector-drawer"]')).toBeNull();
  });
});

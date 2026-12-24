import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { TaskInspectorPanelComponent } from './task-inspector-panel.component';
import { ResolvedPredecessorTask, TaskResponse } from '../../models/task.model';

const makeTask = (overrides: Partial<TaskResponse> = {}): TaskResponse => ({
  id: 'task-2',
  roadmap_id: 'rm-1',
  milestone_id: 'ms-1',
  title: 'Triển khai Repository Async',
  description: 'Kết nối SQLAlchemy 2.0 asyncpg và Unit of Work',
  estimated_minutes: 60,
  learning_resources: [{ title: 'SQLAlchemy 2.0 Docs', url: 'https://docs.sqlalchemy.org' }],
  learning_outcomes: ['Hiểu cơ chế AsyncSession', 'Viết Repository chuẩn Hexagonal'],
  completion_criteria: 'Chạy xanh toàn bộ unit test repository',
  scheduled_date: '2026-11-22',
  status: 'TODO',
  reschedule_count: 1,
  out_degree: 2,
  is_overdue: false,
  is_blocked: true,
  is_stalled: false,
  predecessor_ids: ['task-1'],
  roadmap_title: 'Backend Python',
  milestone_title: 'Tầng dữ liệu',
  created_at: '2026-11-18T00:00:00Z',
  updated_at: '2026-11-18T00:00:00Z',
  ...overrides,
});

describe('TaskInspectorPanelComponent', () => {
  let fixture: ComponentFixture<TaskInspectorPanelComponent>;
  let component: TaskInspectorPanelComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TaskInspectorPanelComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(TaskInspectorPanelComponent);
    component = fixture.componentInstance;
  });

  it('hiển thị trạng thái rỗng khi chưa chọn nhiệm vụ', () => {
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="inspector-empty-state"]')).toBeTruthy();
  });

  it('hiển thị chi tiết đầy đủ, danh sách tiền đề DAG và phát sự kiện thêm/gỡ/nhảy tiền đề', () => {
    const task = makeTask();
    const resolvedPreds: ResolvedPredecessorTask[] = [
      {
        id: 'task-1',
        title: 'Thiết kế Entity thuần Python',
        status: 'TODO',
        isCompleted: false,
        isKnown: true,
        task: makeTask({ id: 'task-1', title: 'Thiết kế Entity thuần Python' }),
      },
    ];
    const candidates = [makeTask({ id: 'task-3', title: 'Cấu hình Alembic Migration' })];

    fixture.componentRef.setInput('task', task);
    fixture.componentRef.setInput('resolvedPredecessors', resolvedPreds);
    fixture.componentRef.setInput('predecessorCandidates', candidates);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Triển khai Repository Async');
    expect(el.textContent).toContain('Hiểu cơ chế AsyncSession');
    expect(el.textContent).toContain('Chạy xanh toàn bộ unit test repository');
    expect(el.textContent).toContain('SQLAlchemy 2.0 Docs');
    const resourcesBox = el.querySelector('[data-testid="inspector-task-resources"]');
    expect(resourcesBox?.querySelector('ff-task-resource-list')).toBeTruthy();
    expect(el.textContent).toContain('2 nhiệm vụ');
    expect(el.textContent).toContain('Thiết kế Entity thuần Python');

    const jumpSpy = vi.fn();
    const removeSpy = vi.fn();
    const addSpy = vi.fn();
    component.selectPredecessor.subscribe(jumpSpy);
    component.removeDependency.subscribe(removeSpy);
    component.addDependency.subscribe(addSpy);

    const jumpBtn = el.querySelector('[data-testid="predecessor-jump-btn"]') as HTMLButtonElement;
    jumpBtn.click();
    expect(jumpSpy).toHaveBeenCalledWith('task-1');

    const removeBtn = el.querySelector('[data-testid="remove-predecessor-btn"]') as HTMLButtonElement;
    removeBtn.click();
    expect(removeSpy).toHaveBeenCalledWith({ taskId: 'task-2', predecessorId: 'task-1' });

    const prerequisiteForm = el.querySelector<HTMLDetailsElement>('[data-testid="dag-dependency-section"] details');
    expect(prerequisiteForm?.open).toBe(false);
    prerequisiteForm?.querySelector('summary')?.click();
    expect(prerequisiteForm?.open).toBe(true);
    const selectEl = el.querySelector('[data-testid="add-predecessor-select"]') as HTMLSelectElement;
    selectEl.value = 'task-3';
    selectEl.dispatchEvent(new Event('change'));
    fixture.detectChanges();

    const addBtn = el.querySelector('[data-testid="add-predecessor-btn"]') as HTMLButtonElement;
    addBtn.click();
    expect(addSpy).toHaveBeenCalledWith({ taskId: 'task-2', predecessorId: 'task-3' });
  });

  it('hiển thị cảnh báo vòng lặp khi dependencyError là DEPENDENCY_CYCLE_DETECTED', () => {
    fixture.componentRef.setInput('task', makeTask());
    fixture.componentRef.setInput('dependencyError', {
      code: 'DEPENDENCY_CYCLE_DETECTED',
      message: 'Không thể tạo vòng lặp trong DAG.',
      isOffline: false,
    });
    fixture.detectChanges();

    const alert = (fixture.nativeElement as HTMLElement).querySelector(
      '[data-testid="dependency-error-alert"]'
    );
    expect(alert?.textContent).toContain('Phát hiện vòng lặp thứ tự học');
    expect(alert?.textContent).toContain('Không thể tạo vòng lặp trong DAG.');
  });
});

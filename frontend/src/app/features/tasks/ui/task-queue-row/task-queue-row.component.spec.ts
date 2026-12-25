import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { describe, it, expect, beforeEach } from 'vitest';
import { TaskQueueRowComponent } from './task-queue-row.component';
import { TaskResponse } from '../../models/task.model';

function makeTask(overrides: Partial<TaskResponse> = {}): TaskResponse {
  return {
    id: 'task-row-1',
    roadmap_id: 'rm-1',
    milestone_id: 'ms-1',
    title: 'Tìm hiểu PostgreSQL B-Tree Index',
    estimated_minutes: 45,
    learning_resources: [],
    scheduled_date: '2026-11-28',
    status: 'TODO',
    reschedule_count: 0,
    is_overdue: false,
    is_blocked: false,
    is_stalled: false,
    roadmap_title: 'PostgreSQL Mastery',
    milestone_title: 'Indexing',
    created_at: '2026-11-28T00:00:00Z',
    updated_at: '2026-11-28T00:00:00Z',
    ...overrides,
  };
}

describe('TaskQueueRowComponent', () => {
  let fixture: ComponentFixture<TaskQueueRowComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TaskQueueRowComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(TaskQueueRowComponent);
  });

  it('hiển thị huy hiệu số lượng tài liệu khi task có learning_resources hợp lệ', () => {
    fixture.componentRef.setInput(
      'task',
      makeTask({
        learning_resources: [
          { title: 'PG Docs', url: 'https://www.postgresql.org/docs/', type: 'DOCS' },
          { title: 'Index Guide', url: 'https://use-the-index-luke.com/', type: 'ARTICLE' },
          { title: 'Unsafe', url: 'javascript:alert(1)', type: 'DOCS' },
        ],
      })
    );
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const pill = el.querySelector('[data-testid="task-row-resources-pill"]');
    expect(pill).toBeTruthy();
    expect(pill?.textContent).toContain('2 tài liệu');
    expect(pill?.getAttribute('aria-label')).toBe('2 tài liệu học tập đính kèm');
  });

  it('không hiển thị huy hiệu tài liệu khi task không có tài liệu hợp lệ', () => {
    fixture.componentRef.setInput('task', makeTask({ learning_resources: [] }));
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="task-row-resources-pill"]')).toBeNull();
  });

  it('thu lại thao tác nhanh khi mở chi tiết và chỉ hiện lại khi có di chuyển chuột mới', () => {
    fixture.componentRef.setInput('task', makeTask());
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const row = root.querySelector('[data-testid="task-queue-row"]');
    const title = root.querySelector<HTMLButtonElement>('[data-testid="task-row-select-btn"]');
    const actions = root.querySelector('[data-testid="task-row-quick-actions"]');
    const movePointer = () => row?.dispatchEvent(new PointerEvent('pointermove', { pointerType: 'mouse' }));

    movePointer();
    fixture.detectChanges();
    expect(actions?.classList.contains('opacity-100')).toBe(true);

    title?.click();
    fixture.componentRef.setInput('selected', true);
    fixture.detectChanges();
    movePointer();
    fixture.componentRef.setInput('selected', false);
    title?.focus();
    fixture.detectChanges();
    expect(actions?.classList.contains('task-row-actions--idle')).toBe(true);

    movePointer();
    fixture.detectChanges();
    expect(actions?.classList.contains('opacity-100')).toBe(true);
  });
});

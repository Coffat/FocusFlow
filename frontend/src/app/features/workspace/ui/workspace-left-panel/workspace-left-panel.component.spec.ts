import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { describe, it, expect, beforeEach } from 'vitest';
import { WorkspaceLeftPanelComponent } from './workspace-left-panel.component';
import { StudySessionResponse, TaskResponse, TodayProgressSummary } from '../../models/workspace.model';

function makeTask(id: string, title: string, resources: Record<string, unknown>[]): TaskResponse {
  return {
    id,
    roadmap_id: 'rm-1',
    milestone_id: 'ms-1',
    title,
    estimated_minutes: 45,
    learning_resources: resources,
    status: 'TODO',
    reschedule_count: 0,
    is_overdue: false,
    is_blocked: false,
    is_stalled: false,
    roadmap_title: 'Lộ trình Backend',
    created_at: '2026-11-28T00:00:00Z',
    updated_at: '2026-11-28T00:00:00Z',
  };
}

const mockProgress: TodayProgressSummary = {
  completedCount: 0,
  totalCount: 2,
  percentage: 0,
  totalStudiedMinutes: 0,
  totalPlannedMinutes: 90,
};

const mockSession: StudySessionResponse = {
  id: 'sess-1',
  user_id: 'u-1',
  roadmap_id: 'rm-1',
  started_at: '2026-11-28T09:00:00Z',
  planned_minutes: 45,
  actual_minutes: 10,
  status: 'IN_PROGRESS',
  last_heartbeat_at: '2026-11-28T09:10:00Z',
  session_mode: 'STANDARD',
  pending_takeaway: false,
  scratchpad_content: '',
  created_at: '2026-11-28T09:00:00Z',
  updated_at: '2026-11-28T09:10:00Z',
};

describe('WorkspaceLeftPanelComponent', () => {
  let fixture: ComponentFixture<WorkspaceLeftPanelComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [WorkspaceLeftPanelComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(WorkspaceLeftPanelComponent);
    fixture.componentRef.setInput('progress', mockProgress);
    fixture.componentRef.setInput('selectedTaskIds', ['task-active']);
  });

  it('hiển thị ff-task-resource-list cho cả Group 1 (Đang học trong phiên) và Group 2 (Hàng đợi còn lại)', () => {
    const activeTask = makeTask('task-active', 'Nhiệm vụ trong phiên', [
      { title: 'FastAPI Security Docs', url: 'https://fastapi.tiangolo.com/tutorial/security/', type: 'DOCS' },
    ]);
    const remainingTask = makeTask('task-remaining', 'Nhiệm vụ hàng đợi còn lại', [
      { title: 'SQLAlchemy ORM Tutorial', url: 'https://docs.sqlalchemy.org/en/20/tutorial/', type: 'DOCS' },
    ]);

    fixture.componentRef.setInput('tasks', [activeTask, remainingTask]);
    fixture.componentRef.setInput('activeSession', mockSession);
    fixture.componentRef.setInput('activeSessionTasks', [activeTask]);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const activeRes = el.querySelector('[data-testid="active-task-resources"]');
    const remainingRes = el.querySelector('[data-testid="remaining-task-resources"]');

    expect(activeRes?.querySelector('ff-task-resource-list')).toBeTruthy();
    expect(activeRes?.textContent).toContain('FastAPI Security Docs');

    expect(remainingRes?.querySelector('ff-task-resource-list')).toBeTruthy();
    expect(remainingRes?.textContent).toContain('SQLAlchemy ORM Tutorial');
  });

  it('hiển thị ff-task-resource-list trên hàng đợi hôm nay khi chưa có phiên học đang chạy', () => {
    const todayTask = makeTask('task-today', 'Học Signals Angular', [
      { title: 'Angular Signals Guide', url: 'https://angular.dev/guide/signals', type: 'DOCS' },
    ]);

    fixture.componentRef.setInput('tasks', [todayTask]);
    fixture.componentRef.setInput('activeSession', null);
    fixture.componentRef.setInput('activeSessionTasks', []);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const queueRes = el.querySelector('[data-testid="today-queue-task-resources"]');
    expect(queueRes?.querySelector('ff-task-resource-list')).toBeTruthy();
    expect(queueRes?.textContent).toContain('Angular Signals Guide');
  });

  it('nói rõ phiên trước chỉ mới thoát, cần bao nhiêu ký tự và được phép bỏ qua', () => {
    fixture.componentRef.setInput('tasks', []);
    fixture.componentRef.setInput('pendingTakeawaySession', {
      ...mockSession,
      status: 'CANCELLED',
      pending_takeaway: true,
    });
    fixture.detectChanges();

    const card = (fixture.nativeElement as HTMLElement).querySelector(
      '[data-testid="pending-takeaway-card"]'
    );
    expect(card?.textContent).toContain('Phiên trước chưa kết thúc');
    expect(card?.textContent).toContain('28/11/2026');
    expect(card?.textContent).toContain('ít nhất 30 ký tự và 6 từ khác nhau');
  });
});

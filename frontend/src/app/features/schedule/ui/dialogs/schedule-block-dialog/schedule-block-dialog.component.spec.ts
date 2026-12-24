import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { provideRouter } from '@angular/router';
import { describe, it, expect, beforeEach } from 'vitest';
import { ScheduleBlockDialogComponent } from './schedule-block-dialog.component';
import { WeeklyScheduleItemResponse } from '../../../models/schedule.model';

function makeScheduleBlock(
  overrides: Partial<WeeklyScheduleItemResponse> = {}
): WeeklyScheduleItemResponse {
  return {
    block_id: 'blk-1',
    roadmap_id: 'rm-1',
    roadmap_title: 'Lộ trình Python Async',
    roadmap_status: 'ACTIVE',
    official_schedule_id: 'sched-1',
    task_id: 'task-1',
    sequence_in_task: 1,
    block_type: 'STUDY',
    block_date: '2026-11-28',
    start_time: '2026-11-28T12:00:00Z',
    end_time: '2026-11-28T13:00:00Z',
    scheduled_duration_minutes: 60,
    block_status: 'SCHEDULED',
    sync_status: 'NOT_SYNCED',
    is_protected: false,
    placement_rationale: 'Phù hợp khung giờ năng lượng cao.',
    task: {
      id: 'task-1',
      roadmap_id: 'rm-1',
      milestone_id: 'ms-1',
      title: 'Thực hành asyncio.gather',
      description: 'So sánh gather và TaskGroup',
      estimated_minutes: 60,
      learning_resources: [
        {
          title: 'Python Asyncio Docs',
          url: 'https://docs.python.org/3/library/asyncio.html',
          type: 'DOCS',
          description: 'Tài liệu chuẩn về event loop và coroutines',
        },
      ],
      scheduled_date: '2026-11-28',
      status: 'TODO',
      reschedule_count: 0,
      is_overdue: false,
      is_blocked: false,
      is_stalled: false,
      created_at: '2026-11-20T00:00:00Z',
      updated_at: '2026-11-20T00:00:00Z',
    },
    ...overrides,
  };
}

describe('ScheduleBlockDialogComponent', () => {
  let fixture: ComponentFixture<ScheduleBlockDialogComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ScheduleBlockDialogComponent],
      providers: [provideNoopAnimations(), provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(ScheduleBlockDialogComponent);
  });

  it('hiển thị hộp thoại chi tiết buổi học và đưa các nút hành động vào footer', () => {
    fixture.componentRef.setInput('block', makeScheduleBlock({ sync_status: 'PENDING_SYNC' }));
    fixture.componentRef.setInput('visible', true);
    fixture.detectChanges();

    expect(document.querySelector('.ff-schedule-dialog[role="dialog"]')).toBeTruthy();
    expect(document.querySelector('.ff-schedule-dialog')?.textContent).toContain('Chờ đồng bộ');
    expect(document.querySelector('[data-testid="block-move-backlog-btn"]')).toBeTruthy();
    expect(document.querySelector('#block-resched-date')).toBeNull();
    document.querySelector<HTMLButtonElement>('[data-testid="block-edit-time-btn"]')?.click();
    fixture.detectChanges();
    expect(document.querySelector('#block-resched-date')).toBeTruthy();
    expect(document.querySelector('[data-testid="block-confirm-reschedule-btn"]')).toBeTruthy();
  });

  it('hiển thị tài liệu học tập của nhiệm vụ qua ff-task-resource-list khi block có learning_resources hợp lệ', () => {
    fixture.componentRef.setInput('block', makeScheduleBlock());
    fixture.componentRef.setInput('visible', true);
    fixture.detectChanges();

    const resourcesSection = document.querySelector('[data-testid="block-task-resources"]');
    expect(resourcesSection).toBeTruthy();
    expect(resourcesSection?.querySelector('ff-task-resource-list')).toBeTruthy();
    expect(resourcesSection?.textContent).toContain('Tài liệu học tập');
    expect(resourcesSection?.textContent).toContain('Python Asyncio Docs');
  });

  it('ẩn khu vực tài liệu khi task không có tài liệu hợp lệ', () => {
    const base = makeScheduleBlock();
    fixture.componentRef.setInput(
      'block',
      makeScheduleBlock({
        task: {
          ...base.task!,
          learning_resources: [{ title: 'Invalid', url: 'javascript:alert(1)' }],
        },
      })
    );
    fixture.componentRef.setInput('visible', true);
    fixture.detectChanges();

    expect(document.querySelector('[data-testid="block-task-resources"]')).toBeNull();
  });
});

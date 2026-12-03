import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { AppConfirmService } from '../../../core/services/app-confirm.service';
import { TaskResponse } from '../models/task.model';
import { TaskRescheduleDialogComponent } from './task-reschedule-dialog.component';

const stalledTask: TaskResponse = {
  id: 'task-stalled-1',
  roadmap_id: 'rm-1',
  milestone_id: 'ms-1',
  title: 'Nhiệm vụ đình trệ 3 lần',
  estimated_minutes: 60,
  learning_resources: [],
  scheduled_date: '2026-11-26',
  scheduled_start: '2026-11-26T19:00:00',
  scheduled_end: '2026-11-26T20:00:00',
  status: 'TODO',
  reschedule_count: 3,
  is_overdue: false,
  is_blocked: false,
  is_stalled: true,
  predecessor_ids: [],
  created_at: '2026-11-01T00:00:00Z',
  updated_at: '2026-11-01T00:00:00Z',
};

describe('TaskRescheduleDialogComponent', () => {
  let fixture: ComponentFixture<TaskRescheduleDialogComponent>;
  let component: TaskRescheduleDialogComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TaskRescheduleDialogComponent],
      providers: [provideNoopAnimations()],
    }).compileComponents();

    fixture = TestBed.createComponent(TaskRescheduleDialogComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('task', stalledTask);
    fixture.componentRef.setInput('visible', true);
    fixture.detectChanges();
  });

  it('hiển thị gợi ý cam kết STALLED và lỗi giờ kết thúc <= giờ bắt đầu', () => {
    expect(document.querySelector('[data-testid="stalled-recommit-hint"]')).toBeTruthy();

    const startInput = document.querySelector('#reschedule-start-input') as HTMLInputElement;
    const endInput = document.querySelector('#reschedule-end-input') as HTMLInputElement;
    startInput.value = '21:00';
    startInput.dispatchEvent(new Event('input'));
    endInput.value = '20:00';
    endInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const timeErr = document.querySelector('[data-testid="reschedule-time-error"]');
    expect(timeErr?.textContent).toContain('Giờ kết thúc phải sau giờ bắt đầu.');
    const submitBtn = document.querySelector(
      '[data-testid="submit-reschedule-btn"]'
    ) as HTMLButtonElement;
    expect(submitBtn.disabled).toBe(true);
  });

  it('đóng thẳng khi chưa thay đổi và hỏi xác nhận qua AppConfirmService khi đã sửa input', async () => {
    const appConfirm = TestBed.inject(AppConfirmService);
    const confirmSpy = vi.spyOn(appConfirm, 'confirmDiscardUnsaved');
    const visibleSpy = vi.fn();
    component.visibleChange.subscribe(visibleSpy);

    await (component as unknown as { onDialogVisibleChange: (v: boolean) => Promise<void> }).onDialogVisibleChange(false);
    expect(confirmSpy).not.toHaveBeenCalled();
    expect(visibleSpy).toHaveBeenCalledWith(false);

    const reasonInput = document.querySelector('#reschedule-reason-input') as HTMLInputElement;
    reasonInput.value = 'Bận họp đột xuất';
    reasonInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    confirmSpy.mockResolvedValueOnce(false);
    await (component as unknown as { onDialogVisibleChange: (v: boolean) => Promise<void> }).onDialogVisibleChange(false);
    expect(confirmSpy).toHaveBeenCalledTimes(1);
    expect(visibleSpy).toHaveBeenCalledTimes(1);
  });
});

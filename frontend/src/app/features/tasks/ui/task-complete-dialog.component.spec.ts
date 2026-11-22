import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { AppConfirmService } from '../../../core/services/app-confirm.service';
import { TaskResponse } from '../models/task.model';
import { TaskCompleteDialogComponent } from './task-complete-dialog.component';

const sampleTask: TaskResponse = {
  id: 'task-comp-1',
  roadmap_id: 'rm-1',
  milestone_id: 'ms-1',
  title: 'Hoàn thành bài tập RxJS',
  estimated_minutes: 45,
  learning_resources: [],
  scheduled_date: '2026-11-26',
  status: 'IN_PROGRESS',
  reschedule_count: 0,
  is_overdue: false,
  is_blocked: false,
  is_stalled: false,
  predecessor_ids: [],
  created_at: '2026-11-01T00:00:00Z',
  updated_at: '2026-11-01T00:00:00Z',
};

describe('TaskCompleteDialogComponent', () => {
  let fixture: ComponentFixture<TaskCompleteDialogComponent>;
  let component: TaskCompleteDialogComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TaskCompleteDialogComponent],
      providers: [provideNoopAnimations()],
    }).compileComponents();

    fixture = TestBed.createComponent(TaskCompleteDialogComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('task', sampleTask);
    fixture.componentRef.setInput('visible', true);
    fixture.detectChanges();
  });

  it('hiển thị thông báo Cần chứa từ ngữ có nghĩa khi >= 30 ký tự mà không có chữ cái', () => {
    const textarea = document.querySelector(
      '[data-testid="complete-takeaway-input"]'
    ) as HTMLTextAreaElement;
    textarea.value = '123456 789012 345678 901234 567890';
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const hint = document.querySelector('[data-testid="complete-takeaway-alpha-error"]');
    expect(hint?.textContent).toContain('Cần chứa từ ngữ có nghĩa.');
  });

  it('đóng thẳng khi chưa nhập takeaway và hỏi xác nhận khi đã gõ takeaway', async () => {
    const appConfirm = TestBed.inject(AppConfirmService);
    const confirmSpy = vi.spyOn(appConfirm, 'confirmDiscardUnsaved');
    const visibleSpy = vi.fn();
    component.visibleChange.subscribe(visibleSpy);

    await (component as unknown as { onDialogVisibleChange: (v: boolean) => Promise<void> }).onDialogVisibleChange(false);
    expect(confirmSpy).not.toHaveBeenCalled();
    expect(visibleSpy).toHaveBeenCalledWith(false);

    const textarea = document.querySelector(
      '[data-testid="complete-takeaway-input"]'
    ) as HTMLTextAreaElement;
    textarea.value = 'Đã gõ nội dung takeaway';
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    confirmSpy.mockResolvedValueOnce(false);
    await (component as unknown as { onDialogVisibleChange: (v: boolean) => Promise<void> }).onDialogVisibleChange(false);
    expect(confirmSpy).toHaveBeenCalledTimes(1);
    expect(visibleSpy).toHaveBeenCalledTimes(1);

    confirmSpy.mockResolvedValueOnce(true);
    await (component as unknown as { onDialogVisibleChange: (v: boolean) => Promise<void> }).onDialogVisibleChange(false);
    expect(visibleSpy).toHaveBeenCalledTimes(2);
  });
});

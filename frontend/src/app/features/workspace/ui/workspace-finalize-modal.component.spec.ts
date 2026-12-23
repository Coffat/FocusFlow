import { ComponentFixture, TestBed } from '@angular/core/testing';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppConfirmService } from '../../../core/services/app-confirm.service';
import { FinalizeSessionRequest, StickyNoteItem, TaskResponse } from '../models/workspace.model';
import { WorkspaceFinalizeModalComponent } from './workspace-finalize-modal.component';

const sampleTasks: TaskResponse[] = [
  {
    id: 'task-1',
    roadmap_id: 'rm-1',
    milestone_id: 'ms-1',
    title: 'Ôn tập B-Tree Index trong PostgreSQL',
    estimated_minutes: 30,
    learning_resources: [],
    scheduled_date: '2026-12-23',
    status: 'IN_PROGRESS',
    reschedule_count: 0,
    is_overdue: false,
    is_blocked: false,
    is_stalled: false,
    predecessor_ids: [],
    created_at: '2026-12-23T00:00:00Z',
    updated_at: '2026-12-23T00:00:00Z',
  },
  {
    id: 'task-2',
    roadmap_id: 'rm-1',
    milestone_id: 'ms-1',
    title: 'Viết truy vấn EXPLAIN ANALYZE',
    estimated_minutes: 20,
    learning_resources: [],
    scheduled_date: '2026-12-23',
    status: 'COMPLETED',
    reschedule_count: 0,
    is_overdue: false,
    is_blocked: false,
    is_stalled: false,
    predecessor_ids: [],
    created_at: '2026-12-23T00:00:00Z',
    updated_at: '2026-12-23T00:00:00Z',
  },
];

const sampleNotes: StickyNoteItem[] = [
  {
    id: 'note-1',
    title: 'Điểm mấu chốt B-Tree',
    content: 'B-Tree phù hợp cho truy vấn so sánh bằng và theo khoảng giá trị có chọn lọc cao.',
    color: 'cream',
    pinned: true,
    sessionId: 'sess-1',
    taskId: 'task-1',
    createdAt: Date.parse('2026-12-23T08:00:00Z'),
    updatedAt: Date.parse('2026-12-23T08:00:00Z'),
  },
];

const VALID_TAKEAWAY =
  'Đã hiểu rõ khi nào nên dùng B-Tree Index thay vì Sequential Scan để tối ưu tốc độ truy vấn lọc dữ liệu.';

describe('WorkspaceFinalizeModalComponent', () => {
  let fixture: ComponentFixture<WorkspaceFinalizeModalComponent>;
  let component: WorkspaceFinalizeModalComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [WorkspaceFinalizeModalComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(WorkspaceFinalizeModalComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('isOpen', true);
    fixture.componentRef.setInput('earlyStop', false);
    fixture.componentRef.setInput('activeSessionTasks', sampleTasks);
    fixture.componentRef.setInput('stickyNotes', sampleNotes);
    fixture.componentRef.setInput('elapsedMinutes', 25);
    fixture.componentRef.setInput('focusScore', 92);
    fixture.detectChanges();
  });

  function setTakeaway(value: string): void {
    const textarea = fixture.nativeElement.querySelector(
      '[data-testid="finalize-takeaway-textarea"]'
    ) as HTMLTextAreaElement;
    textarea.value = value;
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('hiển thị đúng tiêu đề, metadata và mặc định thu gọn phần Cảm nhận phiên học ở chế độ hoàn tất bình thường', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('#finalize-dialog-title')?.textContent?.trim()).toBe(
      'Hoàn tất phiên học'
    );
    expect(el.textContent).toContain('Thời gian thực tế: 25 phút');
    expect(el.textContent).toContain('Tập trung 92/100');
    expect(el.querySelector('[data-testid="early-stop-pill"]')).toBeNull();
    expect(el.querySelector('[data-testid="confirm-early-stop-checkbox"]')).toBeNull();
    expect(el.querySelector('[data-testid="completed-tasks-count"]')?.textContent?.trim()).toBe(
      '2/2 đã xong'
    );
    expect(el.querySelector('[data-testid="finalize-checkin-panel"]')).toBeNull();
    expect(el.querySelector('[data-testid="checkin-summary-text"]')?.textContent?.trim()).toBe(
      'Vừa đủ · Độ khó 3/5 · Tập trung 4/5'
    );
    expect(el.querySelector('[data-testid="submit-finalize-btn"]')?.textContent?.trim()).toBe(
      'Hoàn tất phiên học'
    );
  });

  it('chế độ dừng sớm hiển thị pill trung tính, khóa nút gửi cho đến khi xác nhận checkbox', () => {
    fixture.componentRef.setInput('earlyStop', true);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('#finalize-dialog-title')?.textContent?.trim()).toBe(
      'Kết thúc sớm phiên học'
    );
    expect(el.querySelector('[data-testid="early-stop-pill"]')?.textContent).toContain(
      'Dừng sớm · Tiến độ vẫn được lưu'
    );
    expect(el.querySelector('[data-testid="takeaway-requirement"]')?.textContent).toContain(
      'ít nhất 30 ký tự và 6 từ khác nhau'
    );
    expect(el.querySelector('#finalize-takeaway-input')?.getAttribute('aria-describedby')).toBe(
      'finalize-takeaway-hint'
    );
    expect(el.querySelector('[data-testid="completed-tasks-count"]')?.textContent?.trim()).toBe(
      '1/2 đã xong'
    );

    const submitBtn = el.querySelector('[data-testid="submit-finalize-btn"]') as HTMLButtonElement;
    expect(submitBtn.textContent?.trim()).toBe('Lưu & kết thúc sớm');

    setTakeaway(VALID_TAKEAWAY);
    expect(submitBtn.disabled).toBe(true);

    const confirmCheckbox = el.querySelector(
      '[data-testid="confirm-early-stop-checkbox"]'
    ) as HTMLInputElement;
    confirmCheckbox.click();
    fixture.detectChanges();
    expect(submitBtn.disabled).toBe(false);
  });

  it('dừng sớm vẫn phải có ghi chú hợp lệ; không ghi chú thì chỉ thoát phiên được', async () => {
    const emitted: FinalizeSessionRequest[] = [];
    const exitSpy = vi.fn();
    component.submitFinalize.subscribe((payload) => emitted.push(payload));
    component.exitSession.subscribe(exitSpy);
    const el = fixture.nativeElement as HTMLElement;
    const submitBtn = el.querySelector('[data-testid="submit-finalize-btn"]') as HTMLButtonElement;

    fixture.componentRef.setInput('earlyStop', true);
    fixture.detectChanges();
    (el.querySelector('[data-testid="confirm-early-stop-checkbox"]') as HTMLInputElement).click();
    fixture.detectChanges();
    expect(submitBtn.disabled).toBe(true);
    setTakeaway('Ngắn quá');
    expect(submitBtn.disabled).toBe(true);
    setTakeaway(VALID_TAKEAWAY);
    expect(submitBtn.disabled).toBe(false);

    setTakeaway('');
    (el.querySelector('[data-testid="exit-session-btn"]') as HTMLButtonElement).click();
    await Promise.resolve();
    expect(exitSpy).toHaveBeenCalledTimes(1);
    expect(emitted).toHaveLength(0);
  });

  it('hiển thị gợi ý kiểm tra takeaway thân thiện và lỗi định dạng khi lặp ký tự hoặc thiếu chữ cái', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="takeaway-progress-hint"]')?.textContent).toContain(
      'Chưa có ghi chú'
    );

    setTakeaway('Ngắn quá');
    expect(el.querySelector('[data-testid="takeaway-progress-hint"]')?.textContent).toContain(
      'Cần thêm'
    );

    setTakeaway('aaaaaaa bbbbbbb ccccccc ddddddd eeeeeee fffffff');
    expect(el.querySelector('[data-testid="takeaway-error-status"]')?.textContent).toContain(
      'Tránh lặp lại cùng một ký tự liên tiếp'
    );

    setTakeaway('123456 234567 345678 456789 567890 678901');
    expect(el.querySelector('[data-testid="takeaway-error-status"]')?.textContent).toContain(
      'Cần chứa từ ngữ có nghĩa'
    );

    setTakeaway(VALID_TAKEAWAY);
    expect(el.querySelector('[data-testid="takeaway-valid-status"]')?.textContent).toContain(
      'Đạt yêu cầu lưu ghi chú'
    );
  });

  it('cập nhật nhãn ý nghĩa tiếng Việt cho tự tin, độ khó, tập trung và tóm tắt Cảm nhận phiên học', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="confidence-meaning-badge"]')?.textContent?.trim()).toBe(
      '4 · Khá vững'
    );

    (el.querySelector('[data-testid="confidence-option-5"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(el.querySelector('[data-testid="confidence-meaning-badge"]')?.textContent?.trim()).toBe(
      '5 · Nắm chắc'
    );

    const toggleBtn = el.querySelector('[data-testid="toggle-checkin-btn"]') as HTMLButtonElement;
    expect(toggleBtn.getAttribute('aria-expanded')).toBe('false');
    toggleBtn.click();
    fixture.detectChanges();

    expect(toggleBtn.getAttribute('aria-expanded')).toBe('true');
    expect(el.querySelector('[data-testid="finalize-checkin-panel"]')).toBeTruthy();

    (el.querySelector('[data-testid="time-sufficiency-TOO_SHORT"]') as HTMLButtonElement).click();
    (el.querySelector('[data-testid="difficulty-option-5"]') as HTMLButtonElement).click();
    (el.querySelector('[data-testid="focus-option-2"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="difficulty-meaning-badge"]')?.textContent?.trim()).toBe(
      '5 · Rất khó'
    );
    expect(el.querySelector('[data-testid="focus-meaning-badge"]')?.textContent?.trim()).toBe(
      '2 · Hơi xao nhãng'
    );
    expect(el.querySelector('[data-testid="checkin-summary-text"]')?.textContent?.trim()).toBe(
      'Quá ngắn · Độ khó 5/5 · Tập trung 2/5'
    );
  });

  it('phát đúng payload FinalizeSessionRequest khi submit', () => {
    const emitted: FinalizeSessionRequest[] = [];
    component.submitFinalize.subscribe((payload) => emitted.push(payload));

    const el = fixture.nativeElement as HTMLElement;
    setTakeaway(VALID_TAKEAWAY);
    (el.querySelector('[data-testid="confidence-option-3"]') as HTMLButtonElement).click();
    (el.querySelector('[data-testid="toggle-checkin-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    (el.querySelector('[data-testid="time-sufficiency-TOO_LONG"]') as HTMLButtonElement).click();
    (el.querySelector('[data-testid="difficulty-option-4"]') as HTMLButtonElement).click();
    (el.querySelector('[data-testid="focus-option-5"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    (el.querySelector('[data-testid="submit-finalize-btn"]') as HTMLButtonElement).click();

    expect(emitted).toEqual([
      {
        early_stop: false,
        completed_task_ids: ['task-1', 'task-2'],
        takeaway: VALID_TAKEAWAY,
        self_confidence: 3,
        actual_minutes: 25,
        checkin_time_sufficiency: 'TOO_LONG',
        checkin_perceived_difficulty: 4,
        checkin_focus_level: 5,
      },
    ]);
  });

  it('hỏi xác nhận hủy thay đổi khi đóng hộp thoại lúc đã nhập takeaway', async () => {
    const appConfirm = TestBed.inject(AppConfirmService);
    const confirmSpy = vi.spyOn(appConfirm, 'confirmDiscardUnsaved');
    const closeSpy = vi.fn();
    component.closeModal.subscribe(closeSpy);

    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('[data-testid="finalize-cancel-btn"]') as HTMLButtonElement).click();
    await Promise.resolve();
    expect(confirmSpy).not.toHaveBeenCalled();
    expect(closeSpy).toHaveBeenCalledTimes(1);

    setTakeaway('Ghi chú chưa lưu');
    confirmSpy.mockResolvedValueOnce(false);
    (el.querySelector('[data-testid="finalize-cancel-btn"]') as HTMLButtonElement).click();
    await Promise.resolve();
    expect(confirmSpy).toHaveBeenCalledTimes(1);
    expect(closeSpy).toHaveBeenCalledTimes(1);

    confirmSpy.mockResolvedValueOnce(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    await Promise.resolve();
    expect(confirmSpy).toHaveBeenCalledTimes(2);
    expect(closeSpy).toHaveBeenCalledTimes(2);
  });

  it('hỗ trợ roving tabindex và điều hướng bàn phím di chuyển focus cho các nhóm radio', () => {
    const el = fixture.nativeElement as HTMLElement;
    const confidenceGroup = el.querySelector(
      '[role="radiogroup"][aria-label="Mức độ tự tin nắm bài"]'
    ) as HTMLElement;
    const confidence4 = el.querySelector('[data-testid="confidence-option-4"]') as HTMLButtonElement;
    const confidence5 = el.querySelector('[data-testid="confidence-option-5"]') as HTMLButtonElement;
    const confidence1 = el.querySelector('[data-testid="confidence-option-1"]') as HTMLButtonElement;

    expect(confidence4.getAttribute('tabindex')).toBe('0');
    expect(confidence5.getAttribute('tabindex')).toBe('-1');
    expect(confidence1.getAttribute('tabindex')).toBe('-1');

    confidence4.focus();
    confidenceGroup.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true })
    );
    fixture.detectChanges();

    expect(component.selfConfidence()).toBe(5);
    expect(confidence5.getAttribute('tabindex')).toBe('0');
    expect(confidence4.getAttribute('tabindex')).toBe('-1');
    expect(document.activeElement).toBe(confidence5);

    (el.querySelector('[data-testid="toggle-checkin-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    const timeGroup = el.querySelector(
      '[role="radiogroup"][aria-label="Thời lượng phiên học"]'
    ) as HTMLElement;
    const justRight = el.querySelector(
      '[data-testid="time-sufficiency-JUST_RIGHT"]'
    ) as HTMLButtonElement;
    const tooLong = el.querySelector(
      '[data-testid="time-sufficiency-TOO_LONG"]'
    ) as HTMLButtonElement;

    expect(justRight.getAttribute('tabindex')).toBe('0');
    expect(tooLong.getAttribute('tabindex')).toBe('-1');

    justRight.focus();
    timeGroup.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
    fixture.detectChanges();

    expect(component.checkinTimeSufficiency()).toBe('TOO_LONG');
    expect(tooLong.getAttribute('tabindex')).toBe('0');
    expect(document.activeElement).toBe(tooLong);
  });

  it('liên kết aria-describedby tới thông báo lỗi takeaway và khóa đóng hộp thoại khi đang gửi', async () => {
    const closeSpy = vi.fn();
    component.closeModal.subscribe(closeSpy);
    const el = fixture.nativeElement as HTMLElement;
    const textarea = el.querySelector('#finalize-takeaway-input') as HTMLTextAreaElement;

    setTakeaway('aaaaaaa bbbbbbb ccccccc ddddddd eeeeeee fffffff');
    expect(textarea.getAttribute('aria-invalid')).toBe('true');
    expect(textarea.getAttribute('aria-describedby')).toBe(
      'finalize-takeaway-hint finalize-takeaway-error'
    );
    expect(el.querySelector('#finalize-takeaway-error')).toBeTruthy();

    fixture.componentRef.setInput('isSubmitting', true);
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="ff-dialog-close-btn"]')).toBeNull();
    const cancelBtn = el.querySelector('[data-testid="finalize-cancel-btn"]') as HTMLButtonElement;
    expect(cancelBtn.disabled).toBe(true);

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    await Promise.resolve();
    expect(closeSpy).not.toHaveBeenCalled();
  });
});

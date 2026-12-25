import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { ScheduleAdaptationDialogComponent } from './schedule-adaptation-dialog.component';
import {
  PauseRoadmapSubmitPayload,
  ResumeRoadmapSubmitPayload,
  RoadmapResponse,
  ScheduleApiError,
} from '../../../models/schedule.model';
import { addDaysToIsoDateUtc, formatIsoDateInTimeZone } from '@shared/utils/date-time';

describe('ScheduleAdaptationDialogComponent', () => {
  let component: ScheduleAdaptationDialogComponent;
  let fixture: ComponentFixture<ScheduleAdaptationDialogComponent>;

  const today = formatIsoDateInTimeZone(new Date());
  const yesterday = addDaysToIsoDateUtc(today, -1);
  const nextWeek = addDaysToIsoDateUtc(today, 7);

  const activeRoadmap: RoadmapResponse = {
    id: 'rm-active-1',
    user_id: 'u-1',
    goal_id: 'g-1',
    title: 'Lộ trình FastAPI Production',
    status: 'ACTIVE',
    weekly_reschedule_budget: 3,
    weekly_reschedule_used: 0,
    weekly_reschedule_remaining: 3,
    is_dormant: false,
    idle_days: 0,
    reset_ritual_count: 0,
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-18T00:00:00Z',
  };

  const pausedRoadmap: RoadmapResponse = {
    id: 'rm-paused-1',
    user_id: 'u-1',
    goal_id: 'g-2',
    title: 'Lộ trình IELTS 7.5',
    status: 'PAUSED',
    weekly_reschedule_budget: 3,
    weekly_reschedule_used: 0,
    weekly_reschedule_remaining: 3,
    is_dormant: false,
    idle_days: 0,
    reset_ritual_count: 0,
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-18T00:00:00Z',
  };

  const softOverflowErr: ScheduleApiError = {
    code: 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED',
    message: 'Phát sinh cảnh báo Soft Overflow (≤ 30 phút ở phiên cuối ngày).',
    violations: [],
    isOffline: false,
    overflowMinutes: 20,
    softOverflowWarnings: [
      {
        task_index: 0,
        task_title: 'Ôn tập Dependency Injection',
        scheduled_date: nextWeek,
        overflow_minutes: 20,
        message: 'Vượt cuối khung giờ Mode B 20 phút.',
      },
    ],
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ScheduleAdaptationDialogComponent],
      providers: [provideNoopAnimations()],
    }).compileComponents();

    fixture = TestBed.createComponent(ScheduleAdaptationDialogComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('visible', true);
    fixture.componentRef.setInput('activeRoadmaps', [activeRoadmap]);
    fixture.componentRef.setInput('pausedRoadmaps', [pausedRoadmap]);
    fixture.detectChanges();
  });

  it('hiển thị modal dialog với [role="dialog"] và không render .p-drawer', () => {
    const el = fixture.nativeElement as HTMLElement;
    const dialogHost = el.querySelector('[data-testid="schedule-adaptation-dialog"]');
    expect(dialogHost).toBeTruthy();
    expect(el.querySelector('[role="dialog"]')).toBeTruthy();
    expect(el.querySelector('.p-drawer')).toBeNull();
    expect(document.querySelector('.p-drawer')).toBeNull();

    const closeBtn = el.querySelector(
      '[data-testid="adaptation-dialog-close-btn"]'
    ) as HTMLButtonElement;
    expect(closeBtn).toBeTruthy();
  });

  it('kiểm tra validate ngày Pause: chặn pauseStartDate < today và pauseEndDate < pauseStartDate', () => {
    const pauseSpy = vi.fn();
    component.pauseRoadmap.subscribe(pauseSpy);

    // Case 1: pauseStartDate in the past
    component.onPauseStartDateChange(yesterday);
    fixture.detectChanges();

    expect(component.pauseDateValidationError()).toContain('từ hôm nay trở đi');
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="pause-date-validation-error"]')).toBeTruthy();
    const submitBtn = el.querySelector(
      '[data-testid="adaptation-pause-submit-btn"]'
    ) as HTMLButtonElement;
    expect(submitBtn.disabled).toBe(true);

    component.onSubmitPause();
    expect(pauseSpy).not.toHaveBeenCalled();

    // Case 2: pauseEndDate < pauseStartDate
    component.onPauseStartDateChange(nextWeek);
    component.onPauseEndDateChange(today);
    fixture.detectChanges();

    expect(component.pauseDateValidationError()).toContain('không được sớm hơn');
    expect(submitBtn.disabled).toBe(true);

    // Case 3: valid dates
    component.onPauseStartDateChange(today);
    component.onPauseEndDateChange(nextWeek);
    component.onPauseReasonChange('Thi cuối kỳ');
    fixture.detectChanges();

    expect(component.pauseDateValidationError()).toBeNull();
    expect(submitBtn.disabled).toBe(false);

    submitBtn.click();
    expect(pauseSpy).toHaveBeenCalledWith({
      roadmapId: 'rm-active-1',
      request: {
        pause_start_date: today,
        pause_end_date: nextWeek,
        reason: 'Thi cuối kỳ',
        confirm_soft_overflow: false,
      },
    } satisfies PauseRoadmapSubmitPayload);
  });

  it('hỗ trợ xác nhận 2 bước Soft Overflow cho thao tác Pause và phát confirm_soft_overflow: true', () => {
    const pauseSpy = vi.fn();
    component.pauseRoadmap.subscribe(pauseSpy);

    component.onPauseStartDateChange(today);
    component.onPauseEndDateChange(nextWeek);
    component.onPauseReasonChange('Công tác');
    component.onSubmitPause();

    expect(pauseSpy).toHaveBeenCalledTimes(1);
    expect(pauseSpy.mock.calls[0][0].request.confirm_soft_overflow).toBe(false);

    // Simulate backend 409 SOFT_OVERFLOW_CONFIRMATION_REQUIRED
    fixture.componentRef.setInput('error', softOverflowErr);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const panel = el.querySelector('[data-testid="domino-soft-overflow-panel"]');
    expect(panel).toBeTruthy();
    expect(panel?.textContent).toContain('Ôn tập Dependency Injection');
    expect(panel?.textContent).toContain('+20 phút');

    const confirmBtn = el.querySelector(
      '[data-testid="domino-soft-overflow-confirm-btn"]'
    ) as HTMLButtonElement;
    expect(confirmBtn.disabled).toBe(true);

    // Check mandatory checkbox
    const checkbox = el.querySelector(
      '[data-testid="domino-soft-overflow-confirm-checkbox"]'
    ) as HTMLInputElement;
    checkbox.click();
    fixture.detectChanges();

    expect(component.softOverflowConfirmed()).toBe(true);
    expect(confirmBtn.disabled).toBe(false);

    confirmBtn.click();
    expect(pauseSpy).toHaveBeenCalledTimes(2);
    expect(pauseSpy).toHaveBeenLastCalledWith({
      roadmapId: 'rm-active-1',
      request: {
        pause_start_date: today,
        pause_end_date: nextWeek,
        reason: 'Công tác',
        confirm_soft_overflow: true,
      },
    } satisfies PauseRoadmapSubmitPayload);
  });

  it('hỗ trợ xác nhận 2 bước Soft Overflow cho thao tác Resume và phát confirm_soft_overflow: true', () => {
    const resumeSpy = vi.fn();
    component.resumeRoadmap.subscribe(resumeSpy);

    const el = fixture.nativeElement as HTMLElement;
    const resumeBtn = el.querySelector(
      '[data-testid="resume-roadmap-btn-rm-paused-1"]'
    ) as HTMLButtonElement;
    resumeBtn.click();

    expect(resumeSpy).toHaveBeenCalledWith({
      roadmapId: 'rm-paused-1',
      request: { confirm_soft_overflow: false },
    } satisfies ResumeRoadmapSubmitPayload);

    // Backend responds 409 Soft Overflow
    fixture.componentRef.setInput('error', softOverflowErr);
    fixture.detectChanges();

    const confirmBtn = el.querySelector(
      '[data-testid="domino-soft-overflow-confirm-btn"]'
    ) as HTMLButtonElement;
    expect(confirmBtn.disabled).toBe(true);

    const checkbox = el.querySelector(
      '[data-testid="domino-soft-overflow-confirm-checkbox"]'
    ) as HTMLInputElement;
    checkbox.click();
    fixture.detectChanges();

    expect(confirmBtn.disabled).toBe(false);
    confirmBtn.click();

    expect(resumeSpy).toHaveBeenLastCalledWith({
      roadmapId: 'rm-paused-1',
      request: { confirm_soft_overflow: true },
    } satisfies ResumeRoadmapSubmitPayload);
  });

  it('reset checkbox và trạng thái pending khi thay đổi input hoặc đóng dialog', () => {
    const clearErrorSpy = vi.fn();
    component.clearError.subscribe(clearErrorSpy);

    component.onSubmitPause();
    fixture.componentRef.setInput('error', softOverflowErr);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="domino-soft-overflow-panel"]')).toBeTruthy();

    component.softOverflowConfirmed.set(true);
    expect(component.pendingDominoAction()).not.toBeNull();

    // Changing Pause input resets pending state, emits clearError, and hides stale Soft Overflow panel
    component.onPauseEndDateChange(addDaysToIsoDateUtc(today, 10));
    fixture.detectChanges();

    expect(component.softOverflowConfirmed()).toBe(false);
    expect(component.pendingDominoAction()).toBeNull();
    expect(clearErrorSpy).toHaveBeenCalledTimes(1);
    expect(el.querySelector('[data-testid="domino-soft-overflow-panel"]')).toBeNull();
    expect(el.querySelector('[data-testid="domino-soft-overflow-confirm-btn"]')).toBeNull();
    expect(el.querySelector('[data-testid="adaptation-dialog-error"]')).toBeNull();

    // Non-Soft-Overflow errors still display properly even when pendingDominoAction is null
    fixture.componentRef.setInput('error', {
      code: 'ACTIVE_STUDY_SESSION_BLOCKS_PAUSE',
      message: 'Đang có phiên học diễn ra nên không thể tạm dừng.',
      violations: [],
      isOffline: false,
    } satisfies ScheduleApiError);
    fixture.detectChanges();

    const genericError = el.querySelector('[data-testid="adaptation-dialog-error"]');
    expect(genericError).toBeTruthy();
    expect(genericError?.textContent).toContain('Đang có phiên học diễn ra nên không thể tạm dừng.');
    expect(genericError?.textContent).not.toContain('ACTIVE_STUDY_SESSION_BLOCKS_PAUSE');
    expect(el.querySelector('[data-testid="domino-soft-overflow-panel"]')).toBeNull();

    // Closing dialog resets both
    component.onClickResume('rm-paused-1');
    component.softOverflowConfirmed.set(true);
    fixture.componentRef.setInput('visible', false);
    fixture.detectChanges();
    expect(component.softOverflowConfirmed()).toBe(false);
    expect(component.pendingDominoAction()).toBeNull();
  });

  it('chuyển đổi 3 tab Tối ưu & Quá hạn / Tạm dừng / Lịch sử và đồng bộ roadmap selector chung', () => {
    const el = fixture.nativeElement as HTMLElement;
    const optimizeTab = el.querySelector('[data-testid="adaptation-tab-optimize"]') as HTMLButtonElement;
    const pauseTab = el.querySelector('[data-testid="adaptation-tab-pause"]') as HTMLButtonElement;
    const historyTab = el.querySelector('[data-testid="adaptation-tab-history"]') as HTMLButtonElement;

    expect(optimizeTab).toBeTruthy();
    expect(pauseTab).toBeTruthy();
    expect(historyTab).toBeTruthy();

    // Switch to optimize tab
    optimizeTab.click();
    fixture.detectChanges();
    expect(el.querySelector('[data-testid="adaptation-reoptimize-btn"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="adaptation-batch-backlog-btn"]')).toBeTruthy();

    // Unified roadmap selector updates both selectedActiveRoadmapId and pauseRoadmapId
    component.onSelectedRoadmapChange('rm-active-1');
    expect(component.selectedActiveRoadmapId()).toBe('rm-active-1');
    expect(component.pauseRoadmapId()).toBe('rm-active-1');

    // Switch to history tab
    historyTab.click();
    fixture.detectChanges();
    expect(el.textContent).toContain('Chưa có bản ghi điều chỉnh lịch nào.');
  });

  it('tính ngày bắt đầu tạm dừng mặc định theo múi giờ hồ sơ (2026-12-19T19:30:00Z -> 2026-12-20 ở Asia/Ho_Chi_Minh)', () => {
    vi.useFakeTimers();
    try {
      vi.setSystemTime(new Date('2026-12-19T19:30:00Z'));
      const pauseSpy = vi.fn();
      component.pauseRoadmap.subscribe(pauseSpy);

      fixture.componentRef.setInput('visible', false);
      fixture.detectChanges();
      fixture.componentRef.setInput('userTimezone', 'Asia/Ho_Chi_Minh');
      fixture.componentRef.setInput('visible', true);
      fixture.detectChanges();

      expect(component.todayIso()).toBe('2026-12-20');
      expect(component.pauseStartDate()).toBe('2026-12-20');
      expect(component.pauseEndDate()).toBe('2026-12-27');

      component.onSubmitPause();
      expect(pauseSpy).toHaveBeenCalledWith({
        roadmapId: 'rm-active-1',
        request: {
          pause_start_date: '2026-12-20',
          pause_end_date: '2026-12-27',
          reason: null,
          confirm_soft_overflow: false,
        },
      } satisfies PauseRoadmapSubmitPayload);
    } finally {
      vi.useRealTimers();
    }
  });

  it('gửi lý do trễ đã chọn và cho phép bỏ chọn', () => {
    fixture.componentRef.setInput('overdueRoadmapCounts', { [activeRoadmap.id]: 2 });
    component.activeTab.set('optimize');
    fixture.detectChanges();
    const sent: unknown[] = [];
    component.overdueRevise.subscribe((payload) => sent.push(payload));
    const query = (selector: string) =>
      (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(selector);
    const submit = () =>
      Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('button'))
        .find((button) => button.textContent?.includes('1 lượt AI'))
        ?.click();

    query('[data-testid="disruption-LOW_ENERGY"]')?.click();
    submit();
    query('[data-testid="disruption-LOW_ENERGY"]')?.click();
    submit();

    expect(sent).toEqual([
      { roadmapId: activeRoadmap.id, disruptionCategory: 'LOW_ENERGY' },
      { roadmapId: activeRoadmap.id, disruptionCategory: null },
    ]);
  });
});

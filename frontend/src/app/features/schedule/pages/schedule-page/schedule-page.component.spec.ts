import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter, Router } from '@angular/router';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { ConfirmationService, MessageService } from 'primeng/api';
import { vi } from 'vitest';
import { SchedulePageComponent } from './schedule-page.component';
import { ScheduleStore } from '../../data/schedule.store';
import { getLocalMondayIso } from '../../models/schedule.model';

describe('SchedulePageComponent', () => {
  let component: SchedulePageComponent;
  let fixture: ComponentFixture<SchedulePageComponent>;
  let httpMock: HttpTestingController;
  let router: Router;
  let store: ScheduleStore;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SchedulePageComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideNoopAnimations(),
        ConfirmationService,
        MessageService,
      ],
    }).compileComponents();

    store = TestBed.inject(ScheduleStore);
    store.reset();

    fixture = TestBed.createComponent(SchedulePageComponent);
    component = fixture.componentInstance;
    httpMock = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
  });

  afterEach(() => {
    httpMock.verify();
  });

  function flushInitialLoad(items: unknown[] = []) {
    fixture.detectChanges();
    httpMock.expectOne('/api/v1/account/calendar/status').flush({
      connected: false,
      provider: 'GOOGLE',
      sync_status: 'REVOKED',
    });
    httpMock.expectOne('/api/v1/roadmaps').flush([
      {
        id: 'rm-1',
        user_id: 'u-1',
        goal_id: 'g-1',
        title: 'Lộ trình Python',
        status: 'ACTIVE',
        weekly_reschedule_budget: 3,
        weekly_reschedule_used: 1,
        weekly_reschedule_remaining: 2,
        created_at: '2026-11-18T00:00:00Z',
        updated_at: '2026-11-18T00:00:00Z',
      },
      {
        id: 'rm-paused',
        user_id: 'u-1',
        goal_id: 'g-2',
        title: 'Lộ trình IELTS',
        status: 'PAUSED',
        weekly_reschedule_budget: 3,
        weekly_reschedule_used: 0,
        weekly_reschedule_remaining: 3,
        created_at: '2026-11-10T00:00:00Z',
        updated_at: '2026-11-15T00:00:00Z',
      },
    ]);
    const monday = getLocalMondayIso(0);
    httpMock.expectOne(`/api/v1/tasks/schedule/week?week_start=${monday}`).flush({
      week_start: monday,
      week_end: monday,
      items,
      availability_mode: 'MODE_B',
      availability_windows: [],
      external_busy_blocks: [],
    });
    fixture.detectChanges();
  }

  it('hiển thị empty state chuẩn Architectural Focus kèm CTA tới /roadmaps và /tasks khi tuần trống', () => {
    flushInitialLoad([]);
    const el = fixture.nativeElement as HTMLElement;
    const emptyState = el.querySelector('[data-testid="schedule-empty-state"]');
    expect(emptyState).toBeTruthy();
    expect(el.textContent).toContain('Thời khóa biểu');
    expect(emptyState?.querySelector('a[href="/roadmaps"]')).toBeTruthy();
    expect(emptyState?.querySelector('a[href="/tasks"]')).toBeTruthy();
  });

  it('lọc thời khóa biểu theo chip Roadmap và chuyển đổi chế độ Tuần / Ngày / Danh sách', () => {
    flushInitialLoad([]);
    const monday = getLocalMondayIso(0);

    component.selectRoadmapFilter('rm-1');
    const req = httpMock.expectOne(
      `/api/v1/tasks/schedule/week?week_start=${monday}&roadmap_id=rm-1`
    );
    expect(req.request.method).toBe('GET');
    req.flush({ week_start: monday, week_end: monday, items: [] });

    component.setViewMode('day');
    expect(store.viewMode()).toBe('day');
    component.setViewMode('list');
    expect(store.viewMode()).toBe('list');
  });

  it('mở Adaptation Dialog tải schedule-changes, gọi reoptimize-schedule và điều hướng sang /roadmaps/{id}', () => {
    flushInitialLoad([]);
    const navSpy = vi.spyOn(router, 'navigate').mockResolvedValue(true);

    component.openAdaptationDialog();
    // Overdue sessions of earlier weeks count too, not only the week on screen.
    httpMock.expectOne('/api/v1/tasks?overdue_only=true').flush([
      { id: 't-1', roadmap_id: 'rm-1' },
      { id: 't-2', roadmap_id: 'rm-1' },
    ]);
    expect(component.store.recoverableRoadmapCounts()['rm-1']).toBe(2);
    httpMock.expectOne('/api/v1/planning/schedule-changes?limit=30').flush({
      items: [],
      active_pauses: [],
    });
    expect(component.isAdaptationDialogOpen()).toBe(true);

    component.onReoptimizeRoadmap('rm-1');
    const req = httpMock.expectOne('/api/v1/roadmaps/rm-1/reoptimize-schedule');
    expect(req.request.method).toBe('POST');
    req.flush({
      id: 'prop-1',
      roadmap_id: 'rm-1',
      user_id: 'u-1',
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      scheduled_tasks_count: 2,
      unscheduled_tasks_count: 0,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL',
      created_at: '2026-11-18T00:00:00Z',
      updated_at: '2026-11-18T00:00:00Z',
    });

    expect(component.isAdaptationDialogOpen()).toBe(false);
    expect(navSpy).toHaveBeenCalledWith(['/roadmaps', 'rm-1'], { queryParams: { view: 'draft' } });
  });

  it('mở Sync Dialog tải trạng thái WebCal và xóa URL WebCal một lần khi đóng dialog (NFR-SEC-004)', () => {
    flushInitialLoad([]);

    component.openSyncDialog();
    httpMock.expectOne('/api/v1/account/calendar/webcal').flush({
      has_active_token: false,
      is_active: false,
    });
    expect(component.isSyncDialogOpen()).toBe(true);

    component.confirmRotateWebcal();
    httpMock.expectOne('/api/v1/account/calendar/webcal/rotate').flush({
      webcal_url: 'webcal://example.com/feeds/secret-token.ics',
      feed_url: 'https://example.com/feeds/secret-token.ics',
      rotated_at: '2026-11-18T10:00:00Z',
    });
    expect(store.revealedWebcalUrl()).toContain('secret-token.ics');

    component.onSyncDialogVisibleChange(false);
    expect(store.revealedWebcalUrl()).toBeNull();
  });

  it('xử lý kết nối Google Calendar với return_to = /schedule', () => {
    flushInitialLoad([]);
    const connectSpy = vi
      .spyOn(component.calendarService, 'connectGoogleCalendar')
      .mockImplementation(() => {});
    component.connectGoogleCalendar();
    expect(connectSpy).toHaveBeenCalledWith('/schedule');
  });

  it('onPauseRoadmap() và onResumeRoadmap() truyền confirm_soft_overflow và hiển thị cảnh báo hành động khi deadline_exceeded và toast warn khi protected_blocks_shifted_count > 0', () => {
    flushInitialLoad([]);
    const messageService = TestBed.inject(MessageService);
    const addSpy = vi.spyOn(messageService, 'add');
    const monday = getLocalMondayIso(0);

    component.onPauseRoadmap({
      roadmapId: 'rm-1',
      request: {
        pause_start_date: '2026-11-20',
        pause_end_date: '2026-11-27',
        reason: 'Thi cuối kỳ',
        confirm_soft_overflow: true,
      },
    });

    const pauseReq = httpMock.expectOne('/api/v1/roadmaps/rm-1/pause');
    expect(pauseReq.request.body).toEqual({
      pause_start_date: '2026-11-20',
      pause_end_date: '2026-11-27',
      reason: 'Thi cuối kỳ',
      confirm_soft_overflow: true,
    });
    pauseReq.flush({
      id: 'rm-1',
      user_id: 'u-1',
      goal_id: 'g-1',
      title: 'Lộ trình Python',
      status: 'PAUSED',
      target_date: '2026-12-10',
      weekly_reschedule_budget: 3,
      weekly_reschedule_used: 1,
      weekly_reschedule_remaining: 2,
      created_at: '2026-11-18T00:00:00Z',
      updated_at: '2026-11-20T00:00:00Z',
      domino_shift_summary: {
        mode: 'PAUSE',
        affected_tasks_count: 4,
        affected_blocks_count: 5,
        available_days_shifted: 6,
        total_shifted_minutes: 240,
        projected_end_date: '2026-12-18',
        deadline_exceeded: true,
        deadline_overrun_days: 8,
        remaining_minutes_after_target: 240,
        protected_blocks_shifted_count: 2,
        soft_overflow_applied: true,
      },
    });

    httpMock.expectOne(`/api/v1/tasks/schedule/week?week_start=${monday}`).flush({
      week_start: monday,
      week_end: monday,
      items: [],
    });
    httpMock.expectOne('/api/v1/planning/schedule-changes?limit=30').flush({
      items: [],
      active_pauses: [],
    });

    // Deadline overrun is rendered ONLY via ff-domino-outcome-notice banner (no simultaneous success/warn toasts).
    expect(addSpy).not.toHaveBeenCalled();
    expect(component.dominoOverrun()).toEqual({
      roadmapId: 'rm-1',
      roadmapTitle: 'Lộ trình Python',
      projectedEndDate: '2026-12-18',
      targetDate: '2026-12-10',
      overrunDays: 8,
      minutesAfterTarget: 240,
    });

    addSpy.mockClear();
    component.onResumeRoadmap({
      roadmapId: 'rm-paused',
      request: { confirm_soft_overflow: false },
    });

    const resumeReq = httpMock.expectOne('/api/v1/roadmaps/rm-paused/resume');
    expect(resumeReq.request.body).toEqual({ confirm_soft_overflow: false });
    resumeReq.flush({
      id: 'rm-paused',
      user_id: 'u-1',
      goal_id: 'g-2',
      title: 'Lộ trình IELTS',
      status: 'ACTIVE',
      weekly_reschedule_budget: 3,
      weekly_reschedule_used: 0,
      weekly_reschedule_remaining: 3,
      created_at: '2026-11-10T00:00:00Z',
      updated_at: '2026-11-20T00:00:00Z',
      domino_shift_summary: {
        mode: 'EARLY_RESUME',
        affected_tasks_count: 3,
        affected_blocks_count: 3,
        available_days_shifted: 2,
        total_shifted_minutes: 180,
        projected_end_date: '2026-12-01',
        deadline_exceeded: false,
        protected_blocks_shifted_count: 0,
        soft_overflow_applied: false,
      },
    });

    httpMock.expectOne(`/api/v1/tasks/schedule/week?week_start=${monday}`).flush({
      week_start: monday,
      week_end: monday,
      items: [],
    });
    httpMock.expectOne('/api/v1/planning/schedule-changes?limit=30').flush({
      items: [],
      active_pauses: [],
    });

    expect(addSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        severity: 'success',
        detail: expect.stringContaining('3 nhiệm vụ, không tính vào giới hạn dời lịch'),
      })
    );
    expect(component.dominoOverrun()).toBeNull();
  });

  it('hiển thị tiến độ và tùy chọn lịch trong header', () => {
    const monday = getLocalMondayIso(0);
    flushInitialLoad([
      {
        block_id: 'blk-1',
        roadmap_id: 'rm-1',
        roadmap_title: 'Lộ trình Python',
        roadmap_status: 'ACTIVE',
        official_schedule_id: 'os-1',
        task_id: 'tsk-1',
        sequence_in_task: 1,
        block_type: 'STUDY',
        block_date: monday,
        start_time: `${monday}T09:00:00`,
        end_time: `${monday}T10:00:00`,
        scheduled_duration_minutes: 60,
        block_status: 'COMPLETED',
        sync_status: 'NOT_SYNCED',
        is_protected: false,
        task: {
          id: 'tsk-1',
          roadmap_id: 'rm-1',
          milestone_id: 'ms-1',
          title: 'Task Done',
          estimated_minutes: 60,
          status: 'COMPLETED',
          reschedule_count: 0,
          is_overdue: false,
          is_blocked: false,
          is_stalled: false,
          created_at: `${monday}T00:00:00Z`,
          updated_at: `${monday}T00:00:00Z`,
        },
      },
      {
        block_id: 'blk-2',
        roadmap_id: 'rm-1',
        roadmap_title: 'Lộ trình Python',
        roadmap_status: 'ACTIVE',
        official_schedule_id: 'os-1',
        task_id: 'tsk-2',
        sequence_in_task: 2,
        block_type: 'STUDY',
        block_date: monday,
        start_time: `${monday}T19:00:00`,
        end_time: `${monday}T20:00:00`,
        scheduled_duration_minutes: 60,
        block_status: 'SCHEDULED',
        sync_status: 'NOT_SYNCED',
        is_protected: false,
        task: {
          id: 'tsk-2',
          roadmap_id: 'rm-1',
          milestone_id: 'ms-1',
          title: 'Task Overdue',
          estimated_minutes: 60,
          status: 'TODO',
          reschedule_count: 0,
          is_overdue: true,
          is_blocked: false,
          is_stalled: false,
          created_at: `${monday}T00:00:00Z`,
          updated_at: `${monday}T00:00:00Z`,
        },
      },
    ]);

    const el = fixture.nativeElement as HTMLElement;
    const header = el.querySelector('header');
    expect(header?.textContent).toContain('Thời khóa biểu');
    expect(header?.textContent).toContain('1/2 buổi');
    expect(header?.textContent).toContain('1 quá hạn');
    expect(header?.textContent).toContain('Còn 2/3 lượt dời');
    expect(header?.textContent).toContain('Tùy chọn');
    expect(el.querySelector('[aria-label="Tóm tắt thời khóa biểu"]')).toBeNull();
    expect(el.querySelector('[data-testid="today-week-btn"]')?.textContent?.trim()).toBe('Hôm nay');
    expect(el.querySelector('[data-testid="week-range-label"]')?.textContent).toContain('Tháng');
  });

  it('tự động chuyển sang chế độ Ngày khi màn hình mobile (<768px)', () => {
    const originalMatchMedia = window.matchMedia;
    Object.defineProperty(window, 'matchMedia', {
      configurable: true,
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: query === '(max-width: 767px)',
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    });

    try {
      store.reset();
      flushInitialLoad([]);
      expect(store.viewMode()).toBe('day');
    } finally {
      Object.defineProperty(window, 'matchMedia', {
        configurable: true,
        writable: true,
        value: originalMatchMedia,
      });
    }
  });
});

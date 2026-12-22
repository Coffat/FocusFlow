import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpHeaders, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ScheduleService, parseScheduleApiError } from './schedule.service';
import { WeeklyScheduleResponse } from '../models/schedule.model';

describe('ScheduleService', () => {
  let service: ScheduleService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [ScheduleService, provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(ScheduleService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('getWeeklySchedule() gọi GET /api/v1/tasks/schedule/week kèm week_start và roadmap_id', () => {
    const mockRes: WeeklyScheduleResponse = {
      week_start: '2026-11-16',
      week_end: '2026-11-22',
      items: [],
      availability_mode: 'MODE_B',
      availability_windows: [],
      external_busy_blocks: [],
    };

    let actual: WeeklyScheduleResponse | undefined;
    service.getWeeklySchedule('2026-11-16', 'rm-1').subscribe((res) => (actual = res));

    const req = httpMock.expectOne('/api/v1/tasks/schedule/week?week_start=2026-11-16&roadmap_id=rm-1');
    expect(req.request.method).toBe('GET');
    expect(req.request.withCredentials).toBe(true);
    req.flush(mockRes);

    expect(actual?.availability_mode).toBe('MODE_B');
  });

  it('batchMoveToBacklog() gọi POST /api/v1/tasks/batch-backlog thay vì gọi lẻ từng task', () => {
    service
      .batchMoveToBacklog({ task_ids: ['tsk-1', 'tsk-2'], allow_stalled_commitment: false })
      .subscribe();

    const req = httpMock.expectOne('/api/v1/tasks/batch-backlog');
    expect(req.request.method).toBe('POST');
    expect(req.request.withCredentials).toBe(true);
    expect(req.request.body).toEqual({
      task_ids: ['tsk-1', 'tsk-2'],
      allow_stalled_commitment: false,
    });
    req.flush({ moved_tasks: [], skipped_task_ids: [], skipped_reasons: {} });
  });

  it('pauseRoadmap() và resumeRoadmap() gửi đúng JSON payload chứa confirm_soft_overflow', () => {
    service
      .pauseRoadmap('rm-1', {
        pause_start_date: '2026-11-18',
        pause_end_date: '2026-11-25',
        reason: 'Thi cuối kỳ',
        confirm_soft_overflow: false,
      })
      .subscribe();

    const pauseReq = httpMock.expectOne('/api/v1/roadmaps/rm-1/pause');
    expect(pauseReq.request.method).toBe('POST');
    expect(pauseReq.request.body).toEqual({
      pause_start_date: '2026-11-18',
      pause_end_date: '2026-11-25',
      reason: 'Thi cuối kỳ',
      confirm_soft_overflow: false,
    });
    pauseReq.flush({ id: 'rm-1', status: 'PAUSED' });

    service.resumeRoadmap('rm-1', { confirm_soft_overflow: true }).subscribe();
    const resumeReq = httpMock.expectOne('/api/v1/roadmaps/rm-1/resume');
    expect(resumeReq.request.method).toBe('POST');
    expect(resumeReq.request.body).toEqual({ confirm_soft_overflow: true });
    resumeReq.flush({ id: 'rm-1', status: 'ACTIVE' });
  });

  it('parseScheduleApiError() trích xuất softOverflowWarnings và thông điệp tiếng Việt cho mã lỗi Domino Shift', () => {
    const softErr = new HttpErrorResponse({
      status: 409,
      error: {
        code: 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED',
        overflow_minutes: 25,
        soft_overflow_warnings: [
          {
            task_index: 0,
            task_title: 'Luyện nghe IELTS',
            scheduled_date: '2026-12-01',
            overflow_minutes: 25,
            message: 'Tràn khung giờ tối 25 phút.',
          },
        ],
      },
    });

    const parsedSoft = parseScheduleApiError(softErr);
    expect(parsedSoft.code).toBe('SOFT_OVERFLOW_CONFIRMATION_REQUIRED');
    expect(parsedSoft.overflowMinutes).toBe(25);
    expect(parsedSoft.softOverflowWarnings).toHaveLength(1);
    expect(parsedSoft.softOverflowWarnings?.[0].task_title).toBe('Luyện nghe IELTS');
    expect(parsedSoft.message).toContain('nới thêm ≤ 30 phút');

    const activeSessionErr = new HttpErrorResponse({
      status: 409,
      error: { code: 'ACTIVE_STUDY_SESSION_BLOCKS_PAUSE', message: 'Active session blocks pause' },
    });
    expect(parseScheduleApiError(activeSessionErr).message).toContain('phiên học đang diễn ra');

    const limitErr = new HttpErrorResponse({
      status: 422,
      error: { code: 'ACTIVE_ROADMAP_LIMIT_EXCEEDED' },
    });
    expect(parseScheduleApiError(limitErr).message).toContain('giới hạn');

    const stateErr = new HttpErrorResponse({
      status: 422,
      error: { code: 'INVALID_ROADMAP_STATE_TRANSITION' },
    });
    expect(parseScheduleApiError(stateErr).message).toContain('Trạng thái hiện tại');

    const dateErr = new HttpErrorResponse({
      status: 422,
      error: { code: 'INVALID_PAUSE_DATE_RANGE' },
    });
    expect(parseScheduleApiError(dateErr).message).toContain('Khoảng ngày tạm dừng');

    const headerErr = new HttpErrorResponse({
      status: 409,
      headers: new HttpHeaders({ 'X-Correlation-ID': 'cid-sched-409' }),
      error: {
        code: 'VALIDATION_OVERLOAD',
        details: {
          violations: [{ message: 'Vượt quá khung giờ học thứ Ba.' }],
          calendar_conflicts: [{ summary: 'Họp Sprint Planning' }],
        },
      },
    });
    const parsedHeader = parseScheduleApiError(headerErr);
    expect(parsedHeader.correlationId).toBe('cid-sched-409');
    expect(parsedHeader.violations).toEqual([
      'Vượt quá khung giờ học thứ Ba.',
      'Xung đột lịch ngoài: Họp Sprint Planning',
    ]);

    const timeoutErr = new Error('Timeout has occurred');
    timeoutErr.name = 'TimeoutError';
    const parsedTimeout = parseScheduleApiError(timeoutErr);
    expect(parsedTimeout.status).toBe(504);
    expect(parsedTimeout.code).toBe('REQUEST_TIMEOUT');
    expect(parsedTimeout.isTimeout).toBe(true);
    expect(parsedTimeout.isOffline).toBe(false);
  });

  it('reoptimizeRoadmapSchedule(), triggerOverdueReviseJob(), getScheduleChanges() gọi đúng endpoint', () => {
    service.reoptimizeRoadmapSchedule('rm-1').subscribe();
    const reoptReq = httpMock.expectOne('/api/v1/roadmaps/rm-1/reoptimize-schedule');
    expect(reoptReq.request.method).toBe('POST');
    reoptReq.flush({ id: 'prop-1', status: 'DRAFT' });

    service.triggerOverdueReviseJob('rm-1', 'LOW_ENERGY').subscribe();
    const overdueReq = httpMock.expectOne('/api/v1/roadmaps/rm-1/overdue-revise-jobs');
    expect(overdueReq.request.method).toBe('POST');
    expect(overdueReq.request.body).toEqual({ disruption_category: 'LOW_ENERGY' });
    expect(overdueReq.request.headers.get('Idempotency-Key')).toBeTruthy();
    overdueReq.flush({ job_id: 'job-1', status: 'PENDING' });

    service.getScheduleChanges('rm-1', 30).subscribe();
    const changesReq = httpMock.expectOne('/api/v1/planning/schedule-changes?limit=30&roadmap_id=rm-1');
    expect(changesReq.request.method).toBe('GET');
    changesReq.flush({ items: [], active_pauses: [] });
  });

  it('WebCal, Export .ics và startMvsSession gọi đúng endpoint và responseType', () => {
    service.getWebcalStatus().subscribe();
    httpMock.expectOne('/api/v1/account/calendar/webcal').flush({
      has_active_token: false,
      is_active: false,
    });

    service.rotateWebcalToken().subscribe();
    const rotReq = httpMock.expectOne('/api/v1/account/calendar/webcal/rotate');
    expect(rotReq.request.method).toBe('POST');
    rotReq.flush({
      webcal_url: 'webcal://example.com/feeds/secret.ics',
      feed_url: 'https://example.com/feeds/secret.ics',
      rotated_at: '2026-11-18T10:00:00Z',
    });

    service.revokeWebcalToken().subscribe();
    const revReq = httpMock.expectOne('/api/v1/account/calendar/webcal');
    expect(revReq.request.method).toBe('DELETE');
    revReq.flush({ revoked: true, is_active: false });

    service.exportCalendarIcs().subscribe();
    const icsReq = httpMock.expectOne('/api/v1/account/calendar/export.ics');
    expect(icsReq.request.method).toBe('GET');
    expect(icsReq.request.responseType).toBe('blob');
    icsReq.flush(new Blob(['BEGIN:VCALENDAR'], { type: 'text/calendar' }));

    service.startMvsSession('tsk-1', 15).subscribe();
    const mvsReq = httpMock.expectOne('/api/v1/sessions/start');
    expect(mvsReq.request.method).toBe('POST');
    expect(mvsReq.request.body).toEqual({
      task_ids: ['tsk-1'],
      session_mode: 'MVS',
      planned_minutes: 15,
    });
    mvsReq.flush({ id: 'sess-1', session_mode: 'MVS' });
  });
});

import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpHeaders, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { AnalyticsService, parseAnalyticsApiError } from './analytics.service';

describe('AnalyticsService', () => {
  let service: AnalyticsService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [AnalyticsService, provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(AnalyticsService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('gọi getSummary() và getWeekly() kèm roadmap_id và withCredentials: true', () => {
    let summaryResult: number | undefined;
    service.getSummary('rm-1').subscribe((res) => {
      summaryResult = res.weekly_recovered_learning_sessions;
    });

    const sumReq = httpMock.expectOne('/api/v1/analytics/summary?roadmap_id=rm-1');
    expect(sumReq.request.method).toBe('GET');
    expect(sumReq.request.withCredentials).toBe(true);
    sumReq.flush({
      total_focused_hours: 14.5,
      weekly_study_hours: 6.5,
      task_completion_rate: 92,
      plan_adherence_rate: 85,
      weekly_recovered_learning_sessions: 3,
      completed_tasks_count: 11,
      total_tasks_count: 12,
      active_streak_days: 5,
      average_focus_score: 84,
      daily_metrics: [],
    });

    let weeklyCheckinCount: number | undefined;
    service.getWeekly('2026-11-16', 'rm-1').subscribe((res) => {
      weeklyCheckinCount = res.checkin_summary?.checkin_count;
    });

    const wkReq = httpMock.expectOne(
      '/api/v1/analytics/weekly?week_start=2026-11-16&roadmap_id=rm-1'
    );
    expect(wkReq.request.method).toBe('GET');
    expect(wkReq.request.withCredentials).toBe(true);
    wkReq.flush({
      week_start: '2026-11-16',
      week_end: '2026-11-22',
      total_focused_hours: 6.5,
      completed_sessions_count: 5,
      completed_tasks_count: 4,
      total_scheduled_tasks_count: 5,
      task_completion_rate: 80,
      plan_adherence_rate: 85,
      weekly_recovered_learning_sessions: 3,
      daily_breakdown: [],
      checkin_summary: {
        checkin_count: 4,
        avg_focus_level: 4.2,
        avg_perceived_difficulty: 3.0,
        time_sufficiency_counts: { JUST_RIGHT: 3, TOO_SHORT: 1 },
      },
    });

    expect(summaryResult).toBe(3);
    expect(weeklyCheckinCount).toBe(4);
  });

  it('gọi đầy đủ evidence-timeline, concept-masteries, proofs, weekly-reviews và schedule-changes', () => {
    service.getEvidenceTimeline({ roadmapId: 'rm-1', limit: 20, offset: 20 }).subscribe();
    const evReq = httpMock.expectOne(
      '/api/v1/analytics/evidence-timeline?limit=20&offset=20&roadmap_id=rm-1'
    );
    expect(evReq.request.withCredentials).toBe(true);
    evReq.flush({ items: [], total: 0 });

    service.getConceptMasteries('rm-1').subscribe();
    const cmReq = httpMock.expectOne('/api/v1/account/concept-masteries?roadmap_id=rm-1');
    expect(cmReq.request.withCredentials).toBe(true);
    cmReq.flush({ items: [], total: 0, illusion_of_competence_count: 0 });

    service.getMilestoneProofs({ roadmapId: 'rm-1', limit: 20 }).subscribe();
    const proofReq = httpMock.expectOne('/api/v1/evaluation/proofs?limit=20&roadmap_id=rm-1');
    expect(proofReq.request.withCredentials).toBe(true);
    proofReq.flush([]);

    service.getWeeklyReviews({ roadmapId: 'rm-1', limit: 12 }).subscribe();
    const revListReq = httpMock.expectOne(
      '/api/v1/evaluation/weekly-reviews?limit=12&roadmap_id=rm-1'
    );
    expect(revListReq.request.withCredentials).toBe(true);
    revListReq.flush([]);

    service.getMonthlyReviews('rm-1').subscribe();
    const monthlyReq = httpMock.expectOne(
      '/api/v1/evaluation/monthly-reviews?limit=24&roadmap_id=rm-1'
    );
    expect(monthlyReq.request.withCredentials).toBe(true);
    monthlyReq.flush([]);

    service.getScheduleChanges({ roadmapId: 'rm-1', limit: 15 }).subscribe();
    const scReq = httpMock.expectOne('/api/v1/planning/schedule-changes?limit=15&roadmap_id=rm-1');
    expect(scReq.request.withCredentials).toBe(true);
    scReq.flush({ items: [], active_pauses: [] });
  });

  it('getLatestWeeklyReview() chuyển 404 thành null thay vì báo lỗi', () => {
    let emitted: unknown = 'unset';
    service.getLatestWeeklyReview().subscribe((res) => {
      emitted = res;
    });

    const req = httpMock.expectOne('/api/v1/evaluation/weekly-reviews/latest');
    expect(req.request.withCredentials).toBe(true);
    req.flush({ detail: 'Weekly review not found' }, { status: 404, statusText: 'Not Found' });

    expect(emitted).toBeNull();
  });

  it('generateWeeklyReview() gửi đầy đủ payload reflection kèm withCredentials: true', () => {
    const payload = {
      roadmap_id: 'rm-1',
      period_start: '2026-11-16',
      period_end: '2026-11-22',
      reflection: {
        best_win: 'Giữ nhịp sáng',
        biggest_blocker: 'Thiếu thời gian thứ 4',
        next_week_commitment: 'Dùng MVS 15 phút',
      },
    };

    service.generateWeeklyReview(payload).subscribe();
    const req = httpMock.expectOne('/api/v1/evaluation/weekly-reviews/generate-jobs');
    expect(req.request.method).toBe('POST');
    expect(req.request.withCredentials).toBe(true);
    expect(req.request.body).toEqual(payload);
    req.flush({
      id: 'rev-1',
      roadmap_id: 'rm-1',
      period_start: '2026-11-16',
      period_end: '2026-11-22',
      quantitative_summary: {},
      strengths_feedback: 'Tốt',
      bottlenecks_feedback: 'Ít',
      action_recommendations: 'Tiếp tục',
      user_reflection_payload: payload.reflection,
      generated_at: '2026-11-22T10:00:00Z',
    });
  });

  it('parseAnalyticsApiError() đọc X-Correlation-ID header, Retry-After header và xử lý TimeoutError', () => {
    const rateErr = new HttpErrorResponse({
      status: 429,
      headers: new HttpHeaders({
        'X-Correlation-ID': 'cid-analytics-429',
        'Retry-After': '45',
      }),
      error: { code: 'AI_RATE_LIMIT_EXCEEDED' },
    });

    const parsedRate = parseAnalyticsApiError(rateErr);
    expect(parsedRate.status).toBe(429);
    expect(parsedRate.code).toBe('AI_RATE_LIMIT_EXCEEDED');
    expect(parsedRate.correlationId).toBe('cid-analytics-429');
    expect(parsedRate.retryAfterSeconds).toBe(45);
    expect(parsedRate.message).toContain('45 giây');

    const timeoutErr = new Error('Timeout has occurred');
    timeoutErr.name = 'TimeoutError';
    const parsedTimeout = parseAnalyticsApiError(timeoutErr);
    expect(parsedTimeout.status).toBe(504);
    expect(parsedTimeout.code).toBe('REQUEST_TIMEOUT');
    expect(parsedTimeout.isTimeout).toBe(true);
    expect(parsedTimeout.isOffline).toBe(false);
  });
});

import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { AnalyticsStore } from './analytics.store';
import { getLocalMondayDate } from '../services/analytics.service';

describe('AnalyticsStore', () => {
  let store: AnalyticsStore;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [AnalyticsStore, provideHttpClient(), provideHttpClientTesting()],
    });
    store = TestBed.inject(AnalyticsStore);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('cô lập lỗi từng phân khu, không gọi /weekly-reviews/latest và lấy monthly-reviews?limit=24', () => {
    store.loadScopedSections().subscribe();

    httpMock
      .expectOne('/api/v1/analytics/summary')
      .flush({ detail: 'Server error' }, { status: 500, statusText: 'Internal Server Error' });

    const monday = getLocalMondayDate(0);
    httpMock.expectOne(`/api/v1/analytics/weekly?week_start=${monday}`).flush({
      week_start: monday,
      week_end: monday,
      total_focused_hours: 4.5,
      completed_sessions_count: 3,
      completed_tasks_count: 3,
      total_scheduled_tasks_count: 4,
      task_completion_rate: 75,
      plan_adherence_rate: 82,
      weekly_recovered_learning_sessions: 2,
      daily_breakdown: [],
      checkin_summary: { checkin_count: 0, time_sufficiency_counts: {} },
    });

    httpMock
      .expectOne('/api/v1/analytics/evidence-timeline?limit=20&offset=0')
      .flush({ items: [], total: 0 });
    httpMock
      .expectOne('/api/v1/account/concept-masteries')
      .flush({ items: [], total: 0, illusion_of_competence_count: 0 });
    httpMock.expectOne('/api/v1/evaluation/proofs?limit=20').flush([]);
    httpMock
      .expectOne('/api/v1/evaluation/concepts/due-reviews?limit=20')
      .flush({ detail: 'Due error' }, { status: 503, statusText: 'Service Unavailable' });
    httpMock
      .expectOne('/api/v1/evaluation/monthly-reviews?limit=24')
      .flush({ detail: 'Monthly load fail' }, { status: 500, statusText: 'Internal Server Error' });
    httpMock.expectOne('/api/v1/evaluation/weekly-reviews?limit=50').flush([]);
    httpMock
      .expectOne('/api/v1/planning/schedule-changes?limit=15')
      .flush({ items: [], active_pauses: [] });

    // No request to /api/v1/evaluation/weekly-reviews/latest should have been made (verified by afterEach httpMock.verify)
    expect(store.summaryError()?.status).toBe(500);
    expect(store.weeklyError()).toBeNull();
    expect(store.weekly()?.completed_sessions_count).toBe(3);
    expect(store.reviewsError()).toBeNull();
    expect(store.selectedReview()).toBeNull();
    expect(store.latestWeeklyReview()).toBeNull();
    expect(store.monthlyLoadError()?.status).toBe(500);
    expect(store.dueReviewsError()?.status).toBe(503);
  });

  it('chuẩn hóa tab review cũ thành weekly', () => {
    store.setActiveTab('review');
    expect(store.activeTab()).toBe('weekly');
    store.setActiveTab('monthly');
    expect(store.activeTab()).toBe('monthly');
    store.setActiveTab('unknown-tab');
    expect(store.activeTab()).toBe('overview');
  });

  it('hỗ trợ tải, chọn, retry và tạo mới Đánh giá Tháng kèm reflection', () => {
    store.loadMonthlyReviews().subscribe();
    httpMock.expectOne('/api/v1/evaluation/monthly-reviews?limit=24').flush([
      {
        id: 'm-2',
        roadmap_id: 'rm-1',
        period_start: '2026-11-01',
        period_end: '2026-11-30',
        quantitative_summary: { completed_minutes: 600 },
        strengths_feedback: 'Tháng 11 ổn định',
        bottlenecks_feedback: 'Chưa đều cuối tuần',
        action_recommendations: 'Giữ nhịp sáng',
        user_reflection_payload: {},
        generated_at: '2026-11-30T10:00:00Z',
        review_cycle: 'MONTHLY',
        action_items: [],
        action_followup: [],
      },
      {
        id: 'm-1',
        roadmap_id: 'rm-1',
        period_start: '2026-10-01',
        period_end: '2026-10-31',
        quantitative_summary: { completed_minutes: 420 },
        strengths_feedback: 'Tháng 10 khởi đầu tốt',
        bottlenecks_feedback: 'Ít kiểm chứng',
        action_recommendations: 'Làm Prove Mode',
        user_reflection_payload: {},
        generated_at: '2026-10-31T10:00:00Z',
        review_cycle: 'MONTHLY',
        action_items: [],
        action_followup: [],
      },
    ]);

    expect(store.monthlyReviews()).toHaveLength(2);
    expect(store.selectedMonthlyReview()?.id).toBe('m-2');

    store.selectMonthlyReview('m-1');
    expect(store.selectedMonthlyReview()?.id).toBe('m-1');

    store
      .generateMonthlyReview(
        'rm-1',
        2026,
        12,
        {
          best_win: 'Hoàn thành cột mốc 2',
          biggest_blocker: '',
          next_month_commitment: 'Ôn tập sâu hơn',
        },
        { a_1: true }
      )
      .subscribe();

    const genReq = httpMock.expectOne('/api/v1/evaluation/monthly-reviews/generate-jobs');
    expect(genReq.request.method).toBe('POST');
    expect(genReq.request.body).toEqual({
      roadmap_id: 'rm-1',
      year: 2026,
      month: 12,
      reflection: {
        best_win: 'Hoàn thành cột mốc 2',
        next_month_commitment: 'Ôn tập sâu hơn',
      },
      previous_action_marks: { a_1: true },
    });

    genReq.flush({
      id: 'm-3',
      roadmap_id: 'rm-1',
      period_start: '2026-12-01',
      period_end: '2026-12-31',
      quantitative_summary: { completed_minutes: 900 },
      strengths_feedback: 'Tháng 12 bứt phá',
      bottlenecks_feedback: 'Không đáng kể',
      action_recommendations: 'Chuyển sang dự án cuối khóa',
      user_reflection_payload: { best_win: 'Hoàn thành cột mốc 2' },
      generated_at: '2026-12-21T10:00:00Z',
      review_cycle: 'MONTHLY',
      action_items: [],
      action_followup: [],
    });

    expect(store.selectedMonthlyReview()?.id).toBe('m-3');
    expect(store.monthlyGenerateSuccess()).toBe(true);
    expect(store.monthlyReviews().map((r) => r.id)).toEqual(['m-3', 'm-2', 'm-1']);
  });

  it('chặn race condition và xóa lỗi tháng khi chuyển lộ trình', () => {
    store.loadMonthlyReviews().subscribe();
    const firstReq = httpMock.expectOne('/api/v1/evaluation/monthly-reviews?limit=24');

    store.setSelectedRoadmap('rm-2');
    // Flush the scoped requests for rm-2
    httpMock.expectOne('/api/v1/analytics/summary?roadmap_id=rm-2').flush({
      total_focused_hours: 0,
      weekly_study_hours: 0,
      task_completion_rate: 0,
      plan_adherence_rate: 0,
      weekly_recovered_learning_sessions: 0,
      completed_tasks_count: 0,
      total_tasks_count: 0,
      active_streak_days: 0,
      average_focus_score: 0,
      daily_metrics: [],
    });
    const monday = getLocalMondayDate(0);
    httpMock.expectOne(`/api/v1/analytics/weekly?week_start=${monday}&roadmap_id=rm-2`).flush({
      week_start: monday,
      week_end: monday,
      total_focused_hours: 0,
      completed_sessions_count: 0,
      completed_tasks_count: 0,
      total_scheduled_tasks_count: 0,
      task_completion_rate: 0,
      plan_adherence_rate: 0,
      weekly_recovered_learning_sessions: 0,
      daily_breakdown: [],
      checkin_summary: { checkin_count: 0, time_sufficiency_counts: {} },
    });
    httpMock
      .expectOne('/api/v1/analytics/evidence-timeline?limit=20&offset=0&roadmap_id=rm-2')
      .flush({ items: [], total: 0 });
    httpMock
      .expectOne('/api/v1/account/concept-masteries?roadmap_id=rm-2')
      .flush({ items: [], total: 0, illusion_of_competence_count: 0 });
    httpMock.expectOne('/api/v1/evaluation/proofs?limit=20&roadmap_id=rm-2').flush([]);
    httpMock.expectOne('/api/v1/evaluation/concepts/due-reviews?limit=20&roadmap_id=rm-2').flush([]);
    const secondMonthly = httpMock.expectOne(
      '/api/v1/evaluation/monthly-reviews?limit=24&roadmap_id=rm-2'
    );
    httpMock.expectOne('/api/v1/evaluation/weekly-reviews?limit=50&roadmap_id=rm-2').flush([]);
    httpMock
      .expectOne('/api/v1/planning/schedule-changes?limit=15&roadmap_id=rm-2')
      .flush({ items: [], active_pauses: [] });

    secondMonthly.flush([
      {
        id: 'm-rm2',
        roadmap_id: 'rm-2',
        period_start: '2026-12-01',
        period_end: '2026-12-31',
        quantitative_summary: {},
        strengths_feedback: 'RM2',
        bottlenecks_feedback: '',
        action_recommendations: '',
        user_reflection_payload: {},
        generated_at: '2026-12-21T10:00:00Z',
        review_cycle: 'MONTHLY',
        action_items: [],
        action_followup: [],
      },
    ]);

    // Stale first request arrives late -> must be ignored
    firstReq.flush({ detail: 'Late error' }, { status: 500, statusText: 'Server Error' });
    expect(store.monthlyLoadError()).toBeNull();
    expect(store.monthlyReviews().map((r) => r.id)).toEqual(['m-rm2']);
  });

  it('hỗ trợ phân trang append cho Evidence Timeline mà không trùng session_id', () => {
    store.loadEvidenceTimeline(false).subscribe();
    httpMock.expectOne('/api/v1/analytics/evidence-timeline?limit=20&offset=0').flush({
      items: [
        {
          session_id: 's-1',
          roadmap_id: 'rm-1',
          started_at: '2026-11-20T08:00:00Z',
          planned_minutes: 30,
          actual_minutes: 30,
          status: 'COMPLETED',
          session_mode: 'STANDARD',
          task_titles: ['Task 1'],
        },
      ],
      total: 2,
    });

    expect(store.evidenceItems().length).toBe(1);
    expect(store.hasMoreEvidence()).toBe(true);

    store.loadEvidenceTimeline(true).subscribe();
    httpMock.expectOne('/api/v1/analytics/evidence-timeline?limit=20&offset=1').flush({
      items: [
        {
          session_id: 's-1',
          roadmap_id: 'rm-1',
          started_at: '2026-11-20T08:00:00Z',
          planned_minutes: 30,
          actual_minutes: 30,
          status: 'COMPLETED',
          session_mode: 'STANDARD',
          task_titles: ['Task 1'],
        },
        {
          session_id: 's-2',
          roadmap_id: 'rm-1',
          started_at: '2026-11-19T08:00:00Z',
          planned_minutes: 15,
          actual_minutes: 15,
          status: 'COMPLETED',
          session_mode: 'MVS',
          task_titles: ['Task 2'],
        },
      ],
      total: 2,
    });

    expect(store.evidenceItems().length).toBe(2);
    expect(store.hasMoreEvidence()).toBe(false);
  });

  it('xử lý 409 trùng kỳ và 429 hết quota khi tạo Weekly Review', () => {
    store
      .generateWeeklyReview('rm-1', {
        best_win: 'Hoàn thành đúng hẹn',
        biggest_blocker: '',
        next_week_commitment: '',
      })
      .subscribe();

    const conflictReq = httpMock.expectOne('/api/v1/evaluation/weekly-reviews/generate-jobs');
    expect(conflictReq.request.body.reflection).toEqual({ best_win: 'Hoàn thành đúng hẹn' });
    conflictReq.flush({ detail: 'Duplicate review' }, { status: 409, statusText: 'Conflict' });

    expect(store.generateReviewError()?.code).toBe('DUPLICATE_WEEKLY_REVIEW');
    expect(store.generateReviewError()?.status).toBe(409);

    store
      .generateWeeklyReview('rm-1', {
        best_win: 'A',
        biggest_blocker: 'B',
        next_week_commitment: 'C',
      })
      .subscribe();

    const quotaReq = httpMock.expectOne('/api/v1/evaluation/weekly-reviews/generate-jobs');
    quotaReq.flush(
      { code: 'QUOTA_EXHAUSTED', message: 'Quota reached' },
      { status: 429, statusText: 'Too Many Requests' }
    );

    expect(store.generateReviewError()?.code).toBe('QUOTA_EXHAUSTED');
    expect(store.generateReviewError()?.status).toBe(429);
    expect(store.generateReviewError()?.message).toContain('hết lượt AI');
  });

  it('cập nhật latestWeeklyReview từ danh sách khi generateWeeklyReview thành công', () => {
    store
      .generateWeeklyReview('rm-1', {
        best_win: 'Hoàn thành đúng hẹn',
        biggest_blocker: '',
        next_week_commitment: '',
      })
      .subscribe();

    const req = httpMock.expectOne('/api/v1/evaluation/weekly-reviews/generate-jobs');
    req.flush({
      id: 'rev-toast-1',
      roadmap_id: 'rm-1',
      period_start: getLocalMondayDate(0),
      period_end: getLocalMondayDate(0),
      quantitative_summary: {},
      strengths_feedback: 'Tốt',
      bottlenecks_feedback: 'Không',
      action_recommendations: 'Tiếp tục',
      generated_at: '2026-11-28T09:00:00Z',
    });

    expect(store.generateReviewSuccess()).toBe(true);
    expect(store.latestWeeklyReview()?.id).toBe('rev-toast-1');
    expect(store.latestReview()?.id).toBe('rev-toast-1');
  });
});

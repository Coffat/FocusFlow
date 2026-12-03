import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { vi } from 'vitest';
import { AppToastService } from '../../../core/services/app-toast.service';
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

  it('cô lập lỗi từng phân khu và xử lý 404 weekly-reviews/latest êm đẹp', () => {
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
    httpMock.expectOne('/api/v1/evaluation/concepts/due-reviews?limit=20').flush([]);
    httpMock.expectOne('/api/v1/evaluation/monthly-reviews?limit=6').flush([]);
    httpMock.expectOne('/api/v1/evaluation/weekly-reviews?limit=12').flush([]);
    httpMock
      .expectOne('/api/v1/evaluation/weekly-reviews/latest')
      .flush({ detail: 'Not found' }, { status: 404, statusText: 'Not Found' });
    httpMock
      .expectOne('/api/v1/planning/schedule-changes?limit=15')
      .flush({ items: [], active_pauses: [] });

    expect(store.summaryError()?.status).toBe(500);
    expect(store.weeklyError()).toBeNull();
    expect(store.weekly()?.completed_sessions_count).toBe(3);
    expect(store.reviewsError()).toBeNull();
    expect(store.selectedReview()).toBeNull();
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

  it('bắn AppToastService.success khi generateWeeklyReview thành công', () => {
    const appToast = TestBed.inject(AppToastService);
    const successSpy = vi.spyOn(appToast, 'success');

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
    expect(successSpy).toHaveBeenCalledWith(
      'Đã tạo Đánh giá tuần',
      'Bản tổng kết tuần mới đã sẵn sàng.'
    );
  });
});

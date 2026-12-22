import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { AnalyticsPageComponent } from './analytics-page.component';
import { AnalyticsStore } from '../data/analytics.store';
import { getLocalMondayDate } from '../services/analytics.service';
import { RoadmapStore } from '../../../core/stores/roadmap.store';

interface InitialMockOverrides {
  summary?: Record<string, unknown>;
  weekly?: Record<string, unknown>;
  evidence?: Record<string, unknown>;
  masteries?: Record<string, unknown>;
  proofs?: unknown[];
  dueReviews?: unknown[];
  reviews?: unknown[];
  monthlyReviews?: unknown[];
  scheduleChanges?: Record<string, unknown>;
  roadmaps?: unknown[];
}

describe('AnalyticsPageComponent', () => {
  let component: AnalyticsPageComponent;
  let fixture: ComponentFixture<AnalyticsPageComponent>;
  let store: AnalyticsStore;
  let httpMock: HttpTestingController;
  let queryParams$: BehaviorSubject<ReturnType<typeof convertToParamMap>>;

  beforeEach(async () => {
    queryParams$ = new BehaviorSubject(convertToParamMap({}));

    await TestBed.configureTestingModule({
      imports: [AnalyticsPageComponent],
      providers: [
        AnalyticsStore,
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            queryParamMap: queryParams$.asObservable(),
            snapshot: { queryParamMap: convertToParamMap({}) },
          },
        },
      ],
    }).compileComponents();

    TestBed.inject(RoadmapStore).reset();
    fixture = TestBed.createComponent(AnalyticsPageComponent);
    component = fixture.componentInstance;
    store = TestBed.inject(AnalyticsStore);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  function flushInitial(overrides: InitialMockOverrides = {}): void {
    fixture.detectChanges();

    httpMock.expectOne('/api/v1/roadmaps').flush(overrides.roadmaps ?? []);

    httpMock.expectOne('/api/v1/analytics/summary').flush({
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
      ...overrides.summary,
    });

    const monday = getLocalMondayDate(0);
    httpMock.expectOne(`/api/v1/analytics/weekly?week_start=${monday}`).flush({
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
      checkin_summary: {
        checkin_count: 0,
        avg_focus_level: null,
        avg_perceived_difficulty: null,
        time_sufficiency_counts: {},
      },
      ...overrides.weekly,
    });

    httpMock.expectOne('/api/v1/analytics/evidence-timeline?limit=20&offset=0').flush({
      items: [],
      total: 0,
      ...overrides.evidence,
    });

    httpMock.expectOne('/api/v1/account/concept-masteries').flush({
      items: [],
      total: 0,
      illusion_of_competence_count: 0,
      ...overrides.masteries,
    });

    httpMock.expectOne('/api/v1/evaluation/proofs?limit=20').flush(overrides.proofs ?? []);
    httpMock
      .expectOne('/api/v1/evaluation/concepts/due-reviews?limit=20')
      .flush(overrides.dueReviews ?? []);
    httpMock
      .expectOne('/api/v1/evaluation/monthly-reviews?limit=24')
      .flush(overrides.monthlyReviews ?? []);
    httpMock
      .expectOne('/api/v1/evaluation/weekly-reviews?limit=50')
      .flush(overrides.reviews ?? []);

    httpMock.expectOne('/api/v1/planning/schedule-changes?limit=15').flush({
      items: [],
      active_pauses: [],
      ...overrides.scheduleChanges,
    });

    fixture.detectChanges();
  }

  it('khởi tạo thành công, hiển thị 4 tab và snapshot tuần/tháng cùng empty state', () => {
    flushInitial();
    expect(component).toBeTruthy();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Báo cáo học tập');
    expect(el.textContent).toContain('Tuần đã chọn chưa có phiên học');
    expect(el.textContent).toContain('Vào học');
    expect(el.textContent).toContain('Mục tiêu 90%');
    expect(el.querySelector('[data-testid="weekly-chart-empty"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="evidence-timeline-empty"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="overview-weekly-snapshot"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="overview-monthly-snapshot"]')).toBeTruthy();
    expect(el.querySelectorAll('[role="tab"]')).toHaveLength(4);
  });

  it('đồng bộ query param ?tab=review cũ sang tab weekly và ?tab=monthly sang tab monthly', () => {
    queryParams$.next(convertToParamMap({ tab: 'review' }));
    flushInitial();
    expect(store.activeTab()).toBe('weekly');

    queryParams$.next(convertToParamMap({ tab: 'monthly' }));
    fixture.detectChanges();
    expect(store.activeTab()).toBe('monthly');
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[data-testid="monthly-review-tab"]')
    ).toBeTruthy();
  });

  it('hiển thị bốn thẻ KPI đồng nhất và cho phép mở nhanh tab đánh giá tuần/tháng từ Tổng quan', () => {
    flushInitial({
      summary: {
        total_focused_hours: 24.5,
        weekly_study_hours: 18.5,
        task_completion_rate: 95,
        plan_adherence_rate: 88,
        weekly_recovered_learning_sessions: 4,
        completed_tasks_count: 19,
        total_tasks_count: 20,
        active_streak_days: 6,
        average_focus_score: 86,
      },
      weekly: {
        week_start: '2026-11-16',
        week_end: '2026-11-22',
        total_focused_hours: 18.5,
        completed_sessions_count: 8,
        completed_tasks_count: 9,
        total_scheduled_tasks_count: 10,
        task_completion_rate: 95,
        plan_adherence_rate: 88,
        weekly_recovered_learning_sessions: 4,
        daily_breakdown: [
          {
            date: '2026-11-18',
            day_label: 'T4',
            minutes_studied: 120,
            pomodoros_completed: 4,
            sessions_count: 2,
            is_today: true,
          },
        ],
        checkin_summary: {
          checkin_count: 4,
          avg_focus_level: 4.5,
          avg_perceived_difficulty: 3.2,
          time_sufficiency_counts: { JUST_RIGHT: 3, TOO_SHORT: 1, TOO_LONG: 0 },
        },
      },
      evidence: {
        total: 2,
        items: [
          {
            session_id: 's-1',
            roadmap_id: 'rm-1',
            roadmap_title: 'Lộ trình Angular 21',
            started_at: '2026-11-18T08:00:00Z',
            planned_minutes: 25,
            actual_minutes: 25,
            status: 'COMPLETED',
            session_mode: 'MVS',
            takeaway_content: 'Hiểu rõ zoneless signals và linkedSignal',
            takeaway_self_confidence: 4,
            task_titles: ['Đọc tài liệu Signals'],
          },
        ],
      },
    });

    const el = fixture.nativeElement as HTMLElement;
    const kpiCards = el.querySelectorAll('app-analytics-kpi-strip .ff-analytics-kpi');
    expect(kpiCards).toHaveLength(4);
    expect([...kpiCards].every((card) => card.classList.contains('rounded-xl'))).toBe(true);
    expect(el.textContent).toContain('24.5');
    expect(el.textContent).toContain('95%');
    expect(el.textContent).toContain('Đạt mục tiêu');
    expect(el.textContent).toContain('88%');
    expect(el.textContent).toContain('4 phiên');
    expect(el.textContent).toContain('86/100');
    expect(el.textContent).toContain('120p');
    expect(el.textContent).toContain('4.5');
    expect(el.textContent).toContain('Hiểu rõ zoneless signals và linkedSignal');
    expect(el.querySelector('[data-testid="evidence-load-more-btn"]')).toBeTruthy();

    el.querySelector<HTMLButtonElement>('[data-testid="overview-open-monthly-btn"]')?.click();
    fixture.detectChanges();
    expect(store.activeTab()).toBe('monthly');
  });

  it('phân trang dòng thời gian và cho mở chi tiết từng phiên', () => {
    flushInitial({
      evidence: {
        total: 6,
        items: Array.from({ length: 6 }, (_, index) => ({
          session_id: `session-${index + 1}`,
          roadmap_title: 'Lộ trình Angular',
          started_at: '2026-11-18T08:00:00Z',
          actual_minutes: 25,
          session_mode: 'STANDARD',
          takeaway_content: `Ghi chú ${index + 1}`,
          task_titles: [`Phiên ${index + 1}`],
        })),
      },
    });

    const el = fixture.nativeElement as HTMLElement;
    const rows = () => el.querySelectorAll('[data-testid="evidence-session-item"]');
    expect(rows()).toHaveLength(4);
    const firstSession = rows()[0].querySelector('details');
    expect(firstSession?.open).toBe(false);
    firstSession?.querySelector('summary')?.click();
    expect(firstSession?.open).toBe(true);

    el.querySelector<HTMLButtonElement>('[data-testid="evidence-load-more-btn"]')?.click();
    fixture.detectChanges();
    expect(rows()).toHaveLength(2);
    expect(rows()[0].textContent).toContain('Phiên 5');
    expect(el.querySelector('[aria-label="Phân trang phiên học"]')?.textContent).toContain('5–6 / 6');
  });

  it('hiển thị cảnh báo Lệch tự tin và bảng Prove Mode ở Tab 2 (Năng lực)', () => {
    flushInitial({
      masteries: {
        total: 2,
        illusion_of_competence_count: 1,
        items: [
          {
            id: 'cm-1',
            concept_key: 'rxjs_flattening',
            concept_name: 'RxJS Flattening Operators',
            mastery_score: 0.45,
            mastery_pct: 45,
            status: 'NEEDS_REINFORCEMENT',
            evidence_count: 3,
            last_evidence_type: 'PROVE_MODE',
            confidence_score: 0.85,
            calibration_gap: 40,
            is_illusion_of_competence: true,
            updated_at: '2026-11-19T09:00:00Z',
          },
        ],
      },
      proofs: [
        {
          id: 'proof-1',
          roadmap_id: 'rm-1',
          milestone_id: 'ms-1',
          milestone_title: 'Cột mốc 1: Kiến trúc Reactive',
          status: 'FAILED',
          verified_score: 52,
          self_confidence_avg: 85,
          calibration_gap: 33,
          is_illusion_of_competence: true,
          created_at: '2026-11-19T08:00:00Z',
          graded_at: '2026-11-19T08:30:00Z',
        },
      ],
    });

    const masteryTabBtn = fixture.nativeElement.querySelector(
      '[data-testid="analytics-tab-mastery"]'
    ) as HTMLButtonElement;
    masteryTabBtn.click();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(store.activeTab()).toBe('mastery');
    expect(el.querySelector('[data-testid="illusion-of-competence-banner"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="illusion-warning-badge"]')?.textContent).toContain(
      'Lệch tự tin'
    );
    expect(el.textContent).toContain('RxJS Flattening Operators');
    expect(el.textContent).toContain('Cột mốc 1: Kiến trúc Reactive');
    expect(el.textContent).toContain('52%');
    expect(el.textContent).toContain('+33%');
  });

  it('gửi đầy đủ form Phản tư ở Tab 3 (Đánh giá tuần) và hiển thị bản tổng kết mới tạo', () => {
    flushInitial({
      roadmaps: [
        {
          id: 'rm-1',
          title: 'Lộ trình Hệ thống Phân tán',
          status: 'ACTIVE',
          goal_id: 'g-1',
          user_id: 'u-1',
          created_at: '2026-11-01T00:00:00Z',
          updated_at: '2026-11-01T00:00:00Z',
        },
      ],
    });

    const weeklyTabBtn = fixture.nativeElement.querySelector(
      '[data-testid="analytics-tab-weekly"]'
    ) as HTMLButtonElement;
    weeklyTabBtn.click();
    fixture.detectChanges();

    // Composer is auto-open when 0 weekly reviews exist
    const bestWinInput = fixture.nativeElement.querySelector(
      '[data-testid="reflection-best-win-input"]'
    ) as HTMLTextAreaElement;
    const blockerInput = fixture.nativeElement.querySelector(
      '[data-testid="reflection-biggest-blocker-input"]'
    ) as HTMLTextAreaElement;
    const commitmentInput = fixture.nativeElement.querySelector(
      '[data-testid="reflection-next-commitment-input"]'
    ) as HTMLTextAreaElement;

    bestWinInput.value = 'Hoàn thành trọn vẹn 5 phiên sáng';
    bestWinInput.dispatchEvent(new Event('input'));
    blockerInput.value = 'Tối thứ Năm quá tải công việc';
    blockerInput.dispatchEvent(new Event('input'));
    commitmentInput.value = 'Áp dụng MVS 15 phút cho ngày bận';
    commitmentInput.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const submitBtn = fixture.nativeElement.querySelector(
      '[data-testid="generate-weekly-review-btn"]'
    ) as HTMLButtonElement;
    submitBtn.click();
    fixture.detectChanges();

    const postReq = httpMock.expectOne('/api/v1/evaluation/weekly-reviews/generate-jobs');
    expect(postReq.request.method).toBe('POST');
    expect(postReq.request.body.roadmap_id).toBe('rm-1');
    expect(postReq.request.body.reflection).toEqual({
      best_win: 'Hoàn thành trọn vẹn 5 phiên sáng',
      biggest_blocker: 'Tối thứ Năm quá tải công việc',
      next_week_commitment: 'Áp dụng MVS 15 phút cho ngày bận',
    });

    postReq.flush({
      id: 'rev-new',
      roadmap_id: 'rm-1',
      period_start: getLocalMondayDate(0),
      period_end: getLocalMondayDate(0),
      quantitative_summary: {
        completed_minutes: 150,
        planned_minutes: 180,
        completed_sessions_count: 5,
        adherence_rate_pct: 83,
      },
      strengths_feedback: 'Bạn duy trì kỷ luật buổi sáng rất ổn định.',
      bottlenecks_feedback: 'Khung giờ tối thứ Năm hay bị xung đột lịch.',
      action_recommendations: 'Chuyển các bài đọc ngắn sang chế độ MVS 15 phút.',
      user_reflection_payload: postReq.request.body.reflection,
      generated_at: '2026-11-22T12:00:00Z',
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="weekly-review-success"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="weekly-review-content"]')?.textContent).toContain(
      'Bạn duy trì kỷ luật buổi sáng rất ổn định.'
    );
    expect(el.textContent).toContain('Ngân sách dời lịch tuần của lộ trình đã được đặt lại');
    expect(el.querySelectorAll('[data-testid="review-archive-item"]').length).toBe(1);
    // Monthly review is no longer buried inside Weekly tab
    expect(el.querySelector('[data-testid="monthly-review-tab"]')).toBeNull();
  });

  it('hỗ trợ điều hướng bàn phím ArrowRight qua đủ 4 tab', () => {
    flushInitial();

    const overviewTab = fixture.nativeElement.querySelector(
      '[data-testid="analytics-tab-overview"]'
    ) as HTMLButtonElement;
    overviewTab.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
    fixture.detectChanges();
    expect(store.activeTab()).toBe('mastery');

    const masteryTab = fixture.nativeElement.querySelector(
      '[data-testid="analytics-tab-mastery"]'
    ) as HTMLButtonElement;
    masteryTab.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
    fixture.detectChanges();
    expect(store.activeTab()).toBe('weekly');

    const weeklyTab = fixture.nativeElement.querySelector(
      '[data-testid="analytics-tab-weekly"]'
    ) as HTMLButtonElement;
    weeklyTab.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
    fixture.detectChanges();
    expect(store.activeTab()).toBe('monthly');
  });
});

import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AnalyticsMonthlyReviewTabComponent } from '../analytics-monthly-review-tab/analytics-monthly-review-tab.component';
import { AnalyticsWeeklyReviewTabComponent } from './analytics-weekly-review-tab.component';
import type { WeeklyReviewResponseDTO } from '../../models/analytics.model';

function review(overrides: Partial<WeeklyReviewResponseDTO>): WeeklyReviewResponseDTO {
  return {
    id: 'rev-1',
    roadmap_id: 'rm-1',
    period_start: '2026-11-02',
    period_end: '2026-11-08',
    quantitative_summary: {},
    strengths_feedback: 'Tốt',
    bottlenecks_feedback: 'Quá hạn',
    action_recommendations: 'Làm tiếp',
    user_reflection_payload: {},
    generated_at: '2026-11-08T10:00:00Z',
    review_cycle: 'WEEKLY',
    action_items: [],
    action_followup: [],
    ...overrides,
  } as WeeklyReviewResponseDTO;
}

describe('SRL review loop UI (Weekly & Monthly Tabs)', () => {
  it('weekly tab collapses composer when reviews exist, toggles open, shows follow-up & commitments and emits ticks', () => {
    TestBed.configureTestingModule({
      imports: [AnalyticsWeeklyReviewTabComponent],
      providers: [provideRouter([])],
    });
    const fixture = TestBed.createComponent(AnalyticsWeeklyReviewTabComponent);
    const previous = review({
      id: 'rev-prev',
      action_items: [
        {
          id: 'a_overdue',
          text: 'Hết quá hạn',
          metric_key: 'overdue_tasks_count',
          target_value: 0,
          comparator: '<=',
        },
        { id: 'a_llm_1', text: 'Viết takeaway mỗi buổi', metric_key: null },
      ],
    });
    const current = review({
      id: 'rev-now',
      period_start: '2026-11-09',
      period_end: '2026-11-15',
      quantitative_summary: {
        insights: { trend: 'DOWN', main_bottleneck: 'OVERDUE' },
        action_followup_rate_pct: 50,
      },
      action_followup: [{ id: 'a_overdue', text: 'Hết quá hạn', status: 'AUTO_MET' }],
      action_items: [
        {
          id: 'a_minutes',
          text: 'Học 150 phút',
          metric_key: 'completed_minutes',
          target_value: 150,
          comparator: '>=',
        },
      ],
    });
    fixture.componentRef.setInput('roadmaps', [{ id: 'rm-1', status: 'ACTIVE', title: 'R' }]);
    fixture.componentRef.setInput('selectedRoadmapId', 'rm-1');
    fixture.componentRef.setInput('weekStart', '2026-11-16');
    fixture.componentRef.setInput('weekEnd', '2026-11-22');
    fixture.componentRef.setInput('weeklyReviews', [current, previous]);
    fixture.componentRef.setInput('selectedReview', current);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;

    expect(el.querySelector('[data-testid="review-insights"]')?.textContent).toContain(
      'Thời lượng học giảm'
    );
    expect(el.querySelector('[data-testid="review-followup"]')?.textContent).toContain(
      'Đạt (đo tự động)'
    );
    expect(el.querySelector('[data-testid="review-action-items"]')?.textContent).toContain(
      'Mục tiêu: ≥ 150 phút học'
    );
    // Composer starts collapsed when reviews exist
    expect(el.querySelector('[data-testid="weekly-reflection-composer"]')).toBeNull();

    // Open composer via primary toggle CTA
    el.querySelector<HTMLButtonElement>('[data-testid="toggle-weekly-composer-btn"]')?.click();
    fixture.detectChanges();
    expect(el.querySelector('[data-testid="weekly-reflection-composer"]')).toBeTruthy();

    // Latest previous review is `current` -> no self-report items
    expect(el.querySelector('[data-testid="previous-commitments-fieldset"]')).toBeNull();

    fixture.componentRef.setInput('weeklyReviews', [previous]);
    fixture.componentRef.setInput('weekStart', '2026-11-09');
    fixture.detectChanges();
    const box = el.querySelector<HTMLInputElement>('[data-testid="previous-commitment-a_llm_1"]');
    expect(box).toBeTruthy();
    box!.click();
    fixture.detectChanges();

    const emitted: unknown[] = [];
    fixture.componentInstance.generateReview.subscribe((e) => emitted.push(e));
    el.querySelector<HTMLFormElement>('form')?.dispatchEvent(new Event('submit'));
    expect(emitted).toEqual([
      expect.objectContaining({ roadmapId: 'rm-1', previousActionMarks: { a_llm_1: true } }),
    ]);
  });

  it('hiện lối tạo lộ trình và ẩn biểu mẫu khi chưa có lộ trình', () => {
    TestBed.configureTestingModule({
      imports: [AnalyticsWeeklyReviewTabComponent],
      providers: [provideRouter([])],
    });
    const fixture = TestBed.createComponent(AnalyticsWeeklyReviewTabComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('form')).toBeNull();
    expect(el.querySelector('a[href="/roadmaps"]')?.textContent).toContain('Tạo lộ trình');
  });

  it('giới hạn mỗi trang lịch sử tuần ở bốn bản và đặt lại trang khi đổi lộ trình', () => {
    TestBed.configureTestingModule({
      imports: [AnalyticsWeeklyReviewTabComponent],
      providers: [provideRouter([])],
    });
    const fixture = TestBed.createComponent(AnalyticsWeeklyReviewTabComponent);
    const entries = Array.from({ length: 6 }, (_, index) => review({ id: `review-${index + 1}` }));
    fixture.componentRef.setInput('weeklyReviews', entries);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const rows = () => el.querySelectorAll<HTMLButtonElement>('[data-testid="review-archive-item"]');
    const controls = el.querySelector('[aria-label="Phân trang lịch sử đánh giá tuần"]');
    const buttons = controls?.querySelectorAll('button');
    expect(rows()).toHaveLength(4);
    expect(buttons?.[0].disabled).toBe(true);
    buttons?.[1].click();
    fixture.detectChanges();
    expect(rows()).toHaveLength(2);
    expect(controls?.textContent).toContain('5–6 / 6');
    expect(buttons?.[1].disabled).toBe(true);

    const selected: string[] = [];
    fixture.componentInstance.selectReview.subscribe((id) => selected.push(id));
    rows()[0].click();
    expect(selected).toEqual(['review-5']);

    fixture.componentRef.setInput('selectedRoadmapId', 'rm-2');
    fixture.detectChanges();
    expect(rows()).toHaveLength(4);
    expect(controls?.textContent).toContain('1–4 / 6');
  });

  it('monthly tab displays 4 balanced metrics, labeled editorial sections, archive selection, and generates for chosen month + reflection', () => {
    TestBed.configureTestingModule({
      imports: [AnalyticsMonthlyReviewTabComponent],
      providers: [provideRouter([])],
    });
    const fixture = TestBed.createComponent(AnalyticsMonthlyReviewTabComponent);
    const novReview = review({
      id: 'm-nov',
      review_cycle: 'MONTHLY',
      period_start: '2026-11-01',
      period_end: '2026-11-30',
      strengths_feedback: 'Giữ nhịp học buổi sáng ổn định suốt tháng 11.',
      bottlenecks_feedback: 'Tuần cuối bị dồn deadline.',
      action_recommendations: 'Dành 30 phút thứ Bảy để ôn tập bù.',
      quantitative_summary: {
        completed_minutes: 720,
        adherence_rate_pct: 84,
        weekly_followup_rate_pct: 75,
        proofs_count: 2,
        proofs_passed_count: 1,
        proficient_concepts_delta: 2,
        insights: { trend: 'UP', main_bottleneck: 'OVERDUE' },
      },
      action_items: [{ id: 'm_a_1', title: 'Hoàn tất 2 cột mốc cốt lõi' }],
    });
    const octReview = review({
      id: 'm-oct',
      review_cycle: 'MONTHLY',
      period_start: '2026-10-01',
      period_end: '2026-10-31',
      strengths_feedback: 'Tháng 10 bắt đầu tốt.',
    });

    fixture.componentRef.setInput('roadmaps', [{ id: 'rm-1', status: 'ACTIVE', title: 'Angular Pro' }]);
    fixture.componentRef.setInput('selectedRoadmapId', 'rm-1');
    fixture.componentRef.setInput('today', new Date(2026, 11, 3));
    fixture.componentRef.setInput('monthlyReviews', [novReview, octReview]);
    fixture.componentRef.setInput('selectedReview', novReview);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const metricsEl = el.querySelector('[data-testid="monthly-review-metrics"]');
    expect(metricsEl?.querySelectorAll('dt')).toHaveLength(4);
    const metricsText = metricsEl?.textContent ?? '';
    expect(metricsText).toContain('12 giờ');
    expect(metricsText).toContain('84%');
    expect(metricsText).toContain('75%');
    expect(metricsText).toContain('1/2 đạt');
    expect(metricsText).toContain('+2 khái niệm thành thạo');

    const contentText = el.querySelector('[data-testid="monthly-review-content"]')?.textContent ?? '';
    expect(contentText).toContain('Điểm mạnh trong tháng');
    expect(contentText).toContain('Điểm nghẽn chính');
    expect(contentText).toContain('Đề xuất chiến lược tháng tới');
    expect(contentText).toContain('Dành 30 phút thứ Bảy để ôn tập bù.');
    expect(contentText).toContain('Hoàn tất 2 cột mốc cốt lõi');

    // Archive selection
    const selectedIds: string[] = [];
    fixture.componentInstance.selectReview.subscribe((id) => selectedIds.push(id));
    const archiveItems = el.querySelectorAll<HTMLButtonElement>('[data-testid="monthly-archive-item"]');
    expect(archiveItems).toHaveLength(2);
    archiveItems[1].click();
    expect(selectedIds).toEqual(['m-oct']);

    // Switch to previous month (Nov 2026) and open optional reflection
    el.querySelector<HTMLButtonElement>('[data-testid="monthly-prev-month-btn"]')?.click();
    el.querySelector<HTMLButtonElement>('[data-testid="toggle-monthly-reflection-btn"]')?.click();
    fixture.detectChanges();

    const bestWin = el.querySelector<HTMLTextAreaElement>('[data-testid="monthly-best-win-input"]');
    bestWin!.value = 'Giữ chuỗi 20 ngày';
    bestWin!.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    const emitted: unknown[] = [];
    fixture.componentInstance.generate.subscribe((e) => emitted.push(e));
    el.querySelector<HTMLButtonElement>('[data-testid="generate-monthly-review-btn"]')?.click();
    expect(emitted).toEqual([
      {
        roadmapId: 'rm-1',
        year: 2026,
        month: 11,
        reflection: {
          best_win: 'Giữ chuỗi 20 ngày',
          biggest_blocker: '',
          next_month_commitment: '',
        },
      },
    ]);
  });

  it('monthly tab surfaces load error with retry action', () => {
    TestBed.configureTestingModule({
      imports: [AnalyticsMonthlyReviewTabComponent],
      providers: [provideRouter([])],
    });
    const fixture = TestBed.createComponent(AnalyticsMonthlyReviewTabComponent);
    fixture.componentRef.setInput('loadError', {
      code: 'SERVER_ERROR',
      status: 500,
      message: 'Lỗi máy chủ',
      isOffline: false,
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="monthly-load-error"]')).toBeTruthy();

    let retried = false;
    fixture.componentInstance.retryLoad.subscribe(() => {
      retried = true;
    });
    el.querySelector<HTMLButtonElement>('[data-testid="ff-error-retry-btn"]')?.click();
    expect(retried).toBe(true);
  });
});

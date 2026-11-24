import { TestBed } from '@angular/core/testing';

import { AnalyticsMonthlyReviewCardComponent } from './analytics-monthly-review-card.component';
import { AnalyticsWeeklyReviewTabComponent } from './analytics-weekly-review-tab.component';
import type { WeeklyReviewResponseDTO } from '../models/analytics.model';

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

describe('SRL review loop UI', () => {
  it('weekly tab shows follow-up + measurable commitments and emits the learner ticks', () => {
    TestBed.configureTestingModule({ imports: [AnalyticsWeeklyReviewTabComponent] });
    const fixture = TestBed.createComponent(AnalyticsWeeklyReviewTabComponent);
    const previous = review({
      id: 'rev-prev',
      action_items: [
        { id: 'a_overdue', text: 'Hết quá hạn', metric_key: 'overdue_tasks_count', target_value: 0, comparator: '<=' },
        { id: 'a_llm_1', text: 'Viết takeaway mỗi buổi', metric_key: null },
      ],
    });
    const current = review({
      id: 'rev-now',
      period_start: '2026-11-09',
      period_end: '2026-11-15',
      quantitative_summary: { insights: { trend: 'DOWN', main_bottleneck: 'OVERDUE' }, action_followup_rate_pct: 50 },
      action_followup: [{ id: 'a_overdue', text: 'Hết quá hạn', status: 'AUTO_MET' }],
      action_items: [
        { id: 'a_minutes', text: 'Học 150 phút', metric_key: 'completed_minutes', target_value: 150, comparator: '>=' },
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

    expect(el.querySelector('[data-testid="review-insights"]')?.textContent).toContain('Thời lượng học giảm');
    expect(el.querySelector('[data-testid="review-followup"]')?.textContent).toContain('Đạt (đo tự động)');
    expect(el.querySelector('[data-testid="review-action-items"]')?.textContent).toContain('Mục tiêu: ≥ 150 phút học');

    // Latest previous review is `current` (ended before 2026-11-16) -> no self-report items there,
    // so the fieldset only appears for reviews that carried free-text commitments.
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

  it('monthly card shows commitment follow-through and emits the current month', () => {
    TestBed.configureTestingModule({ imports: [AnalyticsMonthlyReviewCardComponent] });
    const fixture = TestBed.createComponent(AnalyticsMonthlyReviewCardComponent);
    fixture.componentRef.setInput('roadmapId', 'rm-1');
    fixture.componentRef.setInput('today', new Date(2026, 11, 3));
    fixture.componentRef.setInput(
      'review',
      review({
        review_cycle: 'MONTHLY',
        period_start: '2026-11-01',
        period_end: '2026-11-30',
        quantitative_summary: { weekly_followup_rate_pct: 75, proofs_count: 2, proofs_passed_count: 1, proficient_concepts_delta: 2 },
      })
    );
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const metrics = el.querySelector('[data-testid="monthly-review-metrics"]')?.textContent ?? '';
    expect(metrics).toContain('75%');
    expect(metrics).toContain('1/2');
    expect(metrics).toContain('+2');

    const emitted: unknown[] = [];
    fixture.componentInstance.generate.subscribe((e) => emitted.push(e));
    el.querySelector<HTMLButtonElement>('[data-testid="generate-monthly-review-btn"]')?.click();
    expect(emitted).toEqual([{ roadmapId: 'rm-1', year: 2026, month: 12 }]);
  });
});

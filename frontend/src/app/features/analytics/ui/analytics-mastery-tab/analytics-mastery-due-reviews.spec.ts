import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AnalyticsMasteryTabComponent } from './analytics-mastery-tab.component';
import type { DueConceptReviewDTO } from '../../models/analytics.model';

describe('AnalyticsMasteryTabComponent — Intelligent Revision due list & filters', () => {
  const due: DueConceptReviewDTO[] = [
    {
      concept_key: 'event-loop',
      concept_name: 'event loop',
      mastery_level: 'DEVELOPING',
      mastery_score: 0.6,
      next_review_at: '2026-12-03T01:00:00Z',
      review_interval_days: 3,
      mistake_pattern_summary: {},
      roadmap_id: 'rm-1',
    },
    {
      concept_key: 'orphan',
      concept_name: '',
      mastery_level: 'NOVICE',
      mastery_score: 0.2,
      next_review_at: '2026-12-02T01:00:00Z',
      review_interval_days: 1,
      mistake_pattern_summary: {},
      roadmap_id: null,
    },
  ];

  function render() {
    TestBed.configureTestingModule({
      imports: [AnalyticsMasteryTabComponent],
      providers: [provideRouter([])],
    });
    const fixture = TestBed.createComponent(AnalyticsMasteryTabComponent);
    fixture.componentRef.setInput('dueReviews', due);
    fixture.detectChanges();
    return fixture;
  }

  it('lists due concepts with Vietnamese level labels and emits scheduleReview on click', () => {
    const fixture = render();
    const el = fixture.nativeElement as HTMLElement;
    const section = el.querySelector('[data-testid="due-reviews-section"]');
    expect(section?.textContent).toContain('Đến hạn ôn tập (2)');
    expect(section?.textContent).toContain('Đang phát triển');

    const emitted: DueConceptReviewDTO[] = [];
    fixture.componentInstance.scheduleReview.subscribe((item) => emitted.push(item));
    el.querySelector<HTMLButtonElement>('[data-testid="schedule-review-event-loop"]')?.click();
    expect(emitted.map((i) => i.concept_key)).toEqual(['event-loop']);
  });

  it('disables scheduling for concepts not mapped to a roadmap', () => {
    const fixture = render();
    const btn = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(
      '[data-testid="schedule-review-orphan"]'
    );
    expect(btn?.disabled).toBe(true);
  });

  it('shows dueReviewsError with retry and filters mastery rows by chip', () => {
    const fixture = render();
    fixture.componentRef.setInput('dueReviewsError', {
      code: 'SERVER_ERROR',
      status: 500,
      message: 'Lỗi tải danh sách ôn tập',
      isOffline: false,
    });
    fixture.componentRef.setInput('conceptMasteries', {
      total: 2,
      illusion_of_competence_count: 1,
      items: [
        {
          id: 'cm-1',
          concept_key: 'rxjs',
          concept_name: 'RxJS Streams',
          mastery_score: 0.4,
          mastery_pct: 40,
          status: 'NEEDS_REINFORCEMENT',
          evidence_count: 2,
          confidence_score: 0.85,
          calibration_gap: 45,
          is_illusion_of_competence: true,
          updated_at: '2026-12-01T00:00:00Z',
        },
        {
          id: 'cm-2',
          concept_key: 'signals',
          concept_name: 'Angular Signals',
          mastery_score: 0.95,
          mastery_pct: 95,
          status: 'MASTERED',
          evidence_count: 4,
          confidence_score: 0.9,
          calibration_gap: -5,
          is_illusion_of_competence: false,
          updated_at: '2026-12-01T00:00:00Z',
        },
      ],
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="due-reviews-error"]')).toBeTruthy();
    expect(el.querySelectorAll('[data-testid="concept-mastery-row"]')).toHaveLength(2);

    el.querySelector<HTMLButtonElement>('[data-testid="mastery-filter-attention"]')?.click();
    fixture.detectChanges();
    expect(el.querySelectorAll('[data-testid="concept-mastery-row"]')).toHaveLength(1);
    expect(el.textContent).toContain('RxJS Streams');

    el.querySelector<HTMLButtonElement>('[data-testid="mastery-filter-solid"]')?.click();
    fixture.detectChanges();
    expect(el.querySelectorAll('[data-testid="concept-mastery-row"]')).toHaveLength(1);
    expect(el.textContent).toContain('Angular Signals');
  });
});

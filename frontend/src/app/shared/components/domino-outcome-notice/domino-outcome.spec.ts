import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { describe, expect, it } from 'vitest';

import type { components } from '../../../core/api/schema';
import { buildDominoShiftOutcome, describeDeadlineOverrun } from './domino-outcome';
import { DominoOutcomeNoticeComponent } from './domino-outcome-notice.component';

type Response = components['schemas']['DominoShiftRoadmapResponse'];

function response(summary: Partial<components['schemas']['DominoShiftSummarySchema']> | null): Response {
  return {
    id: 'rm-1',
    user_id: 'u-1',
    goal_id: 'g-1',
    title: 'Lộ trình SQL',
    status: 'ACTIVE',
    target_date: '2026-12-14',
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
    domino_shift_summary: summary
      ? {
          mode: 'PAUSE',
          affected_tasks_count: 0,
          affected_blocks_count: 0,
          available_days_shifted: 0,
          total_shifted_minutes: 0,
          projected_end_date: null,
          deadline_exceeded: false,
          deadline_overrun_days: 0,
          remaining_minutes_after_target: 0,
          protected_blocks_shifted_count: 0,
          soft_overflow_applied: false,
          ...summary,
        }
      : null,
  } as Response;
}

describe('buildDominoShiftOutcome', () => {
  it('returns nothing actionable when there is no summary', () => {
    expect(buildDominoShiftOutcome(response(null))).toEqual({ notes: [], overrun: null });
  });

  it('turns a deadline overrun into an actionable overrun object, not a note', () => {
    const outcome = buildDominoShiftOutcome(
      response({
        deadline_exceeded: true,
        projected_end_date: '2026-12-18',
        deadline_overrun_days: 4,
        remaining_minutes_after_target: 240,
      }),
    );
    expect(outcome.notes).toEqual([]);
    expect(outcome.overrun).toEqual({
      roadmapId: 'rm-1',
      roadmapTitle: 'Lộ trình SQL',
      projectedEndDate: '2026-12-18',
      targetDate: '2026-12-14',
      overrunDays: 4,
      minutesAfterTarget: 240,
    });
    expect(describeDeadlineOverrun(outcome.overrun!)).toContain('trễ 4 ngày');
    expect(describeDeadlineOverrun(outcome.overrun!)).toContain('Khoảng 4 giờ học');
  });

  it('keeps protected-block moves as an informational note without technical jargon', () => {
    const outcome = buildDominoShiftOutcome(response({ protected_blocks_shifted_count: 2 }));
    expect(outcome.overrun).toBeNull();
    expect(outcome.notes[0]).toContain('2 buổi học bạn đã khóa giờ');
    expect(outcome.notes[0]).not.toContain('(protected)');
  });
});

describe('DominoOutcomeNoticeComponent', () => {
  it('renders reoptimize and availability actions inside ff-alert-banner', async () => {
    await TestBed.configureTestingModule({
      imports: [DominoOutcomeNoticeComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    const fixture = TestBed.createComponent(DominoOutcomeNoticeComponent);
    fixture.componentRef.setInput('overrun', {
      roadmapId: 'rm-1',
      roadmapTitle: 'Lộ trình SQL',
      projectedEndDate: '2026-12-18',
      targetDate: '2026-12-14',
      overrunDays: 4,
      minutesAfterTarget: 240,
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const banner = el.querySelector('ff-alert-banner [role="alert"]');
    expect(banner).toBeTruthy();
    expect(banner?.querySelector('[data-testid="domino-overrun-reoptimize-btn"]')).toBeTruthy();
    expect(banner?.querySelector('[data-testid="domino-overrun-availability-link"]')).toBeTruthy();
  });
});

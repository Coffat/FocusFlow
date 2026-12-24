import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  ArrowRight,
  CalendarDays,
  CalendarRange,
  ListChecks,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Minus,
  TrendingDown,
  TrendingUp,
} from 'lucide-angular';
import { DashboardPeriodicReviewSummary } from '../../models/dashboard.model';

interface TrendDisplay {
  label: 'Tăng' | 'Ổn định' | 'Giảm';
  icon: 'trending-up' | 'minus' | 'trending-down';
  badgeClass: string;
}

interface IsoDateParts {
  year: string;
  month: string;
  day: string;
}

function parseIsoDateParts(value: string): IsoDateParts | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value.trim());
  if (!match) {
    return null;
  }
  return {
    year: match[1],
    month: match[2],
    day: match[3],
  };
}

export function formatWeeklyPeriodRange(periodStart: string, periodEnd: string): string {
  const start = parseIsoDateParts(periodStart);
  const end = parseIsoDateParts(periodEnd);
  if (start && end) {
    if (start.year === end.year) {
      return `${start.day}/${start.month} – ${end.day}/${end.month}/${end.year}`;
    }
    return `${start.day}/${start.month}/${start.year} – ${end.day}/${end.month}/${end.year}`;
  }
  if (periodStart && periodEnd) {
    return `${periodStart} – ${periodEnd}`;
  }
  return 'Kỳ tuần gần nhất';
}

export function formatMonthlyPeriodLabel(periodStart: string, periodEnd: string): string {
  const parts = parseIsoDateParts(periodEnd) ?? parseIsoDateParts(periodStart);
  if (parts) {
    return `Tháng ${parts.month}/${parts.year}`;
  }
  return 'Tháng gần nhất';
}

export function resolveTrendDisplay(trend: string | null | undefined): TrendDisplay {
  const normalized = (trend ?? '').trim().toUpperCase();
  if (normalized === 'UP') {
    return {
      label: 'Tăng',
      icon: 'trending-up',
      badgeClass:
        'bg-[var(--primary-soft)] text-[var(--primary)] border-[var(--primary)]/25',
    };
  }
  if (normalized === 'DOWN') {
    return {
      label: 'Giảm',
      icon: 'trending-down',
      badgeClass:
        'bg-[var(--warning-soft)] text-[var(--warning)] border-[var(--warning)]/25',
    };
  }
  return {
    label: 'Ổn định',
    icon: 'minus',
    badgeClass:
      'bg-[var(--surface-container-low)] text-[var(--on-surface-variant)] border-[var(--outline-variant)]',
  };
}

function formatCompactDecimal(value: number): string {
  if (!Number.isFinite(value) || value <= 0) {
    return '0';
  }
  const rounded = Math.round(value * 10) / 10;
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
}

@Component({
  selector: 'ff-dashboard-periodic-reviews',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        CalendarRange,
        CalendarDays,
        TrendingUp,
        TrendingDown,
        Minus,
        ArrowRight,
        ListChecks,
      }),
    },
  ],
  styleUrl: './dashboard-periodic-reviews.component.scss',
  templateUrl: './dashboard-periodic-reviews.component.html',
})
export class DashboardPeriodicReviewsComponent {
  readonly weeklyReview = input<DashboardPeriodicReviewSummary | null>(null);
  readonly monthlyReview = input<DashboardPeriodicReviewSummary | null>(null);

  readonly weeklyPeriodLabel = computed(() => {
    const review = this.weeklyReview();
    return review ? formatWeeklyPeriodRange(review.periodStart, review.periodEnd) : '';
  });

  readonly monthlyPeriodLabel = computed(() => {
    const review = this.monthlyReview();
    return review ? formatMonthlyPeriodLabel(review.periodStart, review.periodEnd) : '';
  });

  readonly weeklyTrend = computed(() => {
    const review = this.weeklyReview();
    return review ? resolveTrendDisplay(review.trend) : null;
  });

  readonly monthlyTrend = computed(() => {
    const review = this.monthlyReview();
    return review ? resolveTrendDisplay(review.trend) : null;
  });

  readonly weeklySummaryText = computed(() => {
    const review = this.weeklyReview();
    if (!review) return '';
    return (
      review.strengthsSummary ||
      review.bottlenecksSummary ||
      'Đã hoàn tất tổng kết hiệu suất học tập trong tuần.'
    );
  });

  readonly monthlySummaryText = computed(() => {
    const review = this.monthlyReview();
    if (!review) return '';
    return (
      review.strengthsSummary ||
      review.bottlenecksSummary ||
      'Đã hoàn tất tổng kết tiến độ học tập trong tháng.'
    );
  });

  formatHours(hours: number): string {
    return formatCompactDecimal(hours);
  }

  formatPercent(pct: number): string {
    return formatCompactDecimal(pct);
  }
}

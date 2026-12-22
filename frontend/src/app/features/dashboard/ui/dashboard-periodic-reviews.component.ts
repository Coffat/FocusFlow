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
import { DashboardPeriodicReviewSummary } from '../models/dashboard.model';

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
  styles: [':host { display: block; width: 100%; }'],
  template: `
    <section
      aria-labelledby="dashboard-periodic-reviews-heading"
      data-testid="dashboard-periodic-reviews"
      class="flex flex-col gap-3.5"
    >
      <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2
          id="dashboard-periodic-reviews-heading"
          class="m-0 font-sans text-lg sm:text-xl font-semibold tracking-tight text-[var(--on-surface)]"
        >
          Tổng kết tuần &amp; tháng
        </h2>

        <a
          routerLink="/analytics"
          [queryParams]="{ tab: 'weekly' }"
          data-testid="periodic-reviews-open-analytics-link"
          class="inline-flex min-h-11 items-center gap-1.5 rounded-lg px-2 text-sm font-medium text-[var(--primary)] transition-colors duration-150 hover:text-[var(--primary-container)] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 no-underline"
        >
          <span>Xem báo cáo</span>
          <lucide-icon name="arrow-right" [size]="15" aria-hidden="true"></lucide-icon>
        </a>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4 items-stretch">
        <!-- Weekly Review Card -->
        <article
          data-testid="periodic-review-weekly-card"
          class="flex h-full flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-5 transition-colors duration-150 hover:border-[var(--outline)]"
        >
          @if (weeklyReview(); as weekly) {
            <div>
              <div class="flex items-start justify-between gap-3">
                <div class="flex min-w-0 items-start gap-3">
                  <div
                    class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--primary-soft)] text-[var(--primary)]"
                    aria-hidden="true"
                  >
                    <lucide-icon name="calendar-range" [size]="18"></lucide-icon>
                  </div>

                  <div class="min-w-0">
                    <h3 class="m-0 font-sans text-base font-semibold leading-snug text-[var(--on-surface)]">
                      Đánh giá tuần
                    </h3>
                    <p class="m-0 mt-0.5 ff-tabular text-xs font-medium text-[var(--on-surface-variant)]">
                      {{ weeklyPeriodLabel() }}
                    </p>
                    <p
                      class="m-0 mt-0.5 truncate text-xs text-[var(--on-surface-variant)]"
                      [title]="weekly.roadmapTitle"
                    >
                      {{ weekly.roadmapTitle }}
                    </p>
                  </div>
                </div>

                @if (weeklyTrend(); as trend) {
                  <span
                    data-testid="periodic-review-weekly-trend"
                    class="inline-flex shrink-0 items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium"
                    [class]="trend.badgeClass"
                  >
                    <lucide-icon [name]="trend.icon" [size]="13" aria-hidden="true"></lucide-icon>
                    <span>{{ trend.label }}</span>
                  </span>
                }
              </div>

              <dl
                class="m-0 my-4 grid grid-cols-3 divide-x divide-[var(--hairline)] border-y border-[var(--hairline)] py-3"
              >
                <div class="pr-2">
                  <dt class="text-xs font-medium text-[var(--on-surface-variant)]">Giờ học</dt>
                  <dd class="m-0 mt-1 ff-tabular text-base sm:text-lg font-semibold text-[var(--on-surface)]">
                    {{ formatHours(weekly.totalStudyHours) }}h
                  </dd>
                </div>
                <div class="px-2 sm:px-3">
                  <dt class="text-xs font-medium text-[var(--on-surface-variant)]">Hoàn thành</dt>
                  <dd class="m-0 mt-1 ff-tabular text-base sm:text-lg font-semibold text-[var(--on-surface)]">
                    {{ formatPercent(weekly.adherenceRatePct) }}%
                  </dd>
                </div>
                <div class="pl-2 sm:pl-3">
                  <dt class="text-xs font-medium text-[var(--on-surface-variant)]">Nhiệm vụ xong</dt>
                  <dd class="m-0 mt-1 ff-tabular text-base sm:text-lg font-semibold text-[var(--on-surface)]">
                    {{ weekly.completedTasksCount }}
                  </dd>
                </div>
              </dl>

              <p class="m-0 line-clamp-2 text-sm leading-relaxed text-[var(--on-surface-variant)]">
                {{ weeklySummaryText() }}
              </p>
            </div>

            <div class="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--hairline-subtle)] pt-3">
              <span class="inline-flex items-center gap-1.5 ff-tabular text-xs font-medium text-[var(--on-surface-variant)]">
                <lucide-icon name="list-checks" [size]="14" class="shrink-0 text-[var(--primary)]" aria-hidden="true"></lucide-icon>
                <span>{{ weekly.actionItemsCount }} cam kết hành động</span>
              </span>

              <a
                routerLink="/analytics"
                [queryParams]="{ tab: 'weekly' }"
                data-testid="periodic-review-weekly-cta"
                class="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-full px-3 text-xs font-semibold text-[var(--primary)] transition-colors duration-150 hover:bg-[var(--primary-soft)] hover:text-[var(--primary-container)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 no-underline"
              >
                <span>Xem chi tiết</span>
                <lucide-icon name="arrow-right" [size]="14" aria-hidden="true"></lucide-icon>
              </a>
            </div>
          } @else {
            <div>
              <div class="flex items-start justify-between gap-3">
                <div class="flex items-center gap-3">
                  <div
                    class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--surface-container-low)] text-[var(--on-surface-variant)]"
                    aria-hidden="true"
                  >
                    <lucide-icon name="calendar-range" [size]="18"></lucide-icon>
                  </div>
                  <div>
                    <h3 class="m-0 font-sans text-base font-semibold leading-snug text-[var(--on-surface)]">
                      Đánh giá tuần
                    </h3>
                    <p class="m-0 mt-0.5 text-xs text-[var(--on-surface-variant)]">
                      Chưa có tổng kết tuần nào
                    </p>
                  </div>
                </div>
              </div>

              <p class="m-0 mt-4 text-sm leading-relaxed text-[var(--on-surface-variant)]">
                Tổng hợp giờ học, tỷ lệ bám sát lịch và các cam kết điều chỉnh cho tuần tiếp theo.
              </p>
            </div>

            <div class="mt-5 pt-3 border-t border-[var(--hairline-subtle)]">
              <a
                routerLink="/analytics"
                [queryParams]="{ tab: 'weekly' }"
                data-testid="periodic-review-weekly-empty-cta"
                class="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 text-xs font-semibold text-[var(--on-surface)] transition-colors duration-150 hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 no-underline"
              >
                <span>Tạo đánh giá tuần</span>
                <lucide-icon name="arrow-right" [size]="14" aria-hidden="true"></lucide-icon>
              </a>
            </div>
          }
        </article>

        <!-- Monthly Review Card -->
        <article
          data-testid="periodic-review-monthly-card"
          class="flex h-full flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-5 transition-colors duration-150 hover:border-[var(--outline)]"
        >
          @if (monthlyReview(); as monthly) {
            <div>
              <div class="flex items-start justify-between gap-3">
                <div class="flex min-w-0 items-start gap-3">
                  <div
                    class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--primary-soft)] text-[var(--primary)]"
                    aria-hidden="true"
                  >
                    <lucide-icon name="calendar-days" [size]="18"></lucide-icon>
                  </div>

                  <div class="min-w-0">
                    <h3 class="m-0 font-sans text-base font-semibold leading-snug text-[var(--on-surface)]">
                      Đánh giá tháng
                    </h3>
                    <p class="m-0 mt-0.5 ff-tabular text-xs font-medium text-[var(--on-surface-variant)]">
                      {{ monthlyPeriodLabel() }}
                    </p>
                    <p
                      class="m-0 mt-0.5 truncate text-xs text-[var(--on-surface-variant)]"
                      [title]="monthly.roadmapTitle"
                    >
                      {{ monthly.roadmapTitle }}
                    </p>
                  </div>
                </div>

                @if (monthlyTrend(); as trend) {
                  <span
                    data-testid="periodic-review-monthly-trend"
                    class="inline-flex shrink-0 items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium"
                    [class]="trend.badgeClass"
                  >
                    <lucide-icon [name]="trend.icon" [size]="13" aria-hidden="true"></lucide-icon>
                    <span>{{ trend.label }}</span>
                  </span>
                }
              </div>

              <dl
                class="m-0 my-4 grid grid-cols-3 divide-x divide-[var(--hairline)] border-y border-[var(--hairline)] py-3"
              >
                <div class="pr-2">
                  <dt class="text-xs font-medium text-[var(--on-surface-variant)]">Giờ học</dt>
                  <dd class="m-0 mt-1 ff-tabular text-base sm:text-lg font-semibold text-[var(--on-surface)]">
                    {{ formatHours(monthly.totalStudyHours) }}h
                  </dd>
                </div>
                <div class="px-2 sm:px-3">
                  <dt class="text-xs font-medium text-[var(--on-surface-variant)]">Hoàn thành</dt>
                  <dd class="m-0 mt-1 ff-tabular text-base sm:text-lg font-semibold text-[var(--on-surface)]">
                    {{ formatPercent(monthly.adherenceRatePct) }}%
                  </dd>
                </div>
                <div class="pl-2 sm:pl-3">
                  <dt class="text-xs font-medium text-[var(--on-surface-variant)]">Phiên học</dt>
                  <dd class="m-0 mt-1 ff-tabular text-base sm:text-lg font-semibold text-[var(--on-surface)]">
                    {{ monthly.completedSessionsCount }}
                  </dd>
                </div>
              </dl>

              <p class="m-0 line-clamp-2 text-sm leading-relaxed text-[var(--on-surface-variant)]">
                {{ monthlySummaryText() }}
              </p>
            </div>

            <div class="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--hairline-subtle)] pt-3">
              <span class="inline-flex items-center gap-1.5 ff-tabular text-xs font-medium text-[var(--on-surface-variant)]">
                <lucide-icon name="list-checks" [size]="14" class="shrink-0 text-[var(--primary)]" aria-hidden="true"></lucide-icon>
                <span>{{ monthly.actionItemsCount }} cam kết hành động</span>
              </span>

              <a
                routerLink="/analytics"
                [queryParams]="{ tab: 'monthly' }"
                data-testid="periodic-review-monthly-cta"
                class="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-full px-3 text-xs font-semibold text-[var(--primary)] transition-colors duration-150 hover:bg-[var(--primary-soft)] hover:text-[var(--primary-container)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 no-underline"
              >
                <span>Xem chi tiết</span>
                <lucide-icon name="arrow-right" [size]="14" aria-hidden="true"></lucide-icon>
              </a>
            </div>
          } @else {
            <div>
              <div class="flex items-start justify-between gap-3">
                <div class="flex items-center gap-3">
                  <div
                    class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--surface-container-low)] text-[var(--on-surface-variant)]"
                    aria-hidden="true"
                  >
                    <lucide-icon name="calendar-days" [size]="18"></lucide-icon>
                  </div>
                  <div>
                    <h3 class="m-0 font-sans text-base font-semibold leading-snug text-[var(--on-surface)]">
                      Đánh giá tháng
                    </h3>
                    <p class="m-0 mt-0.5 text-xs text-[var(--on-surface-variant)]">
                      Chưa có tổng kết tháng nào
                    </p>
                  </div>
                </div>
              </div>

              <p class="m-0 mt-4 text-sm leading-relaxed text-[var(--on-surface-variant)]">
                Nhìn lại bức tranh tích lũy hàng tháng, điểm nghẽn chính và nhịp độ học tập dài hạn.
              </p>
            </div>

            <div class="mt-5 pt-3 border-t border-[var(--hairline-subtle)]">
              <a
                routerLink="/analytics"
                [queryParams]="{ tab: 'monthly' }"
                data-testid="periodic-review-monthly-empty-cta"
                class="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 text-xs font-semibold text-[var(--on-surface)] transition-colors duration-150 hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 no-underline"
              >
                <span>Tạo đánh giá tháng</span>
                <lucide-icon name="arrow-right" [size]="14" aria-hidden="true"></lucide-icon>
              </a>
            </div>
          }
        </article>
      </div>
    </section>
  `,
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

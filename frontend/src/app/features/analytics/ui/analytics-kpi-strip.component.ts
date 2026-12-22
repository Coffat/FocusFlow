import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import {
  CalendarCheck2,
  CheckCircle2,
  Clock,
  Flame,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
} from 'lucide-angular';
import { AnalyticsApiError, AnalyticsSummaryResponse } from '../models/analytics.model';

@Component({
  selector: 'app-analytics-kpi-strip',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Clock,
        CheckCircle2,
        CalendarCheck2,
        Flame,
      }),
    },
  ],
  template: `
    <section aria-label="Chỉ số học tập tổng quan">
      @if (loading() && !summary()) {
        <div data-testid="kpi-strip-skeleton" class="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4 lg:gap-4">
          @for (slot of skeletonSlots; track slot) {
            <div class="flex min-h-[132px] flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 sm:p-5 animate-pulse">
              <div class="flex items-center justify-between gap-2">
                <div class="h-3.5 w-24 rounded bg-[var(--surface-container-high)]"></div>
                <div class="size-8 rounded-lg bg-[var(--surface-container-low)]"></div>
              </div>
              <div class="h-7 w-24 rounded bg-[var(--surface-container-high)]"></div>
              <div class="h-3 w-36 rounded bg-[var(--surface-container-low)]"></div>
            </div>
          }
        </div>
      } @else if (summary(); as s) {
        <div class="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4 lg:gap-4">
          <!-- KPI 1: Total Focused Hours -->
          <article
            data-testid="kpi-total-hours"
            class="ff-analytics-kpi flex flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 sm:p-5 transition-colors duration-150 hover:border-[var(--outline)]/70"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="text-[13px] font-medium text-[var(--on-surface-variant)]">
                Tổng giờ học
              </span>
              <span
                class="grid size-8 shrink-0 place-items-center rounded-lg bg-[var(--primary-soft)] text-[var(--primary)]"
                aria-hidden="true"
              >
                <lucide-icon name="clock" [size]="16" />
              </span>
            </div>

            <div class="mt-2.5 text-2xl sm:text-[26px] font-semibold tracking-tight text-[var(--on-surface)] ff-tabular leading-tight">
              {{ formatOptionalNum(s.total_focused_hours) }} giờ
            </div>

            <div class="mt-3 flex items-center justify-between gap-2 border-t border-[var(--hairline-subtle)] pt-2.5 text-xs text-[var(--on-surface-variant)] ff-tabular">
              <span class="truncate">Tuần này {{ formatOptionalNum(s.weekly_study_hours) }} giờ</span>
              <span class="shrink-0 font-medium text-[var(--on-surface)]">
                Chuỗi {{ s.active_streak_days }} ngày
              </span>
            </div>
          </article>

          <!-- KPI 2: Task Completion Rate -->
          <article
            data-testid="kpi-completion-rate"
            class="ff-analytics-kpi flex flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 sm:p-5 transition-colors duration-150 hover:border-[var(--outline)]/70"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="text-[13px] font-medium text-[var(--on-surface-variant)]">
                Hoàn thành nhiệm vụ
              </span>
              <span
                class="grid size-8 shrink-0 place-items-center rounded-lg bg-[var(--primary-soft)] text-[var(--primary)]"
                aria-hidden="true"
              >
                <lucide-icon name="check-circle-2" [size]="16" />
              </span>
            </div>

            <div class="mt-2.5 text-2xl sm:text-[26px] font-semibold tracking-tight text-[var(--on-surface)] ff-tabular leading-tight">
              {{ completionRateDisplay() }}
            </div>

            <div class="mt-3 flex items-center justify-between gap-2 border-t border-[var(--hairline-subtle)] pt-2.5 text-xs text-[var(--on-surface-variant)] ff-tabular">
              <span class="truncate">
                @if (s.total_tasks_count === 0) {
                  Chưa có nhiệm vụ
                } @else {
                  {{ s.completed_tasks_count }} / {{ s.total_tasks_count }} nhiệm vụ
                }
              </span>
              <span
                class="shrink-0 font-medium"
                [style.color]="completionMet() && s.total_tasks_count > 0 ? 'var(--primary)' : 'var(--on-surface-variant)'"
              >
                {{ completionMet() && s.total_tasks_count > 0 ? 'Đạt mục tiêu' : 'Mục tiêu 90%' }}
              </span>
            </div>
          </article>

          <!-- KPI 3: Plan Adherence Rate -->
          <article
            data-testid="kpi-adherence-rate"
            class="ff-analytics-kpi flex flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 sm:p-5 transition-colors duration-150 hover:border-[var(--outline)]/70"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="text-[13px] font-medium text-[var(--on-surface-variant)]">
                Bám sát lịch học
              </span>
              <span
                class="grid size-8 shrink-0 place-items-center rounded-lg bg-[var(--warning-soft)] text-[var(--warning)]"
                aria-hidden="true"
              >
                <lucide-icon name="calendar-check-2" [size]="16" />
              </span>
            </div>

            <div class="mt-2.5 text-2xl sm:text-[26px] font-semibold tracking-tight text-[var(--on-surface)] ff-tabular leading-tight">
              {{ adherenceRateDisplay() }}
            </div>

            <div class="mt-3 flex items-center justify-between gap-2 border-t border-[var(--hairline-subtle)] pt-2.5 text-xs text-[var(--on-surface-variant)] ff-tabular">
              <span class="truncate">Độ tuân thủ kế hoạch</span>
              <span
                class="shrink-0 font-medium"
                [style.color]="adherenceMet() ? 'var(--primary)' : 'var(--on-surface-variant)'"
              >
                {{ adherenceMet() ? 'Đạt mục tiêu' : 'Mục tiêu 80%' }}
              </span>
            </div>
          </article>

          <!-- KPI 4: Recovered Learning Sessions (WRLS) & Focus Score clearly separated -->
          <article
            data-testid="kpi-wrls"
            class="ff-analytics-kpi flex flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 sm:p-5 transition-colors duration-150 hover:border-[var(--outline)]/70"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="text-[13px] font-medium text-[var(--on-surface-variant)]">
                Phiên phục hồi (MVS)
              </span>
              <span
                class="grid size-8 shrink-0 place-items-center rounded-lg bg-[var(--surface-container-low)] text-[var(--on-surface)]"
                aria-hidden="true"
              >
                <lucide-icon name="flame" [size]="16" />
              </span>
            </div>

            <div class="mt-2.5 text-2xl sm:text-[26px] font-semibold tracking-tight text-[var(--on-surface)] ff-tabular leading-tight">
              {{ s.weekly_recovered_learning_sessions }} phiên
            </div>

            <div class="mt-3 flex items-center justify-between gap-2 border-t border-[var(--hairline-subtle)] pt-2.5 text-xs text-[var(--on-surface-variant)] ff-tabular">
              <span class="truncate">Điểm tập trung TB</span>
              <span class="shrink-0 font-medium text-[var(--on-surface)]">
                {{ focusScoreDisplay() }}
              </span>
            </div>
          </article>
        </div>
      } @else {
        <div class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-5 py-4 text-[13px] text-[var(--on-surface-variant)]">
          @if (error()) {
            Chưa thể hiển thị các chỉ số vì dữ liệu tổng quan chưa tải được. Hãy thử tải lại báo cáo.
          } @else {
            Chưa có dữ liệu tổng quan cho bộ lọc hiện tại.
          }
        </div>
      }
    </section>
  `,
})
export class AnalyticsKpiStripComponent {
  readonly summary = input<AnalyticsSummaryResponse | null>(null);
  readonly loading = input<boolean>(false);
  readonly error = input<AnalyticsApiError | null>(null);

  protected readonly skeletonSlots = [0, 1, 2, 3];

  protected readonly completionMet = computed(
    () => (this.summary()?.task_completion_rate ?? 0) >= 90
  );

  protected readonly adherenceMet = computed(
    () => (this.summary()?.plan_adherence_rate ?? 0) >= 80
  );

  protected readonly completionRateDisplay = computed(() => {
    const s = this.summary();
    if (!s || (s.total_tasks_count ?? 0) === 0) return '—';
    return this.formatPercent(s.task_completion_rate);
  });

  protected readonly adherenceRateDisplay = computed(() => {
    const s = this.summary();
    if (
      !s ||
      ((s.total_tasks_count ?? 0) === 0 &&
        (s.total_focused_hours ?? 0) === 0 &&
        (s.plan_adherence_rate ?? 0) === 0)
    ) {
      return '—';
    }
    return this.formatPercent(s.plan_adherence_rate);
  });

  protected readonly focusScoreDisplay = computed(() => {
    const s = this.summary();
    if (
      !s ||
      s.average_focus_score === null ||
      s.average_focus_score === undefined ||
      (s.average_focus_score === 0 && (s.total_focused_hours ?? 0) === 0)
    ) {
      return '—';
    }
    return `${this.formatNum(s.average_focus_score)}/100`;
  });

  protected formatNum(val: number): string {
    return Number.isInteger(val) ? String(val) : val.toFixed(1);
  }

  protected formatOptionalNum(val: number | null | undefined): string {
    return val === null || val === undefined ? '—' : this.formatNum(val);
  }

  protected formatPercent(val: number | null | undefined): string {
    return val === null || val === undefined ? '—' : `${this.formatNum(val)}%`;
  }
}

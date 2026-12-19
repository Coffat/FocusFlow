import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { AnalyticsApiError, AnalyticsSummaryResponse } from '../models/analytics.model';

@Component({
  selector: 'app-analytics-kpi-strip',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section aria-label="Chỉ số học tập">
      @if (loading() && !summary()) {
        <div
          data-testid="kpi-strip-skeleton"
          class="rounded-xl border border-[var(--outline-variant)] bg-[var(--outline-variant)] grid grid-cols-2 lg:grid-cols-4 gap-px overflow-hidden animate-pulse"
        >
          @for (slot of skeletonSlots; track slot) {
            <div class="bg-[var(--surface-container-lowest)] p-5 space-y-2.5">
              <div class="h-3 w-24 rounded bg-[var(--surface-container-high)]"></div>
              <div class="h-8 w-20 rounded bg-[var(--surface-container-high)]"></div>
              <div class="h-3 w-32 rounded bg-[var(--surface-container-low)]"></div>
            </div>
          }
        </div>
      } @else if (summary()) {
        <!-- Unified 4-Column Hairline Metric Strip -->
        <div
          class="rounded-xl border border-[var(--outline-variant)] bg-[var(--outline-variant)] grid grid-cols-2 lg:grid-cols-4 gap-px overflow-hidden"
        >
          <!-- Column 1: Total Focused Hours + Weekly & Streak Subtext -->
          <div
            class="bg-[var(--surface-container-lowest)] px-5 py-4 sm:px-6 sm:py-5 flex flex-col justify-between gap-2 min-w-0"
          >
            <span class="text-[12px] font-medium text-[var(--on-surface-variant)]">
              Tổng thời gian học
            </span>
            <div class="flex items-baseline gap-1.5" data-testid="kpi-total-hours">
              <span
                class="font-sans text-[28px] leading-[1.15] font-semibold tracking-tight text-[var(--on-surface)] tabular-nums"
              >
                {{ formatOptionalNum(summary()?.total_focused_hours) }}
              </span>
              <span class="text-[13px] font-medium text-[var(--on-surface-variant)]">giờ</span>
            </div>
            <p class="text-[12px] text-[var(--on-surface-variant)] leading-snug tabular-nums">
              Tuần này {{ formatOptionalNum(summary()?.weekly_study_hours) }} giờ · Chuỗi
              <span class="font-medium text-[var(--on-surface)]" data-testid="kpi-streak">
                {{ summary()?.active_streak_days ?? '—' }} ngày
              </span>
            </p>
          </div>

          <!-- Column 2: Task Completion Rate -->
          <div
            class="bg-[var(--surface-container-lowest)] px-5 py-4 sm:px-6 sm:py-5 flex flex-col justify-between gap-2 min-w-0"
          >
            <span class="text-[12px] font-medium text-[var(--on-surface-variant)]">
              Nhiệm vụ hoàn thành
            </span>
            <div data-testid="kpi-completion-rate">
              <span
                class="font-sans text-[28px] leading-[1.15] font-semibold tracking-tight tabular-nums"
                [style.color]="completionMet() ? 'var(--primary)' : 'var(--on-surface)'"
              >
                {{ completionRateDisplay() }}
              </span>
            </div>
            <p class="text-[12px] text-[var(--on-surface-variant)] leading-snug tabular-nums">
              @if ((summary()?.total_tasks_count ?? 0) === 0) {
                Chưa có nhiệm vụ · Mục tiêu 90%
              } @else {
                {{ summary()?.completed_tasks_count ?? '—' }} /
                {{ summary()?.total_tasks_count ?? '—' }} nhiệm vụ ·
                <span [style.color]="completionMet() ? 'var(--primary)' : 'var(--on-surface-variant)'">
                  {{ completionMet() ? 'Đạt mục tiêu' : 'Mục tiêu 90%' }}
                </span>
              }
            </p>
          </div>

          <!-- Column 3: Plan Adherence Rate -->
          <div
            class="bg-[var(--surface-container-lowest)] px-5 py-4 sm:px-6 sm:py-5 flex flex-col justify-between gap-2 min-w-0"
          >
            <span class="text-[12px] font-medium text-[var(--on-surface-variant)]">
              Bám sát lịch học
            </span>
            <div data-testid="kpi-adherence-rate">
              <span
                class="font-sans text-[28px] leading-[1.15] font-semibold tracking-tight tabular-nums"
                [style.color]="adherenceMet() ? 'var(--primary)' : 'var(--on-surface)'"
              >
                {{ adherenceRateDisplay() }}
              </span>
            </div>
            <p class="text-[12px] text-[var(--on-surface-variant)] leading-snug">
              <span [style.color]="adherenceMet() ? 'var(--primary)' : 'var(--on-surface-variant)'">
                {{ adherenceMet() ? 'Đạt mục tiêu' : 'Mục tiêu 80%' }}
              </span>
              · Đúng lịch tuần
            </p>
          </div>

          <!-- Column 4: Recovered Study Sessions + Average Focus Score Subtext -->
          <div
            class="bg-[var(--surface-container-lowest)] px-5 py-4 sm:px-6 sm:py-5 flex flex-col justify-between gap-2 min-w-0"
          >
            <span class="text-[12px] font-medium text-[var(--on-surface-variant)]">
              Buổi học phục hồi
            </span>
            <div class="flex items-baseline gap-1.5" data-testid="kpi-wrls">
              <span
                class="font-sans text-[28px] leading-[1.15] font-semibold tracking-tight text-[var(--on-surface)] tabular-nums"
              >
                {{ summary()?.weekly_recovered_learning_sessions ?? '—' }}
              </span>
              <span class="text-[13px] font-medium text-[var(--on-surface-variant)]">phiên</span>
            </div>
            <p class="text-[12px] text-[var(--on-surface-variant)] leading-snug tabular-nums">
              Tập trung TB
              <span class="font-medium text-[var(--on-surface)]" data-testid="kpi-focus-score">
                {{ focusScoreDisplay() }}
              </span>
            </p>
          </div>
        </div>
      } @else {
        <div
          class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-5 text-[13px] text-[var(--on-surface-variant)]"
        >
          @if (error()) {
            Chưa thể hiển thị các chỉ số vì dữ liệu tổng quan chưa tải được. Hãy thử tải lại báo
            cáo.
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
    () => (this.summary()?.task_completion_rate ?? 0) >= 90,
  );

  protected readonly adherenceMet = computed(
    () => (this.summary()?.plan_adherence_rate ?? 0) >= 80,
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
    return `${this.formatNum(s.average_focus_score)} / 100`;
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

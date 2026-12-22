import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { DayStudyDistribution } from '../models/dashboard.model';

function formatHoursValue(hours: number): string {
  if (!Number.isFinite(hours) || hours <= 0) {
    return '0';
  }
  const rounded = Math.round(hours * 10) / 10;
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
}

@Component({
  selector: 'app-dashboard-activity-chart',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  styles: [':host { display: block; width: 100%; }'],
  template: `
    <section
      aria-labelledby="dashboard-activity-chart-heading"
      data-testid="dashboard-activity-chart"
      class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-5 sm:p-6"
    >
      <!-- Header -->
      <div class="mb-6 flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <h3
            id="dashboard-activity-chart-heading"
            class="m-0 font-sans text-base sm:text-lg font-semibold tracking-tight text-[var(--on-surface)]"
          >
            Phân bổ giờ học theo tuần
          </h3>
          <p
            data-testid="activity-chart-subtitle"
            class="m-0 mt-0.5 text-xs sm:text-sm text-[var(--on-surface-variant)]"
          >
            Tổng hợp 7 ngày gần nhất &middot;
            <span class="ff-tabular font-medium text-[var(--on-surface)]">{{ totalHoursText() }}</span>
          </p>
        </div>

        <span
          data-testid="activity-chart-total-badge"
          class="inline-flex items-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-3 py-1 ff-tabular text-xs font-medium text-[var(--on-surface)]"
        >
          {{ totalHoursText() }}
        </span>
      </div>

      <!-- Pill Bar Chart Container with Guidelines -->
      <div class="relative flex h-48 w-full flex-col justify-end pt-6 pb-2">
        <!-- Max Scale Dashed Guideline -->
        <div
          class="pointer-events-none absolute left-0 right-0 top-6 flex items-center justify-end border-b border-dashed border-[var(--hairline)]"
        >
          <span
            class="-translate-y-1/2 bg-[var(--surface-container-lowest)] pl-1.5 ff-tabular text-[11px] text-[var(--on-surface-variant)]"
          >
            {{ maxScaleLabel() }}
          </span>
        </div>

        <!-- Mid Scale Dashed Guideline -->
        <div
          class="pointer-events-none absolute left-0 right-0 top-24 flex items-center justify-end border-b border-dashed border-[var(--hairline)]"
        >
          <span
            class="-translate-y-1/2 bg-[var(--surface-container-lowest)] pl-1.5 ff-tabular text-[11px] text-[var(--on-surface-variant)]"
          >
            {{ midScaleLabel() }}
          </span>
        </div>

        <!-- 0.0h Baseline -->
        <div
          class="pointer-events-none absolute left-0 right-0 bottom-8 border-b border-[var(--outline-variant)]"
        ></div>

        <!-- 7 Columns Grid -->
        <div class="relative z-10 grid h-36 grid-cols-7 items-end gap-2 px-2">
          @for (item of distribution(); track item.day) {
            <div
              tabindex="0"
              [attr.aria-label]="item.fullDayName + ': ' + formatBarHours(item.hours) + ' giờ'"
              class="group flex h-full flex-col items-center justify-end rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2"
            >
              <!-- Hover / Focus / Today Readout -->
              <span
                class="mb-1 ff-tabular text-xs transition-opacity duration-150"
                [class]="
                  item.isToday
                    ? 'opacity-100 font-semibold text-[var(--primary)]'
                    : 'opacity-0 font-medium text-[var(--on-surface)] group-hover:opacity-100 group-focus-visible:opacity-100'
                "
              >
                {{ formatBarHours(item.hours) }}h
              </span>

              <!-- Pill Bar Track -->
              <div
                class="flex h-full w-5 sm:w-7 flex-col justify-end rounded-full bg-[var(--surface-container-low)] p-0.5 transition-colors duration-150 group-hover:bg-[var(--surface-container)]"
              >
                <div
                  class="w-full rounded-full transition-all duration-150"
                  [style.height.%]="getBarPercent(item.hours)"
                  [class]="
                    item.isToday
                      ? 'bg-[var(--primary)]'
                      : 'bg-[var(--surface-dim)] group-hover:bg-[var(--primary-container)] group-focus-visible:bg-[var(--primary-container)]'
                  "
                ></div>
              </div>

              <!-- Day Label -->
              <div class="mt-2 text-center">
                <span
                  class="text-xs transition-colors duration-150"
                  [class]="
                    item.isToday
                      ? 'font-semibold text-[var(--primary)]'
                      : 'font-medium text-[var(--on-surface-variant)] group-hover:text-[var(--on-surface)]'
                  "
                >
                  {{ item.day }}
                </span>
              </div>
            </div>
          }
        </div>
      </div>
    </section>
  `,
})
export class DashboardActivityChartComponent {
  readonly distribution = input<DayStudyDistribution[]>([]);

  readonly totalHours = computed(() =>
    this.distribution().reduce(
      (sum, item) => sum + (Number.isFinite(item.hours) && item.hours > 0 ? item.hours : 0),
      0
    )
  );

  readonly totalHoursText = computed(() => `${formatHoursValue(this.totalHours())} giờ`);

  readonly maxScale = computed(() => {
    const highest = this.distribution().reduce(
      (max, item) => (Number.isFinite(item.hours) && item.hours > max ? item.hours : max),
      0
    );
    return Math.max(4, Math.ceil(highest));
  });

  readonly maxScaleLabel = computed(() => `${this.maxScale().toFixed(1)}h`);
  readonly midScaleLabel = computed(() => `${(this.maxScale() / 2).toFixed(1)}h`);

  formatBarHours(hours: number): string {
    return formatHoursValue(hours);
  }

  getBarPercent(hours: number): number {
    if (!Number.isFinite(hours) || hours <= 0) {
      return 0;
    }
    const scale = this.maxScale();
    return Math.min(100, Math.round((hours / scale) * 100));
  }
}

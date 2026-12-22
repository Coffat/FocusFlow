import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DashboardKpi } from '../models/dashboard.model';

@Component({
  selector: 'app-dashboard-kpi-grid',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  styles: [':host { display: block; width: 100%; }'],
  template: `
    <!-- Desktop compact hairline summary card -->
    <section
      aria-label="Tiến độ học tập"
      class="hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 lg:block"
    >
      <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 class="m-0 font-sans text-xl font-semibold text-[var(--on-surface)]">Tiến độ học tập</h2>
        <a
          routerLink="/analytics"
          data-testid="kpi-desktop-analytics-link"
          class="inline-flex min-h-11 items-center rounded-lg px-2 text-sm font-medium text-[var(--primary)] transition-colors duration-150 hover:text-[var(--primary-container)] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 no-underline"
        >
          Xem báo cáo
        </a>
      </div>

      <dl class="m-0 mt-4 grid grid-cols-2 gap-x-6 gap-y-3">
        <div class="border-t border-[var(--hairline-subtle)] pt-3">
          <dt class="text-xs text-[var(--on-surface-variant)]">Giờ học tháng này</dt>
          <dd class="m-0 mt-1 ff-tabular text-lg font-semibold text-[var(--on-surface)]">
            {{ kpi().monthlyHours }} giờ
          </dd>
        </div>
        <div class="border-t border-[var(--hairline-subtle)] pt-3">
          <dt class="text-xs text-[var(--on-surface-variant)]">Chuỗi liên tục</dt>
          <dd class="m-0 mt-1 ff-tabular text-lg font-semibold text-[var(--on-surface)]">
            {{ kpi().streakDays }} ngày
          </dd>
        </div>
        <div class="border-t border-[var(--hairline-subtle)] pt-3">
          <dt class="text-xs text-[var(--on-surface-variant)]">Bám sát lịch</dt>
          <dd class="m-0 mt-1 ff-tabular text-lg font-semibold text-[var(--on-surface)]">
            {{ kpi().adherenceRate }}%
          </dd>
        </div>
        <div class="border-t border-[var(--hairline-subtle)] pt-3">
          <dt class="text-xs text-[var(--on-surface-variant)]">Hoàn tất tháng này</dt>
          <dd class="m-0 mt-1 ff-tabular text-lg font-semibold text-[var(--on-surface)]">
            {{ kpi().pomodoroCompleted }} phiên
          </dd>
        </div>
      </dl>
    </section>

    <!-- Mobile & Tablet (<1024px) KPI section with accessible Analytics link -->
    <section
      aria-label="Tiến độ học tập"
      class="flex flex-col gap-3 lg:hidden"
    >
      <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <h2 class="m-0 font-sans text-lg font-semibold text-[var(--on-surface)]">Tiến độ học tập</h2>
        <a
          routerLink="/analytics"
          data-testid="kpi-mobile-analytics-link"
          class="inline-flex min-h-11 items-center rounded-lg px-2 text-sm font-medium text-[var(--primary)] transition-colors duration-150 hover:text-[var(--primary-container)] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 no-underline"
        >
          Xem báo cáo
        </a>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 items-stretch">
        <!-- Card 1: Tổng giờ tháng -->
        <article
          class="flex h-full flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 transition-colors duration-150 hover:border-[var(--outline)]"
        >
          <div>
            <p class="m-0 text-xs font-medium text-[var(--on-surface-variant)]">Tổng giờ tháng</p>
            <div class="mt-2 flex items-baseline gap-1.5">
              <span class="ff-tabular text-2xl font-semibold tracking-tight text-[var(--on-surface)]">
                {{ kpi().monthlyHours }}h
              </span>
              @if (kpi().monthlyTarget > 0) {
                <span class="ff-tabular text-xs font-medium text-[var(--on-surface-variant)]">
                  / {{ kpi().monthlyTarget }}h
                </span>
              }
            </div>
          </div>

          <div class="mt-3 space-y-2 border-t border-[var(--hairline-subtle)] pt-2.5">
            <div class="flex items-center justify-between gap-2 text-xs text-[var(--on-surface-variant)]">
              <span class="ff-tabular font-medium text-[var(--on-surface)]">{{ monthlyPercent() }}% mục tiêu</span>
              <span class="ff-tabular">Cam kết {{ kpi().weeklyCommitment }}h/tuần</span>
            </div>
            <div class="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-container-low)]">
              <div
                class="h-full rounded-full bg-[var(--primary)] transition-[width] duration-300"
                [style.width.%]="monthlyPercent()"
              ></div>
            </div>
          </div>
        </article>

        <!-- Card 2: Chuỗi liên tục -->
        <article
          class="flex h-full flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 transition-colors duration-150 hover:border-[var(--outline)]"
        >
          <div>
            <p class="m-0 text-xs font-medium text-[var(--on-surface-variant)]">Chuỗi liên tục</p>
            <div class="mt-2 flex items-baseline gap-1.5">
              <span class="ff-tabular text-2xl font-semibold tracking-tight text-[var(--on-surface)]">
                {{ kpi().streakDays }} ngày
              </span>
            </div>
          </div>

          <div class="mt-3 border-t border-[var(--hairline-subtle)] pt-2.5 text-xs text-[var(--on-surface-variant)]">
            <span class="ff-tabular font-medium text-[var(--on-surface)]">
              Kỷ lục: {{ kpi().streakRecord }} ngày
            </span>
          </div>
        </article>

        <!-- Card 3: Tỷ lệ bám sát lịch -->
        <article
          class="flex h-full flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 transition-colors duration-150 hover:border-[var(--outline)]"
        >
          <div>
            <p class="m-0 text-xs font-medium text-[var(--on-surface-variant)]">Tỷ lệ bám sát lịch</p>
            <div class="mt-2 flex items-baseline gap-2">
              <span class="ff-tabular text-2xl font-semibold tracking-tight text-[var(--on-surface)]">
                {{ kpi().adherenceRate }}%
              </span>
              @if (adherenceDeltaLabel(); as delta) {
                <span
                  class="inline-flex items-center rounded-full border px-2 py-0.5 ff-tabular text-xs font-medium"
                  [class]="
                    kpi().adherenceChange > 0
                      ? 'border-[var(--primary)]/25 bg-[var(--primary-soft)] text-[var(--primary)]'
                      : 'border-[var(--warning)]/25 bg-[var(--warning-soft)] text-[var(--warning)]'
                  "
                >
                  {{ delta }}
                </span>
              }
            </div>
          </div>

          <div class="mt-3 space-y-2 border-t border-[var(--hairline-subtle)] pt-2.5">
            <div class="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-container-low)]">
              <div
                class="h-full rounded-full bg-[var(--primary)] transition-[width] duration-300"
                [style.width.%]="clampedAdherence()"
              ></div>
            </div>
          </div>
        </article>

        <!-- Card 4: Phiên học hoàn tất -->
        <article
          class="flex h-full flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 transition-colors duration-150 hover:border-[var(--outline)]"
        >
          <div>
            <p class="m-0 text-xs font-medium text-[var(--on-surface-variant)]">Phiên học hoàn tất</p>
            <div class="mt-2 flex items-baseline gap-1.5">
              <span class="ff-tabular text-2xl font-semibold tracking-tight text-[var(--on-surface)]">
                {{ kpi().pomodoroCompleted }} phiên
              </span>
              <span class="text-xs font-medium text-[var(--on-surface-variant)]">trong tháng</span>
            </div>
          </div>

          <div class="mt-3 space-y-2 border-t border-[var(--hairline-subtle)] pt-2.5">
            <div class="flex items-center justify-between gap-2 text-xs text-[var(--on-surface-variant)]">
              <span class="ff-tabular font-medium text-[var(--on-surface)]">
                ~{{ kpi().pomodoroDeepWorkHours }}h Deep Work
              </span>
              <span class="ff-tabular">{{ clampedPomodoroRate() }}%</span>
            </div>
            <div class="h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-container-low)]">
              <div
                class="h-full rounded-full bg-[var(--primary)] transition-[width] duration-300"
                [style.width.%]="clampedPomodoroRate()"
              ></div>
            </div>
          </div>
        </article>
      </div>
    </section>
  `,
})
export class DashboardKpiGridComponent {
  readonly kpi = input.required<DashboardKpi>();

  readonly monthlyPercent = computed(() => {
    const k = this.kpi();
    if (!k || !k.monthlyTarget) return 0;
    return Math.min(100, Math.max(0, Math.round((k.monthlyHours / k.monthlyTarget) * 100)));
  });

  readonly clampedAdherence = computed(() =>
    Math.min(100, Math.max(0, Math.round(this.kpi().adherenceRate)))
  );

  readonly clampedPomodoroRate = computed(() =>
    Math.min(100, Math.max(0, Math.round(this.kpi().pomodoroTargetRate)))
  );

  readonly adherenceDeltaLabel = computed<string | null>(() => {
    const delta = this.kpi().adherenceChange;
    if (!Number.isFinite(delta) || delta === 0) {
      return null;
    }
    const rounded = Math.round(delta * 10) / 10;
    return rounded > 0 ? `+${rounded}%` : `${rounded}%`;
  });
}

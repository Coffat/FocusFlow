import { Component, ChangeDetectionStrategy, input, computed } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DashboardKpi } from '../models/dashboard.model';
import { KpiCardComponent } from '../../../shared/components/kpi-card/kpi-card.component';

@Component({
  selector: 'app-dashboard-kpi-grid',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [KpiCardComponent, RouterLink],
  styles: [':host { display: block; width: 100%; }'],
  template: `
    <section
      aria-label="Tiến độ học tập"
      class="hidden rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6 lg:block"
    >
      <div class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
        <h2 class="m-0 font-serif text-xl font-semibold text-[var(--on-surface)]">Tiến độ học tập</h2>
        <a
          routerLink="/analytics"
          class="rounded text-sm font-medium text-[var(--primary)] hover:underline focus-visible:ring-2 focus-visible:ring-[var(--ring)]"
        >Xem báo cáo</a>
      </div>

      <dl class="m-0 mt-4 grid grid-cols-2 gap-x-6 gap-y-3">
        <div class="border-t border-[var(--hairline-subtle)] pt-3">
          <dt class="text-xs text-[var(--on-surface-variant)]">Giờ học tháng này</dt>
          <dd class="m-0 mt-1 text-lg font-semibold tabular-nums text-[var(--on-surface)]">
            {{ kpi().monthlyHours }} giờ
          </dd>
        </div>
        <div class="border-t border-[var(--hairline-subtle)] pt-3">
          <dt class="text-xs text-[var(--on-surface-variant)]">Chuỗi liên tục</dt>
          <dd class="m-0 mt-1 text-lg font-semibold tabular-nums text-[var(--on-surface)]">
            {{ kpi().streakDays }} ngày
          </dd>
        </div>
        <div class="border-t border-[var(--hairline-subtle)] pt-3">
          <dt class="text-xs text-[var(--on-surface-variant)]">Bám sát lịch</dt>
          <dd class="m-0 mt-1 text-lg font-semibold tabular-nums text-[var(--on-surface)]">
            {{ kpi().adherenceRate }}%
          </dd>
        </div>
        <div class="border-t border-[var(--hairline-subtle)] pt-3">
          <dt class="text-xs text-[var(--on-surface-variant)]">Hoàn tất tháng này</dt>
          <dd class="m-0 mt-1 text-lg font-semibold tabular-nums text-[var(--on-surface)]">
            {{ kpi().pomodoroCompleted }} phiên
          </dd>
        </div>
      </dl>
    </section>

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-stretch lg:hidden">
      <!-- Card 1: Tổng giờ tháng -->
      <app-kpi-card
        label="Tổng giờ tháng"
        [value]="kpi().monthlyHours + 'h'"
        [target]="kpi().monthlyTarget + 'h'"
        icon="clock"
        tone="moss"
        [progress]="monthlyPercent()"
        [subtitle]="monthlyPercent() + '% mục tiêu'"
        [footerText]="'Cam kết ' + kpi().weeklyCommitment + 'h/tuần'"
      />

      <!-- Card 2: Chuỗi liên tục -->
      <app-kpi-card
        label="Chuỗi liên tục"
        [value]="kpi().streakDays + ' ngày'"
        icon="flame"
        tone="amber"
        [subtitle]="'Kỷ lục: ' + kpi().streakRecord + ' ngày'"
        footerText="Hôm nay: Đã học"
      />

      <!-- Card 3: Tỷ lệ bám sát lịch -->
      <app-kpi-card
        label="Tỷ lệ bám sát lịch"
        [value]="kpi().adherenceRate + '%'"
        [delta]="'+' + kpi().adherenceChange + '%'"
        trend="up"
        icon="target"
        tone="emerald"
        [progress]="kpi().adherenceRate"
        subtitle="Adaptive AI"
        footerText="Độ chính xác cao"
      />

      <!-- Card 4: Phiên học hoàn tất -->
      <app-kpi-card
        label="Phiên học hoàn tất"
        [value]="kpi().pomodoroCompleted + ' phiên'"
        target="Trong tháng"
        icon="timer"
        tone="moss"
        [progress]="kpi().pomodoroTargetRate"
        [subtitle]="'~' + kpi().pomodoroDeepWorkHours + 'h Deep Work'"
        [footerText]="kpi().pomodoroTargetRate + '%'"
      />
    </div>
  `,
})
export class DashboardKpiGridComponent {
  readonly kpi = input.required<DashboardKpi>();

  readonly monthlyPercent = computed(() => {
    const k = this.kpi();
    if (!k || !k.monthlyTarget) return 0;
    return Math.min(100, Math.round((k.monthlyHours / k.monthlyTarget) * 100));
  });
}

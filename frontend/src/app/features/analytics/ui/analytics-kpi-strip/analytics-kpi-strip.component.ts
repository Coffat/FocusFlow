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
import { AnalyticsApiError, AnalyticsSummaryResponse } from '../../models/analytics.model';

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
  templateUrl: './analytics-kpi-strip.component.html',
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

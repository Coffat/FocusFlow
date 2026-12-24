import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { DashboardKpi } from '../../models/dashboard.model';

@Component({
  selector: 'app-dashboard-kpi-grid',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  styleUrl: './dashboard-kpi-grid.component.scss',
  templateUrl: './dashboard-kpi-grid.component.html',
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

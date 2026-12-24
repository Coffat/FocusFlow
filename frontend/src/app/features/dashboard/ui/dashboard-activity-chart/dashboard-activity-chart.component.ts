import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { DayStudyDistribution } from '../../models/dashboard.model';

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
  styleUrl: './dashboard-activity-chart.component.scss',
  templateUrl: './dashboard-activity-chart.component.html',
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

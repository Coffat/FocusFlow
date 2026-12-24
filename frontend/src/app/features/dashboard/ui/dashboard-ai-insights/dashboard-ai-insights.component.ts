import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  ArrowRight,
  Brain,
  Check,
  Clock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  TrendingDown,
  TrendingUp,
} from 'lucide-angular';
import { DashboardAdaptationStatus, DashboardAiInsight } from '../../models/dashboard.model';
import { AiInsightBannerComponent } from '../ai-insight-banner/ai-insight-banner.component';

const PLACEHOLDER_PEAK_VALUES = new Set([
  '',
  '--:--',
  '--:-- - --:--',
  'n/a',
  'chưa có dữ liệu',
]);

@Component({
  selector: 'app-dashboard-ai-insights',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, AiInsightBannerComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Brain,
        Check,
        Clock,
        ArrowRight,
        TrendingUp,
        TrendingDown,
      }),
    },
  ],
  styleUrl: './dashboard-ai-insights.component.scss',
  templateUrl: './dashboard-ai-insights.component.html',
})
export class DashboardAiInsightsComponent {
  readonly insight = input<DashboardAiInsight | null>(null);
  readonly adaptation = input<DashboardAdaptationStatus | null>(null);
  readonly openAdaptation = output<void>();

  readonly validPeakHours = computed<string | null>(() => {
    const raw = (this.insight()?.peakHourRange ?? '').trim();
    if (!raw || PLACEHOLDER_PEAK_VALUES.has(raw.toLowerCase())) {
      return null;
    }
    if (raw.includes('--:--')) {
      return null;
    }
    return raw;
  });

  readonly efficiencyLabel = computed<{ text: string; isPositive: boolean } | null>(() => {
    const change = this.insight()?.efficiencyChange;
    if (change === undefined || !Number.isFinite(change) || change === 0) {
      return null;
    }
    const rounded = Math.round(change * 10) / 10;
    return {
      text: rounded > 0 ? `+${rounded}% hiệu suất` : `${rounded}% hiệu suất`,
      isPositive: rounded > 0,
    };
  });

  onOpenAdaptation(): void {
    this.openAdaptation.emit();
  }
}

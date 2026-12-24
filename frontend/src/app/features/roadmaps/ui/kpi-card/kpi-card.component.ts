import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
} from '@angular/core';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  TrendingUp,
  TrendingDown,
  Minus,
} from 'lucide-angular';

export type KpiTrend = 'up' | 'down' | 'neutral';
export type KpiTone = 'moss' | 'amber' | 'slate' | 'purple' | 'emerald';

@Component({
  selector: 'app-kpi-card',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        TrendingUp,
        TrendingDown,
        Minus,
      }),
    },
  ],
  templateUrl: './kpi-card.component.html',
  styleUrl: './kpi-card.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class KpiCardComponent {
  readonly label = input.required<string>();
  readonly value = input.required<string | number>();
  readonly target = input<string | number>();
  readonly delta = input<string | number>();
  readonly trend = input<KpiTrend>('neutral');
  readonly tone = input<KpiTone>('moss');
  readonly progress = input<number>();
  readonly subtitle = input<string>();
  readonly footerText = input<string>();

  readonly toneBarColor = computed<string>(() => {
    switch (this.tone()) {
      case 'amber':
        return '#D97706';
      case 'purple':
        return '#7C3AED';
      case 'slate':
        return '#64748B';
      case 'emerald':
        return '#10B981';
      case 'moss':
      default:
        return '#246B4A';
    }
  });

  readonly trendIconName = computed<string>(() => {
    switch (this.trend()) {
      case 'up':
        return 'trending-up';
      case 'down':
        return 'trending-down';
      case 'neutral':
      default:
        return 'minus';
    }
  });
}

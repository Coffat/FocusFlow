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
import { DashboardAdaptationStatus, DashboardAiInsight } from '../models/dashboard.model';
import { AiInsightBannerComponent } from '../../../shared/components/ai-insight-banner/ai-insight-banner.component';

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
  styles: [':host { display: block; width: 100%; }'],
  template: `
    <div class="flex flex-col gap-6">
      @if (insight(); as ins) {
        <section
          aria-labelledby="dashboard-ai-insight-heading"
          data-testid="dashboard-ai-insight-card"
          class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-5 sm:p-6"
        >
          <div class="mb-3 flex flex-wrap items-start justify-between gap-2.5">
            <div class="flex items-center gap-2.5">
              <div
                class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--primary-soft)] text-[var(--primary)]"
                aria-hidden="true"
              >
                <lucide-icon name="brain" [size]="18"></lucide-icon>
              </div>
              <div>
                <span class="block text-xs font-medium text-[var(--primary)]">
                  Gợi ý học tập thông minh
                </span>
                <h3
                  id="dashboard-ai-insight-heading"
                  class="m-0 font-sans text-sm sm:text-base font-semibold leading-snug text-[var(--on-surface)]"
                >
                  Phân tích Nhận thức &amp; Hiệu suất
                </h3>
              </div>
            </div>

            <span
              class="inline-flex shrink-0 items-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium text-[var(--on-surface-variant)]"
            >
              Chu kỳ tự học
            </span>
          </div>

          @if (validPeakHours() || efficiencyLabel()) {
            <div class="mb-3 flex flex-wrap items-center gap-2">
              @if (validPeakHours(); as peak) {
                <span
                  data-testid="ai-insight-peak-hours"
                  class="inline-flex items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-2.5 py-1 ff-tabular text-xs font-medium text-[var(--on-surface)]"
                >
                  <lucide-icon name="clock" [size]="13" class="shrink-0 text-[var(--primary)]" aria-hidden="true"></lucide-icon>
                  <span>Giờ tập trung: {{ peak }}</span>
                </span>
              }

              @if (efficiencyLabel(); as eff) {
                <span
                  data-testid="ai-insight-efficiency-badge"
                  class="inline-flex items-center gap-1 rounded-full border px-2.5 py-1 ff-tabular text-xs font-medium"
                  [class]="
                    eff.isPositive
                      ? 'border-[var(--primary)]/25 bg-[var(--primary-soft)] text-[var(--primary)]'
                      : 'border-[var(--warning)]/25 bg-[var(--warning-soft)] text-[var(--warning)]'
                  "
                >
                  <lucide-icon
                    [name]="eff.isPositive ? 'trending-up' : 'trending-down'"
                    [size]="13"
                    aria-hidden="true"
                  ></lucide-icon>
                  <span>{{ eff.text }}</span>
                </span>
              }
            </div>
          }

          <p class="m-0 text-sm leading-relaxed text-[var(--on-surface-variant)]">
            {{ ins.summary }}
          </p>

          @if (ins.recommendations.length > 0) {
            <div class="mt-3.5 space-y-1.5 border-t border-[var(--hairline)] pt-3">
              <span class="block text-xs font-medium text-[var(--on-surface)]">
                Khuyến nghị dành cho bạn
              </span>
              @for (rec of ins.recommendations; track $index) {
                <div class="flex items-start gap-2 text-xs leading-relaxed text-[var(--on-surface-variant)]">
                  <lucide-icon
                    name="check"
                    [size]="14"
                    class="mt-0.5 shrink-0 text-[var(--primary)]"
                    aria-hidden="true"
                  ></lucide-icon>
                  <span>{{ rec }}</span>
                </div>
              }
            </div>
          }

          <div class="mt-4 flex justify-end border-t border-[var(--hairline-subtle)] pt-3">
            <a
              routerLink="/analytics"
              [queryParams]="{ tab: 'weekly' }"
              data-testid="ai-insight-analytics-link"
              class="inline-flex min-h-11 items-center gap-1.5 rounded-full px-3 text-xs font-semibold text-[var(--primary)] transition-colors duration-150 hover:bg-[var(--primary-soft)] hover:text-[var(--primary-container)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--ring)] focus-visible:ring-offset-2 no-underline"
            >
              <span>Xem phân tích chi tiết</span>
              <lucide-icon name="arrow-right" [size]="14" aria-hidden="true"></lucide-icon>
            </a>
          </div>
        </section>
      }

      @if (adaptation(); as adapt) {
        @if (adapt.needsAttention || adapt.hasDominoShift) {
          <app-ai-insight-banner
            type="domino_shift"
            title="Tự động điều chỉnh lịch học"
            [message]="adapt.alertMessage"
            [complianceBadge]="adapt.affectedTasksCount + ' bài tự dịch chuyển'"
            [metadata]="{ reason: adapt.rescheduleReason }"
            actionLabel="Sắp xếp lại lịch học"
            (actionClick)="onOpenAdaptation()"
          />
        }
      }
    </div>
  `,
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

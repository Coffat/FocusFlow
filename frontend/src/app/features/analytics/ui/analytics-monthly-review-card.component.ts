import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';

import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import type { AnalyticsApiError, WeeklyReviewResponseDTO } from '../models/analytics.model';
import { describeTarget, parseActionItems, trendLabel } from '../utils/review.presenter';

/**
 * Monthly SRL review: trend vs previous month, how many weekly commitments were kept, Prove
 * results and proficient-concept movement. Numbers are deterministic; the text is only phrasing.
 */
@Component({
  selector: 'app-analytics-monthly-review-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ErrorStateComponent],
  template: `
    <section
      class="@container overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
      aria-labelledby="monthly-review-heading"
      data-testid="monthly-review-card"
    >
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--outline-variant)] px-4 py-4 sm:px-6">
        <div>
          <h2 id="monthly-review-heading" class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
            Đánh giá tháng {{ monthLabel() }}
          </h2>
          <p class="text-[12px] text-[var(--on-surface-variant)]">
            Nhìn lại xu hướng cả tháng và mức độ giữ cam kết hằng tuần.
          </p>
        </div>
        <button
          type="button"
          data-testid="generate-monthly-review-btn"
          [disabled]="generating() || !roadmapId()"
          (click)="onGenerate()"
          class="inline-flex min-h-10 items-center rounded-lg bg-[var(--primary)] px-4 py-2 text-[13px] font-medium text-[var(--on-primary)] hover:bg-[var(--primary-container)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)] disabled:cursor-not-allowed disabled:opacity-50"
        >
          {{ generating() ? 'Đang tổng hợp...' : review() ? 'Cập nhật đánh giá tháng' : 'Tạo đánh giá tháng' }}
        </button>
      </div>

      <div class="space-y-4 px-4 py-4 sm:px-6 sm:py-5">
        @if (error(); as err) {
          <ff-error-state data-testid="monthly-review-error" title="Không thể tạo Đánh giá Tháng" [message]="err.message" />
        }
        @if (review(); as rev) {
          <dl class="grid grid-cols-2 gap-3 @xl:grid-cols-4" data-testid="monthly-review-metrics">
            @for (m of metrics(); track m.label) {
              <div class="rounded-lg border border-[var(--outline-variant)] px-3 py-2">
                <dt class="text-[11px] text-[var(--on-surface-variant)]">{{ m.label }}</dt>
                <dd class="text-[15px] font-semibold text-[var(--on-surface)] tabular-nums">{{ m.value }}</dd>
              </div>
            }
          </dl>
          <p class="text-[13px] text-[var(--on-surface)] leading-relaxed">{{ rev.strengths_feedback }}</p>
          <p class="text-[13px] text-[var(--on-surface)] leading-relaxed">{{ rev.bottlenecks_feedback }}</p>
          @if (actionItems().length > 0) {
            <ul class="space-y-1.5" data-testid="monthly-action-items">
              @for (item of actionItems(); track item.id) {
                <li class="text-[13px] text-[var(--on-surface)]">
                  {{ item.text }}
                  @if (describeTarget(item); as target) {
                    <span class="block text-[11.5px] text-[var(--on-surface-variant)]">{{ target }}</span>
                  }
                </li>
              }
            </ul>
          }
        } @else if (!error()) {
          <p class="text-[13px] text-[var(--on-surface-variant)]" data-testid="monthly-review-empty">
            Chưa có đánh giá tháng. Tạo đánh giá sau khi đã có vài bản tổng kết tuần để thấy rõ xu hướng.
          </p>
        }
      </div>
    </section>
  `,
})
export class AnalyticsMonthlyReviewCardComponent {
  readonly review = input<WeeklyReviewResponseDTO | null>(null);
  readonly generating = input<boolean>(false);
  readonly error = input<AnalyticsApiError | null>(null);
  readonly roadmapId = input<string | null>(null);
  /** Injectable clock for tests; defaults to "now". */
  readonly today = input<Date>(new Date());

  readonly generate = output<{ roadmapId: string; year: number; month: number }>();

  protected readonly describeTarget = describeTarget;

  protected readonly monthLabel = computed(() => {
    const rev = this.review();
    const d = rev ? new Date(`${rev.period_start}T00:00:00`) : this.today();
    return `${d.getMonth() + 1}/${d.getFullYear()}`;
  });

  protected readonly actionItems = computed(() => parseActionItems(this.review()?.action_items));

  protected readonly metrics = computed<{ label: string; value: string }[]>(() => {
    const qs = this.review()?.quantitative_summary ?? {};
    const num = (key: string): number | null => (typeof qs[key] === 'number' ? (qs[key] as number) : null);
    const insights = qs['insights'] as Record<string, unknown> | undefined;
    const rows: { label: string; value: string }[] = [];
    const minutes = num('completed_minutes');
    if (minutes !== null) rows.push({ label: 'Phút học', value: String(minutes) });
    const followup = num('weekly_followup_rate_pct');
    rows.push({ label: 'Giữ cam kết tuần', value: followup !== null ? `${followup}%` : '—' });
    const passed = num('proofs_passed_count');
    const proofs = num('proofs_count');
    if (proofs !== null) rows.push({ label: 'Kiểm tra đạt', value: `${passed ?? 0}/${proofs}` });
    const delta = num('proficient_concepts_delta');
    rows.push({
      label: 'Khái niệm thành thạo',
      value: delta !== null ? `${delta >= 0 ? '+' : ''}${delta}` : String(num('proficient_concepts_count') ?? 0),
    });
    if (insights?.['trend']) rows.push({ label: 'Xu hướng', value: trendLabel(insights['trend']) });
    return rows;
  });

  protected onGenerate(): void {
    const roadmapId = this.roadmapId();
    if (!roadmapId) return;
    const now = this.today();
    this.generate.emit({ roadmapId, year: now.getFullYear(), month: now.getMonth() + 1 });
  }
}

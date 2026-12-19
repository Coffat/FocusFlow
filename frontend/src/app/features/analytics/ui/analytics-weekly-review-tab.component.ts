import {
  ChangeDetectionStrategy,
  Component,
  WritableSignal,
  computed,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  CheckCircle2,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
} from 'lucide-angular';
import { EmptyStateComponent } from '../../../shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import {
  AnalyticsApiError,
  AnalyticsSummaryResponse,
  AnalyticsWeeklyResponse,
  RoadmapResponse,
  WeeklyReflectionFormValue,
  WeeklyReviewResponseDTO,
} from '../models/analytics.model';
import {
  ReviewActionItem,
  ReviewFollowup,
  bottleneckLabel,
  describeTarget,
  followupLabel,
  followupTone,
  parseActionItems,
  parseFollowup,
  selfReportItems,
  trendLabel,
} from '../utils/review.presenter';

interface ReflectionDisplayItem {
  key: string;
  label: string;
  value: string;
}

@Component({
  selector: 'app-analytics-weekly-review-tab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent, EmptyStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        CheckCircle2,
        RefreshCw,
      }),
    },
  ],
  template: `
    <!-- Unified 2-Pane Editorial Notebook -->
    <div
      class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden grid grid-cols-1 lg:grid-cols-12 items-start"
    >
      <!-- LEFT PANE (8/12): Reflection Form & Active Review Output -->
      <div class="lg:col-span-8 lg:border-r lg:border-[var(--outline-variant)] min-w-0">
        <!-- Top Bar -->
        <div
          class="px-6 py-4 border-b border-[var(--outline-variant)] flex flex-wrap items-center justify-between gap-3"
        >
          <h2 class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
            Phản tư &amp; Tổng kết tuần
          </h2>

          <div
            class="flex flex-wrap items-center gap-2 text-[12px] text-[var(--on-surface-variant)]"
          >
            @if (roadmaps().length > 0) {
              <label for="weekly-review-roadmap-select" class="sr-only">Lộ trình đánh giá</label>
              <span>Lộ trình:</span>
              <select
                id="weekly-review-roadmap-select"
                data-testid="review-target-roadmap-select"
                [value]="targetRoadmapId()"
                (change)="onTargetRoadmapChange($event)"
                class="h-7 max-w-[220px] rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-2 text-[12px] font-medium text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
              >
                @for (rm of roadmaps(); track rm.id) {
                  <option [value]="rm.id" [selected]="rm.id === targetRoadmapId()">
                    {{ rm.title }}
                  </option>
                }
              </select>
              <span aria-hidden="true">/</span>
            }
            <span class="tabular-nums">{{ formatViDate(periodStart()) }} – {{ formatViDate(periodEnd()) }}</span>
          </div>
        </div>

        <!-- Reflection Form -->
        <form class="px-6 py-5 space-y-4" (submit)="onFormSubmit($event)">
          @if (roadmaps().length === 0) {
            <div
              class="p-4 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            >
              <p class="text-[12.5px] text-[var(--on-surface-variant)] leading-relaxed">
                Bạn chưa có lộ trình học. Hãy tạo lộ trình trước để bắt đầu tổng kết tuần.
              </p>
              <a routerLink="/roadmaps" class="btn-pill-action primary shrink-0">Tạo lộ trình</a>
            </div>
          }

          <div class="space-y-1.5">
            <label
              for="reflection-best-win"
              class="block text-[12.5px] font-medium text-[var(--on-surface)]"
            >
              1. Điều gì diễn ra tốt?
            </label>
            <textarea
              id="reflection-best-win"
              name="best_win"
              rows="2"
              data-testid="reflection-best-win-input"
              [value]="bestWin()"
              (input)="onTextInput(bestWin, $event)"
              placeholder="Ghi lại một điều bạn muốn tiếp tục duy trì..."
              class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/60 px-3.5 py-2.5 text-[13px] text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] focus:bg-[var(--surface-container-lowest)] focus:outline-none focus:border-[var(--primary)] resize-y transition-colors"
            ></textarea>
          </div>

          <div class="space-y-1.5">
            <label
              for="reflection-biggest-blocker"
              class="block text-[12.5px] font-medium text-[var(--on-surface)]"
            >
              2. Điều gì gây khó khăn?
            </label>
            <textarea
              id="reflection-biggest-blocker"
              name="biggest_blocker"
              rows="2"
              data-testid="reflection-biggest-blocker-input"
              [value]="biggestBlocker()"
              (input)="onTextInput(biggestBlocker, $event)"
              placeholder="Bạn gặp trở ngại nào trong lúc học?"
              class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/60 px-3.5 py-2.5 text-[13px] text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] focus:bg-[var(--surface-container-lowest)] focus:outline-none focus:border-[var(--primary)] resize-y transition-colors"
            ></textarea>
          </div>

          <div class="space-y-1.5">
            <label
              for="reflection-next-commitment"
              class="block text-[12.5px] font-medium text-[var(--on-surface)]"
            >
              3. Tuần tới bạn muốn thay đổi điều gì?
            </label>
            <textarea
              id="reflection-next-commitment"
              name="next_week_commitment"
              rows="2"
              data-testid="reflection-next-commitment-input"
              [value]="nextWeekCommitment()"
              (input)="onTextInput(nextWeekCommitment, $event)"
              placeholder="Chọn một thay đổi nhỏ, thực tế với lịch của bạn..."
              class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/60 px-3.5 py-2.5 text-[13px] text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] focus:bg-[var(--surface-container-lowest)] focus:outline-none focus:border-[var(--primary)] resize-y transition-colors"
            ></textarea>
          </div>

          <!-- Close the SRL loop: last week's non-measurable commitments, ticked by the learner -->
          @if (selfReportItems().length > 0) {
            <fieldset class="space-y-2" data-testid="previous-commitments-fieldset">
              <legend class="text-[12px] font-semibold text-[var(--on-surface)]">
                Tuần trước bạn đã làm được những cam kết này chưa?
              </legend>
              @for (item of selfReportItems(); track item.id) {
                <label class="flex items-start gap-2 text-[13px] text-[var(--on-surface)] cursor-pointer">
                  <input
                    type="checkbox"
                    class="mt-0.5 accent-[var(--primary)]"
                    [attr.data-testid]="'previous-commitment-' + item.id"
                    [checked]="previousMarks()[item.id] === true"
                    (change)="onToggleMark(item.id, $event)"
                  />
                  <span>{{ item.text }}</span>
                </label>
              }
              <p class="text-[11.5px] text-[var(--on-surface-variant)]">
                Các cam kết có số liệu (phút học, nhiệm vụ quá hạn...) được hệ thống tự chấm.
              </p>
            </fieldset>
          }

          <!-- Feedback Banners -->
          @if (generateReviewError(); as err) {
            <ff-error-state
              data-testid="weekly-review-error"
              [tone]="err.status === 409 ? 'info' : 'error'"
              [title]="
                err.status === 409
                  ? 'Đánh giá tuần đã tồn tại'
                  : err.status === 429 && err.code !== 'AI_RATE_LIMIT_EXCEEDED'
                    ? 'Hết lượt sử dụng AI'
                    : 'Không thể tạo Đánh giá Tuần'
              "
              [message]="err.message"
              [code]="err.code"
              [correlationId]="err.correlationId ?? null"
              [showRetry]="false"
              [dismissible]="true"
              [compact]="true"
              [secondaryActionLabel]="
                err.status === 429 && err.code !== 'AI_RATE_LIMIT_EXCEEDED'
                  ? 'Nâng cấp Premium'
                  : ''
              "
              [secondaryRouterLink]="
                err.status === 429 && err.code !== 'AI_RATE_LIMIT_EXCEEDED' ? '/checkout' : null
              "
              (dismiss)="dismissGenerateFeedback.emit()"
            />
          }

          @if (generateReviewSuccess()) {
            <div
              role="status"
              aria-live="polite"
              data-testid="weekly-review-success"
              class="px-3.5 py-2.5 rounded-lg border text-[12px] flex items-center justify-between gap-2"
              [style.background-color]="'var(--primary-soft)'"
              [style.border-color]="'var(--primary)'"
              [style.color]="'var(--on-surface)'"
            >
              <div class="flex items-center gap-2">
                <lucide-icon
                  name="check-circle-2"
                  [size]="14"
                  [style.color]="'var(--primary)'"
                  aria-hidden="true"
                ></lucide-icon>
                <span>Đã tạo bản Đánh giá Tuần mới thành công và lưu vào kho lưu trữ.</span>
              </div>
              <button
                type="button"
                class="text-[12px] font-medium underline cursor-pointer text-[var(--primary)] shrink-0"
                (click)="dismissGenerateFeedback.emit()"
              >
                Đóng
              </button>
            </div>
          }

          <div class="pt-1 flex flex-wrap items-center justify-between gap-3">
            <p class="text-[12px] italic text-[var(--on-surface-variant)]">
              Bản tổng kết chỉ gợi ý, không tự ý đổi lịch học.
            </p>
            <button
              type="submit"
              class="inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-[13px] font-medium transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
              data-testid="generate-weekly-review-btn"
              [disabled]="generatingReview() || !targetRoadmapId()"
            >
              @if (generatingReview()) {
                <lucide-icon
                  name="refresh-cw"
                  [size]="14"
                  class="animate-spin"
                  aria-hidden="true"
                ></lucide-icon>
                <span>Đang tạo bản tổng kết...</span>
              } @else {
                <span>Tạo bản tổng kết tuần</span>
              }
            </button>
          </div>
        </form>

        <!-- Active Weekly Review Output -->
        <section
          class="border-t border-[var(--outline-variant)] px-6 py-5"
          aria-labelledby="review-output-heading"
        >
          @if (selectedReview(); as rev) {
            <div class="space-y-5" data-testid="weekly-review-content">
              <div class="flex flex-wrap items-baseline justify-between gap-2">
                <h3
                  id="review-output-heading"
                  class="font-sans text-[15px] font-semibold text-[var(--on-surface)] tabular-nums"
                >
                  Bản tổng kết tuần · {{ rev.period_start }} – {{ rev.period_end }}
                </h3>
                <span class="text-[12px] tabular-nums text-[var(--on-surface-variant)]">
                  Tạo lúc {{ formatDateTime(rev.generated_at) }}
                </span>
              </div>

              @if (insightChips().length > 0) {
                <div class="flex flex-wrap gap-2" data-testid="review-insights">
                  @for (chip of insightChips(); track chip) {
                    <span class="px-2.5 py-0.5 rounded-full text-[11.5px] font-medium border border-[var(--outline-variant)] text-[var(--on-surface)]">
                      {{ chip }}
                    </span>
                  }
                </div>
              }

              @if (followup().length > 0) {
                <div class="space-y-1.5" data-testid="review-followup">
                  <h4 class="font-sans text-[11.5px] font-semibold uppercase tracking-wider text-[var(--on-surface)]">
                    Kết quả cam kết kỳ trước
                  </h4>
                  <ul class="space-y-1">
                    @for (f of followup(); track f.id) {
                      <li class="flex items-start justify-between gap-3 text-[13px]">
                        <span class="text-[var(--on-surface)]">{{ f.text }}</span>
                        <span
                          class="shrink-0 px-2 py-0.5 rounded-full text-[11px] font-semibold border border-[var(--outline-variant)]"
                          [class.text-[var(--primary)]]="followupTone(f.status) === 'success'"
                          [class.text-[var(--warning)]]="followupTone(f.status) === 'warn'"
                          [class.text-[var(--on-surface-variant)]]="followupTone(f.status) === 'neutral'"
                        >
                          {{ followupLabel(f.status) }}
                        </span>
                      </li>
                    }
                  </ul>
                </div>
              }

              @if (actionItems().length > 0) {
                <div class="space-y-1.5" data-testid="review-action-items">
                  <h4 class="font-sans text-[11.5px] font-semibold uppercase tracking-wider text-[var(--on-surface)]">
                    Cam kết cho kỳ tới
                  </h4>
                  <ul class="space-y-1.5">
                    @for (item of actionItems(); track item.id) {
                      <li class="text-[13px] text-[var(--on-surface)]">
                        {{ item.text }}
                        @if (describeTarget(item); as target) {
                          <span class="block text-[11.5px] text-[var(--on-surface-variant)]">{{ target }} · tự chấm kỳ sau</span>
                        }
                      </li>
                    }
                  </ul>
                </div>
              }

              <!-- Clean Inline Quantitative Metrics Strip -->
              @if (quantitativeTokens().length > 0) {
                <div
                  class="rounded-lg bg-[var(--surface-container-low)] px-4 py-2.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[12px] tabular-nums text-[var(--on-surface)]"
                >
                  @for (token of quantitativeTokens(); track token; let last = $last) {
                    <span class="font-medium">{{ token }}</span>
                    @if (!last) {
                      <span class="text-[var(--on-surface-variant)]" aria-hidden="true">·</span>
                    }
                  }
                </div>
              }

              <!-- Clean Hairline-Divided Recorded Reflection -->
              @if (reflectionItems().length > 0) {
                <div
                  class="border-b border-[var(--hairline-subtle)] pb-4 space-y-2"
                  data-testid="weekly-review-recorded-reflection"
                >
                  <div class="text-[11.5px] font-medium text-[var(--on-surface-variant)]">
                    Ghi chú của bạn
                  </div>
                  <dl class="grid grid-cols-1 md:grid-cols-3 gap-4 text-[12.5px]">
                    @for (entry of reflectionItems(); track entry.key) {
                      <div class="space-y-0.5">
                        <dt class="font-medium text-[var(--on-surface-variant)]">
                          {{ entry.label }}
                        </dt>
                        <dd class="text-[var(--on-surface)] leading-relaxed whitespace-pre-line">
                          {{ entry.value }}
                        </dd>
                      </div>
                    }
                  </dl>
                </div>
              }

              <!-- 3-Column Prose (hairline-divided, no boxed sub-cards) -->
              <div
                class="grid grid-cols-1 md:grid-cols-3 gap-5 md:gap-0 md:divide-x divide-[var(--hairline-subtle)]"
              >
                <article class="space-y-1.5 md:pr-5">
                  <div class="flex items-center gap-1.5">
                    <span
                      class="w-1.5 h-1.5 rounded-full shrink-0"
                      [style.background-color]="'var(--primary)'"
                      aria-hidden="true"
                    ></span>
                    <h4 class="font-sans text-[11.5px] font-semibold uppercase tracking-wider text-[var(--on-surface)]">
                      Điểm mạnh
                    </h4>
                  </div>
                  <p class="text-[13px] text-[var(--on-surface)] leading-relaxed whitespace-pre-line">
                    {{ rev.strengths_feedback }}
                  </p>
                </article>

                <article class="space-y-1.5 md:px-5">
                  <div class="flex items-center gap-1.5">
                    <span
                      class="w-1.5 h-1.5 rounded-full shrink-0"
                      [style.background-color]="'var(--warning)'"
                      aria-hidden="true"
                    ></span>
                    <h4 class="font-sans text-[11.5px] font-semibold uppercase tracking-wider text-[var(--on-surface)]">
                      Điểm nghẽn
                    </h4>
                  </div>
                  <p class="text-[13px] text-[var(--on-surface)] leading-relaxed whitespace-pre-line">
                    {{ rev.bottlenecks_feedback }}
                  </p>
                </article>

                <article class="space-y-1.5 md:pl-5">
                  <div class="flex items-center gap-1.5">
                    <span
                      class="w-1.5 h-1.5 rounded-full shrink-0"
                      [style.background-color]="'var(--intelligence)'"
                      aria-hidden="true"
                    ></span>
                    <h4 class="font-sans text-[11.5px] font-semibold uppercase tracking-wider text-[var(--on-surface)]">
                      Đề xuất hành động
                    </h4>
                  </div>
                  <p class="text-[13px] text-[var(--on-surface)] leading-relaxed whitespace-pre-line">
                    {{ rev.action_recommendations }}
                  </p>
                </article>
              </div>

              <!-- Quiet Check Text -->
              <div
                class="pt-4 border-t border-[var(--hairline-subtle)] flex items-start gap-2 text-[12px] text-[var(--on-surface-variant)] leading-relaxed"
              >
                <lucide-icon
                  name="check-circle-2"
                  [size]="14"
                  class="shrink-0 mt-0.5 text-[var(--primary)]"
                  aria-hidden="true"
                ></lucide-icon>
                <span>
                  Ngân sách dời lịch tuần của lộ trình đã được đặt lại cho tuần mới. Mọi điều chỉnh
                  lịch từ đề xuất vẫn được lập dưới dạng bản nháp và chỉ áp dụng khi bạn xác nhận.
                </span>
              </div>
            </div>
          } @else {
            <div class="py-2">
              <h3 id="review-output-heading" class="sr-only">Bản tổng kết tuần</h3>
              <ff-empty-state
                data-testid="weekly-review-empty"
                icon="sparkles"
                title="Chưa có bản Đánh giá Tuần"
                description='Chia sẻ suy nghĩ của bạn ở phần trên, sau đó chọn "Tạo bản tổng kết tuần".'
                [compact]="true"
              />
            </div>
          }
        </section>
      </div>

      <!-- RIGHT PANE (4/12): Sticky Archive -->
      <aside
        class="lg:col-span-4 min-w-0 lg:sticky lg:top-6"
        aria-labelledby="review-archive-heading"
      >
        <div
          class="px-5 py-4 border-b border-[var(--outline-variant)] flex items-baseline justify-between gap-2"
        >
          <h2
            id="review-archive-heading"
            class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
          >
            Các tuần trước
          </h2>
          <span class="text-[12px] tabular-nums text-[var(--on-surface-variant)]">
            {{ weeklyReviews().length }}
          </span>
        </div>

        @if (reviewsError(); as err) {
          <div class="p-4">
            <ff-error-state
              title="Không thể tải lịch sử đánh giá"
              [message]="err.message"
              [code]="err.code"
              [correlationId]="err.correlationId ?? null"
              [compact]="true"
              (retry)="retryReviews.emit()"
            />
          </div>
        } @else if (reviewsLoading() && weeklyReviews().length === 0) {
          <div class="divide-y divide-[var(--hairline-subtle)] animate-pulse">
            @for (slot of [0, 1, 2]; track slot) {
              <div class="px-5 py-4 space-y-2">
                <div class="h-4 w-36 rounded bg-[var(--surface-container-high)]"></div>
                <div class="h-3 w-full rounded bg-[var(--surface-container-low)]"></div>
              </div>
            }
          </div>
        } @else if (weeklyReviews().length === 0) {
          <div class="p-4">
            <ff-empty-state
              icon="file-text"
              title="Chưa có bản tổng kết nào"
              description="Các bản đánh giá sau khi tạo sẽ xuất hiện tại đây để bạn theo dõi tiến bộ qua từng tuần."
              [compact]="true"
            />
          </div>
        } @else {
          <ul
            class="divide-y divide-[var(--hairline-subtle)] max-h-[680px] overflow-y-auto"
            aria-label="Danh sách lịch sử đánh giá tuần"
          >
            @for (item of weeklyReviews(); track item.id; let isFirst = $first) {
              <li>
                <button
                  type="button"
                  data-testid="review-archive-item"
                  [attr.aria-current]="selectedReview()?.id === item.id ? 'true' : null"
                  (click)="selectReview.emit(item.id)"
                  [class]="
                    selectedReview()?.id === item.id
                      ? 'w-full text-left px-5 py-4 transition-colors cursor-pointer bg-[var(--surface-container-low)] border-l-2 border-l-[var(--primary)] focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]'
                      : 'w-full text-left px-5 py-4 transition-colors cursor-pointer border-l-2 border-l-transparent hover:bg-[var(--surface-container-low)]/60 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]'
                  "
                >
                  <div class="flex items-baseline justify-between gap-2">
                    <span
                      class="text-[13px] tabular-nums"
                      [class.font-semibold]="selectedReview()?.id === item.id"
                      [class.font-medium]="selectedReview()?.id !== item.id"
                      [style.color]="
                        selectedReview()?.id === item.id
                          ? 'var(--on-surface)'
                          : 'var(--on-surface)'
                      "
                    >
                      {{ item.period_start }} – {{ item.period_end }}
                    </span>
                    @if (isFirst || isCurrentPeriod(item)) {
                      <span class="text-[11px] font-medium text-[var(--primary)] shrink-0">
                        Tuần này
                      </span>
                    }
                  </div>
                  @if (roadmapTitleById(item.roadmap_id); as rmTitle) {
                    <div class="text-[11.5px] text-[var(--on-surface-variant)] mt-0.5 truncate">
                      {{ rmTitle }}
                    </div>
                  }
                  <p
                    class="text-[12px] text-[var(--on-surface-variant)] mt-1.5 line-clamp-2 leading-relaxed"
                  >
                    {{ item.strengths_feedback }}
                  </p>
                </button>
              </li>
            }
          </ul>
        }
      </aside>
    </div>
  `,
})
export class AnalyticsWeeklyReviewTabComponent {
  readonly roadmaps = input<RoadmapResponse[]>([]);
  readonly selectedRoadmapId = input<string | null>(null);
  readonly weekly = input<AnalyticsWeeklyResponse | null>(null);
  readonly summary = input<AnalyticsSummaryResponse | null>(null);
  readonly weekStart = input<string>('');
  readonly weekEnd = input<string>('');

  readonly weeklyReviews = input<WeeklyReviewResponseDTO[]>([]);
  readonly selectedReview = input<WeeklyReviewResponseDTO | null>(null);
  readonly reviewsLoading = input<boolean>(false);
  readonly reviewsError = input<AnalyticsApiError | null>(null);

  readonly generatingReview = input<boolean>(false);
  readonly generateReviewError = input<AnalyticsApiError | null>(null);
  readonly generateReviewSuccess = input<boolean>(false);

  readonly generateReview = output<{
    roadmapId: string;
    reflection: WeeklyReflectionFormValue;
    previousActionMarks: Record<string, boolean>;
  }>();

  /** Learner's ticks for last week's non-measurable commitments. */
  protected readonly previousMarks = signal<Record<string, boolean>>({});

  /** Most recent review of the selected roadmap that ended before this period. */
  private readonly previousReview = computed<WeeklyReviewResponseDTO | null>(() => {
    const start = this.periodStart();
    const roadmapId = this.targetRoadmapId();
    return (
      this.weeklyReviews().find(
        (r) => r.roadmap_id === roadmapId && (!start || r.period_end < start)
      ) ?? null
    );
  });

  protected readonly selfReportItems = computed<ReviewActionItem[]>(() =>
    selfReportItems(this.previousReview()?.action_items)
  );
  protected readonly actionItems = computed<ReviewActionItem[]>(() =>
    parseActionItems(this.selectedReview()?.action_items)
  );
  protected readonly followup = computed<ReviewFollowup[]>(() =>
    parseFollowup(this.selectedReview()?.action_followup)
  );
  protected readonly insightChips = computed<string[]>(() => {
    const summary = this.selectedReview()?.quantitative_summary;
    const insights = summary?.['insights'];
    if (typeof insights !== 'object' || insights === null) return [];
    const record = insights as Record<string, unknown>;
    const chips = [trendLabel(record['trend'])];
    if (record['main_bottleneck'] && record['main_bottleneck'] !== 'NONE') {
      chips.push(`Nút thắt: ${bottleneckLabel(record['main_bottleneck'])}`);
    }
    const rate = summary?.['action_followup_rate_pct'];
    if (typeof rate === 'number') chips.push(`Giữ cam kết: ${rate}%`);
    return chips.filter((c) => c.length > 0);
  });

  protected readonly describeTarget = describeTarget;
  protected readonly followupLabel = followupLabel;
  protected readonly followupTone = followupTone;

  protected onToggleMark(itemId: string, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.previousMarks.update((prev) => ({ ...prev, [itemId]: checked }));
  }
  readonly selectReview = output<string>();
  readonly retryReviews = output<void>();
  readonly dismissGenerateFeedback = output<void>();

  // Syncs with global roadmap filter when set, otherwise defaults to first ACTIVE roadmap
  protected readonly targetRoadmapId = linkedSignal<string>(() => {
    const globalSelected = this.selectedRoadmapId();
    if (globalSelected) return globalSelected;
    const list = this.roadmaps();
    if (list.length === 0) return '';
    return list.find((r) => r.status === 'ACTIVE')?.id ?? list[0].id;
  });

  protected readonly bestWin = signal<string>('');
  protected readonly biggestBlocker = signal<string>('');
  protected readonly nextWeekCommitment = signal<string>('');

  protected readonly periodStart = computed(() => this.weekly()?.week_start ?? this.weekStart());
  protected readonly periodEnd = computed(() => this.weekly()?.week_end ?? this.weekEnd());

  protected readonly quantitativeTokens = computed<string[]>(() => {
    const rev = this.selectedReview();
    if (!rev?.quantitative_summary) return [];
    const qs = rev.quantitative_summary;
    const tokens: string[] = [];

    const completedMins = this.readNumber(qs['completed_minutes']);
    const plannedMins = this.readNumber(qs['planned_minutes']);
    if (completedMins !== null) {
      tokens.push(
        plannedMins !== null && plannedMins > 0
          ? `${completedMins} / ${plannedMins} phút học`
          : `${completedMins} phút học`,
      );
    }

    const sessions = this.readNumber(qs['completed_sessions_count']);
    if (sessions !== null) {
      tokens.push(`${sessions} phiên`);
    }

    const doneTasks = this.readNumber(qs['completed_tasks_count']);
    const plannedTasks = this.readNumber(qs['planned_tasks_count']);
    if (doneTasks !== null) {
      tokens.push(
        plannedTasks !== null ? `${doneTasks}/${plannedTasks} nhiệm vụ` : `${doneTasks} nhiệm vụ`,
      );
    }

    const adherence = this.readNumber(qs['adherence_rate_pct']);
    if (adherence !== null) {
      tokens.push(`${this.formatNum(adherence)}% tuân thủ`);
    }

    const overdue = this.readNumber(qs['overdue_tasks_count']);
    if (overdue !== null && overdue > 0) {
      tokens.push(`${overdue} quá hạn`);
    }

    const proofsCount = this.readNumber(qs['proofs_count']);
    if (proofsCount !== null && proofsCount > 0) {
      tokens.push(`${proofsCount} kiểm chứng`);
    }

    return tokens;
  });

  protected readonly reflectionItems = computed<ReflectionDisplayItem[]>(() => {
    const payload = this.selectedReview()?.user_reflection_payload;
    if (!payload || typeof payload !== 'object') return [];

    const labelMap: Record<string, string> = {
      best_win: 'Điều làm tốt nhất',
      biggest_blocker: 'Trở ngại lớn nhất',
      next_week_commitment: 'Cam kết tuần tới',
    };

    const items: ReflectionDisplayItem[] = [];
    for (const [key, raw] of Object.entries(payload)) {
      if (typeof raw === 'string' && raw.trim().length > 0) {
        items.push({
          key,
          label: labelMap[key] ?? key,
          value: raw.trim(),
        });
      }
    }
    return items;
  });

  protected isCurrentPeriod(item: WeeklyReviewResponseDTO): boolean {
    return item.period_start === this.periodStart() && item.period_end === this.periodEnd();
  }

  protected onTargetRoadmapChange(event: Event): void {
    const target = event.target;
    if (target instanceof HTMLSelectElement) {
      this.targetRoadmapId.set(target.value);
    }
  }

  protected onTextInput(targetSignal: WritableSignal<string>, event: Event): void {
    const target = event.target;
    if (target instanceof HTMLTextAreaElement) {
      targetSignal.set(target.value);
    }
  }

  protected onFormSubmit(event: Event): void {
    event.preventDefault();
    this.submitReflection();
  }

  protected submitReflection(): void {
    const roadmapId = this.targetRoadmapId();
    if (!roadmapId || this.generatingReview()) return;

    this.generateReview.emit({
      roadmapId,
      reflection: {
        best_win: this.bestWin(),
        biggest_blocker: this.biggestBlocker(),
        next_week_commitment: this.nextWeekCommitment(),
      },
      previousActionMarks: this.previousMarks(),
    });
  }

  protected roadmapTitleById(roadmapId: string): string | null {
    return this.roadmaps().find((r) => r.id === roadmapId)?.title ?? null;
  }

  protected formatNum(val: number): string {
    return Number.isInteger(val) ? String(val) : val.toFixed(1);
  }

  protected formatViDate(iso: string): string {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso.trim());
    return match ? `${match[3]}/${match[2]}/${match[1]}` : iso;
  }

  protected formatDateTime(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  }

  private readNumber(val: unknown): number | null {
    return typeof val === 'number' && !Number.isNaN(val) ? val : null;
  }
}

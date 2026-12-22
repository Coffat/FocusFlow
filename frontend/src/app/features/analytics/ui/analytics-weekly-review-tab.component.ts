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
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  Compass,
  FileText,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Minus,
  Plus,
  RefreshCw,
  TrendingDown,
  TrendingUp,
  X,
} from 'lucide-angular';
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
  formatCompactNumber,
  formatDateRange,
  formatMinutesAsHours,
  parseActionItems,
  parseFollowup,
  readSummaryInsights,
  readSummaryNumber,
  selfReportItems,
  trendIconName,
  trendLabel,
  trendTone,
} from '../utils/review.presenter';

interface ReflectionDisplayItem {
  key: string;
  label: string;
  value: string;
}

interface MetricCell {
  label: string;
  value: string;
  subtext: string;
  tone?: 'default' | 'moss' | 'warn';
}

@Component({
  selector: 'app-analytics-weekly-review-tab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        CalendarDays,
        CheckCircle2,
        ChevronDown,
        Compass,
        FileText,
        Minus,
        Plus,
        RefreshCw,
        TrendingDown,
        TrendingUp,
        X,
      }),
    },
  ],
  template: `
    <div class="space-y-5 lg:space-y-6">
      <!-- Top Action Header -->
      <section
        class="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 py-4 sm:px-5"
        aria-label="Hành động đánh giá tuần"
      >
        <div class="space-y-0.5 min-w-0">
          <h2 class="font-sans text-base font-semibold text-[var(--on-surface)]">
            Đánh giá tuần
          </h2>
          <p class="text-xs leading-relaxed text-[var(--on-surface-variant)]">
            Tổng kết số liệu thực tế, nhận diện điểm nghẽn và chốt cam kết cho tuần kế tiếp.
          </p>
        </div>

        <button
          type="button"
          data-testid="toggle-weekly-composer-btn"
          [attr.aria-expanded]="isComposerVisible()"
          (click)="toggleComposer()"
          class="inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-full px-4 text-xs font-medium transition-colors duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
          [class]="
            isComposerVisible()
              ? 'border border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-[var(--on-surface)] hover:bg-[var(--surface-container)]'
              : 'bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)]'
          "
        >
          @if (isComposerVisible()) {
            <lucide-icon name="x" [size]="15" aria-hidden="true" />
            <span>Thu gọn biểu mẫu</span>
          } @else {
            <lucide-icon name="plus" [size]="15" aria-hidden="true" />
            <span>Tạo đánh giá tuần</span>
          }
        </button>
      </section>

      <!-- Collapsible Reflection Composer -->
      @if (isComposerVisible()) {
        <section
          data-testid="weekly-reflection-composer"
          class="min-w-0 overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
          aria-labelledby="weekly-reflection-heading"
        >
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--outline-variant)] bg-[var(--surface-container-low)]/50 px-4 py-3.5 sm:px-5">
            <div>
              <h3 id="weekly-reflection-heading" class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
                Tạo bản tổng kết tuần mới
              </h3>
              <p class="mt-0.5 text-xs text-[var(--on-surface-variant)]">
                Chọn lộ trình, tuần muốn tổng kết và ghi nhanh 3 dòng phản tư (không bắt buộc).
              </p>
            </div>

            <div class="flex min-w-0 flex-wrap items-center gap-2.5 text-xs text-[var(--on-surface-variant)]">
              @if (roadmaps().length > 0) {
                <div class="relative w-full min-w-0 sm:w-56">
                  <label for="weekly-review-roadmap-select" class="sr-only">Lộ trình đánh giá</label>
                  <select
                    id="weekly-review-roadmap-select"
                    data-testid="review-target-roadmap-select"
                    [value]="targetRoadmapId()"
                    (change)="onTargetRoadmapChange($event)"
                    class="ff-native-select h-10 w-full truncate rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] pl-3 pr-9 text-xs font-medium text-[var(--on-surface)] transition-colors hover:border-[var(--outline)] focus-visible:outline-2 focus-visible:outline-[var(--primary)] cursor-pointer"
                  >
                    @for (rm of roadmaps(); track rm.id) {
                      <option [value]="rm.id" [selected]="rm.id === targetRoadmapId()">
                        {{ rm.title }}
                      </option>
                    }
                  </select>
                  <span
                    class="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 inline-flex items-center justify-center text-[var(--on-surface-variant)]"
                    aria-hidden="true"
                  >
                    <lucide-icon name="chevron-down" [size]="14" aria-hidden="true" />
                  </span>
                </div>
              }
              <ng-content select="[analytics-week-controls]" />
            </div>
          </div>

          @if (roadmaps().length === 0) {
            <div class="flex flex-wrap items-center justify-between gap-3 px-4 py-5 sm:px-5">
              <p class="text-sm text-[var(--on-surface-variant)]">
                Bạn chưa có lộ trình học để tạo đánh giá tuần.
              </p>
              <a
                routerLink="/roadmaps"
                class="inline-flex min-h-11 items-center rounded-full bg-[var(--primary)] px-5 text-xs font-medium text-[var(--on-primary)] no-underline hover:bg-[var(--primary-container)]"
              >
                Tạo lộ trình
              </a>
            </div>
          } @else {
            <form class="space-y-4 px-4 py-5 sm:px-5" (submit)="onFormSubmit($event)">
              <div class="grid gap-4 lg:grid-cols-3">
                <div class="flex min-w-0 flex-col gap-1.5">
                  <label
                    for="reflection-best-win"
                    class="text-[13px] font-medium text-[var(--on-surface)]"
                  >
                    1. Điều gì diễn ra tốt?
                  </label>
                  <textarea
                    id="reflection-best-win"
                    name="best_win"
                    rows="3"
                    data-testid="reflection-best-win-input"
                    [value]="bestWin()"
                    (input)="onTextInput(bestWin, $event)"
                    placeholder="Ví dụ: Hoàn thành đều các phiên học sáng..."
                    class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/50 px-3.5 py-2.5 text-[13px] leading-relaxed text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] transition-colors focus:border-[var(--primary)] focus:bg-[var(--surface-container-lowest)] focus:outline-none resize-y"
                  ></textarea>
                </div>

                <div class="flex min-w-0 flex-col gap-1.5">
                  <label
                    for="reflection-biggest-blocker"
                    class="text-[13px] font-medium text-[var(--on-surface)]"
                  >
                    2. Điều gì gây khó khăn?
                  </label>
                  <textarea
                    id="reflection-biggest-blocker"
                    name="biggest_blocker"
                    rows="3"
                    data-testid="reflection-biggest-blocker-input"
                    [value]="biggestBlocker()"
                    (input)="onTextInput(biggestBlocker, $event)"
                    placeholder="Ví dụ: Buổi tối hay mệt hoặc thiếu thời gian thực hành..."
                    class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/50 px-3.5 py-2.5 text-[13px] leading-relaxed text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] transition-colors focus:border-[var(--primary)] focus:bg-[var(--surface-container-lowest)] focus:outline-none resize-y"
                  ></textarea>
                </div>

                <div class="flex min-w-0 flex-col gap-1.5">
                  <label
                    for="reflection-next-commitment"
                    class="text-[13px] font-medium text-[var(--on-surface)]"
                  >
                    3. Tuần tới bạn muốn thay đổi điều gì?
                  </label>
                  <textarea
                    id="reflection-next-commitment"
                    name="next_week_commitment"
                    rows="3"
                    data-testid="reflection-next-commitment-input"
                    [value]="nextWeekCommitment()"
                    (input)="onTextInput(nextWeekCommitment, $event)"
                    placeholder="Chọn 1 thay đổi nhỏ, cụ thể và khả thi..."
                    class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/50 px-3.5 py-2.5 text-[13px] leading-relaxed text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] transition-colors focus:border-[var(--primary)] focus:bg-[var(--surface-container-lowest)] focus:outline-none resize-y"
                  ></textarea>
                </div>
              </div>

              <!-- Previous Commitments Self-Report -->
              @if (selfReportItems().length > 0) {
                <fieldset
                  class="space-y-2.5 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/40 p-4"
                  data-testid="previous-commitments-fieldset"
                >
                  <legend class="px-1 text-xs font-semibold text-[var(--on-surface)]">
                    Tuần trước bạn đã thực hiện những cam kết này chưa?
                  </legend>
                  <div class="space-y-2">
                    @for (item of selfReportItems(); track item.id) {
                      <label class="flex min-h-8 cursor-pointer items-start gap-2.5 text-[13px] text-[var(--on-surface)]">
                        <input
                          type="checkbox"
                          class="mt-0.5 size-4 accent-[var(--primary)]"
                          [attr.data-testid]="'previous-commitment-' + item.id"
                          [checked]="previousMarks()[item.id] === true"
                          (change)="onToggleMark(item.id, $event)"
                        />
                        <span class="leading-relaxed">{{ item.text }}</span>
                      </label>
                    }
                  </div>
                  <p class="text-xs text-[var(--on-surface-variant)]">
                    Các cam kết có số liệu đo được (phút học, nhiệm vụ quá hạn...) sẽ được hệ thống tự động đối chiếu.
                  </p>
                </fieldset>
              }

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

              <div class="flex flex-wrap items-center justify-end gap-2.5 pt-1">
                @if (weeklyReviews().length > 0) {
                  <button
                    type="button"
                    (click)="closeComposer()"
                    class="inline-flex min-h-11 items-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] cursor-pointer"
                  >
                    Đóng
                  </button>
                }
                <button
                  type="submit"
                  class="inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-[var(--primary)] px-5 text-[13px] font-medium text-[var(--on-primary)] transition-colors duration-150 cursor-pointer hover:bg-[var(--primary-container)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)] disabled:cursor-not-allowed disabled:opacity-50"
                  data-testid="generate-weekly-review-btn"
                  [disabled]="generatingReview() || !targetRoadmapId()"
                >
                  @if (generatingReview()) {
                    <lucide-icon name="refresh-cw" [size]="15" class="animate-spin" aria-hidden="true" />
                    <span>Đang tạo bản tổng kết...</span>
                  } @else {
                    <span>Tạo bản tổng kết tuần</span>
                  }
                </button>
              </div>
            </form>
          }
        </section>
      }

      @if (generateReviewSuccess()) {
        <div
          role="status"
          aria-live="polite"
          data-testid="weekly-review-success"
          class="flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-xs text-[var(--on-surface)]"
          [style.background-color]="'var(--primary-soft)'"
          [style.border-color]="'color-mix(in srgb, var(--primary) 35%, var(--outline-variant))'"
        >
          <div class="flex items-center gap-2.5">
            <lucide-icon name="check-circle-2" [size]="16" class="shrink-0 text-[var(--primary)]" aria-hidden="true" />
            <span>Đã tạo bản Đánh giá Tuần mới thành công và lưu vào lịch sử.</span>
          </div>
          <button
            type="button"
            class="min-h-9 shrink-0 rounded-md px-2 text-xs font-medium text-[var(--primary)] hover:underline cursor-pointer"
            (click)="dismissGenerateFeedback.emit()"
          >
            Đóng
          </button>
        </div>
      }

      <!-- 8/4 Asymmetric Reading Workspace -->
      <div class="grid grid-cols-1 items-start gap-5 lg:grid-cols-12 lg:gap-6">
        <!-- LEFT (8 cols): Selected Weekly Review Reader -->
        <section
          class="min-w-0 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden lg:col-span-8"
          aria-labelledby="review-output-heading"
        >
          @if (reviewsLoading() && !selectedReview()) {
            <div class="space-y-4 p-5 animate-pulse">
              <div class="h-6 w-64 rounded bg-[var(--surface-container-high)]"></div>
              <div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
                @for (slot of [0, 1, 2, 3]; track slot) {
                  <div class="h-16 rounded-lg bg-[var(--surface-container-low)]"></div>
                }
              </div>
              <div class="h-24 rounded-lg bg-[var(--surface-container-low)]"></div>
              <div class="h-24 rounded-lg bg-[var(--surface-container-low)]"></div>
            </div>
          } @else if (selectedReview(); as rev) {
            <div class="divide-y divide-[var(--hairline-subtle)]" data-testid="weekly-review-content">
              <!-- Editorial Header -->
              <div class="space-y-3 p-5">
                <div class="flex flex-wrap items-start justify-between gap-3">
                  <div class="space-y-1.5 min-w-0">
                    <div class="flex flex-wrap items-center gap-2">
                      <h3
                        id="review-output-heading"
                        class="font-sans text-lg font-semibold tracking-tight text-[var(--on-surface)] ff-tabular"
                      >
                        Tuần {{ formatDateRange(rev.period_start, rev.period_end) }}
                      </h3>
                      @if (roadmapTitleById(rev.roadmap_id); as rmTitle) {
                        <span class="inline-flex items-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium text-[var(--on-surface-variant)]">
                          {{ rmTitle }}
                        </span>
                      }
                    </div>
                    <p class="text-xs ff-tabular text-[var(--on-surface-variant)]">
                      Tạo lúc {{ formatDateTime(rev.generated_at) }}
                    </p>
                  </div>
                </div>

                <!-- Trend & Bottleneck Insight Pills -->
                @if (hasInsightBadges()) {
                  <div class="flex flex-wrap items-center gap-2" data-testid="review-insights">
                    @if (insights().trend; as tr) {
                      <span
                        class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium"
                        [style.background-color]="trendPillBg(tr)"
                        [style.border-color]="trendPillBorder(tr)"
                        [style.color]="trendPillColor(tr)"
                      >
                        <lucide-icon [name]="trendIconName(tr)" [size]="13" aria-hidden="true" />
                        <span>{{ trendLabel(tr) }}</span>
                      </span>
                    }
                    @if (insights().mainBottleneck && insights().mainBottleneck !== 'NONE') {
                      <span
                        class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium"
                        [style.background-color]="'var(--warning-soft)'"
                        [style.border-color]="'color-mix(in srgb, var(--warning) 30%, transparent)'"
                        [style.color]="'var(--warning)'"
                      >
                        <lucide-icon name="alert-triangle" [size]="13" aria-hidden="true" />
                        <span>Điểm nghẽn: {{ bottleneckLabel(insights().mainBottleneck) }}</span>
                      </span>
                    }
                    @if (followupRatePct() !== null) {
                      <span class="inline-flex items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-2.5 py-1 text-xs font-medium ff-tabular text-[var(--on-surface)]">
                        <lucide-icon name="check-circle-2" [size]="13" class="text-[var(--primary)]" aria-hidden="true" />
                        <span>Giữ cam kết: {{ followupRatePct() }}%</span>
                      </span>
                    }
                  </div>
                }

                <!-- 4-Cell Hairline Tabular Metric Strip -->
                <dl class="grid grid-cols-2 overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/40 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[var(--outline-variant)]">
                  @for (cell of metricCells(); track cell.label) {
                    <div class="px-3.5 py-3">
                      <dt class="text-[11.5px] font-medium text-[var(--on-surface-variant)]">
                        {{ cell.label }}
                      </dt>
                      <dd
                        class="mt-1 text-lg font-semibold ff-tabular leading-tight"
                        [style.color]="
                          cell.tone === 'moss'
                            ? 'var(--primary)'
                            : cell.tone === 'warn'
                              ? 'var(--warning)'
                              : 'var(--on-surface)'
                        "
                      >
                        {{ cell.value }}
                      </dd>
                      <dd class="mt-0.5 text-[11px] ff-tabular text-[var(--on-surface-variant)]">
                        {{ cell.subtext }}
                      </dd>
                    </div>
                  }
                </dl>
              </div>

              <!-- Stacked Readable Editorial Insight Blocks -->
              <div class="space-y-4 p-5">
                <article
                  class="rounded-r-xl border-l-[3px] border-l-[var(--primary)] bg-[var(--surface-container-low)]/45 px-4 py-3.5"
                >
                  <div class="flex items-center gap-2">
                    <lucide-icon name="check-circle-2" [size]="15" class="shrink-0 text-[var(--primary)]" aria-hidden="true" />
                    <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                      Điểm mạnh
                    </h4>
                  </div>
                  <p class="mt-2 text-sm leading-relaxed whitespace-pre-line text-[var(--on-surface)]">
                    {{ rev.strengths_feedback }}
                  </p>
                </article>

                <article
                  class="rounded-r-xl border-l-[3px] border-l-[var(--warning)] px-4 py-3.5"
                  [style.background-color]="'color-mix(in srgb, var(--warning-soft) 45%, var(--surface-container-lowest))'"
                >
                  <div class="flex items-center gap-2">
                    <lucide-icon name="alert-triangle" [size]="15" class="shrink-0 text-[var(--warning)]" aria-hidden="true" />
                    <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                      Điểm nghẽn cần gỡ
                    </h4>
                  </div>
                  <p class="mt-2 text-sm leading-relaxed whitespace-pre-line text-[var(--on-surface)]">
                    {{ rev.bottlenecks_feedback }}
                  </p>
                </article>

                <article
                  class="rounded-r-xl border-l-[3px] border-l-[var(--on-surface)] bg-[var(--surface-container-low)]/60 px-4 py-3.5"
                >
                  <div class="flex items-center gap-2">
                    <lucide-icon name="compass" [size]="15" class="shrink-0 text-[var(--on-surface)]" aria-hidden="true" />
                    <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                      Đề xuất hành động
                    </h4>
                  </div>
                  <p class="mt-2 text-sm leading-relaxed whitespace-pre-line text-[var(--on-surface)]">
                    {{ rev.action_recommendations }}
                  </p>
                </article>
              </div>

              <!-- Action Items & Follow-up -->
              @if (actionItems().length > 0 || followup().length > 0) {
                <div class="space-y-5 p-5">
                  @if (actionItems().length > 0) {
                    <div class="space-y-2.5" data-testid="review-action-items">
                      <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                        Cam kết cho kỳ tới
                      </h4>
                      <ul class="space-y-2">
                        @for (item of actionItems(); track item.id) {
                          <li class="flex items-start gap-2.5 rounded-lg border border-[var(--hairline)] bg-[var(--surface-container-low)]/40 px-3.5 py-2.5 text-[13px] text-[var(--on-surface)]">
                            <span class="mt-1.5 size-1.5 shrink-0 rounded-full bg-[var(--primary)]" aria-hidden="true"></span>
                            <div class="min-w-0">
                              <span class="leading-relaxed">{{ item.text }}</span>
                              @if (describeTarget(item); as target) {
                                <span class="mt-0.5 block text-xs text-[var(--on-surface-variant)]">
                                  {{ target }} · tự chấm kỳ sau
                                </span>
                              }
                            </div>
                          </li>
                        }
                      </ul>
                    </div>
                  }

                  @if (followup().length > 0) {
                    <div class="space-y-2.5" data-testid="review-followup">
                      <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                        Kết quả cam kết kỳ trước
                      </h4>
                      <ul class="divide-y divide-[var(--hairline-subtle)] rounded-lg border border-[var(--outline-variant)]">
                        @for (f of followup(); track f.id) {
                          <li class="flex flex-wrap items-center justify-between gap-3 px-3.5 py-2.5 text-[13px]">
                            <span class="min-w-0 flex-1 text-[var(--on-surface)]">{{ f.text }}</span>
                            <span
                              class="inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                              [style.background-color]="
                                followupTone(f.status) === 'success'
                                  ? 'var(--primary-soft)'
                                  : followupTone(f.status) === 'warn'
                                    ? 'var(--warning-soft)'
                                    : 'var(--surface-container-low)'
                              "
                              [style.color]="
                                followupTone(f.status) === 'success'
                                  ? 'var(--primary)'
                                  : followupTone(f.status) === 'warn'
                                    ? 'var(--warning)'
                                    : 'var(--on-surface-variant)'
                              "
                            >
                              {{ followupLabel(f.status) }}
                            </span>
                          </li>
                        }
                      </ul>
                    </div>
                  }
                </div>
              }

              <!-- Recorded Learner Reflection -->
              @if (reflectionItems().length > 0) {
                <div class="p-5" data-testid="weekly-review-recorded-reflection">
                  <div class="rounded-xl border border-[var(--hairline)] bg-[var(--surface-container-low)]/60 p-4 space-y-3">
                    <h4 class="font-sans text-xs font-semibold text-[var(--on-surface-variant)]">
                      Phản tư của bạn
                    </h4>
                    <dl class="grid grid-cols-1 gap-4 md:grid-cols-3 text-[13px]">
                      @for (entry of reflectionItems(); track entry.key) {
                        <div class="space-y-1">
                          <dt class="text-xs font-medium text-[var(--on-surface-variant)]">
                            {{ entry.label }}
                          </dt>
                          <dd class="leading-relaxed whitespace-pre-line text-[var(--on-surface)]">
                            {{ entry.value }}
                          </dd>
                        </div>
                      }
                    </dl>
                  </div>
                </div>
              }

              <!-- Reassurance Note -->
              <div class="flex items-start gap-2.5 bg-[var(--surface-container-low)]/30 px-5 py-3.5 text-xs leading-relaxed text-[var(--on-surface-variant)]">
                <lucide-icon name="check-circle-2" [size]="15" class="mt-0.5 shrink-0 text-[var(--primary)]" aria-hidden="true" />
                <span>
                  Ngân sách dời lịch tuần của lộ trình đã được đặt lại cho tuần mới. Mọi điều chỉnh lịch từ đề xuất vẫn được lập dưới dạng bản nháp và chỉ áp dụng khi bạn xác nhận.
                </span>
              </div>
            </div>
          } @else {
            <div class="flex flex-col items-center justify-center px-6 py-12 text-center">
              <div class="grid size-12 place-items-center rounded-full bg-[var(--primary-soft)] text-[var(--primary)]" aria-hidden="true">
                <lucide-icon name="calendar-days" [size]="22" />
              </div>
              <h3 id="review-output-heading" class="mt-3 text-base font-semibold text-[var(--on-surface)]">
                Chưa có bản đánh giá tuần nào
              </h3>
              <p class="mt-1 max-w-md text-xs leading-relaxed text-[var(--on-surface-variant)]">
                Tạo đánh giá tuần đầu tiên để tổng hợp số liệu học tập, nhìn rõ điểm mạnh và chốt cam kết cho tuần tới.
              </p>
              @if (!isComposerVisible()) {
                <button
                  type="button"
                  (click)="openComposer()"
                  class="mt-4 inline-flex min-h-11 items-center gap-1.5 rounded-full bg-[var(--primary)] px-5 text-xs font-medium text-[var(--on-primary)] hover:bg-[var(--primary-container)] cursor-pointer"
                >
                  <lucide-icon name="plus" [size]="14" aria-hidden="true" />
                  <span>Tạo đánh giá tuần đầu tiên</span>
                </button>
              }
            </div>
          }
        </section>

        <!-- RIGHT (4 cols): Weekly Review Archive -->
        <aside
          class="min-w-0 overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] lg:col-span-4"
          aria-labelledby="review-archive-heading"
        >
          <div class="flex items-center justify-between gap-2 border-b border-[var(--outline-variant)] px-4 py-4 sm:px-5">
            <h3 id="review-archive-heading" class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
              Lịch sử đánh giá tuần
            </h3>
            <span class="shrink-0 rounded-full bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium ff-tabular text-[var(--on-surface-variant)]">
              {{ weeklyReviews().length }} bản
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
            <div class="animate-pulse divide-y divide-[var(--hairline-subtle)]">
              @for (slot of [0, 1, 2]; track slot) {
                <div class="space-y-2 px-5 py-4">
                  <div class="h-4 w-36 rounded bg-[var(--surface-container-high)]"></div>
                  <div class="h-3 w-full rounded bg-[var(--surface-container-low)]"></div>
                </div>
              }
            </div>
          } @else if (weeklyReviews().length === 0) {
            <div data-testid="weekly-review-empty" class="flex flex-col items-center justify-center px-5 py-8 text-center">
              <div class="grid size-10 place-items-center rounded-full bg-[var(--surface-container-low)] text-[var(--on-surface-variant)]" aria-hidden="true">
                <lucide-icon name="file-text" [size]="18" />
              </div>
              <p class="mt-3 text-sm font-medium text-[var(--on-surface)]">
                Chưa có bản tổng kết nào
              </p>
              <p class="mt-1 text-xs text-[var(--on-surface-variant)]">
                Các bản tổng kết tuần sau khi tạo sẽ được lưu lại tại đây.
              </p>
            </div>
          } @else {
            <ul
              class="divide-y divide-[var(--hairline-subtle)]"
              aria-label="Danh sách lịch sử đánh giá tuần"
            >
              @for (item of visibleArchive(); track item.id) {
                <li>
                  <button
                    type="button"
                    data-testid="review-archive-item"
                    [attr.aria-current]="selectedReview()?.id === item.id ? 'true' : null"
                    (click)="selectReview.emit(item.id)"
                    [class]="
                      selectedReview()?.id === item.id
                        ? 'w-full text-left px-4 py-3.5 sm:px-5 transition-colors duration-150 cursor-pointer bg-[var(--surface-container-low)] border-l-[3px] border-l-[var(--primary)] focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[var(--primary)]'
                        : 'w-full text-left px-4 py-3.5 sm:px-5 transition-colors duration-150 cursor-pointer border-l-[3px] border-l-transparent hover:bg-[var(--surface-container-low)]/60 focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[var(--primary)]'
                    "
                  >
                    <div class="flex items-baseline justify-between gap-2">
                      <span
                        class="text-[13px] ff-tabular text-[var(--on-surface)]"
                        [class.font-semibold]="selectedReview()?.id === item.id"
                        [class.font-medium]="selectedReview()?.id !== item.id"
                      >
                        {{ formatDateRange(item.period_start, item.period_end) }}
                      </span>
                      @if (isCurrentPeriod(item)) {
                        <span class="shrink-0 rounded-full bg-[var(--primary-soft)] px-2 py-0.5 text-[11px] font-medium text-[var(--primary)]">
                          Tuần đang xem
                        </span>
                      }
                    </div>
                    @if (roadmapTitleById(item.roadmap_id); as rmTitle) {
                      <div class="mt-0.5 truncate text-xs text-[var(--on-surface-variant)]">
                        {{ rmTitle }}
                      </div>
                    }
                    <div class="mt-1.5 flex flex-wrap items-center gap-2 text-[11.5px] ff-tabular text-[var(--on-surface-variant)]">
                      @if (archiveAdherence(item); as adh) {
                        <span class="font-medium text-[var(--on-surface)]">{{ adh }}% bám lịch</span>
                      }
                      @if (archiveTrend(item); as tr) {
                        <span>· {{ trendLabel(tr) }}</span>
                      }
                    </div>
                    <p class="mt-1.5 line-clamp-2 text-xs leading-relaxed text-[var(--on-surface-variant)]">
                      {{ item.strengths_feedback }}
                    </p>
                  </button>
                </li>
              }
            </ul>

            @if (archiveLastPage() > 0) {
              <div
                class="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--outline-variant)] px-4 py-2 sm:px-5"
                role="group"
                aria-label="Phân trang lịch sử đánh giá tuần"
              >
                <span class="text-xs ff-tabular text-[var(--on-surface-variant)]" aria-live="polite">
                  {{ archiveOffset() + 1 }}–{{ archiveOffset() + visibleArchive().length }} / {{ weeklyReviews().length }}
                </span>
                <div class="flex items-center gap-1">
                  <button
                    type="button"
                    class="min-h-10 rounded-lg px-2.5 text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-[var(--primary)] disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                    [disabled]="archivePageIndex() === 0"
                    (click)="archivePage.set(archivePageIndex() - 1)"
                  >
                    Trước
                  </button>
                  <button
                    type="button"
                    class="min-h-10 rounded-lg px-2.5 text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-[var(--primary)] disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                    [disabled]="archivePageIndex() === archiveLastPage()"
                    (click)="archivePage.set(archivePageIndex() + 1)"
                  >
                    Tiếp theo
                  </button>
                </div>
              </div>
            }
          }
        </aside>
      </div>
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
  readonly selectReview = output<string>();
  readonly retryReviews = output<void>();
  readonly dismissGenerateFeedback = output<void>();

  /** Collapsible composer: auto-open when 0 reviews exist, collapsed by default when reviews exist. */
  private readonly userToggledComposer = signal<boolean | null>(null);

  protected readonly isComposerVisible = computed(() => {
    if (this.generatingReview() || Boolean(this.generateReviewError())) {
      return true;
    }
    const manual = this.userToggledComposer();
    if (manual !== null) {
      return manual;
    }
    return this.weeklyReviews().length === 0 && !this.reviewsLoading();
  });

  /** Learner's ticks for last week's non-measurable commitments. */
  protected readonly previousMarks = signal<Record<string, boolean>>({});

  protected readonly archivePageSize = 4;
  protected readonly archivePage = linkedSignal({
    source: this.selectedRoadmapId,
    computation: () => 0,
  });
  protected readonly archiveLastPage = computed(() =>
    Math.floor(Math.max(0, this.weeklyReviews().length - 1) / this.archivePageSize)
  );
  protected readonly archivePageIndex = computed(() =>
    Math.min(this.archivePage(), this.archiveLastPage())
  );
  protected readonly archiveOffset = computed(() => this.archivePageIndex() * this.archivePageSize);
  protected readonly visibleArchive = computed(() =>
    this.weeklyReviews().slice(this.archiveOffset(), this.archiveOffset() + this.archivePageSize)
  );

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
  protected readonly insights = computed(() =>
    readSummaryInsights(this.selectedReview()?.quantitative_summary)
  );
  protected readonly followupRatePct = computed<number | null>(() =>
    readSummaryNumber(this.selectedReview()?.quantitative_summary, 'action_followup_rate_pct')
  );
  protected readonly hasInsightBadges = computed(
    () =>
      Boolean(this.insights().trend) ||
      Boolean(this.insights().mainBottleneck && this.insights().mainBottleneck !== 'NONE') ||
      this.followupRatePct() !== null
  );

  protected readonly metricCells = computed<MetricCell[]>(() => {
    const qs = this.selectedReview()?.quantitative_summary;
    const completedMins = readSummaryNumber(qs, 'completed_minutes');
    const plannedMins = readSummaryNumber(qs, 'planned_minutes');
    const adherence = readSummaryNumber(qs, 'adherence_rate_pct');
    const doneTasks = readSummaryNumber(qs, 'completed_tasks_count');
    const plannedTasks = readSummaryNumber(qs, 'planned_tasks_count');
    const overdue = readSummaryNumber(qs, 'overdue_tasks_count');
    const backlogOverdue = readSummaryNumber(qs, 'backlog_overdue_tasks_count');
    const sessions = readSummaryNumber(qs, 'completed_sessions_count');
    const proofs = readSummaryNumber(qs, 'proofs_count');

    const hoursSub =
      completedMins !== null && plannedMins !== null && plannedMins > 0
        ? `${completedMins} / ${plannedMins} phút`
        : completedMins !== null
          ? `${completedMins} phút học`
          : 'Chưa ghi nhận';

    const adherenceSub =
      doneTasks !== null && plannedTasks !== null
        ? `${doneTasks}/${plannedTasks} nhiệm vụ`
        : doneTasks !== null
          ? `${doneTasks} nhiệm vụ xong`
          : 'Độ bám kế hoạch';

    const sessionSub =
      backlogOverdue !== null && backlogOverdue > 0
        ? `${backlogOverdue} tồn đọng`
        : proofs !== null && proofs > 0
          ? `${proofs} bài kiểm chứng`
          : '0 tồn đọng';

    return [
      {
        label: 'Giờ học',
        value: formatMinutesAsHours(completedMins),
        subtext: hoursSub,
        tone: completedMins !== null && completedMins > 0 ? 'moss' : 'default',
      },
      {
        label: 'Hoàn thành',
        value: adherence !== null ? `${formatCompactNumber(adherence)}%` : '—',
        subtext: adherenceSub,
        tone: adherence !== null && adherence >= 80 ? 'moss' : 'default',
      },
      {
        label: 'Quá hạn trong kỳ',
        value: overdue !== null ? String(overdue) : '0',
        subtext: overdue !== null && overdue > 0 ? 'Cần ưu tiên xử lý' : 'Không quá hạn',
        tone: overdue !== null && overdue > 0 ? 'warn' : 'default',
      },
      {
        label: 'Phiên học / Tồn đọng',
        value: sessions !== null ? `${sessions} phiên` : '—',
        subtext: sessionSub,
        tone: 'default',
      },
    ];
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

  protected readonly describeTarget = describeTarget;
  protected readonly followupLabel = followupLabel;
  protected readonly followupTone = followupTone;
  protected readonly formatDateRange = formatDateRange;
  protected readonly trendLabel = trendLabel;
  protected readonly trendIconName = trendIconName;
  protected readonly bottleneckLabel = bottleneckLabel;

  protected toggleComposer(): void {
    this.userToggledComposer.set(!this.isComposerVisible());
  }

  protected openComposer(): void {
    this.userToggledComposer.set(true);
  }

  protected closeComposer(): void {
    this.userToggledComposer.set(false);
  }

  protected onToggleMark(itemId: string, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.previousMarks.update((prev) => ({ ...prev, [itemId]: checked }));
  }

  protected isCurrentPeriod(item: WeeklyReviewResponseDTO): boolean {
    return item.period_start === this.periodStart() && item.period_end === this.periodEnd();
  }

  protected archiveAdherence(item: WeeklyReviewResponseDTO): string | null {
    const adh = readSummaryNumber(item.quantitative_summary, 'adherence_rate_pct');
    return adh !== null ? formatCompactNumber(adh) : null;
  }

  protected archiveTrend(item: WeeklyReviewResponseDTO): string | null {
    return readSummaryInsights(item.quantitative_summary).trend;
  }

  protected trendPillBg(trend: string): string {
    switch (trendTone(trend)) {
      case 'up':
        return 'var(--primary-soft)';
      case 'down':
        return 'var(--warning-soft)';
      default:
        return 'var(--surface-container-low)';
    }
  }

  protected trendPillBorder(trend: string): string {
    switch (trendTone(trend)) {
      case 'up':
        return 'color-mix(in srgb, var(--primary) 30%, transparent)';
      case 'down':
        return 'color-mix(in srgb, var(--warning) 30%, transparent)';
      default:
        return 'var(--outline-variant)';
    }
  }

  protected trendPillColor(trend: string): string {
    switch (trendTone(trend)) {
      case 'up':
        return 'var(--primary)';
      case 'down':
        return 'var(--warning)';
      default:
        return 'var(--on-surface-variant)';
    }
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

  protected formatDateTime(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleString('vi-VN', {
      hour: '2-digit',
      minute: '2-digit',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    });
  }
}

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
  CalendarRange,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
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
import type {
  AnalyticsApiError,
  MonthlyReflectionFormValue,
  RoadmapResponse,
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
  formatMinutesAsHours,
  formatMonthLabel,
  formatMonthYear,
  parseActionItems,
  parseFollowup,
  readSummaryInsights,
  readSummaryNumber,
  selfReportItems,
  trendIconName,
  trendLabel,
  trendTone,
} from '../utils/review.presenter';

interface MonthOption {
  readonly key: string;
  readonly year: number;
  readonly month: number;
  readonly label: string;
}

interface MonthlyMetricCell {
  readonly label: string;
  readonly value: string;
  readonly subtext: string;
  readonly tone?: 'default' | 'moss' | 'warn';
}

interface ReflectionDisplayItem {
  readonly key: string;
  readonly label: string;
  readonly value: string;
}

export interface GenerateMonthlyReviewEvent {
  roadmapId: string;
  year: number;
  month: number;
  reflection?: MonthlyReflectionFormValue;
  previousActionMarks?: Record<string, boolean>;
}

/**
 * Dedicated Monthly SRL Review tab: full month/year selector, optional reflection composer,
 * 8/4 reading workspace with balanced 4-cell metric strip and clearly labeled editorial sections,
 * plus selectable monthly history.
 */
@Component({
  selector: 'app-analytics-monthly-review-tab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        CalendarRange,
        CheckCircle2,
        ChevronDown,
        ChevronLeft,
        ChevronRight,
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
    <div class="space-y-5 lg:space-y-6" data-testid="monthly-review-tab">
      <!-- Top Action Bar -->
      <section
        class="overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
        aria-label="Điều khiển đánh giá tháng"
      >
        <div class="flex flex-col gap-4 px-4 py-4 sm:px-5 lg:flex-row lg:items-center lg:justify-between">
          <div class="space-y-0.5 min-w-0">
            <h2 class="font-sans text-base font-semibold text-[var(--on-surface)]">
              Đánh giá tháng
            </h2>
            <p class="text-xs leading-relaxed text-[var(--on-surface-variant)]">
              Nhìn lại xu hướng cả tháng, mức độ giữ cam kết hằng tuần và tiến triển năng lực.
            </p>
          </div>

          <div class="flex flex-wrap items-center gap-2.5">
            <!-- Month / Year Navigator + Select -->
            <div
              class="inline-flex h-11 items-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-0.5"
              role="group"
              aria-label="Chọn tháng cần đánh giá"
            >
              <button
                type="button"
                data-testid="monthly-prev-month-btn"
                aria-label="Tháng trước"
                [disabled]="!canGoPrevMonth()"
                (click)="stepMonth(1)"
                class="grid size-9 place-items-center rounded-md text-[var(--on-surface-variant)] transition-colors hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
              >
                <lucide-icon name="chevron-left" [size]="16" aria-hidden="true" />
              </button>

              <div class="relative">
                <label for="monthly-period-select" class="sr-only">Chọn tháng</label>
                <select
                  id="monthly-period-select"
                  data-testid="monthly-period-select"
                  [value]="selectedMonthKey()"
                  (change)="onMonthSelectChange($event)"
                  class="ff-native-select h-9 bg-transparent pl-2.5 pr-7 text-xs font-medium text-[var(--on-surface)] ff-tabular focus:outline-none cursor-pointer"
                >
                  @for (opt of monthOptions(); track opt.key) {
                    <option [value]="opt.key" [selected]="opt.key === selectedMonthKey()">
                      {{ opt.label }}
                    </option>
                  }
                </select>
                <span
                  class="pointer-events-none absolute right-1.5 top-1/2 -translate-y-1/2 inline-flex items-center justify-center text-[var(--on-surface-variant)]"
                  aria-hidden="true"
                >
                  <lucide-icon name="chevron-down" [size]="14" aria-hidden="true" />
                </span>
              </div>

              <button
                type="button"
                data-testid="monthly-next-month-btn"
                aria-label="Tháng sau"
                [disabled]="!canGoNextMonth()"
                (click)="stepMonth(-1)"
                class="grid size-9 place-items-center rounded-md text-[var(--on-surface-variant)] transition-colors hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
              >
                <lucide-icon name="chevron-right" [size]="16" aria-hidden="true" />
              </button>
            </div>

            <!-- Target Roadmap Selector (shown when viewing all roadmaps or multiple exist) -->
            @if (roadmaps().length > 0 && !selectedRoadmapId()) {
              <div class="relative w-full min-w-0 sm:w-56">
                <label for="monthly-target-roadmap-select" class="sr-only">Lộ trình đánh giá tháng</label>
                <select
                  id="monthly-target-roadmap-select"
                  data-testid="monthly-target-roadmap-select"
                  [value]="targetRoadmapId()"
                  (change)="onTargetRoadmapChange($event)"
                  class="ff-native-select h-11 w-full truncate rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] pl-3 pr-9 text-xs font-medium text-[var(--on-surface)] transition-colors hover:border-[var(--outline)] focus-visible:outline-2 focus-visible:outline-[var(--primary)] cursor-pointer"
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

            <!-- Optional Reflection Toggle -->
            <button
              type="button"
              data-testid="toggle-monthly-reflection-btn"
              [attr.aria-expanded]="reflectionOpen()"
              (click)="reflectionOpen.set(!reflectionOpen())"
              class="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3.5 text-xs font-medium text-[var(--on-surface)] transition-colors duration-150 cursor-pointer hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
            >
              @if (reflectionOpen()) {
                <lucide-icon name="x" [size]="14" aria-hidden="true" />
                <span>Ẩn phản tư tháng</span>
              } @else {
                <lucide-icon name="plus" [size]="14" aria-hidden="true" />
                <span>Thêm phản tư tháng</span>
              }
            </button>

            <!-- Primary Generate / Update CTA -->
            <button
              type="button"
              data-testid="generate-monthly-review-btn"
              [disabled]="generating() || !targetRoadmapId()"
              (click)="onGenerate()"
              class="inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-[var(--primary)] px-4 text-xs font-medium text-[var(--on-primary)] transition-colors duration-150 cursor-pointer hover:bg-[var(--primary-container)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)] disabled:cursor-not-allowed disabled:opacity-50"
            >
              @if (generating()) {
                <lucide-icon name="refresh-cw" [size]="14" class="animate-spin" aria-hidden="true" />
                <span>Đang tổng hợp...</span>
              } @else {
                <span>{{ hasReviewForSelectedMonth() ? 'Cập nhật đánh giá tháng' : 'Tạo đánh giá tháng' }}</span>
              }
            </button>
          </div>
        </div>

        <!-- Optional Collapsible Monthly Reflection Form -->
        @if (reflectionOpen()) {
          <form
            data-testid="monthly-reflection-form"
            class="space-y-4 border-t border-[var(--outline-variant)] bg-[var(--surface-container-low)]/35 px-4 py-4 sm:px-5 sm:py-5"
            (submit)="onFormSubmit($event)"
          >
            <div class="grid gap-4 lg:grid-cols-3">
              <div class="flex min-w-0 flex-col gap-1.5">
                <label for="monthly-best-win" class="text-[13px] font-medium text-[var(--on-surface)]">
                  1. Thành tựu nổi bật nhất tháng này?
                </label>
                <textarea
                  id="monthly-best-win"
                  rows="2"
                  data-testid="monthly-best-win-input"
                  [value]="bestWin()"
                  (input)="onTextInput(bestWin, $event)"
                  placeholder="Ví dụ: Duy trì đều nhịp học 4 tuần liên tiếp..."
                  class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3.5 py-2.5 text-[13px] text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] focus:border-[var(--primary)] focus:outline-none resize-y"
                ></textarea>
              </div>

              <div class="flex min-w-0 flex-col gap-1.5">
                <label for="monthly-biggest-blocker" class="text-[13px] font-medium text-[var(--on-surface)]">
                  2. Trở ngại lớn nhất trong tháng?
                </label>
                <textarea
                  id="monthly-biggest-blocker"
                  rows="2"
                  data-testid="monthly-biggest-blocker-input"
                  [value]="biggestBlocker()"
                  (input)="onTextInput(biggestBlocker, $event)"
                  placeholder="Ví dụ: Tuần 3 quá tải công việc khiến tồn đọng bài ôn..."
                  class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3.5 py-2.5 text-[13px] text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] focus:border-[var(--primary)] focus:outline-none resize-y"
                ></textarea>
              </div>

              <div class="flex min-w-0 flex-col gap-1.5">
                <label for="monthly-next-commitment" class="text-[13px] font-medium text-[var(--on-surface)]">
                  3. Trọng tâm chiến lược tháng tới?
                </label>
                <textarea
                  id="monthly-next-commitment"
                  rows="2"
                  data-testid="monthly-next-commitment-input"
                  [value]="nextMonthCommitment()"
                  (input)="onTextInput(nextMonthCommitment, $event)"
                  placeholder="Ví dụ: Hoàn thành cột mốc 2 và kiểm chứng kiến thức..."
                  class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3.5 py-2.5 text-[13px] text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] focus:border-[var(--primary)] focus:outline-none resize-y"
                ></textarea>
              </div>
            </div>

            @if (selfReportItems().length > 0) {
              <fieldset
                class="space-y-2 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-3.5"
                data-testid="monthly-previous-commitments-fieldset"
              >
                <legend class="px-1 text-xs font-semibold text-[var(--on-surface)]">
                  Tháng trước bạn đã thực hiện những cam kết này chưa?
                </legend>
                @for (item of selfReportItems(); track item.id) {
                  <label class="flex min-h-8 cursor-pointer items-start gap-2.5 text-[13px] text-[var(--on-surface)]">
                    <input
                      type="checkbox"
                      class="mt-0.5 size-4 accent-[var(--primary)]"
                      [checked]="previousMarks()[item.id] === true"
                      (change)="onToggleMark(item.id, $event)"
                    />
                    <span>{{ item.text }}</span>
                  </label>
                }
              </fieldset>
            }

            <div class="flex justify-end">
              <button
                type="submit"
                [disabled]="generating() || !targetRoadmapId()"
                class="inline-flex min-h-11 items-center gap-2 rounded-full bg-[var(--primary)] px-5 text-xs font-medium text-[var(--on-primary)] hover:bg-[var(--primary-container)] disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
              >
                <span>Gửi phản tư & tổng hợp {{ selectedMonthOption().label }}</span>
              </button>
            </div>
          </form>
        }

        @if (roadmaps().length === 0) {
          <div class="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--hairline-subtle)] px-4 py-3.5 sm:px-5">
            <p class="text-xs text-[var(--on-surface-variant)]">
              Bạn cần có ít nhất một lộ trình học để tạo đánh giá tháng.
            </p>
            <a
              routerLink="/roadmaps"
              class="inline-flex min-h-10 items-center rounded-full border border-[var(--outline-variant)] px-4 text-xs font-medium text-[var(--on-surface)] no-underline hover:bg-[var(--surface-container-low)]"
            >
              Tạo lộ trình
            </a>
          </div>
        }
      </section>

      <!-- Generate Error / Success Feedback -->
      @if (generateError(); as err) {
        <ff-error-state
          data-testid="monthly-review-error"
          [title]="
            err.status === 429 && err.code !== 'AI_RATE_LIMIT_EXCEEDED'
              ? 'Hết lượt sử dụng AI'
              : 'Không thể tạo Đánh giá Tháng'
          "
          [message]="err.message"
          [code]="err.code"
          [correlationId]="err.correlationId ?? null"
          [showRetry]="false"
          [dismissible]="true"
          [compact]="true"
          [secondaryActionLabel]="
            err.status === 429 && err.code !== 'AI_RATE_LIMIT_EXCEEDED' ? 'Nâng cấp Premium' : ''
          "
          [secondaryRouterLink]="
            err.status === 429 && err.code !== 'AI_RATE_LIMIT_EXCEEDED' ? '/checkout' : null
          "
          (dismiss)="dismissFeedback.emit()"
        />
      }

      @if (generateSuccess()) {
        <div
          role="status"
          aria-live="polite"
          data-testid="monthly-review-success"
          class="flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-xs text-[var(--on-surface)]"
          [style.background-color]="'var(--primary-soft)'"
          [style.border-color]="'color-mix(in srgb, var(--primary) 35%, var(--outline-variant))'"
        >
          <div class="flex items-center gap-2.5">
            <lucide-icon name="check-circle-2" [size]="16" class="shrink-0 text-[var(--primary)]" aria-hidden="true" />
            <span>Đã tổng hợp Đánh giá Tháng thành công và lưu vào lịch sử.</span>
          </div>
          <button
            type="button"
            class="min-h-9 shrink-0 rounded-md px-2 text-xs font-medium text-[var(--primary)] hover:underline cursor-pointer"
            (click)="dismissFeedback.emit()"
          >
            Đóng
          </button>
        </div>
      }

      <!-- 8/4 Asymmetric Reading Workspace -->
      <div class="grid grid-cols-1 items-start gap-5 lg:grid-cols-12 lg:gap-6">
        <!-- LEFT (8 cols): Selected Monthly Review Reader -->
        <section
          class="min-w-0 overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] lg:col-span-8"
          aria-labelledby="monthly-review-heading"
        >
          @if (loading() && !selectedReview()) {
            <div class="space-y-4 p-5 animate-pulse">
              <div class="h-6 w-52 rounded bg-[var(--surface-container-high)]"></div>
              <div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
                @for (slot of [0, 1, 2, 3]; track slot) {
                  <div class="h-16 rounded-lg bg-[var(--surface-container-low)]"></div>
                }
              </div>
              <div class="h-24 rounded-lg bg-[var(--surface-container-low)]"></div>
              <div class="h-24 rounded-lg bg-[var(--surface-container-low)]"></div>
            </div>
          } @else if (selectedReview(); as rev) {
            <div class="divide-y divide-[var(--hairline-subtle)]" data-testid="monthly-review-content">
              <!-- Editorial Header -->
              <div class="space-y-3 p-5">
                <div class="space-y-1.5">
                  <div class="flex flex-wrap items-center gap-2">
                    <h3
                      id="monthly-review-heading"
                      class="font-sans text-lg font-semibold tracking-tight text-[var(--on-surface)] ff-tabular"
                    >
                      {{ formatMonthLabel(rev.period_start) }}
                    </h3>
                    @if (roadmapTitleById(rev.roadmap_id); as rmTitle) {
                      <span class="inline-flex items-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium text-[var(--on-surface-variant)]">
                        {{ rmTitle }}
                      </span>
                    }
                  </div>
                  <p class="text-xs ff-tabular text-[var(--on-surface-variant)]">
                    Cập nhật lúc {{ formatDateTime(rev.generated_at) }}
                  </p>
                </div>

                <!-- Trend & Bottleneck Insight Pills -->
                @if (hasInsightBadges()) {
                  <div class="flex flex-wrap items-center gap-2" data-testid="monthly-review-insights">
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
                  </div>
                }

                <!-- Balanced 4-Cell Hairline Tabular Metric Strip -->
                <dl
                  data-testid="monthly-review-metrics"
                  class="grid grid-cols-2 overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/40 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[var(--outline-variant)]"
                >
                  @for (m of metrics(); track m.label) {
                    <div class="px-3.5 py-3">
                      <dt class="text-[11.5px] font-medium text-[var(--on-surface-variant)]">
                        {{ m.label }}
                      </dt>
                      <dd
                        class="mt-1 text-lg font-semibold ff-tabular leading-tight"
                        [style.color]="
                          m.tone === 'moss'
                            ? 'var(--primary)'
                            : m.tone === 'warn'
                              ? 'var(--warning)'
                              : 'var(--on-surface)'
                        "
                      >
                        {{ m.value }}
                      </dd>
                      <dd class="mt-0.5 text-[11px] ff-tabular text-[var(--on-surface-variant)]">
                        {{ m.subtext }}
                      </dd>
                    </div>
                  }
                </dl>
              </div>

              <!-- Clearly Labeled Editorial Sections -->
              <div class="space-y-4 p-5">
                <article class="rounded-r-xl border-l-[3px] border-l-[var(--primary)] bg-[var(--surface-container-low)]/45 px-4 py-3.5">
                  <div class="flex items-center gap-2">
                    <lucide-icon name="check-circle-2" [size]="15" class="shrink-0 text-[var(--primary)]" aria-hidden="true" />
                    <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                      Điểm mạnh trong tháng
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
                      Điểm nghẽn chính
                    </h4>
                  </div>
                  <p class="mt-2 text-sm leading-relaxed whitespace-pre-line text-[var(--on-surface)]">
                    {{ rev.bottlenecks_feedback }}
                  </p>
                </article>

                @if (rev.action_recommendations) {
                  <article class="rounded-r-xl border-l-[3px] border-l-[var(--on-surface)] bg-[var(--surface-container-low)]/60 px-4 py-3.5">
                    <div class="flex items-center gap-2">
                      <lucide-icon name="compass" [size]="15" class="shrink-0 text-[var(--on-surface)]" aria-hidden="true" />
                      <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                        Đề xuất chiến lược tháng tới
                      </h4>
                    </div>
                    <p class="mt-2 text-sm leading-relaxed whitespace-pre-line text-[var(--on-surface)]">
                      {{ rev.action_recommendations }}
                    </p>
                  </article>
                }
              </div>

              <!-- Action Items & Follow-up -->
              @if (actionItems().length > 0 || followup().length > 0) {
                <div class="space-y-5 p-5">
                  @if (actionItems().length > 0) {
                    <div class="space-y-2.5" data-testid="monthly-action-items">
                      <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                        Cam kết hành động
                      </h4>
                      <ul class="space-y-2">
                        @for (item of actionItems(); track item.id) {
                          <li class="flex items-start gap-2.5 rounded-lg border border-[var(--hairline)] bg-[var(--surface-container-low)]/40 px-3.5 py-2.5 text-[13px] text-[var(--on-surface)]">
                            <span class="mt-1.5 size-1.5 shrink-0 rounded-full bg-[var(--primary)]" aria-hidden="true"></span>
                            <div class="min-w-0">
                              <span class="leading-relaxed">{{ item.text }}</span>
                              @if (describeTarget(item); as target) {
                                <span class="mt-0.5 block text-xs text-[var(--on-surface-variant)]">
                                  {{ target }}
                                </span>
                              }
                            </div>
                          </li>
                        }
                      </ul>
                    </div>
                  }

                  @if (followup().length > 0) {
                    <div class="space-y-2.5" data-testid="monthly-review-followup">
                      <h4 class="font-sans text-sm font-semibold text-[var(--on-surface)]">
                        Đối chiếu cam kết kỳ trước
                      </h4>
                      <ul class="divide-y divide-[var(--hairline-subtle)] rounded-lg border border-[var(--outline-variant)]">
                        @for (f of followup(); track f.id) {
                          <li class="flex flex-wrap items-center justify-between gap-3 px-3.5 py-2.5 text-[13px]">
                            <span class="min-w-0 flex-1 text-[var(--on-surface)]">{{ f.text }}</span>
                            <span
                              class="inline-flex shrink-0 items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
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

              <!-- Recorded Monthly Reflection -->
              @if (reflectionItems().length > 0) {
                <div class="p-5" data-testid="monthly-recorded-reflection">
                  <div class="space-y-3 rounded-xl border border-[var(--hairline)] bg-[var(--surface-container-low)]/60 p-4">
                    <h4 class="font-sans text-xs font-semibold text-[var(--on-surface-variant)]">
                      Phản tư tháng của bạn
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
            </div>
          } @else {
            <div class="flex flex-col items-center justify-center px-6 py-12 text-center" data-testid="monthly-review-empty">
              <div class="grid size-12 place-items-center rounded-full bg-[var(--primary-soft)] text-[var(--primary)]" aria-hidden="true">
                <lucide-icon name="calendar-range" [size]="22" />
              </div>
              <h3 id="monthly-review-heading" class="mt-3 text-base font-semibold text-[var(--on-surface)]">
                Chưa có đánh giá tháng nào
              </h3>
              <p class="mt-1 max-w-md text-xs leading-relaxed text-[var(--on-surface-variant)]">
                Tạo đánh giá cho {{ selectedMonthOption().label }} để tổng hợp giờ học, tỷ lệ hoàn thành cam kết tuần và độ vững kiến thức.
              </p>
              <button
                type="button"
                data-testid="monthly-empty-create-btn"
                [disabled]="generating() || !targetRoadmapId()"
                (click)="onGenerate()"
                class="mt-4 inline-flex min-h-11 items-center gap-2 rounded-full bg-[var(--primary)] px-5 text-xs font-medium text-[var(--on-primary)] hover:bg-[var(--primary-container)] cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <lucide-icon name="plus" [size]="14" aria-hidden="true" />
                <span>Tạo đánh giá tháng này</span>
              </button>
            </div>
          }
        </section>

        <!-- RIGHT (4 cols): Monthly History -->
        <aside
          class="min-w-0 overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] lg:col-span-4"
          aria-labelledby="monthly-archive-heading"
        >
          <div class="flex items-center justify-between gap-2 border-b border-[var(--outline-variant)] px-4 py-4 sm:px-5">
            <h3 id="monthly-archive-heading" class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
              Lịch sử đánh giá tháng
            </h3>
            <span class="shrink-0 rounded-full bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium ff-tabular text-[var(--on-surface-variant)]">
              {{ monthlyReviews().length }} bản
            </span>
          </div>

          @if (loadError(); as err) {
            <div class="p-4">
              <ff-error-state
                data-testid="monthly-load-error"
                title="Không thể tải lịch sử đánh giá tháng"
                [message]="err.message"
                [code]="err.code"
                [correlationId]="err.correlationId ?? null"
                [compact]="true"
                (retry)="retryLoad.emit()"
              />
            </div>
          } @else if (loading() && monthlyReviews().length === 0) {
            <div class="animate-pulse divide-y divide-[var(--hairline-subtle)]">
              @for (slot of [0, 1, 2]; track slot) {
                <div class="space-y-2 px-5 py-4">
                  <div class="h-4 w-32 rounded bg-[var(--surface-container-high)]"></div>
                  <div class="h-3 w-full rounded bg-[var(--surface-container-low)]"></div>
                </div>
              }
            </div>
          } @else if (monthlyReviews().length === 0) {
            <div class="flex flex-col items-center justify-center px-5 py-8 text-center">
              <div class="grid size-10 place-items-center rounded-full bg-[var(--surface-container-low)] text-[var(--on-surface-variant)]" aria-hidden="true">
                <lucide-icon name="file-text" [size]="18" />
              </div>
              <p class="mt-3 text-sm font-medium text-[var(--on-surface)]">
                Chưa có bản ghi nào
              </p>
              <p class="mt-1 text-xs text-[var(--on-surface-variant)]">
                Các bản tổng kết tháng sau khi tạo sẽ được lưu tại đây để bạn so sánh tiến độ.
              </p>
            </div>
          } @else {
            <ul class="divide-y divide-[var(--hairline-subtle)]" aria-label="Danh sách đánh giá tháng đã tạo">
              @for (item of monthlyReviews(); track item.id) {
                <li>
                  <button
                    type="button"
                    data-testid="monthly-archive-item"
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
                        {{ formatMonthLabel(item.period_start) }}
                      </span>
                      @if (archiveHours(item); as hrs) {
                        <span class="shrink-0 text-xs ff-tabular font-medium text-[var(--primary)]">
                          {{ hrs }}
                        </span>
                      }
                    </div>
                    @if (roadmapTitleById(item.roadmap_id); as rmTitle) {
                      <div class="mt-0.5 truncate text-xs text-[var(--on-surface-variant)]">
                        {{ rmTitle }}
                      </div>
                    }
                    <p class="mt-1.5 line-clamp-2 text-xs leading-relaxed text-[var(--on-surface-variant)]">
                      {{ item.strengths_feedback }}
                    </p>
                  </button>
                </li>
              }
            </ul>
          }
        </aside>
      </div>
    </div>
  `,
})
export class AnalyticsMonthlyReviewTabComponent {
  readonly roadmaps = input<RoadmapResponse[]>([]);
  readonly selectedRoadmapId = input<string | null>(null);
  readonly monthlyReviews = input<WeeklyReviewResponseDTO[]>([]);
  readonly selectedReview = input<WeeklyReviewResponseDTO | null>(null);
  readonly loading = input<boolean>(false);
  readonly loadError = input<AnalyticsApiError | null>(null);
  readonly generating = input<boolean>(false);
  readonly generateError = input<AnalyticsApiError | null>(null);
  readonly generateSuccess = input<boolean>(false);
  /** Injectable clock for tests; defaults to "now". */
  readonly today = input<Date>(new Date());

  readonly generate = output<GenerateMonthlyReviewEvent>();
  readonly selectReview = output<string>();
  readonly retryLoad = output<void>();
  readonly dismissFeedback = output<void>();

  protected readonly describeTarget = describeTarget;
  protected readonly followupLabel = followupLabel;
  protected readonly followupTone = followupTone;
  protected readonly formatMonthLabel = formatMonthLabel;
  protected readonly trendLabel = trendLabel;
  protected readonly trendIconName = trendIconName;
  protected readonly bottleneckLabel = bottleneckLabel;

  protected readonly reflectionOpen = signal<boolean>(false);
  protected readonly bestWin = signal<string>('');
  protected readonly biggestBlocker = signal<string>('');
  protected readonly nextMonthCommitment = signal<string>('');
  protected readonly previousMarks = signal<Record<string, boolean>>({});

  /** Last 12 months (index 0 = current month, index 11 = 11 months ago). */
  protected readonly monthOptions = computed<MonthOption[]>(() => {
    const base = this.today();
    const list: MonthOption[] = [];
    for (let offset = 0; offset < 12; offset++) {
      const dt = new Date(base.getFullYear(), base.getMonth() - offset, 1);
      const year = dt.getFullYear();
      const month = dt.getMonth() + 1;
      list.push({
        key: `${year}-${String(month).padStart(2, '0')}`,
        year,
        month,
        label: formatMonthYear(year, month),
      });
    }
    return list;
  });

  protected readonly selectedMonthIndex = linkedSignal<Date, number>({
    source: this.today,
    computation: () => 0,
  });

  protected readonly selectedMonthOption = computed<MonthOption>(
    () => this.monthOptions()[this.selectedMonthIndex()] ?? this.monthOptions()[0]
  );

  protected readonly selectedMonthKey = computed<string>(() => this.selectedMonthOption().key);
  protected readonly canGoPrevMonth = computed<boolean>(
    () => this.selectedMonthIndex() < this.monthOptions().length - 1
  );
  protected readonly canGoNextMonth = computed<boolean>(() => this.selectedMonthIndex() > 0);

  protected readonly targetRoadmapId = linkedSignal<string>(() => {
    const globalSelected = this.selectedRoadmapId();
    if (globalSelected) return globalSelected;
    const list = this.roadmaps();
    if (list.length === 0) return '';
    return list.find((r) => r.status === 'ACTIVE')?.id ?? list[0].id;
  });

  protected readonly hasReviewForSelectedMonth = computed<boolean>(() => {
    const opt = this.selectedMonthOption();
    const prefix = `${opt.year}-${String(opt.month).padStart(2, '0')}`;
    const rmId = this.targetRoadmapId();
    return this.monthlyReviews().some(
      (r) => r.period_start.startsWith(prefix) && (!rmId || r.roadmap_id === rmId)
    );
  });

  private readonly previousMonthlyReview = computed<WeeklyReviewResponseDTO | null>(() => {
    const opt = this.selectedMonthOption();
    const selectedPrefix = `${opt.year}-${String(opt.month).padStart(2, '0')}-01`;
    const rmId = this.targetRoadmapId();
    return (
      this.monthlyReviews().find(
        (r) => r.roadmap_id === rmId && r.period_start < selectedPrefix
      ) ?? null
    );
  });

  protected readonly selfReportItems = computed<ReviewActionItem[]>(() =>
    selfReportItems(this.previousMonthlyReview()?.action_items)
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

  protected readonly hasInsightBadges = computed(
    () =>
      Boolean(this.insights().trend) ||
      Boolean(this.insights().mainBottleneck && this.insights().mainBottleneck !== 'NONE')
  );

  /** Strictly 4 balanced metric cells — no orphan 5th tile. */
  protected readonly metrics = computed<MonthlyMetricCell[]>(() => {
    const qs = this.selectedReview()?.quantitative_summary;
    const completedMins = readSummaryNumber(qs, 'completed_minutes');
    const sessions = readSummaryNumber(qs, 'completed_sessions_count');
    const adherence = readSummaryNumber(qs, 'adherence_rate_pct');
    const doneTasks = readSummaryNumber(qs, 'completed_tasks_count');
    const plannedTasks = readSummaryNumber(qs, 'planned_tasks_count');
    const weeklyFollowup = readSummaryNumber(qs, 'weekly_followup_rate_pct');
    const weeklyCount = readSummaryNumber(qs, 'weekly_reviews_count');
    const proofsPassed = readSummaryNumber(qs, 'proofs_passed_count');
    const proofsCount = readSummaryNumber(qs, 'proofs_count');
    const profDelta = readSummaryNumber(qs, 'proficient_concepts_delta');
    const profCount = readSummaryNumber(qs, 'proficient_concepts_count');

    const hoursSub =
      sessions !== null
        ? `${sessions} phiên học`
        : completedMins !== null
          ? `${completedMins} phút`
          : 'Chưa ghi nhận';

    const adherenceSub =
      doneTasks !== null && plannedTasks !== null
        ? `${doneTasks}/${plannedTasks} nhiệm vụ`
        : 'Độ bám kế hoạch';

    const weeklySub =
      weeklyCount !== null ? `${weeklyCount} tuần đã tổng kết` : 'Tỷ lệ giữ cam kết tuần';

    const masteryValue =
      proofsCount !== null
        ? `${proofsPassed ?? 0}/${proofsCount} đạt`
        : profDelta !== null
          ? `${profDelta >= 0 ? '+' : ''}${profDelta} vững`
          : profCount !== null
            ? `${profCount} vững`
            : '—';

    const masterySub =
      profDelta !== null
        ? `${profDelta >= 0 ? '+' : ''}${profDelta} khái niệm thành thạo`
        : profCount !== null
          ? `${profCount} khái niệm thành thạo`
          : 'Kết quả kiểm chứng';

    return [
      {
        label: 'Giờ học tháng',
        value: formatMinutesAsHours(completedMins),
        subtext: hoursSub,
        tone: completedMins !== null && completedMins > 0 ? 'moss' : 'default',
      },
      {
        label: 'Tỷ lệ hoàn thành',
        value: adherence !== null ? `${formatCompactNumber(adherence)}%` : '—',
        subtext: adherenceSub,
        tone: adherence !== null && adherence >= 80 ? 'moss' : 'default',
      },
      {
        label: 'Cam kết tuần',
        value: weeklyFollowup !== null ? `${formatCompactNumber(weeklyFollowup)}%` : '—',
        subtext: weeklySub,
        tone: weeklyFollowup !== null && weeklyFollowup >= 70 ? 'moss' : 'default',
      },
      {
        label: 'Kiểm chứng & Làm chủ',
        value: masteryValue,
        subtext: masterySub,
        tone: 'default',
      },
    ];
  });

  protected readonly reflectionItems = computed<ReflectionDisplayItem[]>(() => {
    const payload = this.selectedReview()?.user_reflection_payload;
    if (!payload || typeof payload !== 'object') return [];

    const labelMap: Record<string, string> = {
      best_win: 'Thành tựu nổi bật',
      biggest_blocker: 'Trở ngại lớn nhất',
      next_month_commitment: 'Trọng tâm tháng tới',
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

  protected stepMonth(deltaIndex: number): void {
    const next = this.selectedMonthIndex() + deltaIndex;
    if (next >= 0 && next < this.monthOptions().length) {
      this.selectedMonthIndex.set(next);
    }
  }

  protected onMonthSelectChange(event: Event): void {
    const target = event.target;
    if (target instanceof HTMLSelectElement) {
      const idx = this.monthOptions().findIndex((o) => o.key === target.value);
      if (idx >= 0) {
        this.selectedMonthIndex.set(idx);
      }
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

  protected onToggleMark(itemId: string, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.previousMarks.update((prev) => ({ ...prev, [itemId]: checked }));
  }

  protected onFormSubmit(event: Event): void {
    event.preventDefault();
    this.onGenerate();
  }

  protected onGenerate(): void {
    const roadmapId = this.targetRoadmapId();
    if (!roadmapId || this.generating()) return;
    const opt = this.selectedMonthOption();

    const reflection: MonthlyReflectionFormValue = {
      best_win: this.bestWin(),
      biggest_blocker: this.biggestBlocker(),
      next_month_commitment: this.nextMonthCommitment(),
    };
    const hasReflection =
      reflection.best_win.trim().length > 0 ||
      reflection.biggest_blocker.trim().length > 0 ||
      reflection.next_month_commitment.trim().length > 0;
    const marks = this.previousMarks();
    const hasMarks = Object.keys(marks).length > 0;

    this.generate.emit({
      roadmapId,
      year: opt.year,
      month: opt.month,
      ...(hasReflection ? { reflection } : {}),
      ...(hasMarks ? { previousActionMarks: marks } : {}),
    });
  }

  protected archiveHours(item: WeeklyReviewResponseDTO): string | null {
    const mins = readSummaryNumber(item.quantitative_summary, 'completed_minutes');
    return mins !== null ? formatMinutesAsHours(mins) : null;
  }

  protected roadmapTitleById(roadmapId: string): string | null {
    return this.roadmaps().find((r) => r.id === roadmapId)?.title ?? null;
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

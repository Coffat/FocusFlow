import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  ArrowRight,
  BarChart3,
  CalendarDays,
  CalendarRange,
  ChevronDown,
  Clock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
} from 'lucide-angular';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import {
  AnalyticsApiError,
  AnalyticsDailyMetricResponse,
  AnalyticsWeeklyResponse,
  EvidenceSessionItemResponse,
  RoadmapResponse,
  ScheduleChangeLogItemResponse,
  WeeklyReviewResponseDTO,
} from '../models/analytics.model';
import {
  formatCompactNumber,
  formatDateRange,
  formatMinutesAsHours,
  formatMonthLabel,
  readSummaryNumber,
} from '../utils/review.presenter';

interface TimeSufficiencySegment {
  key: 'JUST_RIGHT' | 'TOO_SHORT' | 'TOO_LONG';
  label: string;
  count: number;
  pct: number;
  colorVar: string;
}

@Component({
  selector: 'app-analytics-overview-tab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ArrowRight,
        BarChart3,
        CalendarDays,
        CalendarRange,
        ChevronDown,
        Clock,
        RefreshCw,
      }),
    },
  ],
  template: `
    <div class="space-y-5 lg:space-y-6">
      <!-- Top Periodic Review Snapshot Strip (Weekly + Monthly) -->
      <section
        aria-label="Tổng kết định kỳ gần nhất"
        class="grid grid-cols-1 gap-4 md:grid-cols-2 lg:gap-5"
      >
        <!-- Weekly Review Snapshot -->
        <article
          data-testid="overview-weekly-snapshot"
          class="flex flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 sm:p-5 transition-colors duration-150 hover:border-[var(--outline)]/70"
        >
          <div class="space-y-3">
            <div class="flex items-start justify-between gap-3">
              <div class="flex items-center gap-2.5 min-w-0">
                <span
                  class="grid size-9 shrink-0 place-items-center rounded-lg bg-[var(--primary-soft)] text-[var(--primary)]"
                  aria-hidden="true"
                >
                  <lucide-icon name="calendar-days" [size]="17" />
                </span>
                <div class="min-w-0">
                  <h2 class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
                    Đánh giá tuần gần nhất
                  </h2>
                  @if (latestWeeklyReview(); as rev) {
                    <p class="mt-0.5 truncate text-xs text-[var(--on-surface-variant)] ff-tabular">
                      {{ formatDateRange(rev.period_start, rev.period_end) }}
                      @if (roadmapTitleById(rev.roadmap_id); as rm) {
                        <span> · {{ rm }}</span>
                      }
                    </p>
                  } @else {
                    <p class="mt-0.5 text-xs text-[var(--on-surface-variant)]">
                      Chưa có bản tổng kết tuần
                    </p>
                  }
                </div>
              </div>
            </div>

            @if (weeklyReviewsLoading() && !latestWeeklyReview()) {
              <div class="space-y-2 animate-pulse py-1">
                <div class="h-4 w-44 rounded bg-[var(--surface-container-high)]"></div>
                <div class="h-3.5 w-full rounded bg-[var(--surface-container-low)]"></div>
              </div>
            } @else if (latestWeeklyReview(); as rev) {
              <div class="flex flex-wrap items-center gap-2 text-xs ff-tabular">
                @if (weeklySnapshotHours(); as hrs) {
                  <span class="inline-flex items-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-2.5 py-0.5 font-medium text-[var(--on-surface)]">
                    {{ hrs }} học
                  </span>
                }
                @if (weeklySnapshotAdherence(); as adh) {
                  <span class="inline-flex items-center rounded-full border border-[var(--outline-variant)] bg-[var(--primary-soft)] px-2.5 py-0.5 font-medium text-[var(--primary)]">
                    {{ adh }}% bám lịch
                  </span>
                }
              </div>
              <p class="line-clamp-2 text-[13px] leading-relaxed text-[var(--on-surface-variant)]">
                {{ rev.strengths_feedback || rev.action_recommendations }}
              </p>
            } @else {
              <p class="text-[13px] leading-relaxed text-[var(--on-surface-variant)]">
                Tổng hợp giờ học, nhận diện điểm nghẽn và chốt cam kết thực tế cho tuần mới.
              </p>
            }
          </div>

          <div class="mt-4 flex items-center justify-end border-t border-[var(--hairline-subtle)] pt-3">
            <button
              type="button"
              data-testid="overview-open-weekly-btn"
              (click)="openWeeklyTab.emit()"
              class="inline-flex min-h-11 items-center gap-1.5 rounded-full px-3.5 text-xs font-medium transition-colors duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
              [class]="
                latestWeeklyReview()
                  ? 'border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)]'
                  : 'bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)]'
              "
            >
              <span>{{ latestWeeklyReview() ? 'Mở đánh giá tuần' : 'Tạo ngay' }}</span>
              <lucide-icon name="arrow-right" [size]="14" aria-hidden="true" />
            </button>
          </div>
        </article>

        <!-- Monthly Review Snapshot -->
        <article
          data-testid="overview-monthly-snapshot"
          class="flex flex-col justify-between rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4 sm:p-5 transition-colors duration-150 hover:border-[var(--outline)]/70"
        >
          <div class="space-y-3">
            <div class="flex items-start justify-between gap-3">
              <div class="flex items-center gap-2.5 min-w-0">
                <span
                  class="grid size-9 shrink-0 place-items-center rounded-lg bg-[var(--surface-container-low)] text-[var(--on-surface)]"
                  aria-hidden="true"
                >
                  <lucide-icon name="calendar-range" [size]="17" />
                </span>
                <div class="min-w-0">
                  <h2 class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
                    Đánh giá tháng gần nhất
                  </h2>
                  @if (latestMonthlyReview(); as rev) {
                    <p class="mt-0.5 truncate text-xs text-[var(--on-surface-variant)] ff-tabular">
                      {{ formatMonthLabel(rev.period_start) }}
                      @if (roadmapTitleById(rev.roadmap_id); as rm) {
                        <span> · {{ rm }}</span>
                      }
                    </p>
                  } @else {
                    <p class="mt-0.5 text-xs text-[var(--on-surface-variant)]">
                      Chưa có bản tổng kết tháng
                    </p>
                  }
                </div>
              </div>
            </div>

            @if (monthlyReviewsLoading() && !latestMonthlyReview()) {
              <div class="space-y-2 animate-pulse py-1">
                <div class="h-4 w-44 rounded bg-[var(--surface-container-high)]"></div>
                <div class="h-3.5 w-full rounded bg-[var(--surface-container-low)]"></div>
              </div>
            } @else if (latestMonthlyReview(); as rev) {
              <div class="flex flex-wrap items-center gap-2 text-xs ff-tabular">
                @if (monthlySnapshotHours(); as hrs) {
                  <span class="inline-flex items-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-2.5 py-0.5 font-medium text-[var(--on-surface)]">
                    {{ hrs }} học
                  </span>
                }
                @if (monthlySnapshotAdherence(); as adh) {
                  <span class="inline-flex items-center rounded-full border border-[var(--outline-variant)] bg-[var(--primary-soft)] px-2.5 py-0.5 font-medium text-[var(--primary)]">
                    {{ adh }}% bám lịch
                  </span>
                }
                @if (monthlySnapshotFollowup(); as rate) {
                  <span class="inline-flex items-center rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-2.5 py-0.5 font-medium text-[var(--on-surface-variant)]">
                    {{ rate }}% cam kết tuần
                  </span>
                }
              </div>
              <p class="line-clamp-2 text-[13px] leading-relaxed text-[var(--on-surface-variant)]">
                {{ rev.strengths_feedback || rev.action_recommendations }}
              </p>
            } @else {
              <p class="text-[13px] leading-relaxed text-[var(--on-surface-variant)]">
                Nhìn lại xu hướng dài hạn theo tháng, tỷ lệ giữ cam kết tuần và tiến triển năng lực.
              </p>
            }
          </div>

          <div class="mt-4 flex items-center justify-end border-t border-[var(--hairline-subtle)] pt-3">
            <button
              type="button"
              data-testid="overview-open-monthly-btn"
              (click)="openMonthlyTab.emit()"
              class="inline-flex min-h-11 items-center gap-1.5 rounded-full px-3.5 text-xs font-medium transition-colors duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
              [class]="
                latestMonthlyReview()
                  ? 'border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)]'
                  : 'bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)]'
              "
            >
              <span>{{ latestMonthlyReview() ? 'Mở đánh giá tháng' : 'Tạo ngay' }}</span>
              <lucide-icon name="arrow-right" [size]="14" aria-hidden="true" />
            </button>
          </div>
        </article>
      </section>

      <!-- 7/5 Asymmetric Analytical Grid -->
      <div class="grid grid-cols-1 items-start gap-5 lg:grid-cols-12 lg:gap-6">
        <!-- LEFT COLUMN (7/12): Weekly Bar Chart + Post-session Check-in Rhythm -->
        <section
          class="lg:col-span-7 min-w-0 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden"
          aria-labelledby="weekly-chart-heading"
        >
          <!-- 1. Weekly Study Hours Bar Chart -->
          <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 border-b border-[var(--hairline-subtle)] px-4 py-4 sm:px-5">
            <div>
              <h2
                id="weekly-chart-heading"
                class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
              >
                Biểu đồ giờ học theo tuần
              </h2>
              @if (hasAnyStudiedMinutes()) {
                <p class="mt-0.5 text-xs ff-tabular text-[var(--on-surface-variant)]">
                  Tổng {{ totalWeekHoursText() }} ({{ totalWeekMinutes() }} phút) trong tuần đã chọn
                </p>
              } @else {
                <p class="mt-0.5 text-xs text-[var(--on-surface-variant)]">
                  Phân bổ thời gian tập trung từ Thứ 2 đến Chủ nhật
                </p>
              }
            </div>
            <ng-content select="[analytics-week-controls]" />
          </div>

          <div class="px-4 py-5 sm:px-5">
            @if (weeklyError(); as err) {
              <ff-error-state
                title="Không thể tải biểu đồ 7 ngày"
                [message]="err.message"
                [code]="err.code"
                [correlationId]="err.correlationId ?? null"
                [compact]="true"
                (retry)="retryWeekly.emit()"
              />
            } @else if (weeklyLoading() && dailyBreakdown().length === 0) {
              <div
                class="h-[220px] grid grid-cols-7 gap-3 items-end pt-6 pb-4 animate-pulse"
                aria-label="Đang tải biểu đồ phân bổ giờ học 7 ngày"
              >
                @for (bar of skeletonBars; track bar) {
                  <div class="flex flex-col items-center gap-2 h-full justify-end">
                    <div
                      class="w-full max-w-[36px] rounded-t-sm bg-[var(--surface-container-high)]"
                      [style.height.%]="bar"
                    ></div>
                    <div class="h-3 w-7 rounded bg-[var(--surface-container-high)]"></div>
                  </div>
                }
              </div>
            } @else if (dailyBreakdown().length === 0 || !hasAnyStudiedMinutes()) {
              <!-- Clean Borderless Empty State Inside Card (no double border) -->
              <div
                data-testid="weekly-chart-empty"
                class="flex flex-col items-center justify-center px-4 py-8 text-center"
              >
                <div
                  class="grid size-11 place-items-center rounded-full bg-[var(--primary-soft)] text-[var(--primary)]"
                  aria-hidden="true"
                >
                  <lucide-icon name="bar-chart-3" [size]="20" />
                </div>
                <h3 class="mt-3 text-[15px] font-semibold text-[var(--on-surface)]">
                  {{
                    weekly()?.completed_sessions_count
                      ? 'Chưa có phân bổ thời gian theo ngày'
                      : 'Tuần đã chọn chưa có phiên học'
                  }}
                </h3>
                @if (!weekly()?.completed_sessions_count) {
                  <p class="mt-1 max-w-sm text-xs leading-relaxed text-[var(--on-surface-variant)]">
                    Thời gian học theo từng ngày sẽ tự động hiển thị ngay sau khi bạn hoàn thành phiên học đầu tiên.
                  </p>
                  <a
                    routerLink="/workspace"
                    class="mt-4 inline-flex min-h-11 items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-5 py-2 text-xs font-medium text-[var(--on-surface)] no-underline transition-colors duration-150 hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
                  >
                    <span>Vào học</span>
                    <lucide-icon name="arrow-right" [size]="14" aria-hidden="true" />
                  </a>
                }
              </div>
            } @else {
              <!-- Interactive Bar Chart with Hover/Focus Tooltip Pill -->
              <div role="img" [attr.aria-label]="chartAriaLabel()" data-testid="weekly-bar-chart">
                <!-- Interactive Tooltip Readout Bar -->
                <div class="mb-3 flex min-h-7 items-center justify-between gap-2 text-xs">
                  @if (activeDayMetric(); as active) {
                    <div
                      data-testid="weekly-chart-tooltip"
                      class="inline-flex flex-wrap items-center gap-x-2 gap-y-0.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-3 py-1 text-xs text-[var(--on-surface)] ff-tabular"
                    >
                      <span class="font-semibold">{{ active.day_label }} ({{ shortDate(active.date) }})</span>
                      <span class="text-[var(--outline)]" aria-hidden="true">·</span>
                      <span class="font-semibold text-[var(--primary)]">{{ formatBarHours(active.minutes_studied) }}</span>
                      <span class="text-[var(--on-surface-variant)]">
                        ({{ active.sessions_count }} phiên · {{ active.pomodoros_completed }} Pomodoro)
                      </span>
                    </div>
                  } @else {
                    <span class="text-[12px] text-[var(--on-surface-variant)]">
                      Di chuột hoặc chạm vào cột để xem chi tiết từng ngày
                    </span>
                  }
                </div>

                <!-- Row 1: Plot Area -->
                <div class="relative h-[200px] pt-6 flex items-stretch">
                  <!-- Subtle Horizontal Gridlines + Y-axis labels -->
                  <div
                    class="absolute inset-x-0 top-6 bottom-0 flex flex-col justify-between pointer-events-none"
                    aria-hidden="true"
                  >
                    <div class="relative border-t border-dashed border-[var(--hairline)]">
                      <span
                        class="absolute -top-2 left-0 text-[11px] ff-tabular text-[var(--on-surface-variant)]"
                      >
                        {{ maxDailyMinutes() }}p
                      </span>
                    </div>
                    <div class="relative border-t border-dashed border-[var(--hairline)]">
                      <span
                        class="absolute -top-2 left-0 text-[11px] ff-tabular text-[var(--on-surface-variant)]"
                      >
                        {{ halfDailyMinutes() }}p
                      </span>
                    </div>
                    <div class="relative">
                      <span
                        class="absolute -top-2 left-0 text-[11px] ff-tabular text-[var(--on-surface-variant)]"
                      >
                        0p
                      </span>
                    </div>
                  </div>

                  <!-- Vertical Interactive Bars -->
                  <div
                    class="relative z-10 flex-1 pl-10 grid grid-cols-7 gap-1.5 sm:gap-3 h-full items-end"
                  >
                    @for (metric of dailyBreakdown(); track metric.date) {
                      <button
                        type="button"
                        data-testid="daily-metric-row"
                        (mouseenter)="hoveredDayDate.set(metric.date)"
                        (mouseleave)="hoveredDayDate.set(null)"
                        (focus)="hoveredDayDate.set(metric.date)"
                        (blur)="hoveredDayDate.set(null)"
                        [attr.aria-label]="
                          metric.day_label +
                          ' ' +
                          shortDate(metric.date) +
                          ': ' +
                          metric.minutes_studied +
                          ' phút học, ' +
                          metric.sessions_count +
                          ' phiên'
                        "
                        class="group flex h-full min-w-0 cursor-pointer items-end justify-center bg-transparent p-0 border-0 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)] rounded-t-md"
                      >
                        <div
                          class="relative w-full max-w-10 rounded-t-md transition-all duration-150"
                          [style.height.%]="barHeightPct(metric.minutes_studied)"
                          [style.min-height.px]="metric.minutes_studied > 0 ? 6 : 2"
                          [style.background-color]="barColor(metric)"
                        >
                          @if (metric.minutes_studied > 0 || metric.is_today) {
                            <span
                              class="absolute bottom-full left-1/2 mb-1.5 -translate-x-1/2 text-[11px] ff-tabular transition-colors"
                              [class.font-semibold]="metric.is_today || hoveredDayDate() === metric.date"
                              [style.color]="
                                metric.is_today || hoveredDayDate() === metric.date
                                  ? 'var(--primary)'
                                  : 'var(--on-surface-variant)'
                              "
                            >
                              {{ metric.minutes_studied }}p
                            </span>
                          }
                        </div>
                      </button>
                    }
                  </div>
                </div>

                <!-- Row 2: X-axis Day Labels -->
                <div
                  class="pl-10 pt-2.5 border-t border-[var(--outline-variant)] grid grid-cols-7 gap-1.5 sm:gap-3"
                >
                  @for (metric of dailyBreakdown(); track metric.date) {
                    <div class="flex flex-col items-center text-center leading-tight min-w-0">
                      <span
                        class="text-xs"
                        [class.font-semibold]="metric.is_today || hoveredDayDate() === metric.date"
                        [class.font-medium]="!metric.is_today && hoveredDayDate() !== metric.date"
                        [style.color]="
                          metric.is_today || hoveredDayDate() === metric.date
                            ? 'var(--primary)'
                            : 'var(--on-surface-variant)'
                        "
                      >
                        {{ metric.day_label }}
                      </span>
                      <span class="mt-0.5 text-[11px] ff-tabular text-[var(--on-surface-variant)]">
                        {{ shortDate(metric.date) }}
                      </span>
                    </div>
                  }
                </div>
              </div>
            }
          </div>

          <!-- 2. Post-Session Check-in Rhythm -->
          <div
            class="space-y-4 border-t border-[var(--outline-variant)] px-4 py-5 sm:px-5"
            aria-labelledby="checkin-summary-heading"
          >
            <div class="flex flex-wrap items-baseline justify-between gap-2">
              <div>
                <h2
                  id="checkin-summary-heading"
                  class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
                >
                  Cảm nhận sau buổi học
                </h2>
                <p class="mt-0.5 text-xs text-[var(--on-surface-variant)]">
                  Mức tập trung, độ khó và độ vừa vặn của quỹ thời gian trong tuần
                </p>
              </div>
              <span class="shrink-0 rounded-full bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium ff-tabular text-[var(--on-surface-variant)]">
                {{ checkinSummary().checkin_count }} phản hồi
              </span>
            </div>

            @if (checkinSummary().checkin_count === 0) {
              <p class="rounded-lg bg-[var(--surface-container-low)]/60 px-4 py-3 text-[13px] text-[var(--on-surface-variant)]">
                Chưa có phản hồi sau buổi học trong tuần đã chọn. Hoàn thành check-in cuối phiên để nhận phân tích nhịp học.
              </p>
            } @else {
              <!-- Stat Pills for Focus & Difficulty -->
              <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div class="flex items-center justify-between gap-3 rounded-lg border border-[var(--hairline)] bg-[var(--surface-container-low)]/60 px-3.5 py-2.5">
                  <span class="text-xs font-medium text-[var(--on-surface-variant)]">Mức tập trung TB</span>
                  <div class="flex items-baseline gap-1 ff-tabular">
                    <span
                      class="text-lg font-semibold text-[var(--on-surface)]"
                      data-testid="checkin-avg-focus"
                    >
                      {{ formatNullable(checkinSummary().avg_focus_level) }}
                    </span>
                    <span class="text-xs text-[var(--on-surface-variant)]">/ 5</span>
                  </div>
                </div>

                <div class="flex items-center justify-between gap-3 rounded-lg border border-[var(--hairline)] bg-[var(--surface-container-low)]/60 px-3.5 py-2.5">
                  <span class="text-xs font-medium text-[var(--on-surface-variant)]">Độ khó nhận thức</span>
                  <div class="flex items-baseline gap-1 ff-tabular">
                    <span
                      class="text-lg font-semibold text-[var(--on-surface)]"
                      data-testid="checkin-avg-difficulty"
                    >
                      {{ formatNullable(checkinSummary().avg_perceived_difficulty) }}
                    </span>
                    <span class="text-xs text-[var(--on-surface-variant)]">/ 5</span>
                  </div>
                </div>
              </div>

              <!-- Proportional Horizontal Breakdown Bar + Clean Pills -->
              <div class="space-y-3" data-testid="checkin-sufficiency-distribution">
                @if (totalSufficiencyResponses() > 0) {
                  <div
                    class="h-2 w-full flex overflow-hidden rounded-full bg-[var(--surface-container-high)]"
                    role="img"
                    [attr.aria-label]="sufficiencyAriaLabel()"
                  >
                    @for (seg of sufficiencySegments(); track seg.key) {
                      @if (seg.count > 0) {
                        <div
                          class="h-full transition-all duration-300"
                          [style.width.%]="seg.pct"
                          [style.background-color]="seg.colorVar"
                        ></div>
                      }
                    }
                  </div>
                }

                <div class="flex flex-wrap items-center gap-2 text-xs">
                  @for (seg of sufficiencySegments(); track seg.key) {
                    <span class="inline-flex items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-2.5 py-1">
                      <span
                        class="size-2 rounded-full shrink-0"
                        [style.background-color]="seg.colorVar"
                        aria-hidden="true"
                      ></span>
                      <span class="text-[var(--on-surface)]">{{ seg.label }}</span>
                      <span class="ff-tabular font-semibold text-[var(--on-surface)]">
                        {{ seg.pct }}%
                      </span>
                      <span class="ff-tabular text-[var(--on-surface-variant)]">
                        ({{ seg.count }})
                      </span>
                    </span>
                  }
                </div>
              </div>
            }
          </div>
        </section>

        <!-- RIGHT COLUMN (5/12): Evidence Timeline + Recent Schedule Changes -->
        <aside
          class="flex min-w-0 flex-col gap-5 lg:col-span-5 lg:gap-6"
          aria-label="Nhật ký phiên học và thay đổi lịch"
        >
          <!-- 1. Evidence Timeline -->
          <section
            class="overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
            aria-labelledby="evidence-timeline-heading"
          >
            <div
              class="flex items-center justify-between gap-2 border-b border-[var(--outline-variant)] px-4 py-4 sm:px-5"
            >
              <h2
                id="evidence-timeline-heading"
                class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
              >
                Dòng thời gian phiên học
              </h2>
              @if (evidenceTotal() > 0) {
                <span class="shrink-0 rounded-full bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium ff-tabular text-[var(--on-surface-variant)]">
                  {{ evidenceTotal() }} phiên
                </span>
              }
            </div>

            @if (evidenceError(); as err) {
              <div class="p-4">
                <ff-error-state
                  title="Không thể tải dòng thời gian"
                  [message]="err.message"
                  [code]="err.code"
                  [correlationId]="err.correlationId ?? null"
                  [compact]="true"
                  (retry)="retryEvidence.emit()"
                />
              </div>
            } @else if (evidenceLoading() && evidenceItems().length === 0) {
              <div class="divide-y divide-[var(--hairline-subtle)] animate-pulse">
                @for (item of [0, 1, 2]; track item) {
                  <div class="px-5 py-4 space-y-2.5">
                    <div class="flex justify-between">
                      <div class="h-4 w-40 rounded bg-[var(--surface-container-high)]"></div>
                      <div class="h-3.5 w-20 rounded bg-[var(--surface-container-high)]"></div>
                    </div>
                    <div class="h-10 w-full rounded bg-[var(--surface-container-low)]"></div>
                  </div>
                }
              </div>
            } @else if (evidenceItems().length === 0) {
              <div
                data-testid="evidence-timeline-empty"
                class="flex flex-col items-center justify-center px-5 py-8 text-center"
              >
                <div
                  class="grid size-10 place-items-center rounded-full bg-[var(--surface-container-low)] text-[var(--on-surface-variant)]"
                  aria-hidden="true"
                >
                  <lucide-icon name="clock" [size]="18" />
                </div>
                <p class="mt-3 text-sm font-medium text-[var(--on-surface)]">
                  Chưa có phiên học nào
                </p>
                <p class="mt-1 max-w-xs text-xs leading-relaxed text-[var(--on-surface-variant)]">
                  Mỗi phiên tập trung hoàn thành và ghi chú đúc kết sẽ được lưu tại đây.
                </p>
              </div>
            } @else {
              <ol
                class="divide-y divide-[var(--hairline-subtle)]"
                aria-label="Phiên học theo thứ tự mới nhất"
              >
                @for (session of visibleEvidenceItems(); track session.session_id) {
                  <li data-testid="evidence-session-item">
                    <details class="group">
                      <summary class="flex min-h-16 cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 transition-colors duration-150 hover:bg-[var(--surface-container-low)]/70 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[var(--primary)] sm:px-5 [&::-webkit-details-marker]:hidden">
                        <span class="min-w-0">
                          <span class="block truncate text-sm font-medium text-[var(--on-surface)] group-open:whitespace-normal group-open:break-words">
                            {{ primarySessionTitle(session) }}
                          </span>
                          <span class="mt-1 block text-xs ff-tabular text-[var(--on-surface-variant)]">
                            {{ session.actual_minutes }} phút · {{ formatDateTime(session.started_at) }}
                          </span>
                        </span>
                        <lucide-icon
                          name="chevron-down"
                          [size]="16"
                          class="shrink-0 text-[var(--on-surface-variant)] transition-transform duration-150 group-open:rotate-180"
                          aria-hidden="true"
                        />
                      </summary>
                      <div class="space-y-2.5 px-4 pb-4 pt-1 sm:px-5">
                        @if (secondarySessionSubtitle(session); as subtitle) {
                          <div class="break-words text-xs text-[var(--on-surface-variant)]">
                            {{ subtitle }}
                          </div>
                        }

                        @if (session.takeaway_content) {
                          <blockquote
                            class="border-l-2 border-[var(--primary)] bg-[var(--surface-container-low)]/50 rounded-r-md py-2 pl-3 pr-3 text-[13px] leading-relaxed break-words whitespace-pre-line text-[var(--on-surface)]"
                          >
                            “{{ session.takeaway_content }}”
                          </blockquote>
                        }

                        <div
                          class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs ff-tabular text-[var(--on-surface-variant)]"
                        >
                          <span class="rounded-full bg-[var(--surface-container-low)] px-2 py-0.5 font-medium text-[var(--on-surface)]">
                            {{ isMvsMode(session.session_mode) ? 'Phiên phục hồi' : 'Phiên chuẩn' }}
                          </span>
                          @if (hasNumber(session.takeaway_self_confidence)) {
                            <span>· Tự tin {{ session.takeaway_self_confidence }}/5</span>
                          }
                          @if (hasNumber(session.checkin_focus_level)) {
                            <span>· Tập trung {{ session.checkin_focus_level }}/5</span>
                          }
                          @if (session.checkin_time_sufficiency) {
                            <span>·</span>
                            <span [style.color]="sufficiencyMetaColor(session.checkin_time_sufficiency)">
                              {{ formatSufficiencyLabel(session.checkin_time_sufficiency) }}
                            </span>
                          }
                        </div>
                      </div>
                    </details>
                  </li>
                }
              </ol>

              @if (canShowMoreEvidence() || evidenceStart() > 0) {
                <div
                  class="flex flex-wrap items-center justify-between gap-x-3 border-t border-[var(--hairline-subtle)] px-4 py-2 sm:px-5"
                  role="group"
                  aria-label="Phân trang phiên học"
                >
                  <span class="text-xs ff-tabular text-[var(--on-surface-variant)]" aria-live="polite">
                    {{ evidenceStart() + 1 }}–{{ evidenceStart() + visibleEvidenceItems().length }} / {{ evidenceTotal() }}
                  </span>
                  <div class="flex flex-wrap items-center gap-1">
                    <button
                      type="button"
                      class="min-h-10 rounded-lg px-3 text-xs font-medium text-[var(--on-surface)] transition-colors hover:bg-[var(--surface-container-low)] disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-[var(--primary)] cursor-pointer disabled:cursor-not-allowed"
                      [disabled]="evidenceStart() === 0 || evidenceLoadingMore()"
                      (click)="evidencePage.set(currentEvidencePage() - 1)"
                    >
                      Trước
                    </button>
                    <button
                      type="button"
                      class="inline-flex min-h-10 items-center gap-2 rounded-lg px-3 text-xs font-medium text-[var(--on-surface)] transition-colors hover:bg-[var(--surface-container-low)] disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-[var(--primary)] cursor-pointer disabled:cursor-not-allowed"
                      data-testid="evidence-load-more-btn"
                      [disabled]="!canShowMoreEvidence() || evidenceLoadingMore()"
                      (click)="onShowMoreEvidence()"
                    >
                      @if (evidenceLoadingMore()) {
                        <lucide-icon name="refresh-cw" [size]="14" class="motion-safe:animate-spin" aria-hidden="true" />
                        <span>Đang tải</span>
                      } @else {
                        <span>Tiếp theo</span>
                      }
                    </button>
                  </div>
                </div>
              }
            }
          </section>

          <!-- 2. Recent Schedule Changes -->
          <section
            class="overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
            aria-labelledby="schedule-changes-heading"
          >
            <div class="flex items-center justify-between gap-2 border-b border-[var(--outline-variant)] px-4 py-4 sm:px-5">
              <h2
                id="schedule-changes-heading"
                class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
              >
                Thay đổi lịch gần đây
              </h2>
              <span class="shrink-0 rounded-full bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium ff-tabular text-[var(--on-surface-variant)]">
                {{ scheduleChanges().length }} sự kiện
              </span>
            </div>

            @if (scheduleChangesError(); as err) {
              <div class="p-4">
                <ff-error-state
                  title="Không thể tải lịch sử điều chỉnh lịch"
                  [message]="err.message"
                  [code]="err.code"
                  [correlationId]="err.correlationId ?? null"
                  [compact]="true"
                  (retry)="retryScheduleChanges.emit()"
                />
              </div>
            } @else if (scheduleChangesLoading() && scheduleChanges().length === 0) {
              <div class="px-5 py-4 space-y-3 animate-pulse">
                @for (item of [0, 1, 2]; track item) {
                  <div class="flex justify-between gap-3">
                    <div class="h-3.5 w-44 rounded bg-[var(--surface-container-high)]"></div>
                    <div class="h-3.5 w-20 rounded bg-[var(--surface-container-low)]"></div>
                  </div>
                }
              </div>
            } @else if (scheduleChanges().length === 0) {
              <div class="px-5 py-7 text-center">
                <p class="text-sm font-medium text-[var(--on-surface)]">Chưa có thay đổi lịch</p>
                <p class="mt-1 text-xs text-[var(--on-surface-variant)]">
                  Các lần tối ưu, dời lịch hoặc tạm dừng lộ trình sẽ hiển thị tại đây.
                </p>
              </div>
            } @else {
              <ul
                class="divide-y divide-[var(--hairline-subtle)]"
                aria-label="5 lần điều chỉnh lịch gần nhất"
              >
                @for (change of scheduleChanges(); track change.id) {
                  <li
                    class="flex items-start justify-between gap-3 px-4 py-3 text-xs sm:px-5"
                    data-testid="schedule-change-item"
                  >
                    <div class="min-w-0 space-y-1">
                      <p class="truncate font-medium text-[var(--on-surface)]">
                        {{
                          change.reason ||
                            formatTriggerLabel(change.trigger_type, change.action_type)
                        }}
                      </p>
                      <span class="inline-flex rounded-full bg-[var(--surface-container-low)] px-2 py-0.5 text-[11px] text-[var(--on-surface-variant)]">
                        {{ formatTriggerLabel(change.trigger_type, change.action_type) }}
                      </span>
                    </div>
                    <span class="shrink-0 pt-0.5 text-[11px] ff-tabular text-[var(--on-surface-variant)]">
                      {{ shortDateTime(change.created_at) }}
                    </span>
                  </li>
                }
              </ul>
            }
          </section>
        </aside>
      </div>
    </div>
  `,
})
export class AnalyticsOverviewTabComponent {
  readonly weekly = input<AnalyticsWeeklyResponse | null>(null);
  readonly dailyBreakdown = input<AnalyticsDailyMetricResponse[]>([]);
  readonly weeklyLoading = input<boolean>(false);
  readonly weeklyError = input<AnalyticsApiError | null>(null);

  readonly latestWeeklyReview = input<WeeklyReviewResponseDTO | null>(null);
  readonly latestMonthlyReview = input<WeeklyReviewResponseDTO | null>(null);
  readonly weeklyReviewsLoading = input<boolean>(false);
  readonly monthlyReviewsLoading = input<boolean>(false);
  readonly roadmaps = input<RoadmapResponse[]>([]);

  readonly evidenceItems = input<EvidenceSessionItemResponse[]>([]);
  readonly evidenceRoadmapId = input<string | null>(null);
  readonly evidenceTotal = input<number>(0);
  readonly evidenceLoading = input<boolean>(false);
  readonly evidenceLoadingMore = input<boolean>(false);
  readonly evidenceError = input<AnalyticsApiError | null>(null);

  readonly scheduleChanges = input<ScheduleChangeLogItemResponse[]>([]);
  readonly scheduleChangesLoading = input<boolean>(false);
  readonly scheduleChangesError = input<AnalyticsApiError | null>(null);

  readonly retryWeekly = output<void>();
  readonly loadMoreEvidence = output<void>();
  readonly retryEvidence = output<void>();
  readonly retryScheduleChanges = output<void>();
  readonly openWeeklyTab = output<void>();
  readonly openMonthlyTab = output<void>();

  protected readonly formatDateRange = formatDateRange;
  protected readonly formatMonthLabel = formatMonthLabel;

  protected readonly hoveredDayDate = signal<string | null>(null);
  protected readonly skeletonBars = [42, 70, 35, 88, 60, 50, 28];
  protected readonly evidencePageSize = 4;
  protected readonly evidencePage = linkedSignal({
    source: this.evidenceRoadmapId,
    computation: () => 0,
  });

  protected readonly activeDayMetric = computed<AnalyticsDailyMetricResponse | null>(() => {
    const hovered = this.hoveredDayDate();
    if (!hovered) return null;
    return this.dailyBreakdown().find((d) => d.date === hovered) ?? null;
  });

  protected readonly currentEvidencePage = computed(() =>
    Math.min(
      this.evidencePage(),
      Math.floor(Math.max(0, this.evidenceItems().length - 1) / this.evidencePageSize)
    )
  );
  protected readonly evidenceStart = computed(() => this.currentEvidencePage() * this.evidencePageSize);

  protected readonly visibleEvidenceItems = computed<EvidenceSessionItemResponse[]>(() =>
    this.evidenceItems().slice(this.evidenceStart(), this.evidenceStart() + this.evidencePageSize)
  );

  protected readonly hasAnyStudiedMinutes = computed(() =>
    this.dailyBreakdown().some((m) => m.minutes_studied > 0 || m.sessions_count > 0)
  );

  protected readonly maxDailyMinutes = computed(() => {
    const rawMax = Math.max(60, ...this.dailyBreakdown().map((m) => m.minutes_studied));
    return Math.ceil(rawMax / 30) * 30;
  });

  protected readonly halfDailyMinutes = computed(() => Math.round(this.maxDailyMinutes() / 2));

  protected readonly totalWeekMinutes = computed(() =>
    this.dailyBreakdown().reduce((sum, item) => sum + item.minutes_studied, 0)
  );

  protected readonly totalWeekHoursText = computed(() =>
    formatMinutesAsHours(this.totalWeekMinutes())
  );

  protected readonly weeklySnapshotHours = computed<string | null>(() => {
    const mins = readSummaryNumber(this.latestWeeklyReview()?.quantitative_summary, 'completed_minutes');
    return mins !== null ? formatMinutesAsHours(mins) : null;
  });

  protected readonly weeklySnapshotAdherence = computed<string | null>(() => {
    const adh = readSummaryNumber(this.latestWeeklyReview()?.quantitative_summary, 'adherence_rate_pct');
    return adh !== null ? formatCompactNumber(adh) : null;
  });

  protected readonly monthlySnapshotHours = computed<string | null>(() => {
    const mins = readSummaryNumber(this.latestMonthlyReview()?.quantitative_summary, 'completed_minutes');
    return mins !== null ? formatMinutesAsHours(mins) : null;
  });

  protected readonly monthlySnapshotAdherence = computed<string | null>(() => {
    const adh = readSummaryNumber(this.latestMonthlyReview()?.quantitative_summary, 'adherence_rate_pct');
    return adh !== null ? formatCompactNumber(adh) : null;
  });

  protected readonly monthlySnapshotFollowup = computed<string | null>(() => {
    const rate = readSummaryNumber(
      this.latestMonthlyReview()?.quantitative_summary,
      'weekly_followup_rate_pct'
    );
    return rate !== null ? formatCompactNumber(rate) : null;
  });

  protected readonly chartAriaLabel = computed(() => {
    const parts = this.dailyBreakdown().map((d) => `${d.day_label}: ${d.minutes_studied} phút học`);
    return `Biểu đồ phân bổ giờ học 7 ngày, tổng ${this.totalWeekMinutes()} phút. ${parts.join(', ')}`;
  });

  protected readonly canShowMoreEvidence = computed(
    () => this.evidenceStart() + this.visibleEvidenceItems().length < this.evidenceTotal()
  );

  protected readonly checkinSummary = computed(
    () =>
      this.weekly()?.checkin_summary ?? {
        checkin_count: 0,
        avg_focus_level: null,
        avg_perceived_difficulty: null,
        time_sufficiency_counts: {},
      }
  );

  protected readonly totalSufficiencyResponses = computed(() => {
    const counts = this.checkinSummary().time_sufficiency_counts ?? {};
    return (counts['JUST_RIGHT'] ?? 0) + (counts['TOO_SHORT'] ?? 0) + (counts['TOO_LONG'] ?? 0);
  });

  protected readonly sufficiencySegments = computed<TimeSufficiencySegment[]>(() => {
    const counts = this.checkinSummary().time_sufficiency_counts ?? {};
    const total = this.totalSufficiencyResponses();
    const toPct = (val: number) => (total > 0 ? Math.round((val / total) * 100) : 0);

    const justRight = counts['JUST_RIGHT'] ?? 0;
    const tooShort = counts['TOO_SHORT'] ?? 0;
    const tooLong = counts['TOO_LONG'] ?? 0;

    return [
      {
        key: 'JUST_RIGHT',
        label: 'Đủ thời gian',
        count: justRight,
        pct: toPct(justRight),
        colorVar: 'var(--primary)',
      },
      {
        key: 'TOO_SHORT',
        label: 'Thiếu thời gian',
        count: tooShort,
        pct: toPct(tooShort),
        colorVar: 'var(--warning)',
      },
      {
        key: 'TOO_LONG',
        label: 'Dư thời gian',
        count: tooLong,
        pct: toPct(tooLong),
        colorVar: 'var(--outline)',
      },
    ];
  });

  protected readonly sufficiencyAriaLabel = computed(() => {
    const parts = this.sufficiencySegments().map((s) => `${s.label}: ${s.count} (${s.pct}%)`);
    return `Phân bố cảm nhận quỹ thời gian: ${parts.join(', ')}`;
  });

  protected barColor(metric: AnalyticsDailyMetricResponse): string {
    if (this.hoveredDayDate() === metric.date) {
      return 'var(--primary-container)';
    }
    if (metric.is_today) {
      return 'var(--primary)';
    }
    return metric.minutes_studied > 0
      ? 'color-mix(in srgb, var(--primary) 26%, var(--surface-container-high))'
      : 'var(--surface-container-high)';
  }

  protected formatBarHours(minutes: number): string {
    if (minutes < 60) return `${minutes} phút`;
    return `${formatMinutesAsHours(minutes)} (${minutes} phút)`;
  }

  protected roadmapTitleById(roadmapId: string): string | null {
    return this.roadmaps().find((r) => r.id === roadmapId)?.title ?? null;
  }

  protected onShowMoreEvidence(): void {
    const nextPage = this.currentEvidencePage() + 1;
    this.evidencePage.set(nextPage);
    if (nextPage * this.evidencePageSize >= this.evidenceItems().length) {
      this.loadMoreEvidence.emit();
    }
  }

  protected primarySessionTitle(session: EvidenceSessionItemResponse): string {
    if (session.task_titles && session.task_titles.length > 0) {
      return session.task_titles[0];
    }
    return session.roadmap_title || 'Phiên học tập trung';
  }

  protected secondarySessionSubtitle(session: EvidenceSessionItemResponse): string | null {
    const extras: string[] = [];
    if (session.task_titles && session.task_titles.length > 1) {
      extras.push(session.task_titles.slice(1).join(' · '));
    }
    if (session.roadmap_title && session.task_titles && session.task_titles.length > 0) {
      extras.push(session.roadmap_title);
    }
    return extras.length > 0 ? extras.join(' · ') : null;
  }

  protected hasNumber(val: number | null | undefined): val is number {
    return typeof val === 'number' && !Number.isNaN(val);
  }

  protected barHeightPct(minutes: number): number {
    if (minutes <= 0) return 0;
    return Math.min(100, Math.max(5, Math.round((minutes / this.maxDailyMinutes()) * 100)));
  }

  protected shortDate(isoDate: string): string {
    const parts = isoDate.split('-');
    if (parts.length === 3) {
      return `${parts[2]}/${parts[1]}`;
    }
    return isoDate;
  }

  protected shortDateTime(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleDateString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
    });
  }

  protected isMvsMode(mode: string): boolean {
    return mode.toUpperCase() === 'MVS';
  }

  protected formatNullable(val: number | null | undefined): string {
    if (val == null || Number.isNaN(val)) return '—';
    return Number.isInteger(val) ? String(val) : val.toFixed(1);
  }

  protected formatSufficiencyLabel(value: string): string {
    switch (value.toUpperCase()) {
      case 'JUST_RIGHT':
        return 'Đủ thời gian';
      case 'TOO_SHORT':
        return 'Thiếu thời gian';
      case 'TOO_LONG':
        return 'Dư thời gian';
      default:
        return value;
    }
  }

  protected sufficiencyMetaColor(value: string): string {
    switch (value.toUpperCase()) {
      case 'JUST_RIGHT':
        return 'var(--primary)';
      case 'TOO_SHORT':
        return 'var(--warning)';
      default:
        return 'var(--on-surface-variant)';
    }
  }

  protected formatTriggerLabel(triggerType: string, actionType: string): string {
    const code = (triggerType || actionType || '').toUpperCase();
    switch (code) {
      case 'INITIAL_APPLY':
        return 'Áp dụng lịch';
      case 'REPLAN_MERGE':
        return 'AI Reschedule';
      case 'DOMINO_SHIFT':
        return 'Điều chỉnh lịch tự động';
      case 'ROADMAP_PAUSED':
        return 'Tạm dừng lộ trình';
      case 'MANUAL_RESCHEDULE':
        return 'Dời lịch thủ công';
      case 'MANUAL_EDIT':
        return 'Chỉnh sửa thủ công';
      case 'MILESTONE_BREAKDOWN':
        return 'Phân rã cột mốc';
      case 'OVERDUE_REVISE':
        return 'Xử lý quá hạn';
      case 'REOPTIMIZE_SCHEDULE':
        return 'Tối ưu lịch';
      default:
        return triggerType || actionType || 'Điều chỉnh lịch';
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
    });
  }
}

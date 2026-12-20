import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  linkedSignal,
  output,
} from '@angular/core';
import {
  ChevronDown,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
} from 'lucide-angular';
import { EmptyStateComponent } from '../../../shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import {
  AnalyticsApiError,
  AnalyticsDailyMetricResponse,
  AnalyticsWeeklyResponse,
  EvidenceSessionItemResponse,
  ScheduleChangeLogItemResponse,
} from '../models/analytics.model';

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
  imports: [LucideAngularModule, ErrorStateComponent, EmptyStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ChevronDown,
        RefreshCw,
      }),
    },
  ],
  template: `
    <div class="grid grid-cols-1 items-start gap-5 lg:grid-cols-12 lg:gap-6">
      <!-- LEFT COLUMN (7/12): Tufte Bar Chart + Daily Check-in Rhythm -->
      <section
        class="lg:col-span-7 min-w-0 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden"
        aria-labelledby="weekly-chart-heading"
      >
        <!-- 1. Tufte 7-Day Study Bar Chart -->
        <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 pt-4 pb-3 sm:px-5 sm:pt-5">
          <div>
            <h2
              id="weekly-chart-heading"
              class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
            >
              Thời gian học mỗi ngày
            </h2>
            @if (hasAnyStudiedMinutes()) {
              <p class="mt-1 text-xs tabular-nums text-[var(--on-surface-variant)]">
                {{ totalWeekMinutes() }} phút trong tuần đã chọn
              </p>
            }
          </div>
          <ng-content select="[analytics-week-controls]" />
        </div>

        <div class="px-4 pb-4 sm:px-5 sm:pb-5">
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
                    class="w-full max-w-[34px] rounded-t-[2px] bg-[var(--surface-container-high)]"
                    [style.height.%]="bar"
                  ></div>
                  <div class="h-3 w-7 rounded bg-[var(--surface-container-high)]"></div>
                </div>
              }
            </div>
          } @else if (dailyBreakdown().length === 0 || !hasAnyStudiedMinutes()) {
            <ff-empty-state
              data-testid="weekly-chart-empty"
              icon="bar-chart-3"
              surface="plain"
              [title]="weekly()?.completed_sessions_count ? 'Chưa có phân bổ thời gian theo ngày' : 'Tuần đã chọn chưa có phiên học'"
              [description]="weekly()?.completed_sessions_count ? '' : 'Thời gian học sẽ hiển thị sau phiên học đầu tiên.'"
              [actionLabel]="weekly()?.completed_sessions_count ? '' : 'Vào học'"
              actionRouterLink="/workspace"
              [compact]="true"
            />
          } @else {
            <!-- Clean 2-Row Tufte Chart (Row 1: gridlines + bars, Row 2: X-axis day labels) -->
            <div role="img" [attr.aria-label]="chartAriaLabel()" data-testid="weekly-bar-chart">
              <!-- Row 1: Plot Area -->
              <div class="relative h-[196px] pt-5 flex items-stretch">
                <!-- Subtle horizontal gridlines + Y-axis labels -->
                <div
                  class="absolute inset-x-0 top-5 bottom-0 flex flex-col justify-between pointer-events-none"
                  aria-hidden="true"
                >
                  <div class="relative border-t border-[var(--hairline-subtle)]">
                    <span
                      class="absolute -top-2 left-0 text-[10px] tabular-nums text-[var(--on-surface-variant)]"
                    >
                      {{ maxDailyMinutes() }}p
                    </span>
                  </div>
                  <div class="relative border-t border-[var(--hairline-subtle)]">
                    <span
                      class="absolute -top-2 left-0 text-[10px] tabular-nums text-[var(--on-surface-variant)]"
                    >
                      {{ halfDailyMinutes() }}p
                    </span>
                  </div>
                  <div class="relative">
                    <span
                      class="absolute -top-2 left-0 text-[10px] tabular-nums text-[var(--on-surface-variant)]"
                    >
                      0p
                    </span>
                  </div>
                </div>

                <!-- Vertical Bars -->
                <div
                  class="relative z-10 flex-1 pl-9 grid grid-cols-7 gap-1.5 sm:gap-3 h-full items-end"
                >
                  @for (metric of dailyBreakdown(); track metric.date) {
                    <div
                      data-testid="daily-metric-row"
                      class="flex h-full min-w-0 items-end justify-center"
                    >
                        <div
                          class="relative w-full max-w-9 rounded-t-sm"
                          [style.height.%]="barHeightPct(metric.minutes_studied)"
                          [style.min-height.px]="metric.minutes_studied > 0 ? 4 : 0"
                          [style.background-color]="
                            metric.is_today
                              ? 'var(--primary)'
                              : 'color-mix(in srgb, var(--primary) 15%, var(--surface-container-high))'
                          "
                          [attr.title]="
                            metric.day_label +
                            ' (' +
                            metric.date +
                            '): ' +
                            metric.minutes_studied +
                            ' phút học, ' +
                            metric.pomodoros_completed +
                            ' Pomodoro, ' +
                            metric.sessions_count +
                            ' phiên'
                          "
                        >
                          @if (metric.minutes_studied > 0 || metric.is_today) {
                            <span class="absolute bottom-full left-1/2 mb-1 -translate-x-1/2 text-xs tabular-nums text-[var(--on-surface-variant)]" [class.font-semibold]="metric.is_today">
                              {{ metric.minutes_studied }}p
                            </span>
                          }
                        </div>
                    </div>
                  }
                </div>
              </div>

              <!-- Row 2: X-axis Day Labels -->
              <div
                class="pl-9 pt-2.5 border-t border-[var(--outline-variant)] grid grid-cols-7 gap-1.5 sm:gap-3"
              >
                @for (metric of dailyBreakdown(); track metric.date) {
                  <div class="flex flex-col items-center text-center leading-tight min-w-0">
                    <span
                      class="text-[11.5px]"
                      [class.font-semibold]="metric.is_today"
                      [class.font-medium]="!metric.is_today"
                      [style.color]="
                        metric.is_today ? 'var(--primary)' : 'var(--on-surface-variant)'
                      "
                    >
                      {{ metric.day_label }}
                    </span>
                    <span class="text-[10px] tabular-nums text-[var(--on-surface-variant)] mt-0.5">
                      {{ shortDate(metric.date) }}
                    </span>
                    <span class="sr-only">
                      {{ metric.minutes_studied }} phút học, {{ metric.pomodoros_completed }}
                      Pomodoro
                    </span>
                  </div>
                }
              </div>
            </div>
          }
        </div>

        <!-- 2. Daily Check-in Rhythm (separated by 1px top hairline) -->
        <div
          class="space-y-4 border-t border-[var(--outline-variant)] px-4 py-4 sm:px-5"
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
              <p class="text-[12px] text-[var(--on-surface-variant)] mt-0.5">
                Mức tập trung và cảm nhận thời lượng sau mỗi buổi học
              </p>
            </div>
            <span class="text-[12px] tabular-nums text-[var(--on-surface-variant)] shrink-0">
              {{ checkinSummary().checkin_count }} phản hồi
            </span>
          </div>

          @if (checkinSummary().checkin_count === 0) {
            <p class="text-[12.5px] text-[var(--on-surface-variant)] leading-relaxed">
              Chưa có phản hồi trong tuần đã chọn
            </p>
          } @else {
            <!-- Inline Avg Focus & Perceived Difficulty -->
            <div class="flex flex-wrap items-baseline gap-x-6 gap-y-2">
              <div class="flex items-baseline gap-1.5">
                <span
                  class="text-[20px] font-semibold tabular-nums text-[var(--on-surface)]"
                  data-testid="checkin-avg-focus"
                >
                  {{ formatNullable(checkinSummary().avg_focus_level) }}
                </span>
                <span class="text-[12.5px] text-[var(--on-surface-variant)]">/ 5 Tập trung</span>
              </div>

              <div class="flex items-baseline gap-1.5">
                <span
                  class="text-[20px] font-semibold tabular-nums text-[var(--on-surface)]"
                  data-testid="checkin-avg-difficulty"
                >
                  {{ formatNullable(checkinSummary().avg_perceived_difficulty) }}
                </span>
                <span class="text-[12.5px] text-[var(--on-surface-variant)]">
                  / 5 Độ khó nhận thức
                </span>
              </div>
            </div>

            <!-- Sleek 6px Proportional Track + Clean 1-Line Dot Legend -->
            <div class="space-y-2.5" data-testid="checkin-sufficiency-distribution">
              @if (totalSufficiencyResponses() > 0) {
                <div
                  class="h-1.5 w-full flex overflow-hidden rounded-full bg-[var(--surface-container-high)]"
                  role="img"
                  [attr.aria-label]="sufficiencyAriaLabel()"
                >
                  @for (seg of sufficiencySegments(); track seg.key) {
                    @if (seg.count > 0) {
                      <div
                        class="h-full transition-all duration-300"
                        [style.width.%]="seg.pct"
                        [style.background-color]="seg.colorVar"
                        [attr.title]="seg.label + ': ' + seg.count + ' (' + seg.pct + '%)'"
                      ></div>
                    }
                  }
                </div>
              }

              <div class="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[12px]">
                @for (seg of sufficiencySegments(); track seg.key) {
                  <span class="inline-flex items-center gap-1.5">
                    <span
                      class="w-1.5 h-1.5 rounded-full shrink-0"
                      [style.background-color]="seg.colorVar"
                      aria-hidden="true"
                    ></span>
                    <span class="text-[var(--on-surface)]">{{ seg.label }}</span>
                    <span class="tabular-nums font-medium text-[var(--on-surface)]">
                      {{ seg.pct }}%
                    </span>
                    <span class="tabular-nums text-[var(--on-surface-variant)]">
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
            class="flex items-baseline justify-between gap-2 border-b border-[var(--outline-variant)] px-4 py-4 sm:px-5"
          >
            <div>
              <h2
                id="evidence-timeline-heading"
                class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
              >
                Dòng thời gian phiên học
              </h2>
            </div>
            @if (evidenceTotal() > 0) {
              <span class="shrink-0 text-xs tabular-nums text-[var(--on-surface-variant)]">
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
            <p data-testid="evidence-timeline-empty" class="m-0 px-5 pb-4 text-sm text-[var(--on-surface-variant)]">
              Chưa có phiên học nào
            </p>
          } @else {
            <ol
              class="divide-y divide-[var(--hairline-subtle)]"
              aria-label="Phiên học theo thứ tự mới nhất"
            >
              @for (session of visibleEvidenceItems(); track session.session_id) {
                <li data-testid="evidence-session-item">
                  <details class="group">
                    <summary class="flex min-h-16 cursor-pointer list-none items-center justify-between gap-3 px-4 py-3 hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[var(--primary)] sm:px-5 [&::-webkit-details-marker]:hidden">
                      <span class="min-w-0">
                        <span class="block truncate text-sm font-medium text-[var(--on-surface)] group-open:whitespace-normal group-open:break-words">
                          {{ primarySessionTitle(session) }}
                        </span>
                        <span class="mt-1 block text-xs tabular-nums text-[var(--on-surface-variant)]">
                          {{ session.actual_minutes }} phút · {{ formatDateTime(session.started_at) }}
                        </span>
                      </span>
                      <lucide-icon name="chevron-down" [size]="16" class="shrink-0 text-[var(--on-surface-variant)] group-open:rotate-180" aria-hidden="true" />
                    </summary>
                    <div class="space-y-2 px-4 pb-3 sm:px-5">

                      <!-- Secondary task/roadmap subtitle if distinct -->
                      @if (secondarySessionSubtitle(session); as subtitle) {
                        <div class="break-words text-xs text-[var(--on-surface-variant)]">
                          {{ subtitle }}
                        </div>
                      }

                      <!-- Quoted Key Takeaway with 2px left moss border -->
                      @if (session.takeaway_content) {
                        <blockquote
                          class="border-l-2 border-[var(--primary)] pl-3 text-sm leading-relaxed break-words whitespace-pre-line text-[var(--on-surface)]"
                        >
                          “{{ session.takeaway_content }}”
                        </blockquote>
                      }

                      <!-- Quiet inline metadata -->
                      <div
                        class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs tabular-nums text-[var(--on-surface-variant)]"
                      >
                        <span>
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
                          <span
                            [style.color]="sufficiencyMetaColor(session.checkin_time_sufficiency)"
                          >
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
              <div class="flex flex-wrap items-center justify-between gap-x-3 border-t border-[var(--hairline-subtle)] px-4 py-2 sm:px-5" role="group" aria-label="Phân trang phiên học">
                <span class="text-xs tabular-nums text-[var(--on-surface-variant)]" aria-live="polite">
                  {{ evidenceStart() + 1 }}–{{ evidenceStart() + visibleEvidenceItems().length }} / {{ evidenceTotal() }}
                </span>
                <div class="flex flex-wrap items-center gap-1">
                  <button type="button" class="min-h-8 rounded-md px-2 text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-[var(--primary)]" [disabled]="evidenceStart() === 0 || evidenceLoadingMore()" (click)="evidencePage.set(currentEvidencePage() - 1)">
                    Trước
                  </button>
                  <button
                    type="button"
                    class="inline-flex min-h-8 items-center gap-2 rounded-md px-2 text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
                    data-testid="evidence-load-more-btn"
                    [disabled]="!canShowMoreEvidence() || evidenceLoadingMore()"
                    (click)="onShowMoreEvidence()"
                  >
                    @if (evidenceLoadingMore()) {
                      <lucide-icon name="refresh-cw" [size]="16" class="motion-safe:animate-spin" aria-hidden="true" />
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
          <div class="flex items-baseline justify-between gap-2 px-4 py-4 sm:px-5">
            <div>
              <h2
                id="schedule-changes-heading"
                class="font-sans text-[14px] font-semibold text-[var(--on-surface)]"
              >
                Thay đổi lịch gần đây
              </h2>
            </div>
            <span class="text-[12px] tabular-nums text-[var(--on-surface-variant)] shrink-0">
              {{ scheduleChanges().length }} sự kiện
            </span>
          </div>

          @if (scheduleChangesError(); as err) {
            <div class="px-5 pb-4">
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
            <div class="px-5 pb-4 space-y-2.5 animate-pulse">
              @for (item of [0, 1, 2]; track item) {
                <div class="flex justify-between gap-3">
                  <div class="h-3.5 w-44 rounded bg-[var(--surface-container-high)]"></div>
                  <div class="h-3.5 w-24 rounded bg-[var(--surface-container-low)]"></div>
                </div>
              }
            </div>
          } @else if (scheduleChanges().length === 0) {
            <p class="m-0 px-5 pb-4 text-sm text-[var(--on-surface-variant)]">
              Chưa có thay đổi lịch
            </p>
          } @else {
            <ul
              class="divide-y divide-[var(--hairline-subtle)] px-5 pb-3"
              aria-label="5 lần điều chỉnh lịch gần nhất"
            >
              @for (change of scheduleChanges(); track change.id) {
                <li
                  class="py-2.5 flex items-baseline justify-between gap-3 text-[12px]"
                  data-testid="schedule-change-item"
                >
                  <span class="text-[var(--on-surface)] truncate min-w-0">
                    {{
                      change.reason ||
                        formatTriggerLabel(change.trigger_type, change.action_type)
                    }}
                  </span>
                  <span class="text-[11px] tabular-nums text-[var(--on-surface-variant)] shrink-0">
                    {{ shortDateTime(change.created_at) }} ·
                    {{ formatTriggerLabel(change.trigger_type, change.action_type) }}
                  </span>
                </li>
              }
            </ul>
          }
        </section>
      </aside>
    </div>
  `,
})
export class AnalyticsOverviewTabComponent {
  readonly weekly = input<AnalyticsWeeklyResponse | null>(null);
  readonly dailyBreakdown = input<AnalyticsDailyMetricResponse[]>([]);
  readonly weeklyLoading = input<boolean>(false);
  readonly weeklyError = input<AnalyticsApiError | null>(null);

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

  protected readonly skeletonBars = [42, 70, 35, 88, 60, 50, 28];
  protected readonly evidencePageSize = 4;
  protected readonly evidencePage = linkedSignal({
    source: this.evidenceRoadmapId,
    computation: () => 0,
  });
  protected readonly currentEvidencePage = computed(() =>
    Math.min(this.evidencePage(), Math.floor(Math.max(0, this.evidenceItems().length - 1) / this.evidencePageSize)),
  );
  protected readonly evidenceStart = computed(() => this.currentEvidencePage() * this.evidencePageSize);

  protected readonly visibleEvidenceItems = computed<EvidenceSessionItemResponse[]>(() =>
    this.evidenceItems().slice(this.evidenceStart(), this.evidenceStart() + this.evidencePageSize),
  );

  protected readonly hasAnyStudiedMinutes = computed(() =>
    this.dailyBreakdown().some((m) => m.minutes_studied > 0 || m.sessions_count > 0),
  );

  protected readonly maxDailyMinutes = computed(() => {
    const rawMax = Math.max(60, ...this.dailyBreakdown().map((m) => m.minutes_studied));
    return Math.ceil(rawMax / 30) * 30;
  });

  protected readonly halfDailyMinutes = computed(() => Math.round(this.maxDailyMinutes() / 2));

  protected readonly totalWeekMinutes = computed(() =>
    this.dailyBreakdown().reduce((sum, item) => sum + item.minutes_studied, 0),
  );

  protected readonly chartAriaLabel = computed(() => {
    const parts = this.dailyBreakdown().map((d) => `${d.day_label}: ${d.minutes_studied} phút học`);
    return `Biểu đồ phân bổ giờ học 7 ngày, tổng ${this.totalWeekMinutes()} phút. ${parts.join(', ')}`;
  });

  protected readonly canShowMoreEvidence = computed(
    () => this.evidenceStart() + this.visibleEvidenceItems().length < this.evidenceTotal(),
  );

  protected readonly checkinSummary = computed(
    () =>
      this.weekly()?.checkin_summary ?? {
        checkin_count: 0,
        avg_focus_level: null,
        avg_perceived_difficulty: null,
        time_sufficiency_counts: {},
      },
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
        colorVar: 'var(--surface-container-highest)',
      },
    ];
  });

  protected readonly sufficiencyAriaLabel = computed(() => {
    const parts = this.sufficiencySegments().map((s) => `${s.label}: ${s.count} (${s.pct}%)`);
    return `Phân bố cảm nhận quỹ thời gian: ${parts.join(', ')}`;
  });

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
    return Math.min(100, Math.max(4, Math.round((minutes / this.maxDailyMinutes()) * 100)));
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

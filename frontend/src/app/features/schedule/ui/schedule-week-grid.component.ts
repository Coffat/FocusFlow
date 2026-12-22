import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterRenderEffect,
  computed,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import {
  AlertCircle,
  CalendarOff,
  Check,
  Lock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  ShieldCheck,
  Zap,
} from 'lucide-angular';
import {
  AvailabilityWindowResponse,
  ExternalBusyBlockResponse,
  ScheduleDayColumn,
  WeeklyScheduleItemResponse,
  extractLocalDateFromIso,
  extractLocalDateFromItem,
  formatEnergyShortVi,
  formatLocalTime,
  formatLocalTimeRange,
} from '../models/schedule.model';

type BlockTone = 'planned' | 'completed' | 'overdue' | 'mvs' | 'blocked' | 'stalled';

type LegendKey =
  | 'planned'
  | 'completed'
  | 'overdue'
  | 'mvs'
  | 'blocked'
  | 'stalled'
  | 'protected'
  | 'availability'
  | 'busy';

interface LegendEntry {
  key: LegendKey;
  label: string;
  icon?: string;
}

interface PositionedStudyBlock {
  item: WeeklyScheduleItemResponse;
  topPx: number;
  heightPx: number;
  leftPct: number;
  widthPct: number;
  tone: BlockTone;
  startTimeLabel: string;
  timeRange: string;
  isCompleted: boolean;
  isOverdue: boolean;
  isBlocked: boolean;
  isStalled: boolean;
  isMvs: boolean;
  statusIcon: string | null;
}

interface PositionedAvailabilityWindow {
  key: string;
  topPx: number;
  heightPx: number;
  energyLabel: string;
  timeLabel: string;
}

interface PositionedBusyBlock {
  key: string;
  topPx: number;
  heightPx: number;
  summary: string;
  sourceLabel: string;
  timeRange: string;
}

interface VisibleRange {
  startHour: number;
  endHour: number;
}

const DEFAULT_START_HOUR = 7;
const DEFAULT_END_HOUR = 22;
const HOUR_HEIGHT = 44; // px per hour — fits 08:00-20:00 cleanly in viewport
const PX_PER_MIN = HOUR_HEIGHT / 60;
const TOP_OFFSET = 14;
const BOTTOM_OFFSET = 16;
const MIN_BLOCK_HEIGHT = 28;
const COMPACT_BLOCK_HEIGHT = 36;
const GUTTER_WIDTH = 52;

function parseTimeStringToMinutes(timeStr: string): number {
  const parts = timeStr.split(':').map(Number);
  const h = Number.isFinite(parts[0]) ? parts[0] : 0;
  const m = Number.isFinite(parts[1]) ? parts[1] : 0;
  return h * 60 + m;
}

function parseIsoToLocalMinutes(iso: string, fallbackMinutes = DEFAULT_START_HOUR * 60): number {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return fallbackMinutes;
  return dt.getHours() * 60 + dt.getMinutes();
}

function clampMinutes(mins: number, minMins: number, maxMins: number): number {
  return Math.max(minMins, Math.min(maxMins, mins));
}

@Component({
  selector: 'ff-schedule-week-grid',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertCircle,
        CalendarOff,
        Check,
        Lock,
        PauseCircle,
        ShieldCheck,
        Zap,
      }),
    },
  ],
  styles: [`
    :host {
      display: block;
      width: 100%;
      isolation: isolate;
    }
    .timeline-viewport {
      position: relative;
      z-index: 0;
      isolation: isolate;
      max-height: clamp(440px, calc(100dvh - 235px), 640px);
      overflow: auto;
      scroll-padding-top: 52px;
      scrollbar-gutter: stable;
    }
    @media (max-width: 639px) {
      .timeline-viewport {
        max-height: clamp(240px, calc(100dvh - 516px), 500px);
      }
    }
    .timeline-viewport:focus-visible {
      outline: 2px solid var(--primary);
      outline-offset: -2px;
    }
    .sched-day-strip-btn {
      transition: background-color 140ms ease, border-color 140ms ease, color 140ms ease;
    }
    .sched-block-card {
      border: 0;
      border-left: 2.5px solid var(--block-bar);
      background-color: var(--block-bg);
      color: var(--block-ink);
      transition: background-color 140ms ease, box-shadow 140ms ease;
    }
    .sched-block-card:hover {
      background-color: var(--block-bg-hover);
      z-index: 8;
    }
    .sched-block-card--planned {
      --block-bar: var(--primary);
      --block-bg: color-mix(in srgb, var(--primary) 8%, var(--surface-container-lowest));
      --block-bg-hover: color-mix(in srgb, var(--primary) 13.5%, var(--surface-container-lowest));
      --block-ink: color-mix(in srgb, var(--primary) 42%, var(--on-surface));
      --block-icon: var(--primary);
    }
    .sched-block-card--completed {
      --block-bar: color-mix(in srgb, var(--primary) 45%, transparent);
      --block-bg: color-mix(in srgb, var(--primary) 4.5%, var(--surface-container-lowest));
      --block-bg-hover: color-mix(in srgb, var(--primary) 8%, var(--surface-container-lowest));
      --block-ink: var(--on-surface-variant);
      --block-icon: color-mix(in srgb, var(--primary) 75%, var(--on-surface-variant));
    }
    .sched-block-card--overdue {
      --block-bar: var(--error);
      --block-bg: color-mix(in srgb, var(--error) 8%, var(--surface-container-lowest));
      --block-bg-hover: color-mix(in srgb, var(--error) 13%, var(--surface-container-lowest));
      --block-ink: color-mix(in srgb, var(--error) 72%, var(--on-surface));
      --block-icon: var(--error);
    }
    .sched-block-card--mvs,
    .sched-block-card--blocked {
      --block-bar: var(--warning);
      --block-bg: color-mix(in srgb, var(--warning) 8.5%, var(--surface-container-lowest));
      --block-bg-hover: color-mix(in srgb, var(--warning) 14%, var(--surface-container-lowest));
      --block-ink: color-mix(in srgb, var(--warning) 68%, var(--on-surface));
      --block-icon: var(--warning);
    }
    .sched-block-card--stalled {
      --block-bar: var(--sched-slate, #475569);
      --block-bg: color-mix(in srgb, var(--sched-slate, #475569) 9%, var(--surface-container-lowest));
      --block-bg-hover: color-mix(in srgb, var(--sched-slate, #475569) 14%, var(--surface-container-lowest));
      --block-ink: var(--sched-slate, #475569);
      --block-icon: var(--sched-slate, #475569);
    }
    .sched-busy-block {
      background-image: repeating-linear-gradient(
        -45deg,
        transparent,
        transparent 6px,
        rgba(112, 121, 114, 0.08) 6px,
        rgba(112, 121, 114, 0.08) 8px
      );
      background-color: color-mix(in srgb, var(--surface-container-low) 78%, var(--surface-container-lowest));
      border: 1px solid var(--hairline);
    }
    @media (prefers-reduced-motion: reduce) {
      .sched-block-card,
      .sched-day-strip-btn {
        transition: none !important;
      }
    }
  `],
  template: `
    <section
      [class]="
        embedded()
          ? 'overflow-hidden bg-[var(--surface-container-lowest)]'
          : 'rounded-2xl border border-[var(--outline-variant)] overflow-hidden bg-[var(--surface-container-lowest)]'
      "
      aria-label="Lưới thời khóa biểu học tập"
      data-testid="schedule-time-grid"
    >
      <!-- Unified 7-Day Selector Strip for Day Mode -->
      @if (mode() === 'day') {
        <div
          class="grid grid-cols-7 gap-1 px-3 py-1.5 border-b border-[var(--hairline)] bg-[var(--surface)]/70"
          role="group"
          aria-label="Chọn ngày trong tuần"
        >
          @for (col of dayColumns(); track col.localDate) {
            @let isActive = col.localDate === activeDayColumn()?.localDate;
            @let blockCount = getDayBlockCount(col.localDate);
            @let hasOverdue = hasDayOverdue(col.localDate);
            <button
              type="button"
              [attr.aria-pressed]="isActive"
              [attr.aria-current]="col.isToday ? 'date' : null"
              (click)="selectDay.emit(col.localDate)"
              class="sched-day-strip-btn flex flex-col items-center justify-center gap-0.5 py-1.5 px-1 min-w-0 rounded-lg border text-[11px] font-medium cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--primary)]"
              [attr.aria-label]="col.fullLabel + ' ' + col.dateShort + (col.isToday ? ', hôm nay' : '') + ', ' + blockCount + ' buổi học' + (hasOverdue ? ', có nhiệm vụ quá hạn' : '')"
              [class]="
                isActive
                  ? 'bg-[var(--surface-container-lowest)] text-[var(--on-surface)] border-[var(--outline-variant)] shadow-[0_1px_2px_rgba(27,28,27,0.05)]'
                  : 'bg-transparent text-[var(--on-surface-variant)] border-transparent hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)]'
              "
            >
              <span class="uppercase tracking-wide text-[10px]">{{ col.shortLabel }}</span>
              <span
                class="ff-tabular inline-flex items-center justify-center w-6 h-6 rounded-full text-[13px] font-semibold leading-none"
                [class]="
                  col.isToday
                    ? 'bg-[var(--primary)] text-[var(--on-primary)]'
                    : isActive
                      ? 'text-[var(--primary)]'
                      : 'text-[var(--on-surface)]'
                "
              >
                {{ getDayNumeral(col.dateShort) }}
              </span>
              <span class="flex items-center justify-center gap-[3px] min-h-[5px]" aria-hidden="true">
                @if (hasOverdue) {
                  <span class="w-1 h-1 rounded-full bg-[var(--error)]"></span>
                }
                @for (dot of getDensityDots(blockCount, hasOverdue); track dot) {
                  <span class="w-1 h-1 rounded-full bg-[var(--primary)] opacity-75"></span>
                }
                @if (blockCount === 0 && !hasOverdue) {
                  <span class="w-1 h-1 rounded-full bg-transparent"></span>
                }
              </span>
            </button>
          }
        </div>
      }

      @if (mode() === 'week') {
        <p class="m-0 border-b border-[var(--hairline)] px-3 py-1.5 text-[11px] text-[var(--on-surface-variant)] min-[860px]:hidden">
          Vuốt ngang để xem các ngày trong tuần
        </p>
      }

      <!-- Scrollable Grid Container -->
      <div #timeline class="timeline-viewport" tabindex="0" role="region" aria-label="Khung giờ trong lịch">
        <div [class]="mode() === 'week' ? 'min-w-[740px] w-full' : 'w-full'">
          <!-- Compact Sticky Day Headers (~42px tall); z-20 inside isolated viewport stays strictly below navbar z-40 -->
          <div
            class="sticky top-0 z-20 grid border-b border-[var(--hairline)] bg-[var(--surface-container-lowest)]/95 backdrop-blur-xs"
            [style.grid-template-columns]="gridColumnsTemplate()"
            data-testid="schedule-sticky-day-header"
          >
            <div
              class="sticky left-0 z-[1] px-2 py-2 border-r border-[var(--hairline-subtle)] bg-[var(--surface-container-lowest)] flex items-center justify-end"
            >
              <span class="text-[10px] ff-tabular uppercase tracking-wider text-[var(--on-surface-variant)]/65">
                Giờ
              </span>
            </div>

            @for (col of visibleColumns(); track col.localDate) {
              <div
                class="relative px-2 py-2 border-r border-[var(--hairline-subtle)] last:border-r-0 transition-colors"
                [class.bg-[var(--primary)]/[0.025]]="col.isToday"
                [attr.aria-current]="col.isToday ? 'date' : null"
                [attr.title]="getColumnCapacityTooltip(col)"
              >
                <div class="flex items-center justify-center gap-1.5 min-h-[24px]">
                  <span
                    class="text-[11px] font-medium uppercase tracking-wide"
                    [class]="col.isToday ? 'text-[var(--primary)]' : 'text-[var(--on-surface-variant)]'"
                  >
                    {{ mode() === 'day' ? col.fullLabel : col.shortLabel }}
                  </span>
                  <span
                    class="ff-tabular inline-flex items-center justify-center leading-none font-semibold text-[13px]"
                    [class]="
                      col.isToday
                        ? 'h-6 min-w-6 px-1.5 rounded-full bg-[var(--primary)] text-[var(--on-primary)]'
                        : 'text-[var(--on-surface)]'
                    "
                  >
                    {{ mode() === 'day' ? col.dateShort : getDayNumeral(col.dateShort) }}
                  </span>
                </div>

                <!-- Flush 2px Daily Capacity Hairline -->
                @if (col.capacityMinutes !== null && col.capacityMinutes > 0) {
                  <div
                    class="absolute inset-x-0 bottom-0 h-[2px] bg-transparent overflow-hidden"
                    [attr.aria-label]="getColumnCapacityTooltip(col)"
                    [attr.title]="getColumnCapacityTooltip(col)"
                  >
                    <div
                      class="h-full transition-all duration-200"
                      [style.width.%]="getCapacityPercent(col)"
                      [style.background-color]="getCapacityBarColor(col)"
                      [style.opacity]="col.scheduledMinutes > 0 ? 0.9 : 0"
                    ></div>
                  </div>
                }
              </div>
            }
          </div>

          <!-- Dynamic Timeline Canvas -->
          <div
            class="relative grid bg-[var(--surface-container-lowest)] select-none"
            [style.grid-template-columns]="gridColumnsTemplate()"
            [style.height.px]="gridHeight()"
          >
            <!-- Full-Hour Hairlines + Half-Hour (:30) Dashed Guides -->
            <div class="absolute inset-0 pointer-events-none z-0" aria-hidden="true">
              @for (h of hours(); track h; let i = $index; let last = $last) {
                <div
                  class="absolute left-[52px] right-0 border-b border-[var(--hairline)]"
                  [style.top.px]="i * hourHeight + topOffset"
                ></div>
                @if (!last) {
                  <div
                    class="absolute left-[52px] right-0 border-b border-dashed border-[var(--hairline)]/50"
                    [style.top.px]="i * hourHeight + topOffset + hourHeight / 2"
                  ></div>
                }
              }
            </div>

            <!-- Narrow Sticky Left Time Gutter (52px) -->
            <div
              class="sticky left-0 z-[15] h-full border-r border-[var(--hairline-subtle)] bg-[var(--surface-container-lowest)] pointer-events-none"
              aria-hidden="true"
            >
              @for (hour of hours(); track hour; let i = $index) {
                @let labelTop = i * hourHeight + topOffset;
                @if (!(currentTimeIndicator().visible && isNearTimeIndicator(labelTop))) {
                  <span
                    class="absolute right-2 -translate-y-1/2 text-[10.5px] font-medium ff-tabular text-[var(--on-surface-variant)]/75 leading-none"
                    [style.top.px]="labelTop"
                  >
                    {{ formatHour(hour) }}
                  </span>
                }
              }

              @if (currentTimeIndicator().visible) {
                <span
                  class="absolute right-1.5 -translate-y-1/2 px-1 py-0.5 rounded bg-[var(--surface-container-lowest)] text-[10px] font-semibold ff-tabular text-[var(--primary)] leading-none"
                  [style.top.px]="currentTimeIndicator().topPx"
                >
                  {{ currentTimeIndicator().timeString }}
                </span>
              }
            </div>

            <!-- Day Columns -->
            @for (col of visibleColumns(); track col.localDate) {
              <div
                class="relative h-full border-r border-[var(--hairline-subtle)] last:border-r-0 z-[1]"
                [class.bg-[var(--primary)]/[0.025]]="col.isToday"
                [attr.data-testid]="'grid-day-' + col.localDate"
              >
                <!-- Layer 1: Availability Mode B Windows (ultra-soft wash, dashed inset border on hover, zero clutter) -->
                @for (win of getAvailabilityWindowsForDay(col.dayOfWeek); track win.key) {
                  <div
                    class="absolute inset-x-0.5 rounded-[5px] z-[2] bg-[var(--primary)]/[0.028] border border-transparent border-l border-l-[var(--primary)]/15 hover:bg-[var(--primary)]/[0.045] hover:border-dashed hover:border-[var(--primary)]/25 transition-colors"
                    [style.top.px]="win.topPx"
                    [style.height.px]="win.heightPx"
                    [attr.aria-label]="'Rảnh (' + win.timeLabel + ') • Năng lượng ' + win.energyLabel"
                    [attr.title]="'Rảnh (' + win.timeLabel + ') • Năng lượng ' + win.energyLabel"
                    data-testid="availability-window-layer"
                  ></div>
                }

                <!-- Layer 2: External Busy Blocks -->
                @for (busy of getBusyBlocksForDay(col.localDate); track busy.key) {
                  <div
                    class="sched-busy-block absolute inset-x-1 rounded-[5px] z-[3] px-2 py-1 overflow-hidden pointer-events-auto"
                    [style.top.px]="busy.topPx"
                    [style.height.px]="busy.heightPx"
                    [attr.title]="busy.summary + ' (' + busy.timeRange + ') — ' + busy.sourceLabel"
                    data-testid="external-busy-layer"
                  >
                    <div class="flex items-center gap-1 text-[10.5px] font-medium text-[var(--on-surface-variant)] truncate">
                      <lucide-icon name="calendar-off" [size]="10" class="shrink-0 opacity-60" aria-hidden="true"></lucide-icon>
                      <span class="truncate">{{ busy.summary }}</span>
                    </div>
                    @if (busy.heightPx >= 36) {
                      <div class="ff-tabular text-[9.5px] text-[var(--on-surface-variant)]/70 mt-0.5 truncate">
                        {{ busy.timeRange }}
                      </div>
                    }
                  </div>
                }

                <!-- Layer 3: Refined Study Event Blocks -->
                @for (entry of getPositionedBlocksForDay(col.localDate); track entry.item.block_id) {
                  <button
                    type="button"
                    (click)="selectBlock.emit(entry.item)"
                    data-testid="schedule-grid-block"
                    [attr.aria-label]="buildBlockAriaLabel(entry)"
                    [attr.title]="buildBlockAriaLabel(entry)"
                    [attr.aria-pressed]="selectedBlockId() === entry.item.block_id"
                    [class]="blockCardClass(entry)"
                    [style.top.px]="entry.topPx"
                    [style.height.px]="entry.heightPx"
                    [style.left.%]="entry.leftPct"
                    [style.width.%]="entry.widthPct"
                  >
                    @if (entry.heightPx < compactBlockHeight) {
                      <!-- Ultra-crisp single-line layout for short sessions (15-30m) -->
                      <div class="flex items-center justify-between gap-1.5 h-full px-1.5 min-w-0 w-full">
                        <span class="text-[11.5px] font-medium leading-tight truncate min-w-0 flex-1">
                          {{ entry.item.task?.title ?? entry.item.roadmap_title }}
                        </span>
                        <span class="ff-tabular text-[10px] opacity-75 shrink-0">
                          {{ entry.startTimeLabel }}
                        </span>
                        @if (entry.statusIcon) {
                          <lucide-icon
                            [name]="entry.statusIcon"
                            [size]="11"
                            class="shrink-0"
                            style="color: var(--block-icon)"
                            aria-hidden="true"
                          ></lucide-icon>
                        } @else if (entry.item.is_protected) {
                          <lucide-icon
                            name="shield-check"
                            [size]="11"
                            class="shrink-0 opacity-80"
                            style="color: var(--block-icon)"
                            aria-hidden="true"
                          ></lucide-icon>
                        }
                      </div>
                    } @else {
                      <!-- Standard & tall layout: Title FIRST, Time SECOND, optional roadmap label -->
                      <div class="flex flex-col justify-start gap-0.5 h-full px-2 py-1 min-w-0 w-full">
                        <div class="flex items-start justify-between gap-1 w-full min-w-0">
                          <span
                            class="text-[11.5px] font-medium leading-[1.25] min-w-0 flex-1"
                            [class]="entry.heightPx >= 64 ? 'line-clamp-2' : 'truncate'"
                          >
                            {{ entry.item.task?.title ?? entry.item.roadmap_title }}
                          </span>
                          @if (entry.statusIcon || entry.item.is_protected) {
                            <span class="inline-flex items-center gap-0.5 shrink-0 mt-[1px]">
                              @if (entry.statusIcon) {
                                <lucide-icon
                                  [name]="entry.statusIcon"
                                  [size]="11"
                                  style="color: var(--block-icon)"
                                  aria-hidden="true"
                                ></lucide-icon>
                              }
                              @if (entry.item.is_protected) {
                                <lucide-icon
                                  name="shield-check"
                                  [size]="11"
                                  class="opacity-80"
                                  style="color: var(--block-icon)"
                                  aria-hidden="true"
                                  title="Khung giờ được bảo vệ"
                                ></lucide-icon>
                              }
                            </span>
                          }
                        </div>

                        <span class="ff-tabular text-[10px] leading-tight opacity-75 truncate w-full">
                          {{ entry.timeRange }}
                        </span>

                        @if (entry.heightPx >= 64 && entry.item.task?.title) {
                          <span class="text-[10px] leading-tight opacity-65 truncate w-full mt-auto">
                            {{ entry.item.roadmap_title }}
                          </span>
                        }
                      </div>
                    }
                  </button>
                }

                <!-- Live Current-Time Indicator: Strictly scoped to Today's column -->
                @if (col.isToday && currentTimeIndicator().visible) {
                  <div
                    class="absolute left-0 right-0 z-[12] pointer-events-none flex items-center"
                    [style.top.px]="currentTimeIndicator().topPx"
                    data-testid="live-time-indicator"
                    aria-hidden="true"
                  >
                    <span class="absolute -left-[3.5px] w-[7px] h-[7px] rounded-full bg-[var(--primary)]"></span>
                    <div class="w-full h-[1.5px] bg-[var(--primary)]"></div>
                  </div>
                }
              </div>
            }
          </div>
        </div>
      </div>

      <!-- Dynamic Compact Legend Footer (only shows items present in this week) -->
      @if (legendItems().length > 0) {
        <footer
          class="px-4 py-2 border-t border-[var(--hairline)] bg-[var(--surface-container-low)]/40 text-[11px] text-[var(--on-surface-variant)] flex flex-wrap items-center gap-x-4 gap-y-1.5"
          data-testid="schedule-grid-legend"
        >
          @for (item of legendItems(); track item.key) {
            <span class="inline-flex items-center gap-1.5">
              @switch (item.key) {
                @case ('planned') {
                  <span class="w-2.5 h-2.5 rounded-[3px] border-l-2 border-[var(--primary)] bg-[var(--primary)]/12 inline-block" aria-hidden="true"></span>
                }
                @case ('completed') {
                  <lucide-icon name="check" [size]="11" class="text-[var(--primary)]" aria-hidden="true"></lucide-icon>
                }
                @case ('overdue') {
                  <lucide-icon name="alert-circle" [size]="11" class="text-[var(--error)]" aria-hidden="true"></lucide-icon>
                }
                @case ('mvs') {
                  <lucide-icon name="zap" [size]="11" class="text-[var(--warning)]" aria-hidden="true"></lucide-icon>
                }
                @case ('blocked') {
                  <lucide-icon name="lock" [size]="11" class="text-[var(--warning)]" aria-hidden="true"></lucide-icon>
                }
                @case ('stalled') {
                  <lucide-icon name="pause-circle" [size]="11" class="text-[var(--sched-slate,#475569)]" aria-hidden="true"></lucide-icon>
                }
                @case ('protected') {
                  <lucide-icon name="shield-check" [size]="11" class="text-[var(--primary)]" aria-hidden="true"></lucide-icon>
                }
                @case ('availability') {
                  <span class="w-3 h-2.5 rounded-[3px] bg-[var(--primary)]/10 border-l border-[var(--primary)]/35 inline-block" aria-hidden="true"></span>
                }
                @case ('busy') {
                  <span class="w-3 h-2.5 rounded-[3px] sched-busy-block inline-block" aria-hidden="true"></span>
                }
              }
              <span>{{ item.label }}</span>
            </span>
          }
        </footer>
      }
    </section>
  `,
})
export class ScheduleWeekGridComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly embedded = input<boolean>(false);

  readonly mode = input<'week' | 'day'>('week');
  readonly dayColumns = input<ScheduleDayColumn[]>([]);
  readonly selectedDay = input<string>('');
  readonly items = input<WeeklyScheduleItemResponse[]>([]);
  readonly availabilityMode = input<string | null>(null);
  readonly availabilityWindows = input<AvailabilityWindowResponse[]>([]);
  readonly externalBusyBlocks = input<ExternalBusyBlockResponse[]>([]);
  readonly selectedBlockId = input<string | null>(null);

  readonly selectBlock = output<WeeklyScheduleItemResponse>();
  readonly selectDay = output<string>();

  readonly hourHeight = HOUR_HEIGHT;
  readonly topOffset = TOP_OFFSET;
  readonly compactBlockHeight = COMPACT_BLOCK_HEIGHT;

  // Timestamp-driven signal updated every 60s for live time ruler
  private readonly currentTimestamp = signal<number>(Date.now());

  private readonly timeline = viewChild<ElementRef<HTMLDivElement>>('timeline');

  constructor() {
    afterRenderEffect(() => {
      const viewport = this.timeline()?.nativeElement;
      if (!viewport) return;

      const columns = this.visibleColumns();
      const studyStarts = columns.flatMap((col) =>
        this.getPositionedBlocksForDay(col.localDate).map((block) => block.topPx)
      );
      const busyStarts = columns.flatMap((col) =>
        this.getBusyBlocksForDay(col.localDate).map((block) => block.topPx)
      );
      const firstStart = Math.min(...(studyStarts.length ? studyStarts : busyStarts));
      if (!Number.isFinite(firstStart)) {
        viewport.scrollTop = 0;
        return;
      }
      // Snap cleanly to the hour boundary 1 hour before the earliest block so the top time label
      // sits below the sticky day header with full TOP_OFFSET clearance (never half-clipped).
      const firstHourIdx = Math.floor(Math.max(0, firstStart - TOP_OFFSET) / HOUR_HEIGHT);
      const targetHourIdx = Math.max(0, firstHourIdx - 1);
      viewport.scrollTop = targetHourIdx * HOUR_HEIGHT;
    });

    const timer = setInterval(() => {
      this.currentTimestamp.set(Date.now());
    }, 60_000);
    this.destroyRef.onDestroy(() => clearInterval(timer));
  }

  /**
   * Smart visible hour window: defaults to 07:00-22:00 and expands automatically
   * (clamped to 00:00-24:00) whenever any study block, Mode B window, or busy block falls outside.
   */
  readonly visibleRange = computed<VisibleRange>(() => {
    let startHour = DEFAULT_START_HOUR;
    let endHour = DEFAULT_END_HOUR;

    for (const item of this.items()) {
      if (item.block_status === 'CANCELLED') continue;
      const rawStart = parseIsoToLocalMinutes(item.start_time, DEFAULT_START_HOUR * 60);
      const parsedEnd = parseIsoToLocalMinutes(item.end_time, rawStart + 30);
      const duration = Math.max(15, item.scheduled_duration_minutes || 30);
      const rawEnd = Math.min(24 * 60, Math.max(rawStart + duration, parsedEnd));
      if (rawStart < startHour * 60) {
        startHour = Math.floor(rawStart / 60);
      }
      if (rawEnd > endHour * 60) {
        endHour = Math.ceil(rawEnd / 60);
      }
    }

    if (this.availabilityMode() === 'MODE_B') {
      for (const win of this.availabilityWindows()) {
        const rawStart = parseTimeStringToMinutes(win.start_time);
        const rawEnd = Math.min(
          24 * 60,
          parseTimeStringToMinutes(win.end_time) + (win.end_day_offset || 0) * 1440
        );
        if (rawEnd <= rawStart) continue;
        if (rawStart < startHour * 60) {
          startHour = Math.floor(rawStart / 60);
        }
        if (rawEnd > endHour * 60) {
          endHour = Math.ceil(rawEnd / 60);
        }
      }
    }

    for (const busy of this.externalBusyBlocks()) {
      const rawStart = parseIsoToLocalMinutes(busy.start_at, DEFAULT_START_HOUR * 60);
      const rawEnd = Math.min(24 * 60, parseIsoToLocalMinutes(busy.end_at, rawStart));
      if (rawEnd <= rawStart) continue;
      if (rawStart < startHour * 60) {
        startHour = Math.floor(rawStart / 60);
      }
      if (rawEnd > endHour * 60) {
        endHour = Math.ceil(rawEnd / 60);
      }
    }

    const clampedStart = Math.max(0, Math.min(23, startHour));
    const clampedEnd = Math.max(clampedStart + 1, Math.min(24, endHour));
    return { startHour: clampedStart, endHour: clampedEnd };
  });

  readonly hours = computed<number[]>(() => {
    const { startHour, endHour } = this.visibleRange();
    return Array.from({ length: endHour - startHour + 1 }, (_, idx) => startHour + idx);
  });

  readonly gridHeight = computed<number>(() => {
    const { startHour, endHour } = this.visibleRange();
    return (endHour - startHour) * HOUR_HEIGHT + TOP_OFFSET + BOTTOM_OFFSET;
  });

  readonly activeDayColumn = computed<ScheduleDayColumn | null>(() => {
    const cols = this.dayColumns();
    if (cols.length === 0) return null;
    const match = cols.find((c) => c.localDate === this.selectedDay());
    if (match) return match;
    return cols.find((c) => c.isToday) ?? cols[0];
  });

  readonly visibleColumns = computed<ScheduleDayColumn[]>(() => {
    if (this.mode() === 'day') {
      const col = this.activeDayColumn();
      return col ? [col] : [];
    }
    return this.dayColumns();
  });

  readonly gridColumnsTemplate = computed<string>(() => {
    const count = Math.max(1, this.visibleColumns().length);
    return `${GUTTER_WIDTH}px repeat(${count}, minmax(0, 1fr))`;
  });

  readonly currentTimeIndicator = computed<{ visible: boolean; topPx: number; timeString: string }>(() => {
    const hasTodayVisible = this.visibleColumns().some((c) => c.isToday);
    if (!hasTodayVisible) {
      return { visible: false, topPx: 0, timeString: '' };
    }
    const now = new Date(this.currentTimestamp());
    const { startHour, endHour } = this.visibleRange();
    const nowMins = now.getHours() * 60 + now.getMinutes();
    if (nowMins < startHour * 60 || nowMins > endHour * 60) {
      return { visible: false, topPx: 0, timeString: '' };
    }
    const topPx = TOP_OFFSET + (nowMins - startHour * 60) * PX_PER_MIN;
    const timeString = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    return { visible: true, topPx, timeString };
  });

  private readonly windowsByDayOfWeek = computed<Map<number, PositionedAvailabilityWindow[]>>(() => {
    const map = new Map<number, PositionedAvailabilityWindow[]>();
    if (this.availabilityMode() !== 'MODE_B') {
      return map;
    }
    const { startHour, endHour } = this.visibleRange();
    const minMins = startHour * 60;
    const maxMins = endHour * 60;

    for (const win of this.availabilityWindows()) {
      const startMins = clampMinutes(parseTimeStringToMinutes(win.start_time), minMins, maxMins);
      const rawEnd = parseTimeStringToMinutes(win.end_time) + (win.end_day_offset || 0) * 1440;
      const endMins = clampMinutes(rawEnd, minMins, maxMins);
      if (endMins <= startMins) continue;

      const list = map.get(win.day_of_week) ?? [];
      list.push({
        key: `${win.day_of_week}-${win.start_time}-${win.end_time}`,
        topPx: TOP_OFFSET + (startMins - minMins) * PX_PER_MIN,
        heightPx: Math.max(14, (endMins - startMins) * PX_PER_MIN),
        energyLabel: formatEnergyShortVi(win.energy_level),
        timeLabel: `${win.start_time.slice(0, 5)}–${win.end_time.slice(0, 5)}`,
      });
      map.set(win.day_of_week, list);
    }
    return map;
  });

  private readonly busyBlocksByDate = computed<Map<string, PositionedBusyBlock[]>>(() => {
    const map = new Map<string, PositionedBusyBlock[]>();
    const { startHour, endHour } = this.visibleRange();
    const minMins = startHour * 60;
    const maxMins = endHour * 60;

    for (let i = 0; i < this.externalBusyBlocks().length; i++) {
      const busy = this.externalBusyBlocks()[i];
      const dateKey = extractLocalDateFromIso(busy.start_at);
      const startMins = clampMinutes(parseIsoToLocalMinutes(busy.start_at, minMins), minMins, maxMins);
      const endMins = clampMinutes(parseIsoToLocalMinutes(busy.end_at, startMins), minMins, maxMins);
      if (endMins <= startMins) continue;

      const sourceLabel =
        busy.source === 'GOOGLE_CALENDAR'
          ? 'Google Calendar'
          : busy.source === 'OUTLOOK_CALENDAR'
            ? 'Outlook'
            : 'Lịch ngoài';

      const list = map.get(dateKey) ?? [];
      list.push({
        key: `${dateKey}-${busy.start_at}-${i}`,
        topPx: TOP_OFFSET + (startMins - minMins) * PX_PER_MIN,
        heightPx: Math.max(22, (endMins - startMins) * PX_PER_MIN - 2),
        summary: busy.summary || 'Bận',
        sourceLabel,
        timeRange: formatLocalTimeRange(busy.start_at, busy.end_at),
      });
      map.set(dateKey, list);
    }
    return map;
  });

  private readonly blocksByDate = computed<Map<string, PositionedStudyBlock[]>>(() => {
    const { startHour, endHour } = this.visibleRange();
    const grouped = new Map<string, WeeklyScheduleItemResponse[]>();
    for (const item of this.items()) {
      if (item.block_status === 'CANCELLED') continue;
      const dateKey = extractLocalDateFromItem(item);
      const list = grouped.get(dateKey) ?? [];
      list.push(item);
      grouped.set(dateKey, list);
    }

    const result = new Map<string, PositionedStudyBlock[]>();
    for (const [dateKey, dayItems] of grouped.entries()) {
      result.set(dateKey, this.layoutOverlappingBlocks(dayItems, startHour * 60, endHour * 60));
    }
    return result;
  });

  /** Dynamic legend items: only render states/layers that actually appear in the current week. */
  readonly legendItems = computed<LegendEntry[]>(() => {
    const present = new Set<LegendKey>();
    for (const list of this.blocksByDate().values()) {
      for (const entry of list) {
        present.add(entry.tone);
        if (entry.item.is_protected) {
          present.add('protected');
        }
      }
    }
    if (this.availabilityMode() === 'MODE_B' && this.availabilityWindows().length > 0) {
      present.add('availability');
    }
    if (this.externalBusyBlocks().length > 0) {
      present.add('busy');
    }

    const ordered: readonly LegendEntry[] = [
      { key: 'planned', label: 'Kế hoạch' },
      { key: 'completed', label: 'Hoàn thành' },
      { key: 'overdue', label: 'Quá hạn' },
      { key: 'mvs', label: 'MVS 15p' },
      { key: 'blocked', label: 'Bị chặn' },
      { key: 'stalled', label: 'Đình trệ' },
      { key: 'protected', label: 'Khung bảo vệ' },
      { key: 'availability', label: 'Giờ rảnh' },
      { key: 'busy', label: 'Lịch ngoài' },
    ];
    return ordered.filter((entry) => present.has(entry.key));
  });

  getAvailabilityWindowsForDay(dayOfWeek: number): PositionedAvailabilityWindow[] {
    return this.windowsByDayOfWeek().get(dayOfWeek) ?? [];
  }

  getBusyBlocksForDay(localDate: string): PositionedBusyBlock[] {
    return this.busyBlocksByDate().get(localDate) ?? [];
  }

  getPositionedBlocksForDay(localDate: string): PositionedStudyBlock[] {
    return this.blocksByDate().get(localDate) ?? [];
  }

  getDayBlockCount(localDate: string): number {
    return (this.blocksByDate().get(localDate) ?? []).length;
  }

  hasDayOverdue(localDate: string): boolean {
    return (this.blocksByDate().get(localDate) ?? []).some(
      (b) => !b.isCompleted && b.isOverdue
    );
  }

  getDensityDots(count: number, hasOverdue: boolean): number[] {
    const maxDots = hasOverdue ? 2 : 3;
    const dotCount = Math.min(maxDots, Math.max(0, count));
    return Array.from({ length: dotCount }, (_, i) => i);
  }

  getDayNumeral(dateShort: string): string {
    return dateShort.split('/')[0] || dateShort;
  }

  getColumnCapacityTooltip(col: ScheduleDayColumn): string {
    if (col.capacityMinutes !== null && col.capacityMinutes > 0) {
      return `${col.fullLabel} ${col.dateShort}: đã xếp ${col.scheduledMinutes}/${col.capacityMinutes} p`;
    }
    if (col.scheduledMinutes > 0) {
      return `${col.fullLabel} ${col.dateShort}: đã xếp ${col.scheduledMinutes} p`;
    }
    return `${col.fullLabel} ${col.dateShort}: chưa có buổi học`;
  }

  formatHour(hour: number): string {
    return `${String(hour).padStart(2, '0')}:00`;
  }

  isNearTimeIndicator(labelTop: number): boolean {
    return Math.abs(labelTop - this.currentTimeIndicator().topPx) < 11;
  }

  getCapacityPercent(col: ScheduleDayColumn): number {
    if (!col.capacityMinutes || col.capacityMinutes <= 0) return 0;
    return Math.min(100, Math.round((col.scheduledMinutes / col.capacityMinutes) * 100));
  }

  getCapacityBarColor(col: ScheduleDayColumn): string {
    if (!col.capacityMinutes || col.capacityMinutes <= 0) return 'var(--primary)';
    if (col.scheduledMinutes > col.capacityMinutes) return 'var(--error)';
    if (col.scheduledMinutes / col.capacityMinutes >= 0.85) return 'var(--warning)';
    return 'var(--primary)';
  }

  blockCardClass(entry: PositionedStudyBlock): string {
    const isSelected = this.selectedBlockId() === entry.item.block_id;
    const base =
      'sched-block-card absolute rounded-[6px] text-left cursor-pointer overflow-hidden z-[5] focus-visible:z-[10] focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--primary)]';
    const ring = isSelected
      ? 'ring-2 ring-[var(--primary)] z-[8]'
      : 'ring-1 ring-[var(--surface-container-lowest)]';
    return `${base} sched-block-card--${entry.tone} ${ring}`;
  }

  buildBlockAriaLabel(entry: PositionedStudyBlock): string {
    const title = entry.item.task?.title ?? entry.item.roadmap_title;
    const flags: string[] = [];
    if (entry.isCompleted) flags.push('Đã hoàn thành');
    if (entry.isOverdue) flags.push('Quá hạn');
    if (entry.isBlocked) flags.push('Bị chặn');
    if (entry.isStalled) flags.push('Đình trệ');
    if (entry.isMvs) flags.push('Phiên ngắn 15 phút');
    if (entry.item.is_protected) flags.push('Được bảo vệ');
    const suffix = flags.length > 0 ? `. Trạng thái: ${flags.join(', ')}` : '';
    return `${title}, ${entry.timeRange}, lộ trình ${entry.item.roadmap_title}${suffix}`;
  }

  private layoutOverlappingBlocks(
    dayItems: WeeklyScheduleItemResponse[],
    minMins: number,
    maxMins: number
  ): PositionedStudyBlock[] {
    const enriched = dayItems
      .map((item) => {
        const rawStart = parseIsoToLocalMinutes(item.start_time, minMins);
        const rawEnd = Math.max(
          rawStart + Math.max(15, item.scheduled_duration_minutes || 30),
          parseIsoToLocalMinutes(item.end_time, rawStart + 30)
        );
        const startMins = clampMinutes(rawStart, minMins, maxMins);
        const endMins = Math.max(startMins + 15, clampMinutes(rawEnd, minMins, maxMins));
        return { item, startMins, endMins };
      })
      .sort((a, b) => a.startMins - b.startMins || b.endMins - a.endMins);

    const clusters: (typeof enriched)[] = [];
    for (const entry of enriched) {
      const lastCluster = clusters[clusters.length - 1];
      if (!lastCluster) {
        clusters.push([entry]);
        continue;
      }
      const clusterMaxEnd = Math.max(...lastCluster.map((e) => e.endMins));
      if (entry.startMins < clusterMaxEnd) {
        lastCluster.push(entry);
      } else {
        clusters.push([entry]);
      }
    }

    const positioned: PositionedStudyBlock[] = [];
    for (const cluster of clusters) {
      const colEndTimes: number[] = [];
      const placements: { entry: (typeof enriched)[number]; colIdx: number }[] = [];

      for (const entry of cluster) {
        let assignedCol = colEndTimes.findIndex((end) => end <= entry.startMins);
        if (assignedCol === -1) {
          assignedCol = colEndTimes.length;
          colEndTimes.push(entry.endMins);
        } else {
          colEndTimes[assignedCol] = entry.endMins;
        }
        placements.push({ entry, colIdx: assignedCol });
      }

      const totalCols = Math.max(1, colEndTimes.length);
      const horizontalPadPct = 2;
      const usableWidthPct = 100 - horizontalPadPct * 2;
      const colWidthPct = usableWidthPct / totalCols;

      for (const { entry, colIdx } of placements) {
        const item = entry.item;
        const isCompleted =
          item.block_status === 'COMPLETED' || item.task?.status === 'COMPLETED';
        const isOverdue = Boolean(item.task?.is_overdue);
        const isBlocked = Boolean(item.task?.is_blocked);
        const isStalled = Boolean(
          item.task?.is_stalled || (item.task?.reschedule_count ?? 0) >= 3
        );
        const isMvs = item.block_type?.toUpperCase() === 'MVS';
        const topPx = TOP_OFFSET + (entry.startMins - minMins) * PX_PER_MIN + 1;
        const heightPx = Math.max(MIN_BLOCK_HEIGHT, (entry.endMins - entry.startMins) * PX_PER_MIN - 2);

        let tone: BlockTone = 'planned';
        let statusIcon: string | null = null;

        if (isCompleted) {
          tone = 'completed';
          statusIcon = 'check';
        } else if (isOverdue) {
          tone = 'overdue';
          statusIcon = 'alert-circle';
        } else if (isMvs) {
          tone = 'mvs';
          statusIcon = 'zap';
        } else if (isBlocked) {
          tone = 'blocked';
          statusIcon = 'lock';
        } else if (isStalled) {
          tone = 'stalled';
          statusIcon = 'pause-circle';
        }

        const startTimeLabel = formatLocalTime(item.start_time);

        positioned.push({
          item,
          topPx,
          heightPx,
          leftPct: horizontalPadPct + colIdx * colWidthPct,
          widthPct: totalCols > 1 ? colWidthPct - 1 : usableWidthPct,
          tone,
          startTimeLabel,
          timeRange: `${startTimeLabel}–${formatLocalTime(item.end_time)}`,
          isCompleted,
          isOverdue,
          isBlocked,
          isStalled,
          isMvs,
          statusIcon,
        });
      }
    }

    return positioned;
  }
}

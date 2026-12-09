import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import {
  AlertTriangle,
  CalendarOff,
  CheckCircle2,
  Clock,
  Lock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  ShieldCheck,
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
  getRoadmapAccent,
} from '../models/schedule.model';

interface PositionedStudyBlock {
  item: WeeklyScheduleItemResponse;
  topPx: number;
  heightPx: number;
  leftPct: number;
  widthPct: number;
  accentBorder: string;
  accentFill: string;
  accentDot: string;
  timeRange: string;
  isCompleted: boolean;
  isOverdue: boolean;
  isBlocked: boolean;
  isStalled: boolean;
  isMvs: boolean;
  statusLabel: string | null;
  statusColor: string;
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

const START_HOUR = 6;
const END_HOUR = 23;
const HOUR_HEIGHT = 56; // px per hour
const PX_PER_MIN = HOUR_HEIGHT / 60;
const TOP_OFFSET = 12;
const BOTTOM_OFFSET = 16;

function parseTimeStringToMinutes(timeStr: string): number {
  const parts = timeStr.split(':').map(Number);
  const h = Number.isFinite(parts[0]) ? parts[0] : 0;
  const m = Number.isFinite(parts[1]) ? parts[1] : 0;
  return h * 60 + m;
}

function parseIsoToLocalMinutes(iso: string): number {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return START_HOUR * 60;
  return dt.getHours() * 60 + dt.getMinutes();
}

function clampMinutesToGrid(mins: number): number {
  return Math.max(START_HOUR * 60, Math.min(END_HOUR * 60, mins));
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
        AlertTriangle,
        CalendarOff,
        CheckCircle2,
        Clock,
        Lock,
        PauseCircle,
        ShieldCheck,
      }),
    },
  ],
  styles: [':host { display: block; width: 100%; }'],
  template: `
    <section
      [class]="
        embedded()
          ? 'overflow-hidden bg-[var(--surface-container-lowest)]'
          : 'rounded-xl border border-[var(--outline-variant)] overflow-hidden bg-[var(--surface-container-lowest)]'
      "
      aria-label="Lưới thời khóa biểu học tập"
      data-testid="schedule-time-grid"
    >
      <!-- Day Selector Strip for Day Mode -->
      @if (mode() === 'day') {
        <div
          class="flex items-center gap-1.5 px-3.5 py-2 border-b border-[var(--hairline)] bg-[var(--surface-container-low)]/50 overflow-x-auto no-scrollbar"
          role="tablist"
          aria-label="Chọn ngày trong tuần"
        >
          @for (col of dayColumns(); track col.localDate) {
            <button
              type="button"
              role="tab"
              [attr.aria-selected]="col.localDate === activeDayColumn()?.localDate"
              (click)="selectDay.emit(col.localDate)"
              class="shrink-0 inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium border transition-colors cursor-pointer"
              [class]="
                col.localDate === activeDayColumn()?.localDate
                  ? 'bg-[var(--surface-container-lowest)] text-[var(--on-surface)] border-[var(--outline-variant)] shadow-2xs'
                  : col.isToday
                    ? 'bg-[var(--primary-soft)] text-[var(--primary)] border-transparent hover:bg-[var(--surface-container-low)]'
                    : 'bg-transparent text-[var(--on-surface-variant)] border-transparent hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)]'
              "
            >
              <span class="font-medium">{{ col.shortLabel }}</span>
              <span class="ff-tabular opacity-75">{{ col.dateShort }}</span>
              @if (col.isToday) {
                <span class="w-1.5 h-1.5 rounded-full bg-[var(--primary)]" aria-hidden="true"></span>
              }
            </button>
          }
        </div>
      }

      <!-- Scrollable Grid Container -->
      <div class="overflow-x-auto">
        <div [class]="mode() === 'week' ? 'min-w-[820px] w-full' : 'w-full'">
          <!-- Column Headers (Cron / Notion Calendar clean day headers) -->
          <div
            class="grid border-b border-[var(--hairline)] bg-[var(--surface-container-lowest)]"
            [style.grid-template-columns]="gridColumnsTemplate()"
          >
            <div
              class="px-2 py-2.5 border-r border-[var(--hairline-subtle)] flex items-end justify-end"
            >
              <span class="text-[10px] ff-tabular uppercase tracking-wider text-[var(--on-surface-variant)]/70">
                Giờ
              </span>
            </div>

            @for (col of visibleColumns(); track col.localDate) {
              <div
                class="relative px-2.5 py-2.5 border-r border-[var(--hairline-subtle)] last:border-r-0 transition-colors"
                [class.bg-[var(--primary)]/[0.025]]="col.isToday"
              >
                <div class="flex flex-col items-center text-center gap-0.5">
                  <div class="flex items-center gap-1 text-[11px] font-medium tracking-wider uppercase"
                       [class]="col.isToday ? 'text-[var(--primary)]' : 'text-[var(--on-surface-variant)]'">
                    @if (col.isToday) {
                      <span class="w-1.5 h-1.5 rounded-full bg-[var(--primary)]" aria-hidden="true"></span>
                    }
                    <span>{{ mode() === 'day' ? col.fullLabel : col.shortLabel }}</span>
                  </div>
                  <span
                    class="ff-tabular text-sm font-medium leading-tight"
                    [class]="col.isToday ? 'text-[var(--primary)] font-semibold' : 'text-[var(--on-surface)]'"
                  >
                    {{ col.dateShort }}
                  </span>
                </div>

                <!-- Quiet Daily Capacity Indicator -->
                @if (col.capacityMinutes !== null && col.capacityMinutes > 0) {
                  <div class="mt-1.5 flex items-center justify-center gap-1.5">
                    <div class="h-[2px] w-12 rounded-full bg-[var(--surface-container-high)] overflow-hidden">
                      <div
                        class="h-full transition-all duration-200"
                        [style.width.%]="getCapacityPercent(col)"
                        [style.background-color]="
                          col.scheduledMinutes > col.capacityMinutes
                            ? 'var(--warning)'
                            : 'var(--primary)'
                        "
                      ></div>
                    </div>
                    <span
                      class="text-[10px] ff-tabular"
                      [style.color]="
                        col.scheduledMinutes > col.capacityMinutes
                          ? 'var(--warning)'
                          : 'var(--on-surface-variant)'
                      "
                    >
                      {{ col.scheduledMinutes }}/{{ col.capacityMinutes }}p
                    </span>
                  </div>
                } @else if (col.scheduledMinutes > 0) {
                  <div class="mt-1 text-center text-[10px] ff-tabular text-[var(--on-surface-variant)]/80">
                    {{ col.scheduledMinutes }}p
                  </div>
                }

                @if (col.isToday) {
                  <div
                    class="absolute inset-x-0 bottom-0 h-[2px] bg-[var(--primary)]"
                    aria-hidden="true"
                  ></div>
                }
              </div>
            }
          </div>

          <!-- Timeline Canvas (06:00 - 23:00) -->
          <div
            class="relative grid bg-[var(--surface-container-lowest)] select-none"
            [style.grid-template-columns]="gridColumnsTemplate()"
            [style.height.px]="gridHeight"
          >
            <!-- Razor-thin Horizontal Hour Ruler Lines -->
            <div class="absolute inset-0 pointer-events-none z-0">
              @for (h of hours; track h; let i = $index) {
                <div
                  class="absolute left-0 right-0 flex items-start"
                  [style.top.px]="i * hourHeight + topOffset"
                >
                  <span
                    class="w-[58px] text-right pr-2.5 text-[10px] ff-tabular text-[var(--on-surface-variant)]/75 -translate-y-1/2 leading-none"
                  >
                    {{ formatHour(h) }}
                  </span>
                  <div class="flex-1 border-t border-[var(--hairline-subtle)]"></div>
                </div>
              }
            </div>

            <!-- Time Gutter Column -->
            <div class="relative h-full border-r border-[var(--hairline-subtle)] pointer-events-none z-10"></div>

            <!-- Day Columns -->
            @for (col of visibleColumns(); track col.localDate) {
              <div
                class="relative h-full border-r border-[var(--hairline-subtle)] last:border-r-0 z-10"
                [class.bg-[var(--primary)]/[0.02]]="col.isToday"
                [attr.data-testid]="'grid-day-' + col.localDate"
              >
                <!-- Layer 1: Availability Mode B Windows -->
                @for (win of getAvailabilityWindowsForDay(col.dayOfWeek); track win.key) {
                  <div
                    class="absolute inset-x-0.5 rounded-md pointer-events-none z-10 px-1.5 py-0.5 overflow-hidden bg-[var(--primary)]/[0.035] border-l border-[var(--primary)]/25"
                    [style.top.px]="win.topPx"
                    [style.height.px]="win.heightPx"
                    [attr.aria-label]="'Khung rảnh (' + win.timeLabel + ') • Năng lượng ' + win.energyLabel"
                    [attr.title]="'Khung rảnh (' + win.timeLabel + ') • Năng lượng ' + win.energyLabel"
                    data-testid="availability-window-layer"
                  >
                    @if (win.heightPx >= 24) {
                      <span
                        class="inline-block text-[9px] font-medium tracking-wide text-[var(--primary)]/75"
                      >
                        Rảnh &bull; {{ win.energyLabel }}
                      </span>
                    }
                  </div>
                }

                <!-- Layer 2: External Busy Blocks (Google Calendar) -->
                @for (busy of getBusyBlocksForDay(col.localDate); track busy.key) {
                  <div
                    class="ff-hatched-busy !border !border-[var(--hairline)] absolute inset-x-1 rounded-md z-20 px-2 py-1 overflow-hidden pointer-events-auto"
                    [style.top.px]="busy.topPx"
                    [style.height.px]="busy.heightPx"
                    [attr.title]="busy.summary + ' (' + busy.timeRange + ') — ' + busy.sourceLabel"
                    data-testid="external-busy-layer"
                  >
                    <div class="flex items-center gap-1 text-[10.5px] font-medium text-[var(--on-surface-variant)] truncate">
                      <lucide-icon name="calendar-off" [size]="10" class="shrink-0 opacity-75" aria-hidden="true"></lucide-icon>
                      <span class="truncate">{{ busy.summary }}</span>
                    </div>
                    @if (busy.heightPx >= 34) {
                      <div class="ff-tabular text-[9.5px] text-[var(--on-surface-variant)]/75 mt-0.5 truncate">
                        {{ busy.timeRange }} &middot; {{ busy.sourceLabel }}
                      </div>
                    }
                  </div>
                }

                <!-- Layer 3: Scheduled Study Blocks (ZERO pill badges inside blocks) -->
                @for (entry of getPositionedBlocksForDay(col.localDate); track entry.item.block_id) {
                  <button
                    type="button"
                    (click)="selectBlock.emit(entry.item)"
                    data-testid="schedule-grid-block"
                    [attr.aria-label]="buildBlockAriaLabel(entry)"
                    [attr.aria-pressed]="selectedBlockId() === entry.item.block_id"
                    class="group absolute rounded-md border border-l-[2px] px-2 py-1.5 text-left transition-colors duration-150 cursor-pointer overflow-hidden flex flex-col justify-start gap-0.5 z-30 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--primary)]"
                    [style.top.px]="entry.topPx"
                    [style.height.px]="entry.heightPx"
                    [style.left.%]="entry.leftPct"
                    [style.width.%]="entry.widthPct"
                    [style.border-color]="
                      selectedBlockId() === entry.item.block_id
                        ? 'var(--primary)'
                        : 'var(--hairline)'
                    "
                    [style.border-left-color]="entry.accentBorder"
                    [style.background-color]="entry.accentFill"
                    [class.ring-1]="selectedBlockId() === entry.item.block_id"
                    [class.ring-[var(--primary)]]="selectedBlockId() === entry.item.block_id"
                  >
                    <!-- Top Row: Tiny Status Icon/Dot + Geist Mono Time + Protected Icon -->
                    <div class="w-full flex items-center justify-between gap-1 shrink-0">
                      <div class="flex items-center gap-1.5 min-w-0">
                        @if (entry.isCompleted) {
                          <lucide-icon
                            name="check-circle-2"
                            [size]="10"
                            class="text-[var(--primary)] shrink-0"
                            aria-hidden="true"
                          ></lucide-icon>
                        } @else if (entry.isOverdue) {
                          <span class="w-1.5 h-1.5 rounded-full bg-[var(--error)] shrink-0" aria-hidden="true"></span>
                        } @else if (entry.isMvs || entry.isStalled) {
                          <span class="w-1.5 h-1.5 rounded-full bg-[var(--intelligence)] shrink-0" aria-hidden="true"></span>
                        } @else if (entry.isBlocked) {
                          <span class="w-1.5 h-1.5 rounded-full bg-[var(--warning)] shrink-0" aria-hidden="true"></span>
                        } @else {
                          <span class="w-1.5 h-1.5 rounded-full shrink-0" [style.background-color]="entry.accentDot" aria-hidden="true"></span>
                        }
                        <span class="ff-tabular text-[10px] font-medium text-[var(--on-surface-variant)] truncate">
                          {{ entry.timeRange }}
                        </span>
                      </div>

                      @if (entry.item.is_protected) {
                        <lucide-icon
                          name="shield-check"
                          [size]="10"
                          class="text-[var(--primary)] shrink-0 opacity-80"
                          aria-hidden="true"
                          title="Khung giờ được bảo vệ"
                        ></lucide-icon>
                      }
                    </div>

                    <!-- Concise Font-Sans Title -->
                    <div
                      class="font-sans text-[11.5px] font-medium leading-snug text-[var(--on-surface)] w-full shrink-0"
                      [class]="entry.heightPx >= 64 ? 'line-clamp-2' : 'truncate'"
                      [class.line-through]="entry.isCompleted"
                      [class.opacity-70]="entry.isCompleted"
                    >
                      {{ entry.item.task?.title ?? entry.item.roadmap_title }}
                    </div>

                    <!-- Quiet Inline Footer (No Pill Badges) -->
                    @if (entry.heightPx >= 50 || entry.statusLabel) {
                      <div class="mt-auto pt-0.5 w-full flex items-center justify-between gap-1 text-[10px] leading-tight shrink-0">
                        <span class="text-[var(--on-surface-variant)]/80 truncate">
                          {{ entry.item.roadmap_title }}
                        </span>
                        @if (entry.statusLabel) {
                          <span
                            class="font-medium shrink-0"
                            [style.color]="entry.statusColor"
                          >
                            {{ entry.statusLabel }}
                          </span>
                        }
                      </div>
                    }
                  </button>
                }
              </div>
            }

            <!-- Live Current Time Indicator Line (6px dot on axis) -->
            @if (currentTimeIndicator().visible) {
              <div
                class="absolute left-[58px] right-0 z-40 pointer-events-none flex items-center"
                [style.top.px]="currentTimeIndicator().topPx"
                data-testid="live-time-indicator"
              >
                <span
                  class="absolute -left-[52px] px-1 py-0.5 rounded bg-[var(--surface-container-lowest)] text-[var(--primary)] ff-tabular text-[10px] font-semibold leading-none"
                >
                  {{ currentTimeIndicator().timeString }}
                </span>
                <div class="w-1.5 h-1.5 rounded-full bg-[var(--primary)] -ml-[3px] shrink-0"></div>
                <div class="w-full h-[1.5px] bg-[var(--primary)]"></div>
              </div>
            }
          </div>
        </div>
      </div>

      <!-- Quiet Hairline Legend Footer -->
      <footer
        class="border-t border-[var(--hairline-subtle)] bg-[var(--surface-container-lowest)] px-4 py-2 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[11px] text-[var(--on-surface-variant)]"
      >
        @if (availabilityMode() === 'MODE_B') {
          <div class="flex items-center gap-1.5">
            <span class="w-3 h-2.5 rounded-xs bg-[var(--primary)]/10 border-l border-[var(--primary)]/50 inline-block" aria-hidden="true"></span>
            <span>Khung giờ rảnh (Khung giờ cố định)</span>
          </div>
        }
        <div class="flex items-center gap-1.5">
          <span class="w-3 h-2.5 rounded-xs ff-hatched-busy !border-[var(--hairline)] inline-block" aria-hidden="true"></span>
          <span>Lịch bận Google Calendar</span>
        </div>
        <div class="flex items-center gap-1.5">
          <span class="w-1.5 h-1.5 rounded-full bg-[var(--primary)] inline-block" aria-hidden="true"></span>
          <span>Hoàn thành</span>
        </div>
        <div class="flex items-center gap-1.5">
          <span class="w-1.5 h-1.5 rounded-full bg-[var(--on-surface)] inline-block" aria-hidden="true"></span>
          <span>Kế hoạch</span>
        </div>
        <div class="flex items-center gap-1.5">
          <span class="w-1.5 h-1.5 rounded-full bg-[var(--error)] inline-block" aria-hidden="true"></span>
          <span>Quá hạn</span>
        </div>
        <div class="flex items-center gap-1.5">
          <span class="w-1.5 h-1.5 rounded-full bg-[var(--intelligence)] inline-block" aria-hidden="true"></span>
          <span>Phiên ngắn / Đình trệ</span>
        </div>
        <div class="flex items-center gap-1.5">
          <lucide-icon name="shield-check" [size]="11" class="text-[var(--primary)]" aria-hidden="true"></lucide-icon>
          <span>Khung bảo vệ</span>
        </div>
      </footer>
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
  readonly gridHeight = (END_HOUR - START_HOUR) * HOUR_HEIGHT + TOP_OFFSET + BOTTOM_OFFSET;
  readonly hours: readonly number[] = Array.from(
    { length: END_HOUR - START_HOUR + 1 },
    (_, idx) => START_HOUR + idx
  );

  // Timestamp-driven signal updated every 60s for live time ruler
  private readonly currentTimestamp = signal<number>(Date.now());

  constructor() {
    const timer = setInterval(() => {
      this.currentTimestamp.set(Date.now());
    }, 60_000);
    this.destroyRef.onDestroy(() => clearInterval(timer));
  }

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
    return `58px repeat(${count}, minmax(0, 1fr))`;
  });

  readonly currentTimeIndicator = computed<{ visible: boolean; topPx: number; timeString: string }>(() => {
    const hasTodayVisible = this.visibleColumns().some((c) => c.isToday);
    if (!hasTodayVisible) {
      return { visible: false, topPx: 0, timeString: '' };
    }
    const now = new Date(this.currentTimestamp());
    const h = now.getHours();
    const m = now.getMinutes();
    if (h < START_HOUR || h >= END_HOUR) {
      return { visible: false, topPx: 0, timeString: '' };
    }
    const totalMins = (h - START_HOUR) * 60 + m;
    const topPx = TOP_OFFSET + totalMins * PX_PER_MIN;
    const timeString = `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
    return { visible: true, topPx, timeString };
  });

  private readonly windowsByDayOfWeek = computed<Map<number, PositionedAvailabilityWindow[]>>(() => {
    const map = new Map<number, PositionedAvailabilityWindow[]>();
    if (this.availabilityMode() !== 'MODE_B') {
      return map;
    }
    for (const win of this.availabilityWindows()) {
      const startMins = clampMinutesToGrid(parseTimeStringToMinutes(win.start_time));
      const rawEnd = parseTimeStringToMinutes(win.end_time) + (win.end_day_offset || 0) * 1440;
      const endMins = clampMinutesToGrid(rawEnd);
      if (endMins <= startMins) continue;

      const list = map.get(win.day_of_week) ?? [];
      list.push({
        key: `${win.day_of_week}-${win.start_time}-${win.end_time}`,
        topPx: TOP_OFFSET + (startMins - START_HOUR * 60) * PX_PER_MIN,
        heightPx: Math.max(16, (endMins - startMins) * PX_PER_MIN),
        energyLabel: formatEnergyShortVi(win.energy_level),
        timeLabel: `${win.start_time.slice(0, 5)}–${win.end_time.slice(0, 5)}`,
      });
      map.set(win.day_of_week, list);
    }
    return map;
  });

  private readonly busyBlocksByDate = computed<Map<string, PositionedBusyBlock[]>>(() => {
    const map = new Map<string, PositionedBusyBlock[]>();
    for (let i = 0; i < this.externalBusyBlocks().length; i++) {
      const busy = this.externalBusyBlocks()[i];
      const dateKey = extractLocalDateFromIso(busy.start_at);
      const startMins = clampMinutesToGrid(parseIsoToLocalMinutes(busy.start_at));
      const endMins = clampMinutesToGrid(parseIsoToLocalMinutes(busy.end_at));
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
        topPx: TOP_OFFSET + (startMins - START_HOUR * 60) * PX_PER_MIN,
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
      result.set(dateKey, this.layoutOverlappingBlocks(dayItems));
    }
    return result;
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

  formatHour(hour: number): string {
    return `${String(hour).padStart(2, '0')}:00`;
  }

  getCapacityPercent(col: ScheduleDayColumn): number {
    if (!col.capacityMinutes || col.capacityMinutes <= 0) return 0;
    return Math.min(100, Math.round((col.scheduledMinutes / col.capacityMinutes) * 100));
  }

  buildBlockAriaLabel(entry: PositionedStudyBlock): string {
    const title = entry.item.task?.title ?? entry.item.roadmap_title;
    const flags: string[] = [];
    if (entry.isCompleted) flags.push('Đã hoàn thành');
    if (entry.isOverdue) flags.push('Quá hạn');
    if (entry.isBlocked) flags.push('Bị chặn');
    if (entry.isStalled) flags.push('Đình trệ');
    if (entry.item.is_protected) flags.push('Được bảo vệ');
    const suffix = flags.length > 0 ? `. Trạng thái: ${flags.join(', ')}` : '';
    return `${title}, ${entry.timeRange}, lộ trình ${entry.item.roadmap_title}${suffix}`;
  }

  private layoutOverlappingBlocks(dayItems: WeeklyScheduleItemResponse[]): PositionedStudyBlock[] {
    const enriched = dayItems
      .map((item) => {
        const rawStart = parseIsoToLocalMinutes(item.start_time);
        const rawEnd = Math.max(
          rawStart + Math.max(15, item.scheduled_duration_minutes || 30),
          parseIsoToLocalMinutes(item.end_time)
        );
        const startMins = clampMinutesToGrid(rawStart);
        const endMins = Math.max(startMins + 20, clampMinutesToGrid(rawEnd));
        return { item, startMins, endMins };
      })
      .sort((a, b) => a.startMins - b.startMins || b.endMins - a.endMins);

    // Group into overlap clusters so concurrent blocks share horizontal width cleanly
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
        const accent = getRoadmapAccent(item.roadmap_id);
        const isCompleted =
          item.block_status === 'COMPLETED' || item.task?.status === 'COMPLETED';
        const isOverdue = Boolean(item.task?.is_overdue);
        const isBlocked = Boolean(item.task?.is_blocked);
        const isStalled = Boolean(
          item.task?.is_stalled || (item.task?.reschedule_count ?? 0) >= 3
        );
        const isMvs = item.block_type?.toUpperCase() === 'MVS';
        const topPx = TOP_OFFSET + (entry.startMins - START_HOUR * 60) * PX_PER_MIN;
        const heightPx = Math.max(38, (entry.endMins - entry.startMins) * PX_PER_MIN - 2);

        let accentBorder = 'var(--on-surface)';
        let accentFill = 'var(--surface-container-low)';
        let statusLabel: string | null = null;
        let statusColor = 'var(--on-surface-variant)';

        if (isCompleted) {
          accentBorder = 'var(--primary)';
          accentFill = 'color-mix(in srgb, var(--primary) 7%, var(--surface-container-lowest))';
          statusLabel = 'Hoàn thành';
          statusColor = 'var(--primary)';
        } else if (isOverdue) {
          accentBorder = 'var(--error)';
          accentFill = 'color-mix(in srgb, var(--error) 7%, var(--surface-container-lowest))';
          statusLabel = 'Quá hạn';
          statusColor = 'var(--error)';
        } else if (isMvs) {
          accentBorder = 'var(--intelligence)';
          accentFill = 'color-mix(in srgb, var(--intelligence) 8%, var(--surface-container-lowest))';
          statusLabel = 'Phiên ngắn';
          statusColor = 'var(--intelligence)';
        } else if (isBlocked) {
          accentBorder = 'var(--warning)';
          accentFill = 'color-mix(in srgb, var(--warning) 7%, var(--surface-container-lowest))';
          statusLabel = 'Bị chặn';
          statusColor = 'var(--warning)';
        } else if (isStalled) {
          accentBorder = 'var(--intelligence)';
          accentFill = 'color-mix(in srgb, var(--intelligence) 7%, var(--surface-container-lowest))';
          statusLabel = 'Đình trệ';
          statusColor = 'var(--intelligence)';
        }

        positioned.push({
          item,
          topPx,
          heightPx,
          leftPct: horizontalPadPct + colIdx * colWidthPct,
          widthPct: totalCols > 1 ? colWidthPct - 1 : usableWidthPct,
          accentBorder,
          accentFill,
          accentDot: accent.dotColor,
          timeRange: `${formatLocalTime(item.start_time)}–${formatLocalTime(item.end_time)}`,
          isCompleted,
          isOverdue,
          isBlocked,
          isStalled,
          isMvs,
          statusLabel,
          statusColor,
        });
      }
    }

    return positioned;
  }
}

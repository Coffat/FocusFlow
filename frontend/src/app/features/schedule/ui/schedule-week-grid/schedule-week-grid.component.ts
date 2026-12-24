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
} from '../../models/schedule.model';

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
  styleUrl: './schedule-week-grid.component.scss',
  templateUrl: './schedule-week-grid.component.html',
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

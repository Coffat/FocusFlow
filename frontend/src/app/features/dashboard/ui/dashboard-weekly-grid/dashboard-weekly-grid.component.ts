import {
  Component,
  ChangeDetectionStrategy,
  DestroyRef,
  input,
  output,
  computed,
  signal,
  inject,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Plus,
} from 'lucide-angular';
import { DashboardScheduleBlock, DashboardDataState } from '../../models/dashboard.model';
import { ScheduleBlockDetailDialogComponent } from '../dialogs/schedule-block-detail-dialog/schedule-block-detail-dialog.component';

interface DayHeader {
  dayOfWeek: number;
  label: string;
  name: string;
  date: string;
  dayNumber: string;
  isToday: boolean;
}

interface PositionedBlock {
  block: DashboardScheduleBlock;
  top: number;
  height: number;
  leftPct: number;
  widthPct: number;
  /** Block ngắn: hiển thị 1 dòng (tiêu đề + giờ bắt đầu). */
  compact: boolean;
  /** Block dài (>= 120 phút): hiển thị thêm mã lộ trình và số phiên. */
  showMeta: boolean;
  /** Số dòng tiêu đề vừa với chiều cao block. */
  titleLines: 1 | 2;
}

interface VisibleRange {
  startHour: number;
  endHour: number;
}

type BlockType = DashboardScheduleBlock['type'];

const LEGEND_ORDER: BlockType[] = ['live', 'upcoming', 'completed', 'domino_proposal', 'university'];

const HOUR_HEIGHT = 64;
const PX_PER_MIN = HOUR_HEIGHT / 60;
const GRID_PAD = 10;
const MIN_VISIBLE_HOURS = 6;
const DEFAULT_RANGE: VisibleRange = { startHour: 7, endHour: 21 };
const MIN_BLOCK_HEIGHT = 26;
const COMPACT_THRESHOLD = 40;

const TYPE_LABEL: Record<BlockType, string> = {
  live: 'Đang diễn ra',
  completed: 'Đã hoàn thành',
  domino_proposal: 'Đề xuất điều chỉnh lịch',
  upcoming: 'Kế hoạch sắp tới',
  university: 'Lịch cố định / Trường',
};

function getMondayOfWeek(offsetWeeks: number = 0): Date {
  const now = new Date();
  const day = now.getDay();
  const diffToMonday = day === 0 ? -6 : 1 - day;
  const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() + diffToMonday + offsetWeeks * 7);
  monday.setHours(0, 0, 0, 0);
  return monday;
}

function getISOWeekNumber(d: Date): number {
  const date = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  const dayNum = date.getUTCDay() || 7;
  date.setUTCDate(date.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(date.getUTCFullYear(), 0, 1));
  return Math.ceil((((date.getTime() - yearStart.getTime()) / 86400000) + 1) / 7);
}

function formatDayMonth(d: Date): string {
  const dd = d.getDate().toString().padStart(2, '0');
  const mm = (d.getMonth() + 1).toString().padStart(2, '0');
  return `${dd}/${mm}`;
}

function toMinutes(time: string): number {
  const [h, m] = time.split(':').map(Number);
  return (Number.isFinite(h) ? h : 0) * 60 + (Number.isFinite(m) ? m : 0);
}

/** Phút kết thúc an toàn: block lỗi dữ liệu (end <= start) được coi là dài 30 phút. */
function endMinutesOf(block: DashboardScheduleBlock): number {
  const start = toMinutes(block.startTime);
  const end = toMinutes(block.endTime);
  return end > start ? Math.min(end, 24 * 60) : Math.min(start + 30, 24 * 60);
}

@Component({
  selector: 'app-dashboard-weekly-grid',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ScheduleBlockDetailDialogComponent],
  styleUrl: './dashboard-weekly-grid.component.scss',
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ChevronLeft,
        ChevronRight,
        RefreshCw,
        Plus,
      }),
    },
  ],
  templateUrl: './dashboard-weekly-grid.component.html',
})
export class DashboardWeeklyGridComponent {
  private readonly router = inject(Router);

  readonly scheduleBlocks = input<DashboardScheduleBlock[]>([]);
  readonly currentState = input<DashboardDataState>('normal');
  readonly weekOffset = input<number>(0);
  readonly hasDominoShift = input<boolean>(false);
  readonly weekOffsetChange = output<number>();

  readonly selectedBlock = signal<DashboardScheduleBlock | null>(null);

  readonly hourHeight = HOUR_HEIGHT;
  readonly gridPad = GRID_PAD;

  /** Mốc thời gian hiện tại, cập nhật mỗi phút để vạch "bây giờ" di chuyển. */
  private readonly now = signal(new Date());

  constructor() {
    const timer = setInterval(() => this.now.set(new Date()), 60_000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
  }

  openBlockDetail(block: DashboardScheduleBlock): void {
    this.selectedBlock.set(block);
  }

  closeBlockDetail(): void {
    this.selectedBlock.set(null);
  }

  onStartSession(block: DashboardScheduleBlock): void {
    this.selectedBlock.set(null);
    this.router.navigate(['/workspace'], {
      queryParams: block.id ? { taskId: block.id } : undefined,
    });
  }

  readonly isCurrentWeek = computed(() => this.weekOffset() === 0);

  readonly currentTodayLabel = computed(() => {
    const dayLabels = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];
    return dayLabels[this.now().getDay()];
  });

  readonly days = computed<DayHeader[]>(() => {
    const monday = getMondayOfWeek(this.weekOffset());
    const today = this.now();

    const DAY_CONFIGS = [
      { dayOfWeek: 1, label: 'T2', name: 'Thứ Hai' },
      { dayOfWeek: 2, label: 'T3', name: 'Thứ Ba' },
      { dayOfWeek: 3, label: 'T4', name: 'Thứ Tư' },
      { dayOfWeek: 4, label: 'T5', name: 'Thứ Năm' },
      { dayOfWeek: 5, label: 'T6', name: 'Thứ Sáu' },
      { dayOfWeek: 6, label: 'T7', name: 'Thứ Bảy' },
      { dayOfWeek: 7, label: 'CN', name: 'Chủ Nhật' },
    ];

    return DAY_CONFIGS.map((cfg, idx) => {
      const dayDate = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + idx);
      const isToday =
        dayDate.getFullYear() === today.getFullYear() &&
        dayDate.getMonth() === today.getMonth() &&
        dayDate.getDate() === today.getDate();

      return {
        ...cfg,
        date: formatDayMonth(dayDate),
        dayNumber: dayDate.getDate().toString(),
        isToday,
      };
    });
  });

  readonly weekNumber = computed(() => {
    const monday = getMondayOfWeek(this.weekOffset());
    const thursday = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + 3);
    return getISOWeekNumber(thursday);
  });

  readonly weekRange = computed(() => {
    const monday = getMondayOfWeek(this.weekOffset());
    const sunday = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + 6);
    return `${formatDayMonth(monday)} – ${formatDayMonth(sunday)}`;
  });

  readonly weekLabel = computed(() => `Tuần ${this.weekNumber()} (${this.weekRange()})`);

  /** Tổng quan tuần: chỉ đếm buổi học, không tính lịch cố định của trường. */
  readonly weekSummary = computed(() => {
    const study = this.scheduleBlocks().filter((b) => b.type !== 'university');
    const minutes = study.reduce((sum, b) => sum + this.getDurationMinutes(b), 0);
    return {
      sessions: study.length,
      completed: study.filter((b) => b.type === 'completed').length,
      hoursLabel: (minutes / 60).toLocaleString('vi-VN', { maximumFractionDigits: 1 }),
    };
  });

  /**
   * Khung giờ hiển thị co giãn theo dữ liệu thật thay vì cố định 07:00–20:00,
   * để buổi học buổi tối không bị cắt và không phí chỗ cho giờ trống.
   */
  readonly visibleRange = computed<VisibleRange>(() => {
    const blocks = this.scheduleBlocks();
    if (blocks.length === 0) return DEFAULT_RANGE;

    let minStart = Infinity;
    let maxEnd = -Infinity;
    for (const b of blocks) {
      minStart = Math.min(minStart, toMinutes(b.startTime));
      maxEnd = Math.max(maxEnd, endMinutesOf(b));
    }
    if (this.isCurrentWeek()) {
      const n = this.now();
      const nowMin = n.getHours() * 60 + n.getMinutes();
      // Chỉ kéo khung giờ tới "bây giờ" nếu gần dữ liệu, tránh nới quá rộng lúc nửa đêm.
      if (nowMin >= minStart - 180 && nowMin <= maxEnd + 180) {
        minStart = Math.min(minStart, nowMin);
        maxEnd = Math.max(maxEnd, nowMin);
      }
    }

    let startHour = Math.max(0, Math.floor(minStart / 60) - 1);
    let endHour = Math.min(24, Math.ceil(maxEnd / 60) + 1);
    while (endHour - startHour < MIN_VISIBLE_HOURS) {
      if (endHour < 24) endHour++;
      if (endHour - startHour < MIN_VISIBLE_HOURS && startHour > 0) startHour--;
    }
    return { startHour, endHour };
  });

  readonly hours = computed(() => {
    const { startHour, endHour } = this.visibleRange();
    return Array.from({ length: endHour - startHour + 1 }, (_, i) => startHour + i);
  });

  readonly gridHeight = computed(() => {
    const { startHour, endHour } = this.visibleRange();
    return (endHour - startHour) * HOUR_HEIGHT + GRID_PAD * 2;
  });

  readonly nowLine = computed<{ visible: boolean; top: number; label: string }>(() => {
    if (!this.isCurrentWeek()) return { visible: false, top: 0, label: '' };
    const n = this.now();
    const nowMin = n.getHours() * 60 + n.getMinutes();
    const { startHour, endHour } = this.visibleRange();
    if (nowMin < startHour * 60 || nowMin > endHour * 60) return { visible: false, top: 0, label: '' };
    return {
      visible: true,
      top: this.minuteToTop(nowMin),
      label: `${n.getHours().toString().padStart(2, '0')}:${n.getMinutes().toString().padStart(2, '0')}`,
    };
  });

  /** Vị trí từng block theo ngày; các block trùng giờ được chia làn song song thay vì đè lên nhau. */
  private readonly positionedByDay = computed(() => {
    const result = new Map<number, PositionedBlock[]>();
    for (let dow = 1; dow <= 7; dow++) {
      result.set(dow, this.layoutDay(this.sortedBlocksForDay(dow)));
    }
    return result;
  });

  private readonly blocksByDay = computed(() => {
    const map = new Map<number, DashboardScheduleBlock[]>();
    for (const b of this.scheduleBlocks()) {
      const list = map.get(b.dayOfWeek) ?? [];
      list.push(b);
      map.set(b.dayOfWeek, list);
    }
    for (const list of map.values()) {
      list.sort((a, b) => toMinutes(a.startTime) - toMinutes(b.startTime) || endMinutesOf(b) - endMinutesOf(a));
    }
    return map;
  });

  /** Mobile: chỉ hiện ngày có buổi học, luôn giữ ngày hôm nay. */
  readonly agendaDays = computed(() =>
    this.days().filter((d) => d.isToday || (this.blocksByDay().get(d.dayOfWeek)?.length ?? 0) > 0),
  );

  /** Chú thích chỉ gồm các trạng thái có mặt trong tuần, theo thứ tự cố định. */
  readonly legendTypes = computed<BlockType[]>(() => {
    const present = new Set(this.scheduleBlocks().map((b) => b.type));
    return LEGEND_ORDER.filter((t) => present.has(t));
  });

  isNear(a: number, b: number): boolean {
    return Math.abs(a - b) < 12;
  }

  navigateWeek(delta: number): void {
    this.weekOffsetChange.emit(this.weekOffset() + delta);
  }

  resetToCurrentWeek(): void {
    if (this.weekOffset() !== 0) this.weekOffsetChange.emit(0);
  }

  getBlocksForDay(dayOfWeek: number): DashboardScheduleBlock[] {
    return this.scheduleBlocks().filter((b) => b.dayOfWeek === dayOfWeek);
  }

  sortedBlocksForDay(dayOfWeek: number): DashboardScheduleBlock[] {
    return this.blocksByDay().get(dayOfWeek) ?? [];
  }

  positionedForDay(dayOfWeek: number): PositionedBlock[] {
    return this.positionedByDay().get(dayOfWeek) ?? [];
  }

  blockCountForDay(dayOfWeek: number): number {
    return this.sortedBlocksForDay(dayOfWeek).filter((b) => b.type !== 'university').length;
  }

  formatHour(hour: number): string {
    return `${hour.toString().padStart(2, '0')}:00`;
  }

  getDurationMinutes(block: DashboardScheduleBlock): number {
    if (block.durationMinutes && block.durationMinutes > 0) {
      return block.durationMinutes;
    }
    return Math.max(0, endMinutesOf(block) - toMinutes(block.startTime));
  }

  getPomodoroEstimate(block: DashboardScheduleBlock): number {
    if (block.pomodoroCount && block.pomodoroCount > 0) {
      return block.pomodoroCount;
    }
    return Math.max(1, Math.round(this.getDurationMinutes(block) / 30));
  }

  typeLabel(type: BlockType): string {
    return TYPE_LABEL[type] ?? TYPE_LABEL.upcoming;
  }

  blockAriaLabel(block: DashboardScheduleBlock, day: DayHeader): string {
    return `${block.title}, ${day.name} ${day.date}, ${block.startTime} đến ${block.endTime}, ${this.typeLabel(block.type)}`;
  }

  // Một màu nhấn duy nhất (#005234); trạng thái phân biệt bằng độ đậm, không bằng nhiều màu.
  // Màu viền đặt tường minh vì Tailwind v4 mặc định border-color = currentColor.
  cardClass(type: BlockType): string {
    switch (type) {
      case 'live':
        return 'bg-[#005234] border-l-[#003d26] hover:bg-[#00472d]';
      case 'completed':
        return 'bg-neutral-50 border-l-neutral-300 hover:bg-neutral-100';
      case 'domino_proposal':
        return 'bg-amber-50 border-l-amber-500 border-dashed outline-1 outline-dashed -outline-offset-1 outline-amber-300 hover:bg-amber-50';
      case 'university':
        return 'bg-neutral-100 border-l-neutral-400 hover:bg-neutral-200/70';
      case 'upcoming':
      default:
        return 'bg-[#eef3f0] border-l-[#005234] hover:bg-[#e2ebe6]';
    }
  }

  titleClass(type: BlockType): string {
    switch (type) {
      case 'live':
        return 'text-white';
      case 'completed':
        return 'text-neutral-400 line-through decoration-neutral-300';
      case 'domino_proposal':
        return 'text-amber-950';
      case 'university':
        return 'text-neutral-600';
      case 'upcoming':
      default:
        return 'text-neutral-900';
    }
  }

  metaTextClass(type: BlockType): string {
    switch (type) {
      case 'live':
        return 'text-white/70';
      case 'completed':
        return 'text-neutral-400';
      case 'domino_proposal':
        return 'text-[var(--warning)]';
      case 'university':
        return 'text-neutral-500';
      case 'upcoming':
      default:
        return 'text-neutral-500';
    }
  }

  legendSwatchClass(type: BlockType): string {
    switch (type) {
      case 'live':
        return 'bg-[#005234] w-1.5';
      case 'completed':
        return 'bg-neutral-300';
      case 'domino_proposal':
        return 'bg-amber-500';
      case 'university':
        return 'bg-neutral-400';
      case 'upcoming':
      default:
        return 'bg-[#005234]';
    }
  }

  private minuteToTop(minute: number): number {
    return GRID_PAD + (minute - this.visibleRange().startHour * 60) * PX_PER_MIN;
  }

  private layoutDay(blocks: DashboardScheduleBlock[]): PositionedBlock[] {
    const positioned: PositionedBlock[] = [];
    let cluster: { block: DashboardScheduleBlock; lane: number; start: number; end: number }[] = [];
    let laneEnds: number[] = [];
    let clusterEnd = -1;

    const flush = (): void => {
      const lanes = Math.max(1, laneEnds.length);
      for (const item of cluster) {
        const rawHeight = (item.end - item.start) * PX_PER_MIN - 2;
        const height = Math.max(MIN_BLOCK_HEIGHT, rawHeight);
        positioned.push({
          block: item.block,
          top: this.minuteToTop(item.start) + 1,
          height,
          // Xếp lớp so le: làn sau đè một phần lên làn trước để tiêu đề không bị bóp quá hẹp.
          leftPct: (item.lane / lanes) * 100,
          widthPct: lanes === 1 ? 100 : Math.min(100 - (item.lane / lanes) * 100, (100 / lanes) * 1.7),
          compact: height < COMPACT_THRESHOLD,
          titleLines: height < 62 ? 1 : 2,
          showMeta: height >= 100 && this.getDurationMinutes(item.block) >= 120,
        });
      }
      cluster = [];
      laneEnds = [];
      clusterEnd = -1;
    };

    for (const block of blocks) {
      const start = toMinutes(block.startTime);
      // Chiều cao tối thiểu cũng chiếm chỗ, nên tính vào phát hiện chồng lấn.
      const end = Math.max(endMinutesOf(block), start + MIN_BLOCK_HEIGHT / PX_PER_MIN);
      if (cluster.length > 0 && start >= clusterEnd) flush();

      let lane = laneEnds.findIndex((laneEnd) => laneEnd <= start);
      if (lane === -1) {
        lane = laneEnds.length;
        laneEnds.push(end);
      } else {
        laneEnds[lane] = end;
      }
      cluster.push({ block, lane, start, end: endMinutesOf(block) });
      clusterEnd = Math.max(clusterEnd, end);
    }
    if (cluster.length > 0) flush();
    return positioned;
  }
}

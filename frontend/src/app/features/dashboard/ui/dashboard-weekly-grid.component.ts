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
import { DashboardScheduleBlock, DashboardDataState } from '../models/dashboard.model';
import { ScheduleBlockDetailDialogComponent } from './schedule-block-detail-dialog.component';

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
  styles: [':host { display: block; width: 100%; }'],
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
  template: `
    <section
      class="bg-white border border-neutral-200/80 rounded-2xl overflow-hidden shadow-xs"
      aria-labelledby="weekly-grid-title"
    >
      <!-- ============ Header ============ -->
      <header class="px-5 sm:px-6 pt-5 pb-4 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div class="min-w-0">
          <h2 id="weekly-grid-title" class="text-xl font-semibold text-neutral-900 leading-tight" [attr.aria-label]="weekLabel()">
            Lịch tuần
          </h2>
          <p class="mt-1 text-[13px] text-neutral-500">
            Tuần {{ weekNumber() }} · {{ weekRange() }}
            @if (weekSummary().sessions > 0) {
              <span class="text-neutral-300 mx-1" aria-hidden="true">/</span>
              {{ weekSummary().sessions }} buổi, {{ weekSummary().hoursLabel }} giờ
              @if (weekSummary().completed > 0) {
                ({{ weekSummary().completed }} xong)
              }
            }
          </p>
          @if (hasDominoShift()) {
            <p class="mt-1 text-[13px] text-[var(--warning)]">
              Lịch đã tự động điều chỉnh — các buổi viền nét đứt đang chờ bạn xác nhận.
            </p>
          }
        </div>

        <div class="flex flex-wrap items-center gap-1">
          <button
            type="button"
            (click)="navigateWeek(-1)"
            class="w-8 h-8 inline-flex items-center justify-center rounded-md text-neutral-500 hover:text-neutral-900 hover:bg-neutral-100 transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-[#005234]"
            aria-label="Tuần trước"
            title="Tuần trước"
          >
            <lucide-icon name="chevron-left" [size]="16" aria-hidden="true"></lucide-icon>
          </button>
          <button
            type="button"
            (click)="resetToCurrentWeek()"
            [disabled]="isCurrentWeek()"
            class="h-8 px-2.5 rounded-md text-[13px] font-medium whitespace-nowrap text-neutral-700 hover:bg-neutral-100 disabled:text-neutral-400 disabled:hover:bg-transparent disabled:cursor-default transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-[#005234]"
            [title]="'Về tuần hiện tại — hôm nay ' + currentTodayLabel()"
          >
            Hôm nay
          </button>
          <button
            type="button"
            (click)="navigateWeek(1)"
            class="w-8 h-8 inline-flex items-center justify-center rounded-md text-neutral-500 hover:text-neutral-900 hover:bg-neutral-100 transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-[#005234]"
            aria-label="Tuần sau"
            title="Tuần sau"
          >
            <lucide-icon name="chevron-right" [size]="16" aria-hidden="true"></lucide-icon>
          </button>

          <span class="hidden sm:block w-px h-5 bg-neutral-200 mx-2" aria-hidden="true"></span>

          <a
            routerLink="/settings"
            class="h-8 px-2.5 inline-flex items-center gap-1.5 rounded-md text-[13px] font-medium text-neutral-700 hover:bg-neutral-100 transition-colors no-underline whitespace-nowrap"
            aria-label="Đồng bộ lịch ngoài"
            title="Đồng bộ lịch ngoài"
          >
            <lucide-icon name="refresh-cw" [size]="14" class="text-neutral-500" aria-hidden="true"></lucide-icon>
            <span class="hidden sm:inline">Đồng bộ lịch ngoài</span>
          </a>
          <a
            routerLink="/schedule"
            class="h-8 px-3 inline-flex items-center gap-1.5 rounded-md bg-[var(--primary)] text-[var(--on-primary)] text-[13px] font-medium hover:bg-[var(--primary-container)] transition-colors no-underline whitespace-nowrap"
          >
            <lucide-icon name="plus" [size]="16" aria-hidden="true"></lucide-icon>
            Thêm slot học
          </a>
        </div>
      </header>

      <!-- ============ State: Unscheduled ============ -->
      @if (currentState() === 'unscheduled') {
        <div class="border-t border-neutral-100 px-6 py-8 text-center max-w-md mx-auto">
          <h3 class="text-lg font-semibold text-neutral-900">Chưa có buổi học nào được lên lịch</h3>
          <p class="mt-2 text-sm text-neutral-500 leading-relaxed">
            Lộ trình đã có các chặng mốc nhưng chưa có thời gian biểu. Để AI xếp các phiên học theo quỹ giờ rảnh của bạn.
          </p>
          <div class="mt-6 flex flex-wrap items-center justify-center gap-2">
            <a
              routerLink="/roadmaps"
              class="h-9 px-4 inline-flex items-center rounded-md bg-[var(--primary)] text-[var(--on-primary)] text-[13px] font-medium hover:bg-[var(--primary-container)] transition-colors no-underline"
            >
              Tự động xếp lịch với AI
            </a>
            <a
              routerLink="/availability"
              class="h-9 px-4 inline-flex items-center rounded-md text-[13px] font-medium text-neutral-700 hover:bg-neutral-100 transition-colors no-underline"
            >
              Cấu hình giờ rảnh
            </a>
          </div>
        </div>
      }

      <!-- ============ State: Empty Week ============ -->
      @else if (currentState() === 'empty-week' || (currentState() === 'normal' && scheduleBlocks().length === 0)) {
        <div class="border-t border-neutral-100 px-6 py-8 text-center max-w-md mx-auto">
          <h3 class="text-lg font-semibold text-neutral-900">Tuần này chưa có lịch học</h3>
          <p class="mt-2 text-sm text-neutral-500 leading-relaxed">
            Không có buổi học nào trong tuần {{ weekNumber() }}.
          </p>
          <div class="mt-6 flex flex-wrap items-center justify-center gap-2">
            <a
              routerLink="/schedule"
              class="h-9 px-4 inline-flex items-center rounded-md bg-[var(--primary)] text-[var(--on-primary)] text-[13px] font-medium hover:bg-[var(--primary-container)] transition-colors no-underline"
            >
              Xếp lịch tuần này
            </a>
            @if (!isCurrentWeek()) {
              <button
                type="button"
                (click)="resetToCurrentWeek()"
                class="h-9 px-4 inline-flex items-center rounded-md text-[13px] font-medium text-neutral-700 hover:bg-neutral-100 transition-colors cursor-pointer"
              >
                Quay về tuần hiện tại
              </button>
            }
          </div>
        </div>
      }

      <!-- ============ Normal ============ -->
      @else {
        <!-- Desktop / tablet: time grid -->
        <div class="hidden md:block overflow-x-auto border-t border-neutral-200/80">
          <div class="min-w-[720px]">
            <div class="grid grid-cols-[52px_repeat(7,minmax(0,1fr))] border-b border-neutral-200/80">
              <div></div>
              @for (day of days(); track day.dayOfWeek) {
                <div
                  class="px-3 pt-2.5 pb-2 flex items-baseline gap-1.5 border-l border-neutral-100 border-t-2"
                  [class]="day.isToday ? 'border-t-[#005234]' : 'border-t-transparent'"
                  [attr.aria-current]="day.isToday ? 'date' : null"
                  [title]="day.name + ', ' + day.date"
                >
                  <span class="text-xs" [class]="day.isToday ? 'text-[#005234] font-medium' : 'text-neutral-500'">{{ day.label }}</span>
                  <span class="text-lg leading-none tabular-nums" [class]="day.isToday ? 'text-[#005234] font-semibold' : 'text-neutral-800'">{{ day.dayNumber }}</span>
                </div>
              }
            </div>

            <div class="max-h-[600px] overflow-y-auto">
              <div class="relative grid grid-cols-[52px_repeat(7,minmax(0,1fr))]" [style.height.px]="gridHeight()">
                <!-- Hour lines -->
                <div class="absolute inset-0 pointer-events-none" aria-hidden="true">
                  @for (h of hours(); track h; let i = $index) {
                    <div class="absolute left-[52px] right-0 border-t border-neutral-100" [style.top.px]="gridPad + i * hourHeight"></div>
                  }
                </div>

                <!-- Hour labels -->
                <div class="relative" aria-hidden="true">
                  @for (h of hours(); track h; let i = $index) {
                    @if (!(nowLine().visible && isNear(nowLine().top, gridPad + i * hourHeight))) {
                      <span
                        class="absolute right-2.5 -translate-y-1/2 tabular-nums text-[10px] text-neutral-400 select-none"
                        [style.top.px]="gridPad + i * hourHeight"
                      >
                        {{ formatHour(h) }}
                      </span>
                    }
                  }
                  @if (nowLine().visible) {
                    <span
                      class="absolute right-2.5 -translate-y-1/2 tabular-nums text-[10px] font-medium text-[#c2410c]"
                      [style.top.px]="nowLine().top"
                    >
                      {{ nowLine().label }}
                    </span>
                  }
                </div>

                <!-- Day columns -->
                @for (day of days(); track day.dayOfWeek) {
                  <div class="relative h-full border-l border-neutral-100">
                    <div class="absolute inset-y-0 left-1 right-1">
                      @for (pb of positionedForDay(day.dayOfWeek); track pb.block.id) {
                        <button
                          type="button"
                          class="absolute overflow-hidden rounded-[5px] border-l-2 text-left ring-1 ring-white transition-colors cursor-pointer focus-visible:z-20 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[#005234]"
                          [class]="cardClass(pb.block.type)"
                          [style.top.px]="pb.top"
                          [style.height.px]="pb.height"
                          [style.left]="'calc(' + pb.leftPct + '% + 1px)'"
                          [style.width]="'calc(' + pb.widthPct + '% - 2px)'"
                          [attr.aria-label]="blockAriaLabel(pb.block, day)"
                          [title]="pb.block.title + ' · ' + pb.block.startTime + '–' + pb.block.endTime + ' · ' + typeLabel(pb.block.type)"
                          (click)="openBlockDetail(pb.block)"
                        >
                          @if (pb.compact) {
                            <span class="flex items-center gap-1.5 h-full px-2 min-w-0">
                              <span class="text-[11px] font-medium truncate min-w-0 flex-1" [class]="titleClass(pb.block.type)">{{ pb.block.title }}</span>
                            </span>
                          } @else {
                            <span class="flex flex-col h-full px-2 py-1.5 gap-0.5 min-w-0">
                              <span
                                class="text-xs font-medium leading-snug"
                                [class]="titleClass(pb.block.type)"
                                [class.line-clamp-1]="pb.titleLines === 1"
                                [class.line-clamp-2]="pb.titleLines === 2"
                              >{{ pb.block.title }}</span>
                              <span class="tabular-nums text-[10px] truncate whitespace-nowrap" [class]="metaTextClass(pb.block.type)">{{ pb.block.startTime }} – {{ pb.block.endTime }}</span>
                              @if (pb.showMeta) {
                                <span class="mt-auto tabular-nums text-[10px] truncate" [class]="metaTextClass(pb.block.type)">
                                  @if (pb.block.code) {
                                    {{ pb.block.code }} ·
                                  }
                                  {{ getPomodoroEstimate(pb.block) }} phiên
                                </span>
                              }
                            </span>
                          }
                        </button>
                      }
                    </div>

                    @if (day.isToday && nowLine().visible) {
                      <div class="absolute -left-px right-0 z-30 pointer-events-none" [style.top.px]="nowLine().top" aria-hidden="true">
                        <div class="relative h-px bg-[#c2410c]">
                          <span class="absolute -left-[3px] -top-[2.5px] w-1.5 h-1.5 rounded-full bg-[#c2410c]"></span>
                        </div>
                      </div>
                    }
                  </div>
                }
              </div>
            </div>
          </div>
        </div>

        <!-- Mobile: agenda list -->
        <ol class="md:hidden border-t border-neutral-200/80 divide-y divide-neutral-100" aria-label="Lịch học theo ngày">
          @for (day of agendaDays(); track day.dayOfWeek) {
            <li class="px-5 py-3.5 flex gap-4">
              <div class="w-8 shrink-0 pt-1 text-center" [attr.aria-current]="day.isToday ? 'date' : null">
                <div class="text-[11px]" [class]="day.isToday ? 'text-[#005234] font-medium' : 'text-neutral-500'">{{ day.label }}</div>
                <div class="text-lg leading-tight tabular-nums" [class]="day.isToday ? 'text-[#005234] font-semibold' : 'text-neutral-800'">{{ day.dayNumber }}</div>
              </div>
              <div class="flex-1 min-w-0 flex flex-col gap-1.5">
                @for (block of sortedBlocksForDay(day.dayOfWeek); track block.id) {
                  <button
                    type="button"
                    class="w-full rounded-[5px] border-l-2 text-left px-3 py-2 cursor-pointer transition-colors focus-visible:outline-2 focus-visible:outline-[#005234]"
                    [class]="cardClass(block.type)"
                    [attr.aria-label]="blockAriaLabel(block, day)"
                    (click)="openBlockDetail(block)"
                  >
                    <span class="block text-sm font-medium leading-snug line-clamp-2" [class]="titleClass(block.type)">{{ block.title }}</span>
                    <span class="mt-0.5 block tabular-nums text-[11px]" [class]="metaTextClass(block.type)">
                      {{ block.startTime }} – {{ block.endTime }}
                      @if (block.type !== 'upcoming') {
                        <span class="font-sans"> · {{ typeLabel(block.type) }}</span>
                      }
                    </span>
                  </button>
                } @empty {
                  <p class="text-[13px] text-neutral-400 py-1.5">Không có buổi học</p>
                }
              </div>
            </li>
          }
        </ol>

        <!-- Legend: chỉ hiện các trạng thái thực sự có trong tuần -->
        @if (legendTypes().length > 1) {
          <footer class="border-t border-neutral-100 px-5 sm:px-6 py-2.5 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-neutral-500">
            @for (t of legendTypes(); track t) {
              <span class="inline-flex items-center gap-2">
                <span class="w-0.5 h-3 rounded-full" [class]="legendSwatchClass(t)" aria-hidden="true"></span>
                {{ typeLabel(t) }}
              </span>
            }
          </footer>
        }
      }
    </section>
    <!-- Schedule Block Detail Dialog -->
    <app-schedule-block-detail-dialog
      [open]="selectedBlock() !== null"
      [block]="selectedBlock()"
      (closeDialog)="closeBlockDetail()"
      (startSession)="onStartSession($event)"
    />
  `,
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

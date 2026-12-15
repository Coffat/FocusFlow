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
  Check,
  Zap,
  Clock,
  GraduationCap,
  Timer,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Plus,
  CalendarDays,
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
        Check,
        Zap,
        Clock,
        GraduationCap,
        Timer,
        ChevronLeft,
        ChevronRight,
        RefreshCw,
        Plus,
        CalendarDays,
      }),
    },
  ],
  template: `
    <section
      class="bg-white border border-neutral-200 rounded-2xl overflow-hidden shadow-xs"
      aria-labelledby="weekly-grid-title"
    >
      <!-- ============ Toolbar ============ -->
      <header class="px-4 sm:px-5 py-4 border-b border-neutral-200 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div class="flex items-center gap-3 min-w-0">
          <div class="flex items-center rounded-xl border border-neutral-200 bg-white p-0.5 shrink-0">
            <button
              type="button"
              (click)="navigateWeek(-1)"
              class="w-8 h-8 inline-flex items-center justify-center rounded-lg text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900 transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-emerald-600"
              aria-label="Tuần trước"
              title="Tuần trước"
            >
              <lucide-icon name="chevron-left" [size]="16" aria-hidden="true"></lucide-icon>
            </button>
            <button
              type="button"
              (click)="resetToCurrentWeek()"
              class="h-8 px-3 rounded-lg text-xs font-semibold transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-emerald-600"
              [class]="isCurrentWeek() ? 'text-emerald-800 bg-emerald-50' : 'text-neutral-700 hover:bg-neutral-100'"
              [attr.aria-pressed]="isCurrentWeek()"
              [title]="'Về tuần hiện tại — hôm nay ' + currentTodayLabel()"
            >
              Hôm nay
            </button>
            <button
              type="button"
              (click)="navigateWeek(1)"
              class="w-8 h-8 inline-flex items-center justify-center rounded-lg text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900 transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-emerald-600"
              aria-label="Tuần sau"
              title="Tuần sau"
            >
              <lucide-icon name="chevron-right" [size]="16" aria-hidden="true"></lucide-icon>
            </button>
          </div>

          <div class="min-w-0">
            <h2 id="weekly-grid-title" class="font-sans text-sm font-bold text-neutral-900 leading-tight" [attr.aria-label]="weekLabel()">
              Tuần {{ weekNumber() }}
              <span class="font-medium text-neutral-500 whitespace-nowrap">· {{ weekRange() }}</span>
            </h2>
            <p class="text-xs text-neutral-500 mt-0.5 truncate">
              @if (weekSummary().sessions > 0) {
                {{ weekSummary().sessions }} buổi học · {{ weekSummary().hoursLabel }} giờ
                @if (weekSummary().completed > 0) {
                  · {{ weekSummary().completed }} đã hoàn thành
                }
              } @else {
                Chưa có buổi học trong tuần
              }
            </p>
          </div>

          @if (hasDominoShift()) {
            <span class="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-800 border border-amber-200 shrink-0">
              <lucide-icon name="zap" [size]="12" aria-hidden="true"></lucide-icon>
              Lịch đã tự động điều chỉnh
            </span>
          }
        </div>

        <div class="flex items-center gap-2">
          @if (hasDominoShift()) {
            <span class="sm:hidden inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-800 border border-amber-200 mr-auto whitespace-nowrap">
              <lucide-icon name="zap" [size]="12" aria-hidden="true"></lucide-icon>
              Đã điều chỉnh
            </span>
          }
          <a
            routerLink="/settings"
            class="inline-flex items-center gap-1.5 h-9 px-3 sm:px-3.5 rounded-xl border border-neutral-200 bg-white text-xs font-medium text-neutral-700 hover:bg-neutral-50 transition-colors no-underline whitespace-nowrap"
            aria-label="Đồng bộ lịch ngoài"
            title="Đồng bộ lịch ngoài"
          >
            <lucide-icon name="refresh-cw" [size]="14" class="text-emerald-700" aria-hidden="true"></lucide-icon>
            <span class="hidden sm:inline">Đồng bộ lịch ngoài</span>
          </a>
          <a
            routerLink="/schedule"
            class="inline-flex items-center gap-1.5 h-9 px-3.5 rounded-xl bg-[#005234] text-white text-xs font-semibold hover:bg-[#246B4A] transition-colors shadow-xs no-underline whitespace-nowrap"
          >
            <lucide-icon name="plus" [size]="14" aria-hidden="true"></lucide-icon>
            <span>Thêm slot học</span>
          </a>
        </div>
      </header>

      <!-- ============ State: Unscheduled ============ -->
      @if (currentState() === 'unscheduled') {
        <div class="p-10 sm:p-12 text-center flex flex-col items-center justify-center max-w-lg mx-auto">
          <div class="w-14 h-14 rounded-2xl bg-amber-50 text-amber-700 border border-amber-200 flex items-center justify-center mb-4">
            <span class="material-symbols-outlined text-3xl" aria-hidden="true">event_upcoming</span>
          </div>
          <h3 class="text-lg font-bold text-neutral-900 mb-2 font-serif">
            Chưa có buổi học nào được lên lịch
          </h3>
          <p class="text-sm text-neutral-500 leading-relaxed mb-6">
            Lộ trình học tập của bạn đã có các chặng mốc kiến thức nhưng chưa có thời gian biểu chi tiết. Hãy để AI xếp các phiên học theo quỹ giờ rảnh của bạn.
          </p>
          <div class="flex flex-wrap items-center justify-center gap-3">
            <a
              routerLink="/roadmaps"
              class="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-[#005234] text-white text-xs font-semibold hover:bg-[#246B4A] transition-colors shadow-xs no-underline"
            >
              <span class="material-symbols-outlined text-[16px]" aria-hidden="true">auto_schedule</span>
              Tự động xếp lịch với AI
            </a>
            <a
              routerLink="/availability"
              class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-neutral-200 bg-white text-xs font-medium text-neutral-700 hover:bg-neutral-50 transition-colors no-underline"
            >
              <span class="material-symbols-outlined text-[16px]" aria-hidden="true">tune</span>
              Cấu hình giờ rảnh
            </a>
          </div>
        </div>
      }

      <!-- ============ State: Empty Week ============ -->
      @else if (currentState() === 'empty-week' || (currentState() === 'normal' && scheduleBlocks().length === 0)) {
        <div class="p-10 sm:p-12 text-center flex flex-col items-center justify-center max-w-lg mx-auto">
          <div class="w-14 h-14 rounded-2xl bg-neutral-50 text-neutral-600 border border-neutral-200 flex items-center justify-center mb-4">
            <lucide-icon name="calendar-days" [size]="26" aria-hidden="true"></lucide-icon>
          </div>
          <h3 class="text-lg font-bold text-neutral-900 mb-2 font-serif">
            Tuần này chưa có lịch học
          </h3>
          <p class="text-sm text-neutral-500 leading-relaxed mb-6">
            Không có buổi học nào trong tuần {{ weekNumber() }}. Bạn có thể tạo slot học mới hoặc quay về tuần hiện tại.
          </p>
          <div class="flex flex-wrap items-center justify-center gap-3">
            <a
              routerLink="/schedule"
              class="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-[#005234] text-white text-xs font-semibold hover:bg-[#246B4A] transition-colors shadow-xs no-underline"
            >
              <span class="material-symbols-outlined text-[16px]" aria-hidden="true">calendar_month</span>
              Xếp lịch tuần này
            </a>
            @if (!isCurrentWeek()) {
              <button
                type="button"
                (click)="resetToCurrentWeek()"
                class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-neutral-200 bg-white text-xs font-medium text-neutral-700 hover:bg-neutral-50 transition-colors cursor-pointer"
              >
                <span class="material-symbols-outlined text-[16px]" aria-hidden="true">today</span>
                Quay về tuần hiện tại
              </button>
            }
          </div>
        </div>
      }

      <!-- ============ Normal ============ -->
      @else {
        <!-- Desktop / tablet: time grid -->
        <div class="hidden md:block overflow-x-auto">
          <div class="min-w-[720px]">
            <!-- Day headers -->
            <div class="grid grid-cols-[56px_repeat(7,minmax(0,1fr))] border-b border-neutral-200">
              <div class="flex items-end justify-end pr-2 pb-2 text-[10px] font-medium text-neutral-400 select-none">
                GMT+7
              </div>
              @for (day of days(); track day.dayOfWeek) {
                <div
                  class="py-2.5 flex flex-col items-center gap-1 border-l border-neutral-100"
                  [class.bg-emerald-50]="day.isToday"
                  [attr.aria-current]="day.isToday ? 'date' : null"
                >
                  <span
                    class="text-[11px] font-semibold uppercase tracking-wide"
                    [class]="day.isToday ? 'text-emerald-800' : 'text-neutral-500'"
                  >
                    {{ day.label }}
                  </span>
                  <span
                    class="w-8 h-8 inline-flex items-center justify-center rounded-full text-base font-bold leading-none"
                    [class]="day.isToday ? 'bg-[#005234] text-white' : 'text-neutral-900'"
                    [title]="day.name + ', ' + day.date"
                  >
                    {{ day.dayNumber }}
                  </span>
                  <span class="text-[10px] h-3 leading-3" [class]="day.isToday ? 'text-emerald-700 font-medium' : 'text-neutral-400'">
                    @if (blockCountForDay(day.dayOfWeek) > 0) {
                      {{ blockCountForDay(day.dayOfWeek) }} buổi
                    }
                  </span>
                </div>
              }
            </div>

            <!-- Time grid body -->
            <div class="max-h-[600px] overflow-y-auto">
              <div class="relative grid grid-cols-[56px_repeat(7,minmax(0,1fr))]" [style.height.px]="gridHeight()">
                <!-- Hour lines -->
                <div class="absolute inset-0 pointer-events-none" aria-hidden="true">
                  @for (h of hours(); track h; let i = $index; let last = $last) {
                    <div class="absolute left-[56px] right-0 border-t border-neutral-200/80" [style.top.px]="gridPad + i * hourHeight"></div>
                    @if (!last) {
                      <div class="absolute left-[56px] right-0 border-t border-dashed border-neutral-100" [style.top.px]="gridPad + i * hourHeight + hourHeight / 2"></div>
                    }
                  }
                </div>

                <!-- Hour labels gutter -->
                <div class="relative" aria-hidden="true">
                  @for (h of hours(); track h; let i = $index) {
                    <span
                      class="absolute right-2 -translate-y-1/2 text-[11px] tabular-nums text-neutral-400 select-none"
                      [style.top.px]="gridPad + i * hourHeight"
                    >
                      {{ formatHour(h) }}
                    </span>
                  }
                  @if (nowLine().visible) {
                    <span
                      class="absolute right-1 -translate-y-1/2 px-1 rounded bg-rose-500 text-white text-[10px] font-semibold tabular-nums"
                      [style.top.px]="nowLine().top"
                    >
                      {{ nowLine().label }}
                    </span>
                  }
                </div>

                <!-- Day columns -->
                @for (day of days(); track day.dayOfWeek) {
                  <div class="relative h-full border-l border-neutral-100" [class.bg-emerald-50/40]="day.isToday">
                    <div class="absolute inset-y-0 left-1 right-1">
                      @for (pb of positionedForDay(day.dayOfWeek); track pb.block.id) {
                        <button
                          type="button"
                          class="group absolute overflow-hidden rounded-lg border text-left transition-shadow duration-150 cursor-pointer hover:shadow-md hover:z-20 focus-visible:z-20 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-emerald-600"
                          [class]="cardClass(pb.block.type)"
                          [style.top.px]="pb.top"
                          [style.height.px]="pb.height"
                          [style.left]="'calc(' + pb.leftPct + '% + 1px)'"
                          [style.width]="'calc(' + pb.widthPct + '% - 2px)'"
                          [attr.aria-label]="blockAriaLabel(pb.block, day)"
                          [title]="pb.block.title + ' • ' + pb.block.startTime + ' – ' + pb.block.endTime"
                          (click)="openBlockDetail(pb.block)"
                        >
                          <span class="absolute left-0 inset-y-0 w-[3px]" [class]="accentClass(pb.block.type)" aria-hidden="true"></span>

                          @if (pb.compact) {
                            <span class="flex items-center gap-1.5 h-full pl-2.5 pr-1.5 min-w-0">
                              <span class="text-[11px] font-semibold truncate min-w-0 flex-1">{{ pb.block.title }}</span>
                              <span class="text-[10px] tabular-nums shrink-0" [class]="metaTextClass(pb.block.type)">{{ pb.block.startTime }}</span>
                            </span>
                          } @else {
                            <span class="flex flex-col h-full pl-2.5 pr-2 py-1 gap-0.5 min-w-0">
                              <span class="flex items-start gap-1 min-w-0">
                                <span class="text-xs font-semibold leading-snug flex-1 min-w-0" [class.line-clamp-1]="pb.titleLines === 1" [class.line-clamp-2]="pb.titleLines === 2">{{ pb.block.title }}</span>
                                <span class="shrink-0 mt-0.5" aria-hidden="true">
                                  @switch (pb.block.type) {
                                    @case ('live') {
                                      <span class="block w-2 h-2 rounded-full bg-white ring-2 ring-white/40 animate-pulse"></span>
                                    }
                                    @case ('completed') {
                                      <lucide-icon name="check" [size]="12" class="text-emerald-600" [strokeWidth]="3"></lucide-icon>
                                    }
                                    @case ('domino_proposal') {
                                      <lucide-icon name="zap" [size]="12" class="text-amber-600"></lucide-icon>
                                    }
                                    @case ('university') {
                                      <lucide-icon name="graduation-cap" [size]="12" class="text-slate-500"></lucide-icon>
                                    }
                                  }
                                </span>
                              </span>
                              <span class="text-[11px] tabular-nums truncate whitespace-nowrap" [class]="metaTextClass(pb.block.type)">
                                {{ pb.block.startTime }} – {{ pb.block.endTime }}
                              </span>
                              @if (pb.showMeta) {
                                <span class="mt-auto flex items-center gap-1.5 text-[10px] min-w-0" [class]="metaTextClass(pb.block.type)">
                                  @if (pb.block.code) {
                                    <span class="truncate px-1 py-px rounded bg-black/5 font-semibold" [title]="pb.block.code">{{ pb.block.code }}</span>
                                  }
                                  <span class="inline-flex items-center gap-0.5 shrink-0">
                                    <lucide-icon name="timer" [size]="11" aria-hidden="true"></lucide-icon>
                                    {{ getPomodoroEstimate(pb.block) }} phiên
                                  </span>
                                </span>
                              }
                            </span>
                          }
                        </button>
                      }
                    </div>

                    @if (day.isToday && nowLine().visible) {
                      <div class="absolute left-0 right-0 z-30 pointer-events-none" [style.top.px]="nowLine().top" aria-hidden="true">
                        <div class="relative h-0.5 bg-rose-500">
                          <span class="absolute -left-1 -top-[3px] w-2 h-2 rounded-full bg-rose-500"></span>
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
        <ol class="md:hidden divide-y divide-neutral-100" aria-label="Lịch học theo ngày">
          @for (day of agendaDays(); track day.dayOfWeek) {
            <li class="px-4 py-3 flex gap-3">
              <div class="w-10 shrink-0 flex flex-col items-center pt-0.5" [attr.aria-current]="day.isToday ? 'date' : null">
                <span class="text-[11px] font-semibold uppercase" [class]="day.isToday ? 'text-emerald-800' : 'text-neutral-500'">{{ day.label }}</span>
                <span
                  class="w-8 h-8 mt-0.5 inline-flex items-center justify-center rounded-full text-base font-bold"
                  [class]="day.isToday ? 'bg-[#005234] text-white' : 'text-neutral-900'"
                >
                  {{ day.dayNumber }}
                </span>
              </div>
              <div class="flex-1 min-w-0 flex flex-col gap-2">
                @for (block of sortedBlocksForDay(day.dayOfWeek); track block.id) {
                  <button
                    type="button"
                    class="relative w-full overflow-hidden rounded-lg border text-left pl-3.5 pr-3 py-2 cursor-pointer focus-visible:outline-2 focus-visible:outline-emerald-600"
                    [class]="cardClass(block.type)"
                    [attr.aria-label]="blockAriaLabel(block, day)"
                    (click)="openBlockDetail(block)"
                  >
                    <span class="absolute left-0 inset-y-0 w-[3px]" [class]="accentClass(block.type)" aria-hidden="true"></span>
                    <span class="block text-sm font-semibold leading-snug line-clamp-2">{{ block.title }}</span>
                    <span class="mt-0.5 flex items-center gap-2 text-xs tabular-nums" [class]="metaTextClass(block.type)">
                      {{ block.startTime }} – {{ block.endTime }}
                      <span aria-hidden="true">·</span>
                      <span class="truncate">{{ typeLabel(block.type) }}</span>
                    </span>
                  </button>
                } @empty {
                  <p class="text-xs text-neutral-400 py-2">Không có buổi học</p>
                }
              </div>
            </li>
          }
        </ol>

        <!-- Legend -->
        <footer class="border-t border-neutral-200 bg-neutral-50/60 px-4 sm:px-5 py-2.5 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-neutral-600">
          @for (t of legendTypes; track t) {
            <span class="inline-flex items-center gap-1.5">
              <span class="w-3 h-3 rounded-[4px] border" [class]="legendSwatchClass(t)" aria-hidden="true"></span>
              {{ typeLabel(t) }}
            </span>
          }
        </footer>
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
  readonly legendTypes: BlockType[] = ['live', 'upcoming', 'completed', 'domino_proposal', 'university'];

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

  // Màu viền được đặt tường minh: Tailwind v4 mặc định border-color = currentColor (viền đen).
  cardClass(type: BlockType): string {
    switch (type) {
      case 'live':
        return 'bg-[#005234] border-[#005234] text-white shadow-sm';
      case 'completed':
        return 'bg-emerald-50 border-emerald-200 text-emerald-950 hover:bg-emerald-100/70';
      case 'domino_proposal':
        return 'bg-amber-50 border-amber-300 border-dashed text-amber-950 hover:bg-amber-100/70';
      case 'university':
        return 'bg-slate-100 border-slate-200 text-slate-700 hover:bg-slate-200/70';
      case 'upcoming':
      default:
        return 'bg-white border-neutral-200 text-neutral-900 shadow-2xs hover:border-emerald-300';
    }
  }

  accentClass(type: BlockType): string {
    switch (type) {
      case 'live':
        return 'bg-emerald-300';
      case 'completed':
        return 'bg-emerald-500';
      case 'domino_proposal':
        return 'bg-amber-500';
      case 'university':
        return 'bg-slate-400';
      case 'upcoming':
      default:
        return 'bg-[#246B4A]';
    }
  }

  metaTextClass(type: BlockType): string {
    switch (type) {
      case 'live':
        return 'text-emerald-100';
      case 'completed':
        return 'text-emerald-700';
      case 'domino_proposal':
        return 'text-amber-700';
      case 'university':
        return 'text-slate-500';
      case 'upcoming':
      default:
        return 'text-neutral-500';
    }
  }

  legendSwatchClass(type: BlockType): string {
    switch (type) {
      case 'live':
        return 'bg-[#005234] border-[#005234]';
      case 'completed':
        return 'bg-emerald-100 border-emerald-300';
      case 'domino_proposal':
        return 'bg-amber-50 border-amber-400 border-dashed';
      case 'university':
        return 'bg-slate-100 border-slate-300';
      case 'upcoming':
      default:
        return 'bg-white border-[#246B4A]';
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
          leftPct: (item.lane / lanes) * 100,
          widthPct: 100 / lanes,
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

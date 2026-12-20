import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { DominoOutcomeNoticeComponent } from '../../../shared/components/domino-outcome-notice/domino-outcome-notice.component';
import {
  DominoDeadlineOverrun,
  buildDominoShiftOutcome,
} from '../../../shared/components/domino-outcome-notice/domino-outcome';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ConfirmationService } from 'primeng/api';
import { Popover } from 'primeng/popover';
import {
  Calendar,
  CalendarDays,
  CalendarSync,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock,
  Columns3,
  List,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  SlidersHorizontal,
} from 'lucide-angular';
import { AppToastService } from '../../../core/services/app-toast.service';
import { AuthService } from '../../../core/services/auth.service';
import { CalendarIntegrationService } from '../../../core/services/calendar-integration.service';
import { EmptyStateComponent } from '../../../shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import { ScheduleStore } from '../data/schedule.store';
import {
  PauseRoadmapSubmitPayload,
  RescheduleSubmitPayload,
  ResumeRoadmapSubmitPayload,
  ScheduleViewMode,
  WeeklyScheduleItemResponse,
  formatShortDayMonth,
  getISOWeekNumberFromIso,
  parseIsoDateKey,
} from '../models/schedule.model';
import { ScheduleWeekGridComponent } from '../ui/schedule-week-grid.component';
import { ScheduleListViewComponent } from '../ui/schedule-list-view.component';
import { ScheduleBlockDialogComponent } from '../ui/schedule-block-dialog.component';
import { ScheduleAdaptationDialogComponent } from '../ui/schedule-adaptation-dialog.component';
import { ScheduleSyncDialogComponent } from '../ui/schedule-sync-dialog.component';

@Component({
  selector: 'app-schedule-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterLink,
    Popover,
    DominoOutcomeNoticeComponent,
    LucideAngularModule,
    ErrorStateComponent,
    EmptyStateComponent,
    ScheduleWeekGridComponent,
    ScheduleListViewComponent,
    ScheduleBlockDialogComponent,
    ScheduleAdaptationDialogComponent,
    ScheduleSyncDialogComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Calendar,
        CalendarDays,
        CalendarSync,
        CheckCircle2,
        ChevronDown,
        ChevronLeft,
        ChevronRight,
        Clock,
        Columns3,
        List,
        RefreshCw,
        SlidersHorizontal,
      }),
    },
  ],
  styleUrl: './schedule-page.component.css',
  template: `
    <div class="max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-5">
      @if (dominoOverrun(); as overrun) {
        <ff-domino-outcome-notice
          [overrun]="overrun"
          (reoptimize)="onReoptimizeAfterOverrun($event)"
          (dismiss)="dominoOverrun.set(null)"
        />
      }

      <!-- Page Header aligned with Tasks & Analytics -->
      <header class="flex items-start sm:items-end justify-between gap-4">
        <div class="min-w-0">
          <h1 class="font-serif text-[28px] font-normal leading-tight tracking-tight text-[var(--on-surface)] m-0">
            Thời khóa biểu
          </h1>
          @if (store.weeklyData() && !store.loading()) {
            <div class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-[var(--on-surface-variant)]">
              <span class="ff-tabular">
                {{ store.completedBlocksCount() }}/{{ totalWeekBlocksCount() }} buổi đã xong
              </span>
              @if (rescheduleBudgetLabel(); as budget) {
                <span class="opacity-45 select-none" aria-hidden="true">&middot;</span>
                <span class="ff-tabular">{{ budget }}</span>
              }
              @if (totalOverdueCount() > 0) {
                <span class="opacity-45 select-none" aria-hidden="true">&middot;</span>
                <button
                  type="button"
                  class="schedule-overdue"
                  (click)="openAdaptationDialog()"
                >
                  <span class="schedule-overdue-dot" aria-hidden="true"></span>
                  <span class="ff-tabular">{{ totalOverdueCount() }} quá hạn</span>
                </button>
              }
            </div>
          }
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          <!-- Desktop action cluster (>=1024px) -->
          <div class="hidden lg:flex items-center gap-1.5">
            <a
              routerLink="/availability"
              class="schedule-utility-btn"
              [attr.title]="availabilityLinkLabel()"
            >
              <lucide-icon name="clock" [size]="14" aria-hidden="true" />
              <span>Giờ rảnh</span>
            </a>
            <button
              type="button"
              class="schedule-utility-btn"
              [class.schedule-utility-btn--connected]="calendarService.isConnected()"
              (click)="openSyncDialog()"
              data-testid="open-sync-dialog-btn"
            >
              <lucide-icon name="calendar-sync" [size]="14" aria-hidden="true" />
              <span>{{ calendarService.isConnected() ? 'Đã đồng bộ' : 'Đồng bộ lịch' }}</span>
            </button>
            <button
              type="button"
              [disabled]="store.loading()"
              (click)="reloadCurrentWeek()"
              aria-label="Tải lại lịch"
              title="Tải lại lịch"
              class="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] disabled:opacity-50 cursor-pointer transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
            >
              <lucide-icon
                name="refresh-cw"
                [size]="14"
                [class.animate-spin]="store.loading()"
                aria-hidden="true"
              />
            </button>
            <button
              type="button"
              class="btn-pill-action primary h-9 px-4 text-xs font-medium ml-1"
              (click)="openAdaptationDialog()"
              data-testid="open-adaptation-dialog-btn"
            >
              <lucide-icon name="sliders-horizontal" [size]="14" aria-hidden="true" />
              <span>Xếp lại lịch</span>
              @if (store.pausedRoadmaps().length > 0) {
                <span
                  class="schedule-paused-count ff-tabular"
                  [attr.aria-label]="store.pausedRoadmaps().length + ' lộ trình tạm dừng'"
                >
                  {{ store.pausedRoadmaps().length }}
                </span>
              }
            </button>
          </div>

          <!-- Compact menu for tablet / mobile (<1024px) -->
          <button
            type="button"
            class="inline-flex lg:hidden items-center justify-center gap-1.5 h-9 px-3 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] cursor-pointer transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
            (click)="options.toggle($event)"
            aria-haspopup="dialog"
          >
            <lucide-icon name="sliders-horizontal" [size]="14" aria-hidden="true" />
            <span>Tùy chọn</span>
          </button>
        </div>

        <p-popover #options ariaLabel="Tùy chọn lịch học">
          <div class="schedule-menu-panel">
            <a routerLink="/availability" (click)="options.hide()" [attr.title]="availabilityLinkLabel()">
              <lucide-icon name="clock" [size]="15" aria-hidden="true" />
              <span>Giờ rảnh</span>
            </a>
            <button type="button" (click)="options.hide(); openSyncDialog()">
              <lucide-icon name="calendar-sync" [size]="15" aria-hidden="true" />
              <span>{{ calendarService.isConnected() ? 'Đã kết nối Google Calendar' : 'Đồng bộ lịch' }}</span>
            </button>
            <button type="button" (click)="options.hide(); openAdaptationDialog()">
              <lucide-icon name="sliders-horizontal" [size]="15" aria-hidden="true" />
              <span>Xếp lại lịch</span>
              @if (store.pausedRoadmaps().length > 0) {
                <span class="ff-tabular">({{ store.pausedRoadmaps().length }})</span>
              }
            </button>
            <button type="button" (click)="options.hide(); reloadCurrentWeek()" [disabled]="store.loading()">
              <lucide-icon name="refresh-cw" [size]="15" aria-hidden="true" />
              <span>Tải lại lịch</span>
            </button>
          </div>
        </p-popover>
      </header>

      <!-- Page-level Error Banner -->
      @if (pageError(); as err) {
        <ff-error-state
          data-testid="schedule-error-banner"
          title="Không thể tải thời khóa biểu"
          [message]="err.message"
          [code]="err.code"
          [correlationId]="err.correlationId ?? null"
          [dismissible]="true"
          [compact]="true"
          (retry)="reloadCurrentWeek()"
          (dismiss)="store.clearError()"
        />
      }

      <!-- Unified, Low-Chrome Real Calendar Frame -->
      <section
        class="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] shadow-[0_1px_3px_rgba(27,28,27,0.04)] overflow-hidden min-w-0"
        aria-label="Lịch học"
        [attr.aria-busy]="store.loading()"
      >
        <!-- Single Sleek Calendar Toolbar -->
        <div class="schedule-toolbar px-4 py-2.5 border-b border-[var(--outline-variant)]">
          <!-- Left cluster: Real calendar navigation -->
          <div class="schedule-navigation">
            <button
              type="button"
              class="h-8 px-3 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer whitespace-nowrap focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
              (click)="resetToCurrentWeek()"
              data-testid="today-week-btn"
            >
              Hôm nay
            </button>

            <div class="inline-flex items-center gap-0.5" role="group" aria-label="Điều hướng tuần">
              <button
                type="button"
                class="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
                (click)="navigateWeek(-1)"
                data-testid="prev-week-btn"
                aria-label="Tuần trước"
              >
                <lucide-icon name="chevron-left" [size]="16" aria-hidden="true" />
              </button>
              <button
                type="button"
                class="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
                (click)="navigateWeek(1)"
                data-testid="next-week-btn"
                aria-label="Tuần sau"
              >
                <lucide-icon name="chevron-right" [size]="16" aria-hidden="true" />
              </button>
            </div>

            <h2
              class="m-0 font-sans flex flex-wrap items-baseline gap-x-2 gap-y-0.5 min-w-0"
              data-testid="week-range-label"
              aria-live="polite"
            >
              <span class="text-[15px] font-semibold tracking-tight text-[var(--on-surface)]">
                {{ calendarMonthYearLabel() }}
              </span>
              <span class="ff-tabular text-xs font-normal text-[var(--on-surface-variant)]">
                {{ calendarWeekSubLabel() }}
              </span>
            </h2>
          </div>

          <!-- Right cluster: Custom roadmap filter + Segmented view switch -->
          <div class="schedule-options">
            @if (store.filterableRoadmaps().length > 0) {
              <div class="relative min-w-0 w-full sm:w-auto sm:max-w-[12.5rem]">
                <select
                  #roadmapFilter
                  aria-label="Lọc theo lộ trình học tập"
                  [value]="store.selectedRoadmapId() ?? ''"
                  (change)="selectRoadmapFilter(roadmapFilter.value || null)"
                  class="w-full h-8 appearance-none rounded-lg border border-[var(--outline-variant)]/80 bg-[var(--surface-container-low)]/55 hover:bg-[var(--surface-container-low)] hover:border-[var(--outline-variant)] pl-2.5 pr-7 text-xs font-medium text-[var(--on-surface)] truncate focus:outline-none focus:border-[var(--primary)] cursor-pointer transition-colors"
                >
                  <option value="">Tất cả lộ trình</option>
                  @for (rm of store.filterableRoadmaps(); track rm.id) {
                    <option [value]="rm.id">{{ rm.title }}{{ rm.status === 'PAUSED' ? ' (Tạm dừng)' : '' }}</option>
                  }
                </select>
                <lucide-icon
                  name="chevron-down"
                  [size]="12"
                  aria-hidden="true"
                  class="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-[var(--on-surface-variant)]"
                />
              </div>
            }

            <div
              class="schedule-views inline-flex items-center bg-[var(--surface-container-low)] p-0.5 rounded-lg border border-[var(--hairline)]"
              role="group"
              aria-label="Chế độ hiển thị thời khóa biểu"
            >
              @for (tab of viewModeTabs; track tab.mode) {
                <button
                  type="button"
                  class="schedule-view-tab"
                  [attr.aria-pressed]="store.viewMode() === tab.mode"
                  [attr.data-testid]="'view-mode-' + tab.mode"
                  (click)="setViewMode(tab.mode)"
                >
                  <lucide-icon [name]="tab.icon" [size]="13" aria-hidden="true" />
                  <span>{{ tab.label }}</span>
                </button>
              }
            </div>
          </div>
        </div>

        <!-- Unified 7-Day Selector Strip (List Mode) -->
        @if (store.viewMode() === 'list' && store.weeklyData() && !store.loading()) {
          <div
            class="grid grid-cols-7 gap-1 px-3 py-1.5 border-b border-[var(--hairline)] bg-[var(--surface)]/70"
            role="group"
            aria-label="Lọc lịch theo ngày"
          >
            @for (day of store.dayColumns(); track day.localDate) {
              @let count = dayCounts().get(day.localDate) ?? 0;
              @let hasOverdue = dayOverdueDates().has(day.localDate);
              @let isSelected = agendaDate() === day.localDate;
              <button
                type="button"
                class="schedule-day-pill"
                [class.schedule-day-pill--active]="isSelected"
                [attr.aria-current]="day.isToday ? 'date' : null"
                [attr.aria-label]="day.fullLabel + ', ' + day.dateShort + ', ' + count + ' buổi học' + (hasOverdue ? ', có nhiệm vụ quá hạn' : '')"
                [attr.aria-pressed]="isSelected"
                (click)="toggleAgendaDate(day.localDate)"
              >
                <span class="text-[10px] font-medium uppercase tracking-wide">{{ day.shortLabel }}</span>
                <span
                  class="ff-tabular inline-flex items-center justify-center w-6 h-6 rounded-full text-[13px] font-semibold leading-none"
                  [class]="
                    day.isToday
                      ? 'bg-[var(--primary)] text-[var(--on-primary)]'
                      : isSelected
                        ? 'text-[var(--primary)]'
                        : 'text-[var(--on-surface)]'
                  "
                >
                  {{ day.dateShort.split('/')[0] }}
                </span>
                <span class="flex items-center justify-center gap-[3px] min-h-[5px]" aria-hidden="true">
                  @if (count === 0) {
                    <span class="w-1 h-1 rounded-full bg-transparent"></span>
                  } @else {
                    @if (hasOverdue) {
                      <span class="w-1 h-1 rounded-full bg-[var(--error)]"></span>
                    }
                    @for (dot of getDensityDots(count, hasOverdue); track dot) {
                      <span class="w-1 h-1 rounded-full bg-[var(--primary)] opacity-75"></span>
                    }
                  }
                </span>
              </button>
            }
          </div>
        }

        @if (store.loading()) {
          <p class="schedule-empty-day" role="status" data-testid="schedule-skeleton-loader">
            Đang tải lịch học…
          </p>
        } @else if (store.items().length === 0 && store.externalBusyBlocks().length === 0 && !pageError()) {
          <div>
            @if (store.viewMode() === 'week') {
              <div
                class="hidden sm:grid grid-cols-7 border-b border-[var(--hairline)] bg-[var(--surface-container-low)]/40 text-center"
                aria-hidden="true"
              >
                @for (dayLabel of emptyWeekDayHeaders; track dayLabel) {
                  <div class="py-2 text-xs font-medium text-[var(--on-surface-variant)] border-r last:border-r-0 border-[var(--hairline-subtle)]">
                    {{ dayLabel }}
                  </div>
                }
              </div>
            }
            <div class="min-h-[420px] flex items-center justify-center p-6 sm:p-10">
              <ff-empty-state
                data-testid="schedule-empty-state"
                icon="calendar"
                surface="plain"
                [title]="
                  store.selectedRoadmapId()
                    ? 'Lộ trình này chưa có buổi học trong tuần'
                    : 'Tuần này chưa có buổi học nào'
                "
                [description]="
                  store.selectedRoadmapId()
                    ? 'Chuyển sang tuần khác, bỏ bộ lọc lộ trình hoặc xếp lại lịch để phân bổ bài học.'
                    : 'Tạo lộ trình mới hoặc chọn bài từ danh sách nhiệm vụ để xếp vào tuần này.'
                "
                actionLabel="Xem lộ trình"
                actionRouterLink="/roadmaps"
              >
                <a routerLink="/tasks" class="btn-pill-action outline no-underline">
                  <lucide-icon name="check-circle-2" [size]="14" aria-hidden="true"></lucide-icon>
                  <span>Mở nhiệm vụ</span>
                </a>
                @if (store.selectedRoadmapId()) {
                  <button
                    type="button"
                    class="btn-pill-action outline"
                    (click)="selectRoadmapFilter(null)"
                  >
                    Xem tất cả lộ trình
                  </button>
                }
                @if (store.weekOffset() !== 0) {
                  <button
                    type="button"
                    class="btn-pill-action ghost"
                    (click)="resetToCurrentWeek()"
                  >
                    Về tuần hiện tại
                  </button>
                }
              </ff-empty-state>
            </div>
          </div>
        } @else if (store.weeklyData()) {
          @if (store.viewMode() === 'list') {
            @if (selectedAgendaDay(); as day) {
              <div class="schedule-agenda-heading">
                <h2>{{ day.fullLabel }}, {{ day.dateShort }}</h2>
                <button type="button" class="schedule-text-button" (click)="agendaDate.set(null)">Xem cả tuần</button>
              </div>
            }
            @if (agendaGroups().length === 0) {
              <p class="schedule-empty-day">Không có buổi học trong ngày này.</p>
            }
            <ff-schedule-list-view
              [embedded]="true"
              [dayGroups]="agendaGroups()"
              [showDayHeading]="!agendaDate()"
              [selectedBlockId]="store.selectedBlockId()"
              [submitting]="store.submitting()"
              (selectBlock)="onSelectBlock($event)"
              (startMvs)="onStartMvs($event)"
            />
          } @else {
            <ff-schedule-week-grid
              [embedded]="true"
              [mode]="store.viewMode() === 'day' ? 'day' : 'week'"
              [dayColumns]="store.dayColumns()"
              [selectedDay]="store.selectedDay()"
              [items]="store.items()"
              [availabilityMode]="store.availabilityMode()"
              [availabilityWindows]="store.availabilityWindows()"
              [externalBusyBlocks]="store.externalBusyBlocks()"
              [selectedBlockId]="store.selectedBlockId()"
              (selectBlock)="onSelectBlock($event)"
              (selectDay)="store.setSelectedDay($event)"
            />
          }
        }
      </section>
    </div>

    <!-- Block Inspector & Manual Reschedule Dialog -->
    <ff-schedule-block-dialog
      [visible]="store.selectedBlock() !== null"
      [block]="store.selectedBlock()"
      [submitting]="store.submitting()"
      [error]="blockDialogError()"
      (visibleChange)="onBlockDialogVisibleChange($event)"
      (reschedule)="onRescheduleBlock($event)"
      (moveToBacklog)="onMoveBlockToBacklog($event)"
      (startMvs)="onStartMvs($event)"
    />

    <!-- Schedule Adaptation, Budget, Pause/Resume & History Dialog -->
    <ff-schedule-adaptation-dialog
      [visible]="isAdaptationDialogOpen()"
      [activeRoadmaps]="store.activeRoadmaps()"
      [pausedRoadmaps]="store.pausedRoadmaps()"
      [todayIncompleteCount]="store.todayIncompleteTaskIds().length"
      [hasStalledTodayTasks]="store.hasStalledTodayTasks()"
      [overdueRoadmapCounts]="store.overdueRoadmapCounts()"
      [changeLogs]="store.changeLogItems()"
      [activePauses]="store.activePauses()"
      [changesLoading]="store.changesLoading()"
      [submitting]="store.submitting()"
      [error]="adaptationDialogError()"
      [userTimezone]="authService.currentUser()?.timezone ?? null"
      (visibleChange)="onAdaptationDialogVisibleChange($event)"
      (batchBacklog)="onBatchMoveTodayToBacklog($event)"
      (reoptimize)="onReoptimizeRoadmap($event)"
      (overdueRevise)="onTriggerOverdueRevise($event)"
      (pauseRoadmap)="onPauseRoadmap($event)"
      (resumeRoadmap)="onResumeRoadmap($event)"
      (refreshChanges)="loadChanges()"
      (clearError)="store.clearError()"
    />

    <!-- Calendar Sync, WebCal One-Time Reveal & ICS Export Dialog -->
    <ff-schedule-sync-dialog
      [visible]="isSyncDialogOpen()"
      [googleConnected]="calendarService.isConnected()"
      [googleLoading]="calendarService.isLoading()"
      [webcalStatus]="store.webcalStatus()"
      [revealedWebcalUrl]="store.revealedWebcalUrl()"
      [webcalLoading]="store.webcalLoading()"
      [exportingIcs]="store.exportingIcs()"
      (visibleChange)="onSyncDialogVisibleChange($event)"
      (connectGoogle)="connectGoogleCalendar()"
      (disconnectGoogle)="confirmDisconnectGoogleCalendar()"
      (rotateWebcal)="confirmRotateWebcal()"
      (revokeWebcal)="confirmRevokeWebcal()"
      (exportIcs)="onExportIcs()"
      (copySuccess)="onWebcalCopied()"
    />
  `,
})
export class SchedulePageComponent implements OnInit {
  readonly store = inject(ScheduleStore);
  readonly authService = inject(AuthService);
  readonly calendarService = inject(CalendarIntegrationService);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });
  private readonly toast = inject(AppToastService);
  private readonly route = inject(ActivatedRoute);
  /** Actionable deadline overrun from the latest Domino Shift (UC-22); null when none. */
  readonly dominoOverrun = signal<DominoDeadlineOverrun | null>(null);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  readonly isAdaptationDialogOpen = signal<boolean>(false);
  readonly isSyncDialogOpen = signal<boolean>(false);

  readonly agendaDate = signal<string | null>(null);
  readonly selectedAgendaDay = computed(() =>
    this.store.dayColumns().find((day) => day.localDate === this.agendaDate())
  );
  readonly agendaGroups = computed(() => {
    const date = this.agendaDate();
    const groups = this.store.dayGroups();
    return date ? groups.filter((group) => group.localDate === date) : groups;
  });
  readonly dayCounts = computed(() => new Map(
    this.store.dayGroups().map((group) => [
      group.localDate,
      group.items.filter((item) => item.block_status !== 'CANCELLED').length,
    ])
  ));
  readonly dayOverdueDates = computed(() => {
    const set = new Set<string>();
    for (const group of this.store.dayGroups()) {
      const hasOverdue = group.items.some(
        (item) =>
          item.block_status !== 'CANCELLED' &&
          item.block_status !== 'COMPLETED' &&
          item.task?.status !== 'COMPLETED' &&
          Boolean(item.task?.is_overdue)
      );
      if (hasOverdue) set.add(group.localDate);
    }
    return set;
  });
  readonly emptyWeekDayHeaders: readonly string[] = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
  readonly viewModeTabs: readonly { mode: ScheduleViewMode; label: string; icon: string }[] = [
    { mode: 'week', label: 'Tuần', icon: 'columns-3' },
    { mode: 'day', label: 'Ngày', icon: 'calendar-days' },
    { mode: 'list', label: 'Danh sách', icon: 'list' },
  ];

  private hasManualViewChoice = false;

  readonly totalWeekBlocksCount = computed(() =>
    this.store.items().filter((item) => item.block_status !== 'CANCELLED').length
  );

  readonly calendarMonthYearLabel = computed<string>(() => {
    const start = this.store.weeklyData()?.week_start ?? this.store.weekStart();
    const dt = parseIsoDateKey(start);
    dt.setDate(dt.getDate() + 3);
    return `Tháng ${dt.getMonth() + 1}, ${dt.getFullYear()}`;
  });

  readonly calendarWeekSubLabel = computed<string>(() => {
    const start = this.store.weeklyData()?.week_start ?? this.store.weekStart();
    const end = this.store.weeklyData()?.week_end ?? this.store.weekEnd();
    return `Tuần ${getISOWeekNumberFromIso(start)} · ${formatShortDayMonth(start)}–${formatShortDayMonth(end)}`;
  });

  readonly totalOverdueCount = computed(() =>
    Object.values(this.store.overdueRoadmapCounts()).reduce((sum, count) => sum + count, 0)
  );

  readonly rescheduleBudgetLabel = computed<string | null>(() => {
    const selectedId = this.store.selectedRoadmapId();
    const roadmaps = selectedId
      ? this.store.filterableRoadmaps().filter((rm) => rm.id === selectedId)
      : this.store.activeRoadmaps();
    if (roadmaps.length === 0) return null;
    const remaining = roadmaps.reduce(
      (sum, rm) => sum + Math.max(0, rm.weekly_reschedule_remaining ?? 0),
      0
    );
    const budget = roadmaps.reduce(
      (sum, rm) => sum + Math.max(0, rm.weekly_reschedule_budget ?? 0),
      0
    );
    return `Còn ${remaining}/${budget} lượt dời`;
  });

  readonly availabilityLinkLabel = computed<string>(() => {
    const mode = this.store.availabilityMode();
    const modeText =
      mode === 'MODE_B'
        ? 'Khung giờ cố định'
        : mode === 'MODE_A'
          ? 'Quỹ giờ linh hoạt'
          : 'Khung giờ rảnh';
    let tz = 'GMT+7';
    try {
      const resolved = Intl.DateTimeFormat().resolvedOptions().timeZone;
      if (resolved) {
        tz = resolved === 'Asia/Saigon' ? 'Asia/Ho_Chi_Minh' : resolved;
      }
    } catch {
      tz = 'GMT+7';
    }
    return `${modeText} · ${tz}`;
  });

  readonly pageError = computed(() =>
    !this.isAdaptationDialogOpen() && this.store.selectedBlock() === null
      ? this.store.error()
      : null
  );

  readonly blockDialogError = computed(() =>
    this.store.selectedBlock() !== null ? this.store.error() : null
  );

  readonly adaptationDialogError = computed(() =>
    this.isAdaptationDialogOpen() ? this.store.error() : null
  );

  ngOnInit(): void {
    this.initResponsiveViewMode();
    this.calendarService.checkUrlCallback(this.route, this.router);
    // Deep link from Roadmap Hub overrun notice: open the adaptation dialog (no auto side effect).
    if (this.route.snapshot.queryParamMap.get('adapt')) {
      this.openAdaptationDialog();
    }
    this.calendarService.loadStatus().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
    this.store.loadRoadmaps().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
    this.reloadCurrentWeek();
  }

  private initResponsiveViewMode(): void {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return;
    }
    const mq = window.matchMedia('(max-width: 767px)');
    if (mq.matches && this.store.viewMode() === 'week') {
      this.store.setViewMode('day');
    }
    const handleChange = (event: MediaQueryListEvent): void => {
      if (this.hasManualViewChoice) return;
      this.store.setViewMode(event.matches ? 'day' : 'week');
    };
    if (typeof mq.addEventListener === 'function') {
      mq.addEventListener('change', handleChange);
      this.destroyRef.onDestroy(() => mq.removeEventListener('change', handleChange));
    }
  }

  getDensityDots(count: number, hasOverdue: boolean): number[] {
    const maxDots = hasOverdue ? 2 : 3;
    const dotCount = Math.min(maxDots, Math.max(0, count));
    return Array.from({ length: dotCount }, (_, i) => i);
  }

  reloadCurrentWeek(): void {
    this.store.loadWeeklySchedule().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  navigateWeek(delta: number): void {
    this.agendaDate.set(null);
    this.store.navigateWeek(delta).pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  resetToCurrentWeek(): void {
    this.agendaDate.set(null);
    this.store.resetToCurrentWeek().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  toggleAgendaDate(date: string): void {
    this.agendaDate.update((selected) => selected === date ? null : date);
  }

  setViewMode(mode: ScheduleViewMode): void {
    this.hasManualViewChoice = true;
    this.store.setViewMode(mode);
  }

  selectRoadmapFilter(roadmapId: string | null): void {
    this.store.setSelectedRoadmap(roadmapId).pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  // Block Inspector Dialog
  onSelectBlock(item: WeeklyScheduleItemResponse): void {
    this.store.clearError();
    this.store.selectBlock(item.block_id);
  }

  onBlockDialogVisibleChange(visible: boolean): void {
    if (!visible) {
      this.store.selectBlock(null);
      this.store.clearError();
    }
  }

  onRescheduleBlock(payload: RescheduleSubmitPayload): void {
    this.store
      .rescheduleTask(payload.taskId, payload.request)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.store.selectBlock(null);
          this.toast.success('Đã dời lịch', 'Khung giờ học đã được cập nhật.', { life: 4500 });
          this.reloadCurrentWeek();
        },
        error: () => {
          // Error is displayed inside the block dialog via blockDialogError()
        },
      });
  }

  onMoveBlockToBacklog(payload: RescheduleSubmitPayload): void {
    this.store
      .rescheduleTask(payload.taskId, payload.request)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.store.selectBlock(null);
          this.toast.info(
            'Đã đưa về Hàng chờ',
            'Nhiệm vụ đã được chuyển sang Hàng chờ.',
            { life: 4500 }
          );
          this.reloadCurrentWeek();
        },
        error: () => {
          // Error is displayed inside the block dialog
        },
      });
  }

  onStartMvs(item: WeeklyScheduleItemResponse): void {
    if (!item.task_id) return;
    const taskId = item.task_id;
    this.store
      .startMvsSession(taskId, 15)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.store.selectBlock(null);
          this.toast.success('Bắt đầu phiên học ngắn 15 phút', 'Đã mở phiên học ngắn 15 phút.', {
            life: 4500,
          });
          this.router.navigate(['/workspace'], { queryParams: { taskId } });
        },
        error: () => {
          // Error is rendered inline via schedule-error-banner / blockDialogError
        },
      });
  }

  // Adaptation Dialog
  openAdaptationDialog(): void {
    this.store.clearError();
    this.isAdaptationDialogOpen.set(true);
    this.loadChanges();
  }

  onAdaptationDialogVisibleChange(visible: boolean): void {
    this.isAdaptationDialogOpen.set(visible);
    if (!visible) {
      this.store.clearError();
    }
  }

  loadChanges(): void {
    this.store.loadScheduleChanges().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  onBatchMoveTodayToBacklog(allowStalledCommitment: boolean): void {
    const taskIds = this.store.todayIncompleteTaskIds();
    if (taskIds.length === 0) return;

    this.store
      .batchMoveTodayToBacklog(taskIds, allowStalledCommitment)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          const movedCount = res.moved_tasks?.length ?? 0;
          const skippedCount = res.skipped_task_ids?.length ?? 0;
          const detail =
            skippedCount > 0
              ? `Đã chuyển ${movedCount} nhiệm vụ về Hàng chờ (${skippedCount} nhiệm vụ bị bỏ qua do ràng buộc).`
              : `Đã chuyển ${movedCount} nhiệm vụ chưa hoàn thành hôm nay về Hàng chờ.`;
          this.toast.success('Đã cập nhật lịch hôm nay', detail, { life: 4500 });
          this.reloadCurrentWeek();
          this.loadChanges();
        },
        error: () => {
          // Shown in dialog error banner
        },
      });
  }

  onReoptimizeRoadmap(roadmapId: string): void {
    this.store
      .reoptimizeRoadmap(roadmapId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.isAdaptationDialogOpen.set(false);
          this.toast.success(
            'Đã tạo bản nháp tối ưu lịch',
            'Chuyển sang trang Lộ trình để xem So sánh thay đổi và bấm Áp dụng (0 lượt AI).',
            { life: 4500 }
          );
          this.router.navigate(['/roadmaps', roadmapId], { queryParams: { view: 'draft' } });
        },
        error: () => {
          // Shown in dialog error banner
        },
      });
  }

  onTriggerOverdueRevise(roadmapId: string): void {
    this.store
      .triggerOverdueRevise(roadmapId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.isAdaptationDialogOpen.set(false);
          this.toast.info(
            'Đã khởi tạo Phục hồi quá hạn bằng AI',
            'AI đang tạo bản nháp để bạn kiểm duyệt trước khi áp dụng.',
            { life: 4500 }
          );
          this.router.navigate(['/roadmaps', roadmapId]);
        },
        error: () => {
          // Shown in dialog error banner
        },
      });
  }

  onPauseRoadmap(payload: PauseRoadmapSubmitPayload): void {
    this.store
      .pauseRoadmap(payload.roadmapId, payload.request)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          const outcome = buildDominoShiftOutcome(res);
          this.dominoOverrun.set(outcome.overrun);
          if (outcome.overrun === null) {
            const shiftedCount = res.domino_shift_summary?.affected_tasks_count ?? 0;
            this.toast.info(
              'Đã tạm dừng lộ trình',
              `Lộ trình "${res.title}" đã tạm dừng và tự động điều chỉnh lịch cho ${shiftedCount} nhiệm vụ (không tính vào giới hạn dời lịch).`,
              { life: 4500 }
            );
            if (outcome.notes.length > 0) {
              this.toast.warn('Lưu ý sau khi điều chỉnh lịch', outcome.notes.join(' '), {
                life: 4500,
              });
            }
          }
          this.reloadCurrentWeek();
          this.loadChanges();
        },
        error: () => {
          // Shown in dialog error banner or Soft Overflow confirmation panel
        },
      });
  }

  onResumeRoadmap(payload: ResumeRoadmapSubmitPayload): void {
    this.store
      .resumeRoadmap(payload.roadmapId, payload.request)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          const outcome = buildDominoShiftOutcome(res);
          this.dominoOverrun.set(outcome.overrun);
          if (outcome.overrun === null) {
            const shiftedCount = res.domino_shift_summary?.affected_tasks_count ?? 0;
            this.toast.success(
              'Đã tiếp tục lộ trình',
              `Lịch học của "${res.title}" đã được tự động điều chỉnh (${shiftedCount} nhiệm vụ, không tính vào giới hạn dời lịch).`,
              { life: 4500 }
            );
            if (outcome.notes.length > 0) {
              this.toast.warn('Lưu ý sau khi điều chỉnh lịch', outcome.notes.join(' '), {
                life: 4500,
              });
            }
          }
          this.reloadCurrentWeek();
          this.loadChanges();
        },
        error: () => {
          // Shown in dialog error banner or Soft Overflow confirmation panel
        },
      });
  }

  onReoptimizeAfterOverrun(roadmapId: string): void {
    this.dominoOverrun.set(null);
    this.onReoptimizeRoadmap(roadmapId);
  }

  // Sync & WebCal Dialog
  openSyncDialog(): void {
    this.isSyncDialogOpen.set(true);
    this.store.loadWebcalStatus().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  onSyncDialogVisibleChange(visible: boolean): void {
    this.isSyncDialogOpen.set(visible);
    if (!visible) {
      // NFR-SEC-004: Immediately wipe one-time revealed WebCal URL from memory on close
      this.store.clearRevealedWebcalUrl();
    }
  }

  connectGoogleCalendar(): void {
    this.calendarService.connectGoogleCalendar('/schedule');
  }

  confirmDisconnectGoogleCalendar(): void {
    this.runWithConfirm(
      'Ngắt kết nối Google Calendar?',
      'Lịch học FocusFlow sẽ ngừng đồng bộ 2 chiều và ẩn các khoảng bận từ Google Calendar.',
      'Ngắt kết nối',
      () => {
        this.calendarService
          .disconnectGoogleCalendar()
          .pipe(takeUntilDestroyed(this.destroyRef))
          .subscribe({
            next: () => this.reloadCurrentWeek(),
            error: () => {},
          });
      }
    );
  }

  confirmRotateWebcal(): void {
    const hasExisting = this.store.webcalStatus()?.has_active_token ?? false;
    if (!hasExisting) {
      this.executeRotateWebcal();
      return;
    }

    this.runWithConfirm(
      'Tạo lại liên kết đồng bộ lịch?',
      'Liên kết đồng bộ lịch cũ sẽ lập tức hết hiệu lực. Liên kết mới chỉ hiển thị một lần duy nhất.',
      'Tạo liên kết mới',
      () => this.executeRotateWebcal()
    );
  }

  private executeRotateWebcal(): void {
    this.store
      .rotateWebcalToken()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.toast.success(
            'Đã cấp liên kết đồng bộ lịch mới',
            'Hãy sao chép liên kết ngay vì nó chỉ hiển thị một lần duy nhất.',
            { life: 4500 }
          );
        },
        error: () => {
          // Error is rendered inline via schedule-error-banner
        },
      });
  }

  confirmRevokeWebcal(): void {
    this.runWithConfirm(
      'Thu hồi liên kết đồng bộ lịch?',
      'Mọi ứng dụng lịch đang đăng ký liên kết này sẽ không thể cập nhật lịch học nữa.',
      'Thu hồi',
      () => {
        this.store
          .revokeWebcalToken()
          .pipe(takeUntilDestroyed(this.destroyRef))
          .subscribe({
            next: () => {
              this.toast.info(
                'Đã thu hồi liên kết đồng bộ lịch',
                'Liên kết đăng ký lịch đã bị vô hiệu hóa.',
                { life: 4500 }
              );
            },
            error: () => {
              // Error is rendered inline via schedule-error-banner
            },
          });
      }
    );
  }

  onExportIcs(): void {
    this.store
      .exportCalendarIcs()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (blob) => {
          if (typeof window !== 'undefined' && typeof document !== 'undefined') {
            const url = URL.createObjectURL(blob);
            const anchor = document.createElement('a');
            anchor.href = url;
            anchor.download = 'focusflow-schedule.ics';
            anchor.click();
            URL.revokeObjectURL(url);
          }
          this.toast.success(
            'Đã tải file lịch .ics',
            'Tệp focusflow-schedule.ics đã sẵn sàng để nhập vào ứng dụng lịch.',
            { life: 4500 }
          );
        },
        error: () => {
          // Error is rendered inline via schedule-error-banner
        },
      });
  }

  onWebcalCopied(): void {
    this.toast.success(
      'Đã sao chép liên kết đồng bộ lịch',
      'Dán vào ứng dụng lịch của bạn để theo dõi.',
      { life: 4500 }
    );
  }

  private runWithConfirm(
    header: string,
    message: string,
    acceptLabel: string,
    onAccept: () => void
  ): void {
    if (this.confirmationService) {
      this.confirmationService.confirm({
        header,
        message,
        acceptLabel,
        rejectLabel: 'Hủy',
        accept: onAccept,
      });
    } else {
      onAccept();
    }
  }
}

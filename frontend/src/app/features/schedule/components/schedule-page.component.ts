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
import {
  Calendar,
  CalendarDays,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Columns3,
  List,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  SlidersHorizontal,
  Zap,
} from 'lucide-angular';
import { AppToastService } from '../../../core/services/app-toast.service';
import { CalendarIntegrationService } from '../../../core/services/calendar-integration.service';
import { EmptyStateComponent } from '../../../shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import { ScheduleStore } from '../data/schedule.store';
import {
  DominoShiftRoadmapResponse,
  PauseRoadmapSubmitPayload,
  RescheduleSubmitPayload,
  ResumeRoadmapSubmitPayload,
  ScheduleViewMode,
  WeeklyScheduleItemResponse,
  getRoadmapAccent,
} from '../models/schedule.model';
import { ScheduleWeekGridComponent } from '../ui/schedule-week-grid.component';
import { ScheduleListViewComponent } from '../ui/schedule-list-view.component';
import { ScheduleBlockDrawerComponent } from '../ui/schedule-block-drawer.component';
import { ScheduleAdaptationDrawerComponent } from '../ui/schedule-adaptation-drawer.component';
import { ScheduleSyncDialogComponent } from '../ui/schedule-sync-dialog.component';

@Component({
  selector: 'app-schedule-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterLink,
    DominoOutcomeNoticeComponent,
    LucideAngularModule,
    ErrorStateComponent,
    EmptyStateComponent,
    ScheduleWeekGridComponent,
    ScheduleListViewComponent,
    ScheduleBlockDrawerComponent,
    ScheduleAdaptationDrawerComponent,
    ScheduleSyncDialogComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Calendar,
        CalendarDays,
        CheckCircle2,
        ChevronLeft,
        ChevronRight,
        Columns3,
        List,
        RefreshCw,
        SlidersHorizontal,
        Zap,
      }),
    },
  ],
  template: `
    <div class="max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-5">
      @if (dominoOverrun(); as overrun) {
        <ff-domino-outcome-notice
          [overrun]="overrun"
          (reoptimize)="onReoptimizeAfterOverrun($event)"
          (dismiss)="dominoOverrun.set(null)"
        />
      }
      <!-- Single Crisp Swiss Editorial Header Row -->
      <header class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div class="min-w-0 flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <h1 class="text-[28px] leading-[1.2] font-serif font-normal tracking-[-0.02em] text-[var(--on-surface)]">
            Thời khóa biểu
          </h1>

          <div class="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[13px] text-[var(--on-surface-variant)] ff-tabular">
            <span>{{ store.completedBlocksCount() }}/{{ totalWeekBlocksCount() }} buổi</span>
            @if (totalOverdueCount() > 0) {
              <span aria-hidden="true">&middot;</span>
              <span class="text-[var(--error)] font-medium">{{ totalOverdueCount() }} quá hạn</span>
            }
            @if (rescheduleBudgetLabel(); as budgetLabel) {
              <span aria-hidden="true">&middot;</span>
              <span>{{ budgetLabel }}</span>
            }
            @if (store.pausedRoadmaps().length > 0) {
              <span aria-hidden="true">&middot;</span>
              <span class="text-[var(--warning)] font-medium">{{ store.pausedRoadmaps().length }} tạm dừng</span>
            }
            <span aria-hidden="true">&middot;</span>
            <a
              routerLink="/availability"
              class="text-[var(--on-surface-variant)] hover:text-[var(--primary)] transition-colors no-underline hover:underline underline-offset-2 font-sans"
              title="Cấu hình khung giờ rảnh và chế độ lập lịch"
            >
              {{ availabilityLinkLabel() }}
            </a>
          </div>
        </div>

        <div class="flex items-center gap-2 shrink-0">
          <button
            type="button"
            class="btn-pill-action outline h-9 px-3.5 text-[13px]"
            (click)="openSyncDialog()"
            data-testid="open-sync-dialog-btn"
            [attr.aria-label]="calendarService.isConnected() ? 'Đồng bộ (Google Calendar đã kết nối)' : 'Đồng bộ lịch'"
          >
            @if (calendarService.isConnected()) {
              <span class="h-1.5 w-1.5 rounded-full bg-[var(--primary)] shrink-0" aria-hidden="true"></span>
            } @else {
              <lucide-icon name="refresh-cw" [size]="14" aria-hidden="true"></lucide-icon>
            }
            <span>Đồng bộ</span>
          </button>

          <button
            type="button"
            class="btn-pill-action primary h-9 px-4 text-[13px]"
            (click)="openAdaptationDrawer()"
            data-testid="open-adaptation-drawer-btn"
          >
            <lucide-icon name="zap" [size]="14" aria-hidden="true"></lucide-icon>
            <span>Thích ứng</span>
            @if (store.pausedRoadmaps().length > 0) {
              <span class="ff-tabular text-[11px] opacity-85">({{ store.pausedRoadmaps().length }})</span>
            }
          </button>
        </div>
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

      <!-- Integrated Cron-Style Calendar Frame -->
      <section
        class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden"
        aria-label="Khung thời khóa biểu và bộ điều khiển"
      >
        <!-- Unified Top Toolbar -->
        <div class="px-3.5 sm:px-4 py-2.5 border-b border-[var(--hairline)] bg-[var(--surface-container-lowest)] space-y-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2.5">
            <!-- Week Navigation + Date Range -->
            <div class="flex flex-wrap items-center gap-2">
              <div
                class="inline-flex items-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden divide-x divide-[var(--hairline)]"
              >
                <button
                  type="button"
                  (click)="navigateWeek(-1)"
                  data-testid="prev-week-btn"
                  aria-label="Tuần trước"
                  class="w-8 h-8 flex items-center justify-center text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer bg-transparent border-0"
                >
                  <lucide-icon name="chevron-left" [size]="15" aria-hidden="true"></lucide-icon>
                </button>

                <button
                  type="button"
                  (click)="resetToCurrentWeek()"
                  data-testid="today-week-btn"
                  class="px-3 h-8 text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer bg-transparent border-0"
                >
                  Tuần này
                </button>

                <button
                  type="button"
                  (click)="navigateWeek(1)"
                  data-testid="next-week-btn"
                  aria-label="Tuần sau"
                  class="w-8 h-8 flex items-center justify-center text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer bg-transparent border-0"
                >
                  <lucide-icon name="chevron-right" [size]="15" aria-hidden="true"></lucide-icon>
                </button>
              </div>

              <span
                class="text-[13px] font-medium text-[var(--on-surface)] ff-tabular px-1"
                data-testid="week-range-label"
              >
                {{ store.weekRangeLabel() }}
              </span>

              <button
                type="button"
                (click)="reloadCurrentWeek()"
                [disabled]="store.loading()"
                aria-label="Làm mới thời khóa biểu"
                class="w-7 h-7 rounded-md flex items-center justify-center text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer bg-transparent border-0 disabled:opacity-50"
              >
                <lucide-icon
                  name="refresh-cw"
                  [size]="13"
                  [class.animate-spin]="store.loading()"
                  aria-hidden="true"
                ></lucide-icon>
              </button>
            </div>

            <!-- View Mode Segmented Control (Tuần / Ngày / Danh sách) -->
            <div
              class="inline-flex items-center rounded-lg bg-[var(--surface-container-low)] p-0.5 border border-[var(--hairline)]"
              role="tablist"
              aria-label="Chế độ hiển thị thời khóa biểu"
            >
              @for (tab of viewModeTabs; track tab.mode) {
                <button
                  type="button"
                  role="tab"
                  [attr.aria-selected]="store.viewMode() === tab.mode"
                  [attr.data-testid]="'view-mode-' + tab.mode"
                  (click)="setViewMode(tab.mode)"
                  class="inline-flex items-center gap-1.5 px-3 py-1 rounded-[6px] text-xs font-medium transition-colors cursor-pointer border-0"
                  [class]="
                    store.viewMode() === tab.mode
                      ? 'bg-[var(--surface-container-lowest)] text-[var(--on-surface)] shadow-2xs'
                      : 'bg-transparent text-[var(--on-surface-variant)] hover:text-[var(--on-surface)]'
                  "
                >
                  <span>{{ tab.label }}</span>
                </button>
              }
            </div>
          </div>

          <!-- Clean Roadmap Filter Strip -->
          @if (store.filterableRoadmaps().length > 0) {
            <div
              class="pt-2 border-t border-[var(--hairline-subtle)] flex items-center gap-1.5 overflow-x-auto no-scrollbar"
              role="group"
              aria-label="Lọc theo lộ trình học tập"
            >
              <button
                type="button"
                (click)="selectRoadmapFilter(null)"
                data-testid="roadmap-filter-all"
                [attr.aria-pressed]="store.selectedRoadmapId() === null"
                class="shrink-0 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium border transition-colors cursor-pointer"
                [class]="
                  store.selectedRoadmapId() === null
                    ? 'bg-[var(--surface-container-low)] text-[var(--on-surface)] border-[var(--outline-variant)]'
                    : 'bg-transparent text-[var(--on-surface-variant)] border-transparent hover:bg-[var(--surface-container-low)]/60 hover:text-[var(--on-surface)]'
                "
              >
                <span>Tất cả lộ trình</span>
              </button>

              @for (rm of store.filterableRoadmaps(); track rm.id) {
                <button
                  type="button"
                  (click)="selectRoadmapFilter(rm.id)"
                  [attr.data-testid]="'roadmap-filter-' + rm.id"
                  [attr.aria-pressed]="store.selectedRoadmapId() === rm.id"
                  class="shrink-0 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium border transition-colors cursor-pointer max-w-[240px]"
                  [class]="
                    store.selectedRoadmapId() === rm.id
                      ? 'bg-[var(--surface-container-low)] text-[var(--on-surface)] border-[var(--outline-variant)]'
                      : 'bg-transparent text-[var(--on-surface-variant)] border-transparent hover:bg-[var(--surface-container-low)]/60 hover:text-[var(--on-surface)]'
                  "
                >
                  <span
                    class="w-1.5 h-1.5 rounded-full shrink-0"
                    [style.background-color]="getRoadmapDotColor(rm.id)"
                    aria-hidden="true"
                  ></span>
                  <span class="truncate">{{ rm.title }}</span>
                  @if (rm.status === 'PAUSED') {
                    <span class="text-[11px] text-[var(--warning)] shrink-0">
                      &middot; Tạm dừng
                    </span>
                  }
                </button>
              }
            </div>
          }
        </div>

        <!-- Frame Body: Skeleton Loading / Empty State / Time Grid / List View -->
        @if (store.loading() && !store.weeklyData()) {
          <div
            class="p-5 space-y-4"
            aria-busy="true"
            aria-label="Đang tải thời khóa biểu"
            data-testid="schedule-skeleton-loader"
          >
            <div class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
              @for (col of skeletonCols; track col) {
                <div class="space-y-2.5">
                  <div class="h-8 rounded-md bg-[var(--surface-container-low)] animate-pulse"></div>
                  <div class="h-24 rounded-md bg-[var(--surface-container-low)] animate-pulse"></div>
                  <div class="h-16 rounded-md bg-[var(--surface-container-low)] animate-pulse"></div>
                </div>
              }
            </div>
          </div>
        } @else if (!store.loading() && store.items().length === 0 && !pageError()) {
          <div class="p-6 sm:p-10">
            <ff-empty-state
              data-testid="schedule-empty-state"
              icon="calendar"
              [title]="
                store.selectedRoadmapId()
                  ? 'Lộ trình này chưa có buổi học nào trong tuần'
                  : 'Tuần này chưa có buổi học nào được xếp lịch'
              "
              [description]="
                store.selectedRoadmapId()
                  ? 'Hãy chuyển sang tuần khác, bỏ bộ lọc lộ trình, hoặc tối ưu lại lịch để phân bổ các nhiệm vụ vào khung giờ rảnh.'
                  : 'Khởi tạo một lộ trình học tập mới với AI, hoặc kiểm tra danh sách nhiệm vụ Backlog để xếp lịch vào tuần này.'
              "
              actionLabel="Quản lý Lộ trình học"
              actionRouterLink="/roadmaps"
            >
              <a routerLink="/tasks" class="btn-pill-action outline no-underline">
                <lucide-icon name="check-circle-2" [size]="14" aria-hidden="true"></lucide-icon>
                <span>Mở danh sách Nhiệm vụ</span>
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
        } @else if (store.weeklyData()) {
          @if (store.viewMode() === 'list') {
            <ff-schedule-list-view
              [embedded]="true"
              [dayGroups]="store.dayGroups()"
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

    <!-- Block Inspector & Manual Reschedule Drawer -->
    <ff-schedule-block-drawer
      [visible]="store.selectedBlock() !== null"
      [block]="store.selectedBlock()"
      [submitting]="store.submitting()"
      [error]="blockDrawerError()"
      (visibleChange)="onBlockDrawerVisibleChange($event)"
      (reschedule)="onRescheduleBlock($event)"
      (moveToBacklog)="onMoveBlockToBacklog($event)"
      (startMvs)="onStartMvs($event)"
    />

    <!-- Schedule Adaptation, Budget, Pause/Resume & History Drawer -->
    <ff-schedule-adaptation-drawer
      [visible]="isAdaptationDrawerOpen()"
      [activeRoadmaps]="store.activeRoadmaps()"
      [pausedRoadmaps]="store.pausedRoadmaps()"
      [todayIncompleteCount]="store.todayIncompleteTaskIds().length"
      [hasStalledTodayTasks]="store.hasStalledTodayTasks()"
      [overdueRoadmapCounts]="store.overdueRoadmapCounts()"
      [changeLogs]="store.changeLogItems()"
      [activePauses]="store.activePauses()"
      [changesLoading]="store.changesLoading()"
      [submitting]="store.submitting()"
      [error]="adaptationDrawerError()"
      (visibleChange)="onAdaptationDrawerVisibleChange($event)"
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
  readonly calendarService = inject(CalendarIntegrationService);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });
  private readonly toast = inject(AppToastService);
  private readonly route = inject(ActivatedRoute);
  /** Actionable deadline overrun from the latest Domino Shift (UC-22); null when none. */
  readonly dominoOverrun = signal<DominoDeadlineOverrun | null>(null);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  readonly isAdaptationDrawerOpen = signal<boolean>(false);
  readonly isSyncDialogOpen = signal<boolean>(false);

  readonly skeletonCols: readonly number[] = [1, 2, 3, 4, 5, 6, 7];
  readonly viewModeTabs: readonly { mode: ScheduleViewMode; label: string; icon: string }[] = [
    { mode: 'week', label: 'Tuần', icon: 'columns-3' },
    { mode: 'day', label: 'Ngày', icon: 'calendar-days' },
    { mode: 'list', label: 'Danh sách', icon: 'list' },
  ];

  readonly totalWeekBlocksCount = computed(() =>
    this.store.items().filter((item) => item.block_status !== 'CANCELLED').length
  );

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
        ? 'Chế độ B'
        : mode === 'MODE_A'
          ? 'Chế độ A'
          : 'Khung giờ rảnh';
    let tz = 'Giờ địa phương';
    try {
      const resolved = Intl.DateTimeFormat().resolvedOptions().timeZone;
      if (resolved) tz = resolved;
    } catch {
      tz = 'Giờ địa phương';
    }
    return `${modeText} · ${tz}`;
  });

  readonly pageError = computed(() =>
    !this.isAdaptationDrawerOpen() && this.store.selectedBlock() === null
      ? this.store.error()
      : null
  );

  readonly blockDrawerError = computed(() =>
    this.store.selectedBlock() !== null ? this.store.error() : null
  );

  readonly adaptationDrawerError = computed(() =>
    this.isAdaptationDrawerOpen() ? this.store.error() : null
  );

  ngOnInit(): void {
    // Mobile-first friendly default: list view on <768px, week grid on larger viewports
    if (typeof window !== 'undefined' && window.innerWidth < 768) {
      this.store.setViewMode('list');
    }

    this.calendarService.checkUrlCallback(this.route, this.router);
    // Deep link from Roadmap Hub overrun notice: open the adaptation drawer (no auto side effect).
    if (this.route.snapshot.queryParamMap.get('adapt')) {
      this.openAdaptationDrawer();
    }
    this.calendarService.loadStatus().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
    this.store.loadRoadmaps().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
    this.reloadCurrentWeek();
  }

  reloadCurrentWeek(): void {
    this.store.loadWeeklySchedule().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  navigateWeek(delta: number): void {
    this.store.navigateWeek(delta).pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  resetToCurrentWeek(): void {
    this.store.resetToCurrentWeek().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  setViewMode(mode: ScheduleViewMode): void {
    this.store.setViewMode(mode);
  }

  selectRoadmapFilter(roadmapId: string | null): void {
    this.store.setSelectedRoadmap(roadmapId).pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  getRoadmapDotColor(roadmapId: string): string {
    return getRoadmapAccent(roadmapId).dotColor;
  }

  // Block Inspector Drawer
  onSelectBlock(item: WeeklyScheduleItemResponse): void {
    this.store.clearError();
    this.store.selectBlock(item.block_id);
  }

  onBlockDrawerVisibleChange(visible: boolean): void {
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
          // Error is displayed inside the block drawer via blockDrawerError()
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
            'Đã đưa về Backlog',
            'Nhiệm vụ đã được chuyển sang Hàng đợi Backlog.',
            { life: 4500 }
          );
          this.reloadCurrentWeek();
        },
        error: () => {
          // Error is displayed inside the block drawer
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
          this.toast.success('Bắt đầu phiên MVS', 'Đã mở phiên học tối thiểu 15 phút.', {
            life: 4500,
          });
          this.router.navigate(['/workspace'], { queryParams: { taskId } });
        },
        error: (err) => {
          const storeErr = this.store.error();
          const msg = storeErr?.message ?? 'Không thể khởi động phiên MVS.';
          this.toast.error('Không thể bắt đầu MVS', msg, {
            life: 4500,
            correlationId: storeErr?.correlationId,
            retryAfterSeconds: storeErr?.retryAfterSeconds,
          });
          void err;
        },
      });
  }

  // Adaptation Drawer
  openAdaptationDrawer(): void {
    this.store.clearError();
    this.isAdaptationDrawerOpen.set(true);
    this.loadChanges();
  }

  onAdaptationDrawerVisibleChange(visible: boolean): void {
    this.isAdaptationDrawerOpen.set(visible);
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
              ? `Đã chuyển ${movedCount} nhiệm vụ về Backlog (${skippedCount} nhiệm vụ bị bỏ qua do ràng buộc).`
              : `Đã chuyển ${movedCount} nhiệm vụ chưa hoàn thành hôm nay về Backlog.`;
          this.toast.success('Đã cập nhật lịch hôm nay', detail, { life: 4500 });
          this.reloadCurrentWeek();
          this.loadChanges();
        },
        error: () => {
          // Shown in drawer error banner
        },
      });
  }

  onReoptimizeRoadmap(roadmapId: string): void {
    this.store
      .reoptimizeRoadmap(roadmapId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.isAdaptationDrawerOpen.set(false);
          this.toast.success(
            'Đã tạo bản nháp tối ưu lịch (DRAFT)',
            'Chuyển sang trang Lộ trình để xem Diff và bấm Áp dụng (0 AI credit).',
            { life: 4500 }
          );
          this.router.navigate(['/roadmaps', roadmapId]);
        },
        error: () => {
          // Shown in drawer error banner
        },
      });
  }

  onTriggerOverdueRevise(roadmapId: string): void {
    this.store
      .triggerOverdueRevise(roadmapId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.isAdaptationDrawerOpen.set(false);
          this.toast.info(
            'Đã khởi tạo Phục hồi quá hạn AI (UC-23)',
            'AI đang tạo bản nháp (DRAFT) để bạn kiểm duyệt trước khi áp dụng.',
            { life: 4500 }
          );
          this.router.navigate(['/roadmaps', roadmapId]);
        },
        error: () => {
          // Shown in drawer error banner
        },
      });
  }

  onPauseRoadmap(payload: PauseRoadmapSubmitPayload): void {
    this.store
      .pauseRoadmap(payload.roadmapId, payload.request)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          const shiftedCount = res.domino_shift_summary?.affected_tasks_count ?? 0;
          this.toast.info(
            'Đã tạm dừng lộ trình (Domino Shift)',
            `Lộ trình "${res.title}" đã tạm dừng và tịnh tiến ${shiftedCount} nhiệm vụ (không tăng reschedule_count).`,
            { life: 4500 }
          );
          this.showDominoShiftWarningsToast(res);
          this.reloadCurrentWeek();
          this.loadChanges();
        },
        error: () => {
          // Shown in drawer error banner or Soft Overflow confirmation panel
        },
      });
  }

  onResumeRoadmap(payload: ResumeRoadmapSubmitPayload): void {
    this.store
      .resumeRoadmap(payload.roadmapId, payload.request)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          const shiftedCount = res.domino_shift_summary?.affected_tasks_count ?? 0;
          this.toast.success(
            'Đã tiếp tục lộ trình (Domino Shift)',
            `Lịch học của "${res.title}" đã được điều chỉnh (${shiftedCount} nhiệm vụ, không tăng reschedule_count).`,
            { life: 4500 }
          );
          this.showDominoShiftWarningsToast(res);
          this.reloadCurrentWeek();
          this.loadChanges();
        },
        error: () => {
          // Shown in drawer error banner or Soft Overflow confirmation panel
        },
      });
  }

  private showDominoShiftWarningsToast(res: DominoShiftRoadmapResponse): void {
    const outcome = buildDominoShiftOutcome(res);
    this.dominoOverrun.set(outcome.overrun);
    if (outcome.notes.length > 0) {
      this.toast.warn('Lưu ý sau Domino Shift', outcome.notes.join(' '), { life: 4500 });
    }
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
      'Xoay vòng liên kết WebCal?',
      'Liên kết WebCal cũ sẽ lập tức hết hiệu lực. Liên kết mới chỉ hiển thị một lần duy nhất.',
      'Xoay vòng liên kết',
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
            'Đã cấp liên kết WebCal mới',
            'Hãy sao chép liên kết ngay vì nó chỉ hiển thị một lần duy nhất.',
            { life: 4500 }
          );
        },
        error: () => {
          const storeErr = this.store.error();
          this.toast.error('Lỗi WebCal', storeErr?.message ?? 'Không thể tạo liên kết WebCal mới.', {
            life: 4500,
            correlationId: storeErr?.correlationId,
          });
        },
      });
  }

  confirmRevokeWebcal(): void {
    this.runWithConfirm(
      'Thu hồi liên kết WebCal?',
      'Mọi ứng dụng lịch đang đăng ký nguồn WebCal này sẽ không thể cập nhật lịch học nữa.',
      'Thu hồi',
      () => {
        this.store
          .revokeWebcalToken()
          .pipe(takeUntilDestroyed(this.destroyRef))
          .subscribe({
            next: () => {
              this.toast.info(
                'Đã thu hồi WebCal',
                'Liên kết đăng ký lịch đã bị vô hiệu hóa.',
                { life: 4500 }
              );
            },
            error: () => {
              const storeErr = this.store.error();
              this.toast.error(
                'Lỗi thu hồi WebCal',
                storeErr?.message ?? 'Không thể thu hồi liên kết WebCal.',
                {
                  life: 4500,
                  correlationId: storeErr?.correlationId,
                }
              );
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
          const storeErr = this.store.error();
          this.toast.error(
            'Lỗi xuất lịch .ics',
            storeErr?.message ?? 'Không thể tải tệp lịch .ics lúc này.',
            {
              life: 4500,
              correlationId: storeErr?.correlationId,
            }
          );
        },
      });
  }

  onWebcalCopied(): void {
    this.toast.success(
      'Đã sao chép liên kết WebCal',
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

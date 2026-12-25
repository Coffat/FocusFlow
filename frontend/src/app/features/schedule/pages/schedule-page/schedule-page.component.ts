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
import { DominoOutcomeNoticeComponent } from '@shared/ui/domino-outcome-notice/domino-outcome-notice.component';
import {
  DominoDeadlineOverrun,
  buildDominoShiftOutcome,
} from '@shared/ui/domino-outcome-notice/domino-outcome';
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
import { AppToastService } from '@core/services/app-toast.service';
import { CalendarIntegrationService } from '@core/services/calendar-integration.service';
import { EmptyStateComponent } from '@shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/ui/error-state/error-state.component';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import { ScheduleStore } from '../../data/schedule.store';
import {
  OverdueRevisePayload,
  PauseRoadmapSubmitPayload,
  RescheduleSubmitPayload,
  ResumeRoadmapSubmitPayload,
  ScheduleViewMode,
  WeeklyScheduleItemResponse,
  formatShortDayMonth,
  getISOWeekNumberFromIso,
  parseIsoDateKey,
} from '../../models/schedule.model';
import { ScheduleWeekGridComponent } from '../../ui/schedule-week-grid/schedule-week-grid.component';
import { ScheduleListViewComponent } from '../../ui/schedule-list-view/schedule-list-view.component';
import { ScheduleBlockDialogComponent } from '../../ui/dialogs/schedule-block-dialog/schedule-block-dialog.component';
import { ScheduleAdaptationDialogComponent } from '../../ui/dialogs/schedule-adaptation-dialog/schedule-adaptation-dialog.component';
import { ScheduleSyncDialogComponent } from '../../ui/dialogs/schedule-sync-dialog/schedule-sync-dialog.component';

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
    PageHeaderComponent,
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
  templateUrl: './schedule-page.component.html',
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
    const compact = this.initResponsiveViewMode();
    this.calendarService.checkUrlCallback(this.route, this.router);
    // Deep link from Roadmap Hub overrun notice: open the adaptation dialog (no auto side effect).
    if (this.route.snapshot.queryParamMap.get('adapt')) {
      this.openAdaptationDialog();
    }
    this.calendarService.loadStatus().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
    this.store.loadRoadmaps().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
    if (compact) {
      this.resetToCurrentWeek();
    } else {
      this.reloadCurrentWeek();
    }
  }

  private initResponsiveViewMode(): boolean {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return false;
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
    return mq.matches;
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
    this.store.loadOverdueCounts();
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

  onTriggerOverdueRevise({ roadmapId, disruptionCategory }: OverdueRevisePayload): void {
    this.store
      .triggerOverdueRevise(roadmapId, disruptionCategory)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.isAdaptationDialogOpen.set(false);
          this.toast.info(
            'AI đang tìm cách học bù',
            'Bạn sẽ xem bản nháp trước khi áp dụng.',
            { life: 4500 }
          );
          this.router.navigate(['/roadmaps', roadmapId], { queryParams: { view: 'draft' } });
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

import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  Archive,
  History,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  PlayCircle,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-angular';
import {
  ActivePauseItemResponse,
  DisruptionCategory,
  OverdueRevisePayload,
  PauseRoadmapRequest,
  PauseRoadmapSubmitPayload,
  ResumeRoadmapSubmitPayload,
  RoadmapResponse,
  ScheduleApiError,
  ScheduleChangeLogItemResponse,
  SoftOverflowWarningSchema,
  formatChangeActionVi,
  formatFullDateVi,
  getRoadmapAccent,
} from '../../../models/schedule.model';
import { addDaysToIsoDateUtc, formatIsoDateInTimeZone } from '@shared/utils/date-time';

type PendingDominoAction =
  | { kind: 'pause'; roadmapId: string; request: PauseRoadmapRequest }
  | { kind: 'resume'; roadmapId: string };

type AdaptationTab = 'optimize' | 'pause' | 'history';

@Component({
  selector: 'ff-schedule-adaptation-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Dialog, FormsModule, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Archive,
        History,
        PauseCircle,
        PlayCircle,
        RefreshCw,
        SlidersHorizontal,
        Sparkles,
      }),
    },
  ],
  styleUrl: './schedule-adaptation-dialog.component.scss',
  templateUrl: './schedule-adaptation-dialog.component.html',
})
export class ScheduleAdaptationDialogComponent {
  readonly visible = input<boolean>(false);
  readonly activeRoadmaps = input<RoadmapResponse[]>([]);
  readonly pausedRoadmaps = input<RoadmapResponse[]>([]);
  readonly todayIncompleteCount = input<number>(0);
  readonly hasStalledTodayTasks = input<boolean>(false);
  readonly overdueRoadmapCounts = input<Record<string, number>>({});
  readonly changeLogs = input<ScheduleChangeLogItemResponse[]>([]);
  readonly activePauses = input<ActivePauseItemResponse[]>([]);
  readonly changesLoading = input<boolean>(false);
  readonly submitting = input<boolean>(false);
  readonly error = input<ScheduleApiError | null>(null);
  readonly userTimezone = input<string | null>(null);

  readonly visibleChange = output<boolean>();
  readonly batchBacklog = output<boolean>();
  readonly reoptimize = output<string>();
  readonly overdueRevise = output<OverdueRevisePayload>();
  readonly pauseRoadmap = output<PauseRoadmapSubmitPayload>();
  readonly resumeRoadmap = output<ResumeRoadmapSubmitPayload>();
  readonly refreshChanges = output<void>();
  readonly clearError = output<void>();

  readonly allowStalledBatch = signal<boolean>(false);

  readonly disruptionReasons: readonly { value: DisruptionCategory; label: string }[] = [
    { value: 'UNEXPECTED_BUSY', label: 'Bận đột xuất' },
    { value: 'HARDER_THAN_EXPECTED', label: 'Bài khó hơn dự kiến' },
    { value: 'LOW_ENERGY', label: 'Mệt, khó tập trung' },
  ];
  readonly disruptionCategory = signal<DisruptionCategory | null>(null);

  readonly selectedActiveRoadmapId = linkedSignal<RoadmapResponse[], string>({
    source: this.activeRoadmaps,
    computation: (list, prev) => {
      if (prev && list.some((r) => r.id === prev.value)) {
        return prev.value;
      }
      return list[0]?.id ?? '';
    },
  });

  readonly pauseRoadmapId = linkedSignal<RoadmapResponse[], string>({
    source: this.activeRoadmaps,
    computation: (list, prev) => {
      if (prev && list.some((r) => r.id === prev.value)) {
        return prev.value;
      }
      return list[0]?.id ?? '';
    },
  });

  readonly selectedActiveRoadmap = computed<RoadmapResponse | null>(() => {
    const id = this.selectedActiveRoadmapId();
    return this.activeRoadmaps().find((r) => r.id === id) ?? null;
  });

  readonly activeTab = linkedSignal<
    { visible: boolean; pausedCount: number },
    AdaptationTab
  >({
    source: () => ({ visible: this.visible(), pausedCount: this.pausedRoadmaps().length }),
    computation: (src, prev) => {
      if (!src.visible) {
        return prev?.value ?? (src.pausedCount > 0 ? 'pause' : 'optimize');
      }
      if (!prev || prev.source.visible !== src.visible || (prev.source.pausedCount === 0 && src.pausedCount > 0)) {
        return src.pausedCount > 0 ? 'pause' : 'optimize';
      }
      return prev.value;
    },
  });

  readonly todayIso = computed<string>(() => {
    this.visible();
    return formatIsoDateInTimeZone(new Date(), this.userTimezone());
  });
  readonly pauseStartDate = linkedSignal<string, string>({
    source: this.todayIso,
    computation: (today) => today,
  });
  readonly pauseEndDate = linkedSignal<string, string>({
    source: this.todayIso,
    computation: (today) => addDaysToIsoDateUtc(today, 7),
  });
  readonly pauseReason = signal<string>('');

  readonly pendingDominoAction = linkedSignal<boolean, PendingDominoAction | null>({
    source: this.visible,
    computation: (isVisible, prev) => (isVisible ? (prev?.value ?? null) : null),
  });

  readonly softOverflowConfirmed = linkedSignal<
    { visible: boolean; error: ScheduleApiError | null },
    boolean
  >({
    source: () => ({ visible: this.visible(), error: this.error() }),
    computation: () => false,
  });

  readonly isSoftOverflowError = computed<boolean>(
    () => this.error()?.code === 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED'
  );

  readonly showSoftOverflowPanel = computed<boolean>(
    () => this.isSoftOverflowError() && this.pendingDominoAction() !== null
  );

  readonly softOverflowWarnings = computed<SoftOverflowWarningSchema[]>(() => {
    const err = this.error();
    if (err?.code !== 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED') {
      return [];
    }
    return err.softOverflowWarnings ?? [];
  });

  readonly pauseDateValidationError = computed<string | null>(() => {
    const start = this.pauseStartDate().trim();
    const end = this.pauseEndDate().trim();
    const today = this.todayIso();

    if (start && start < today) {
      return 'Ngày bắt đầu tạm dừng phải từ hôm nay trở đi.';
    }
    if (start && end && end < start) {
      return 'Ngày dự kiến học lại không được sớm hơn ngày bắt đầu tạm dừng.';
    }
    return null;
  });

  readonly selectedRoadmapOverdueCount = computed<number>(() => {
    const id = this.selectedActiveRoadmapId();
    if (!id) return 0;
    return this.overdueRoadmapCounts()[id] ?? 0;
  });

  readonly canTriggerOverdueRevise = computed<boolean>(() => {
    return Boolean(this.selectedActiveRoadmapId()) && this.selectedRoadmapOverdueCount() > 0;
  });

  toggleDisruption(value: DisruptionCategory): void {
    this.disruptionCategory.update((current) => (current === value ? null : value));
  }

  getOverdueCount(roadmapId: string): number {
    return this.overdueRoadmapCounts()[roadmapId] ?? 0;
  }

  getAccent(roadmapId: string): string {
    return getRoadmapAccent(roadmapId).dotColor;
  }

  getBudgetPercent(rm: RoadmapResponse): number {
    if (!rm.weekly_reschedule_budget || rm.weekly_reschedule_budget <= 0) return 0;
    return Math.min(100, Math.round((rm.weekly_reschedule_used / rm.weekly_reschedule_budget) * 100));
  }

  findPauseRecord(roadmapId: string): ActivePauseItemResponse | undefined {
    return this.activePauses().find((p) => p.roadmap_id === roadmapId);
  }

  formatDate(isoDate: string): string {
    return formatFullDateVi(isoDate);
  }

  formatAction(actionType: string): string {
    return formatChangeActionVi(actionType);
  }

  formatTimestamp(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
  }

  onDialogVisibleChange(nextVisible: boolean): void {
    if (!nextVisible) {
      this.resetSoftOverflowConfirmationState();
    }
    this.visibleChange.emit(nextVisible);
  }

  onSelectedRoadmapChange(roadmapId: string): void {
    this.selectedActiveRoadmapId.set(roadmapId);
    this.pauseRoadmapId.set(roadmapId);
    this.resetSoftOverflowConfirmationState();
  }

  onPauseRoadmapChange(roadmapId: string): void {
    this.onSelectedRoadmapChange(roadmapId);
  }

  onPauseStartDateChange(value: string): void {
    this.pauseStartDate.set(value);
    this.resetSoftOverflowConfirmationState();
  }

  onPauseEndDateChange(value: string): void {
    this.pauseEndDate.set(value);
    this.resetSoftOverflowConfirmationState();
  }

  onPauseReasonChange(value: string): void {
    this.pauseReason.set(value);
    this.resetSoftOverflowConfirmationState();
  }

  onClickResume(roadmapId: string): void {
    if (!roadmapId || this.submitting()) return;
    this.softOverflowConfirmed.set(false);
    this.pendingDominoAction.set({ kind: 'resume', roadmapId });
    this.resumeRoadmap.emit({
      roadmapId,
      request: { confirm_soft_overflow: false },
    });
  }

  onSubmitPause(): void {
    const id = this.pauseRoadmapId();
    if (!id || this.submitting() || this.pauseDateValidationError()) return;

    const request: PauseRoadmapRequest = {
      pause_start_date: this.pauseStartDate() || null,
      pause_end_date: this.pauseEndDate() || null,
      reason: this.pauseReason().trim() || null,
      confirm_soft_overflow: false,
    };

    this.softOverflowConfirmed.set(false);
    this.pendingDominoAction.set({ kind: 'pause', roadmapId: id, request });
    this.pauseRoadmap.emit({ roadmapId: id, request });
  }

  onConfirmSoftOverflow(): void {
    const pending = this.pendingDominoAction();
    if (!pending || !this.softOverflowConfirmed() || this.submitting()) return;

    if (pending.kind === 'pause') {
      const confirmedRequest: PauseRoadmapRequest = {
        ...pending.request,
        confirm_soft_overflow: true,
      };
      this.pauseRoadmap.emit({
        roadmapId: pending.roadmapId,
        request: confirmedRequest,
      });
      return;
    }

    this.resumeRoadmap.emit({
      roadmapId: pending.roadmapId,
      request: { confirm_soft_overflow: true },
    });
  }

  private resetSoftOverflowConfirmationState(): void {
    const hadSoftOverflowError = this.isSoftOverflowError();
    this.softOverflowConfirmed.set(false);
    this.pendingDominoAction.set(null);
    if (hadSoftOverflowError) {
      this.clearError.emit();
    }
  }
}

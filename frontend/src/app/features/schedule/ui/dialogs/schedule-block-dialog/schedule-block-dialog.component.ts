import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  linkedSignal,
  output,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  Archive,
  CalendarClock,
  CheckCircle2,
  Clock,
  Lock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  Play,
  RefreshCw,
  ShieldCheck,
  Target,
  Zap,
} from 'lucide-angular';
import {
  RescheduleSubmitPayload,
  ScheduleApiError,
  WeeklyScheduleItemResponse,
  extractLocalDateFromItem,
  formatBlockTypeVi,
  formatFullDateVi,
  formatLocalTime,
  formatLocalTimeRange,
  formatSyncStatusVi,
  getRoadmapAccent,
} from '../../../models/schedule.model';
import { TaskResourceListComponent } from '@shared/ui/task-resource-list/task-resource-list.component';
import { normalizeTaskResources } from '@shared/ui/task-resource-list/task-resource.utils';

function toLocalIsoDateTime(dateStr: string, timeStr: string): string | null {
  if (!dateStr || !timeStr) return null;
  const dt = new Date(`${dateStr}T${timeStr}:00`);
  if (Number.isNaN(dt.getTime())) return null;
  return dt.toISOString();
}

@Component({
  selector: 'ff-schedule-block-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Dialog, FormsModule, RouterLink, LucideAngularModule, TaskResourceListComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Archive,
        CalendarClock,
        CheckCircle2,
        Clock,
        Lock,
        PauseCircle,
        Play,
        RefreshCw,
        ShieldCheck,
        Target,
        Zap,
      }),
    },
  ],
  styleUrl: './schedule-block-dialog.component.scss',
  templateUrl: './schedule-block-dialog.component.html',
})
export class ScheduleBlockDialogComponent {
  readonly visible = input<boolean>(false);
  readonly block = input<WeeklyScheduleItemResponse | null>(null);
  readonly submitting = input<boolean>(false);
  readonly error = input<ScheduleApiError | null>(null);

  readonly visibleChange = output<boolean>();
  readonly reschedule = output<RescheduleSubmitPayload>();
  readonly moveToBacklog = output<RescheduleSubmitPayload>();
  readonly startMvs = output<WeeklyScheduleItemResponse>();

  readonly editingTime = linkedSignal({
    source: () => [this.block()?.task_id, this.visible()] as const,
    computation: () => false,
  });

  readonly rescheduleDate = linkedSignal<WeeklyScheduleItemResponse | null, string>({
    source: this.block,
    computation: (b) => (b ? extractLocalDateFromItem(b) : ''),
  });

  readonly rescheduleStart = linkedSignal<WeeklyScheduleItemResponse | null, string>({
    source: this.block,
    computation: (b) => (b ? formatLocalTime(b.start_time) : '19:00'),
  });

  readonly rescheduleEnd = linkedSignal<WeeklyScheduleItemResponse | null, string>({
    source: this.block,
    computation: (b) => (b ? formatLocalTime(b.end_time) : '19:45'),
  });

  readonly rescheduleReason = linkedSignal<WeeklyScheduleItemResponse | null, string>({
    source: this.block,
    computation: () => '',
  });

  readonly confirmSoftOverflow = linkedSignal<WeeklyScheduleItemResponse | null, boolean>({
    source: this.block,
    computation: () => false,
  });

  readonly allowStalledCommitment = linkedSignal<WeeklyScheduleItemResponse | null, boolean>({
    source: this.block,
    computation: () => false,
  });

  readonly accentColor = computed(() => {
    const b = this.block();
    return b ? getRoadmapAccent(b.roadmap_id).dotColor : 'var(--primary)';
  });

  readonly formattedDate = computed(() => {
    const b = this.block();
    return b ? formatFullDateVi(extractLocalDateFromItem(b)) : '';
  });

  readonly formattedTimeRange = computed(() => {
    const b = this.block();
    return b ? formatLocalTimeRange(b.start_time, b.end_time) : '';
  });

  readonly blockTypeLabel = computed(() => {
    const b = this.block();
    return b ? formatBlockTypeVi(b.block_type) : '';
  });

  readonly syncStatusLabel = computed(() => {
    const b = this.block();
    return b ? formatSyncStatusVi(b.sync_status) : '';
  });

  readonly hasTaskResources = computed<boolean>(
    () => normalizeTaskResources(this.block()?.task?.learning_resources).length > 0
  );

  readonly isCompleted = computed(() => {
    const b = this.block();
    if (!b) return false;
    return b.block_status === 'COMPLETED' || b.task?.status === 'COMPLETED';
  });

  readonly isStalled = computed(() => {
    const b = this.block();
    if (!b) return false;
    return Boolean(b.task?.is_stalled || (b.task?.reschedule_count ?? 0) >= 3);
  });

  readonly canMutate = computed(() => {
    const b = this.block();
    if (!b || !b.task_id) return false;
    return !this.isCompleted() && b.block_status !== 'CANCELLED';
  });

  readonly canSubmitReschedule = computed(() => {
    if (this.submitting() || !this.canMutate()) return false;
    if (!this.rescheduleDate()) return false;
    if (this.isStalled() && !this.allowStalledCommitment()) return false;
    return true;
  });

  onSubmitReschedule(): void {
    const b = this.block();
    if (!b?.task_id || !this.canSubmitReschedule()) return;

    const dateVal = this.rescheduleDate();
    this.reschedule.emit({
      taskId: b.task_id,
      request: {
        scheduled_date: dateVal,
        scheduled_start: toLocalIsoDateTime(dateVal, this.rescheduleStart()),
        scheduled_end: toLocalIsoDateTime(dateVal, this.rescheduleEnd()),
        reason: this.rescheduleReason().trim() || null,
        allow_stalled_commitment: this.allowStalledCommitment(),
        confirm_soft_overflow: this.confirmSoftOverflow(),
      },
    });
  }

  onMoveToBacklog(): void {
    const b = this.block();
    if (!b?.task_id || this.submitting()) return;

    this.moveToBacklog.emit({
      taskId: b.task_id,
      request: {
        scheduled_date: null,
        scheduled_start: null,
        scheduled_end: null,
        reason: 'Đưa vào Hàng chờ từ Thời khóa biểu',
        allow_stalled_commitment: false,
        confirm_soft_overflow: false,
      },
    });
  }
}

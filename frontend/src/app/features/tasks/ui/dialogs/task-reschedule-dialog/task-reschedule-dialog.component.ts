import {
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  Calendar,
  Inbox,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  Trash2,
} from 'lucide-angular';
import { ReopenSuggestion, dateInZone, zonedDateTime } from '../../../models/reopen-suggestion';
import { AppConfirmService } from '@core/services/app-confirm.service';
import {
  RescheduleTaskRequest,
  TaskApiError,
  TaskResponse,
  canSplitTask,
  formatTimeInputFromIso,
  isTaskStalled,
  toLocalIsoDateTime,
} from '../../../models/task.model';

@Component({
  selector: 'ff-task-reschedule-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, Dialog, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Calendar,
        Inbox,
        PauseCircle,
        Trash2,
      }),
    },
  ],
  templateUrl: './task-reschedule-dialog.component.html',
})
export class TaskRescheduleDialogComponent {
  private readonly appConfirm = inject(AppConfirmService);
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly dialogRef = viewChild(Dialog);

  readonly visible = input<boolean>(false);
  readonly task = input<TaskResponse | null>(null);
  readonly timezone = input('');
  readonly suggestions = input<ReopenSuggestion[]>([]);
  readonly suggestionStatus = input('');
  protected readonly selectedSlot = computed(() => this.suggestions().find(slot =>
    slot.date === this.scheduledDate() && slot.start === this.startTime() && slot.end === this.endTime()));

  protected useSuggestion(slot: ReopenSuggestion): void {
    this.scheduledDate.set(slot.date);
    this.startTime.set(slot.start);
    this.endTime.set(slot.end);
    this.confirmSoftOverflow.set(false);
  }

  readonly submitting = input<boolean>(false);
  readonly apiError = input<TaskApiError | null>(null);

  readonly visibleChange = output<boolean>();
  readonly submitReschedule = output<{ taskId: string; payload: RescheduleTaskRequest }>();
  readonly requestCancelTask = output<TaskResponse>();
  readonly requestSplitTask = output<TaskResponse>();

  protected readonly scheduledDate = signal<string>('');
  protected readonly startTime = signal<string>('19:00');
  protected readonly endTime = signal<string>('19:45');
  protected readonly reason = signal<string>('');
  protected readonly allowStalledCommitment = signal<boolean>(false);
  protected readonly confirmSoftOverflow = signal<boolean>(false);
  private readonly initialSnapshot = signal<{ date: string; start: string; end: string }>({
    date: '',
    start: '19:00',
    end: '19:45',
  });

  protected readonly stalled = computed(() => {
    const t = this.task();
    return t ? isTaskStalled(t) : false;
  });

  protected readonly splittable = computed(() => {
    const t = this.task();
    return t ? canSplitTask(t) : false;
  });

  protected readonly isSoftOverflowError = computed(
    () => this.apiError()?.code === 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED'
  );

  protected readonly isTimeRangeInvalid = computed(() => {
    const start = this.startTime();
    const end = this.endTime();
    return !this.selectedSlot() && Boolean(start && end && start >= end);
  });

  protected readonly isDirty = computed<boolean>(() => {
    const init = this.initialSnapshot();
    return (
      this.scheduledDate() !== init.date ||
      this.startTime() !== init.start ||
      this.endTime() !== init.end ||
      this.reason().trim().length > 0 ||
      this.allowStalledCommitment() ||
      this.confirmSoftOverflow()
    );
  });

  protected readonly canReschedule = computed(() => {
    if (!this.scheduledDate().trim()) {
      return false;
    }
    if (this.isTimeRangeInvalid()) {
      return false;
    }
    if (this.stalled() && !this.allowStalledCommitment()) {
      return false;
    }
    return true;
  });

  constructor() {
    effect(() => {
      const open = this.visible();
      const target = this.task();
      if (open && target) {
        untracked(() => {
          const zone = this.timezone();
          const today = zone ? dateInZone(new Date(), zone) : new Date().toISOString().slice(0, 10);
          const clock = (value: string | null | undefined, fallback: string) => zone && value
            ? new Intl.DateTimeFormat('en-GB', { timeZone: zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(value))
            : formatTimeInputFromIso(value, fallback);
          const date = target.scheduled_date ?? today;
          const start = clock(target.scheduled_start, '19:00');
          const end = clock(target.scheduled_end, '19:45');
          this.initialSnapshot.set({ date, start, end });
          this.scheduledDate.set(date);
          this.startTime.set(start);
          this.endTime.set(end);
          this.reason.set('');
          this.allowStalledCommitment.set(false);
          this.confirmSoftOverflow.set(false);
        });
      }
    });
  }

  protected async onDialogVisibleChange(next: boolean): Promise<void> {
    if (next) {
      this.visibleChange.emit(true);
      return;
    }
    if (this.isDirty()) {
      const confirmed = await this.appConfirm.confirmDiscardUnsaved();
      if (!confirmed) {
        const dlg = this.dialogRef();
        if (dlg) {
          dlg.visible = true;
        }
        this.cdr.markForCheck();
        return;
      }
    }
    this.visibleChange.emit(false);
  }

  protected onStalledCommitmentChange(event: Event): void {
    const inputEl = event.target as HTMLInputElement | null;
    this.allowStalledCommitment.set(Boolean(inputEl?.checked));
  }

  protected onSoftOverflowChange(event: Event): void {
    const inputEl = event.target as HTMLInputElement | null;
    this.confirmSoftOverflow.set(Boolean(inputEl?.checked));
  }

  protected onSubmitNewDate(task: TaskResponse): void {
    if (!this.canReschedule()) {
      return;
    }
    const date = this.scheduledDate().trim();
    const iso = (value: string) => this.timezone() && value
      ? zonedDateTime(date, value, this.timezone()).toISOString() : toLocalIsoDateTime(date, value);
    const selected = this.selectedSlot();
    this.submitReschedule.emit({
      taskId: task.id,
      payload: {
        scheduled_date: date,
        scheduled_start: selected?.startIso ?? iso(this.startTime()),
        scheduled_end: selected?.endIso ?? iso(this.endTime()),
        reason: this.reason().trim() || null,
        allow_stalled_commitment: this.allowStalledCommitment(),
        confirm_soft_overflow: this.confirmSoftOverflow(),
      },
    });
  }

  protected onMoveToBacklog(task: TaskResponse): void {
    this.submitReschedule.emit({
      taskId: task.id,
      payload: {
        scheduled_date: null,
        scheduled_start: null,
        scheduled_end: null,
        reason: this.reason().trim() || 'Chuyển vào Hàng chờ ưu tiên',
        allow_stalled_commitment: true,
        confirm_soft_overflow: false,
      },
    });
  }

  protected onCancelFromStalled(task: TaskResponse): void {
    this.visibleChange.emit(false);
    this.requestCancelTask.emit(task);
  }
}

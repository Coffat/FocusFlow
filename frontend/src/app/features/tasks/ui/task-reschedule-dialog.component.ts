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
import { ReopenSuggestion, dateInZone, zonedDateTime } from '../models/reopen-suggestion';
import { AppConfirmService } from '../../../core/services/app-confirm.service';
import {
  RescheduleTaskRequest,
  TaskApiError,
  TaskResponse,
  formatTimeInputFromIso,
  isTaskStalled,
  toLocalIsoDateTime,
} from '../models/task.model';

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
  template: `
    <p-dialog
      [visible]="visible()"
      (visibleChange)="onDialogVisibleChange($event)"
      [modal]="true"
      [draggable]="false"
      [resizable]="false"
      [dismissableMask]="true"
      [style]="{ width: 'min(94vw, 33rem)' }"
      [header]="stalled() ? 'Xử lý nhiệm vụ bị trì hoãn nhiều lần' : 'Dời lịch hoặc đưa vào Hàng chờ'"
      data-testid="reschedule-task-dialog"
    >
      @if (task(); as current) {
        <div class="space-y-4 pt-1">
          <div class="p-3 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] space-y-0.5">
            <p class="ff-eyebrow">Nhiệm vụ đang điều chỉnh</p>
            <p class="text-sm font-medium text-[var(--on-surface)]">{{ current.title }}</p>
            <p class="ff-tabular text-[11px] text-[var(--on-surface-variant)]">
              Thời lượng: {{ current.estimated_minutes }} phút &bull; Đã dời: {{ current.reschedule_count }} lần
            </p>
          </div>

          <!-- STALLED Intervention Banner (3 clear choices) -->
          @if (stalled()) {
            <div
              data-testid="stalled-intervention-box"
              class="p-3.5 rounded-xl border border-[var(--intelligence)]/40 bg-[var(--intelligence-soft)] space-y-2.5 text-xs text-[var(--on-surface)]"
            >
              <div class="font-semibold text-[var(--intelligence)] flex items-center gap-1.5">
                <lucide-icon name="pause-circle" [size]="14" aria-hidden="true"></lucide-icon>
                <span>Khóa dời tự động — Cần can thiệp rõ ràng (đã dời {{ current.reschedule_count }} lần)</span>
              </div>
              <p class="leading-relaxed text-[var(--on-surface-variant)]">
                Hãy chọn 1 trong 3 hướng xử lý: <strong>(1) Cam kết học lại</strong> với khung giờ cụ thể,
                <strong>(2) Đưa vào Hàng chờ ưu tiên</strong> để tạm giải phóng lịch, hoặc
                <strong>(3) Hủy nhiệm vụ</strong> nếu không còn phù hợp.
              </p>
              <label class="flex items-start gap-2 cursor-pointer pt-0.5">
                <input
                  type="checkbox"
                  data-testid="stalled-recommit-checkbox"
                  [checked]="allowStalledCommitment()"
                  (change)="onStalledCommitmentChange($event)"
                  class="mt-0.5 h-4 w-4 accent-[var(--intelligence)]"
                />
                <span class="font-medium">
                  Tôi cam kết hoàn thành nhiệm vụ này trong khung giờ mới đã chọn.
                </span>
              </label>
              @if (!allowStalledCommitment()) {
                <p
                  data-testid="stalled-recommit-hint"
                  class="text-[11px] font-medium text-[var(--warning)]"
                >
                  Cần tích chọn cam kết ở trên để mở khóa nút "Cam kết &amp; Dời lịch", hoặc chọn "Đưa vào Hàng chờ" / "Hủy nhiệm vụ".
                </p>
              }
            </div>
          }

          @if (apiError(); as err) {
            <div
              role="alert"
              data-testid="reschedule-error-alert"
              class="p-3 rounded-lg border text-xs space-y-1"
              [class]="
                isSoftOverflowError()
                  ? 'border-[var(--warning)]/50 bg-[var(--warning-soft)] text-[var(--on-surface)]'
                  : 'border-[var(--error)]/40 bg-[var(--error-soft)] text-[var(--error)]'
              "
            >
              <div class="font-semibold flex items-center gap-1.5">
                <lucide-icon name="alert-triangle" [size]="13" aria-hidden="true"></lucide-icon>
                <span>{{ err.message }}</span>
              </div>
            </div>
          }

          @if (suggestionStatus()) {
            <p role="status" class="text-sm">{{ suggestionStatus() }}</p>
          } @else if (suggestions().length) {
            <fieldset class="grid gap-2">
              <legend class="mb-2 text-sm font-medium">Giờ học gợi ý</legend>
              @for (slot of suggestions(); track slot.startIso) {
                <button type="button" class="rounded-lg border border-[var(--hairline)] px-3 py-2 text-left text-sm hover:bg-[var(--surface-container)]"
                  (click)="useSuggestion(slot)" [attr.aria-pressed]="selectedSlot() === slot">
                  {{ slot.date }} · {{ slot.start }}–{{ slot.end }}{{ slot.end <= slot.start ? ' (hôm sau)' : '' }}
                  <small class="block text-[var(--on-surface-variant)]">{{ slot.reason }}</small>
                </button>
              }
            </fieldset>
          }
          <!-- Date & Time form -->
          <div class="space-y-3">
            <div class="space-y-1">
              <label for="reschedule-date-input" class="block text-xs font-semibold text-[var(--on-surface)]">
                Ngày học mới
              </label>
              <input
                id="reschedule-date-input"
                type="date"
                data-testid="reschedule-date-input"
                [ngModel]="scheduledDate()"
                (ngModelChange)="scheduledDate.set($event)"
                class="ff-tabular w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
              />
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div class="space-y-1">
                <label for="reschedule-start-input" class="block text-xs font-semibold text-[var(--on-surface)]">
                  Giờ bắt đầu
                </label>
                <input
                  id="reschedule-start-input"
                  type="time"
                  [ngModel]="startTime()"
                  (ngModelChange)="startTime.set($event)"
                  class="ff-tabular w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
                />
              </div>
              <div class="space-y-1">
                <label for="reschedule-end-input" class="block text-xs font-semibold text-[var(--on-surface)]">
                  Giờ kết thúc
                </label>
                <input
                  id="reschedule-end-input"
                  type="time"
                  [ngModel]="endTime()"
                  (ngModelChange)="endTime.set($event)"
                  class="ff-tabular w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
                />
              </div>
              @if (isTimeRangeInvalid()) {
                <p
                  role="alert"
                  data-testid="reschedule-time-error"
                  class="col-span-2 text-[11px] text-[var(--error)]"
                >
                  Giờ kết thúc phải sau giờ bắt đầu.
                </p>
              }
            </div>

            <div class="space-y-1">
              <label for="reschedule-reason-input" class="block text-xs font-semibold text-[var(--on-surface)]">
                Lý do dời lịch (tùy chọn)
              </label>
              <input
                id="reschedule-reason-input"
                type="text"
                [ngModel]="reason()"
                (ngModelChange)="reason.set($event)"
                placeholder="Ví dụ: Chuyển sang tối mai để đủ tập trung"
                class="w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)]/70 focus:outline-none focus:border-[var(--primary)]"
              />
            </div>

            <label
              class="flex items-start gap-2.5 p-2.5 rounded-lg border text-xs cursor-pointer"
              [class]="
                isSoftOverflowError()
                  ? 'border-[var(--warning)] bg-[var(--warning-soft)] text-[var(--on-surface)]'
                  : 'border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-[var(--on-surface-variant)]'
              "
            >
              <input
                type="checkbox"
                [checked]="confirmSoftOverflow()"
                (change)="onSoftOverflowChange($event)"
                class="mt-0.5 h-4 w-4 accent-[var(--primary)]"
              />
              <span class="leading-snug">
                Xác nhận cho phép <strong>nới thêm tối đa 30 phút cuối ngày</strong> nếu khung giờ vượt nhẹ quỹ giờ rảnh.
              </span>
            </label>
          </div>

          <!-- Footer Actions: Backlog, Cancel (for stalled), Re-commit / Save -->
          <div class="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[var(--outline-variant)]">
            <div class="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                data-testid="move-to-backlog-btn"
                [disabled]="submitting()"
                (click)="onMoveToBacklog(current)"
                class="btn-pill-action outline"
              >
                <lucide-icon name="inbox" [size]="13" aria-hidden="true"></lucide-icon>
                <span>Đưa vào Hàng chờ</span>
              </button>

              @if (stalled()) {
                <button
                  type="button"
                  data-testid="stalled-cancel-task-btn"
                  [disabled]="submitting()"
                  (click)="onCancelFromStalled(current)"
                  class="btn-pill-action outline !border-[var(--error)]/40 !text-[var(--error)] hover:!bg-[var(--error-soft)]"
                >
                  <lucide-icon name="trash-2" [size]="13" aria-hidden="true"></lucide-icon>
                  <span>Hủy nhiệm vụ</span>
                </button>
              }
            </div>

            <button
              type="button"
              data-testid="submit-reschedule-btn"
              [disabled]="submitting() || !canReschedule()"
              (click)="onSubmitNewDate(current)"
              class="btn-pill-action primary"
            >
              <lucide-icon name="calendar" [size]="13" aria-hidden="true"></lucide-icon>
              <span>
                {{
                  submitting()
                    ? 'Đang lưu...'
                    : stalled()
                      ? 'Cam kết & Dời lịch'
                      : 'Lưu lịch mới'
                }}
              </span>
            </button>
          </div>
        </div>
      }
    </p-dialog>
  `,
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

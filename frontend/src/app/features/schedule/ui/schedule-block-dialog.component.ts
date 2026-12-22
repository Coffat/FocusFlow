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
} from '../models/schedule.model';
import { TaskResourceListComponent } from '../../../shared/components/task-resource-list/task-resource-list.component';
import { normalizeTaskResources } from '../../../shared/components/task-resource-list/task-resource.utils';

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
  styles: [`
    .btn-pill-action { min-height: 44px; border-radius: 0.5rem; }
    :host ::ng-deep .ff-schedule-dialog {
      width: min(34rem, calc(100vw - 1.5rem));
      max-height: calc(100dvh - 2rem);
      background: var(--surface-container-lowest);
      color: var(--on-surface);
      border: 1px solid var(--outline-variant);
      border-radius: 1rem;
      overflow: hidden;
    }
    :host ::ng-deep .ff-schedule-dialog .p-dialog-header {
      padding: 18px 20px 14px;
      border-bottom-width: 1px;
      border-bottom-style: solid;
      border-bottom-color: var(--hairline);
      align-items: flex-start;
    }
    :host ::ng-deep .ff-schedule-dialog .p-dialog-content {
      padding: 16px 20px 20px;
    }
    :host ::ng-deep .ff-schedule-dialog .p-dialog-footer {
      padding: 12px 20px 16px;
      border-top-width: 1px;
      border-top-style: solid;
      border-top-color: var(--hairline);
      background: var(--surface-container-lowest);
    }
  `],
  template: `
    <p-dialog
      [visible]="visible()"
      (visibleChange)="visibleChange.emit($event)"
      [draggable]="false"
      [resizable]="false"
      [modal]="true"
      [closeOnEscape]="true"
      [blockScroll]="true"
      closeAriaLabel="Đóng chi tiết buổi học"
      styleClass="ff-schedule-dialog"
      data-testid="schedule-block-dialog"
    >
      <ng-template #header let-titleId="ariaLabelledBy">
        @if (block(); as b) {
          <div class="min-w-0 pr-2">
            <div class="flex items-center gap-2 mb-1">
              <span
                class="w-2 h-2 rounded-full shrink-0"
                [style.background-color]="accentColor()"
                aria-hidden="true"
              ></span>
              <span class="text-sm font-medium text-[var(--on-surface-variant)] truncate">{{ b.roadmap_title }}</span>
            </div>
            <h2 [id]="titleId" class="text-lg font-semibold text-[var(--on-surface)] leading-snug">
              {{ b.task?.title ?? b.roadmap_title }}
            </h2>
          </div>
        }
      </ng-template>

      @if (block(); as b) {
        <div class="divide-y divide-[var(--hairline)] pt-1 pb-2">
          <!-- Meta Summary Strip (flat hairline section) -->
          <div class="pb-4 space-y-2">
            <div class="flex flex-wrap items-center justify-between gap-2 text-sm">
              <div class="flex items-center gap-1.5 font-medium text-[var(--on-surface)]">
                <lucide-icon name="clock" [size]="14" class="text-[var(--primary)]" aria-hidden="true"></lucide-icon>
                <span class="ff-tabular">{{ formattedDate() }}</span>
                <span aria-hidden="true">&middot;</span>
                <span class="ff-tabular">{{ formattedTimeRange() }}</span>
              </div>
              <span class="ff-tabular font-semibold text-[var(--primary)]">
                {{ b.scheduled_duration_minutes }} phút
              </span>
            </div>

            <div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[var(--on-surface-variant)]">
              <span>{{ blockTypeLabel() }}</span>
              <span aria-hidden="true">&middot;</span>
              <span class="inline-flex items-center gap-1">
                <lucide-icon name="refresh-cw" [size]="11" aria-hidden="true"></lucide-icon>
                <span>{{ syncStatusLabel() }}</span>
              </span>
              @if (b.is_protected) {
                <span aria-hidden="true">&middot;</span>
                <span class="inline-flex items-center gap-1 text-[var(--primary)] font-medium">
                  <lucide-icon name="shield-check" [size]="12" aria-hidden="true"></lucide-icon>
                  <span>Khung bảo vệ</span>
                </span>
              }
              @if (isCompleted()) {
                <span aria-hidden="true">&middot;</span>
                <span class="inline-flex items-center gap-1 text-[var(--primary)] font-semibold">
                  <lucide-icon name="check-circle-2" [size]="12" aria-hidden="true"></lucide-icon>
                  <span>Đã hoàn thành</span>
                </span>
              }
            </div>
          </div>

          <!-- Status Warnings (Overdue / Blocked / Stalled) -->
          @if (!isCompleted() && (b.task?.is_overdue || b.task?.is_blocked || isStalled())) {
            <div class="py-4 space-y-2.5">
              @if (b.task?.is_overdue) {
                <div
                  role="status"
                  class="p-3 rounded-lg border border-[var(--error)]/35 bg-[var(--error-soft)] text-xs text-[var(--error)] flex items-start gap-2"
                >
                  <lucide-icon name="alert-triangle" [size]="14" class="shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                  <div>
                    <div class="font-semibold">Nhiệm vụ đã quá hạn</div>
                    <p class="mt-0.5 opacity-90">
                      Hệ thống không tự động dời lịch nhiệm vụ quá hạn. Bạn có thể dời lịch thủ công bên dưới hoặc dùng Phục hồi quá hạn bằng AI.
                    </p>
                  </div>
                </div>
              }

              @if (b.task?.is_blocked) {
                <div
                  role="status"
                  class="p-3 rounded-lg border border-[var(--warning)]/35 bg-[var(--warning-soft)] text-xs text-[var(--warning)] flex items-start gap-2"
                >
                  <lucide-icon name="lock" [size]="14" class="shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                  <div>
                    <div class="font-semibold">Đang bị chặn bởi nhiệm vụ tiên quyết</div>
                    <p class="mt-0.5 opacity-90">
                      Hãy hoàn thành {{ b.task?.predecessor_ids?.length || 1 }} nhiệm vụ tiên quyết trước khi học phần này.
                    </p>
                  </div>
                </div>
              }

              @if (isStalled()) {
                <div
                  role="status"
                  class="p-3 rounded-lg border border-[var(--sched-slate,#475569)]/30 bg-[var(--sched-slate-soft,rgba(71,85,105,0.085))] text-xs text-[var(--sched-slate,#475569)] flex items-start gap-2"
                >
                  <lucide-icon name="pause-circle" [size]="14" class="shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                  <div>
                    <div class="font-semibold">
                      Nhiệm vụ đang đình trệ — đã dời {{ b.task?.reschedule_count ?? 3 }} lần
                    </div>
                    <p class="mt-0.5 opacity-90">
                      Dời lịch tự động tạm khóa với bài học đã hoãn nhiều lần. Hãy thử bắt đầu Học nhanh 15 phút để phá vỡ sức ì, hoặc xác nhận cam kết khi dời thủ công.
                    </p>
                  </div>
                </div>
              }
            </div>
          }

          @if (!editingTime()) {
            <!-- Primary Study Actions -->
            @if (canMutate()) {
              <div class="py-4 flex flex-wrap items-center gap-2">
                <a
                  [routerLink]="['/workspace']"
                  [queryParams]="{ taskId: b.task_id }"
                  class="btn-pill-action primary flex-1 no-underline"
                  data-testid="block-start-study-btn"
                >
                  <lucide-icon name="play" [size]="14" aria-hidden="true"></lucide-icon>
                  <span>Vào học</span>
                </a>

                <button
                  type="button"
                  class="btn-pill-action outline flex-1"
                  [disabled]="submitting()"
                  (click)="startMvs.emit(b)"
                  data-testid="block-start-mvs-btn"
                >
                  <lucide-icon name="zap" [size]="14" class="text-[var(--sched-amber,var(--warning))]" aria-hidden="true"></lucide-icon>
                  <span>Học nhanh 15 phút</span>
                </button>
              </div>
            }

            <!-- Placement Rationale -->
            @if (b.placement_rationale) {
              <section class="py-4 space-y-1.5">
                <h3 class="text-sm font-medium text-[var(--on-surface-variant)]">Lý do sắp lịch</h3>
                <p class="text-xs leading-relaxed text-[var(--on-surface-variant)]">
                  {{ b.placement_rationale }}
                </p>
              </section>
            }

            <!-- Learning Outcomes & Completion Criteria -->
            @if ((b.task?.learning_outcomes?.length ?? 0) > 0 || b.task?.completion_criteria) {
              <section class="py-4 space-y-2">
                <h3 class="text-sm font-medium text-[var(--on-surface-variant)] flex items-center gap-1.5">
                  <lucide-icon name="target" [size]="12" aria-hidden="true"></lucide-icon>
                  <span>Mục tiêu đầu ra</span>
                </h3>
                <div class="space-y-2 text-xs text-[var(--on-surface)]">
                  @if ((b.task?.learning_outcomes?.length ?? 0) > 0) {
                    <ul class="list-disc list-inside space-y-1 text-[var(--on-surface-variant)]">
                      @for (outcome of b.task?.learning_outcomes ?? []; track $index) {
                        <li>{{ outcome }}</li>
                      }
                    </ul>
                  }
                  @if (b.task?.completion_criteria) {
                    <div class="pt-1.5 text-[var(--on-surface-variant)]">
                      <span class="font-semibold text-[var(--on-surface)]">Tiêu chí hoàn thành: </span>
                      {{ b.task?.completion_criteria }}
                    </div>
                  }
                </div>
              </section>
            }

            <!-- Task Learning Resources -->
            @if (hasTaskResources()) {
              <section data-testid="block-task-resources" class="py-4 space-y-2">
                <ff-task-resource-list
                  [resources]="b.task?.learning_resources"
                  mode="list"
                  heading="Tài liệu học tập"
                />
              </section>
            }

          }

          @if (canMutate() && editingTime()) {
            <section class="pt-4 space-y-3">
              <h3 class="font-semibold text-base">Chọn giờ học mới</h3>
              @if (error(); as err) {
                <div
                  role="alert"
                  data-testid="block-dialog-error"
                  class="p-3 rounded-lg border border-[var(--error)]/40 bg-[var(--error-soft)] text-xs text-[var(--error)] space-y-1"
                >
                  <div>{{ err.message }}</div>
                  @if (err.violations.length > 0) {
                    <ul class="list-disc list-inside space-y-0.5 pt-1">
                      @for (v of err.violations; track $index) {
                        <li>{{ v }}</li>
                      }
                    </ul>
                  }
                </div>
              }

              <div class="space-y-3">
                <!-- Row 1: Full-width Date Input -->
                <div class="space-y-1 min-w-0">
                  <label for="block-resched-date" class="block text-sm font-medium text-[var(--on-surface-variant)]">
                    Ngày mới
                  </label>
                  <input
                    id="block-resched-date"
                    type="date"
                    [ngModel]="rescheduleDate()"
                    (ngModelChange)="rescheduleDate.set($event)"
                    class="w-full h-11 min-w-0 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-3 text-sm ff-tabular focus:outline-none focus:border-[var(--primary)]"
                  />
                </div>

                <!-- Row 2: Start & End Time Side-by-Side (2-column grid, never clips native pickers) -->
                <div class="grid grid-cols-2 gap-3">
                  <div class="space-y-1 min-w-0">
                    <label for="block-resched-start" class="block text-sm font-medium text-[var(--on-surface-variant)]">
                      Giờ bắt đầu
                    </label>
                    <input
                      id="block-resched-start"
                      type="time"
                      [ngModel]="rescheduleStart()"
                      (ngModelChange)="rescheduleStart.set($event)"
                      class="w-full h-11 min-w-0 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-2.5 text-sm ff-tabular focus:outline-none focus:border-[var(--primary)]"
                    />
                  </div>

                  <div class="space-y-1 min-w-0">
                    <label for="block-resched-end" class="block text-sm font-medium text-[var(--on-surface-variant)]">
                      Giờ kết thúc
                    </label>
                    <input
                      id="block-resched-end"
                      type="time"
                      [ngModel]="rescheduleEnd()"
                      (ngModelChange)="rescheduleEnd.set($event)"
                      class="w-full h-11 min-w-0 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-2.5 text-sm ff-tabular focus:outline-none focus:border-[var(--primary)]"
                    />
                  </div>
                </div>

                <div class="space-y-1">
                  <label for="block-resched-reason" class="block text-sm font-medium text-[var(--on-surface-variant)]">
                    Lý do (tùy chọn)
                  </label>
                  <input
                    id="block-resched-reason"
                    type="text"
                    [ngModel]="rescheduleReason()"
                    (ngModelChange)="rescheduleReason.set($event)"
                    placeholder="Ví dụ: Bận họp đột xuất..."
                    class="w-full h-11 min-w-0 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-3 text-xs focus:outline-none focus:border-[var(--primary)]"
                  />
                </div>

                <!-- Soft Overflow confirmation -->
                <label class="flex items-start gap-2 text-xs text-[var(--on-surface-variant)] cursor-pointer pt-0.5">
                  <input
                    type="checkbox"
                    data-testid="confirm-soft-overflow-checkbox"
                    [ngModel]="confirmSoftOverflow()"
                    (ngModelChange)="confirmSoftOverflow.set($event)"
                    class="mt-0.5 h-4 w-4 accent-[var(--primary)] shrink-0"
                  />
                  <span>
                    Cho phép <strong>nới thêm &le; 30 phút cuối ngày</strong> nếu buổi học vượt nhẹ khung giờ rảnh
                  </span>
                </label>

                <!-- STALLED commitment confirmation -->
                @if (isStalled()) {
                  <label
                    class="flex items-start gap-2 p-2.5 rounded-lg border border-[var(--sched-slate,#475569)]/30 bg-[var(--sched-slate-soft,rgba(71,85,105,0.085))] text-xs text-[var(--sched-slate,#475569)] cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      data-testid="allow-stalled-commitment-checkbox"
                      [ngModel]="allowStalledCommitment()"
                      (ngModelChange)="allowStalledCommitment.set($event)"
                      class="mt-0.5 h-4 w-4 accent-[var(--sched-slate,#475569)] shrink-0"
                    />
                    <span>
                      Tôi xác nhận cam kết hoàn thành nhiệm vụ đang trì hoãn ở khung giờ mới
                    </span>
                  </label>
                }
              </div>
            </section>
          }
        </div>
      }

      <ng-template #footer>
        @if (canMutate()) {
          @if (editingTime()) {
            <div class="flex w-full flex-wrap items-center justify-end gap-3">
              <button type="button" class="btn-pill-action outline" [disabled]="submitting()" (click)="editingTime.set(false)">Quay lại</button>
              <button type="button" class="btn-pill-action primary" [disabled]="!canSubmitReschedule()"
                (click)="onSubmitReschedule()" data-testid="block-confirm-reschedule-btn">
                {{ submitting() ? 'Đang lưu…' : 'Lưu giờ mới' }}
              </button>
            </div>
          } @else {
            <div class="w-full">
              @if (error(); as err) {
                <p role="alert" class="text-sm text-[var(--error)] mb-2">{{ err.message }}</p>
              }
              <div class="flex flex-wrap items-center justify-between gap-2">
                <button type="button" class="flex items-center gap-2 text-sm min-h-11 cursor-pointer text-[var(--on-surface-variant)]"
                  [disabled]="submitting()" (click)="onMoveToBacklog()" data-testid="block-move-backlog-btn">
                  <lucide-icon name="archive" [size]="16" aria-hidden="true" />
                  Đưa về Hàng chờ
                </button>
                <button type="button" class="btn-pill-action outline" [disabled]="submitting()"
                  (click)="editingTime.set(true)" data-testid="block-edit-time-btn">
                  <lucide-icon name="calendar-clock" [size]="16" aria-hidden="true" />
                  Dời lịch
                </button>
              </div>
            </div>
          }
        }
      </ng-template>
    </p-dialog>
  `,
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

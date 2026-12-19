import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Tooltip } from 'primeng/tooltip';
import {
  Calendar,
  CheckCircle2,
  Circle,
  LUCIDE_ICONS,
  Lock,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  Pencil,
  RotateCcw,
  Trash2,
  Zap,
} from 'lucide-angular';
import {
  TaskResponse,
  formatTaskSchedule,
  isTaskStalled,
} from '../models/task.model';
import { normalizeTaskResources } from '../../../shared/components/task-resource-list/task-resource.utils';

@Component({
  selector: 'ff-task-queue-row',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, Tooltip],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Calendar,
        CheckCircle2,
        Circle,
        Lock,
        PauseCircle,
        Pencil,
        RotateCcw,
        Trash2,
        Zap,
      }),
    },
  ],
  template: `
    <ng-template #taskPreview>
      <p class="m-0 text-xs font-semibold text-[var(--primary)]">Tóm tắt nhiệm vụ</p>
      <p class="m-0 mt-1 text-sm leading-relaxed text-[var(--on-surface)]">{{ summary() }}</p>
    </ng-template>

    <article
      data-testid="task-queue-row"
      class="relative flex items-center justify-between gap-3 border-l-2 px-4 py-3 transition-colors"
      (pointermove)="onPointerMove($event)"
      (pointerleave)="showQuickActions.set(false)"
      [class]="
        selected()
          ? 'border-l-[var(--primary)] bg-[var(--primary-soft)]/55'
          : 'border-l-transparent hover:bg-[var(--surface-container-low)]/55'
      "
    >
      <!-- Selectable Main Area (Native button — no nested interactive controls) -->
      <button
        type="button"
        data-testid="task-row-select-btn"
        aria-haspopup="dialog"
        [attr.aria-expanded]="selected()"
        [attr.aria-label]="'Xem chi tiết nhiệm vụ ' + task().title"
        [pTooltip]="taskPreview"
        [tooltipDisabled]="selected() || !summary()"
        tooltipEvent="both"
        tooltipPosition="bottom"
        tooltipStyleClass="ff-task-preview"
        appendTo="body"
        [showDelay]="350"
        [autoHide]="false"
        (click)="showQuickActions.set(false); selectTask.emit(task())"
        class="min-w-0 flex-1 flex items-start gap-3 text-left cursor-pointer rounded-md py-0.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
      >
        <!-- Left Circular Status Indicator -->
        <span class="mt-0.5 shrink-0 flex items-center justify-center w-4 h-4" aria-hidden="true">
          @if (task().status === 'COMPLETED') {
            <lucide-icon
              name="check-circle-2"
              [size]="16"
              class="text-[var(--primary)]"
            ></lucide-icon>
          } @else if (task().status === 'IN_PROGRESS') {
            <span class="inline-flex items-center justify-center w-4 h-4 rounded-full border-[1.5px] border-[var(--primary)]">
              <span class="w-2 h-2 rounded-full bg-[var(--primary)]"></span>
            </span>
          } @else if (task().is_overdue) {
            <span
              class="inline-block w-4 h-4 rounded-full border-[1.5px] border-[var(--warning)]"
              style="background: linear-gradient(90deg, var(--warning) 50%, transparent 50%);"
            ></span>
          } @else if (task().is_blocked) {
            <lucide-icon
              name="lock"
              [size]="14"
              class="text-[var(--warning)]"
            ></lucide-icon>
          } @else if (stalled()) {
            <lucide-icon
              name="pause-circle"
              [size]="15"
              class="text-[var(--intelligence)]"
            ></lucide-icon>
          } @else {
            <lucide-icon
              name="circle"
              [size]="15"
              class="text-[var(--outline)]"
            ></lucide-icon>
          }
        </span>

        <!-- Title + Single Quiet Meta Line -->
        <span class="min-w-0 flex-1 block space-y-0.5">
          <span class="flex items-baseline gap-1.5 min-w-0">
            @if (showPriorityRank() && task().priority_rank !== null && task().priority_rank !== undefined) {
              <span
                data-testid="priority-rank-badge"
                class="ff-tabular text-xs font-semibold text-[var(--primary)] shrink-0"
              >
                #{{ task().priority_rank }}
              </span>
            }
            <span
              class="font-sans text-[13.5px] sm:text-sm font-medium leading-snug break-words"
              [class]="
                task().status === 'COMPLETED'
                  ? 'text-[var(--on-surface-variant)]'
                  : 'text-[var(--on-surface)]'
              "
            >
              {{ task().title }}
            </span>
          </span>

          <span class="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs text-[var(--on-surface-variant)] leading-snug">
            @if (eyebrowPath()) {
              <span class="truncate max-w-[16rem]">{{ eyebrowPath() }}</span>
              <span aria-hidden="true" class="opacity-50">&middot;</span>
            }

            <span class="ff-tabular">{{ task().estimated_minutes }} phút</span>

            @if (task().status === 'IN_PROGRESS') {
              <span aria-hidden="true" class="opacity-50">&middot;</span>
              <span class="text-[var(--primary)] font-medium">Đang học</span>
            }

            @if (task().scheduled_date && task().status !== 'COMPLETED') {
              <span aria-hidden="true" class="opacity-50">&middot;</span>
              <span class="ff-tabular">{{ scheduleText() }}</span>
            } @else if (!task().scheduled_date && task().status !== 'COMPLETED') {
              <span aria-hidden="true" class="opacity-50">&middot;</span>
              <span>Chưa xếp lịch</span>
            }

            @if (task().is_overdue && task().status !== 'COMPLETED') {
              <span aria-hidden="true" class="opacity-50">&middot;</span>
              <span class="text-[var(--warning)] font-medium">Quá hạn</span>
            }

            @if (stalled() && task().status !== 'COMPLETED') {
              <span aria-hidden="true" class="opacity-50">&middot;</span>
              <span class="text-[var(--intelligence)] font-medium">
                Đình trệ ({{ task().reschedule_count }})
              </span>
            }

            @if (task().is_blocked && task().status !== 'COMPLETED') {
              <span aria-hidden="true" class="opacity-50">&middot;</span>
              <span class="text-[var(--warning)] font-medium">
                Bị chặn ({{ predecessorCount() }})
              </span>
            }

            @if (resourceCount() > 0) {
              <span aria-hidden="true" class="opacity-50">&middot;</span>
              <span
                data-testid="task-row-resources-pill"
                [attr.aria-label]="resourceCount() + ' tài liệu học tập đính kèm'"
                [title]="resourceCount() + ' tài liệu học tập đính kèm'"
                class="ff-tabular text-[var(--primary)]"
              >
                {{ resourceCount() }} tài liệu
              </span>
            }

            @if ((task().out_degree ?? 0) > 0) {
              <span aria-hidden="true" class="opacity-50">&middot;</span>
              <span class="ff-tabular">Mở khóa {{ task().out_degree }}</span>
            }
          </span>
        </span>
      </button>

      <!-- Sibling Quick Actions Cluster -->
      <div class="flex items-center gap-1 shrink-0">
        @if (task().status !== 'COMPLETED' && task().status !== 'CANCELLED') {
          <a
            [routerLink]="['/workspace']"
            [queryParams]="{ taskId: task().id }"
            data-testid="row-study-link"
            class="rounded-md bg-[var(--primary-soft)] px-2.5 py-1 text-xs font-medium text-[var(--primary)] hover:bg-[var(--primary)] hover:text-[var(--on-primary)] focus-visible:outline focus-visible:outline-[var(--primary)] transition-colors whitespace-nowrap no-underline"
          >
            Vào học
          </a>

          <button
            type="button"
            data-testid="row-complete-btn"
            [disabled]="task().is_blocked || submitting()"
            [title]="
              task().is_blocked
                ? 'Cần hoàn thành nhiệm vụ tiền đề trước khi hoàn tất'
                : 'Đánh dấu hoàn thành kèm ghi chú rút ra'
            "
            (click)="complete.emit(task())"
            class="rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-2.5 py-1 text-xs font-medium text-[var(--on-surface)] enabled:hover:border-[var(--outline)] enabled:hover:bg-[var(--surface-container-low)] focus-visible:outline focus-visible:outline-[var(--primary)] disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer transition-colors whitespace-nowrap"
          >
            Hoàn thành
          </button>

          <!-- Focus on an action can reveal the group. Returning to the row title keeps it hidden. -->
          <div
            data-testid="task-row-quick-actions"
            class="flex items-center gap-0.5 transition-opacity motion-reduce:transition-none"
            [class]="
              showQuickActions()
                ? 'opacity-100'
                : 'sm:pointer-events-none sm:opacity-0 sm:focus-within:pointer-events-auto sm:focus-within:opacity-100'
            "
          >
            <button
              type="button"
              data-testid="row-mvs-btn"
              [disabled]="launchingMvs()"
              (click)="startMvs.emit(task())"
              title="Bắt đầu phiên học ngắn 10–15 phút để vượt lực cản"
              aria-label="Bắt đầu phiên học ngắn 10–15 phút"
              class="p-1.5 rounded-md text-[var(--on-surface-variant)] hover:text-[var(--primary)] hover:bg-[var(--surface-container-low)] disabled:opacity-45 cursor-pointer transition-colors"
            >
              <lucide-icon name="zap" [size]="13" aria-hidden="true"></lucide-icon>
            </button>

            <button
              type="button"
              data-testid="row-edit-btn"
              [disabled]="submitting()"
              (click)="edit.emit(task())"
              [attr.aria-label]="'Chỉnh sửa nhiệm vụ ' + task().title"
              title="Chỉnh sửa nhiệm vụ"
              class="p-1.5 rounded-md text-[var(--on-surface-variant)] hover:text-[var(--primary)] hover:bg-[var(--surface-container-low)] disabled:opacity-45 cursor-pointer transition-colors"
            >
              <lucide-icon name="pencil" [size]="13" aria-hidden="true"></lucide-icon>
            </button>

            <button
              type="button"
              data-testid="row-reschedule-btn"
              [disabled]="submitting()"
              (click)="reschedule.emit(task())"
              [attr.aria-label]="
                stalled()
                  ? 'Can thiệp nhiệm vụ đình trệ ' + task().title
                  : 'Dời lịch nhiệm vụ ' + task().title
              "
              [title]="stalled() ? 'Xử lý nhiệm vụ bị trì hoãn nhiều lần' : 'Dời lịch hoặc đưa vào Hàng chờ'"
              class="p-1.5 rounded-md text-[var(--on-surface-variant)] hover:text-[var(--intelligence)] hover:bg-[var(--surface-container-low)] disabled:opacity-45 cursor-pointer transition-colors"
            >
              <lucide-icon name="calendar" [size]="13" aria-hidden="true"></lucide-icon>
            </button>

            <button
              type="button"
              data-testid="row-cancel-btn"
              [disabled]="submitting()"
              (click)="cancelTask.emit(task())"
              [attr.aria-label]="'Hủy nhiệm vụ ' + task().title"
              title="Hủy nhiệm vụ"
              class="p-1.5 rounded-md text-[var(--on-surface-variant)] hover:text-[var(--error)] hover:bg-[var(--error-soft)] disabled:opacity-45 cursor-pointer transition-colors"
            >
              <lucide-icon name="trash-2" [size]="13" aria-hidden="true"></lucide-icon>
            </button>
          </div>
        } @else if (task().status === 'COMPLETED') {
          <span class="ff-tabular text-xs text-[var(--on-surface-variant)]/75 pr-1">100%</span>
          <button
            type="button"
            data-testid="row-reopen-btn"
            [disabled]="submitting()"
            (click)="reopen.emit(task())"
            class="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] disabled:opacity-45 cursor-pointer transition-colors whitespace-nowrap"
          >
            <lucide-icon name="rotate-ccw" [size]="12" aria-hidden="true"></lucide-icon>
            <span>Mở lại</span>
          </button>
        }
      </div>
    </article>
  `,
})
export class TaskQueueRowComponent {
  readonly task = input.required<TaskResponse>();
  readonly selected = input<boolean>(false);
  readonly showPriorityRank = input<boolean>(false);
  readonly submitting = input<boolean>(false);
  readonly launchingMvs = input<boolean>(false);

  readonly selectTask = output<TaskResponse>();
  readonly startMvs = output<TaskResponse>();
  readonly complete = output<TaskResponse>();
  readonly reopen = output<TaskResponse>();
  readonly edit = output<TaskResponse>();
  readonly reschedule = output<TaskResponse>();
  readonly cancelTask = output<TaskResponse>();

  protected readonly showQuickActions = signal(false);

  protected onPointerMove(event: PointerEvent): void {
    if (!this.selected() && (event.pointerType === 'mouse' || event.pointerType === 'pen')) {
      this.showQuickActions.set(true);
    }
  }

  protected readonly stalled = computed(() => isTaskStalled(this.task()));

  protected readonly resourceCount = computed(
    () => normalizeTaskResources(this.task().learning_resources).length
  );

  protected readonly predecessorCount = computed(() => {
    const preds = this.task().predecessor_ids ?? [];
    return preds.length > 0 ? preds.length : 1;
  });

  protected readonly scheduleText = computed(() => formatTaskSchedule(this.task()));

  protected readonly summary = computed(() => {
    const task = this.task();
    const text = (task.description?.trim() || task.learning_outcomes?.find(outcome => outcome.trim())?.trim()
      || task.completion_criteria?.trim() || '').replace(/\s+/g, ' ');
    return text.length > 180 ? text.slice(0, 179).trimEnd() + '…' : text;
  });

  protected readonly eyebrowPath = computed(() => {
    const rm = this.task().roadmap_title?.trim();
    if (rm) return rm;
    const ms = this.task().milestone_title?.trim();
    return ms || '';
  });
}

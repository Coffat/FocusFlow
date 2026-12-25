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
} from '../../models/task.model';
import { normalizeTaskResources } from '@shared/ui/task-resource-list/task-resource.utils';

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
  templateUrl: './task-queue-row.component.html',
  styleUrl: './task-queue-row.component.scss',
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

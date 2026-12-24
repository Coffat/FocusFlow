import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  AlertTriangle,
  CheckCircle2,
  GitBranch,
  LUCIDE_ICONS,
  Link2,
  Lock,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  X,
} from 'lucide-angular';
import {
  ResolvedPredecessorTask,
  TaskApiError,
  TaskResponse,
  formatTaskSchedule,
  isTaskStalled,
} from '../../models/task.model';
import { TaskResourceListComponent } from '@shared/ui/task-resource-list/task-resource-list.component';
import { normalizeTaskResources } from '@shared/ui/task-resource-list/task-resource.utils';

@Component({
  selector: 'ff-task-inspector-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, LucideAngularModule, TaskResourceListComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        CheckCircle2,
        GitBranch,
        Link2,
        Lock,
        Plus,
        X,
      }),
    },
  ],
  templateUrl: './task-inspector-panel.component.html',
})
export class TaskInspectorPanelComponent {
  readonly task = input<TaskResponse | null>(null);
  readonly resolvedPredecessors = input<ResolvedPredecessorTask[]>([]);
  readonly predecessorCandidates = input<TaskResponse[]>([]);
  readonly dependencyMutating = input<boolean>(false);
  readonly dependencyError = input<TaskApiError | null>(null);
  readonly selectPredecessor = output<string>();
  readonly addDependency = output<{ taskId: string; predecessorId: string }>();
  readonly removeDependency = output<{ taskId: string; predecessorId: string }>();
  readonly dismissDependencyError = output<void>();

  protected readonly selectedCandidateId = signal<string>('');

  protected readonly stalled = computed(() => {
    const t = this.task();
    return t ? isTaskStalled(t) : false;
  });

  protected readonly hasResources = computed(
    () => normalizeTaskResources(this.task()?.learning_resources).length > 0
  );

  protected readonly scheduleText = computed(() => {
    const t = this.task();
    return t ? formatTaskSchedule(t) : '';
  });

  protected readonly statusLabel = computed(() => {
    const t = this.task();
    if (!t) return '';
    if (t.status === 'COMPLETED') return 'Đã hoàn thành';
    if (t.status === 'IN_PROGRESS') return 'Đang học';
    if (t.scheduled_date) return 'Đã lên lịch';
    return 'Chưa xếp lịch';
  });

  protected readonly statusDotClass = computed(() => {
    const t = this.task();
    if (!t) return 'bg-[var(--outline)]';
    if (t.is_overdue && t.status !== 'COMPLETED') return 'bg-[var(--warning)]';
    if (t.status === 'COMPLETED' || t.status === 'IN_PROGRESS' || t.scheduled_date) {
      return 'bg-[var(--primary)]';
    }
    return 'bg-[var(--outline)]';
  });

  protected readonly eyebrowPath = computed(() => {
    const t = this.task();
    if (!t) return '';
    const parts: string[] = [];
    if (t.roadmap_title?.trim()) parts.push(t.roadmap_title.trim());
    if (t.milestone_title?.trim()) parts.push(t.milestone_title.trim());
    return parts.join(' › ');
  });

  protected onAddPredecessor(taskId: string): void {
    const predecessorId = this.selectedCandidateId();
    if (!predecessorId) {
      return;
    }
    this.addDependency.emit({ taskId, predecessorId });
    this.selectedCandidateId.set('');
  }
}

import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  model,
  output,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Award,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronRight,
  Circle,
  Clock,
  Flag,
  Link2,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Play,
  PlayCircle,
  Sparkles,
  Target,
  Trash2,
} from 'lucide-angular';
import { TaskResourceListComponent } from '@shared/ui/task-resource-list/task-resource-list.component';
import { formatEffortMinutes } from '../../../models/roadmap.model';
import {
  RoadmapTreeDetailTarget,
  RoadmapTreeMilestoneNode,
  RoadmapTreeMode,
  RoadmapTreeTaskNode,
  formatTreeTimeRange,
} from '../shared/roadmap-tree.models';

export interface DraftTaskTitleChangeEvent {
  readonly draftIndex: number;
  readonly title: string;
}

export interface DraftTaskMinutesChangeEvent {
  readonly draftIndex: number;
  readonly estimatedMinutes: number;
}

export interface DraftTaskDateChangeEvent {
  readonly draftIndex: number;
  readonly scheduledDate: string | null;
}

export interface DraftTaskTypeChangeEvent {
  readonly draftIndex: number;
  readonly taskType: string;
}

export interface OpenProveModeEvent {
  readonly milestoneId: string;
  readonly title: string;
}

const MIN_DRAFT_MINUTES = 15;
const MAX_DRAFT_MINUTES = 240;

@Component({
  selector: 'ff-roadmap-node-detail-dialog',
  standalone: true,
  imports: [Dialog, RouterLink, LucideAngularModule, TaskResourceListComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowLeft,
        ArrowRight,
        Award,
        BookOpen,
        Calendar,
        CheckCircle2,
        ChevronRight,
        Circle,
        Clock,
        Flag,
        Link2,
        Play,
        PlayCircle,
        Sparkles,
        Target,
        Trash2,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './roadmap-node-detail-dialog.component.html',
  styleUrl: './roadmap-node-detail-dialog.component.scss',
})
export class RoadmapNodeDetailDialogComponent {
  readonly visible = model<boolean>(false);
  readonly mode = input<RoadmapTreeMode>('official');
  readonly readOnly = input<boolean>(false);
  /** Separate from `readOnly`: finishing the last task completes the roadmap, yet its milestone must stay provable (FR-REPORT-003). */
  readonly canProve = input<boolean>(true);
  readonly canStartWorkspace = input<boolean>(true);
  readonly hasOfficialSchedule = input<boolean>(false);
  readonly milestones = input.required<readonly RoadmapTreeMilestoneNode[]>();
  readonly activeTarget = model<RoadmapTreeDetailTarget>(null);

  readonly openProveMode = output<OpenProveModeEvent>();
  readonly taskTitleChange = output<DraftTaskTitleChangeEvent>();
  readonly taskMinutesChange = output<DraftTaskMinutesChangeEvent>();
  readonly taskDateChange = output<DraftTaskDateChangeEvent>();
  readonly taskTypeChange = output<DraftTaskTypeChangeEvent>();
  readonly taskRemove = output<number>();

  readonly taskTypeOptions: ReadonlyArray<{ readonly value: string; readonly label: string }> = [
    { value: 'THEORY', label: 'Lý thuyết' },
    { value: 'PRACTICE', label: 'Thực hành' },
    { value: 'REVIEW', label: 'Ôn tập' },
    { value: 'PROJECT', label: 'Dự án' },
  ];

  readonly milestoneById = computed(
    () => new Map(this.milestones().map(m => [m.id, m])),
  );

  readonly activeMilestone = computed<RoadmapTreeMilestoneNode | null>(() => {
    const target = this.activeTarget();
    if (!target) {
      return null;
    }
    const id = target.kind === 'milestone' ? target.id : target.milestoneId;
    return this.milestoneById().get(id) ?? null;
  });

  readonly activeTask = computed<RoadmapTreeTaskNode | null>(() => {
    const target = this.activeTarget();
    if (!target || target.kind !== 'task') {
      return null;
    }
    const milestone = this.activeMilestone();
    if (!milestone) {
      return null;
    }
    return milestone.tasks.find(t => t.id === target.taskId) ?? null;
  });

  readonly prerequisiteMilestones = computed<readonly RoadmapTreeMilestoneNode[]>(() => {
    const current = this.activeMilestone();
    if (!current) {
      return [];
    }
    const ids = current.milestone.prerequisite_milestone_ids ?? [];
    const map = this.milestoneById();
    const resolved: RoadmapTreeMilestoneNode[] = [];
    for (const id of ids) {
      const found = map.get(id);
      if (found && found.id !== current.id) {
        resolved.push(found);
      }
    }
    return resolved;
  });

  readonly activeTaskPomodoroCount = computed<number>(() => {
    const task = this.activeTask();
    if (!task) {
      return 1;
    }
    return Math.max(1, Math.ceil((task.estimatedMinutes || 25) / 25));
  });

  readonly showWorkspaceCta = computed<boolean>(() => {
    const task = this.activeTask();
    return (
      this.mode() === 'official' &&
      this.canStartWorkspace() &&
      !this.readOnly() &&
      task !== null &&
      task.status !== 'COMPLETED'
    );
  });

  onDialogVisibleChange(nextVisible: boolean): void {
    this.visible.set(nextVisible);
  }

  selectMilestone(milestoneId: string): void {
    this.activeTarget.set({ kind: 'milestone', id: milestoneId });
  }

  selectTask(milestoneId: string, taskId: string): void {
    this.activeTarget.set({ kind: 'task', milestoneId, taskId });
  }

  backToParentMilestone(): void {
    const milestone = this.activeMilestone();
    if (!milestone) {
      return;
    }
    this.activeTarget.set({ kind: 'milestone', id: milestone.id });
  }

  onRequestProveMode(milestone: RoadmapTreeMilestoneNode): void {
    if (!this.canProve()) {
      return;
    }
    this.openProveMode.emit({
      milestoneId: milestone.id,
      title: milestone.milestone.title,
    });
  }

  onDraftTitleInput(task: RoadmapTreeTaskNode, event: Event): void {
    if (this.readOnly() || task.draftIndex === undefined) {
      return;
    }
    const value = (event.target as HTMLInputElement).value;
    this.taskTitleChange.emit({ draftIndex: task.draftIndex, title: value });
  }

  onDraftTypeChange(task: RoadmapTreeTaskNode, event: Event): void {
    if (this.readOnly() || task.draftIndex === undefined) {
      return;
    }
    const value = (event.target as HTMLSelectElement).value;
    this.taskTypeChange.emit({ draftIndex: task.draftIndex, taskType: value });
  }

  onDraftMinutesChange(task: RoadmapTreeTaskNode, event: Event): void {
    if (this.readOnly() || task.draftIndex === undefined) {
      return;
    }
    const inputEl = event.target as HTMLInputElement;
    const raw = Number(inputEl.value);
    if (Number.isNaN(raw)) {
      inputEl.value = String(task.estimatedMinutes);
      return;
    }
    const clamped = Math.max(MIN_DRAFT_MINUTES, Math.min(MAX_DRAFT_MINUTES, Math.round(raw)));
    inputEl.value = String(clamped);
    this.taskMinutesChange.emit({
      draftIndex: task.draftIndex,
      estimatedMinutes: clamped,
    });
  }

  onDraftDateChange(task: RoadmapTreeTaskNode, event: Event): void {
    if (this.readOnly() || task.draftIndex === undefined) {
      return;
    }
    const value = (event.target as HTMLInputElement).value.trim();
    this.taskDateChange.emit({
      draftIndex: task.draftIndex,
      scheduledDate: value.length > 0 ? value : null,
    });
  }

  onRemoveDraftTask(task: RoadmapTreeTaskNode): void {
    if (this.readOnly() || task.draftIndex === undefined) {
      return;
    }
    const previousTarget = this.activeTarget();
    const parentMilestone = this.activeMilestone();
    this.taskRemove.emit(task.draftIndex);
    if (this.activeTarget() !== previousTarget || !this.visible()) {
      return;
    }
    if (parentMilestone && this.milestoneById().has(parentMilestone.id)) {
      this.activeTarget.set({ kind: 'milestone', id: parentMilestone.id });
    } else {
      this.activeTarget.set(null);
      this.visible.set(false);
    }
  }

  onNavigateToWorkspace(): void {
    this.visible.set(false);
  }

  protected formatEffort(minutes: number | null | undefined): string {
    return formatEffortMinutes(minutes);
  }

  protected formatTimeRange(
    start: string | null | undefined,
    end: string | null | undefined,
  ): string | null {
    return formatTreeTimeRange(start, end);
  }

  protected milestoneStatusIcon(status: string): string {
    switch (status) {
      case 'COMPLETED':
        return 'check-circle-2';
      case 'IN_PROGRESS':
        return 'play-circle';
      case 'APPROVED':
        return 'sparkles';
      default:
        return 'circle';
    }
  }

  protected taskStatusIcon(status: string): string {
    switch (status) {
      case 'COMPLETED':
        return 'check-circle-2';
      case 'IN_PROGRESS':
        return 'play-circle';
      case 'OVERDUE':
      case 'UNSCHEDULED':
        return 'alert-triangle';
      case 'DRAFT':
        return 'sparkles';
      default:
        return 'circle';
    }
  }
}

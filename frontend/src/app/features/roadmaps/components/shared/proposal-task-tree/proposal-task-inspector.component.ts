import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
} from '@angular/core';
import { CommonModule, DOCUMENT } from '@angular/common';
import { FormsModule } from '@angular/forms';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Folder,
  GitBranch,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  Target,
  Trash2,
  X,
} from 'lucide-angular';
import {
  EditableProposedTaskItem,
  TaskTreeMilestoneNode,
  TaskTreeTaskLeaf,
  formatCompactDate,
} from '../../../models/roadmap.model';
import { resolveTaskLeafId } from '../../../utils/task-tree-layout.util';
import { TaskResourceListComponent } from '../../../../../shared/components/task-resource-list/task-resource-list.component';

export interface TaskTypeOption {
  readonly value: string;
  readonly label: string;
}

export const UNIFIED_TASK_TYPE_OPTIONS: readonly TaskTypeOption[] = [
  { value: 'THEORY', label: 'Lý thuyết' },
  { value: 'PRACTICE', label: 'Thực hành' },
  { value: 'PROJECT', label: 'Dự án' },
  { value: 'REVIEW', label: 'Ôn tập' },
  { value: 'DEEP_WORK', label: 'Học sâu' },
];

export interface PrerequisiteLinkView {
  readonly id: string;
  readonly targetId: string;
  readonly label: string;
  readonly taskIndex: number | null;
}

@Component({
  selector: 'app-proposal-task-inspector',
  standalone: true,
  imports: [CommonModule, FormsModule, LucideAngularModule, TaskResourceListComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowDown,
        ArrowUp,
        BookOpen,
        Calendar,
        CheckCircle2,
        ChevronDown,
        ChevronUp,
        Clock,
        Folder,
        GitBranch,
        Plus,
        Target,
        Trash2,
        X,
      }),
    },
  ],
  templateUrl: './proposal-task-inspector.component.html',
  styleUrl: './proposal-task-inspector.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProposalTaskInspectorComponent {
  private readonly document = inject(DOCUMENT);
  private readonly destroyRef = inject(DestroyRef);

  readonly selectedTask = input<TaskTreeTaskLeaf | null>(null);
  readonly selectedMilestone = input<TaskTreeMilestoneNode | null>(null);
  readonly allTasks = input<readonly EditableProposedTaskItem[]>([]);
  readonly totalTaskCount = input<number>(0);
  readonly readonly = input<boolean>(false);

  readonly closeInspector = output<void>();
  readonly taskChange = output<{ index: number; patch: Partial<EditableProposedTaskItem> }>();
  readonly moveTask = output<{ index: number; direction: 'UP' | 'DOWN' }>();
  readonly removeTask = output<number>();
  readonly jumpToTask = output<string>();
  readonly toggleMilestone = output<string>();
  readonly addTaskToMilestone = output<{ milestoneId: string | null; sequenceOrder: number }>();

  readonly taskTypeOptions = UNIFIED_TASK_TYPE_OPTIONS;

  readonly isOpen = computed<boolean>(
    () => this.selectedTask() !== null || this.selectedMilestone() !== null
  );

  readonly selectedTaskRawResources = computed<unknown[]>(() => {
    const leaf = this.selectedTask();
    if (!leaf) return [];
    return [...(leaf.task.learning_resources ?? []), ...(leaf.task.resources ?? [])];
  });

  readonly prerequisiteLinks = computed<PrerequisiteLinkView[]>(() => {
    const leaf = this.selectedTask();
    if (!leaf) return [];
    const prereqIds = leaf.task.prerequisite_ids ?? [];
    if (prereqIds.length === 0) return [];

    const tasks = this.allTasks();
    return prereqIds.map(rawId => {
      const idStr = String(rawId);
      const foundIdx = tasks.findIndex(
        (t, idx) => t.task_id === idStr || resolveTaskLeafId(t, idx) === idStr
      );
      if (foundIdx >= 0) {
        const target = tasks[foundIdx];
        const targetId = resolveTaskLeafId(target, foundIdx);
        return {
          id: idStr,
          targetId,
          label: `#${foundIdx + 1} · ${target.title}`,
          taskIndex: foundIdx,
        };
      }
      return {
        id: idStr,
        targetId: idStr,
        label: idStr,
        taskIndex: null,
      };
    });
  });

  constructor() {
    const handleKeydown = (event: KeyboardEvent): void => {
      if (event.key === 'Escape' && this.isOpen()) {
        event.preventDefault();
        event.stopPropagation();
        this.closeInspector.emit();
      }
    };
    this.document.addEventListener('keydown', handleKeydown, { capture: true });
    this.destroyRef.onDestroy(() => {
      this.document.removeEventListener('keydown', handleKeydown, { capture: true });
    });
  }

  getTaskTypeLabel(type: string | null | undefined): string {
    const normalized = (type || 'PRACTICE').toUpperCase();
    return (
      UNIFIED_TASK_TYPE_OPTIONS.find(opt => opt.value === normalized)?.label ?? 'Thực hành'
    );
  }

  formatDate(isoDate: string | null | undefined): string {
    return formatCompactDate(isoDate);
  }

  formatUnscheduledReason(reason: string | null | undefined): string {
    if (!reason) {
      return 'Chưa có khung giờ rảnh phù hợp trước hạn chót.';
    }
    const normalized = reason.trim().toUpperCase();
    if (normalized === 'OVER_CAPACITY' || normalized === 'INSUFFICIENT_AVAILABILITY') {
      return 'Vượt quá quỹ thời gian rảnh trước hạn chót (OVER_CAPACITY).';
    }
    if (normalized === 'DEADLINE_EXCEEDED') {
      return 'Không còn khung giờ trống hợp lệ trước ngày hoàn thành mục tiêu.';
    }
    return reason;
  }

  onScrimClick(event: MouseEvent): void {
    if (event.target === event.currentTarget) {
      this.closeInspector.emit();
    }
  }

  onTitleChange(value: string): void {
    const leaf = this.selectedTask();
    if (!leaf || this.readonly()) return;
    this.taskChange.emit({ index: leaf.taskIndex, patch: { title: value } });
  }

  onTaskTypeChange(value: string): void {
    const leaf = this.selectedTask();
    if (!leaf || this.readonly()) return;
    this.taskChange.emit({ index: leaf.taskIndex, patch: { task_type: value } });
  }

  onMinutesChange(value: number | string): void {
    const leaf = this.selectedTask();
    if (!leaf || this.readonly()) return;
    const parsed = Number(value);
    if (!Number.isNaN(parsed) && parsed > 0) {
      this.taskChange.emit({
        index: leaf.taskIndex,
        patch: { estimated_minutes: Math.min(240, Math.max(15, parsed)) },
      });
    }
  }

  onDateChange(value: string): void {
    const leaf = this.selectedTask();
    if (!leaf || this.readonly()) return;
    this.taskChange.emit({
      index: leaf.taskIndex,
      patch: { scheduled_date: value ? value : null },
    });
  }

  onMove(direction: 'UP' | 'DOWN'): void {
    const leaf = this.selectedTask();
    if (!leaf || this.readonly()) return;
    this.moveTask.emit({ index: leaf.taskIndex, direction });
  }

  onDelete(): void {
    const leaf = this.selectedTask();
    if (!leaf || this.readonly()) return;
    this.removeTask.emit(leaf.taskIndex);
  }

  onJump(targetId: string): void {
    this.jumpToTask.emit(targetId);
  }

  onToggleSelectedMilestone(): void {
    const ms = this.selectedMilestone();
    if (!ms) return;
    this.toggleMilestone.emit(ms.id);
  }

  onAddTaskInSelectedMilestone(): void {
    const ms = this.selectedMilestone();
    if (!ms || this.readonly()) return;
    this.addTaskToMilestone.emit({
      milestoneId: ms.milestoneId,
      sequenceOrder: ms.sequenceOrder,
    });
  }
}

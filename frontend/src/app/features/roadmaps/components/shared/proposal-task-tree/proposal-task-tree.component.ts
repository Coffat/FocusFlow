import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { CommonModule, DOCUMENT } from '@angular/common';
import { FormsModule } from '@angular/forms';
import {
  BookOpen,
  ChevronDown,
  ChevronUp,
  Folder,
  FolderOpen,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  Search,
  X,
} from 'lucide-angular';
import {
  EditableProposedTaskItem,
  ProposalTaskBlockView,
  SoftOverflowWarningSchema,
  TaskTreeFilterState,
  TaskTreeMilestoneNode,
  TaskTreePhaseGroup,
  TaskTreeTaskLeaf,
} from '../../../models/roadmap.model';
import {
  MilestoneLike,
  buildBilateralRoadmapTree,
  buildInitialExpandedMilestoneIds,
  isTreeFilterActive,
  resolveMilestoneKey,
  resolveTaskLeafId,
} from '../../../utils/task-tree-layout.util';
import { ProposalTaskInspectorComponent } from './proposal-task-inspector.component';

interface TaskFilterChip {
  readonly value: string;
  readonly label: string;
}

const FILTER_CHIPS: readonly TaskFilterChip[] = [
  { value: 'ALL', label: 'Tất cả' },
  { value: 'THEORY', label: 'Lý thuyết' },
  { value: 'PRACTICE', label: 'Thực hành' },
  { value: 'PROJECT', label: 'Dự án' },
  { value: 'REVIEW', label: 'Ôn tập' },
];

@Component({
  selector: 'app-proposal-task-tree',
  standalone: true,
  imports: [CommonModule, FormsModule, LucideAngularModule, ProposalTaskInspectorComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        BookOpen,
        ChevronDown,
        ChevronUp,
        Folder,
        FolderOpen,
        Info,
        Plus,
        Search,
        X,
      }),
    },
  ],
  templateUrl: './proposal-task-tree.component.html',
  styleUrl: './proposal-task-tree.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProposalTaskTreeComponent {
  private readonly document = inject(DOCUMENT);

  readonly milestones = input<readonly MilestoneLike[]>([]);
  readonly tasks = input<readonly EditableProposedTaskItem[]>([]);
  readonly taskBlocksByTaskId = input<ReadonlyMap<string, readonly ProposalTaskBlockView[]>>(
    new Map()
  );
  readonly softOverflowWarnings = input<readonly SoftOverflowWarningSchema[]>([]);
  readonly unscheduledTasks = input<readonly EditableProposedTaskItem[]>([]);
  readonly readonly = input<boolean>(false);
  readonly showAddButton = input<boolean>(true);

  readonly taskChange = output<{ index: number; patch: Partial<EditableProposedTaskItem> }>();
  readonly moveTask = output<{ index: number; direction: 'UP' | 'DOWN' }>();
  readonly removeTask = output<number>();
  readonly addTask = output<{ milestoneId?: string | null; sequenceOrder?: number }>();

  readonly filterChips = FILTER_CHIPS;

  readonly searchQuery = signal<string>('');
  readonly activeTaskType = signal<string>('ALL');
  readonly onlyUnscheduled = signal<boolean>(false);
  readonly selectedTaskId = signal<string | null>(null);
  readonly selectedMilestoneId = signal<string | null>(null);

  private readonly structureSignature = computed<string>(() => {
    const msKeys = this.milestones()
      .map((m, i) => resolveMilestoneKey(m, i))
      .join('|');
    const hasTasks = this.tasks().length > 0 ? '1' : '0';
    return `${msKeys}::${hasTasks}`;
  });

  readonly expandedMilestoneIds = linkedSignal<string, Set<string>>({
    source: () => this.structureSignature(),
    computation: () => buildInitialExpandedMilestoneIds(this.milestones(), this.tasks()),
  });

  readonly filterState = computed<TaskTreeFilterState>(() => ({
    query: this.searchQuery(),
    taskType: this.activeTaskType(),
    onlyUnscheduled: this.onlyUnscheduled(),
  }));

  readonly isFiltering = computed<boolean>(() => isTreeFilterActive(this.filterState()));

  private readonly softOverflowLookup = computed<{
    ids: Set<string>;
    minutesByKey: Map<string, number>;
  }>(() => {
    const ids = new Set<string>();
    const minutesByKey = new Map<string, number>();
    const allTasks = this.tasks();

    for (const warning of this.softOverflowWarnings()) {
      const mins = Number(warning.overflow_minutes) || 0;
      if (typeof warning.task_index === 'number' && warning.task_index >= 0) {
        const idxKey = `idx:${warning.task_index}`;
        ids.add(idxKey);
        minutesByKey.set(idxKey, mins);
        const byIdx = allTasks[warning.task_index];
        if (byIdx) {
          const leafId = resolveTaskLeafId(byIdx, warning.task_index);
          ids.add(leafId);
          minutesByKey.set(leafId, mins);
        }
      }
      if (warning.task_title) {
        allTasks.forEach((task, idx) => {
          const titleMatches = task.title.trim() === warning.task_title.trim();
          const dateMatches =
            !warning.scheduled_date ||
            !task.scheduled_date ||
            task.scheduled_date === warning.scheduled_date;
          if (titleMatches && dateMatches) {
            const leafId = resolveTaskLeafId(task, idx);
            ids.add(leafId);
            minutesByKey.set(leafId, mins);
          }
        });
      }
    }

    return { ids, minutesByKey };
  });

  private readonly unscheduledTaskIds = computed<Set<string>>(() => {
    const set = new Set<string>();
    for (const ut of this.unscheduledTasks()) {
      if (ut.task_id) {
        set.add(String(ut.task_id));
      }
    }
    return set;
  });

  readonly unscheduledTotalCount = computed<number>(() => {
    const extraIds = this.unscheduledTaskIds();
    return this.tasks().filter((t, idx) => {
      const leafId = resolveTaskLeafId(t, idx);
      return (
        Boolean(t.unscheduled_reason) ||
        !t.scheduled_date?.trim() ||
        extraIds.has(leafId) ||
        (Boolean(t.task_id) && extraIds.has(String(t.task_id)))
      );
    }).length;
  });

  readonly phases = computed<TaskTreePhaseGroup[]>(() => {
    const overflow = this.softOverflowLookup();
    return buildBilateralRoadmapTree(
      this.milestones(),
      this.tasks(),
      this.expandedMilestoneIds(),
      this.filterState(),
      this.taskBlocksByTaskId(),
      overflow.ids,
      this.unscheduledTaskIds(),
      this.selectedTaskId(),
      overflow.minutesByKey
    );
  });

  readonly allMilestoneIds = computed<string[]>(() => {
    const ids: string[] = [];
    for (const phase of this.phases()) {
      for (const ms of phase.milestones) {
        ids.push(ms.id);
      }
    }
    return ids;
  });

  readonly visibleTaskTotal = computed<number>(() =>
    this.phases().reduce((sum, phase) => sum + phase.totalTaskCount, 0)
  );

  readonly selectedTaskLeaf = computed<TaskTreeTaskLeaf | null>(() => {
    const targetId = this.selectedTaskId();
    if (!targetId) return null;
    for (const phase of this.phases()) {
      for (const ms of phase.milestones) {
        const found = ms.allVisibleTasks.find(leaf => leaf.id === targetId);
        if (found) return found;
      }
    }
    return null;
  });

  readonly selectedMilestoneNode = computed<TaskTreeMilestoneNode | null>(() => {
    if (this.selectedTaskId()) return null;
    const msId = this.selectedMilestoneId();
    if (!msId) return null;
    for (const phase of this.phases()) {
      const found = phase.milestones.find(ms => ms.id === msId);
      if (found) return found;
    }
    return null;
  });

  onSearchInput(value: string): void {
    this.searchQuery.set(value);
  }

  clearSearch(): void {
    this.searchQuery.set('');
  }

  selectTaskTypeFilter(type: string): void {
    this.onlyUnscheduled.set(false);
    this.activeTaskType.set(type);
  }

  toggleUnscheduledFilter(): void {
    const next = !this.onlyUnscheduled();
    this.onlyUnscheduled.set(next);
    if (next) {
      this.activeTaskType.set('ALL');
    }
  }

  resetFilters(): void {
    this.searchQuery.set('');
    this.activeTaskType.set('ALL');
    this.onlyUnscheduled.set(false);
  }

  expandAll(): void {
    this.expandedMilestoneIds.set(new Set(this.allMilestoneIds()));
  }

  collapseAll(): void {
    this.expandedMilestoneIds.set(new Set());
  }

  toggleMilestone(milestoneId: string): void {
    const current = new Set(this.expandedMilestoneIds());
    if (current.has(milestoneId)) {
      current.delete(milestoneId);
    } else {
      current.add(milestoneId);
    }
    this.expandedMilestoneIds.set(current);
  }

  selectTask(leaf: TaskTreeTaskLeaf): void {
    this.selectedMilestoneId.set(null);
    this.selectedTaskId.set(leaf.id);
  }

  inspectMilestone(milestone: TaskTreeMilestoneNode, event: MouseEvent): void {
    event.stopPropagation();
    this.selectedTaskId.set(null);
    this.selectedMilestoneId.set(milestone.id);
  }

  closeInspector(): void {
    this.selectedTaskId.set(null);
    this.selectedMilestoneId.set(null);
  }

  onAddRootTask(): void {
    if (this.readonly()) return;
    this.addTask.emit({});
  }

  onAddTaskToMilestone(event: { milestoneId: string | null; sequenceOrder: number }): void {
    if (this.readonly()) return;
    this.addTask.emit(event);
  }

  onTaskChange(event: { index: number; patch: Partial<EditableProposedTaskItem> }): void {
    this.taskChange.emit(event);
  }

  onMoveTask(event: { index: number; direction: 'UP' | 'DOWN' }): void {
    this.moveTask.emit(event);
  }

  onRemoveTask(index: number): void {
    const target = this.tasks()[index];
    const targetId = target ? resolveTaskLeafId(target, index) : null;
    if (targetId && this.selectedTaskId() === targetId) {
      this.selectedTaskId.set(null);
    }
    this.removeTask.emit(index);
  }

  onJumpToTask(targetId: string): void {
    // Clear active filters if target wouldn't otherwise be visible
    const allTasks = this.tasks();
    const matchIdx = allTasks.findIndex(
      (t, idx) => t.task_id === targetId || resolveTaskLeafId(t, idx) === targetId
    );
    const resolvedId =
      matchIdx >= 0 ? resolveTaskLeafId(allTasks[matchIdx], matchIdx) : targetId;

    if (this.isFiltering()) {
      const visibleAlready = this.phases().some(p =>
        p.milestones.some(m => m.allVisibleTasks.some(l => l.id === resolvedId))
      );
      if (!visibleAlready) {
        this.resetFilters();
      }
    }

    // Find containing milestone and auto-expand it
    for (const phase of this.phases()) {
      for (const ms of phase.milestones) {
        if (ms.allVisibleTasks.some(l => l.id === resolvedId)) {
          const next = new Set(this.expandedMilestoneIds());
          next.add(ms.id);
          this.expandedMilestoneIds.set(next);
          break;
        }
      }
    }

    this.selectedMilestoneId.set(null);
    this.selectedTaskId.set(resolvedId);

    if (matchIdx >= 0) {
      const el = this.document.querySelector(`[data-testid="proposed-task-card-${matchIdx}"]`);
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }
  }

  getDesktopRowCount(ms: TaskTreeMilestoneNode): number {
    return Math.max(ms.leftTasks.length, ms.rightTasks.length, 1);
  }

  getTaskGridRow(visibleIndex: number): number {
    return Math.floor(visibleIndex / 2) + 1;
  }

  getTaskGridCol(leaf: TaskTreeTaskLeaf): number {
    return leaf.side === 'left' ? 1 : 3;
  }

  formatPhaseIndex(order: number): string {
    return order < 10 ? `0${order}` : String(order);
  }
}

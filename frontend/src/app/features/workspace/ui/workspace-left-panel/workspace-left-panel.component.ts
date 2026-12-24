import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  output,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock,
  EyeOff,
  Focus,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Maximize2,
  Minimize2,
  Palette,
  PanelLeftClose,
  RotateCw,
  Shield,
  StickyNote,
  Volume2,
  VolumeX,
  X,
} from 'lucide-angular';
import { evaluateTakeawayCheck } from '@core/services/workspace-session.service';
import { TaskResourceListComponent } from '@shared/ui/task-resource-list/task-resource-list.component';
import { normalizeTaskResources } from '@shared/ui/task-resource-list/task-resource.utils';
import { BadgeDirective } from '@shared/ui/badge/badge.directive';
import { ButtonDirective } from '@shared/ui/button/button.directive';
import { EmptyStateComponent } from '@shared/ui/empty-state/empty-state.component';
import {
  StudySessionResponse,
  TaskFilterMode,
  TaskResponse,
  TodayProgressSummary,
  WorkspaceToolPopover,
} from '../../models/workspace.model';

const TARGET_POMODOROS_PER_DAY = 4;

@Component({
  selector: 'ff-workspace-left-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterLink,
    LucideAngularModule,
    ButtonDirective,
    BadgeDirective,
    EmptyStateComponent,
    TaskResourceListComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Check,
        CheckCircle2,
        Clock,
        EyeOff,
        Focus,
        Maximize2,
        Minimize2,
        Palette,
        PanelLeftClose,
        RotateCw,
        Shield,
        StickyNote,
        Volume2,
        VolumeX,
        X,
      }),
    },
  ],
  styleUrl: './workspace-left-panel.component.scss',
  templateUrl: './workspace-left-panel.component.html',
})
export class WorkspaceLeftPanelComponent {
  readonly progress = input.required<TodayProgressSummary>();
  readonly completedPomodorosToday = input<number>(0);
  readonly localDate = input<string>('');
  readonly tasks = input.required<TaskResponse[]>();
  readonly activeSession = input<StudySessionResponse | null>(null);
  readonly activeSessionTasks = input<TaskResponse[]>([]);
  readonly pendingTakeawaySession = input<StudySessionResponse | null>(null);
  readonly debtDate = (startedAt: string): string =>
    new Date(startedAt).toLocaleDateString('vi-VN');
  readonly selectedTaskIds = input.required<string[]>();
  readonly isSubmitting = input<boolean>(false);
  readonly togglingTaskId = input<string | null>(null);
  readonly isLoading = input<boolean>(false);
  readonly isFullscreen = input<boolean>(false);
  readonly focusMode = input<boolean>(false);
  readonly activeFocusTaskId = input<string | null>(null);
  readonly activeTool = input<WorkspaceToolPopover>(null);
  readonly isAnySoundPlaying = input<boolean>(false);
  readonly isMuted = input<boolean>(false);
  readonly tabGuardEnabled = input<boolean>(false);
  readonly focusScore = input<number>(100);
  readonly notesPanelOpen = input<boolean>(false);
  readonly notesCount = input<number>(0);

  readonly toggleSelectTask = output<string>();
  readonly toggleTaskComplete = output<TaskResponse>();
  readonly resolveDebt = output<{ sessionId: string; takeaway: string; selfConfidence: number }>();
  readonly collapsePanel = output<void>();
  readonly refreshWorkspace = output<void>();
  readonly toggleFullscreen = output<void>();
  readonly toggleFocusMode = output<void>();
  readonly selectFocusTask = output<string>();
  readonly attemptSwitchOutsideTask = output<TaskResponse>();
  readonly toggleTool = output<Exclude<WorkspaceToolPopover, null>>();
  readonly toggleNotesPanel = output<void>();

  protected readonly confidenceScores = [1, 2, 3, 4, 5] as const;
  protected readonly targetPomodoros = TARGET_POMODOROS_PER_DAY;

  readonly filterMode = signal<TaskFilterMode>('all');

  readonly debtTakeaway = signal<string>('');
  readonly debtConfidence = signal<number>(3);

  readonly debtTakeawayCheck = computed(() => evaluateTakeawayCheck(this.debtTakeaway()));

  readonly formattedLocalDate = computed<string>(() => {
    const raw = this.localDate().trim();
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
    return match ? `${match[3]}/${match[2]}/${match[1]}` : raw;
  });

  readonly clampedPercentage = computed(() =>
    Math.max(0, Math.min(100, Math.round(this.progress().percentage)))
  );

  readonly todoCount = computed(
    () =>
      this.tasks().filter((t) => t.status !== 'COMPLETED' && t.status !== 'CANCELLED').length
  );

  readonly overdueCount = computed(
    () =>
      this.tasks().filter(
        (t) => t.is_overdue && t.status !== 'COMPLETED' && t.status !== 'CANCELLED'
      ).length
  );

  readonly filteredTasks = computed<TaskResponse[]>(() => this.applyFilter(this.tasks()));

  readonly filteredActiveTasks = computed<TaskResponse[]>(() =>
    this.applyFilter(this.activeSessionTasks())
  );

  readonly filteredRemainingTasks = computed<TaskResponse[]>(() => {
    const activeIds = new Set(this.activeSessionTasks().map((t) => t.id));
    return this.filteredTasks().filter((t) => !activeIds.has(t.id));
  });

  private readonly selectedRoadmapId = computed<string | null>(() => {
    const selectedIds = this.selectedTaskIds();
    if (selectedIds.length === 0) return null;
    const firstSelected = this.tasks().find((t) => selectedIds.includes(t.id));
    return firstSelected?.roadmap_id ?? null;
  });

  isTaskSelected(taskId: string): boolean {
    return this.selectedTaskIds().includes(taskId);
  }

  getSelectDisabledReason(task: TaskResponse): string | null {
    if (task.status === 'COMPLETED') return 'Đã hoàn thành';
    if (task.status === 'CANCELLED') return 'Đã hủy';
    if (task.is_blocked) return 'Bị chặn';
    const lockedRoadmapId = this.selectedRoadmapId();
    if (lockedRoadmapId && task.roadmap_id !== lockedRoadmapId && !this.isTaskSelected(task.id)) {
      return 'Khác lộ trình';
    }
    return null;
  }

  statusLabel(status: string): string {
    switch (status) {
      case 'COMPLETED':
        return 'Hoàn thành';
      case 'IN_PROGRESS':
        return 'Đang học';
      case 'CANCELLED':
        return 'Đã hủy';
      case 'SKIPPED':
        return 'Bỏ qua';
      default:
        return 'Chờ thực hiện';
    }
  }

  hasTaskResources(task: TaskResponse): boolean {
    return normalizeTaskResources(task.learning_resources).length > 0;
  }

  onToggleCompleteClick(event: Event, task: TaskResponse): void {
    event.stopPropagation();
    this.toggleTaskComplete.emit(task);
  }

  onDebtTakeawayInput(event: Event): void {
    const target = event.target as HTMLTextAreaElement | null;
    this.debtTakeaway.set(target?.value ?? '');
  }

  submitDebt(sessionId: string): void {
    if (!this.debtTakeawayCheck().isValid || this.isSubmitting()) return;
    this.resolveDebt.emit({
      sessionId,
      takeaway: this.debtTakeaway().trim(),
      selfConfidence: this.debtConfidence(),
    });
  }

  private applyFilter(list: TaskResponse[]): TaskResponse[] {
    const mode = this.filterMode();
    if (mode === 'todo') {
      return list.filter((t) => t.status !== 'COMPLETED' && t.status !== 'CANCELLED');
    }
    if (mode === 'overdue') {
      return list.filter(
        (t) => t.is_overdue && t.status !== 'COMPLETED' && t.status !== 'CANCELLED'
      );
    }
    return list;
  }
}

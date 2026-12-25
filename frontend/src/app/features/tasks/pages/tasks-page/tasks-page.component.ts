import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  OnInit,
  computed,
  inject,
  linkedSignal,
  signal,
  viewChild,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, finalize, forkJoin, map, switchMap, timer } from 'rxjs';
import { ConfirmationService } from 'primeng/api';
import { Dialog } from 'primeng/dialog';
import {
  Calendar,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  ListPlus,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Zap,
} from 'lucide-angular';
import { AppToastService } from '@core/services/app-toast.service';
import { AuthService } from '@core/services/auth.service';
import { TaskReopenScheduleService } from '@core/services/task-reopen-schedule.service';
import { ReopenSuggestion, dateInZone, suggestReopenSlots } from '../../models/reopen-suggestion';
import { EmptyStateComponent } from '@shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/ui/error-state/error-state.component';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import { TasksStore } from '../../data/tasks.store';
import { parseTaskApiError } from '../../data/task.service';
import {
  CompleteTaskRequest,
  CreateTaskRequest,
  MicroStep,
  MicroStepSuggestion,
  RescheduleTaskRequest,
  ReopenTaskRequest,
  TaskApiError,
  TaskFilterTab,
  TaskResponse,
  UpdateTaskRequest,
  canSplitTask,
} from '../../models/task.model';
import { TaskFilterBarComponent } from '../../ui/task-filter-bar/task-filter-bar.component';
import { TaskQueueRowComponent } from '../../ui/task-queue-row/task-queue-row.component';
import { TaskAttentionCardComponent } from '../../ui/task-attention-card/task-attention-card.component';
import { TaskInspectorPanelComponent } from '../../ui/task-inspector-panel/task-inspector-panel.component';
import { TaskFormDialogComponent } from '../../ui/dialogs/task-form-dialog/task-form-dialog.component';
import { TaskCompleteDialogComponent } from '../../ui/dialogs/task-complete-dialog/task-complete-dialog.component';
import { TaskMicroStepsDialogComponent } from '../../ui/dialogs/task-micro-steps-dialog/task-micro-steps-dialog.component';
import { TaskRescheduleDialogComponent } from '../../ui/dialogs/task-reschedule-dialog/task-reschedule-dialog.component';

interface EmptyStateCopy {
  title: string;
  description: string;
}

const TASK_PAGE_SIZE = 20;

@Component({
  selector: 'app-tasks-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterLink,
    Dialog,
    LucideAngularModule,
    ErrorStateComponent,
    EmptyStateComponent,
    PageHeaderComponent,
    TaskFilterBarComponent,
    TaskQueueRowComponent,
    TaskAttentionCardComponent,
    TaskInspectorPanelComponent,
    TaskFormDialogComponent,
    TaskCompleteDialogComponent,
    TaskRescheduleDialogComponent,
    TaskMicroStepsDialogComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Calendar,
        ListPlus,
        Pencil,
        Play,
        Plus,
        RefreshCw,
        Zap,
      }),
    },
  ],
  templateUrl: './tasks-page.component.html',
})
export class TasksPageComponent implements OnInit {
  readonly store = inject(TasksStore);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });
  private readonly toast = inject(AppToastService);
  private readonly scheduleService = inject(TaskReopenScheduleService);
  readonly authService = inject(AuthService);

  private readonly searchInput$ = new Subject<string>();

  protected readonly skeletonRows = [1, 2, 3, 4, 5] as const;

  // Local UI state for dialogs and debounced search
  readonly searchInputValue = signal<string>('');
  readonly inspectorOpen = signal(false);
  private readonly taskList = viewChild<ElementRef<HTMLElement>>('taskList');
  private inspectorTrigger: HTMLButtonElement | null = null;

  readonly pageCount = computed(() => Math.max(1, Math.ceil(this.store.displayedTasks().length / TASK_PAGE_SIZE)));
  readonly pageIndex = linkedSignal<number, number>({
    source: this.pageCount,
    computation: (count, previous) => Math.min(previous?.value ?? 0, count - 1),
  });
  readonly pageStart = computed(() => this.pageIndex() * TASK_PAGE_SIZE);
  readonly pageTasks = computed(() => this.store.displayedTasks().slice(this.pageStart(), this.pageStart() + TASK_PAGE_SIZE));

  readonly formDialogOpen = signal<boolean>(false);
  readonly editingTask = signal<TaskResponse | null>(null);

  readonly completeDialogOpen = signal<boolean>(false);
  readonly completingTask = signal<TaskResponse | null>(null);

  readonly moveSuggestions = signal<ReopenSuggestion[]>([]);
  readonly moveStatus = signal('');
  readonly rescheduleDialogOpen = signal<boolean>(false);
  readonly reschedulingTask = signal<TaskResponse | null>(null);

  protected readonly canSplitTask = canSplitTask;
  readonly splittingTask = signal<TaskResponse | null>(null);
  readonly microStepSuggestion = signal<MicroStepSuggestion | null>(null);
  readonly suggestingMicroSteps = signal(false);

  readonly dialogError = signal<TaskApiError | null>(null);
  readonly reopenDialogOpen = signal(false);
  readonly reopeningTask = signal<TaskResponse | null>(null);
  readonly reopenLoading = signal(false);
  readonly reopenError = signal<string | null>(null);
  readonly reopenSuggestions = signal<ReopenSuggestion[]>([]);
  readonly selectedReopenSlot = signal<ReopenSuggestion | null>(null);

  readonly anyDialogOpen = computed(
    () =>
      this.formDialogOpen() ||
      this.completeDialogOpen() ||
      this.rescheduleDialogOpen() ||
      !!this.splittingTask() ||
      this.inspectorOpen()
  );

  readonly pageError = computed(() => (this.anyDialogOpen() ? null : this.store.error()));

  readonly emptyStateCopy = computed<EmptyStateCopy>(() => {
    const hasCustomFilter =
      Boolean(this.store.selectedRoadmapId()) ||
      Boolean(this.store.selectedMilestoneId()) ||
      this.store.searchQuery().trim().length > 0;

    switch (this.store.activeTab()) {
      case 'overdue':
        return {
          title: 'Không có nhiệm vụ quá hạn',
          description:
            'Hiện tại bạn không có nhiệm vụ nào bị trễ so với lịch dự kiến.',
        };
      case 'stalled':
        return {
          title: 'Không có nhiệm vụ đình trệ',
          description:
            'Không có nhiệm vụ nào bị dời lịch từ 3 lần trở lên cần can thiệp.',
        };
      case 'blocked':
        return {
          title: 'Không có nhiệm vụ bị chặn',
          description:
            'Tất cả nhiệm vụ đang sẵn sàng thực hiện hoặc chưa có điều kiện tiên quyết chưa xong.',
        };
      case 'backlog':
        return {
          title: 'Hàng chờ ưu tiên đang trống',
          description:
            'Không có nhiệm vụ nào đang chờ xếp lịch trong Hàng chờ.',
        };
      case 'scheduled':
        return {
          title: 'Chưa có nhiệm vụ đã lên lịch',
          description:
            'Hãy áp dụng đề xuất lịch học từ Lộ trình hoặc tự chọn ngày học cho nhiệm vụ trong Hàng chờ.',
        };
      case 'completed':
        return {
          title: 'Chưa có nhiệm vụ hoàn thành',
          description:
            'Hoàn thành phiên học kèm ghi chú rút ra để tích lũy tiến độ và cập nhật hồ sơ năng lực.',
        };
      case 'all':
      default:
        return {
          title: hasCustomFilter
            ? 'Không tìm thấy nhiệm vụ phù hợp'
            : 'Hàng đợi nhiệm vụ đang trống',
          description: hasCustomFilter
            ? 'Thử đổi từ khóa hoặc chọn lộ trình, cột mốc khác.'
            : 'Nhiệm vụ sẽ tự động xuất hiện khi bạn kích hoạt lộ trình, hoặc bấm "Thêm nhiệm vụ".',
        };
    }
  });

  ngOnInit(): void {
    this.searchInput$
      .pipe(
        switchMap((query) => {
          if (query === '') return this.store.setSearchQuery('');
          return timer(250).pipe(switchMap(() => this.store.setSearchQuery(query)));
        }),
        takeUntilDestroyed(this.destroyRef)
      )
      .subscribe();

    this.store
      .initialize()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe();
  }

  refreshAll(): void {
    const hadItems = this.store.tasks().length > 0 || this.store.backlogTasks().length > 0;
    this.store
      .refreshAll(true)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          const err = this.store.error();
          if (err && hadItems) {
            this.toast.error('Không thể làm mới danh sách', err.message, {
              correlationId: err.correlationId,
              retryAfterSeconds: err.retryAfterSeconds,
            });
          }
        },
        error: (err: unknown) => {
          if (hadItems) {
            const parsed = parseTaskApiError(err, 'Không thể làm mới danh sách nhiệm vụ.');
            this.toast.error('Không thể làm mới danh sách', parsed.message, {
              correlationId: parsed.correlationId,
              retryAfterSeconds: parsed.retryAfterSeconds,
            });
          }
        },
      });
  }

  onTabChange(tab: TaskFilterTab): void {
    this.pageIndex.set(0);
    this.store
      .setActiveTab(tab)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe();
  }

  onRoadmapChange(roadmapId: string): void {
    this.pageIndex.set(0);
    this.store
      .setRoadmapFilter(roadmapId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe();
  }

  onMilestoneChange(milestoneId: string): void {
    this.pageIndex.set(0);
    this.store
      .setMilestoneFilter(milestoneId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe();
  }

  onSearchInput(query: string): void {
    this.pageIndex.set(0);
    this.searchInputValue.set(query);
    this.searchInput$.next(query);
  }

  changePage(page: number): void {
    this.pageIndex.set(page);
    const list = this.taskList()?.nativeElement;
    list?.focus({ preventScroll: true });
    list?.scrollIntoView?.({ block: 'start' });
  }

  onSelectTask(task: TaskResponse, row?: HTMLElement): void {
    this.inspectorTrigger = row?.querySelector<HTMLButtonElement>('[data-testid="task-row-select-btn"]') ?? null;
    this.store.selectTask(task.id);
    this.inspectorOpen.set(true);
  }

  onInspectorHide(): void {
    this.store.selectTask(null);
    const target = this.inspectorTrigger?.isConnected ? this.inspectorTrigger : this.taskList()?.nativeElement;
    this.inspectorTrigger = null;
    target?.focus();
  }

  onJumpToPredecessor(predecessorId: string): void {
    this.store.selectTask(predecessorId);
  }

  // Create & Edit Task
  openCreateDialog(): void {
    this.dialogError.set(null);
    this.editingTask.set(null);
    this.formDialogOpen.set(true);
  }

  openEditDialog(task: TaskResponse): void {
    this.dialogError.set(null);
    this.editingTask.set(task);
    this.formDialogOpen.set(true);
  }

  onFormDialogVisibleChange(visible: boolean): void {
    this.formDialogOpen.set(visible);
    if (!visible) {
      this.dialogError.set(null);
      this.editingTask.set(null);
    }
  }

  onFormRoadmapChanged(roadmapId: string): void {
    this.store
      .loadMilestonesForRoadmap(roadmapId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe();
  }

  onSubmitCreateTask(payload: CreateTaskRequest): void {
    this.dialogError.set(null);
    this.store
      .createTask(payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (created) => {
          this.formDialogOpen.set(false);
          this.toast.success(
            'Đã tạo nhiệm vụ',
            `Đã thêm "${created.title}" vào hàng đợi học tập.`
          );
        },
        error: (err: unknown) => {
          this.dialogError.set(parseTaskApiError(err, 'Không thể tạo nhiệm vụ mới.'));
        },
      });
  }

  onSubmitUpdateTask(event: { taskId: string; payload: UpdateTaskRequest }): void {
    this.dialogError.set(null);
    this.store
      .updateTask(event.taskId, event.payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (updated) => {
          this.formDialogOpen.set(false);
          this.editingTask.set(null);
          this.toast.success('Đã cập nhật nhiệm vụ', `Đã lưu thay đổi cho "${updated.title}".`);
        },
        error: (err: unknown) => {
          this.dialogError.set(parseTaskApiError(err, 'Không thể cập nhật nhiệm vụ.'));
        },
      });
  }

  // Complete & Reopen
  openCompleteDialog(task: TaskResponse): void {
    this.dialogError.set(null);
    this.completingTask.set(task);
    this.completeDialogOpen.set(true);
  }

  onCompleteDialogVisibleChange(visible: boolean): void {
    this.completeDialogOpen.set(visible);
    if (!visible) {
      this.completingTask.set(null);
      this.dialogError.set(null);
    }
  }

  onSubmitCompleteTask(event: { taskId: string; payload: CompleteTaskRequest }): void {
    this.dialogError.set(null);
    this.store
      .completeTask(event.taskId, event.payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (completed) => {
          this.completeDialogOpen.set(false);
          this.completingTask.set(null);
          this.toast.success(
            'Hoàn thành nhiệm vụ',
            `Đã ghi nhận ghi chú rút ra cho "${completed.title}".`
          );
        },
        error: (err: unknown) => {
          this.dialogError.set(parseTaskApiError(err, 'Không thể đánh dấu hoàn thành nhiệm vụ.'));
        },
      });
  }

  private loadSuggestions(task: TaskResponse, moving: boolean) {
    const timezone = this.authService.userTimezone();
    const today = dateInZone(new Date(), timezone);
    const unlocksTask = this.store.tasks().some(other =>
      other.status !== 'COMPLETED' && other.status !== 'CANCELLED' && other.predecessor_ids?.includes(task.id));
    const nextWeek = new Date(`${today}T00:00:00Z`);
    nextWeek.setUTCDate(nextWeek.getUTCDate() + 7);
    return forkJoin([
      this.scheduleService.getWeek(today),
      this.scheduleService.getWeek(nextWeek.toISOString().slice(0, 10)),
      this.scheduleService.getPeakPeriods(),
    ]).pipe(
      map(([current, next, peaks]) => suggestReopenSlots(
        [current, next], task.estimated_minutes, timezone, new Date(), {
          peaks,
          priority: unlocksTask || task.priority_rank === 1 || (task.out_degree ?? 0) > 0 ||
            task.is_overdue || task.reschedule_count > 0,
          movingId: moving ? task.id : undefined,
          originalStart: moving ? task.scheduled_start : null,
        })),
      takeUntilDestroyed(this.destroyRef),
    );
  }

  onReopenTask(task: TaskResponse): void {
    this.reopeningTask.set(task);
    this.reopenDialogOpen.set(true);
    this.reopenError.set(null);
    this.reopenSuggestions.set([]);
    this.selectedReopenSlot.set(null);
    this.reopenLoading.set(true);
    this.loadSuggestions(task, false).subscribe({
      next: slots => {
        if (this.reopeningTask() !== task) return;
        this.reopenSuggestions.set(slots);
        this.reopenLoading.set(false);
      },
      error: () => {
        if (this.reopeningTask()?.id !== task.id) return;
        this.reopenError.set('Không tải được lịch hiện tại. Bạn vẫn có thể mở lại vào Hàng chờ.');
        this.reopenLoading.set(false);
      },
    });
  }

  onReopenDialogVisibleChange(visible: boolean): void {
    this.reopenDialogOpen.set(visible);
    if (!visible) this.reopeningTask.set(null);
  }

  confirmReopenTask(task: TaskResponse): void {
    const slot = this.selectedReopenSlot();
    const payload: ReopenTaskRequest = slot ? {
      scheduled_date: slot.date,
      scheduled_start: slot.startIso,
      scheduled_end: slot.endIso,
      confirm_soft_overflow: false,
    } : { confirm_soft_overflow: false };
    this.store
      .reopenTask(task.id, payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (reopened) => {
          this.onReopenDialogVisibleChange(false);
          this.toast.info(
            'Đã mở lại nhiệm vụ',
            `"${reopened.title}" đã quay lại trạng thái cần học.`
          );
        },
        error: (err: unknown) => {
          const parsed = parseTaskApiError(err, 'Không thể mở lại nhiệm vụ.');
          this.reopenError.set(parsed.message);
          this.toast.error('Lỗi thao tác', parsed.message, {
            correlationId: parsed.correlationId,
            retryAfterSeconds: parsed.retryAfterSeconds,
          });
        },
      });
  }

  // Reschedule & STALLED Intervention
  openRescheduleDialog(task: TaskResponse): void {
    this.dialogError.set(null);
    this.reschedulingTask.set(task);
    this.rescheduleDialogOpen.set(true);
    this.moveSuggestions.set([]);
    this.moveStatus.set('Đang tìm giờ học phù hợp…');
    this.loadSuggestions(task, true).subscribe({
      next: slots => {
        if (this.reschedulingTask() !== task) return;
        this.moveSuggestions.set(slots);
        this.moveStatus.set(slots.length ? '' : 'Chưa tìm thấy giờ khác trong 14 ngày tới. Bạn có thể nhập giờ bên dưới.');
      },
      error: () => {
        if (this.reschedulingTask() === task) this.moveStatus.set('Không tải được lịch. Bạn vẫn có thể nhập giờ bên dưới.');
      },
    });
  }

  onRescheduleDialogVisibleChange(visible: boolean): void {
    this.rescheduleDialogOpen.set(visible);
    if (!visible) {
      this.reschedulingTask.set(null);
      this.dialogError.set(null);
    }
  }

  onSubmitRescheduleTask(event: { taskId: string; payload: RescheduleTaskRequest }): void {
    this.dialogError.set(null);
    this.store
      .rescheduleTask(event.taskId, event.payload)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (updated) => {
          this.rescheduleDialogOpen.set(false);
          this.reschedulingTask.set(null);
          const movedToBacklog = !updated.scheduled_date;
          this.toast.success(
            movedToBacklog ? 'Đã chuyển vào Hàng chờ' : 'Đã cập nhật lịch học',
            movedToBacklog
              ? `"${updated.title}" đã được đưa vào Hàng chờ.`
              : `Đã dời "${updated.title}" sang ngày ${updated.scheduled_date}.`
          );
        },
        error: (err: unknown) => {
          this.dialogError.set(parseTaskApiError(err, 'Không thể dời lịch nhiệm vụ.'));
        },
      });
  }

  // Micro-stepping
  openMicroStepsDialog(task: TaskResponse): void {
    this.dialogError.set(null);
    this.microStepSuggestion.set(null);
    this.splittingTask.set(task);
  }

  onSplitFromReschedule(task: TaskResponse): void {
    this.onRescheduleDialogVisibleChange(false);
    this.openMicroStepsDialog(task);
  }

  onMicroStepsVisibleChange(visible: boolean): void {
    if (visible) return;
    this.splittingTask.set(null);
    this.microStepSuggestion.set(null);
    this.dialogError.set(null);
  }

  onSuggestMicroSteps(task: TaskResponse): void {
    if (this.suggestingMicroSteps()) return;
    this.dialogError.set(null);
    this.suggestingMicroSteps.set(true);
    this.store
      .suggestMicroSteps(task.id)
      .pipe(
        finalize(() => this.suggestingMicroSteps.set(false)),
        takeUntilDestroyed(this.destroyRef)
      )
      .subscribe({
        next: (suggestion) => {
          if (this.splittingTask()?.id === task.id) this.microStepSuggestion.set(suggestion);
        },
        error: (err: unknown) => {
          if (this.splittingTask()?.id === task.id) {
            this.dialogError.set(
              parseTaskApiError(err, 'AI chưa gợi ý được lúc này. Bạn vẫn có thể tự nhập các bước.')
            );
          }
        },
      });
  }

  onSubmitMicroSteps(event: { taskId: string; steps: MicroStep[] }): void {
    this.dialogError.set(null);
    this.store
      .splitTask(event.taskId, event.steps)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ steps, original_task: original }) => {
          this.onMicroStepsVisibleChange(false);
          this.inspectorOpen.set(false);
          const waiting = steps.filter((step) => !step.scheduled_date).length;
          this.toast.success(
            `Đã chia thành ${steps.length} bước nhỏ`,
            waiting
              ? `${waiting} bước đang ở Hàng chờ vì chưa có giờ phù hợp.`
              : `Bạn có thể bắt đầu từ "${steps[0]?.title ?? original.title}".`
          );
        },
        error: (err: unknown) => {
          this.dialogError.set(parseTaskApiError(err, 'Chưa thể chia nhiệm vụ này.'));
        },
      });
  }

  // Cancel Task via PrimeNG ConfirmDialog (NO window.confirm)
  confirmCancelTask(task: TaskResponse): void {
    const executeCancel = () => {
      this.store
        .deleteTask(task.id)
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe({
          next: (result) => {
            const isSoftCancelled = result.status === 'CANCELLED';
            this.toast.info(
              'Đã hủy nhiệm vụ',
              isSoftCancelled
                ? `"${task.title}" đã được chuyển sang trạng thái đã hủy để bảo toàn lịch sử học tập.`
                : `Đã hủy nhiệm vụ "${task.title}".`
            );
          },
          error: (err: unknown) => {
            const parsed = parseTaskApiError(err, 'Không thể hủy nhiệm vụ.');
            this.toast.error('Không thể hủy nhiệm vụ', parsed.message, {
              correlationId: parsed.correlationId,
              retryAfterSeconds: parsed.retryAfterSeconds,
            });
          },
        });
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        header: 'Xác nhận hủy nhiệm vụ',
        message: `Bạn có chắc chắn muốn hủy nhiệm vụ "${task.title}"? Nhiệm vụ đã có phiên học sẽ được giữ lại ở trạng thái đã hủy để bảo toàn lịch sử.`,
        acceptLabel: 'Xác nhận hủy',
        rejectLabel: 'Giữ lại',
        acceptButtonStyleClass: 'p-button-danger p-button-sm',
        rejectButtonStyleClass: 'p-button-text p-button-sm',
        accept: executeCancel,
      });
    } else {
      executeCancel();
    }
  }

  // Prerequisite Dependency Manager
  onAddDependency(event: { taskId: string; predecessorId: string }): void {
    this.store
      .addDependency(event.taskId, {
        predecessor_id: event.predecessorId,
        is_mandatory: true,
      })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.toast.success(
            'Đã thêm điều kiện tiên quyết',
            'Thứ tự học trước–sau đã được cập nhật.'
          );
        },
        error: () => {
          // Inline dependency-error-alert in TaskInspectorPanel already presents the error
        },
      });
  }

  onRemoveDependency(event: { taskId: string; predecessorId: string }): void {
    const executeRemove = () => {
      this.store
        .removeDependency(event.taskId, event.predecessorId)
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe({
          next: () => {
            this.toast.info(
              'Đã gỡ điều kiện tiên quyết',
              'Đã xóa liên kết bài học tiền đề.'
            );
          },
          error: () => {
            // Inline dependency-error-alert in TaskInspectorPanel already presents the error
          },
        });
    };

    if (this.confirmationService) {
      this.confirmationService.confirm({
        header: 'Gỡ điều kiện tiên quyết?',
        message:
          'Bạn có chắc chắn muốn gỡ liên kết nhiệm vụ tiên quyết này khỏi thứ tự học trước–sau?',
        acceptLabel: 'Gỡ phụ thuộc',
        rejectLabel: 'Giữ lại',
        acceptButtonStyleClass: 'p-button-danger',
        rejectButtonStyleClass: 'p-button-text',
        dismissableMask: true,
        closeOnEscape: true,
        accept: executeRemove,
      });
    } else {
      executeRemove();
    }
  }

  // Quick Launch MVS 10-15p session -> /workspace
  onStartMvs(task: TaskResponse): void {
    this.store
      .launchMvsSession(task.id, 15)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.toast.success(
            'Đã mở phiên học ngắn 15 phút',
            `Đang chuyển vào không gian học tập cho "${task.title}".`
          );
          void this.router.navigate(['/workspace'], {
            queryParams: { taskId: task.id, mode: 'MVS' },
          });
        },
        error: (err: unknown) => {
          const parsed = parseTaskApiError(err, 'Không thể mở phiên học ngắn.');
          this.toast.error('Không thể mở phiên học ngắn', parsed.message, {
            correlationId: parsed.correlationId,
            retryAfterSeconds: parsed.retryAfterSeconds,
          });
        },
      });
  }
}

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
import { Subject, debounceTime, distinctUntilChanged, switchMap } from 'rxjs';
import { ConfirmationService } from 'primeng/api';
import { Dialog } from 'primeng/dialog';
import {
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  RefreshCw,
} from 'lucide-angular';
import { AppToastService } from '../../../core/services/app-toast.service';
import { EmptyStateComponent } from '../../../shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import { TasksStore } from '../data/tasks.store';
import { parseTaskApiError } from '../services/task.service';
import {
  CompleteTaskRequest,
  CreateTaskRequest,
  RescheduleTaskRequest,
  TaskApiError,
  TaskFilterTab,
  TaskResponse,
  UpdateTaskRequest,
} from '../models/task.model';
import { TaskFilterBarComponent } from '../ui/task-filter-bar.component';
import { TaskQueueRowComponent } from '../ui/task-queue-row.component';
import { TaskAttentionCardComponent } from '../ui/task-attention-card.component';
import { TaskInspectorPanelComponent } from '../ui/task-inspector-panel.component';
import { TaskFormDialogComponent } from '../ui/task-form-dialog.component';
import { TaskCompleteDialogComponent } from '../ui/task-complete-dialog.component';
import { TaskRescheduleDialogComponent } from '../ui/task-reschedule-dialog.component';

interface EmptyStateCopy {
  title: string;
  description: string;
  showResetFilter: boolean;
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
    TaskFilterBarComponent,
    TaskQueueRowComponent,
    TaskAttentionCardComponent,
    TaskInspectorPanelComponent,
    TaskFormDialogComponent,
    TaskCompleteDialogComponent,
    TaskRescheduleDialogComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Plus,
        RefreshCw,
      }),
    },
  ],
  template: `
    <div class="mx-auto w-full max-w-7xl space-y-5 px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
      <!-- Crisp Single-Row Header -->
      <header class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div class="min-w-0 flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <h1 class="font-serif text-[28px] font-normal tracking-tight leading-tight text-[var(--on-surface)]">
            Danh sách nhiệm vụ
          </h1>
          <span class="ff-tabular text-[13px] text-[var(--on-surface-variant)]">
            {{ store.tabCounts().all }} nhiệm vụ &middot; {{ store.tabCounts().overdue }} quá hạn
          </span>
        </div>

        <div class="flex items-center gap-2 shrink-0">
          <button
            type="button"
            data-testid="refresh-tasks-btn"
            [disabled]="store.loading()"
            (click)="refreshAll()"
            aria-label="Làm mới danh sách nhiệm vụ"
            title="Làm mới danh sách"
            class="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] disabled:opacity-50 cursor-pointer transition-colors"
          >
            <lucide-icon
              name="refresh-cw"
              [size]="14"
              [class.animate-spin]="store.loading()"
              aria-hidden="true"
            ></lucide-icon>
          </button>

          <button
            type="button"
            data-testid="open-create-task-btn"
            (click)="openCreateDialog()"
            class="btn-pill-action primary min-h-9 px-4"
          >
            <lucide-icon name="plus" [size]="14" aria-hidden="true"></lucide-icon>
            <span>Thêm nhiệm vụ</span>
          </button>
        </div>
      </header>

      <!-- Page-level Error Banner -->
      @if (pageError(); as err) {
        <ff-error-state
          data-testid="tasks-error-banner"
          title="Không thể tải danh sách nhiệm vụ"
          [message]="err.message"
          [code]="err.code"
          [correlationId]="err.correlationId ?? null"
          [dismissible]="true"
          [compact]="true"
          (retry)="refreshAll()"
          (dismiss)="store.clearError()"
        />
      }

      <div
        data-testid="tasks-workspace"
        class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden min-h-[540px] lg:min-h-0"
      >
        <div class="min-w-0 flex flex-col">
          <ff-task-filter-bar
            [activeTab]="store.activeTab()"
            [tabCounts]="store.tabCounts()"
            [roadmaps]="store.roadmaps()"
            [milestones]="store.availableMilestones()"
            [selectedRoadmapId]="store.selectedRoadmapId()"
            [selectedMilestoneId]="store.selectedMilestoneId()"
            [searchQuery]="searchInputValue()"
            [totalCount]="store.totalCount()"
            (tabChange)="onTabChange($event)"
            (roadmapChange)="onRoadmapChange($event)"
            (milestoneChange)="onMilestoneChange($event)"
            (searchChange)="onSearchInput($event)"
            (clearAll)="onClearFilters()"
          />

          <ff-task-attention-card
            [summary]="store.attentionSummary()"
            [recoveringRoadmapId]="store.recoveringRoadmapId()"
            (quickFilter)="onTabChange($event)"
            (triggerRecovery)="onTriggerOverdueRecovery($event)"
          />

          <!-- Flat Linear Task Queue -->
          <section
            #taskList
            aria-label="Danh sách hàng đợi nhiệm vụ"
            tabindex="-1"
            class="flex-1 min-w-0 scroll-mt-24"
          >
            @if (store.loading() && store.displayedTasks().length === 0) {
              <!-- Skeleton Loaders -->
              <div
                class="divide-y divide-[var(--hairline-subtle)]"
                data-testid="tasks-skeleton"
                aria-busy="true"
                aria-label="Đang tải danh sách nhiệm vụ"
              >
                @for (item of skeletonRows; track item) {
                  <div class="px-4 py-3.5 space-y-2 animate-pulse">
                    <div class="h-4 w-3/4 rounded bg-[var(--surface-container-high)]"></div>
                    <div class="h-3 w-1/2 rounded bg-[var(--surface-container-low)]"></div>
                  </div>
                }
              </div>
            } @else if (store.displayedTasks().length === 0) {
              <!-- Tab-specific Empty State -->
              <div class="p-6 sm:p-10 flex items-center justify-center min-h-[380px] lg:min-h-60">
                <ff-empty-state
                  data-testid="tasks-empty-state"
                  icon="check-circle-2"
                  surface="plain"
                  [title]="emptyStateCopy().title"
                  [description]="emptyStateCopy().description"
                  actionLabel="Thêm nhiệm vụ"
                  (actionClick)="openCreateDialog()"
                >
                  @if (emptyStateCopy().showResetFilter) {
                    <button
                      type="button"
                      (click)="onClearFilters()"
                      class="btn-pill-action outline"
                    >
                      Xem tất cả nhiệm vụ
                    </button>
                  }
                  <a routerLink="/roadmaps" class="btn-pill-action outline">
                    Xem lộ trình
                  </a>
                </ff-empty-state>
              </div>
            } @else {
              <div
                class="divide-y divide-[var(--hairline-subtle)]"
                role="list"
                aria-label="Các nhiệm vụ trong hàng đợi"
              >
                @for (task of pageTasks(); track task.id) {
                  <div #taskRow role="listitem">
                    <ff-task-queue-row
                      [task]="task"
                      [selected]="store.selectedTaskId() === task.id"
                      [showPriorityRank]="store.activeTab() === 'backlog'"
                      [submitting]="store.submitting()"
                      [launchingMvs]="store.launchingMvsTaskId() === task.id"
                      (selectTask)="onSelectTask($event, taskRow)"
                      (startMvs)="onStartMvs($event)"
                      (complete)="openCompleteDialog($event)"
                      (reopen)="onReopenTask($event)"
                      (edit)="openEditDialog($event)"
                      (reschedule)="openRescheduleDialog($event)"
                      (cancelTask)="confirmCancelTask($event)"
                    />
                  </div>
                }
              </div>
              @if (pageCount() > 1) {
                <nav aria-label="Phân trang nhiệm vụ" class="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--outline-variant)] px-4 py-3 text-sm">
                  <span aria-live="polite" class="ff-tabular text-[var(--on-surface-variant)]">
                    {{ pageStart() + 1 }}–{{ pageStart() + pageTasks().length }} / {{ store.displayedTasks().length }} nhiệm vụ
                  </span>
                  <div class="flex flex-wrap items-center gap-3">
                    <button type="button" data-testid="tasks-previous-page" [disabled]="pageIndex() === 0"
                      (click)="changePage(pageIndex() - 1)"
                      class="btn-pill-action outline focus-visible:ring-2 focus-visible:ring-[var(--ring)]">
                      Trang trước
                    </button>
                    <span class="ff-tabular">{{ pageIndex() + 1 }} / {{ pageCount() }}</span>
                    <button type="button" data-testid="tasks-next-page" [disabled]="pageIndex() + 1 >= pageCount()"
                      (click)="changePage(pageIndex() + 1)"
                      class="btn-pill-action outline focus-visible:ring-2 focus-visible:ring-[var(--ring)]">
                      Trang sau
                    </button>
                  </div>
                </nav>
              }
            }
          </section>
        </div>
      </div>
    </div>

    <p-dialog
      [visible]="inspectorOpen()"
      (visibleChange)="inspectorOpen.set($event)"
      (onHide)="onInspectorHide()"
      closeAriaLabel="Đóng chi tiết nhiệm vụ"
      [modal]="true"
      [blockScroll]="true"
      [dismissableMask]="true"
      [closeOnEscape]="true"
      [draggable]="false"
      [resizable]="false"
      [style]="{
        width: 'min(94vw, 680px)',
        maxHeight: '86vh',
        background: 'var(--surface-container-lowest)',
        color: 'var(--on-surface)'
      }"
      [contentStyle]="{ overflowY: 'auto' }"
      header="Chi tiết nhiệm vụ"
      data-testid="task-inspector-dialog"
    >
      <ff-task-inspector-panel
        [task]="store.selectedTask()"
        [resolvedPredecessors]="store.resolvedPredecessorsForSelected()"
        [predecessorCandidates]="store.predecessorCandidatesForSelected()"
        [dependencyMutating]="store.dependencyMutating()"
        [dependencyError]="store.dependencyError()"
        [launchingMvs]="store.launchingMvsTaskId() === store.selectedTask()?.id"
        [embedded]="true"
        (editTask)="openEditDialog($event)"
        (rescheduleTask)="openRescheduleDialog($event)"
        (startMvs)="onStartMvs($event)"
        (selectPredecessor)="onJumpToPredecessor($event)"
        (addDependency)="onAddDependency($event)"
        (removeDependency)="onRemoveDependency($event)"
        (dismissDependencyError)="store.clearDependencyError()"
      />
    </p-dialog>

    <!-- Create / Edit Task Dialog -->
    <ff-task-form-dialog
      [visible]="formDialogOpen()"
      [editingTask]="editingTask()"
      [roadmaps]="store.roadmaps()"
      [milestonesByRoadmap]="store.milestonesByRoadmap()"
      [defaultRoadmapId]="store.selectedRoadmapId()"
      [submitting]="store.submitting()"
      [apiError]="dialogError()"
      (visibleChange)="onFormDialogVisibleChange($event)"
      (roadmapChanged)="onFormRoadmapChanged($event)"
      (submitCreate)="onSubmitCreateTask($event)"
      (submitUpdate)="onSubmitUpdateTask($event)"
    />

    <!-- Complete Task Dialog -->
    <ff-task-complete-dialog
      [visible]="completeDialogOpen()"
      [task]="completingTask()"
      [submitting]="store.submitting()"
      [apiError]="dialogError()"
      (visibleChange)="onCompleteDialogVisibleChange($event)"
      (submitComplete)="onSubmitCompleteTask($event)"
    />

    <!-- Reschedule / STALLED Intervention Dialog -->
    <ff-task-reschedule-dialog
      [visible]="rescheduleDialogOpen()"
      [task]="reschedulingTask()"
      [submitting]="store.submitting()"
      [apiError]="dialogError()"
      (visibleChange)="onRescheduleDialogVisibleChange($event)"
      (submitReschedule)="onSubmitRescheduleTask($event)"
      (requestCancelTask)="confirmCancelTask($event)"
    />
  `,
})
export class TasksPageComponent implements OnInit {
  readonly store = inject(TasksStore);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });
  private readonly toast = inject(AppToastService);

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

  readonly rescheduleDialogOpen = signal<boolean>(false);
  readonly reschedulingTask = signal<TaskResponse | null>(null);

  readonly dialogError = signal<TaskApiError | null>(null);

  readonly anyDialogOpen = computed(
    () =>
      this.formDialogOpen() ||
      this.completeDialogOpen() ||
      this.rescheduleDialogOpen() ||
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
          showResetFilter: true,
        };
      case 'stalled':
        return {
          title: 'Không có nhiệm vụ đình trệ',
          description:
            'Không có nhiệm vụ nào bị dời lịch từ 3 lần trở lên cần can thiệp.',
          showResetFilter: true,
        };
      case 'blocked':
        return {
          title: 'Không có nhiệm vụ bị chặn',
          description:
            'Tất cả nhiệm vụ đang sẵn sàng thực hiện hoặc chưa có điều kiện tiên quyết chưa xong.',
          showResetFilter: true,
        };
      case 'backlog':
        return {
          title: 'Hàng chờ ưu tiên đang trống',
          description:
            'Không có nhiệm vụ nào đang chờ xếp lịch trong Hàng chờ.',
          showResetFilter: true,
        };
      case 'scheduled':
        return {
          title: 'Chưa có nhiệm vụ đã lên lịch',
          description:
            'Hãy áp dụng đề xuất lịch học từ Lộ trình hoặc tự chọn ngày học cho nhiệm vụ trong Hàng chờ.',
          showResetFilter: hasCustomFilter,
        };
      case 'completed':
        return {
          title: 'Chưa có nhiệm vụ hoàn thành',
          description:
            'Hoàn thành phiên học kèm ghi chú rút ra để tích lũy tiến độ và cập nhật hồ sơ năng lực.',
          showResetFilter: hasCustomFilter,
        };
      case 'all':
      default:
        return {
          title: hasCustomFilter
            ? 'Không tìm thấy nhiệm vụ phù hợp'
            : 'Hàng đợi nhiệm vụ đang trống',
          description: hasCustomFilter
            ? 'Thử thay đổi từ khóa tìm kiếm hoặc đặt lại bộ lọc lộ trình / cột mốc.'
            : 'Nhiệm vụ sẽ tự động xuất hiện khi bạn kích hoạt lộ trình, hoặc bấm "Thêm nhiệm vụ".',
          showResetFilter: hasCustomFilter,
        };
    }
  });

  ngOnInit(): void {
    this.searchInput$
      .pipe(
        debounceTime(250),
        distinctUntilChanged(),
        switchMap((query) => this.store.setSearchQuery(query)),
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
    if (query === '') {
      this.store
        .setSearchQuery('')
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe();
      return;
    }
    this.searchInput$.next(query);
  }

  onClearFilters(): void {
    this.pageIndex.set(0);
    this.searchInputValue.set('');
    this.store
      .clearFilters()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe();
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

  onReopenTask(task: TaskResponse): void {
    this.store
      .reopenTask(task.id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (reopened) => {
          this.toast.info(
            'Đã mở lại nhiệm vụ',
            `"${reopened.title}" đã quay lại trạng thái cần học.`
          );
        },
        error: (err: unknown) => {
          const parsed = parseTaskApiError(err, 'Không thể mở lại nhiệm vụ.');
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

  // Overdue AI Recovery (UC-23 — creates DRAFT proposal, navigates to Roadmap Diff/Apply, NEVER auto-applies)
  onTriggerOverdueRecovery(roadmapId: string): void {
    this.store
      .triggerOverdueRecovery(roadmapId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (ticket) => {
          this.toast.info(
            'Đã tạo bản nháp dời lịch AI',
            'Đang chuyển sang màn so sánh thay đổi để bạn kiểm tra và bấm Áp dụng.'
          );
          void this.router.navigate(['/roadmaps', roadmapId], {
            queryParams: { recoveryJobId: ticket.job_id },
          });
        },
        error: (err: unknown) => {
          const parsed = parseTaskApiError(err, 'Không thể khởi tạo bản nháp dời lịch AI.');
          this.toast.error('Không thể tạo bản nháp AI', parsed.message, {
            correlationId: parsed.correlationId,
            retryAfterSeconds: parsed.retryAfterSeconds,
          });
        },
      });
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

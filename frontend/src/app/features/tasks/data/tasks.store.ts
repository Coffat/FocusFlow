import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, catchError, finalize, forkJoin, map, of, switchMap, tap, throwError } from 'rxjs';
import {
  AddTaskDependencyRequest,
  CompleteTaskRequest,
  CreateTaskRequest,
  MilestoneResponse,
  OverdueRoadmapAttention,
  ResolvedPredecessorTask,
  RescheduleTaskRequest,
  SseJobTicketResponse,
  StudySessionResponse,
  TaskApiError,
  TaskAttentionSummary,
  TaskDependencyResponse,
  TaskFilterTab,
  TaskListQuery,
  TaskResponse,
  TaskTabCounts,
  UpdateTaskRequest,
  isTaskStalled,
} from '../models/task.model';
import { TaskService, parseTaskApiError } from '../services/task.service';

@Injectable({
  providedIn: 'root',
})
export class TasksStore {
  private readonly taskService = inject(TaskService);

  private tabRequestSeq = 0;

  // Filter & selection state
  private readonly _activeTab = signal<TaskFilterTab>('all');
  readonly activeTab = this._activeTab.asReadonly();

  private readonly _selectedRoadmapId = signal<string>('');
  readonly selectedRoadmapId = this._selectedRoadmapId.asReadonly();

  private readonly _selectedMilestoneId = signal<string>('');
  readonly selectedMilestoneId = this._selectedMilestoneId.asReadonly();

  private readonly _searchQuery = signal<string>('');
  readonly searchQuery = this._searchQuery.asReadonly();

  private readonly _selectedTaskId = signal<string | null>(null);
  readonly selectedTaskId = this._selectedTaskId.asReadonly();

  // Server-filtered subset for specialized tabs (overdue, stalled, blocked, completed)
  private readonly _tabServerTasks = signal<TaskResponse[] | null>(null);
  private readonly _tabServerTotal = signal<number | null>(null);

  // Action-specific busy/error states
  private readonly _recoveringRoadmapId = signal<string | null>(null);
  readonly recoveringRoadmapId = this._recoveringRoadmapId.asReadonly();

  private readonly _launchingMvsTaskId = signal<string | null>(null);
  readonly launchingMvsTaskId = this._launchingMvsTaskId.asReadonly();

  private readonly _dependencyMutating = signal<boolean>(false);
  readonly dependencyMutating = this._dependencyMutating.asReadonly();

  private readonly _dependencyError = signal<TaskApiError | null>(null);
  readonly dependencyError = this._dependencyError.asReadonly();

  // Delegated server state from TaskService
  readonly tasks = this.taskService.tasks.asReadonly();
  readonly backlogTasks = this.taskService.backlogTasks.asReadonly();
  readonly roadmaps = this.taskService.roadmaps;
  readonly milestonesByRoadmap = this.taskService.milestonesByRoadmap.asReadonly();
  readonly loading = this.taskService.isLoading.asReadonly();
  readonly submitting = this.taskService.isSubmitting.asReadonly();
  readonly error = this.taskService.errorState.asReadonly();

  readonly totalCount = computed(() => {
    const tab = this._activeTab();
    if (tab === 'backlog') {
      return this.filteredBacklogTasks().length;
    }
    const serverTotal = this._tabServerTotal();
    if (serverTotal !== null) {
      return serverTotal;
    }
    return this.taskService.totalCount();
  });

  readonly availableMilestones = computed<MilestoneResponse[]>(() => {
    const roadmapId = this._selectedRoadmapId();
    if (!roadmapId) {
      return [];
    }
    return this.milestonesByRoadmap()[roadmapId] ?? [];
  });

  readonly taskByIdMap = computed<Map<string, TaskResponse>>(() => {
    const mapById = new Map<string, TaskResponse>();
    for (const task of this.backlogTasks()) {
      mapById.set(task.id, task);
    }
    for (const task of this.tasks()) {
      mapById.set(task.id, task);
    }
    const tabItems = this._tabServerTasks();
    if (tabItems) {
      for (const task of tabItems) {
        mapById.set(task.id, task);
      }
    }
    return mapById;
  });

  readonly filteredBacklogTasks = computed<TaskResponse[]>(() => {
    const milestoneId = this._selectedMilestoneId();
    const search = this._searchQuery().trim().toLowerCase();
    return this.backlogTasks().filter((task) => {
      if (task.status === 'CANCELLED' || task.status === 'COMPLETED') {
        return false;
      }
      if (milestoneId && task.milestone_id !== milestoneId) {
        return false;
      }
      if (search) {
        const hay = `${task.title} ${task.description ?? ''} ${task.roadmap_title ?? ''} ${task.milestone_title ?? ''}`.toLowerCase();
        if (!hay.includes(search)) {
          return false;
        }
      }
      return true;
    });
  });

  readonly tabCounts = computed<TaskTabCounts>(() => {
    const allNonCancelled = this.tasks().filter((t) => t.status !== 'CANCELLED');
    const activeIncomplete = allNonCancelled.filter((t) => t.status !== 'COMPLETED');

    return {
      all: allNonCancelled.length,
      overdue: activeIncomplete.filter((t) => t.is_overdue).length,
      stalled: activeIncomplete.filter((t) => isTaskStalled(t)).length,
      blocked: activeIncomplete.filter((t) => t.is_blocked).length,
      backlog: this.filteredBacklogTasks().length,
      scheduled: activeIncomplete.filter((t) => Boolean(t.scheduled_date)).length,
      completed: allNonCancelled.filter((t) => t.status === 'COMPLETED').length,
    };
  });

  readonly displayedTasks = computed<TaskResponse[]>(() => {
    const tab = this._activeTab();

    if (tab === 'backlog') {
      return this.filteredBacklogTasks();
    }

    const serverOverride = this._tabServerTasks();
    if (serverOverride !== null && (tab === 'overdue' || tab === 'stalled' || tab === 'blocked' || tab === 'completed')) {
      return serverOverride.filter((t) => t.status !== 'CANCELLED');
    }

    const activeList = this.tasks().filter((t) => t.status !== 'CANCELLED');
    switch (tab) {
      case 'overdue':
        return activeList.filter((t) => t.status !== 'COMPLETED' && t.is_overdue);
      case 'stalled':
        return activeList.filter((t) => t.status !== 'COMPLETED' && isTaskStalled(t));
      case 'blocked':
        return activeList.filter((t) => t.status !== 'COMPLETED' && t.is_blocked);
      case 'scheduled':
        return activeList.filter((t) => t.status !== 'COMPLETED' && Boolean(t.scheduled_date));
      case 'completed':
        return activeList.filter((t) => t.status === 'COMPLETED');
      case 'all':
      default:
        return activeList;
    }
  });

  readonly selectedTask = computed<TaskResponse | null>(() => {
    const id = this._selectedTaskId();
    if (!id) {
      return null;
    }
    return this.taskByIdMap().get(id) ?? null;
  });

  readonly resolvedPredecessorsForSelected = computed<ResolvedPredecessorTask[]>(() => {
    const selected = this.selectedTask();
    if (!selected) {
      return [];
    }
    const lookup = this.taskByIdMap();
    return (selected.predecessor_ids ?? []).map((predId) => {
      const predTask = lookup.get(predId) ?? null;
      return {
        id: predId,
        title: predTask?.title ?? `Nhiệm vụ #${predId.slice(0, 8)}`,
        status: predTask?.status ?? 'UNKNOWN',
        isCompleted: predTask?.status === 'COMPLETED',
        isKnown: Boolean(predTask),
        task: predTask,
      };
    });
  });

  readonly predecessorCandidatesForSelected = computed<TaskResponse[]>(() => {
    const selected = this.selectedTask();
    if (!selected) {
      return [];
    }
    const existingSet = new Set(selected.predecessor_ids ?? []);
    existingSet.add(selected.id);

    return Array.from(this.taskByIdMap().values())
      .filter(
        (candidate) =>
          candidate.roadmap_id === selected.roadmap_id &&
          candidate.status !== 'CANCELLED' &&
          !existingSet.has(candidate.id)
      )
      .sort((a, b) => a.title.localeCompare(b.title, 'vi'));
  });

  readonly attentionSummary = computed<TaskAttentionSummary>(() => {
    const allIncomplete = this.tasks().filter(
      (t) => t.status !== 'CANCELLED' && t.status !== 'COMPLETED'
    );
    const overdueByRoadmap = new Map<string, number>();
    const stalledByRoadmap = new Map<string, number>();

    let overdueCount = 0;
    let stalledCount = 0;
    let blockedCount = 0;

    for (const task of allIncomplete) {
      if (task.is_overdue) {
        overdueCount += 1;
        overdueByRoadmap.set(task.roadmap_id, (overdueByRoadmap.get(task.roadmap_id) ?? 0) + 1);
      }
      if (isTaskStalled(task)) {
        stalledCount += 1;
        stalledByRoadmap.set(task.roadmap_id, (stalledByRoadmap.get(task.roadmap_id) ?? 0) + 1);
      }
      if (task.is_blocked) {
        blockedCount += 1;
      }
    }

    const activeBudgetRoadmaps: OverdueRoadmapAttention[] = this.roadmaps()
      .filter((rm) => rm.status === 'ACTIVE')
      .map((rm) => {
        const weeklyBudget = Math.max(0, rm.weekly_reschedule_budget);
        const weeklyUsed = Math.max(0, rm.weekly_reschedule_used);
        const weeklyRemaining = Math.max(0, rm.weekly_reschedule_remaining);
        const budgetPct =
          weeklyBudget > 0 ? Math.min(100, Math.round((weeklyUsed / weeklyBudget) * 100)) : 0;

        return {
          roadmapId: rm.id,
          roadmapTitle: rm.title,
          status: rm.status,
          overdueCount: overdueByRoadmap.get(rm.id) ?? 0,
          stalledCount: stalledByRoadmap.get(rm.id) ?? 0,
          weeklyBudget,
          weeklyUsed,
          weeklyRemaining,
          budgetPct,
        };
      });

    // Keep overdue task groups visible when roadmap metadata has not loaded.
    const knownIds = new Set(activeBudgetRoadmaps.map((r) => r.roadmapId));
    const roadmapsWithOverdue: OverdueRoadmapAttention[] = activeBudgetRoadmaps.filter(
      (r) => r.overdueCount > 0
    );

    for (const [roadmapId, count] of overdueByRoadmap.entries()) {
      if (!knownIds.has(roadmapId) && count > 0) {
        const roadmapTitle =
          this.roadmaps().find((r) => r.id === roadmapId)?.title ??
          allIncomplete.find((t) => t.roadmap_id === roadmapId)?.roadmap_title ??
          'Lộ trình chưa tải thông tin';
        roadmapsWithOverdue.push({
          roadmapId,
          roadmapTitle,
          status: 'UNKNOWN',
          overdueCount: count,
          stalledCount: stalledByRoadmap.get(roadmapId) ?? 0,
          weeklyBudget: null,
          weeklyUsed: null,
          weeklyRemaining: null,
          budgetPct: null,
        });
      }
    }

    return {
      overdueCount,
      stalledCount,
      blockedCount,
      roadmapsWithOverdue,
      activeBudgetRoadmaps,
    };
  });

  initialize(): Observable<void> {
    return this.refreshAll(false);
  }

  refreshAll(forceRoadmaps = true): Observable<void> {
    this._tabServerTasks.set(null);
    this._tabServerTotal.set(null);

    const roadmapId = this._selectedRoadmapId() || null;
    const baseQuery = this.buildScopeQuery();

    const requests: Observable<unknown>[] = [
      this.taskService.loadTasks(baseQuery),
      this.taskService.loadBacklogTasks(roadmapId),
      this.taskService.loadRoadmaps(forceRoadmaps),
    ];

    if (roadmapId) {
      requests.push(this.taskService.loadRoadmapMilestones(roadmapId));
    }

    return forkJoin(requests).pipe(
      switchMap(() => {
        const tab = this._activeTab();
        if (tab === 'overdue' || tab === 'stalled' || tab === 'blocked' || tab === 'completed') {
          return this.fetchSpecializedTab(tab);
        }
        return of(undefined);
      }),
      tap(() => {
        this.ensureSelectedTaskValid();
      }),
      map(() => undefined)
    );
  }

  setActiveTab(tab: TaskFilterTab): Observable<void> {
    this._activeTab.set(tab);
    this._dependencyError.set(null);

    if (tab === 'backlog') {
      this._tabServerTasks.set(null);
      this._tabServerTotal.set(null);
      return this.taskService
        .loadBacklogTasks(this._selectedRoadmapId() || null)
        .pipe(map(() => undefined));
    }

    if (tab === 'overdue' || tab === 'stalled' || tab === 'blocked' || tab === 'completed') {
      return this.fetchSpecializedTab(tab);
    }

    this._tabServerTasks.set(null);
    this._tabServerTotal.set(null);
    return of(undefined);
  }

  setRoadmapFilter(roadmapId: string): Observable<void> {
    this._selectedRoadmapId.set(roadmapId);
    this._selectedMilestoneId.set('');
    this._tabServerTasks.set(null);
    this._tabServerTotal.set(null);

    const reqs: Observable<unknown>[] = [
      this.taskService.loadTasks(this.buildScopeQuery()),
      this.taskService.loadBacklogTasks(roadmapId || null),
    ];
    if (roadmapId) {
      reqs.push(this.taskService.loadRoadmapMilestones(roadmapId));
    }

    return forkJoin(reqs).pipe(
      switchMap(() => {
        const tab = this._activeTab();
        if (tab === 'overdue' || tab === 'stalled' || tab === 'blocked' || tab === 'completed') {
          return this.fetchSpecializedTab(tab);
        }
        return of(undefined);
      }),
      tap(() => this.ensureSelectedTaskValid()),
      map(() => undefined)
    );
  }

  setMilestoneFilter(milestoneId: string): Observable<void> {
    this._selectedMilestoneId.set(milestoneId);
    this._tabServerTasks.set(null);
    this._tabServerTotal.set(null);

    return this.taskService.loadTasks(this.buildScopeQuery()).pipe(
      switchMap(() => {
        const tab = this._activeTab();
        if (tab === 'overdue' || tab === 'stalled' || tab === 'blocked' || tab === 'completed') {
          return this.fetchSpecializedTab(tab);
        }
        return of(undefined);
      }),
      tap(() => this.ensureSelectedTaskValid()),
      map(() => undefined)
    );
  }

  setSearchQuery(query: string): Observable<void> {
    this._searchQuery.set(query);
    this._tabServerTasks.set(null);
    this._tabServerTotal.set(null);

    return this.taskService.loadTasks(this.buildScopeQuery()).pipe(
      switchMap(() => {
        const tab = this._activeTab();
        if (tab === 'overdue' || tab === 'stalled' || tab === 'blocked' || tab === 'completed') {
          return this.fetchSpecializedTab(tab);
        }
        return of(undefined);
      }),
      map(() => undefined)
    );
  }

  clearFilters(): Observable<void> {
    this._activeTab.set('all');
    this._selectedRoadmapId.set('');
    this._selectedMilestoneId.set('');
    this._searchQuery.set('');
    this._tabServerTasks.set(null);
    this._tabServerTotal.set(null);

    return forkJoin([
      this.taskService.loadTasks(this.buildScopeQuery()),
      this.taskService.loadBacklogTasks(null),
    ]).pipe(map(() => undefined));
  }

  selectTask(taskId: string | null): void {
    this._selectedTaskId.set(taskId);
    this._dependencyError.set(null);
  }

  clearError(): void {
    this.taskService.clearError();
  }

  clearDependencyError(): void {
    this._dependencyError.set(null);
  }

  loadMilestonesForRoadmap(roadmapId: string): Observable<MilestoneResponse[]> {
    return this.taskService.loadRoadmapMilestones(roadmapId);
  }

  createTask(payload: CreateTaskRequest): Observable<TaskResponse> {
    return this.taskService.createTask(payload).pipe(
      tap((created) => {
        this._selectedTaskId.set(created.id);
        this.syncTabServerTasksAfterMutation(created);
      })
    );
  }

  updateTask(taskId: string, payload: UpdateTaskRequest): Observable<TaskResponse> {
    return this.taskService.updateTask(taskId, payload).pipe(
      tap((updated) => {
        this.syncTabServerTasksAfterMutation(updated);
      })
    );
  }

  completeTask(taskId: string, payload?: CompleteTaskRequest | null): Observable<TaskResponse> {
    return this.taskService.completeTask(taskId, payload).pipe(
      tap((updated) => {
        this.syncTabServerTasksAfterMutation(updated);
      })
    );
  }

  reopenTask(taskId: string): Observable<TaskResponse> {
    return this.taskService.reopenTask(taskId).pipe(
      tap((updated) => {
        this.syncTabServerTasksAfterMutation(updated);
      })
    );
  }

  rescheduleTask(taskId: string, payload: RescheduleTaskRequest): Observable<TaskResponse> {
    return this.taskService.rescheduleTask(taskId, payload).pipe(
      tap((updated) => {
        this.syncTabServerTasksAfterMutation(updated);
      }),
      switchMap((updated) =>
        this.taskService.loadRoadmaps(true).pipe(
          catchError(() => of([])),
          map(() => updated)
        )
      )
    );
  }

  deleteTask(taskId: string): Observable<TaskResponse> {
    return this.taskService.deleteTask(taskId).pipe(
      tap((cancelled) => {
        this.syncTabServerTasksAfterMutation(cancelled);
        if (this._selectedTaskId() === taskId) {
          this._selectedTaskId.set(null);
        }
      })
    );
  }

  addDependency(
    taskId: string,
    payload: AddTaskDependencyRequest
  ): Observable<TaskDependencyResponse> {
    this._dependencyMutating.set(true);
    this._dependencyError.set(null);

    return this.taskService.addDependency(taskId, payload).pipe(
      switchMap((dep) =>
        this.reloadListsAfterDependencyChange().pipe(map(() => dep))
      ),
      catchError((err: unknown) => {
        this._dependencyError.set(
          parseTaskApiError(err, 'Không thể thêm nhiệm vụ tiền đề.')
        );
        return throwError(() => err);
      }),
      finalize(() => {
        this._dependencyMutating.set(false);
      })
    );
  }

  removeDependency(taskId: string, predecessorId: string): Observable<void> {
    this._dependencyMutating.set(true);
    this._dependencyError.set(null);

    return this.taskService.removeDependency(taskId, predecessorId).pipe(
      switchMap(() => this.reloadListsAfterDependencyChange()),
      catchError((err: unknown) => {
        this._dependencyError.set(
          parseTaskApiError(err, 'Không thể gỡ bỏ nhiệm vụ tiền đề.')
        );
        return throwError(() => err);
      }),
      finalize(() => {
        this._dependencyMutating.set(false);
      })
    );
  }

  triggerOverdueRecovery(roadmapId: string): Observable<SseJobTicketResponse> {
    this._recoveringRoadmapId.set(roadmapId);
    return this.taskService.triggerOverdueRecovery(roadmapId).pipe(
      finalize(() => {
        if (this._recoveringRoadmapId() === roadmapId) {
          this._recoveringRoadmapId.set(null);
        }
      })
    );
  }

  launchMvsSession(taskId: string, plannedMinutes = 15): Observable<StudySessionResponse> {
    this._launchingMvsTaskId.set(taskId);
    return this.taskService.startMvsSession(taskId, plannedMinutes).pipe(
      finalize(() => {
        if (this._launchingMvsTaskId() === taskId) {
          this._launchingMvsTaskId.set(null);
        }
      })
    );
  }

  private buildScopeQuery(): TaskListQuery {
    return {
      roadmap_id: this._selectedRoadmapId() || null,
      milestone_id: this._selectedMilestoneId() || null,
      search: this._searchQuery().trim() || null,
    };
  }

  private fetchSpecializedTab(
    tab: 'overdue' | 'stalled' | 'blocked' | 'completed'
  ): Observable<void> {
    const seq = ++this.tabRequestSeq;
    const query: TaskListQuery = {
      ...this.buildScopeQuery(),
      overdue_only: tab === 'overdue' ? true : undefined,
      stalled_only: tab === 'stalled' ? true : undefined,
      blocked_only: tab === 'blocked' ? true : undefined,
      status: tab === 'completed' ? 'COMPLETED' : undefined,
    };

    return this.taskService.listTasks(query).pipe(
      tap(({ items, totalCount }) => {
        if (seq !== this.tabRequestSeq || this._activeTab() !== tab) {
          return;
        }
        this._tabServerTasks.set(items);
        this._tabServerTotal.set(totalCount);
      }),
      catchError(() => of(undefined)),
      map(() => undefined)
    );
  }

  private reloadListsAfterDependencyChange(): Observable<void> {
    const roadmapId = this._selectedRoadmapId() || null;
    return forkJoin([
      this.taskService.loadTasks(this.buildScopeQuery()),
      this.taskService.loadBacklogTasks(roadmapId),
    ]).pipe(
      switchMap(() => {
        const tab = this._activeTab();
        if (tab === 'overdue' || tab === 'stalled' || tab === 'blocked' || tab === 'completed') {
          return this.fetchSpecializedTab(tab);
        }
        return of(undefined);
      }),
      map(() => undefined)
    );
  }

  private syncTabServerTasksAfterMutation(updated: TaskResponse): void {
    const current = this._tabServerTasks();
    if (!current) {
      return;
    }
    const tab = this._activeTab();
    const matchesTab =
      updated.status !== 'CANCELLED' &&
      ((tab === 'overdue' && updated.status !== 'COMPLETED' && updated.is_overdue) ||
        (tab === 'stalled' && updated.status !== 'COMPLETED' && isTaskStalled(updated)) ||
        (tab === 'blocked' && updated.status !== 'COMPLETED' && updated.is_blocked) ||
        (tab === 'completed' && updated.status === 'COMPLETED'));

    const nextList = matchesTab
      ? current.some((t) => t.id === updated.id)
        ? current.map((t) => (t.id === updated.id ? updated : t))
        : [updated, ...current]
      : current.filter((t) => t.id !== updated.id);

    this._tabServerTasks.set(nextList);
    this._tabServerTotal.set(nextList.length);
  }

  private ensureSelectedTaskValid(): void {
    const selectedId = this._selectedTaskId();
    if (selectedId && !this.taskByIdMap().has(selectedId)) {
      this._selectedTaskId.set(null);
    }
  }
}

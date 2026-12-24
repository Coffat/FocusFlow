import { Injectable, effect, inject, signal, untracked } from '@angular/core';
import { HttpClient, HttpContext, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Observable, catchError, finalize, map, of, tap, throwError } from 'rxjs';
import { API_ENDPOINTS } from '@core/constants/api-endpoints';
import { normalizeApiError } from '@core/api/error-messages';
import { SKIP_GLOBAL_ERROR_TOAST } from '@core/interceptors/error.interceptor';
import { EntityInvalidationService } from '@core/services/entity-invalidation.service';
import { RoadmapStore } from '@core/stores/roadmap.store';
import {
  AddTaskDependencyRequest,
  CompleteTaskRequest,
  ReopenTaskRequest,
  CreateTaskRequest,
  MicroStep,
  MicroStepSuggestion,
  MilestoneResponse,
  RescheduleTaskRequest,
  RoadmapDetailResponse,
  RoadmapResponse,
  SplitTaskResponse,
  StartSessionRequest,
  StudySessionResponse,
  TaskApiError,
  TaskDependencyResponse,
  TaskListQuery,
  TaskListResult,
  TaskResponse,
  UpdateTaskRequest,
} from '../models/task.model';

export type { TaskApiError };

const KNOWN_ERROR_MESSAGES: Record<string, string> = {
  DEPENDENCY_CYCLE_DETECTED:
    'Không thể thêm điều kiện tiên quyết vì sẽ tạo vòng lặp thứ tự học trước–sau.',
  SOFT_OVERFLOW_CONFIRMATION_REQUIRED:
    'Khung giờ đã chọn vượt nhẹ quỹ giờ rảnh trong ngày (nới thêm tối đa 30 phút). Hãy đánh dấu xác nhận để tiếp tục.',
  STALLED_TASK_REQUIRES_INTERVENTION:
    'Nhiệm vụ đã dời lịch từ 3 lần trở lên. Hãy xác nhận cam kết học lại, đưa vào Hàng chờ hoặc hủy nhiệm vụ.',
  TASK_BLOCKED_BY_PREDECESSOR:
    'Cần hoàn thành toàn bộ nhiệm vụ tiền đề trước khi đánh dấu hoàn thành nhiệm vụ này.',
  TASK_WEEKLY_RESCHEDULE_BUDGET_EXCEEDED:
    'Bạn đã sử dụng hết giới hạn dời lịch trong tuần của lộ trình này. Hãy cân nhắc đưa vào Hàng chờ hoặc dùng AI sắp xếp lại lịch.',
};

export function parseTaskApiError(
  err: unknown,
  fallback = 'Không thể thực hiện thao tác trên nhiệm vụ.'
): TaskApiError {
  const normalized = normalizeApiError(err, fallback);
  const details =
    normalized.details && typeof normalized.details === 'object' && !Array.isArray(normalized.details)
      ? (normalized.details as Record<string, unknown>)
      : null;

  let hasExplicitBodyMessage = false;
  if (err instanceof HttpErrorResponse && err.error && typeof err.error === 'object' && !Array.isArray(err.error)) {
    const body = err.error as Record<string, unknown>;
    const rawDetail = body['detail'];
    const nestedDetail =
      rawDetail && typeof rawDetail === 'object' && !Array.isArray(rawDetail)
        ? (rawDetail as Record<string, unknown>)
        : null;
    hasExplicitBodyMessage = Boolean(
      (typeof rawDetail === 'string' && rawDetail.trim().length > 0) ||
        (Array.isArray(rawDetail) && rawDetail.length > 0) ||
        (typeof body['message'] === 'string' && body['message'].trim().length > 0) ||
        (typeof nestedDetail?.['message'] === 'string' && nestedDetail['message'].trim().length > 0) ||
        (typeof nestedDetail?.['detail'] === 'string' && nestedDetail['detail'].trim().length > 0)
    );
  }

  const knownMessage = normalized.code ? KNOWN_ERROR_MESSAGES[normalized.code] : undefined;
  const message = !hasExplicitBodyMessage && knownMessage ? knownMessage : normalized.message;

  return {
    code: normalized.code,
    status: normalized.status,
    message,
    details,
    correlationId: normalized.correlationId,
    retryAfterSeconds: normalized.retryAfterSeconds,
    isOffline: normalized.isOffline,
    isTimeout: normalized.isTimeout,
  };
}

function buildTaskListParams(query?: TaskListQuery | null): HttpParams {
  let params = new HttpParams();
  if (!query) {
    return params;
  }
  if (query.roadmap_id) {
    params = params.set('roadmap_id', query.roadmap_id);
  }
  if (query.milestone_id) {
    params = params.set('milestone_id', query.milestone_id);
  }
  if (query.status) {
    params = params.set('status', query.status);
  }
  if (query.overdue_only) {
    params = params.set('overdue_only', 'true');
  }
  if (query.stalled_only) {
    params = params.set('stalled_only', 'true');
  }
  if (query.blocked_only) {
    params = params.set('blocked_only', 'true');
  }
  const trimmedSearch = query.search?.trim();
  if (trimmedSearch) {
    params = params.set('search', trimmedSearch);
  }
  if (query.limit !== null && query.limit !== undefined) {
    params = params.set('limit', String(query.limit));
  }
  if (query.offset !== null && query.offset !== undefined && query.offset > 0) {
    params = params.set('offset', String(query.offset));
  }
  return params;
}

@Injectable({
  providedIn: 'root',
})
export class TaskService {
  private readonly http = inject(HttpClient);
  private readonly roadmapStore = inject(RoadmapStore);
  private readonly entityInvalidation = inject(EntityInvalidationService);

  private tasksRequestSeq = 0;
  private backlogRequestSeq = 0;

  readonly tasks = signal<TaskResponse[]>([]);
  readonly totalCount = signal<number>(0);
  readonly backlogTasks = signal<TaskResponse[]>([]);
  readonly roadmaps = this.roadmapStore.roadmaps;
  readonly milestonesByRoadmap = signal<Record<string, MilestoneResponse[]>>({});

  readonly isLoading = signal<boolean>(false);
  readonly isSubmitting = signal<boolean>(false);
  readonly errorState = signal<TaskApiError | null>(null);

  constructor() {
    effect(() => {
      const mutated = this.entityInvalidation.lastTaskMutation();
      if (!mutated) {
        return;
      }
      untracked(() => {
        this.applyExternalTaskMutation(mutated);
      });
    });
  }

  clearError(): void {
    this.errorState.set(null);
  }

  listTasks(query?: TaskListQuery | null): Observable<TaskListResult> {
    const params = buildTaskListParams(query);
    return this.http
      .get<TaskResponse[]>(API_ENDPOINTS.TASKS.LIST, {
        params,
        observe: 'response',
        withCredentials: true,
      })
      .pipe(
        map((response) => {
          const items = response.body ?? [];
          const headerTotal = response.headers.get('X-Total-Count');
          const parsedTotal = headerTotal !== null ? Number.parseInt(headerTotal, 10) : Number.NaN;
          const totalCount = Number.isFinite(parsedTotal) ? parsedTotal : items.length;
          return { items, totalCount };
        })
      );
  }

  loadTasks(
    roadmapIdOrQuery?: string | TaskListQuery | null,
    status?: string | null
  ): Observable<TaskResponse[]> {
    const seq = ++this.tasksRequestSeq;
    this.isLoading.set(true);
    this.errorState.set(null);

    const query: TaskListQuery =
      typeof roadmapIdOrQuery === 'object' && roadmapIdOrQuery !== null
        ? roadmapIdOrQuery
        : {
            roadmap_id: roadmapIdOrQuery ?? null,
            status: status ?? null,
          };

    return this.listTasks(query).pipe(
      tap(({ items, totalCount }) => {
        if (seq !== this.tasksRequestSeq) {
          return;
        }
        this.tasks.set(items);
        this.totalCount.set(totalCount);
      }),
      map(({ items }) => items),
      catchError((err: unknown) => {
        if (seq === this.tasksRequestSeq) {
          this.errorState.set(parseTaskApiError(err, 'Không thể tải danh sách nhiệm vụ.'));
        }
        return of([]);
      }),
      finalize(() => {
        if (seq === this.tasksRequestSeq) {
          this.isLoading.set(false);
        }
      })
    );
  }

  loadBacklogTasks(roadmapId?: string | null): Observable<TaskResponse[]> {
    const seq = ++this.backlogRequestSeq;
    let params = new HttpParams();
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }

    return this.http
      .get<TaskResponse[]>(API_ENDPOINTS.TASKS.BACKLOG, {
        params,
        withCredentials: true,
      })
      .pipe(
        tap((list) => {
          if (seq !== this.backlogRequestSeq) {
            return;
          }
          this.backlogTasks.set(list);
        }),
        catchError((err: unknown) => {
          if (seq === this.backlogRequestSeq) {
            this.errorState.set(
              parseTaskApiError(err, 'Không thể tải danh sách Hàng chờ.')
            );
          }
          return of([]);
        })
      );
  }

  loadRoadmaps(force = false): Observable<RoadmapResponse[]> {
    return this.roadmapStore.loadRoadmaps({ force });
  }

  loadRoadmapMilestones(roadmapId: string): Observable<MilestoneResponse[]> {
    const cached = this.milestonesByRoadmap()[roadmapId];
    if (cached && cached.length > 0) {
      return of(cached);
    }

    return this.http
      .get<RoadmapDetailResponse>(API_ENDPOINTS.ROADMAPS.DETAIL(roadmapId), {
        withCredentials: true,
      })
      .pipe(
        map((detail) => detail.milestones ?? []),
        tap((milestones) => {
          this.milestonesByRoadmap.update((current) => ({
            ...current,
            [roadmapId]: milestones,
          }));
        }),
        catchError(() => of([]))
      );
  }

  createTask(payload: CreateTaskRequest): Observable<TaskResponse> {
    this.isSubmitting.set(true);
    this.errorState.set(null);

    return this.http
      .post<TaskResponse>(API_ENDPOINTS.TASKS.CREATE, payload, { withCredentials: true })
      .pipe(
        tap((created) => {
          this.tasks.update((list) => [created, ...list]);
          this.totalCount.update((n) => n + 1);
          if (!created.scheduled_date) {
            this.backlogTasks.update((list) => [created, ...list]);
          }
          this.entityInvalidation.notifyTaskMutated(created);
          this.entityInvalidation.invalidate('schedule', 'dashboard', 'workspace', 'analytics');
        }),
        catchError((err: unknown) => {
          this.errorState.set(parseTaskApiError(err, 'Không thể tạo nhiệm vụ mới.'));
          return throwError(() => err);
        }),
        finalize(() => {
          this.isSubmitting.set(false);
        })
      );
  }

  updateTask(taskId: string, payload: UpdateTaskRequest): Observable<TaskResponse> {
    this.isSubmitting.set(true);
    this.errorState.set(null);

    return this.http
      .patch<TaskResponse>(API_ENDPOINTS.TASKS.UPDATE(taskId), payload, {
        withCredentials: true,
      })
      .pipe(
        tap((updated) => {
          this.replaceTaskInSignals(updated);
          this.backlogTasks.update((list) =>
            list.map((t) => (t.id === updated.id ? { ...t, ...updated } : t))
          );
          this.entityInvalidation.notifyTaskMutated(updated);
          this.entityInvalidation.invalidate('schedule', 'dashboard', 'workspace', 'analytics');
        }),
        catchError((err: unknown) => {
          this.errorState.set(parseTaskApiError(err, 'Không thể cập nhật nhiệm vụ.'));
          return throwError(() => err);
        }),
        finalize(() => {
          this.isSubmitting.set(false);
        })
      );
  }

  completeTask(taskId: string, payload?: CompleteTaskRequest | null): Observable<TaskResponse> {
    this.isSubmitting.set(true);
    this.errorState.set(null);

    return this.http
      .post<TaskResponse>(API_ENDPOINTS.TASKS.COMPLETE(taskId), payload ?? null, {
        withCredentials: true,
      })
      .pipe(
        tap((updated) => {
          this.replaceTaskInSignals(updated);
          this.backlogTasks.update((list) => list.filter((t) => t.id !== updated.id));
          this.entityInvalidation.notifyTaskMutated(updated);
          this.entityInvalidation.invalidate('schedule', 'dashboard', 'workspace', 'analytics');
        }),
        catchError((err: unknown) => {
          this.errorState.set(parseTaskApiError(err, 'Không thể hoàn thành nhiệm vụ.'));
          return throwError(() => err);
        }),
        finalize(() => {
          this.isSubmitting.set(false);
        })
      );
  }

  reopenTask(taskId: string, payload: ReopenTaskRequest = { confirm_soft_overflow: false }): Observable<TaskResponse> {
    this.isSubmitting.set(true);
    this.errorState.set(null);

    return this.http
      .post<TaskResponse>(API_ENDPOINTS.TASKS.REOPEN(taskId), payload, { withCredentials: true })
      .pipe(
        tap((updated) => {
          this.replaceTaskInSignals(updated);
          if (!updated.scheduled_date) {
            this.backlogTasks.update((list) => [
              updated,
              ...list.filter((t) => t.id !== updated.id),
            ]);
          }
          this.entityInvalidation.notifyTaskMutated(updated);
          this.entityInvalidation.invalidate('schedule', 'dashboard', 'workspace', 'analytics');
        }),
        catchError((err: unknown) => {
          this.errorState.set(parseTaskApiError(err, 'Không thể mở lại nhiệm vụ.'));
          return throwError(() => err);
        }),
        finalize(() => {
          this.isSubmitting.set(false);
        })
      );
  }

  suggestMicroSteps(taskId: string): Observable<MicroStepSuggestion> {
    return this.http.post<MicroStepSuggestion>(
      API_ENDPOINTS.TASKS.MICRO_STEP_SUGGESTIONS(taskId),
      null,
      {
        withCredentials: true,
        context: new HttpContext().set(SKIP_GLOBAL_ERROR_TOAST, true),
      }
    );
  }

  splitTask(taskId: string, steps: MicroStep[]): Observable<SplitTaskResponse> {
    this.isSubmitting.set(true);
    return this.http
      .post<SplitTaskResponse>(
        API_ENDPOINTS.TASKS.MICRO_STEPS(taskId),
        { steps },
        {
          withCredentials: true,
          context: new HttpContext().set(SKIP_GLOBAL_ERROR_TOAST, true),
        }
      )
      .pipe(
        tap(() =>
          this.entityInvalidation.invalidate('schedule', 'dashboard', 'workspace', 'analytics')
        ),
        finalize(() => this.isSubmitting.set(false))
      );
  }

  rescheduleTask(taskId: string, payload: RescheduleTaskRequest): Observable<TaskResponse> {
    this.isSubmitting.set(true);
    this.errorState.set(null);

    return this.http
      .post<TaskResponse>(API_ENDPOINTS.TASKS.RESCHEDULE(taskId), payload, {
        withCredentials: true,
      })
      .pipe(
        tap((updated) => {
          this.replaceTaskInSignals(updated);
          if (!updated.scheduled_date) {
            this.backlogTasks.update((list) => [
              updated,
              ...list.filter((t) => t.id !== updated.id),
            ]);
          } else {
            this.backlogTasks.update((list) => list.filter((t) => t.id !== updated.id));
          }
          this.entityInvalidation.notifyTaskMutated(updated);
          this.entityInvalidation.invalidate(
            'schedule',
            'dashboard',
            'workspace',
            'analytics',
            'roadmaps'
          );
        }),
        catchError((err: unknown) => {
          this.errorState.set(parseTaskApiError(err, 'Không thể dời lịch nhiệm vụ.'));
          return throwError(() => err);
        }),
        finalize(() => {
          this.isSubmitting.set(false);
        })
      );
  }

  deleteTask(taskId: string): Observable<TaskResponse> {
    this.isSubmitting.set(true);
    this.errorState.set(null);

    return this.http
      .delete<TaskResponse>(API_ENDPOINTS.TASKS.DELETE(taskId), { withCredentials: true })
      .pipe(
        tap((cancelled) => {
          this.replaceTaskInSignals(cancelled);
          this.backlogTasks.update((list) => list.filter((t) => t.id !== taskId));
          this.entityInvalidation.notifyTaskMutated(cancelled);
          this.entityInvalidation.invalidate('schedule', 'dashboard', 'workspace', 'analytics');
        }),
        catchError((err: unknown) => {
          this.errorState.set(parseTaskApiError(err, 'Không thể hủy nhiệm vụ.'));
          return throwError(() => err);
        }),
        finalize(() => {
          this.isSubmitting.set(false);
        })
      );
  }

  addDependency(
    taskId: string,
    payload: AddTaskDependencyRequest
  ): Observable<TaskDependencyResponse> {
    return this.http
      .post<TaskDependencyResponse>(API_ENDPOINTS.TASKS.ADD_DEPENDENCY(taskId), payload, {
        withCredentials: true,
      })
      .pipe(
        tap(() => {
          this.entityInvalidation.invalidate('tasks', 'schedule', 'dashboard');
        })
      );
  }

  removeDependency(taskId: string, predecessorId: string): Observable<void> {
    return this.http
      .delete<void>(API_ENDPOINTS.TASKS.REMOVE_DEPENDENCY(taskId, predecessorId), {
        withCredentials: true,
      })
      .pipe(
        tap(() => {
          this.entityInvalidation.invalidate('tasks', 'schedule', 'dashboard');
        })
      );
  }

  startMvsSession(taskId: string, plannedMinutes = 15): Observable<StudySessionResponse> {
    const payload: StartSessionRequest = {
      task_ids: [taskId],
      session_mode: 'MVS',
      planned_minutes: plannedMinutes,
    };
    return this.http
      .post<StudySessionResponse>(API_ENDPOINTS.SESSIONS.START, payload, {
        withCredentials: true,
      })
      .pipe(
        tap(() => {
          this.entityInvalidation.invalidate('workspace', 'dashboard', 'tasks');
        })
      );
  }

  private replaceTaskInSignals(updated: TaskResponse): void {
    this.tasks.update((list) => {
      const exists = list.some((t) => t.id === updated.id);
      if (!exists) return [updated, ...list];
      return list.map((t) => (t.id === updated.id ? updated : t));
    });
  }

  private applyExternalTaskMutation(mutated: TaskResponse): void {
    this.tasks.update((list) =>
      list.some((t) => t.id === mutated.id)
        ? list.map((t) => (t.id === mutated.id ? mutated : t))
        : list
    );

    if (
      mutated.status === 'COMPLETED' ||
      mutated.status === 'CANCELLED' ||
      Boolean(mutated.scheduled_date)
    ) {
      this.backlogTasks.update((list) =>
        list.some((t) => t.id === mutated.id) ? list.filter((t) => t.id !== mutated.id) : list
      );
    } else {
      this.backlogTasks.update((list) =>
        list.some((t) => t.id === mutated.id)
          ? list.map((t) => (t.id === mutated.id ? mutated : t))
          : list
      );
    }
  }
}

import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, catchError, finalize, of, tap, throwError } from 'rxjs';
import { AiSseService } from '../../../core/services/ai-sse.service';
import { EntityInvalidationService } from '../../../core/services/entity-invalidation.service';
import { RoadmapStore } from '../../../core/stores/roadmap.store';
import {
  DisruptionCategory,
  ActivePauseItemResponse,
  AvailabilityWindowResponse,
  BatchBacklogResponse,
  DAY_FULL_LABELS,
  DAY_NAME_KEYS,
  DAY_SHORT_LABELS,
  DominoShiftRoadmapResponse,
  ExternalBusyBlockResponse,
  PauseRoadmapRequest,
  RescheduleTaskRequest,
  ResumeRoadmapRequest,
  RoadmapResponse,
  ScheduleApiError,
  ScheduleChangeHistoryResponse,
  ScheduleChangeLogItemResponse,
  ScheduleDayColumn,
  ScheduleDayGroup,
  ScheduleProposalResponse,
  ScheduleViewMode,
  SseJobTicketResponse,
  StudySessionResponse,
  TaskResponse,
  WebcalRevokeResponseDTO,
  WebcalRotateResponseDTO,
  WebcalStatusResponseDTO,
  WeeklyScheduleItemResponse,
  WeeklyScheduleResponse,
  addDaysToIsoDate,
  extractLocalDateFromIso,
  extractLocalDateFromItem,
  formatFullDateVi,
  formatLocalDateKey,
  formatShortDayMonth,
  getISOWeekNumberFromIso,
  getLocalMondayIso,
} from '../models/schedule.model';
import { ScheduleService, parseScheduleApiError } from '../services/schedule.service';

@Injectable({
  providedIn: 'root',
})
export class ScheduleStore {
  private readonly api = inject(ScheduleService);
  private readonly aiSse = inject(AiSseService);
  private readonly roadmapStore = inject(RoadmapStore);
  private readonly entityInvalidation = inject(EntityInvalidationService);

  private weeklyRequestSeq = 0;

  // Core UI & filter state
  private readonly _weekOffset = signal<number>(0);
  private readonly _selectedRoadmapId = signal<string | null>(null);
  private readonly _viewMode = signal<ScheduleViewMode>('week');
  private readonly _selectedDay = signal<string>(formatLocalDateKey(new Date()));
  private readonly _selectedBlockId = signal<string | null>(null);

  // Server data state
  private readonly _weeklyData = signal<WeeklyScheduleResponse | null>(null);
  private readonly _scheduleChanges = signal<ScheduleChangeHistoryResponse | null>(null);
  private readonly _webcalStatus = signal<WebcalStatusResponseDTO | null>(null);
  // NFR-SEC-004: keep rotated WebCal URL strictly in memory; cleared when dialog closes
  private readonly _revealedWebcalUrl = signal<string | null>(null);

  // Loading & error state
  private readonly _loading = signal<boolean>(false);
  private readonly _submitting = signal<boolean>(false);
  private readonly _changesLoading = signal<boolean>(false);
  private readonly _webcalLoading = signal<boolean>(false);
  private readonly _exportingIcs = signal<boolean>(false);
  private readonly _error = signal<ScheduleApiError | null>(null);

  // Public readonly signals
  readonly weekOffset = this._weekOffset.asReadonly();
  readonly selectedRoadmapId = this._selectedRoadmapId.asReadonly();
  readonly viewMode = this._viewMode.asReadonly();
  readonly selectedDay = this._selectedDay.asReadonly();
  readonly selectedBlockId = this._selectedBlockId.asReadonly();

  readonly weeklyData = this._weeklyData.asReadonly();
  readonly scheduleChanges = this._scheduleChanges.asReadonly();
  readonly webcalStatus = this._webcalStatus.asReadonly();
  readonly revealedWebcalUrl = this._revealedWebcalUrl.asReadonly();

  readonly loading = this._loading.asReadonly();
  readonly submitting = this._submitting.asReadonly();
  readonly changesLoading = this._changesLoading.asReadonly();
  readonly webcalLoading = this._webcalLoading.asReadonly();
  readonly exportingIcs = this._exportingIcs.asReadonly();
  readonly error = this._error.asReadonly();

  readonly roadmaps = this.roadmapStore.roadmaps;

  readonly weekStart = computed<string>(() => getLocalMondayIso(this._weekOffset()));
  readonly weekEnd = computed<string>(() => addDaysToIsoDate(this.weekStart(), 6));

  readonly weekNumber = computed<number>(() => getISOWeekNumberFromIso(this.weekStart()));

  readonly weekRangeLabel = computed<string>(() => {
    const start = this._weeklyData()?.week_start ?? this.weekStart();
    const end = this._weeklyData()?.week_end ?? this.weekEnd();
    return `Tuần ${getISOWeekNumberFromIso(start)} (${formatShortDayMonth(start)} – ${formatShortDayMonth(end)})`;
  });

  readonly items = computed<WeeklyScheduleItemResponse[]>(
    () => this._weeklyData()?.items ?? []
  );

  readonly availabilityMode = computed<string | null>(
    () => this._weeklyData()?.availability_mode ?? null
  );

  readonly dailyCapacityMinutes = computed<number | null>(
    () => this._weeklyData()?.daily_capacity_minutes ?? null
  );

  readonly dailyCapacityByDay = computed<Record<string, number>>(
    () => this._weeklyData()?.daily_capacity_by_day ?? {}
  );

  readonly availabilityWindows = computed<AvailabilityWindowResponse[]>(
    () => this._weeklyData()?.availability_windows ?? []
  );

  readonly externalBusyBlocks = computed<ExternalBusyBlockResponse[]>(
    () => this._weeklyData()?.external_busy_blocks ?? []
  );

  readonly changeLogItems = computed<ScheduleChangeLogItemResponse[]>(
    () => this._scheduleChanges()?.items ?? []
  );

  readonly activePauses = computed<ActivePauseItemResponse[]>(
    () => this._scheduleChanges()?.active_pauses ?? []
  );

  readonly activeRoadmaps = computed<RoadmapResponse[]>(() =>
    this.roadmaps().filter((r) => r.status === 'ACTIVE')
  );

  readonly pausedRoadmaps = computed<RoadmapResponse[]>(() =>
    this.roadmaps().filter((r) => r.status === 'PAUSED')
  );

  readonly filterableRoadmaps = computed<RoadmapResponse[]>(() =>
    this.roadmaps().filter((r) => r.status === 'ACTIVE' || r.status === 'PAUSED')
  );

  readonly selectedBlock = computed<WeeklyScheduleItemResponse | null>(() => {
    const id = this._selectedBlockId();
    if (!id) return null;
    return this.items().find((item) => item.block_id === id) ?? null;
  });

  readonly dayColumns = computed<ScheduleDayColumn[]>(() => {
    const startIso = this._weeklyData()?.week_start ?? this.weekStart();
    const todayIso = formatLocalDateKey(new Date());
    const byDayCap = this.dailyCapacityByDay();
    const defaultCap = this.dailyCapacityMinutes();
    const items = this.items();

    const minutesByDate = new Map<string, number>();
    for (const item of items) {
      if (item.block_status === 'CANCELLED') continue;
      const key = extractLocalDateFromItem(item);
      minutesByDate.set(key, (minutesByDate.get(key) ?? 0) + (item.scheduled_duration_minutes || 0));
    }

    return DAY_NAME_KEYS.map((dayName, idx) => {
      const localDate = addDaysToIsoDate(startIso, idx);
      const rawCap = byDayCap[dayName];
      const capacityMinutes =
        typeof rawCap === 'number' ? rawCap : typeof defaultCap === 'number' ? defaultCap : null;
      return {
        localDate,
        dayOfWeek: idx,
        dayName,
        shortLabel: DAY_SHORT_LABELS[idx],
        fullLabel: DAY_FULL_LABELS[idx],
        dateShort: formatShortDayMonth(localDate),
        isToday: localDate === todayIso,
        capacityMinutes,
        scheduledMinutes: minutesByDate.get(localDate) ?? 0,
      };
    });
  });

  readonly dayGroups = computed<ScheduleDayGroup[]>(() => {
    const cols = this.dayColumns();
    const items = this.items();
    const busyBlocks = this.externalBusyBlocks();

    const itemsByDate = new Map<string, WeeklyScheduleItemResponse[]>();
    for (const item of items) {
      const dateKey = extractLocalDateFromItem(item);
      const list = itemsByDate.get(dateKey) ?? [];
      list.push(item);
      itemsByDate.set(dateKey, list);
    }

    const busyByDate = new Map<string, ExternalBusyBlockResponse[]>();
    for (const busy of busyBlocks) {
      const dateKey = extractLocalDateFromIso(busy.start_at);
      const list = busyByDate.get(dateKey) ?? [];
      list.push(busy);
      busyByDate.set(dateKey, list);
    }

    const groups: ScheduleDayGroup[] = [];
    for (const col of cols) {
      const dayItems = (itemsByDate.get(col.localDate) ?? [])
        .slice()
        .sort((a, b) => a.start_time.localeCompare(b.start_time));
      const dayBusy = (busyByDate.get(col.localDate) ?? [])
        .slice()
        .sort((a, b) => a.start_at.localeCompare(b.start_at));
      if (dayItems.length === 0 && dayBusy.length === 0) continue;
      groups.push({
        localDate: col.localDate,
        dayLabel: `${col.fullLabel}, ${formatFullDateVi(col.localDate)}`,
        shortLabel: col.shortLabel,
        isToday: col.isToday,
        capacityMinutes: col.capacityMinutes,
        scheduledMinutes: col.scheduledMinutes,
        items: dayItems,
        busyBlocks: dayBusy,
      });
    }
    return groups;
  });

  readonly totalScheduledMinutes = computed<number>(() =>
    this.items()
      .filter((item) => item.block_status !== 'CANCELLED')
      .reduce((acc, item) => acc + (item.scheduled_duration_minutes || 0), 0)
  );

  readonly completedBlocksCount = computed<number>(() =>
    this.items().filter(
      (item) => item.block_status === 'COMPLETED' || item.task?.status === 'COMPLETED'
    ).length
  );

  readonly overdueRoadmapCounts = computed<Record<string, number>>(() => {
    const counts: Record<string, number> = {};
    const seenTaskIds = new Set<string>();
    for (const item of this.items()) {
      if (item.task?.is_overdue && item.task_id && !seenTaskIds.has(item.task_id)) {
        seenTaskIds.add(item.task_id);
        counts[item.roadmap_id] = (counts[item.roadmap_id] ?? 0) + 1;
      }
    }
    return counts;
  });

  /** Overdue tasks of every week; the calendar only holds the week on screen. */
  private readonly _allOverdueCounts = signal<Record<string, number> | null>(null);
  readonly recoverableRoadmapCounts = computed<Record<string, number>>(
    () => this._allOverdueCounts() ?? this.overdueRoadmapCounts()
  );

  loadOverdueCounts(): void {
    this.api.getOverdueTasks().subscribe({
      next: (tasks) => {
        const counts: Record<string, number> = {};
        for (const task of tasks) {
          counts[task.roadmap_id] = (counts[task.roadmap_id] ?? 0) + 1;
        }
        this._allOverdueCounts.set(counts);
      },
      // Keep the counts of the visible week.
      error: () => this._allOverdueCounts.set(null),
    });
  }

  readonly todayIncompleteTasks = computed<WeeklyScheduleItemResponse[]>(() => {
    const todayKey = formatLocalDateKey(new Date());
    const seen = new Set<string>();
    return this.items().filter((item) => {
      if (!item.task_id || seen.has(item.task_id)) return false;
      if (extractLocalDateFromItem(item) !== todayKey) return false;
      if (
        item.block_status === 'COMPLETED' ||
        item.block_status === 'CANCELLED' ||
        item.task?.status === 'COMPLETED'
      ) {
        return false;
      }
      seen.add(item.task_id);
      return true;
    });
  });

  readonly todayIncompleteTaskIds = computed<string[]>(() =>
    this.todayIncompleteTasks()
      .map((item) => item.task_id)
      .filter((id): id is string => typeof id === 'string' && id.length > 0)
  );

  readonly hasStalledTodayTasks = computed<boolean>(() =>
    this.todayIncompleteTasks().some(
      (item) => item.task?.is_stalled || (item.task?.reschedule_count ?? 0) >= 3
    )
  );

  // Navigation & UI state mutations
  setViewMode(mode: ScheduleViewMode): void {
    this._viewMode.set(mode);
  }

  setSelectedDay(isoDate: string): void {
    this._selectedDay.set(isoDate);
  }

  selectBlock(blockId: string | null): void {
    this._selectedBlockId.set(blockId);
  }

  clearError(): void {
    this._error.set(null);
  }

  clearRevealedWebcalUrl(): void {
    this._revealedWebcalUrl.set(null);
  }

  navigateWeek(delta: number): Observable<WeeklyScheduleResponse | null> {
    this._weekOffset.update((v) => v + delta);
    this.syncSelectedDayToCurrentWeek();
    return this.loadWeeklySchedule();
  }

  resetToCurrentWeek(): Observable<WeeklyScheduleResponse | null> {
    this._weekOffset.set(0);
    this._selectedDay.set(formatLocalDateKey(new Date()));
    return this.loadWeeklySchedule();
  }

  setSelectedRoadmap(roadmapId: string | null): Observable<WeeklyScheduleResponse | null> {
    this._selectedRoadmapId.set(roadmapId);
    this._selectedBlockId.set(null);
    return this.loadWeeklySchedule();
  }

  private syncSelectedDayToCurrentWeek(): void {
    const start = this.weekStart();
    const end = this.weekEnd();
    const today = formatLocalDateKey(new Date());
    if (today >= start && today <= end) {
      this._selectedDay.set(today);
    } else {
      this._selectedDay.set(start);
    }
  }

  // Data loading
  loadWeeklySchedule(): Observable<WeeklyScheduleResponse | null> {
    const seq = ++this.weeklyRequestSeq;
    this._loading.set(true);
    this._error.set(null);

    return this.api.getWeeklySchedule(this.weekStart(), this._selectedRoadmapId()).pipe(
      tap((res) => {
        if (seq !== this.weeklyRequestSeq) return;
        this._weeklyData.set(res);
      }),
      catchError((err: unknown) => {
        if (seq === this.weeklyRequestSeq) {
          this._error.set(parseScheduleApiError(err, 'Không thể tải thời khóa biểu tuần.'));
        }
        return of(null);
      }),
      finalize(() => {
        if (seq === this.weeklyRequestSeq) {
          this._loading.set(false);
        }
      })
    );
  }

  loadRoadmaps(force = false): Observable<RoadmapResponse[]> {
    return this.roadmapStore.loadRoadmaps({ force });
  }

  loadScheduleChanges(roadmapId?: string | null): Observable<ScheduleChangeHistoryResponse | null> {
    this._changesLoading.set(true);
    const targetRoadmap = roadmapId !== undefined ? roadmapId : this._selectedRoadmapId();
    return this.api.getScheduleChanges(targetRoadmap, 30).pipe(
      tap((res) => {
        this._scheduleChanges.set(res);
      }),
      catchError(() => of(null)),
      finalize(() => {
        this._changesLoading.set(false);
      })
    );
  }

  loadWebcalStatus(): Observable<WebcalStatusResponseDTO | null> {
    this._webcalLoading.set(true);
    return this.api.getWebcalStatus().pipe(
      tap((res) => {
        this._webcalStatus.set(res);
      }),
      catchError(() => of(null)),
      finalize(() => {
        this._webcalLoading.set(false);
      })
    );
  }

  rotateWebcalToken(): Observable<WebcalRotateResponseDTO> {
    this._webcalLoading.set(true);
    return this.api.rotateWebcalToken().pipe(
      tap((res) => {
        this._revealedWebcalUrl.set(res.webcal_url);
        this._webcalStatus.set({
          has_active_token: true,
          is_active: true,
          rotated_at: res.rotated_at,
          last_used_at: this._webcalStatus()?.last_used_at ?? null,
        });
      }),
      catchError((err: unknown) => {
        this._error.set(parseScheduleApiError(err, 'Không thể tạo liên kết đồng bộ lịch.'));
        return throwError(() => err);
      }),
      finalize(() => {
        this._webcalLoading.set(false);
      })
    );
  }

  revokeWebcalToken(): Observable<WebcalRevokeResponseDTO> {
    this._webcalLoading.set(true);
    return this.api.revokeWebcalToken().pipe(
      tap(() => {
        this._revealedWebcalUrl.set(null);
        this._webcalStatus.set({
          has_active_token: false,
          is_active: false,
          rotated_at: null,
          last_used_at: null,
        });
      }),
      catchError((err: unknown) => {
        this._error.set(parseScheduleApiError(err, 'Không thể thu hồi liên kết đồng bộ lịch.'));
        return throwError(() => err);
      }),
      finalize(() => {
        this._webcalLoading.set(false);
      })
    );
  }

  exportCalendarIcs(): Observable<Blob> {
    this._exportingIcs.set(true);
    return this.api.exportCalendarIcs().pipe(
      catchError((err: unknown) => {
        this._error.set(parseScheduleApiError(err, 'Không thể xuất file lịch .ics.'));
        return throwError(() => err);
      }),
      finalize(() => {
        this._exportingIcs.set(false);
      })
    );
  }

  // Schedule mutations
  rescheduleTask(taskId: string, payload: RescheduleTaskRequest): Observable<TaskResponse> {
    this._submitting.set(true);
    this._error.set(null);

    return this.api.rescheduleTask(taskId, payload).pipe(
      tap((updated) => {
        this.entityInvalidation.notifyTaskMutated(updated);
        this.entityInvalidation.invalidate('tasks', 'dashboard', 'workspace', 'analytics');
      }),
      catchError((err: unknown) => {
        this._error.set(parseScheduleApiError(err, 'Không thể dời lịch nhiệm vụ.'));
        return throwError(() => err);
      }),
      finalize(() => {
        this._submitting.set(false);
      })
    );
  }

  batchMoveTodayToBacklog(
    taskIds: string[],
    allowStalledCommitment = false
  ): Observable<BatchBacklogResponse> {
    const uniqueIds = Array.from(new Set(taskIds.filter((id) => Boolean(id))));
    if (uniqueIds.length === 0) {
      return of({ moved_tasks: [], skipped_task_ids: [], skipped_reasons: {} });
    }

    this._submitting.set(true);
    this._error.set(null);

    return this.api
      .batchMoveToBacklog({
        task_ids: uniqueIds,
        allow_stalled_commitment: allowStalledCommitment,
      })
      .pipe(
        tap((res) => {
          for (const updated of res.moved_tasks ?? []) {
            this.entityInvalidation.notifyTaskMutated(updated);
          }
          this.entityInvalidation.invalidate('tasks', 'dashboard', 'workspace', 'analytics');
        }),
        catchError((err: unknown) => {
          this._error.set(
            parseScheduleApiError(err, 'Không thể đưa các nhiệm vụ hôm nay về Hàng chờ.')
          );
          return throwError(() => err);
        }),
        finalize(() => {
          this._submitting.set(false);
        })
      );
  }

  pauseRoadmap(
    roadmapId: string,
    payload: PauseRoadmapRequest
  ): Observable<DominoShiftRoadmapResponse> {
    this._submitting.set(true);
    this._error.set(null);

    return this.api.pauseRoadmap(roadmapId, payload).pipe(
      tap((updated) => {
        this.roadmapStore.upsertRoadmap(updated);
        this.entityInvalidation.invalidate('dashboard', 'tasks', 'workspace', 'analytics');
      }),
      catchError((err: unknown) => {
        this._error.set(parseScheduleApiError(err, 'Không thể tạm dừng lộ trình.'));
        return throwError(() => err);
      }),
      finalize(() => {
        this._submitting.set(false);
      })
    );
  }

  resumeRoadmap(
    roadmapId: string,
    payload: ResumeRoadmapRequest = { confirm_soft_overflow: false }
  ): Observable<DominoShiftRoadmapResponse> {
    this._submitting.set(true);
    this._error.set(null);

    return this.api.resumeRoadmap(roadmapId, payload).pipe(
      tap((updated) => {
        this.roadmapStore.upsertRoadmap(updated);
        this.entityInvalidation.invalidate('dashboard', 'tasks', 'workspace', 'analytics');
      }),
      catchError((err: unknown) => {
        this._error.set(parseScheduleApiError(err, 'Không thể tiếp tục lộ trình.'));
        return throwError(() => err);
      }),
      finalize(() => {
        this._submitting.set(false);
      })
    );
  }

  reoptimizeRoadmap(roadmapId: string): Observable<ScheduleProposalResponse> {
    this._submitting.set(true);
    this._error.set(null);

    return this.api.reoptimizeRoadmapSchedule(roadmapId).pipe(
      catchError((err: unknown) => {
        this._error.set(
          parseScheduleApiError(err, 'Không thể tạo bản nháp tái tối ưu lịch trình.')
        );
        return throwError(() => err);
      }),
      finalize(() => {
        this._submitting.set(false);
      })
    );
  }

  triggerOverdueRevise(
    roadmapId: string,
    disruptionCategory: DisruptionCategory | null = null
  ): Observable<SseJobTicketResponse> {
    this._submitting.set(true);
    this._error.set(null);

    return this.api.triggerOverdueReviseJob(roadmapId, disruptionCategory).pipe(
      // The roadmap page picks the running job up from here and shows its progress.
      tap((ticket) =>
        this.aiSse.saveActiveJob(roadmapId, 'PROPOSAL', {
          jobId: ticket.job_id,
          streamUrl: ticket.stream_url,
          isRecovery: true,
        })
      ),
      catchError((err: unknown) => {
        this._error.set(
          parseScheduleApiError(err, 'Không thể khởi tạo phiên phục hồi quá hạn bằng AI.')
        );
        return throwError(() => err);
      }),
      finalize(() => {
        this._submitting.set(false);
      })
    );
  }

  startMvsSession(taskId: string, plannedMinutes = 15): Observable<StudySessionResponse> {
    this._submitting.set(true);
    this._error.set(null);

    return this.api.startMvsSession(taskId, plannedMinutes).pipe(
      tap(() => {
        this.entityInvalidation.invalidate('workspace', 'dashboard');
      }),
      catchError((err: unknown) => {
        this._error.set(parseScheduleApiError(err, 'Không thể bắt đầu phiên học ngắn 15 phút.'));
        return throwError(() => err);
      }),
      finalize(() => {
        this._submitting.set(false);
      })
    );
  }

  reset(): void {
    this.weeklyRequestSeq = 0;
    this._weekOffset.set(0);
    this._selectedRoadmapId.set(null);
    this._viewMode.set('week');
    this._selectedDay.set(formatLocalDateKey(new Date()));
    this._selectedBlockId.set(null);
    this._weeklyData.set(null);
    this._scheduleChanges.set(null);
    this._webcalStatus.set(null);
    this._revealedWebcalUrl.set(null);
    this._loading.set(false);
    this._submitting.set(false);
    this._changesLoading.set(false);
    this._webcalLoading.set(false);
    this._exportingIcs.set(false);
    this._error.set(null);
  }
}

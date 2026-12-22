import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Observable, catchError, finalize, forkJoin, map, of, tap } from 'rxjs';
import { RoadmapStore } from '../../../core/stores/roadmap.store';
import {
  AnalyticsApiError,
  AnalyticsDailyMetricResponse,
  AnalyticsSummaryResponse,
  AnalyticsTab,
  AnalyticsWeeklyResponse,
  ConceptMasteryListResponseDTO,
  DueConceptReviewDTO,
  EvidenceSessionItemResponse,
  EvidenceTimelineResponse,
  MilestoneProofSummaryDTO,
  MonthlyReflectionFormValue,
  ScheduleChangeLogItemResponse,
  WeeklyReflectionFormValue,
  WeeklyReviewResponseDTO,
  normalizeAnalyticsTab,
} from '../models/analytics.model';
import {
  AnalyticsService,
  addDaysIso,
  getLocalMondayDate,
  parseAnalyticsApiError,
} from '../services/analytics.service';

const EVIDENCE_PAGE_SIZE = 20;
const MONTHLY_REVIEWS_LIMIT = 24;

@Injectable({
  providedIn: 'root',
})
export class AnalyticsStore {
  private readonly api = inject(AnalyticsService);
  private readonly roadmapStore = inject(RoadmapStore);

  // Filters & navigation
  private readonly _selectedRoadmapId = signal<string | null>(null);
  readonly selectedRoadmapId = this._selectedRoadmapId.asReadonly();

  private readonly _weekOffset = signal<number>(0);
  readonly weekOffset = this._weekOffset.asReadonly();

  readonly weekStart = computed<string>(() => getLocalMondayDate(this._weekOffset()));
  readonly weekEnd = computed<string>(() => addDaysIso(this.weekStart(), 6));

  private readonly _activeTab = signal<AnalyticsTab>('overview');
  readonly activeTab = this._activeTab.asReadonly();

  readonly roadmaps = this.roadmapStore.roadmaps;

  // Section data
  private readonly _summary = signal<AnalyticsSummaryResponse | null>(null);
  readonly summary = this._summary.asReadonly();

  private readonly _weekly = signal<AnalyticsWeeklyResponse | null>(null);
  readonly weekly = this._weekly.asReadonly();

  private readonly _evidenceItems = signal<EvidenceSessionItemResponse[]>([]);
  readonly evidenceItems = this._evidenceItems.asReadonly();

  private readonly _evidenceTotal = signal<number>(0);
  readonly evidenceTotal = this._evidenceTotal.asReadonly();

  readonly evidenceTimeline = computed<EvidenceTimelineResponse>(() => ({
    items: this._evidenceItems(),
    total: this._evidenceTotal(),
  }));

  private readonly _conceptMasteries = signal<ConceptMasteryListResponseDTO | null>(null);
  readonly conceptMasteries = this._conceptMasteries.asReadonly();

  private readonly _proofs = signal<MilestoneProofSummaryDTO[]>([]);
  readonly proofs = this._proofs.asReadonly();

  // Monthly reviews state
  private readonly _monthlyReviews = signal<WeeklyReviewResponseDTO[]>([]);
  readonly monthlyReviews = this._monthlyReviews.asReadonly();

  private readonly _selectedMonthlyReviewId = signal<string | null>(null);
  readonly selectedMonthlyReviewId = this._selectedMonthlyReviewId.asReadonly();

  readonly latestMonthlyReview = computed<WeeklyReviewResponseDTO | null>(
    () => this._monthlyReviews()[0] ?? null
  );

  readonly selectedMonthlyReview = computed<WeeklyReviewResponseDTO | null>(() => {
    const id = this._selectedMonthlyReviewId();
    const list = this._monthlyReviews();
    if (id) {
      const matched = list.find((r) => r.id === id);
      if (matched) return matched;
    }
    return list[0] ?? null;
  });

  private readonly _monthlyLoading = signal<boolean>(false);
  readonly monthlyLoading = this._monthlyLoading.asReadonly();

  private readonly _monthlyLoadError = signal<AnalyticsApiError | null>(null);
  readonly monthlyLoadError = this._monthlyLoadError.asReadonly();

  private readonly _generatingMonthly = signal<boolean>(false);
  readonly generatingMonthly = this._generatingMonthly.asReadonly();

  private readonly _monthlyError = signal<AnalyticsApiError | null>(null);
  readonly monthlyError = this._monthlyError.asReadonly();

  private readonly _monthlyGenerateSuccess = signal<boolean>(false);
  readonly monthlyGenerateSuccess = this._monthlyGenerateSuccess.asReadonly();

  // Due reviews state
  private readonly _dueReviews = signal<DueConceptReviewDTO[]>([]);
  readonly dueReviews = this._dueReviews.asReadonly();

  private readonly _dueReviewsLoading = signal<boolean>(false);
  readonly dueReviewsLoading = this._dueReviewsLoading.asReadonly();

  private readonly _dueReviewsError = signal<AnalyticsApiError | null>(null);
  readonly dueReviewsError = this._dueReviewsError.asReadonly();

  // Weekly reviews state (derived latest from sorted list — avoids noisy 404 on /latest)
  private readonly _weeklyReviews = signal<WeeklyReviewResponseDTO[]>([]);
  readonly weeklyReviews = this._weeklyReviews.asReadonly();

  readonly latestWeeklyReview = computed<WeeklyReviewResponseDTO | null>(
    () => this._weeklyReviews()[0] ?? null
  );
  readonly latestReview = this.latestWeeklyReview;

  private readonly _selectedReviewId = signal<string | null>(null);
  readonly selectedReviewId = this._selectedReviewId.asReadonly();

  private readonly _scheduleChanges = signal<ScheduleChangeLogItemResponse[]>([]);
  readonly scheduleChanges = this._scheduleChanges.asReadonly();

  // Per-section loading & error states (isolated so 1 failing endpoint never blocks the page)
  private readonly _summaryLoading = signal<boolean>(false);
  readonly summaryLoading = this._summaryLoading.asReadonly();
  private readonly _summaryError = signal<AnalyticsApiError | null>(null);
  readonly summaryError = this._summaryError.asReadonly();

  private readonly _weeklyLoading = signal<boolean>(false);
  readonly weeklyLoading = this._weeklyLoading.asReadonly();
  private readonly _weeklyError = signal<AnalyticsApiError | null>(null);
  readonly weeklyError = this._weeklyError.asReadonly();

  private readonly _evidenceLoading = signal<boolean>(false);
  readonly evidenceLoading = this._evidenceLoading.asReadonly();
  private readonly _evidenceLoadingMore = signal<boolean>(false);
  readonly evidenceLoadingMore = this._evidenceLoadingMore.asReadonly();
  private readonly _evidenceError = signal<AnalyticsApiError | null>(null);
  readonly evidenceError = this._evidenceError.asReadonly();

  private readonly _masteriesLoading = signal<boolean>(false);
  readonly masteriesLoading = this._masteriesLoading.asReadonly();
  private readonly _masteriesError = signal<AnalyticsApiError | null>(null);
  readonly masteriesError = this._masteriesError.asReadonly();

  private readonly _proofsLoading = signal<boolean>(false);
  readonly proofsLoading = this._proofsLoading.asReadonly();
  private readonly _proofsError = signal<AnalyticsApiError | null>(null);
  readonly proofsError = this._proofsError.asReadonly();

  private readonly _reviewsLoading = signal<boolean>(false);
  readonly reviewsLoading = this._reviewsLoading.asReadonly();
  private readonly _reviewsError = signal<AnalyticsApiError | null>(null);
  readonly reviewsError = this._reviewsError.asReadonly();

  private readonly _scheduleChangesLoading = signal<boolean>(false);
  readonly scheduleChangesLoading = this._scheduleChangesLoading.asReadonly();
  private readonly _scheduleChangesError = signal<AnalyticsApiError | null>(null);
  readonly scheduleChangesError = this._scheduleChangesError.asReadonly();

  private readonly _generatingReview = signal<boolean>(false);
  readonly generatingReview = this._generatingReview.asReadonly();
  private readonly _generateReviewError = signal<AnalyticsApiError | null>(null);
  readonly generateReviewError = this._generateReviewError.asReadonly();
  private readonly _generateReviewSuccess = signal<boolean>(false);
  readonly generateReviewSuccess = this._generateReviewSuccess.asReadonly();

  // Sequence counters to guard against stale out-of-order responses
  private summarySeq = 0;
  private weeklySeq = 0;
  private evidenceSeq = 0;
  private masteriesSeq = 0;
  private proofsSeq = 0;
  private dueReviewsSeq = 0;
  private reviewsSeq = 0;
  private _monthlyReqSeq = 0;
  private scheduleChangesSeq = 0;

  // Derived signals
  readonly isRefreshing = computed(
    () =>
      this._summaryLoading() ||
      this._weeklyLoading() ||
      this._evidenceLoading() ||
      this._masteriesLoading() ||
      this._proofsLoading() ||
      this._dueReviewsLoading() ||
      this._reviewsLoading() ||
      this._monthlyLoading() ||
      this._scheduleChangesLoading()
  );

  readonly dailyBreakdown = computed<AnalyticsDailyMetricResponse[]>(() => {
    const wk = this._weekly();
    if (wk?.daily_breakdown && wk.daily_breakdown.length > 0) {
      return wk.daily_breakdown;
    }
    return this._summary()?.daily_metrics ?? [];
  });

  readonly hasMoreEvidence = computed<boolean>(
    () => this._evidenceItems().length < this._evidenceTotal()
  );

  readonly recentScheduleChanges = computed<ScheduleChangeLogItemResponse[]>(() =>
    this._scheduleChanges().slice(0, 5)
  );

  readonly illusionOfCompetenceCount = computed<number>(
    () => this._conceptMasteries()?.illusion_of_competence_count ?? 0
  );

  readonly masteryAttentionCount = computed<number>(
    () => this.illusionOfCompetenceCount() + this._dueReviews().length
  );

  readonly selectedReview = computed<WeeklyReviewResponseDTO | null>(() => {
    const id = this._selectedReviewId();
    const list = this._weeklyReviews();
    if (id) {
      const matched = list.find((r) => r.id === id);
      if (matched) return matched;
    }
    return this.latestWeeklyReview();
  });

  setActiveTab(tab: AnalyticsTab | string): void {
    this._activeTab.set(normalizeAnalyticsTab(tab));
  }

  setSelectedRoadmap(roadmapId: string | null): void {
    const normalized = roadmapId && roadmapId.trim().length > 0 ? roadmapId.trim() : null;
    if (this._selectedRoadmapId() === normalized) {
      return;
    }
    this._selectedRoadmapId.set(normalized);
    this._selectedReviewId.set(null);
    this._selectedMonthlyReviewId.set(null);
    this._generateReviewError.set(null);
    this._generateReviewSuccess.set(false);
    this._monthlyError.set(null);
    this._monthlyLoadError.set(null);
    this._monthlyGenerateSuccess.set(false);
    this._dueReviewsError.set(null);
    this.loadScopedSections().subscribe();
  }

  navigateWeek(delta: number): void {
    this._weekOffset.update((v) => v + delta);
    this.loadWeekly().subscribe();
  }

  resetWeek(): void {
    if (this._weekOffset() === 0) return;
    this._weekOffset.set(0);
    this.loadWeekly().subscribe();
  }

  selectReview(reviewId: string): void {
    this._selectedReviewId.set(reviewId);
  }

  selectMonthlyReview(reviewId: string): void {
    this._selectedMonthlyReviewId.set(reviewId);
  }

  clearSummaryError(): void {
    this._summaryError.set(null);
  }

  clearGenerateReviewFeedback(): void {
    this._generateReviewError.set(null);
    this._generateReviewSuccess.set(false);
  }

  clearMonthlyFeedback(): void {
    this._monthlyError.set(null);
    this._monthlyGenerateSuccess.set(false);
  }

  refreshAll(forceRoadmaps = false): Observable<void> {
    return forkJoin([
      this.api.loadRoadmaps(forceRoadmaps).pipe(catchError(() => of([]))),
      this.loadScopedSections(),
    ]).pipe(map(() => undefined));
  }

  loadScopedSections(): Observable<void> {
    return forkJoin([
      this.loadSummary(),
      this.loadWeekly(),
      this.loadEvidenceTimeline(false),
      this.loadConceptMasteries(),
      this.loadProofs(),
      this.loadDueReviews(),
      this.loadMonthlyReviews(),
      this.loadWeeklyReviews(),
      this.loadScheduleChanges(),
    ]).pipe(map(() => undefined));
  }

  loadSummary(): Observable<AnalyticsSummaryResponse | null> {
    const seq = ++this.summarySeq;
    this._summaryLoading.set(true);
    this._summaryError.set(null);

    return this.api.getSummary(this._selectedRoadmapId()).pipe(
      tap((res) => {
        if (seq === this.summarySeq) {
          this._summary.set(res);
        }
      }),
      catchError((err: unknown) => {
        if (seq === this.summarySeq) {
          this._summaryError.set(
            parseAnalyticsApiError(err, 'Không thể tải tổng quan chỉ số học tập.')
          );
        }
        return of(null);
      }),
      finalize(() => {
        if (seq === this.summarySeq) {
          this._summaryLoading.set(false);
        }
      })
    );
  }

  loadWeekly(): Observable<AnalyticsWeeklyResponse | null> {
    const seq = ++this.weeklySeq;
    this._weeklyLoading.set(true);
    this._weeklyError.set(null);

    return this.api.getWeekly(this.weekStart(), this._selectedRoadmapId()).pipe(
      tap((res) => {
        if (seq === this.weeklySeq) {
          this._weekly.set(res);
        }
      }),
      catchError((err: unknown) => {
        if (seq === this.weeklySeq) {
          this._weeklyError.set(
            parseAnalyticsApiError(err, 'Không thể tải phân bổ học tập theo tuần.')
          );
        }
        return of(null);
      }),
      finalize(() => {
        if (seq === this.weeklySeq) {
          this._weeklyLoading.set(false);
        }
      })
    );
  }

  loadEvidenceTimeline(append = false): Observable<EvidenceTimelineResponse | null> {
    const seq = ++this.evidenceSeq;
    const offset = append ? this._evidenceItems().length : 0;

    if (append) {
      this._evidenceLoadingMore.set(true);
    } else {
      this._evidenceLoading.set(true);
    }
    this._evidenceError.set(null);

    return this.api
      .getEvidenceTimeline({
        roadmapId: this._selectedRoadmapId(),
        limit: EVIDENCE_PAGE_SIZE,
        offset,
      })
      .pipe(
        tap((res) => {
          if (seq !== this.evidenceSeq) return;
          const incoming = res.items ?? [];
          if (append) {
            const existingIds = new Set(this._evidenceItems().map((item) => item.session_id));
            const uniqueIncoming = incoming.filter((item) => !existingIds.has(item.session_id));
            this._evidenceItems.update((prev) => [...prev, ...uniqueIncoming]);
          } else {
            this._evidenceItems.set(incoming);
          }
          this._evidenceTotal.set(res.total ?? 0);
        }),
        catchError((err: unknown) => {
          if (seq === this.evidenceSeq) {
            this._evidenceError.set(
              parseAnalyticsApiError(err, 'Không thể tải dòng thời gian bằng chứng học tập.')
            );
          }
          return of(null);
        }),
        finalize(() => {
          if (seq === this.evidenceSeq) {
            this._evidenceLoading.set(false);
            this._evidenceLoadingMore.set(false);
          }
        })
      );
  }

  loadConceptMasteries(): Observable<ConceptMasteryListResponseDTO | null> {
    const seq = ++this.masteriesSeq;
    this._masteriesLoading.set(true);
    this._masteriesError.set(null);

    return this.api.getConceptMasteries(this._selectedRoadmapId()).pipe(
      tap((res) => {
        if (seq === this.masteriesSeq) {
          this._conceptMasteries.set(res);
        }
      }),
      catchError((err: unknown) => {
        if (seq === this.masteriesSeq) {
          this._masteriesError.set(
            parseAnalyticsApiError(err, 'Không thể tải ma trận năng lực khái niệm.')
          );
        }
        return of(null);
      }),
      finalize(() => {
        if (seq === this.masteriesSeq) {
          this._masteriesLoading.set(false);
        }
      })
    );
  }

  proposeConceptRevision(roadmapId: string, conceptKey: string) {
    return this.api.proposeConceptRevision(roadmapId, conceptKey);
  }

  applyProposal(roadmapId: string, proposalId: string) {
    return this.api.applyProposal(roadmapId, proposalId);
  }

  loadMonthlyReviews(): Observable<WeeklyReviewResponseDTO[] | null> {
    const seq = ++this._monthlyReqSeq;
    this._monthlyLoading.set(true);
    this._monthlyLoadError.set(null);

    return this.api.getMonthlyReviews(this._selectedRoadmapId(), MONTHLY_REVIEWS_LIMIT).pipe(
      tap((res) => {
        if (seq !== this._monthlyReqSeq) return;
        const list = res ?? [];
        this._monthlyReviews.set(list);
        const currentSelected = this._selectedMonthlyReviewId();
        if (!currentSelected || !list.some((r) => r.id === currentSelected)) {
          this._selectedMonthlyReviewId.set(list[0]?.id ?? null);
        }
      }),
      catchError((err: unknown) => {
        if (seq === this._monthlyReqSeq) {
          if (err instanceof HttpErrorResponse && err.status === 404) {
            this._monthlyReviews.set([]);
            this._selectedMonthlyReviewId.set(null);
          } else {
            this._monthlyLoadError.set(
              parseAnalyticsApiError(err, 'Không thể tải lịch sử đánh giá tháng.')
            );
          }
        }
        return of(null);
      }),
      finalize(() => {
        if (seq === this._monthlyReqSeq) {
          this._monthlyLoading.set(false);
        }
      })
    );
  }

  retryMonthlyReviews(): Observable<WeeklyReviewResponseDTO[] | null> {
    return this.loadMonthlyReviews();
  }

  /** Monthly review for the given calendar month (deterministic metrics; LLM phrases only). */
  generateMonthlyReview(
    roadmapId: string,
    year: number,
    month: number,
    reflection?: MonthlyReflectionFormValue | Record<string, unknown>,
    previousActionMarks: Record<string, boolean> = {}
  ): Observable<WeeklyReviewResponseDTO | null> {
    if (!roadmapId || this._generatingMonthly()) {
      return of(null);
    }
    this._generatingMonthly.set(true);
    this._monthlyError.set(null);
    this._monthlyGenerateSuccess.set(false);

    const cleanReflection: Record<string, unknown> = {};
    if (reflection) {
      for (const [key, raw] of Object.entries(reflection)) {
        if (typeof raw === 'string' && raw.trim().length > 0) {
          cleanReflection[key] = raw.trim();
        }
      }
    }

    const payload: {
      roadmap_id: string;
      year: number;
      month: number;
      reflection?: Record<string, unknown>;
      previous_action_marks?: Record<string, boolean>;
    } = {
      roadmap_id: roadmapId,
      year,
      month,
    };
    if (Object.keys(cleanReflection).length > 0) {
      payload.reflection = cleanReflection;
    }
    if (Object.keys(previousActionMarks).length > 0) {
      payload.previous_action_marks = previousActionMarks;
    }

    return this.api.generateMonthlyReview(payload).pipe(
      tap((created) => {
        this._monthlyReviews.update((prev) => [created, ...prev.filter((r) => r.id !== created.id)]);
        this._selectedMonthlyReviewId.set(created.id);
        this._monthlyGenerateSuccess.set(true);
      }),
      catchError((err: unknown) => {
        if (err instanceof HttpErrorResponse && err.status === 429) {
          const parsed = parseAnalyticsApiError(err);
          const isRateLimit = parsed.code === 'AI_RATE_LIMIT_EXCEEDED';
          this._monthlyError.set({
            code: parsed.code ?? 'QUOTA_EXHAUSTED',
            status: 429,
            message: isRateLimit
              ? 'Hệ thống AI đang bận, vui lòng đợi giây lát rồi thử lại.'
              : 'Bạn đã dùng hết lượt AI của gói hiện tại. Vui lòng nâng cấp gói hoặc thử lại sau khi hạn mức được làm mới.',
            isOffline: false,
            correlationId: parsed.correlationId,
            retryAfterSeconds: parsed.retryAfterSeconds,
          });
        } else {
          this._monthlyError.set(parseAnalyticsApiError(err, 'Không thể tạo Đánh giá Tháng.'));
        }
        return of(null);
      }),
      finalize(() => this._generatingMonthly.set(false))
    );
  }

  loadDueReviews(): Observable<DueConceptReviewDTO[] | null> {
    const seq = ++this.dueReviewsSeq;
    this._dueReviewsLoading.set(true);
    this._dueReviewsError.set(null);

    return this.api.getDueConceptReviews(this._selectedRoadmapId()).pipe(
      tap((res) => {
        if (seq === this.dueReviewsSeq) {
          this._dueReviews.set(res ?? []);
        }
      }),
      catchError((err: unknown) => {
        if (seq === this.dueReviewsSeq) {
          this._dueReviewsError.set(
            parseAnalyticsApiError(err, 'Không thể tải danh sách khái niệm đến hạn ôn tập.')
          );
        }
        return of(null);
      }),
      finalize(() => {
        if (seq === this.dueReviewsSeq) {
          this._dueReviewsLoading.set(false);
        }
      })
    );
  }

  loadProofs(): Observable<MilestoneProofSummaryDTO[] | null> {
    const seq = ++this.proofsSeq;
    this._proofsLoading.set(true);
    this._proofsError.set(null);

    return this.api
      .getMilestoneProofs({
        roadmapId: this._selectedRoadmapId(),
        limit: 20,
      })
      .pipe(
        tap((res) => {
          if (seq === this.proofsSeq) {
            this._proofs.set(res ?? []);
          }
        }),
        catchError((err: unknown) => {
          if (seq === this.proofsSeq) {
            this._proofsError.set(
              parseAnalyticsApiError(err, 'Không thể tải lịch sử kiểm tra kiến thức.')
            );
          }
          return of(null);
        }),
        finalize(() => {
          if (seq === this.proofsSeq) {
            this._proofsLoading.set(false);
          }
        })
      );
  }

  loadWeeklyReviews(): Observable<WeeklyReviewResponseDTO[] | null> {
    const seq = ++this.reviewsSeq;
    this._reviewsLoading.set(true);
    this._reviewsError.set(null);
    const roadmapId = this._selectedRoadmapId();

    return this.api.getWeeklyReviews({ roadmapId, limit: 50 }).pipe(
      tap((list) => {
        if (seq !== this.reviewsSeq) return;
        const normalized = list ?? [];
        this._weeklyReviews.set(normalized);

        const currentSelected = this._selectedReviewId();
        if (!currentSelected || !normalized.some((r) => r.id === currentSelected)) {
          this._selectedReviewId.set(normalized[0]?.id ?? null);
        }
      }),
      catchError((err: unknown) => {
        if (seq === this.reviewsSeq) {
          if (err instanceof HttpErrorResponse && err.status === 404) {
            this._weeklyReviews.set([]);
            this._selectedReviewId.set(null);
          } else {
            this._reviewsError.set(
              parseAnalyticsApiError(err, 'Không thể tải lịch sử Đánh giá Tuần.')
            );
          }
        }
        return of(null);
      }),
      finalize(() => {
        if (seq === this.reviewsSeq) {
          this._reviewsLoading.set(false);
        }
      })
    );
  }

  loadScheduleChanges(): Observable<ScheduleChangeLogItemResponse[] | null> {
    const seq = ++this.scheduleChangesSeq;
    this._scheduleChangesLoading.set(true);
    this._scheduleChangesError.set(null);

    return this.api
      .getScheduleChanges({
        roadmapId: this._selectedRoadmapId(),
        limit: 15,
      })
      .pipe(
        tap((res) => {
          if (seq === this.scheduleChangesSeq) {
            this._scheduleChanges.set(res.items ?? []);
          }
        }),
        map((res) => res.items ?? []),
        catchError((err: unknown) => {
          if (seq === this.scheduleChangesSeq) {
            this._scheduleChangesError.set(
              parseAnalyticsApiError(err, 'Không thể tải lịch sử điều chỉnh lịch.')
            );
          }
          return of(null);
        }),
        finalize(() => {
          if (seq === this.scheduleChangesSeq) {
            this._scheduleChangesLoading.set(false);
          }
        })
      );
  }

  generateWeeklyReview(
    roadmapId: string,
    reflection: WeeklyReflectionFormValue,
    previousActionMarks: Record<string, boolean> = {}
  ): Observable<WeeklyReviewResponseDTO | null> {
    if (!roadmapId || this._generatingReview()) {
      return of(null);
    }

    this._generatingReview.set(true);
    this._generateReviewError.set(null);
    this._generateReviewSuccess.set(false);

    const wk = this._weekly();
    const periodStart = wk?.week_start ?? this.weekStart();
    const periodEnd = wk?.week_end ?? this.weekEnd();

    const cleanReflection: Record<string, unknown> = {};
    if (reflection.best_win.trim()) {
      cleanReflection['best_win'] = reflection.best_win.trim();
    }
    if (reflection.biggest_blocker.trim()) {
      cleanReflection['biggest_blocker'] = reflection.biggest_blocker.trim();
    }
    if (reflection.next_week_commitment.trim()) {
      cleanReflection['next_week_commitment'] = reflection.next_week_commitment.trim();
    }

    return this.api
      .generateWeeklyReview({
        roadmap_id: roadmapId,
        period_start: periodStart,
        period_end: periodEnd,
        reflection: cleanReflection,
        previous_action_marks: previousActionMarks,
      })
      .pipe(
        tap((created) => {
          this._weeklyReviews.update((prev) => [
            created,
            ...prev.filter((item) => item.id !== created.id),
          ]);
          this._selectedReviewId.set(created.id);
          this._generateReviewSuccess.set(true);
        }),
        catchError((err: unknown) => {
          if (err instanceof HttpErrorResponse && err.status === 409) {
            const parsed = parseAnalyticsApiError(err);
            this._generateReviewError.set({
              code: 'DUPLICATE_WEEKLY_REVIEW',
              status: 409,
              message:
                'Đánh giá tuần cho lộ trình và khoảng thời gian này đã được tạo trước đó. Bạn có thể chọn xem lại trong danh sách lịch sử bên cạnh.',
              isOffline: false,
              correlationId: parsed.correlationId,
            });
          } else if (err instanceof HttpErrorResponse && err.status === 429) {
            const parsed = parseAnalyticsApiError(err);
            const isRateLimit = parsed.code === 'AI_RATE_LIMIT_EXCEEDED';
            this._generateReviewError.set({
              code: parsed.code ?? 'QUOTA_EXHAUSTED',
              status: 429,
              message: isRateLimit
                ? 'Hệ thống AI đang bận, vui lòng đợi giây lát rồi thử lại.'
                : 'Bạn đã dùng hết lượt AI của gói hiện tại. Vui lòng nâng cấp gói hoặc thử lại sau khi hạn mức được làm mới.',
              isOffline: false,
              correlationId: parsed.correlationId,
              retryAfterSeconds: parsed.retryAfterSeconds,
            });
          } else {
            this._generateReviewError.set(
              parseAnalyticsApiError(err, 'Không thể tạo Đánh giá Tuần bằng AI lúc này.')
            );
          }
          return of(null);
        }),
        finalize(() => {
          this._generatingReview.set(false);
        })
      );
  }
}

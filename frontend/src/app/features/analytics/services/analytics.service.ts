import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Observable, catchError, of, throwError } from 'rxjs';
import { API_ENDPOINTS } from '../../../core/constants/api-endpoints';
import { RoadmapStore } from '../../../core/stores/roadmap.store';
import { normalizeApiError } from '../../../core/api/error-messages';
import {
  AnalyticsApiError,
  AnalyticsSummaryResponse,
  AnalyticsWeeklyResponse,
  ConceptMasteryListResponseDTO,
  DueConceptReviewDTO,
  GenerateMonthlyReviewRequestDTO,
  ScheduleProposalResponse,
  ApplyScheduleProposalResponse,
  EvidenceTimelineResponse,
  GenerateWeeklyReviewRequestDTO,
  MilestoneProofSummaryDTO,
  RoadmapResponse,
  ScheduleChangeHistoryResponse,
  WeeklyReviewResponseDTO,
} from '../models/analytics.model';

export const ANALYTICS_API_URLS = {
  SUMMARY: API_ENDPOINTS.ANALYTICS.SUMMARY,
  WEEKLY: API_ENDPOINTS.ANALYTICS.WEEKLY,
  EVIDENCE_TIMELINE: '/api/v1/analytics/evidence-timeline',
  CONCEPT_MASTERIES: '/api/v1/account/concept-masteries',
  PROOFS: '/api/v1/evaluation/proofs',
  WEEKLY_REVIEWS: '/api/v1/evaluation/weekly-reviews',
  WEEKLY_REVIEWS_LATEST: API_ENDPOINTS.EVALUATION.WEEKLY_REVIEWS_LATEST,
  WEEKLY_REVIEWS_GENERATE: API_ENDPOINTS.EVALUATION.WEEKLY_REVIEWS_GENERATE,
  SCHEDULE_CHANGES: '/api/v1/planning/schedule-changes',
  DUE_CONCEPT_REVIEWS: API_ENDPOINTS.EVALUATION.DUE_CONCEPT_REVIEWS,
  MONTHLY_REVIEWS: '/api/v1/evaluation/monthly-reviews',
  MONTHLY_REVIEWS_GENERATE: '/api/v1/evaluation/monthly-reviews/generate-jobs',
} as const;

export function getLocalMondayDate(offsetWeeks = 0): string {
  const now = new Date();
  const day = now.getDay();
  const diffToMonday = day === 0 ? -6 : 1 - day;
  const monday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() + diffToMonday + offsetWeeks * 7
  );
  const y = monday.getFullYear();
  const m = String(monday.getMonth() + 1).padStart(2, '0');
  const d = String(monday.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function addDaysIso(dateIso: string, days: number): string {
  const [y, m, d] = dateIso.split('-').map(Number);
  const dt = new Date(y, (m || 1) - 1, (d || 1) + days);
  const ry = dt.getFullYear();
  const rm = String(dt.getMonth() + 1).padStart(2, '0');
  const rd = String(dt.getDate()).padStart(2, '0');
  return `${ry}-${rm}-${rd}`;
}

export function parseAnalyticsApiError(
  err: unknown,
  fallback = 'Không thể tải dữ liệu phân tích.'
): AnalyticsApiError {
  const normalized = normalizeApiError(err, fallback);
  return {
    code: normalized.code,
    status: normalized.status,
    message: normalized.message,
    isOffline: normalized.isOffline,
    correlationId: normalized.correlationId,
    retryAfterSeconds: normalized.retryAfterSeconds,
    isTimeout: normalized.isTimeout,
  };
}

@Injectable({
  providedIn: 'root',
})
export class AnalyticsService {
  private readonly http = inject(HttpClient);
  private readonly roadmapStore = inject(RoadmapStore);

  getSummary(roadmapId?: string | null): Observable<AnalyticsSummaryResponse> {
    let params = new HttpParams();
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }
    return this.http.get<AnalyticsSummaryResponse>(ANALYTICS_API_URLS.SUMMARY, {
      params,
      withCredentials: true,
    });
  }

  getWeekly(
    weekStart?: string | null,
    roadmapId?: string | null
  ): Observable<AnalyticsWeeklyResponse> {
    let params = new HttpParams();
    if (weekStart) {
      params = params.set('week_start', weekStart);
    }
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }
    return this.http.get<AnalyticsWeeklyResponse>(ANALYTICS_API_URLS.WEEKLY, {
      params,
      withCredentials: true,
    });
  }

  getEvidenceTimeline(options?: {
    roadmapId?: string | null;
    limit?: number;
    offset?: number;
  }): Observable<EvidenceTimelineResponse> {
    let params = new HttpParams()
      .set('limit', String(options?.limit ?? 20))
      .set('offset', String(options?.offset ?? 0));
    if (options?.roadmapId) {
      params = params.set('roadmap_id', options.roadmapId);
    }
    return this.http.get<EvidenceTimelineResponse>(ANALYTICS_API_URLS.EVIDENCE_TIMELINE, {
      params,
      withCredentials: true,
    });
  }

  getConceptMasteries(roadmapId?: string | null): Observable<ConceptMasteryListResponseDTO> {
    let params = new HttpParams();
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }
    return this.http.get<ConceptMasteryListResponseDTO>(ANALYTICS_API_URLS.CONCEPT_MASTERIES, {
      params,
      withCredentials: true,
    });
  }

  getMonthlyReviews(
    roadmapId?: string | null,
    limit = 24
  ): Observable<WeeklyReviewResponseDTO[]> {
    let params = new HttpParams().set('limit', String(limit));
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }
    return this.http.get<WeeklyReviewResponseDTO[]>(ANALYTICS_API_URLS.MONTHLY_REVIEWS, {
      params,
      withCredentials: true,
    });
  }

  generateMonthlyReview(payload: GenerateMonthlyReviewRequestDTO): Observable<WeeklyReviewResponseDTO> {
    return this.http.post<WeeklyReviewResponseDTO>(ANALYTICS_API_URLS.MONTHLY_REVIEWS_GENERATE, payload, {
      withCredentials: true,
    });
  }

  getDueConceptReviews(roadmapId?: string | null): Observable<DueConceptReviewDTO[]> {
    let params = new HttpParams().set('limit', '20');
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }
    return this.http.get<DueConceptReviewDTO[]>(ANALYTICS_API_URLS.DUE_CONCEPT_REVIEWS, {
      params,
      withCredentials: true,
    });
  }

  /** Spaced review -> deterministic REVISION_INSERT DRAFT (not applied). */
  proposeConceptRevision(roadmapId: string, conceptKey: string): Observable<ScheduleProposalResponse> {
    return this.http.post<ScheduleProposalResponse>(
      API_ENDPOINTS.ROADMAPS.REVISION_PROPOSALS(roadmapId),
      { concept_key: conceptKey },
      { withCredentials: true }
    );
  }

  applyProposal(roadmapId: string, proposalId: string): Observable<ApplyScheduleProposalResponse> {
    return this.http.post<ApplyScheduleProposalResponse>(
      API_ENDPOINTS.ROADMAPS.PROPOSAL_APPLY(roadmapId, proposalId),
      {},
      { withCredentials: true }
    );
  }

  getMilestoneProofs(options?: {
    roadmapId?: string | null;
    limit?: number;
  }): Observable<MilestoneProofSummaryDTO[]> {
    let params = new HttpParams().set('limit', String(options?.limit ?? 20));
    if (options?.roadmapId) {
      params = params.set('roadmap_id', options.roadmapId);
    }
    return this.http.get<MilestoneProofSummaryDTO[]>(ANALYTICS_API_URLS.PROOFS, {
      params,
      withCredentials: true,
    });
  }

  getWeeklyReviews(options?: {
    roadmapId?: string | null;
    limit?: number;
  }): Observable<WeeklyReviewResponseDTO[]> {
    let params = new HttpParams().set('limit', String(options?.limit ?? 12));
    if (options?.roadmapId) {
      params = params.set('roadmap_id', options.roadmapId);
    }
    return this.http.get<WeeklyReviewResponseDTO[]>(ANALYTICS_API_URLS.WEEKLY_REVIEWS, {
      params,
      withCredentials: true,
    });
  }

  getLatestWeeklyReview(roadmapId?: string | null): Observable<WeeklyReviewResponseDTO | null> {
    let params = new HttpParams();
    if (roadmapId) {
      params = params.set('roadmap_id', roadmapId);
    }
    return this.http
      .get<WeeklyReviewResponseDTO>(ANALYTICS_API_URLS.WEEKLY_REVIEWS_LATEST, {
        params,
        withCredentials: true,
      })
      .pipe(
        catchError((err: unknown) => {
          if (err instanceof HttpErrorResponse && err.status === 404) {
            return of(null);
          }
          return throwError(() => err);
        })
      );
  }

  generateWeeklyReview(
    payload: GenerateWeeklyReviewRequestDTO
  ): Observable<WeeklyReviewResponseDTO> {
    return this.http.post<WeeklyReviewResponseDTO>(
      ANALYTICS_API_URLS.WEEKLY_REVIEWS_GENERATE,
      payload,
      { withCredentials: true }
    );
  }

  getScheduleChanges(options?: {
    roadmapId?: string | null;
    limit?: number;
  }): Observable<ScheduleChangeHistoryResponse> {
    let params = new HttpParams().set('limit', String(options?.limit ?? 15));
    if (options?.roadmapId) {
      params = params.set('roadmap_id', options.roadmapId);
    }
    return this.http.get<ScheduleChangeHistoryResponse>(ANALYTICS_API_URLS.SCHEDULE_CHANGES, {
      params,
      withCredentials: true,
    });
  }

  loadRoadmaps(force = false): Observable<RoadmapResponse[]> {
    return this.roadmapStore.loadRoadmaps({ force });
  }
}

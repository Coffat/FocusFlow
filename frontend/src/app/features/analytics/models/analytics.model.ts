import { components } from '../../../core/api/schema';

export type AnalyticsSummaryResponse = components['schemas']['AnalyticsSummaryResponse'];
export type AnalyticsWeeklyResponse = components['schemas']['AnalyticsWeeklyResponse'];
export type AnalyticsDailyMetricResponse = components['schemas']['AnalyticsDailyMetricResponse'];
export type AnalyticsWeeklyCheckinSummaryResponse =
  components['schemas']['AnalyticsWeeklyCheckinSummaryResponse'];
export type EvidenceSessionItemResponse = components['schemas']['EvidenceSessionItemResponse'];
export type EvidenceTimelineResponse = components['schemas']['EvidenceTimelineResponse'];
export type ConceptMasteryItemDTO = components['schemas']['ConceptMasteryItemDTO'];
export type ConceptMasteryListResponseDTO = components['schemas']['ConceptMasteryListResponseDTO'];
export type MilestoneProofSummaryDTO = components['schemas']['MilestoneProofSummaryDTO'];
export type DueConceptReviewDTO = components['schemas']['DueConceptReviewDTO'];
export type GenerateMonthlyReviewRequestDTO = components['schemas']['GenerateMonthlyReviewRequestDTO'];
export type ScheduleProposalResponse = components['schemas']['ScheduleProposalResponse'];
export type ApplyScheduleProposalResponse = components['schemas']['ApplyScheduleProposalResponse'];
export type WeeklyReviewResponseDTO = components['schemas']['WeeklyReviewResponseDTO'];
export type GenerateWeeklyReviewRequestDTO =
  components['schemas']['GenerateWeeklyReviewRequestDTO'];
export type ScheduleChangeHistoryResponse = components['schemas']['ScheduleChangeHistoryResponse'];
export type ScheduleChangeLogItemResponse = components['schemas']['ScheduleChangeLogItemResponse'];
export type RoadmapResponse = components['schemas']['RoadmapResponse'];

export type AnalyticsTabId = 'overview' | 'mastery' | 'review';

export interface AnalyticsApiError {
  code: string | null;
  status: number;
  message: string;
  isOffline: boolean;
  correlationId?: string | null;
  retryAfterSeconds?: number | null;
  isTimeout?: boolean;
}

export interface WeeklyReflectionFormValue {
  best_win: string;
  biggest_blocker: string;
  next_week_commitment: string;
}

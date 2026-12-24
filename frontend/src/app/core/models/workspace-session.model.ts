export type SessionLifecycleState =
  | 'READY'
  | 'FOCUSING'
  | 'PAUSED'
  | 'BREAK'
  | 'COMPLETED';

export interface MilestoneContextSummary {
  roadmapId: string;
  milestoneId: string;
  milestoneTitle?: string | null;
  learningOutcomes: string[];
  completionCriteria: string | null;
}

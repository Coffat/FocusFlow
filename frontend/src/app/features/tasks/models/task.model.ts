import { components } from '../../../core/api/schema';

export type TaskResponse = components['schemas']['TaskResponse'];
export type CreateTaskRequest = components['schemas']['CreateTaskRequest'];
export type UpdateTaskRequest = components['schemas']['UpdateTaskRequest'];
export type CompleteTaskRequest = components['schemas']['CompleteTaskRequest'];
export type ReopenTaskRequest = components['schemas']['ReopenTaskRequest'];
export type RescheduleTaskRequest = components['schemas']['RescheduleTaskRequest'];
export type TaskDependencyResponse = components['schemas']['TaskDependencyResponse'];
export type AddTaskDependencyRequest = components['schemas']['AddTaskDependencyRequest'];
export type RoadmapResponse = components['schemas']['RoadmapResponse'];
export type RoadmapDetailResponse = components['schemas']['RoadmapDetailResponse'];
export type MilestoneResponse = components['schemas']['MilestoneResponse'];
export type MicroStep = components['schemas']['MicroStepSchema'];
export type MicroStepSuggestion = components['schemas']['MicroStepSuggestionResponse'];
export type SplitTaskResponse = components['schemas']['SplitTaskResponse'];
export type StartSessionRequest = components['schemas']['StartSessionRequest'];
export type StudySessionResponse = components['schemas']['StudySessionResponse'];

export type TaskFilterTab =
  | 'all'
  | 'overdue'
  | 'stalled'
  | 'blocked'
  | 'backlog'
  | 'scheduled'
  | 'completed';

export type TaskTabCounts = Record<TaskFilterTab, number>;

export interface TaskListQuery {
  roadmap_id?: string | null;
  milestone_id?: string | null;
  status?: string | null;
  overdue_only?: boolean;
  stalled_only?: boolean;
  blocked_only?: boolean;
  search?: string | null;
  limit?: number | null;
  offset?: number | null;
}

export interface TaskListResult {
  items: TaskResponse[];
  totalCount: number;
}

export interface TaskApiError {
  code: string | null;
  message: string;
  details?: Record<string, unknown> | null;
  correlationId?: string | null;
  isOffline: boolean;
  status?: number;
  retryAfterSeconds?: number | null;
  isTimeout?: boolean;
}

export interface TaskResourceView {
  label: string;
  url: string | null;
}

export interface RoadmapRescheduleBudget {
  roadmapId: string;
  roadmapTitle: string;
  weeklyBudget: number;
  weeklyUsed: number;
  weeklyRemaining: number;
  budgetPct: number;
}

export interface ResolvedPredecessorTask {
  id: string;
  title: string;
  status: string;
  isCompleted: boolean;
  isKnown: boolean;
  task: TaskResponse | null;
}

export function isTaskStalled(task: TaskResponse): boolean {
  return Boolean(task.is_stalled) || (task.reschedule_count ?? 0) >= 3;
}

export const MICRO_STEP_MIN_COUNT = 2;
export const MICRO_STEP_MAX_COUNT = 3;
export const MICRO_STEP_MIN_MINUTES = 15;
export const MICRO_STEP_MAX_MINUTES = 30;

/** Long tasks, or stalled ones that still have room for two steps (UC-EXEC-06). */
export function canSplitTask(task: TaskResponse): boolean {
  if (task.status !== 'TODO') return false;
  return (
    task.estimated_minutes >= 60 ||
    (isTaskStalled(task) && task.estimated_minutes >= MICRO_STEP_MIN_COUNT * MICRO_STEP_MIN_MINUTES)
  );
}

export function extractTaskResources(task: TaskResponse): TaskResourceView[] {
  const rawList: readonly unknown[] = task.learning_resources ?? [];
  return rawList
    .map((item, idx) => {
      if (typeof item === 'string') {
        const trimmed = item.trim();
        return {
          label: trimmed || `Tài liệu #${idx + 1}`,
          url: trimmed.startsWith('http://') || trimmed.startsWith('https://') ? trimmed : null,
        };
      }
      if (item && typeof item === 'object') {
        const obj = item as Record<string, unknown>;
        const title =
          (typeof obj['title'] === 'string' && obj['title'].trim()) ||
          (typeof obj['name'] === 'string' && obj['name'].trim()) ||
          (typeof obj['url'] === 'string' && obj['url'].trim()) ||
          `Tài liệu #${idx + 1}`;
        const url =
          typeof obj['url'] === 'string' &&
          (obj['url'].startsWith('http://') || obj['url'].startsWith('https://'))
            ? obj['url']
            : null;
        return { label: title, url };
      }
      return null;
    })
    .filter((entry): entry is TaskResourceView => entry !== null);
}

export function formatTaskSchedule(task: TaskResponse): string {
  if (!task.scheduled_date) {
    return 'Chưa xếp lịch';
  }
  const dateParts = task.scheduled_date.split('-');
  const formattedDate =
    dateParts.length === 3 ? `${dateParts[2]}/${dateParts[1]}/${dateParts[0]}` : task.scheduled_date;

  if (task.scheduled_start && task.scheduled_end) {
    const start = new Date(task.scheduled_start);
    const end = new Date(task.scheduled_end);
    if (!Number.isNaN(start.getTime()) && !Number.isNaN(end.getTime())) {
      const fmt = (d: Date) =>
        d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', hour12: false });
      return `${formattedDate} · ${fmt(start)}–${fmt(end)}`;
    }
  }
  return formattedDate;
}

export function toLocalIsoDateTime(dateStr: string, timeStr: string): string | null {
  if (!dateStr || !timeStr) {
    return null;
  }
  const candidate = new Date(`${dateStr}T${timeStr}:00`);
  if (Number.isNaN(candidate.getTime())) {
    return null;
  }
  return candidate.toISOString();
}

export function formatTimeInputFromIso(iso: string | null | undefined, fallback: string): string {
  if (!iso) {
    return fallback;
  }
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return fallback;
  }
  const hh = String(parsed.getHours()).padStart(2, '0');
  const mm = String(parsed.getMinutes()).padStart(2, '0');
  return `${hh}:${mm}`;
}

import type { components } from '../../../core/api/schema';
import { formatLocalDateTime } from '../../../shared/utils/date-time';

export { formatLocalDateTime };

export type ProveQuestionFeedback = components['schemas']['ProveQuestionFeedbackDTO'];
type ScheduleProposalResponse = components['schemas']['ScheduleProposalResponse'];

const MISTAKE_LABELS: Record<string, string> = {
  MISSING_FOUNDATION: 'Hổng kiến thức nền tảng',
  CONCEPT_MISCONCEPTION: 'Hiểu sai bản chất',
  PROCESS_ERROR: 'Sai quy trình áp dụng',
  LACK_OF_PRACTICE: 'Thiếu luyện tập',
};

const ROLE_LABELS: Record<string, string> = {
  CONCEPTUAL: 'Hiểu bản chất',
  EXAMPLE: 'Ví dụ & lỗi sai',
  APPLICATION: 'Vận dụng',
};

/** Server-side minimum for an answer to be graded (shorter answers score 0). */
export const PROVE_MIN_ANSWER_CHARS = 15;

const BLOCK_MESSAGES: Record<string, string> = {
  MILESTONE_HAS_NO_TASKS: 'Cột mốc chưa có nhiệm vụ nào trong lịch học để kiểm chứng.',
  MILESTONE_TASKS_INCOMPLETE:
    'Hãy hoàn thành tất cả nhiệm vụ của cột mốc (kể cả buổi ôn tập bù) trước khi làm Prove Mode.',
  ALREADY_PROVEN: 'Cột mốc này đã được kiểm chứng đạt.',
  PROVE_COOLDOWN_ACTIVE: 'Bạn cần ôn tập trước khi thử lại.',
};

export function mistakeLabel(code: string | null | undefined): string {
  return code ? (MISTAKE_LABELS[code] ?? code) : '';
}

export function roleLabel(role: string | null | undefined): string {
  return role ? (ROLE_LABELS[role] ?? role) : '';
}

/** True while the retake cooldown is active, judged from the absolute timestamp (no ticks). */
export function isRetakeLocked(nextAttemptAllowedAt: string | null | undefined, nowMs: number): boolean {
  if (!nextAttemptAllowedAt) return false;
  const until = Date.parse(nextAttemptAllowedAt);
  return Number.isFinite(until) && until > nowMs;
}

export function describeProveBlock(
  code: string | undefined,
  details: { retry_at?: string | null; incomplete_task_titles?: readonly string[] } | undefined,
): string | null {
  if (!code || !(code in BLOCK_MESSAGES)) return null;
  let message = BLOCK_MESSAGES[code];
  if (code === 'PROVE_COOLDOWN_ACTIVE' && details?.retry_at) {
    message += ` Mở lại lúc ${formatLocalDateTime(details.retry_at)}.`;
  }
  const titles = details?.incomplete_task_titles ?? [];
  if (code === 'MILESTONE_TASKS_INCOMPLETE' && titles.length > 0) {
    message += ` Còn lại: ${titles.slice(0, 3).join(', ')}${titles.length > 3 ? '…' : ''}.`;
  }
  return message;
}

export interface RevisionSlotView {
  readonly proposalId: string;
  readonly title: string;
  readonly startIso: string;
  readonly endIso: string;
  readonly durationMinutes: number;
}

/** Extracts the single REVISION block of a REVISION_INSERT draft for display. */
export function toRevisionSlotView(proposal: ScheduleProposalResponse): RevisionSlotView | null {
  const block = proposal.schedule_blocks?.[0];
  if (!block) return null;
  const task = proposal.tasks?.[0] as Record<string, unknown> | undefined;
  const title = typeof task?.['title'] === 'string' ? (task['title'] as string) : 'Ôn tập bù';
  return {
    proposalId: proposal.id,
    title,
    startIso: block.scheduled_start,
    endIso: block.scheduled_end,
    durationMinutes: block.scheduled_duration_minutes,
  };
}

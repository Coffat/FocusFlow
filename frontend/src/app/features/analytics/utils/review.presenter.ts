/** Pure view helpers for Weekly / Monthly SRL reviews (action items, follow-up, insights). */

export interface ReviewActionItem {
  readonly id: string;
  readonly text: string;
  readonly metric_key?: string | null;
  readonly target_value?: number | null;
  readonly comparator?: string | null;
}

export interface ReviewFollowup {
  readonly id: string;
  readonly text: string;
  readonly status: string;
  readonly metric_key?: string | null;
  readonly target_value?: number | null;
  readonly actual_value?: number | null;
}

const METRIC_LABELS: Record<string, string> = {
  completed_minutes: 'phút học',
  completed_sessions_count: 'phiên học',
  completed_tasks_count: 'nhiệm vụ hoàn thành',
  adherence_rate_pct: '% tuân thủ kế hoạch',
  overdue_tasks_count: 'nhiệm vụ quá hạn',
  revision_tasks_completed_count: 'buổi ôn tập bù',
  proofs_passed_count: 'bài kiểm tra đạt',
};

const FOLLOWUP: Record<string, { label: string; tone: 'success' | 'warn' | 'neutral' }> = {
  AUTO_MET: { label: 'Đạt (đo tự động)', tone: 'success' },
  DONE: { label: 'Đã làm', tone: 'success' },
  AUTO_MISSED: { label: 'Chưa đạt', tone: 'warn' },
  NOT_DONE: { label: 'Chưa làm', tone: 'warn' },
  UNREPORTED: { label: 'Chưa đánh dấu', tone: 'neutral' },
};

const TREND: Record<string, string> = {
  UP: 'Thời lượng học tăng',
  DOWN: 'Thời lượng học giảm',
  FLAT: 'Thời lượng học ổn định',
  UNKNOWN: 'Chưa đủ dữ liệu so sánh',
};

const BOTTLENECK: Record<string, string> = {
  NO_PRACTICE: 'Chưa có phiên học',
  OVERDUE: 'Nhiệm vụ quá hạn',
  LOW_ADHERENCE: 'Bám kế hoạch thấp',
  PENDING_REMEDIATION: 'Chưa hoàn thành buổi ôn tập bù',
  LOW_MASTERY: 'Mức thành thạo thấp',
  NONE: 'Không có nút thắt lớn',
};

function asRecordArray(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value)
    ? value.filter((v): v is Record<string, unknown> => typeof v === 'object' && v !== null)
    : [];
}

export function parseActionItems(value: unknown): ReviewActionItem[] {
  return asRecordArray(value)
    .filter((v) => typeof v['text'] === 'string' && (v['text'] as string).trim().length > 0)
    .map((v, idx) => ({
      id: typeof v['id'] === 'string' ? (v['id'] as string) : `a_${idx}`,
      text: v['text'] as string,
      metric_key: typeof v['metric_key'] === 'string' ? (v['metric_key'] as string) : null,
      target_value: typeof v['target_value'] === 'number' ? (v['target_value'] as number) : null,
      comparator: typeof v['comparator'] === 'string' ? (v['comparator'] as string) : null,
    }));
}

export function parseFollowup(value: unknown): ReviewFollowup[] {
  return asRecordArray(value).map((v, idx) => ({
    id: typeof v['id'] === 'string' ? (v['id'] as string) : `f_${idx}`,
    text: typeof v['text'] === 'string' ? (v['text'] as string) : '',
    status: typeof v['status'] === 'string' ? (v['status'] as string) : 'UNREPORTED',
    metric_key: typeof v['metric_key'] === 'string' ? (v['metric_key'] as string) : null,
    target_value: typeof v['target_value'] === 'number' ? (v['target_value'] as number) : null,
    actual_value: typeof v['actual_value'] === 'number' ? (v['actual_value'] as number) : null,
  }));
}

/** "Mục tiêu: ≤ 0 nhiệm vụ quá hạn" for measurable items; null for self-reported ones. */
export function describeTarget(item: ReviewActionItem): string | null {
  if (!item.metric_key || item.target_value === null || item.target_value === undefined) return null;
  const sign = item.comparator === '<=' ? '≤' : '≥';
  return `Mục tiêu: ${sign} ${item.target_value} ${METRIC_LABELS[item.metric_key] ?? item.metric_key}`;
}

export function followupLabel(status: string): string {
  return FOLLOWUP[status]?.label ?? status;
}

export function followupTone(status: string): 'success' | 'warn' | 'neutral' {
  return FOLLOWUP[status]?.tone ?? 'neutral';
}

export function trendLabel(trend: unknown): string {
  return typeof trend === 'string' ? (TREND[trend] ?? trend) : '';
}

export function bottleneckLabel(code: unknown): string {
  return typeof code === 'string' ? (BOTTLENECK[code] ?? code) : '';
}

/** Last period's commitments the system cannot measure: the learner ticks these. */
export function selfReportItems(previousActionItems: unknown): ReviewActionItem[] {
  return parseActionItems(previousActionItems).filter((item) => !item.metric_key);
}

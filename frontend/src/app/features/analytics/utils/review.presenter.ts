/** Pure view helpers for Weekly / Monthly SRL reviews (action items, follow-up, insights, dates). */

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

export interface ReviewInsightsSummary {
  readonly trend: string | null;
  readonly mainBottleneck: string | null;
}

export type TrendTone = 'up' | 'down' | 'flat' | 'unknown';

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

function readItemText(record: Record<string, unknown>): string {
  const primary = typeof record['text'] === 'string' ? record['text'].trim() : '';
  if (primary.length > 0) return primary;
  const fallback = typeof record['title'] === 'string' ? record['title'].trim() : '';
  return fallback;
}

export function parseActionItems(value: unknown): ReviewActionItem[] {
  return asRecordArray(value)
    .map((v, idx) => ({
      id: typeof v['id'] === 'string' && v['id'].trim().length > 0 ? v['id'] : `a_${idx}`,
      text: readItemText(v),
      metric_key: typeof v['metric_key'] === 'string' ? v['metric_key'] : null,
      target_value: typeof v['target_value'] === 'number' ? v['target_value'] : null,
      comparator: typeof v['comparator'] === 'string' ? v['comparator'] : null,
    }))
    .filter((item) => item.text.length > 0);
}

export function parseFollowup(value: unknown): ReviewFollowup[] {
  return asRecordArray(value)
    .map((v, idx) => ({
      id: typeof v['id'] === 'string' && v['id'].trim().length > 0 ? v['id'] : `f_${idx}`,
      text: readItemText(v),
      status: typeof v['status'] === 'string' ? v['status'] : 'UNREPORTED',
      metric_key: typeof v['metric_key'] === 'string' ? v['metric_key'] : null,
      target_value: typeof v['target_value'] === 'number' ? v['target_value'] : null,
      actual_value: typeof v['actual_value'] === 'number' ? v['actual_value'] : null,
    }))
    .filter((item) => item.text.length > 0);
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

export function trendTone(trend: unknown): TrendTone {
  switch (trend) {
    case 'UP':
      return 'up';
    case 'DOWN':
      return 'down';
    case 'FLAT':
      return 'flat';
    default:
      return 'unknown';
  }
}

export function trendIconName(trend: unknown): string {
  switch (trend) {
    case 'UP':
      return 'trending-up';
    case 'DOWN':
      return 'trending-down';
    default:
      return 'minus';
  }
}

export function bottleneckLabel(code: unknown): string {
  return typeof code === 'string' ? (BOTTLENECK[code] ?? code) : '';
}

/** Last period's commitments the system cannot measure: the learner ticks these. */
export function selfReportItems(previousActionItems: unknown): ReviewActionItem[] {
  return parseActionItems(previousActionItems).filter((item) => !item.metric_key);
}

export function readSummaryNumber(
  qs: Record<string, unknown> | null | undefined,
  key: string
): number | null {
  if (!qs) return null;
  const value = qs[key];
  if (typeof value === 'number' && !Number.isNaN(value)) {
    return value;
  }
  if (typeof value === 'string' && value.trim() !== '') {
    const parsed = Number(value);
    return Number.isNaN(parsed) ? null : parsed;
  }
  return null;
}

export function readSummaryInsights(
  qs: Record<string, unknown> | null | undefined
): ReviewInsightsSummary {
  const insights = qs?.['insights'];
  if (typeof insights !== 'object' || insights === null) {
    return { trend: null, mainBottleneck: null };
  }
  const record = insights as Record<string, unknown>;
  const trend = typeof record['trend'] === 'string' ? record['trend'] : null;
  const mainBottleneck =
    typeof record['main_bottleneck'] === 'string' ? record['main_bottleneck'] : null;
  return { trend, mainBottleneck };
}

export function formatCompactNumber(val: number): string {
  return Number.isInteger(val) ? String(val) : val.toFixed(1);
}

export function formatMinutesAsHours(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined || Number.isNaN(minutes)) return '—';
  if (minutes === 0) return '0 giờ';
  if (minutes < 60) return `${Math.round(minutes)} phút`;
  const hours = minutes / 60;
  return `${formatCompactNumber(Number(hours.toFixed(1)))} giờ`;
}

export function formatViDate(iso: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso.trim());
  return match ? `${match[3]}/${match[2]}/${match[1]}` : iso;
}

/** Formats a period range as "dd/MM – dd/MM/yyyy" (or includes start year if cross-year). */
export function formatDateRange(startIso: string, endIso: string): string {
  const startMatch = /^(\d{4})-(\d{2})-(\d{2})/.exec(startIso.trim());
  const endMatch = /^(\d{4})-(\d{2})-(\d{2})/.exec(endIso.trim());
  if (!startMatch || !endMatch) {
    return `${formatViDate(startIso)} – ${formatViDate(endIso)}`;
  }
  if (startMatch[1] === endMatch[1]) {
    return `${startMatch[3]}/${startMatch[2]} – ${endMatch[3]}/${endMatch[2]}/${endMatch[1]}`;
  }
  return `${startMatch[3]}/${startMatch[2]}/${startMatch[1]} – ${endMatch[3]}/${endMatch[2]}/${endMatch[1]}`;
}

export function formatMonthYear(year: number, month: number): string {
  const paddedMonth = String(month).padStart(2, '0');
  return `Tháng ${paddedMonth}/${year}`;
}

export function formatMonthLabel(periodStartIso: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(periodStartIso.trim());
  if (!match) return periodStartIso;
  return `Tháng ${match[2]}/${match[1]}`;
}

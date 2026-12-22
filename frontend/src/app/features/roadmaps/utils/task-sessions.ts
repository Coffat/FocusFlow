import type { components } from '../../../core/api/schema';
import type { ProposedTaskItemSchema } from '../models/roadmap.model';

type ProposedScheduleBlock = components['schemas']['ProposedScheduleBlockSchema'];

export interface TaskSessionSlot {
  /** YYYY-MM-DD, null when the task has no date yet. */
  readonly date: string | null;
  /** "20:40 – 21:30" */
  readonly timeLabel: string;
  readonly minutes: number;
}

const WEEKDAY_SHORT = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'] as const;

function timeOf(raw: string | null | undefined): string | null {
  return raw?.trim().match(/(?:^|T)(\d{2}:\d{2})/)?.[1] ?? null;
}

function dateOf(raw: string | null | undefined): string | null {
  return raw?.trim().match(/^(\d{4}-\d{2}-\d{2})T/)?.[1] ?? null;
}

/**
 * "19:00 – 20:00". When the end is not later on the same day (the envelope of a split task, or a
 * session past midnight), only the start is meaningful, so it reads "từ 20:40".
 */
export function formatSessionRange(
  start: string | null | undefined,
  end: string | null | undefined,
): string | null {
  const from = timeOf(start);
  const to = timeOf(end);
  if (!from || !to) return from ?? to;
  const startDate = dateOf(start);
  const endDate = dateOf(end);
  const crossesDays = startDate !== null && endDate !== null && startDate !== endDate;
  return crossesDays || to <= from ? `từ ${from}` : `${from} – ${to}`;
}

/**
 * Study sessions of a proposed task. A task may be split over several blocks, while its own
 * scheduled_start/scheduled_end only span the first start to the last end. Blocks are used only while
 * they still describe the task; after a manual edit the task itself is the source.
 */
export function resolveTaskSessions(
  task: ProposedTaskItemSchema,
  blocks: readonly ProposedScheduleBlock[] | null | undefined,
): TaskSessionSlot[] {
  const own = (blocks ?? [])
    .filter(block => block.task_id === task.task_id)
    .sort((a, b) => a.sequence_in_task - b.sequence_in_task);
  const first = own.at(0);
  const last = own.at(-1);
  const minutes = Number(task.estimated_minutes) || 0;
  if (
    first &&
    last &&
    first.block_date === task.scheduled_date &&
    timeOf(first.scheduled_start) === timeOf(task.scheduled_start) &&
    timeOf(last.scheduled_end) === timeOf(task.scheduled_end) &&
    own.reduce((sum, block) => sum + block.scheduled_duration_minutes, 0) === minutes
  ) {
    return own.map(block => ({
      date: block.block_date,
      timeLabel: formatSessionRange(block.scheduled_start, block.scheduled_end) ?? '',
      minutes: block.scheduled_duration_minutes,
    }));
  }
  return [
    {
      date: task.scheduled_date?.trim() || null,
      timeLabel:
        formatSessionRange(task.scheduled_start || '19:00', task.scheduled_end || '20:00') ?? '',
      minutes,
    },
  ];
}

/** "T5 24/12, 20:40 – 21:30 · T6 25/12, 19:45 – 20:35" */
export function formatSplitSessions(sessions: readonly TaskSessionSlot[]): string {
  return sessions
    .map(session => {
      if (!session.date) return session.timeLabel;
      const [year, month, day] = session.date.split('-').map(Number);
      const weekday = WEEKDAY_SHORT[new Date(Date.UTC(year, month - 1, day)).getUTCDay()];
      const pad = (n: number) => String(n).padStart(2, '0');
      return `${weekday} ${pad(day)}/${pad(month)}, ${session.timeLabel}`;
    })
    .join(' · ');
}

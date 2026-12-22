import { ReopenWeeklySchedule } from '../../../core/services/task-reopen-schedule.service';

export interface ReopenSuggestion {
  date: string;
  start: string;
  end: string;
  startIso: string;
  endIso: string;
}

export function dateInZone(instant: Date, timeZone: string): string {
  const p = zonedParts(instant, timeZone);
  return `${p['year']}-${String(p['month']).padStart(2, '0')}-${String(p['day']).padStart(2, '0')}`;
}

function zonedParts(instant: Date, timeZone: string): Record<string, number> {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(instant);
  return Object.fromEntries(parts.filter(p => p.type !== 'literal').map(p => [p.type, Number(p.value)]));
}

function zonedDateTime(date: string, time: string, timeZone: string): Date {
  const [year, month, day] = date.split('-').map(Number);
  const [hour, minute] = time.split(':').map(Number);
  const wall = Date.UTC(year, month - 1, day, hour, minute);
  let guess = wall;
  for (let i = 0; i < 3; i++) {
    const p = zonedParts(new Date(guess), timeZone);
    const observed = Date.UTC(p['year'], p['month'] - 1, p['day'], p['hour'], p['minute']);
    guess += wall - observed;
  }
  return new Date(guess);
}

export function suggestReopenSlots(
  weeks: ReopenWeeklySchedule[], durationMinutes: number, timeZone: string, now = new Date()
): ReopenSuggestion[] {
  const today = dateInZone(now, timeZone);
  const suggestions: ReopenSuggestion[] = [];
  for (const week of weeks) {
    if (week.availability_mode !== 'MODE_B') continue;
    for (const window of week.availability_windows ?? []) {
      if (window.slot_type !== 'ALLOWED' || window.end_day_offset !== 0) continue;
      for (let day = 0; day < 7; day++) {
        const date = new Date(`${week.week_start}T00:00:00Z`);
        date.setUTCDate(date.getUTCDate() + day);
        const key = date.toISOString().slice(0, 10);
        if (key < today || (date.getUTCDay() + 6) % 7 !== window.day_of_week) continue;
        const windowStart = zonedDateTime(key, window.start_time, timeZone);
        const windowEnd = zonedDateTime(key, window.end_time, timeZone);
        const occupied = [
          ...(week.items ?? []).filter(item => item.block_status !== 'CANCELLED')
            .map(item => [new Date(item.start_time).getTime(), new Date(item.end_time).getTime()]),
          ...(week.external_busy_blocks ?? [])
            .map(item => [new Date(item.start_at).getTime(), new Date(item.end_at).getTime()]),
        ];
        for (let start = windowStart.getTime(); start + durationMinutes * 60000 <= windowEnd.getTime(); start += 15 * 60000) {
          const end = start + durationMinutes * 60000;
          if (start <= now.getTime() + 30 * 60000) continue;
          if (occupied.some(([busyStart, busyEnd]) => start < busyEnd && end > busyStart)) continue;
          const fmt = (value: number) => new Intl.DateTimeFormat('en-GB', {
            timeZone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
          }).format(new Date(value));
          suggestions.push({ date: key, start: fmt(start), end: fmt(end),
            startIso: new Date(start).toISOString(), endIso: new Date(end).toISOString() });
          break;
        }
      }
    }
  }
  return suggestions.sort((a, b) => a.startIso.localeCompare(b.startIso)).slice(0, 3);
}

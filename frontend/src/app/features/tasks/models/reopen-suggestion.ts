import { ReopenWeeklySchedule } from '../../../core/services/task-reopen-schedule.service';

export interface ReopenSuggestion {
  date: string;
  start: string;
  end: string;
  startIso: string;
  endIso: string;
  reason: string;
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

export function zonedDateTime(date: string, time: string, timeZone: string): Date {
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
  weeks: ReopenWeeklySchedule[], durationMinutes: number, timeZone: string, now = new Date(),
  options: { peaks?: string[]; priority?: boolean; movingId?: string; originalStart?: string | null } = {}
): ReopenSuggestion[] {
  const today = dateInZone(now, timeZone);
  const minute = 60_000;
  const duration = durationMinutes * minute;
  const earliest = (Math.floor(now.getTime() / minute) + 31) * minute;
  const occupied: [number, number][] = [];
  const used = new Map<string, number>();
  for (const week of weeks) {
    for (const item of week.items ?? []) {
      if (item.block_status === 'CANCELLED' || (options.movingId && item.task_id === options.movingId)) continue;
      occupied.push([Date.parse(item.start_time), Date.parse(item.end_time)]);
      used.set(item.block_date, (used.get(item.block_date) ?? 0) + item.scheduled_duration_minutes);
    }
    for (const busy of week.external_busy_blocks ?? []) {
      occupied.push([Date.parse(busy.start_at), Date.parse(busy.end_at)]);
    }
  }
  occupied.sort(([a], [b]) => a - b);

  const fmt = new Intl.DateTimeFormat('en-GB', {
    timeZone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  });
  const suggestions = new Map<number, ReopenSuggestion & { score: number }>();
  const periods = ['NIGHT', 'MORNING', 'AFTERNOON', 'EVENING', 'NIGHT'];
  const hours = [0, 5, 12, 18, 23];
  const peaks = options.peaks ?? [];
  const original = options.originalStart ? Date.parse(options.originalStart) : null;
  const horizon = weeks.at(-1)?.week_end ?? today;
  for (const week of weeks) {
    const mode = week.availability_mode;
    if (mode !== 'MODE_A' && mode !== 'MODE_B') continue;
    const first = new Date(`${week.week_start}T00:00:00Z`);
    const firstDay = (first.getUTCDay() + 6) % 7;
    for (const window of week.availability_windows ?? []) {
      if (window.slot_type !== (mode === 'MODE_A' ? 'ALLOWED' : 'FIXED')) continue;
      const day = new Date(first);
      day.setUTCDate(day.getUTCDate() + (window.day_of_week - firstDay + 7) % 7);
      const date = day.toISOString().slice(0, 10);
      if (date < today) continue;
      if (mode === 'MODE_A') {
        const limit = week.daily_capacity_by_day?.[window.day_name] ?? week.daily_capacity_minutes;
        if (limit == null || (used.get(date) ?? 0) + durationMinutes > limit) continue;
      }

      day.setUTCDate(day.getUTCDate() + (window.end_day_offset ?? 0));
      const endDate = day.toISOString().slice(0, 10);
      const windowEnd = zonedDateTime(endDate, window.end_time, timeZone).getTime();
      const firstStart = Math.max(earliest, zonedDateTime(date, window.start_time, timeZone).getTime());
      const starts = new Set([firstStart]);
      if (original !== null && original >= firstStart) starts.add(original + 15 * minute);
      for (const [i, period] of periods.entries()) {
        if (!peaks.includes(period)) continue;
        const boundary = zonedDateTime(date, hours[i] + ':00', timeZone).getTime();
        if (boundary > firstStart && boundary + duration <= windowEnd) starts.add(boundary);
      }
      let best: (ReopenSuggestion & { score: number }) | undefined;
      for (let start of starts) {
        // Skip occupied intervals without rounding away usable gaps.
        for (const [from, to] of occupied) {
          if (from >= start + duration) break;
          if (to > start) start = Math.ceil(to / minute) * minute;
        }
        if (start === original) continue;
        const end = start + duration;
        if (end > windowEnd || dateInZone(new Date(start), timeZone) !== date) continue;
        if (dateInZone(new Date(end - 1), timeZone) > horizon) continue;
        const clock = fmt.format(start);
        const hour = Number(clock.slice(0, 2));
        const period = periods[hours.filter(h => h <= hour).length - 1];
        const rank = peaks.indexOf(period);
        const energy = window.energy_level === 'HIGH' ? 1 : window.energy_level === 'LOW' ? -1 : 0;
        const score = energy * (options.priority ? 4 : 1) + (rank < 0 ? 0 : Math.max(0, 2 - rank));
        if (best && best.score >= score) continue;
        const reason = energy > 0 && options.priority ? 'Năng lượng cao cho bài ưu tiên'
          : rank >= 0 ? 'Trùng buổi bạn thường học' : energy > 0 ? 'Năng lượng cao' : 'Còn đủ giờ trống';
        best = { date, start: clock, end: fmt.format(end), reason, score,
          startIso: new Date(start).toISOString(), endIso: new Date(end).toISOString() };
      }
      if (best) suggestions.set(Date.parse(best.startIso), best);
    }
  }
  return [...suggestions.values()].sort((a, b) =>
    a.date.localeCompare(b.date) || b.score - a.score || a.startIso.localeCompare(b.startIso)
  ).slice(0, 3);
}

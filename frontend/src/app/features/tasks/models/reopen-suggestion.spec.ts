import { describe, expect, it } from 'vitest';
import { ReopenWeeklySchedule } from '../../../core/services/task-reopen-schedule.service';
import { suggestReopenSlots } from './reopen-suggestion';

describe('suggestReopenSlots', () => {
  it('uses learner timezone and excludes occupied and external busy intervals', () => {
    const week: ReopenWeeklySchedule = {
      week_start: '2026-12-21', week_end: '2026-12-27', availability_mode: 'MODE_B',
      availability_windows: [{ day_of_week: 0, day_name: 'monday', start_time: '19:00:00',
        end_time: '21:00:00', energy_level: 'HIGH', end_day_offset: 0, slot_type: 'FIXED' }],
      items: [{ block_id: 'b', roadmap_id: 'r', roadmap_title: 'R', roadmap_status: 'ACTIVE',
        official_schedule_id: 's', task_id: 'other', sequence_in_task: 0, block_type: 'TASK',
        block_date: '2026-12-21', start_time: '2026-12-21T12:00:00Z',
        end_time: '2026-12-21T12:45:00Z', scheduled_duration_minutes: 45,
        block_status: 'PLANNED', sync_status: 'SYNCED', is_protected: false }],
      external_busy_blocks: [{ start_at: '2026-12-21T12:45:00Z',
        end_at: '2026-12-21T13:00:00Z', summary: 'Busy', source: 'GOOGLE_CALENDAR' }],
    };
    const result = suggestReopenSlots([week], 45, 'Asia/Ho_Chi_Minh', new Date('2026-12-21T01:00:00Z'));
    expect(result).toHaveLength(1);
    const quotaWeek = { ...week, availability_mode: 'MODE_A', daily_capacity_by_day: { monday: 89 },
      availability_windows: week.availability_windows?.map(w => ({ ...w, slot_type: 'ALLOWED' })) };
    expect(suggestReopenSlots([quotaWeek], 45, 'Asia/Ho_Chi_Minh',
      new Date('2026-12-21T01:00:00Z'))).toEqual([]);
    const moving = suggestReopenSlots([quotaWeek], 45, 'Asia/Ho_Chi_Minh',
      new Date('2026-12-21T01:00:00Z'), { movingId: 'other', originalStart: '2026-12-21T12:00:00Z' });
    expect(moving[0].start).toBe('20:00');
    expect(result[0].start).toBe('20:00');
    expect(result[0].startIso).toBe('2026-12-21T13:00:00.000Z');
  });

  it('does not invent a clock slot for daily capacity mode', () => {
    const week: ReopenWeeklySchedule = { week_start: '2026-12-21', week_end: '2026-12-27',
      availability_mode: 'MODE_A', daily_capacity_minutes: 120 };
    expect(suggestReopenSlots([week], 45, 'Asia/Ho_Chi_Minh', new Date('2026-12-21T01:00:00Z'))).toEqual([]);
  });
});

describe('reopening with weekly API data', () => {
  const now = new Date('2026-12-22T03:00:00Z');
  const zone = 'Asia/Ho_Chi_Minh';
  const window = { day_of_week: 1, day_name: 'tuesday', start_time: '19:00:00',
    end_time: '21:30:00', energy_level: 'MEDIUM', end_day_offset: 0, slot_type: 'ALLOWED' };
  const week: ReopenWeeklySchedule = {
    week_start: '2026-12-22', week_end: '2026-12-28', availability_mode: 'MODE_A',
    daily_capacity_by_day: { tuesday: 150 }, availability_windows: [window],
  };

  it('uses actual allowed hours and fits immediately after a non-quarter-hour event', () => {
    const busy = { start_at: '2026-12-22T12:00:00Z', end_at: '2026-12-22T13:27:00Z',
      summary: 'Busy', source: 'GOOGLE_CALENDAR' };
    expect(suggestReopenSlots([{ ...week, external_busy_blocks: [busy] }], 60, zone, now))
      .toMatchObject([{ date: '2026-12-22', start: '20:27', end: '21:27' }]);
  });

  it('respects the specific day quota even when the window is longer', () => {
    expect(suggestReopenSlots([{ ...week, daily_capacity_by_day: { tuesday: 45 },
      daily_capacity_minutes: 150 }], 60, zone, now)).toEqual([]);
  });

  it('supports a fixed window ending tomorrow and checks busy time across weeks', () => {
    const night = { ...week, availability_mode: 'MODE_B', availability_windows: [
      { ...window, day_of_week: 0, day_name: 'monday', slot_type: 'FIXED',
        start_time: '23:30:00', end_time: '00:30:00', end_day_offset: 1 }] };
    expect(suggestReopenSlots([night], 60, zone, now)).toEqual([]);
    const followingWeek = { ...week, week_start: '2026-12-29', week_end: '2027-01-04',
      availability_windows: [] };
    expect(suggestReopenSlots([night, followingWeek], 60, zone, now)).toMatchObject([
      { date: '2026-12-28', start: '23:30', end: '00:30' }]);
    const next = { ...followingWeek, external_busy_blocks: [{ start_at: '2026-12-28T17:00:00Z',
        end_at: '2026-12-28T18:00:00Z', summary: 'Busy', source: 'GOOGLE_CALENDAR' }] };
    expect(suggestReopenSlots([night, next], 60, zone, now)).toEqual([]);
  });

  it('prioritizes energy for a prerequisite and the usual period for ordinary work', () => {
    const windows = [window, { ...window, start_time: '14:00:00', end_time: '16:00:00', energy_level: 'HIGH' }];
    const data = [{ ...week, availability_windows: windows }];
    expect(suggestReopenSlots(data, 60, zone, now, { peaks: ['EVENING'] })[0].start).toBe('19:00');
    expect(suggestReopenSlots(data, 60, zone, now, { peaks: ['EVENING'], priority: true })[0].start).toBe('14:00');
  });

  it('can start at a preferred period inside a broad window', () => {
    const data = [{ ...week, availability_windows: [{ ...window, start_time: '13:00:00' }] }];
    expect(suggestReopenSlots(data, 60, zone, now, { peaks: ['EVENING'] })[0].start).toBe('18:00');
  });
});

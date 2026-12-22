import { describe, expect, it } from 'vitest';
import { ReopenWeeklySchedule } from '../../../core/services/task-reopen-schedule.service';
import { suggestReopenSlots } from './reopen-suggestion';

describe('suggestReopenSlots', () => {
  it('uses learner timezone and excludes occupied and external busy intervals', () => {
    const week: ReopenWeeklySchedule = {
      week_start: '2026-12-21', week_end: '2026-12-27', availability_mode: 'MODE_B',
      availability_windows: [{ day_of_week: 0, day_name: 'monday', start_time: '19:00:00',
        end_time: '21:00:00', energy_level: 'HIGH', end_day_offset: 0, slot_type: 'ALLOWED' }],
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
    expect(result[0].start).toBe('20:00');
    expect(result[0].startIso).toBe('2026-12-21T13:00:00.000Z');
  });

  it('does not invent a clock slot for daily capacity mode', () => {
    const week: ReopenWeeklySchedule = { week_start: '2026-12-21', week_end: '2026-12-27',
      availability_mode: 'MODE_A', daily_capacity_minutes: 120 };
    expect(suggestReopenSlots([week], 45, 'Asia/Ho_Chi_Minh', new Date('2026-12-21T01:00:00Z'))).toEqual([]);
  });
});

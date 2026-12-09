import { describe, expect, it } from 'vitest';

import { describeProveBlock, isRetakeLocked, mistakeLabel, roleLabel } from './prove-mode.presenter';

describe('prove-mode.presenter', () => {
  it('maps Mistake Intelligence and role codes to Vietnamese labels', () => {
    expect(mistakeLabel('PROCESS_ERROR')).toBe('Sai quy trình áp dụng');
    expect(roleLabel('APPLICATION')).toBe('Vận dụng');
    expect(mistakeLabel(null)).toBe('');
  });

  it('derives the retake lock from the absolute timestamp, not a tick counter', () => {
    const now = Date.parse('2026-12-03T10:00:00Z');
    expect(isRetakeLocked('2026-12-03T11:00:00Z', now)).toBe(true);
    expect(isRetakeLocked('2026-12-03T09:59:59Z', now)).toBe(false);
    expect(isRetakeLocked(null, now)).toBe(false);
  });

  it('explains governance blocks with a non-error severity and ignores unrelated error codes', () => {
    const proven = describeProveBlock('ALREADY_PROVEN', undefined);
    expect(proven?.severity).toBe('info');
    expect(proven?.message).toContain('đã được kiểm tra đạt chuẩn');

    const incomplete = describeProveBlock('MILESTONE_TASKS_INCOMPLETE', {
      incomplete_task_titles: ['A', 'B', 'C', 'D'],
    });
    expect(incomplete?.severity).toBe('warn');
    expect(incomplete?.message).toContain('A, B, C…');

    expect(describeProveBlock('QUOTA_EXHAUSTED', undefined)).toBeNull();
  });
});

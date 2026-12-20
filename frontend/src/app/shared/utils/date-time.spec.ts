import { describe, expect, it } from 'vitest';
import {
  DEFAULT_USER_TIMEZONE,
  addDaysToIsoDateUtc,
  formatIsoDateInTimeZone,
} from './date-time';

describe('date-time timezone helpers', () => {
  it('computes YYYY-MM-DD in Asia/Ho_Chi_Minh when UTC is still the previous day', () => {
    const utcLateEvening = new Date('2026-12-19T19:30:00Z');
    expect(formatIsoDateInTimeZone(utcLateEvening, 'Asia/Ho_Chi_Minh')).toBe('2026-12-20');
    expect(formatIsoDateInTimeZone(utcLateEvening, null)).toBe('2026-12-20');
    expect(formatIsoDateInTimeZone(utcLateEvening, 'UTC')).toBe('2026-12-19');
    expect(formatIsoDateInTimeZone(utcLateEvening, 'America/New_York')).toBe('2026-12-19');
  });

  it('falls back to DEFAULT_USER_TIMEZONE when an invalid timezone is passed', () => {
    const utcLateEvening = new Date('2026-12-19T19:30:00Z');
    expect(DEFAULT_USER_TIMEZONE).toBe('Asia/Ho_Chi_Minh');
    expect(formatIsoDateInTimeZone(utcLateEvening, 'Invalid/Zone')).toBe('2026-12-20');
  });

  it('adds calendar days deterministically across month and year boundaries', () => {
    expect(addDaysToIsoDateUtc('2026-12-20', 7)).toBe('2026-12-27');
    expect(addDaysToIsoDateUtc('2026-12-28', 7)).toBe('2027-01-04');
    expect(addDaysToIsoDateUtc('2026-12-20', -1)).toBe('2026-12-19');
  });
});

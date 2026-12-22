export const DEFAULT_USER_TIMEZONE = 'Asia/Ho_Chi_Minh';

/** "HH:mm ngày dd/MM/yyyy" in the browser's local time zone; empty string for invalid input. */
export function formatLocalDateTime(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${pad(d.getHours())}:${pad(d.getMinutes())} ngày ${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
}

/**
 * Formats a Date as YYYY-MM-DD in the given IANA timezone (defaulting to Asia/Ho_Chi_Minh).
 * Safely falls back to DEFAULT_USER_TIMEZONE if an invalid timezone identifier is supplied.
 */
export function formatIsoDateInTimeZone(
  date: Date = new Date(),
  timeZone: string | null | undefined = DEFAULT_USER_TIMEZONE,
): string {
  const resolvedTz = timeZone?.trim() || DEFAULT_USER_TIMEZONE;
  try {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: resolvedTz,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(date);
  } catch {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: DEFAULT_USER_TIMEZONE,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(date);
  }
}

/** Adds `days` calendar days to a YYYY-MM-DD date string using timezone-neutral UTC calendar math. */
export function addDaysToIsoDateUtc(isoDate: string, days: number): string {
  const parts = isoDate.split('-').map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) {
    return isoDate;
  }
  const dt = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2] + days));
  return dt.toISOString().slice(0, 10);
}

const WEEKDAY_SHORT = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'] as const;

/** "T7 26/12, 19:00" in the browser's local time zone; empty string for invalid input. */
export function formatSessionTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${WEEKDAY_SHORT[d.getDay()]} ${pad(d.getDate())}/${pad(d.getMonth() + 1)}, ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

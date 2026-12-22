import { describe, expect, it } from 'vitest';
import { formatSessionRange } from './task-sessions';

describe('formatSessionRange', () => {
  it('ghép giờ bắt đầu và kết thúc trong cùng một ngày', () => {
    expect(formatSessionRange('19:00', '20:05')).toBe('19:00 – 20:05');
    expect(formatSessionRange('2026-12-24T19:00:00+07:00', '2026-12-24T20:05:00+07:00')).toBe(
      '19:00 – 20:05',
    );
  });

  it('chỉ hiện giờ bắt đầu khi giờ kết thúc thuộc ngày khác', () => {
    expect(formatSessionRange('20:40', '20:35')).toBe('từ 20:40');
    expect(formatSessionRange('2026-12-24T19:00:00+07:00', '2026-12-25T20:35:00+07:00')).toBe(
      'từ 19:00',
    );
  });

  it('chịu được giá trị thiếu', () => {
    expect(formatSessionRange('19:00', null)).toBe('19:00');
    expect(formatSessionRange(null, undefined)).toBeNull();
  });
});

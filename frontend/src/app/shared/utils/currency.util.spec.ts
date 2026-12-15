import { formatVnd } from './currency.util';

describe('formatVnd', () => {
  it('định dạng số tiền VND với dấu chấm phân tách hàng nghìn và hậu tố đ', () => {
    expect(formatVnd(0)).toBe('0đ');
    expect(formatVnd(500)).toBe('500đ');
    expect(formatVnd(82500)).toBe('82.500đ');
    expect(formatVnd(99000)).toBe('99.000đ');
    expect(formatVnd(990000)).toBe('990.000đ');
    expect(formatVnd(1250000)).toBe('1.250.000đ');
  });

  it('làm tròn số thập phân và xử lý an toàn giá trị âm hoặc không hợp lệ', () => {
    expect(formatVnd(82500.4)).toBe('82.500đ');
    expect(formatVnd(82500.6)).toBe('82.501đ');
    expect(formatVnd(-99000)).toBe('-99.000đ');
    expect(formatVnd(null)).toBe('0đ');
    expect(formatVnd(undefined)).toBe('0đ');
    expect(formatVnd(Number.NaN)).toBe('0đ');
    expect(formatVnd(Number.POSITIVE_INFINITY)).toBe('0đ');
  });
});

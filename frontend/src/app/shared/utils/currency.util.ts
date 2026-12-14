/**
 * Formats a VND integer amount using Vietnamese dot thousands separators.
 * Examples: 99000 -> "99.000đ", 990000 -> "990.000đ", 0 -> "0đ".
 */
export function formatVnd(amount: number | null | undefined): string {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) {
    return '0đ';
  }
  const rounded = Math.round(amount);
  const sign = rounded < 0 ? '-' : '';
  const absFormatted = Math.abs(rounded)
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return `${sign}${absFormatted}đ`;
}

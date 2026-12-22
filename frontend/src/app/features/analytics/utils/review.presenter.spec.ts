import { describe, expect, it } from 'vitest';

import {
  bottleneckLabel,
  describeTarget,
  followupLabel,
  followupTone,
  formatDateRange,
  formatMinutesAsHours,
  formatMonthLabel,
  formatMonthYear,
  parseActionItems,
  parseFollowup,
  readSummaryInsights,
  readSummaryNumber,
  selfReportItems,
  trendIconName,
  trendLabel,
  trendTone,
} from './review.presenter';

describe('review.presenter', () => {
  const items = [
    {
      id: 'a_overdue',
      text: 'Xử lý hết',
      metric_key: 'overdue_tasks_count',
      target_value: 0,
      comparator: '<=',
    },
    { id: 'a_llm_1', text: 'Viết takeaway', metric_key: null },
    { id: 'a_legacy', title: 'Ôn lại khái niệm RxJS từ dữ liệu seed', metric_key: null },
    { id: 'bad' },
  ];

  it('parses action items defensively including legacy title fallback and describes measurable targets', () => {
    const parsed = parseActionItems(items);
    expect(parsed.map((i) => i.id)).toEqual(['a_overdue', 'a_llm_1', 'a_legacy']);
    expect(parsed[2].text).toBe('Ôn lại khái niệm RxJS từ dữ liệu seed');
    expect(describeTarget(parsed[0])).toBe('Mục tiêu: ≤ 0 nhiệm vụ quá hạn');
    expect(describeTarget(parsed[1])).toBeNull();
  });

  it('only self-reportable items are offered for ticking', () => {
    expect(selfReportItems(items).map((i) => i.id)).toEqual(['a_llm_1', 'a_legacy']);
  });

  it('parses follow-up items with title fallback and labels statuses, trend and bottleneck in Vietnamese', () => {
    const [f1, f2] = parseFollowup([
      { id: 'a', text: 't', status: 'AUTO_MISSED' },
      { id: 'b', title: 'Cam kết cũ', status: 'DONE' },
    ]);
    expect(f1.text).toBe('t');
    expect(f2.text).toBe('Cam kết cũ');
    expect(followupLabel(f1.status)).toBe('Chưa đạt');
    expect(followupTone('DONE')).toBe('success');
    expect(trendLabel('UP')).toBe('Thời lượng học tăng');
    expect(trendLabel('DOWN')).toBe('Thời lượng học giảm');
    expect(trendLabel('FLAT')).toBe('Thời lượng học ổn định');
    expect(trendLabel('UNKNOWN')).toBe('Chưa đủ dữ liệu so sánh');
    expect(trendTone('UP')).toBe('up');
    expect(trendIconName('DOWN')).toBe('trending-down');
    expect(bottleneckLabel('PENDING_REMEDIATION')).toBe('Chưa hoàn thành buổi ôn tập bù');
  });

  it('formats Vietnamese date ranges, month labels, hours and summary metrics', () => {
    expect(formatDateRange('2026-11-16', '2026-11-22')).toBe('16/11 – 22/11/2026');
    expect(formatDateRange('2026-12-28', '2027-01-03')).toBe('28/12/2026 – 03/01/2027');
    expect(formatMonthLabel('2026-03-01')).toBe('Tháng 03/2026');
    expect(formatMonthYear(2026, 12)).toBe('Tháng 12/2026');
    expect(formatMinutesAsHours(150)).toBe('2.5 giờ');
    expect(formatMinutesAsHours(45)).toBe('45 phút');
    expect(formatMinutesAsHours(0)).toBe('0 giờ');
    expect(formatMinutesAsHours(null)).toBe('—');
    expect(readSummaryNumber({ completed_minutes: '120' }, 'completed_minutes')).toBe(120);
    expect(readSummaryInsights({ insights: { trend: 'UP', main_bottleneck: 'OVERDUE' } })).toEqual({
      trend: 'UP',
      mainBottleneck: 'OVERDUE',
    });
  });
});

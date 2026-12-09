import { describe, expect, it } from 'vitest';

import {
  bottleneckLabel,
  describeTarget,
  followupLabel,
  followupTone,
  parseActionItems,
  parseFollowup,
  selfReportItems,
  trendLabel,
} from './review.presenter';

describe('review.presenter', () => {
  const items = [
    { id: 'a_overdue', text: 'Xử lý hết', metric_key: 'overdue_tasks_count', target_value: 0, comparator: '<=' },
    { id: 'a_llm_1', text: 'Viết takeaway', metric_key: null },
    { id: 'bad' },
  ];

  it('parses action items defensively and describes measurable targets', () => {
    const parsed = parseActionItems(items);
    expect(parsed.map((i) => i.id)).toEqual(['a_overdue', 'a_llm_1']);
    expect(describeTarget(parsed[0])).toBe('Mục tiêu: ≤ 0 nhiệm vụ quá hạn');
    expect(describeTarget(parsed[1])).toBeNull();
  });

  it('only self-reportable items are offered for ticking', () => {
    expect(selfReportItems(items).map((i) => i.id)).toEqual(['a_llm_1']);
  });

  it('labels follow-up statuses, trend and bottleneck in Vietnamese', () => {
    const [f] = parseFollowup([{ id: 'a', text: 't', status: 'AUTO_MISSED' }]);
    expect(followupLabel(f.status)).toBe('Chưa đạt');
    expect(followupTone('DONE')).toBe('success');
    expect(trendLabel('DOWN')).toBe('Thời lượng học giảm');
    expect(bottleneckLabel('PENDING_REMEDIATION')).toBe('Chưa hoàn thành buổi ôn tập bù');
  });
});

import { expect, test } from '@playwright/test';
import type { components } from '../src/app/core/api/schema';

const userId = '550e8400-e29b-41d4-a716-446655440000';
const roadmapId = '660e8400-e29b-41d4-a716-446655440111';
const learner = {
  id: userId, full_name: 'Người học kiểm thử', email: 'learner@example.test',
  tier: 'FREE', role: 'LEARNER', active_roadmaps: 2, is_locked: false,
  created_at: '2026-12-01', quota: { used_calls: 3, monthly_limit: 30 },
};
const report: components['schemas']['AdminAIQualityTelemetryResponse'] = {
  scope: 'SYSTEM', window_days: 30, generated_at: '2026-12-19T10:00:00Z',
  total_proposals: 592, applied_proposals: 559, discarded_proposals: 25,
  active_users_count: 615, total_roadmaps_count: 668,
  apply_rate: 0.957, proposal_edit_rate: 0, avg_proposal_edits: 0,
  task_manual_edit_rate: 0.015, task_cancel_rate: 0, task_completion_rate: 0.109,
  session_completion_rate: 0.8, session_early_stop_rate: 0.2, mean_actual_to_planned_ratio: 0.94,
  mastery_delta: null, milestones_with_repeat_proofs: 0, proof_attempts_count: 18,
  concept_masteries_count: 42, mean_concept_mastery: 0.725,
  mean_calibration_error: 0.112, illusion_of_competence_rate: 0.15,
  insufficient_data_signals: ['mastery_delta'],
  ai_call_summary: {
    total_calls: 901, success_calls: 866, failed_calls: 9, timeout_calls: 26,
    rate_limited_calls: 0, prompt_tokens: 6907183, completion_tokens: 1053183,
    estimated_cost_usd: 9.3001, unpriced_calls: 2, incomplete_cost_calls: 2,
    cost_completeness_status: 'INCOMPLETE_LOWER_BOUND',
  },
};

for (const width of [375, 768, 1024, 1440]) {
  test(`bộ lọc giám sát gọn và dùng được ở ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 960 });
    const errors: string[] = [];
    page.on('pageerror', error => errors.push(error.message));
    const queries: URLSearchParams[] = [];
    await page.route('**/api/v1/**', route => {
      const url = new URL(route.request().url());
      switch (url.pathname) {
        case '/api/v1/auth/me':
          return route.fulfill({ json: { ...learner, role: 'ADMIN' } });
        case '/api/v1/account/admin/status':
          return route.fulfill({ json: { enabled: true } });
        case '/api/v1/admin/users':
          return route.fulfill({ json: { items: [learner], total: 1 } });
        case '/api/v1/admin/telemetry/ai-quality':
          queries.push(url.searchParams);
          return route.fulfill({ json: { ...report,
            scope: url.searchParams.has('user_id') ? 'USER' : 'SYSTEM',
            window_days: url.searchParams.has('all_time') ? null : Number(url.searchParams.get('window_days') || 30),
          } });
        default:
          return route.fulfill({ status: 404, json: {} });
      }
    });
    const fits = async () => expect(await page.evaluate(() =>
      document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.goto('/admin/telemetry');
    await expect(page.getByTestId('ai-summary-total-calls')).toHaveText('901');
    const advanced = page.getByRole('button', { name: 'Lọc nâng cao' });
    await expect(advanced).toHaveAttribute('aria-expanded', 'false');
    await expect(page.getByLabel('ID người học (UUID)')).toHaveCount(0);
    await fits();
    await page.screenshot({ path: testInfo.outputPath(`telemetry-${width}.png`), fullPage: true });
    if (width === 1440) {
      const filters = await page.getByRole('region', { name: 'Bộ lọc giám sát' }).boundingBox();
      const results = await page.getByTestId('admin-telemetry-ai-call-summary').boundingBox();
      expect(filters).not.toBeNull();
      expect(results).not.toBeNull();
      expect(filters!.height).toBeLessThan(120);
      expect(Math.abs(filters!.width - results!.width)).toBeLessThan(2);
    }
    await advanced.focus();
    await page.keyboard.press('Enter');
    await page.getByLabel('ID lộ trình (UUID)').fill('invalid');
    await page.getByLabel('ID lộ trình (UUID)').press('Enter');
    await expect(page.getByTestId('admin-telemetry-roadmapid-validation-error')).toBeVisible();
    expect(queries).toHaveLength(1);
    await page.getByLabel('ID lộ trình (UUID)').fill(roadmapId);
    await page.getByRole('button', { name: 'Áp dụng bộ lọc' }).click();
    await expect.poll(() => queries.at(-1)?.get('roadmap_id')).toBe(roadmapId);
    await advanced.click();
    await expect(page.getByTestId('telemetry-applied-filters')).toContainText(roadmapId);
    await page.getByTestId('admin-telemetry-window-filter').click();
    await page.getByRole('option', { name: '7 ngày gần nhất', exact: true }).click();
    await expect.poll(() => queries.at(-1)?.get('window_days')).toBe('7');
    expect(queries.at(-1)?.get('roadmap_id')).toBe(roadmapId);
    await page.getByLabel('Người học', { exact: true }).fill('learner');
    await page.getByLabel('Người học', { exact: true }).press('Enter');
    await page.getByTestId(`telemetry-pick-user-${userId}`).click();
    await expect.poll(() => queries.at(-1)?.get('user_id')).toBe(userId);
    await fits();
    await page.getByRole('button', { name: 'Xóa bộ lọc', exact: true }).click();
    await expect.poll(() => queries.at(-1)?.has('user_id')).toBe(false);
    expect(queries.at(-1)?.has('roadmap_id')).toBe(false);
    expect(queries.at(-1)?.get('window_days')).toBe('7');
    await expect(page.getByTestId('telemetry-applied-filters')).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Xóa bộ lọc', exact: true })).toBeDisabled();
    await fits();
    expect(errors).toEqual([]);
  });
}

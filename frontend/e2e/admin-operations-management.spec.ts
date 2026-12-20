import { expect, test } from '@playwright/test';
import type { components } from '../src/app/core/api/schema';

type Catalog = components['schemas']['BillingCatalogDTO'];
const initialCatalog: Catalog = {
  version: 0, updated_at: null, updated_by: null,
  plans: [
    { plan_code: 'PREMIUM_MONTHLY', name: 'Premium Hàng Tháng', amount_vnd: 99000, currency: 'VND', billing_cycle: 'MONTHLY', duration_days: 30, ai_monthly_limit: 300, max_active_roadmaps: 15, enabled: true, features: [] },
    { plan_code: 'PREMIUM_YEARLY', name: 'Premium Hàng Năm', amount_vnd: 990000, currency: 'VND', billing_cycle: 'YEARLY', duration_days: 365, ai_monthly_limit: 300, max_active_roadmaps: 15, enabled: true, features: [] },
  ],
};

for (const width of [375, 768, 1024, 1440]) {
  test(`admin xem cảnh báo, điều hướng và chỉnh gói ở ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 960 });
    let outboxRead = false;
    let aiRead = false;
    let saved: Catalog = structuredClone(initialCatalog);
    let rejectSave = false;
    const errors: string[] = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/api/v1/**', route => {
      const request = route.request();
      const url = new URL(request.url());
      const days = Number(url.searchParams.get('window_days') || 30);
      const now = '2026-12-19T10:00:00Z';
      switch (url.pathname) {
        case '/api/v1/auth/me': return route.fulfill({ json: { id: 'demo-admin', role: 'ADMIN', tier: 'FREE', full_name: 'Quản trị viên', email: 'admin@example.test' } });
        case '/api/v1/account/admin/status': return route.fulfill({ json: { enabled: true } });
        case '/api/v1/admin/dashboard': return route.fulfill({ json: {
          generated_at: now,
          users: { total_users: 32, free_users: 30, premium_users: 2, locked_users: 0 },
          payments: { paid: 2, pending: 0, failed: 0, cancelled: 0, expired: 0, revenue_month_vnd: 198000, revenue_week_vnd: 99000 },
          health: { process_uptime_seconds: 600, database: { status: 'ok' }, redis: { status: 'ok' }, outbox: { pending_count: 0, failed_count: 2 } },
          ai_usage: { window_days: days, total_calls: 24, estimated_cost_usd: 0.02, prompt_tokens: 140, completion_tokens: 120, error_calls: 2, unread_error_calls: aiRead ? 0 : 2, failed_calls: 1, timeout_calls: 1, rate_limited_calls: 0 },
          series: { ai_daily: [], revenue_daily: [], users_daily: [] },
        } });
        case '/api/v1/admin/dashboard/outbox': return route.fulfill({ json: { total: 2, unread_count: outboxRead ? 0 : 2, snapshot_at: now, items: [
          { id: '01900000-0000-7000-8000-000000000001', event_type: 'TestDeliveryFailed', created_at: now, retry_count: 3, failure_code: 'NO_HANDLER_REGISTERED', acknowledged: outboxRead },
          { id: '01900000-0000-7000-8000-000000000002', event_type: 'TestDeliveryTimeout', created_at: now, retry_count: 3, failure_code: 'MAX_RETRIES_EXCEEDED', error_type: 'TimeoutError', acknowledged: outboxRead },
        ] } });
        case '/api/v1/admin/dashboard/outbox/acknowledge-all': outboxRead = true; return route.fulfill({ status: 204 });
        case '/api/v1/admin/dashboard/ai-errors/acknowledge': aiRead = true; return route.fulfill({ status: 204 });
        case '/api/v1/admin/telemetry/ai-quality': return route.fulfill({ json: { scope: 'SYSTEM', generated_at: now, window_days: days, total_proposals: 0, active_users_count: 0, total_roadmaps_count: 0, proof_attempts_count: 0, concept_masteries_count: 0, insufficient_data_signals: [] } });
        case '/api/v1/admin/plans':
          if (request.method() === 'PUT') {
            if (rejectSave) return route.fulfill({ status: 409, json: {} });
            const body = request.postDataJSON();
            expect(body.expected_version).toBe(saved.version);
            saved = { ...saved, plans: body.plans, version: (saved.version ?? 0) + 1, updated_at: now };
          }
          return route.fulfill({ json: saved });
        case '/api/v1/admin/plans/history': return route.fulfill({ json: saved.version ? [saved] : [] });
        default: return route.fulfill({ status: 404, json: {} });
      }
    });
    const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.goto('/admin');
    await page.getByRole('button', { name: 'Xem lỗi Outbox', exact: true }).click();
    const outbox = page.getByRole('dialog', { name: 'Lỗi Outbox' });
    await expect(outbox).toContainText('Chưa đăng ký bộ xử lý');
    await outbox.getByRole('button', { name: 'Đánh dấu tất cả đã xem' }).click();
    await expect(outbox).toContainText('0 chưa xem');
    await outbox.getByRole('button', { name: 'Đóng', exact: true }).click();
    await expect(page.getByTestId('admin-ops-health-alert')).toHaveCount(0);
    await expect(page.getByTestId('admin-ops-health-outbox')).toContainText('0 / 2');
    // Collapse the AI group, then navigate with a query-bearing CTA outside the sidebar.
    if (width <= 800) await page.getByRole('button', { name: 'Danh mục quản trị' }).click();
    await page.getByRole('button', { name: 'Hệ thống AI', exact: true }).click();
    if (width <= 800) await page.getByRole('button', { name: 'Danh mục quản trị' }).click();
    await page.getByTestId('admin-ops-window').click();
    await page.getByRole('option', { name: '7 ngày', exact: true }).click();
    await page.getByRole('link', { name: 'Xem thống kê AI' }).click();
    await expect(page.locator('nav a[href="/admin/telemetry"]')).toHaveAttribute('aria-current', 'page');
    await expect.poll(() => aiRead).toBe(true);
    await page.goto('/admin');
    await expect(page.getByTestId('admin-ops-health-alert')).toHaveCount(0);
    await expect(page.getByRole('link', { name: 'Xem thống kê AI' })).toHaveCount(0);
    await page.goto('/admin/plans');
    await page.getByRole('button', { name: 'Chỉnh sửa gói' }).click();
    const monthly = page.getByTestId('admin-plan-PREMIUM_MONTHLY');
    await monthly.getByLabel('Giá bán (VND)').fill('129000');
    await monthly.getByLabel('Thời hạn (ngày)').fill('45');
    await monthly.getByLabel('Hạn mức AI / tháng').fill('450');
    await monthly.getByLabel('Lộ trình hoạt động tối đa').fill('25');
    await monthly.getByLabel('Quyền lợi bổ sung').fill('Tài liệu học tập bổ sung');
    await fits();
    await page.getByRole('button', { name: 'Xem thay đổi' }).click();
    const confirm = page.getByRole('dialog', { name: 'Xác nhận thay đổi gói' });
    await expect(confirm).toContainText('99000 → 129000');
    await expect(confirm).toContainText('300 → 450');
    await confirm.getByRole('button', { name: 'Xác nhận lưu' }).click();
    await expect(page.getByRole('status')).toContainText('Đã lưu cấu hình gói');
    await expect(page.locator('.p-dialog-mask')).toHaveCount(0);
    await expect(monthly).toContainText('45 ngày');
    await expect(monthly).toContainText('450 lượt');
    expect(saved.plans[0].features).toEqual(['Tài liệu học tập bổ sung']);
    await fits();
    await page.screenshot({ path: testInfo.outputPath(`admin-plans-${width}.png`), fullPage: true });
    if (width === 1440) {
      rejectSave = true;
      await page.getByRole('button', { name: 'Chỉnh sửa gói' }).click();
      await monthly.getByLabel('Giá bán (VND)').fill('149000');
      await page.getByRole('button', { name: 'Xem thay đổi' }).click();
      await confirm.getByRole('button', { name: 'Xác nhận lưu' }).click();
      await expect(page.getByRole('alert')).toContainText('phiên khác');
      await expect(monthly.getByLabel('Giá bán (VND)')).toHaveValue('149000');
    }
    expect(errors).toEqual([]);
  });
}

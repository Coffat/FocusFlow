import { expect, test } from '@playwright/test';

for (const width of [375, 768, 1024]) {
  test(`khu quản trị ở ${width}px giữ kỳ thống kê và ngữ cảnh tra cứu`, async ({ page }) => {
    await page.setViewportSize({ width, height: 860 });
    await page.emulateMedia({ colorScheme: width === 768 ? 'dark' : 'light' });
    const errors: string[] = [];
    page.on('pageerror', error => errors.push(error.message));
    const learner = {
      id: 'demo-user', full_name: 'Người học mẫu', email: 'learner@example.test',
      tier: 'FREE', role: 'LEARNER', active_roadmaps: 2, is_locked: false,
      created_at: '2026-12-01', quota: { used_calls: 3, monthly_limit: 30 },
    };
    await page.route('**/api/v1/**', async route => {
      const url = new URL(route.request().url());
      const days = Number(url.searchParams.get('window_days') || 30);
      switch (url.pathname) {
        case '/api/v1/auth/me':
          return route.fulfill({ json: { ...learner, role: 'ADMIN' } });
        case '/api/v1/account/admin/status':
          return route.fulfill({ json: { enabled: true } });
        case '/api/v1/admin/dashboard':
          return route.fulfill({ json: {
            generated_at: '2026-12-19T10:00:00Z',
            series: { ai_daily: [], revenue_daily: [], users_daily: [] },
            users: { total_users: 32, free_users: 30, premium_users: 2, locked_users: 0 },
            payments: { paid: 2, pending: 0, failed: 0, cancelled: 0, expired: 0, revenue_month_vnd: 198000, revenue_week_vnd: 99000 },
            health: { process_uptime_seconds: 600, database: { status: 'ok' }, redis: { status: 'ok' }, outbox: { pending_count: 0, failed_count: 0 } },
            ai_usage: { window_days: days, total_calls: 24, estimated_cost_usd: 0.02,
              prompt_tokens: 140, completion_tokens: 120, error_calls: 2, failed_calls: 1, timeout_calls: 1, rate_limited_calls: 0 },
          } });
        case '/api/v1/admin/dashboard/ai-errors/acknowledge':
          return route.fulfill({ status: 204 });
        case '/api/v1/admin/telemetry/ai-quality':
          return route.fulfill({ json: { scope: 'SYSTEM', window_days: days, total_proposals: 0,
            active_users_count: 0, total_roadmaps_count: 0, proof_attempts_count: 0, concept_masteries_count: 0, insufficient_data_signals: [] } });
        case '/api/v1/admin/users':
          return route.fulfill({ json: { items: [learner], total: 1 } });
        case '/api/v1/admin/users/demo-user':
          return route.fulfill({ json: learner });
        case '/api/v1/admin/billing/transactions':
          return route.fulfill({ json: { items: [], total: 0, summary: null } });
        case '/api/v1/admin/ai-provider-config':
          return route.fulfill({ json: { provider: 'gemini', model: 'demo-model', version: 2, thinking_control: 'param', source: 'DATABASE' } });
        case '/api/v1/admin/ai-provider-config/history':
          return route.fulfill({ json: [] });
        default:
          return route.fulfill({ status: 404, json: {} });
      }
    });
    const go = async (label: string) => {
      if (width <= 800) await page.getByRole('button', { name: 'Danh mục quản trị' }).click();
      await page.getByRole('navigation', { name: 'Điều hướng quản trị' }).getByRole('link', { name: label }).click();
    };
    const fits = async () => expect(await page.evaluate(() =>
      document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);

    await page.goto('/admin');
    await expect(page.locator('app-admin-dashboard-page')).toHaveCSS('color-scheme', 'light');
    await page.getByTestId('admin-ops-window').click();
    await page.getByRole('option', { name: '7 ngày', exact: true }).click();
    await page.getByRole('link', { name: 'Xem thống kê AI' }).click();
    await expect(page).toHaveURL(/telemetry\?days=7/);
    await expect(page.getByRole('heading', { name: 'Giám sát', exact: true })).toBeVisible();
    await expect(page.getByTestId('admin-telemetry-window-filter')).toContainText('7 ngày');
    await fits();
    await go('Người dùng');
    await page.getByTestId('admin-users-search').fill('learner');
    await page.getByTestId('admin-users-search').press('Enter');
    await page.getByRole('button', { name: /Người học mẫu/ }).click();
    await expect(page.getByTestId('admin-user-roadmaps-demo-user')).toHaveText('2');
    await page.keyboard.press('Escape');
    await expect(page.getByTestId('admin-users-search')).toHaveValue('learner');
    await fits();
    await go('Thanh toán');
    await expect(page.getByRole('button', { name: 'Tất cả giao dịch' })).toHaveAttribute('aria-pressed', 'true');
    await fits();
    await go('Cấu hình AI');
    await expect(page.getByRole('heading', { name: 'Cấu hình đang áp dụng' })).toBeVisible();
    await expect(page.locator('#ai-model')).toHaveCount(0);
    await page.getByRole('button', { name: 'Chỉnh sửa' }).click();
    await page.getByRole('button', { name: 'Lưu cấu hình', exact: true }).click();
    const confirm = page.getByRole('alertdialog', { name: 'Lưu dù chưa kiểm tra?' });
    await expect(confirm).toBeVisible();
    await confirm.getByRole('button', { name: 'Kiểm tra lại' }).click();
    await page.locator('#ai-model').fill('chua-luu');
    await page.getByRole('button', { name: 'Hủy', exact: true }).click();
    await expect(page.getByText('demo-model', { exact: true })).toBeVisible();
    await fits();
    expect(errors).toEqual([]);
  });
}

test('đăng nhập ADMIN từ lịch học mở Tổng quan quản trị', async ({ page }) => {
  await page.route('**/api/v1/auth/me', route => route.fulfill({ status: 401, json: {} }));
  await page.route('**/api/v1/auth/refresh*', route => route.fulfill({ status: 401, json: {} }));
  await page.route('**/api/v1/auth/config', route => route.fulfill({ json: { google_sso_enabled: false } }));
  await page.route('**/api/v1/auth/login', route => route.fulfill({ json: {
    expires_in: 900, user: { id: 'demo-admin', full_name: 'Quản trị viên', email: 'admin@example.com', role: 'ADMIN', tier: 'FREE' },
  } }));
  await page.route('**/api/v1/account/admin/status', route => route.fulfill({ json: { enabled: true } }));
  await page.route('**/api/v1/admin/dashboard?*', route => route.fulfill({ status: 503, json: {} }));
  await page.goto('/sign-in?returnUrl=%2Fschedule');
  await page.locator('input[type=email]').fill('admin@example.com');
  await page.locator('input[type=password]').fill('test-password');
  await page.locator('button[type=submit]').click();
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole('heading', { name: 'Tổng quan vận hành' })).toBeVisible();
});

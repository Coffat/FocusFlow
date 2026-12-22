import { expect, test } from '@playwright/test';

test('mở lại tìm đủ 14 ngày và chỉ gửi giờ đã chọn sau khi xác nhận', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  await page.clock.setFixedTime(new Date('2026-12-22T03:00:00Z'));
  const task = {
    id: 'lesson', title: 'Ôn kiến trúc', roadmap_id: 'roadmap', roadmap_title: 'Kiến trúc',
    status: 'COMPLETED', estimated_minutes: 60, scheduled_date: '2026-12-15',
    predecessor_ids: [], reschedule_count: 0, learning_resources: [],
  };
  const submissions: unknown[] = [];
  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url());
    switch (url.pathname) {
      case '/api/v1/auth/me':
      case '/api/v1/users/profile':
        return route.fulfill({ json: { id: 'learner', full_name: 'Người học', role: 'LEARNER',
          tier: 'FREE', timezone: 'Asia/Ho_Chi_Minh' } });
      case '/api/v1/roadmaps':
        return route.fulfill({ json: [{ id: 'roadmap', title: 'Kiến trúc', status: 'ACTIVE' }] });
      case '/api/v1/tasks':
        return route.fulfill({ json: [task] });
      case '/api/v1/tasks/schedule/week': {
        const start = url.searchParams.get('week_start');
        const second = start === '2026-12-29';
        return route.fulfill({ json: {
          week_start: start, week_end: second ? '2027-01-04' : '2026-12-28',
          availability_mode: 'MODE_A', daily_capacity_by_day: { monday: 120 },
          availability_windows: second ? [{ day_name: 'monday', day_of_week: 0,
            slot_type: 'ALLOWED', start_time: '19:00:00', end_time: '21:00:00',
            end_day_offset: 0, energy_level: 'HIGH' }] : [],
        } });
      }
      case '/api/v1/tasks/lesson/reopen':
        submissions.push(route.request().postDataJSON());
        return route.fulfill({ json: { ...task, status: 'TODO' } });
      default:
        return route.fulfill({ json: [] });
    }
  });
  await page.goto('/tasks');
  await page.getByTestId('tab-completed').click();
  await page.getByRole('button', { name: 'Mở lại', exact: true }).click();
  await page.getByRole('radio', { name: /2027-01-04 · 19:00–20:00/ }).check();
  expect(submissions).toEqual([]);
  await page.getByRole('button', { name: 'Xác nhận mở lại' }).click();
  await expect.poll(() => submissions).toEqual([{
    scheduled_date: '2027-01-04', scheduled_start: '2027-01-04T12:00:00.000Z',
    scheduled_end: '2027-01-04T13:00:00.000Z', confirm_soft_overflow: false,
  }]);
});

test('dời bài ưu tiên chọn giờ năng lượng cao và gửi đúng múi giờ người học', async ({ page }) => {
  await page.clock.setFixedTime(new Date('2026-12-22T03:00:00Z'));
  const task = { id: 'move', title: 'Bài tiền đề', roadmap_id: 'r', roadmap_title: 'Học tập',
    status: 'TODO', estimated_minutes: 60, scheduled_date: '2026-12-21', is_overdue: true,
    predecessor_ids: [], reschedule_count: 1, learning_resources: [] };
  const sent: unknown[] = [];
  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url());
    const user = { id: 'learner', full_name: 'Người học', role: 'LEARNER', tier: 'FREE',
      timezone: 'Asia/Ho_Chi_Minh' };
    switch (url.pathname) {
      case '/api/v1/auth/me':
      case '/api/v1/users/profile':
      case '/api/v1/account/profile':
        return route.fulfill({ json: { ...user, srl_profile: {
          is_cold_start: false, peak_productivity_slots: ['AFTERNOON'] } } });
      case '/api/v1/roadmaps':
        return route.fulfill({ json: [{ id: 'r', title: 'Học tập', status: 'ACTIVE' }] });
      case '/api/v1/tasks':
        return route.fulfill({ json: [task] });
      case '/api/v1/tasks/schedule/week': {
        const start = url.searchParams.get('week_start');
        const window = { day_name: 'tuesday', day_of_week: 1, slot_type: 'FIXED', end_day_offset: 0 };
        return route.fulfill({ json: {
          week_start: start, week_end: start === '2026-12-22' ? '2026-12-28' : '2027-01-04',
          availability_mode: 'MODE_B', availability_windows: [
            { ...window, start_time: '14:00:00', end_time: '15:00:00', energy_level: 'MEDIUM' },
            { ...window, start_time: '19:00:00', end_time: '20:00:00', energy_level: 'HIGH' },
          ],
        } });
      }
      case '/api/v1/tasks/move/reschedule':
        sent.push(route.request().postDataJSON());
        return route.fulfill({ json: task });
      default: return route.fulfill({ json: [] });
    }
  });
  await page.goto('/tasks');
  await page.getByTestId('task-queue-row').hover();
  await page.getByTestId('row-reschedule-btn').click({ timeout: 5000 });
  const first = page.getByTestId('reschedule-task-dialog').locator('fieldset button').first();
  await expect(first).toContainText('19:00–20:00');
  await first.click();
  expect(sent).toEqual([]);
  await page.getByTestId('submit-reschedule-btn').click();
  await expect.poll(() => sent).toMatchObject([{ scheduled_date: '2026-12-22',
    scheduled_start: '2026-12-22T12:00:00.000Z', scheduled_end: '2026-12-22T13:00:00.000Z' }]);
});

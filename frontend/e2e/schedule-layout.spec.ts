import { expect, test } from '@playwright/test';

test('lịch buổi tối, bộ lọc và chi tiết dùng được ở desktop và mobile', async ({ page }) => {
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    if (['/api/v1/auth/me', '/api/v1/users/profile'].includes(url.pathname)) {
      return route.fulfill({ json: {
        id: 'learner', full_name: 'Người học', role: 'LEARNER', tier: 'FREE',
        timezone: 'Asia/Ho_Chi_Minh',
      } });
    }
    if (url.pathname === '/api/v1/roadmaps') {
      return route.fulfill({ json: [
        { id: 'python', title: 'Python căn bản', status: 'ACTIVE', weekly_reschedule_budget: 3, weekly_reschedule_remaining: 2 },
        { id: 'english', title: 'Tiếng Anh', status: 'ACTIVE', weekly_reschedule_budget: 3, weekly_reschedule_remaining: 3 },
      ] });
    }
    if (url.pathname === '/api/v1/tasks/schedule/week') {
      const day = url.searchParams.get('week_start');
      return route.fulfill({ json: {
        week_start: day,
        items: url.searchParams.get('roadmap_id') === 'english' ? [] : [{
          block_id: 'study-1', block_type: 'STUDY', block_date: day,
          roadmap_id: 'python', roadmap_title: 'Python căn bản', roadmap_status: 'ACTIVE',
          task_id: 'task-1', task: { title: 'Thực hành vòng lặp', status: 'TODO' },
          start_time: `${day}T19:00:00`, end_time: `${day}T20:00:00`,
          scheduled_duration_minutes: 60, block_status: 'SCHEDULED', sync_status: 'NOT_SYNCED',
        }],
        external_busy_blocks: [], availability_windows: [],
      } });
    }
    return route.fulfill({ json: {} });
  });

  await page.setViewportSize({ width: 1024, height: 800 });
  await page.goto('/schedule');
  await expect(page.getByTestId('view-mode-week')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByTestId('schedule-grid-block')).toBeInViewport();
  await expect(page.getByRole('link', { name: 'Giờ rảnh' })).toBeVisible();
  await page.getByTestId('view-mode-list').click();
  const dayFilter = page.getByRole('group', { name: 'Lọc lịch theo ngày' });
  await dayFilter.getByRole('button', { name: /^Thứ Ba/ }).click();
  await expect(page.getByText('Không có buổi học trong ngày này.')).toBeVisible();
  await page.getByRole('button', { name: 'Xem cả tuần' }).click();
  await expect(page.getByTestId('schedule-block-item')).toBeVisible();
  await page.getByTestId('view-mode-week').click();
  const session = page.getByTestId('schedule-grid-block');
  await expect(session).toBeInViewport();
  await expect(page.getByText('Giờ', { exact: true })).toBeInViewport();

  const weekLabel = page.getByTestId('week-range-label');
  const initialWeek = await weekLabel.innerText();
  await page.getByTestId('next-week-btn').click();
  await expect(weekLabel).not.toHaveText(initialWeek);
  await page.getByTestId('today-week-btn').click();
  await expect(weekLabel).toHaveText(initialWeek);

  const filter = page.getByRole('combobox', { name: 'Lọc theo lộ trình học tập' });
  await filter.selectOption('english');
  await expect(page.getByTestId('schedule-empty-state')).toBeVisible();
  await page.getByRole('button', { name: 'Xem tất cả lộ trình' }).click();
  await expect(filter).toHaveValue('');
  await expect(session).toBeInViewport();

  await page.setViewportSize({ width: 375, height: 800 });
  await page.reload();
  await expect(page.getByTestId('view-mode-day')).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Tùy chọn' }).click();
  await expect(page.getByRole('link', { name: 'Giờ rảnh' })).toBeVisible();
  await page.keyboard.press('Escape');
  await page.getByTestId('view-mode-week').click();
  const timeline = page.getByRole('region', { name: 'Khung giờ trong lịch' });
  await timeline.evaluate((element) => { element.scrollLeft = element.scrollWidth; });
  await expect(page.getByText('Giờ', { exact: true })).toBeInViewport();
  for (const width of [375, 768, 1024]) {
    await page.setViewportSize({ width, height: 800 });
    await expect(page.getByTestId('schedule-time-grid')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  await page.setViewportSize({ width: 375, height: 800 });
  await page.getByTestId('view-mode-day').click();
  const days = page.getByRole('group', { name: 'Chọn ngày trong tuần' });
  await expect(days.getByRole('button')).toHaveCount(7);
  await days.getByRole('button', { name: /^Thứ Hai/ }).click();
  await expect(session).toBeInViewport();
  await page.getByTestId('view-mode-list').click();
  const details = page.getByRole('button', { name: 'Thực hành vòng lặp' });
  await details.click();
  const dialog = page.getByRole('dialog', { name: 'Thực hành vòng lặp' });
  await expect(dialog).toBeVisible();
  for (const width of [375, 1024]) {
    await page.setViewportSize({ width, height: 800 });
    await expect(dialog.locator('#block-resched-date')).toHaveCount(0);
    if (process.env['SHOTS']) await page.screenshot({ animations: 'disabled', path: `${process.env['SHOTS']}/session-${width}.png` });
    await dialog.getByRole('button', { name: 'Dời lịch', exact: true }).click();
    await expect(dialog.locator('#block-resched-date')).toBeVisible();
    await expect(dialog.getByRole('button', { name: 'Lưu giờ mới' })).toBeInViewport();
    expect(await dialog.locator('.p-dialog-content').evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
    if (process.env['SHOTS']) await page.screenshot({ animations: 'disabled', path: `${process.env['SHOTS']}/edit-${width}.png` });
    await dialog.getByRole('button', { name: 'Quay lại' }).click();
  }
});

import { expect, test, type Page } from '@playwright/test';

const profile = {
  id: 'responsive-learner',
  full_name: 'Người học',
  timezone: 'Asia/Ho_Chi_Minh',
  role: 'LEARNER',
  tier: 'FREE',
};

const roadmap = {
  id: 'responsive-roadmap',
  title: 'Lộ trình phát triển phần mềm',
  status: 'ACTIVE',
};

const longTitle = 'Thực hành xây dựng API và kiểm tra dữ liệu đầu vào theo các tình huống thực tế';
const today = '2026-12-23';
const testTime = `${today}T12:00:00Z`;
const task = {
  id: 'responsive-task',
  roadmap_id: roadmap.id,
  roadmap_title: roadmap.title,
  milestone_id: 'responsive-milestone',
  title: longTitle,
  status: 'TODO',
  scheduled_date: today,
  estimated_minutes: 75,
  learning_resources: [{ title: 'Hướng dẫn', url: 'https://example.test/docs' }],
  predecessor_ids: [],
};

async function mockLearner(page: Page): Promise<void> {
  const day = { enabled: true, quota_hours: 2, time_slots: [] };
  const weeklySchedule = Object.fromEntries(
    ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
      .map(key => [key, day]),
  );
  const session = {
    id: 'responsive-session',
    user_id: profile.id,
    roadmap_id: roadmap.id,
    status: 'IN_PROGRESS',
    session_mode: 'STANDARD',
    started_at: testTime,
    planned_minutes: 25,
    actual_minutes: 8,
    last_heartbeat_at: testTime,
    session_tasks: [{
      id: 'responsive-session-task',
      task_id: task.id,
      allocated_minutes: 25,
      status_after_session: 'IN_PROGRESS',
    }],
    notes: [],
  };
  let active = false;

  await page.route('**/api/v1/**', route => {
    const { pathname } = new URL(route.request().url());
    if (pathname === '/api/v1/auth/me' || pathname === '/api/v1/users/profile') {
      return route.fulfill({ json: profile });
    }
    if (pathname === '/api/v1/roadmaps') return route.fulfill({ json: [roadmap] });
    if (pathname === '/api/v1/availabilities/me') {
      return route.fulfill({ json: {
        id: 'availability',
        mode: 'MODE_A',
        min_session_minutes: 30,
        calendar_integration_mode: 'NONE',
        weekly_schedule: weeklySchedule,
        total_weekly_hours: 14,
      } });
    }
    if (pathname === '/api/v1/tasks') return route.fulfill({ json: [task] });
    if (pathname === '/api/v1/tasks/schedule/week') {
      return route.fulfill({ json: {
        week_start: '2026-12-21',
        items: [{
          block_id: 'responsive-study-block',
          block_type: 'STUDY',
          block_date: today,
          roadmap_id: roadmap.id,
          task_id: task.id,
          task,
          start_time: `${today}T19:00:00`,
          end_time: `${today}T20:00:00`,
          scheduled_duration_minutes: 60,
          block_status: 'SCHEDULED',
        }],
        external_busy_blocks: [],
        availability_windows: [],
      } });
    }
    if (pathname === '/api/v1/sessions/today-focus') {
      return route.fulfill({ json: {
        local_date: today,
        active_session: active ? session : null,
        focus_task: task,
        today_queue: [task],
        overdue_tasks_count: 0,
        completed_sessions_today: 0,
        studied_minutes_today: 0,
      } });
    }
    if (pathname === '/api/v1/sessions/active') {
      return route.fulfill({ json: active ? session : null });
    }
    if (pathname === '/api/v1/sessions/start') {
      active = true;
      return route.fulfill({ json: session });
    }
    if (pathname === '/api/v1/sessions/responsive-session/finalize') {
      active = false;
      return route.fulfill({ json: { ...session, status: 'COMPLETED', ended_at: testTime } });
    }
    if (pathname.endsWith('/heartbeat')) return route.fulfill({ json: session });
    return route.fulfill({ json: ['/api/v1/tasks/backlog', '/api/v1/sessions/sticky-notes'].includes(pathname) ? [] : {} });
  });
}

test.describe('Learner touch layout', () => {
  test.use({ hasTouch: true, timezoneId: 'Asia/Ho_Chi_Minh' });

  for (const width of [375, 768]) {
    test(`task row exposes actions and keeps the title readable at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 667 });
      await mockLearner(page);
      await page.goto('/tasks');
      const row = page.getByTestId('task-queue-row').first();
      const title = row.getByText(longTitle, { exact: true });
      const study = row.getByTestId('row-study-link');
      await expect(row.getByTestId('task-row-quick-actions')).toHaveCSS('opacity', '1');
      await expect(row.getByTestId('row-edit-btn')).toBeEnabled();
      const titleBox = (await title.boundingBox())!;
      const studyBox = (await study.boundingBox())!;
      expect(titleBox.width).toBeGreaterThan(180);
      const separate = titleBox.y + titleBox.height <= studyBox.y ||
        titleBox.x + titleBox.width <= studyBox.x;
      expect(separate).toBe(true);
    });
  }

  test('page actions have vertical space before the next section on mobile', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await mockLearner(page);
    for (const route of ['/roadmaps', '/tasks', '/schedule', '/availability']) {
      await page.goto(route);
      const header = page.locator('ff-page-header');
      await expect(header).toBeVisible();
      const gap = await header.evaluate(host => {
        const actions = host.querySelector('.ff-page-header-actions');
        let next = host.nextElementSibling;
        while (next && next.getBoundingClientRect().height === 0) {
          next = next.nextElementSibling;
        }
        return actions && next ? next.getBoundingClientRect().top - actions.getBoundingClientRect().bottom : 0;
      });
      expect(gap, route).toBeGreaterThanOrEqual(16);
      expect(await page.evaluate(() => document.documentElement.scrollWidth), route).toBeLessThanOrEqual(375);
    }
    const quota = page.getByTestId('adjust-plus-half-monday');
    await expect(quota).toBeVisible();
    const quotaBox = (await quota.boundingBox())!;
    expect(quotaBox.height).toBeGreaterThanOrEqual(44);
    expect(quotaBox.width).toBeGreaterThanOrEqual(44);
  });

  test('the active wizard step, tree, and session title fit on mobile', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await mockLearner(page);
    await page.goto('/roadmaps');
    await page.getByTestId('hub-create-roadmap-btn').click();
    const wizard = page.getByTestId('wizard-dialog-container');
    const step = wizard.getByTestId('wizard-step-btn-4');
    await step.evaluate(button => button.click());
    await expect(step).toHaveAttribute('aria-current', 'step');
    await expect(step).toBeInViewport();
    await wizard.getByTestId('add-task-btn').click();

    const tree = wizard.getByTestId('schedule-tree-view');
    const canvas = wizard.getByTestId('roadmap-tree-canvas');
    const controls = wizard.getByTestId('tree-canvas-controls');
    expect((await tree.boundingBox())!.height).toBeGreaterThanOrEqual(280);
    const canvasBox = (await canvas.boundingBox())!;
    expect((await controls.boundingBox())!.y).toBeGreaterThanOrEqual(canvasBox.y + canvasBox.height - 1);

    const heading = wizard.getByRole('heading', { name: 'Thời gian biểu đề xuất' });
    expect((await heading.boundingBox())!.width).toBeGreaterThan(150);
    await wizard.getByTestId('view-mode-timeline-btn').click();
    const card = wizard.getByTestId('proposed-task-card-0');
    const title = card.getByTestId('task-title-input-0');
    const badge = card.getByText(/\d+ Pomodoro/);
    await expect(title).toHaveCSS('font-size', '16px');
    const titleBox = (await title.boundingBox())!;
    expect((await badge.boundingBox())!.y).toBeGreaterThanOrEqual(titleBox.y + titleBox.height);
  });

  test('returning to the schedule on mobile shows today again', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await page.clock.setFixedTime(new Date(testTime));
    await mockLearner(page);
    await page.goto('/schedule');
    const days = page.getByRole('group', { name: 'Chọn ngày trong tuần' });
    const todayButton = days.locator('button[aria-current="date"]');
    await expect(todayButton).toHaveAttribute('aria-pressed', 'true');
    await days.getByRole('button', { name: /^Thứ Hai/ }).click();
    await page.getByRole('button', { name: 'Tùy chọn', exact: true }).click();
    await page.getByRole('link', { name: 'Giờ rảnh', exact: true }).filter({ visible: true }).click();
    await page.waitForURL(/\/availability/);
    await page.goBack();
    await expect(todayButton).toHaveAttribute('aria-pressed', 'true');
  });

  test('finishing a mobile session keeps its note and the next start action accessible', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await page.clock.setFixedTime(new Date(testTime));
    await mockLearner(page);
    await page.goto('/workspace');
    const start = page.getByTestId('start-session-btn').filter({ visible: true });
    await start.click();
    await expect(page.getByText(/Phiên tiêu chuẩn/)).toBeVisible();
    await page.getByTestId('open-early-stop-btn').filter({ visible: true }).click();
    const dialog = page.getByTestId('finalize-session-dialog');
    const note = dialog.getByTestId('finalize-takeaway-textarea');
    await expect(note).toHaveCSS('font-size', '16px');
    const noteBox = (await note.boundingBox())!;
    const bodyBox = (await dialog.locator('.ff-dialog-body').boundingBox())!;
    expect(noteBox.y + noteBox.height).toBeLessThanOrEqual(bodyBox.y + bodyBox.height);
    await dialog.getByTestId('confirm-early-stop-checkbox').check();
    await note.fill('Đã kiểm tra dữ liệu đầu vào trước khi chạy các tình huống thực hành.');
    await dialog.getByTestId('submit-finalize-btn').click();
    const toast = page.getByTestId('global-toast-card');
    await expect(toast).toHaveCount(1);
    await expect(toast).toContainText('Đã hoàn tất phiên học');
    expect((await toast.boundingBox())!.y).toBeLessThan(80);
    await start.click({ trial: true });
  });
});

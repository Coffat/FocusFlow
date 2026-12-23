import { expect, Page, test } from '@playwright/test';

const roadmapId = 'roadmap-detail';
const proposalId = 'proposal-detail';
const title = 'Học phân tích dữ liệu';
const description = 'Mục tiêu chi tiết chỉ xuất hiện trong tab Mục tiêu.';
const taskDescription = 'Tóm tắt phương pháp kiểm chứng dữ liệu đầu vào.';

async function mockRoadmap(page: Page, status: 'ACTIVE' | 'PAUSED' = 'ACTIVE') {
  const profile = {
    id: 'learner-detail', full_name: 'Người học', email: 'detail@example.test',
    timezone: 'Asia/Ho_Chi_Minh', role: 'LEARNER', tier: 'FREE',
  };
  const roadmap = { id: roadmapId, title, description, status, target_date: '2027-01-26' };
  const milestones = [
    { id: 'intro', sequence_order: 1, title: 'Chuẩn bị', phase_name: 'Nền tảng', phase_order: 1, status: 'COMPLETED' },
    { id: 'practice', sequence_order: 2, title: 'Thực hành', phase_name: 'Ứng dụng', phase_order: 2, status: 'APPROVED' },
    { id: 'legacy', sequence_order: 3, title: 'Ôn tập bổ sung', status: 'APPROVED' },
  ];
  const task = (id: string, milestoneId: string, name: string, status: string) => ({
    task_id: id, milestone_id: milestoneId, title: name, status,
    estimated_minutes: 45, scheduled_date: '2027-01-12', task_type: 'PRACTICE',
  });
  const practiceTasks = Array.from({ length: 12 }, (_, i) =>
    task(`practice-${i + 1}`, 'practice', `Bài thực hành ${i + 1}`, 'TODO'));
  const scheduledTasks = [
    task('intro-1', 'intro', 'Đọc đề bài', 'COMPLETED'),
    { ...practiceTasks[0], description: taskDescription, learning_resources: [
      { title: 'Hướng dẫn thực hành', url: 'https://example.test/docs', type: 'DOCS' },
    ] },
    ...practiceTasks.slice(1),
    task('legacy-1', 'legacy', 'Xem lại kết quả', 'TODO'),
  ];
  const proposalTasks = [task('draft-1', 'practice', 'Bài tập trong bản nháp', 'TODO')];
  const proposal = {
    id: proposalId, roadmap_id: roadmapId, status: 'DRAFT', is_valid: true,
    tasks: proposalTasks, dependencies: [], violations: [], has_soft_overflow: true,
    soft_overflow_warnings: [
      { task_title: proposalTasks[0].title, scheduled_date: '2027-01-12', overflow_minutes: 15, message: 'Nới giờ cuối ngày' },
    ],
    is_partial_schedule: true,
    diff_summary: { preserved_completed_tasks_count: 1, replaced_tasks_count: 12, inserted_tasks_count: 1 },
  };
  const officialSchedule = { id: 'official-detail', total_sessions: 14, total_planned_minutes: 630 };
  const applyRequests: unknown[] = [];

  await page.route('**/api/v1/**', async route => {
    const pathname = new URL(route.request().url()).pathname;
    if (pathname === '/api/v1/auth/me' || pathname === '/api/v1/users/profile') {
      return route.fulfill({ json: profile });
    }
    if (pathname.includes('/notes')) return route.fulfill({ json: [] });
    if (pathname === '/api/v1/tasks') {
      return route.fulfill({ json: scheduledTasks });
    }
    if (pathname === '/api/v1/roadmaps') {
      return route.fulfill({ json: [roadmap] });
    }
    if (pathname === `/api/v1/roadmaps/${roadmapId}`) {
      return route.fulfill({ json: {
        ...roadmap,
        milestones,
        scheduled_tasks: scheduledTasks,
        official_schedule: officialSchedule,
        current_draft_proposal: applyRequests.length ? null : proposal,
      } });
    }
    if (pathname === `/api/v1/roadmaps/${roadmapId}/proposals/${proposalId}/apply` &&
      route.request().method() === 'POST') {
      applyRequests.push(route.request().postDataJSON());
      return route.fulfill({ json: {
        total_sessions: 14, total_planned_minutes: 630, official_schedule: officialSchedule,
      } });
    }
    return route.fulfill({ json: {} });
  });

  return applyRequests;
}

test('Roadmap Hub mở trực tiếp lịch chính thức, phân trang và thu gọn học liệu', async ({ page }) => {
  await mockRoadmap(page);
  await page.goto('/roadmaps');

  for (const [width, view] of [[1024, 'Dạng lưới'], [375, 'Dạng danh sách'], [768, 'Dạng lưới']] as const) {
    await page.setViewportSize({ width, height: 800 });
    await page.emulateMedia({ colorScheme: width === 768 ? 'dark' : 'light' });
    await page.getByTitle(view).click();
    await page.getByRole('link', { name: view === 'Dạng lưới' ? 'Xem tiến độ và cột mốc' : 'Chi tiết →' }).click();
    await expect(page.getByRole('heading', { name: title, level: 1 })).toBeVisible();
    await expect(page.getByTestId('go-to-workspace-btn')).toBeInViewport();
    await page.getByTestId('open-management-dialog-btn').click();
    await expect(page.getByRole('tab', { name: 'Lịch học' })).toHaveAttribute('aria-selected', 'true');
    await expect(page.getByTestId('spatiotemporal-schedule-panel')).toHaveCount(0);

    const picker = page.getByTestId('official-milestone-select');
    await expect(picker).toHaveValue('practice');
    await expect(picker.locator('optgroup')).toHaveCount(3);
    await expect(page.getByTestId(/^official-task-item-/)).toHaveCount(10);
    await expect(page.getByText(taskDescription)).toBeHidden();
    await page.getByTestId('official-task-item-practice-1').locator('summary').click();
    await expect(page.getByText(taskDescription)).toBeVisible();
    await expect(page.getByTestId('official-task-resources-practice-1').getByText('Hướng dẫn thực hành')).toBeVisible();
    await page.getByRole('button', { name: 'Sau', exact: true }).click();
    await expect(page.getByTestId(/^official-task-item-/)).toHaveCount(2);
    await picker.selectOption('legacy');
    await expect(page.getByTestId('official-task-item-legacy-1')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Sau', exact: true })).toHaveCount(0);

    const scheduleTab = page.getByRole('tab', { name: 'Lịch học' });
    await scheduleTab.focus();
    await scheduleTab.press('Home');
    await expect(page.getByRole('tab', { name: 'Mục tiêu' })).toBeFocused();
    await expect(page.getByText(description)).toBeVisible();
    const overflow = () => page.evaluate(() => {
      const width = document.documentElement.clientWidth;
      if (document.documentElement.scrollWidth <= width) return [];
      return Array.from(document.querySelectorAll('body *'))
        .filter(element => element.getBoundingClientRect().right > width + 1)
        .slice(0, 8)
        .map(element => element.tagName.toLowerCase() + '.' + element.getAttribute('class'));
    });
    await expect.poll(overflow, { message: `Tràn ngang ở ${width}px` }).toEqual([]);
    await page.keyboard.press('Escape');
    await page.getByTestId('back-to-roadmaps-hub').click();
  }
});

test('đường dẫn điều chỉnh mở bản nháp và áp dụng sau khi xác nhận đủ cảnh báo', async ({ page }) => {
  const applyRequests = await mockRoadmap(page);
  await page.goto(`/roadmaps/${roadmapId}?view=draft`);
  await expect(page.getByRole('tab', { name: 'Lịch học' })).toHaveAttribute('aria-selected', 'true');
  const draft = page.getByRole('button', { name: 'Bản nháp', exact: true });
  await expect(draft).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByTestId('official-schedule-card')).toBeHidden();
  await expect(page.getByTestId('spatiotemporal-schedule-panel')).toBeHidden();

  await page.getByRole('button', { name: 'Lịch chính thức', exact: true }).click();
  await expect(page.getByTestId('official-schedule-card')).toBeVisible();
  await draft.click();

  const apply = page.getByRole('button', { name: 'Áp dụng lịch', exact: true });
  await expect(apply).toBeDisabled();
  await page.getByTestId('confirm-soft-overflow-checkbox').check();
  await expect(apply).toBeDisabled();
  await page.getByTestId('confirm-partial-schedule-checkbox').check();
  await expect(apply).toBeEnabled();
  expect(applyRequests).toHaveLength(0);
  await apply.click();
  await expect(page.getByTestId('official-schedule-card')).toBeVisible();
  await expect(draft).toHaveCount(0);
  expect(applyRequests).toEqual([expect.objectContaining({
    confirm_soft_overflow: true, confirm_partial_schedule: true,
  })]);
});

for (const state of ['ACTIVE', 'PAUSED'] as const) {
  test(`chi tiết lộ trình trên điện thoại mở đúng hộp thoại khi ${state}`, async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 800 });
    await mockRoadmap(page, state);
    await page.goto(`/roadmaps/${roadmapId}`);
    await page.getByLabel('Tùy chọn lộ trình').click();
    const pause = state === 'ACTIVE';
    const action = page.getByTestId(pause ? 'detail-pause-roadmap-btn' : 'detail-resume-roadmap-btn');
    await expect(action).toBeInViewport();
    await action.click();
    await expect(page.getByRole('dialog').last()).toContainText(
      pause ? /Tạm dừng lộ trình/i : /Tiếp tục lộ trình/i,
    );
  });
}

test('đi thẳng từ điều hướng tới giờ rảnh và chọn phiên 25 phút', async ({ page }) => {
  await mockRoadmap(page);
  for (const width of [375, 768, 1024, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto('/roadmaps');
    if (width < 1024) {
      await page.getByLabel('Mở menu điều hướng').click();
      await page.getByTestId('mobile-menu-availability-link').click();
    } else {
      const nav = page.getByRole('navigation', { name: 'Điều hướng chính' });
      await expect(nav).toBeInViewport();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      await nav.getByRole('link', { name: 'Thời gian rảnh' }).click();
    }
    await expect(page).toHaveURL(/\/availability$/);
    const select = page.getByTestId('min-session-select');
    await select.selectOption('25');
    await expect(select).toHaveValue('25');
  }
});

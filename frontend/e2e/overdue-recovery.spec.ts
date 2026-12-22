import { expect, test } from '@playwright/test';

test('chọn lý do trễ, theo dõi AI rồi xem cách học bù trước khi áp dụng', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  const roadmap = {
    id: 'docker', title: 'Docker căn bản', status: 'ACTIVE', target_date: '2027-02-20',
    weekly_reschedule_budget: 3, weekly_reschedule_remaining: 3,
  };
  const late = {
    id: 'late', task_id: 'late', title: 'Viết Dockerfile đầu tiên', roadmap_id: 'docker', roadmap_title: roadmap.title,
    milestone_id: 'm1', status: 'TODO', is_overdue: true, estimated_minutes: 45, scheduled_date: '2020-01-06',
    scheduled_start: '2020-01-06T12:00:00Z', scheduled_end: '2020-01-06T13:00:00Z',
    predecessor_ids: [], reschedule_count: 0, learning_resources: [],
  };
  const jobs: unknown[] = [];
  let generated = false;
  const draft = {
    id: 'draft', roadmap_id: 'docker', status: 'DRAFT', is_valid: true, proposal_type: 'AI_RECOVERY',
    tasks: [{ ...late, scheduled_date: '2026-12-23' }], dependencies: [], violations: [],
    schedule_blocks: [{
      task_id: late.id, sequence_in_task: 1, block_date: '2026-12-23',
      scheduled_start: '2026-12-23T19:00:00', scheduled_end: '2026-12-23T19:45:00',
      scheduled_duration_minutes: 45,
    }],
    diff_summary: {
      is_reschedule: true, unchanged_tasks_count: 28,
      moved_tasks: [{ task_id: 'late', title: late.title, old_start: '2026-12-15T19:00:00', new_start: '2026-12-23T19:00:00', reason: 'OVERDUE_OR_UNSCHEDULED' }],
      recovery: {
        strategy_title: 'Giảm tải và chia nhỏ buổi học',
        placement_rationale: 'Nội dung gần đây khó hơn dự kiến nên mỗi buổi được rút ngắn để bạn tiếp thu nhẹ nhàng hơn.',
        daily_load_percent: 75, light_load_relaxed: false, session_minutes: 25, unscheduled_count: 0,
        window_days: 14, window_minutes_before: 270, window_minutes_after: 330, deadline_slip_days: 0,
        weekly_reschedules_left_after_apply: 2, next_session_start: '2026-12-23T19:00:00',
      },
    },
  };
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    const url = new URL(request.url());
    switch (url.pathname) {
      case '/api/v1/auth/me':
      case '/api/v1/users/profile':
        return route.fulfill({ json: { id: 'learner', full_name: 'Người học', role: 'LEARNER', tier: 'FREE', timezone: 'Asia/Ho_Chi_Minh' } });
      case '/api/v1/roadmaps':
        return route.fulfill({ json: [roadmap] });
      case '/api/v1/tasks':
        return route.fulfill({ json: [late] });
      case '/api/v1/tasks/schedule/week':
        return route.fulfill({ json: { week_start: url.searchParams.get('week_start'), external_busy_blocks: [], availability_windows: [],
          items: [{ block_id: 'b', block_type: 'STUDY', block_date: url.searchParams.get('week_start'), roadmap_id: 'docker', roadmap_title: roadmap.title,
            roadmap_status: 'ACTIVE', task_id: 'late', task: late, start_time: `${url.searchParams.get('week_start')}T19:00:00`,
            end_time: `${url.searchParams.get('week_start')}T20:00:00`, scheduled_duration_minutes: 60, block_status: 'SCHEDULED', sync_status: 'NOT_SYNCED' }] } });
      case '/api/v1/roadmaps/docker/overdue-revise-jobs':
        jobs.push({ body: request.postDataJSON(), key: Boolean(request.headers()['idempotency-key']) });
        return route.fulfill({ status: 202, json: { job_id: 'job', roadmap_id: 'docker', job_type: 'OVERDUE_RECOVERY', status: 'RESERVED', stream_url: '/api/v1/roadmaps/jobs/job/stream' } });
      case '/api/v1/roadmaps/jobs/job/stream':
        generated = true;
        return route.fulfill({ status: 200, contentType: 'text/event-stream',
          body: `id: 1\nevent: completed\ndata: ${JSON.stringify({ stage: 'COMPLETED', progress: 100, proposal_id: 'draft', delta_text: 'Đã có đề xuất dời lịch để bạn xem.' })}\n\n` });
      case '/api/v1/roadmaps/docker':
        return route.fulfill({ json: { ...roadmap, milestones: [{ id: 'm1', sequence_order: 1, title: 'Nền tảng', status: 'APPROVED' }],
          scheduled_tasks: [late], official_schedule: { id: 'o', total_sessions: 29, total_planned_minutes: 1740 }, current_draft_proposal: generated ? draft : null } });
      case '/api/v1/roadmaps/docker/proposals/current':
        return route.fulfill(generated ? { json: draft } : { status: 404, json: { code: 'NOT_FOUND', message: 'x' } });
      default:
        return route.fulfill({ json: [] });
    }
  });

  await page.goto('/schedule');
  await page.getByTestId('open-adaptation-dialog-btn').click();
  const reason = page.getByTestId('disruption-HARDER_THAN_EXPECTED');
  await reason.click();
  await expect(reason).toHaveAttribute('aria-pressed', 'true');
  if (process.env['SHOTS']) await page.screenshot({ path: `${process.env['SHOTS']}/dialog.png` });
  await page.getByRole('button', { name: /Dời lịch hợp lý bằng AI \(1 lượt AI\)/ }).click();

  await expect(page).toHaveURL(/\/roadmaps\/docker\?view=draft/);
  expect(jobs).toEqual([{ body: { disruption_category: 'HARDER_THAN_EXPECTED' }, key: true }]);
  const card = page.getByTestId('recovery-strategy');
  await expect(card).toContainText('Giảm tải và chia nhỏ buổi học');
  await expect(card).toContainText('75% trong 14 ngày tới');
  await expect(card).toContainText('2 lượt sau khi áp dụng');
  await expect(page.getByTestId('diff-moved-count')).toContainText('1 buổi');
  await expect(page.getByTestId('recovery-duration')).toHaveText('45 phút');
  const dialog = page.getByRole('dialog', { name: 'Xem lại lịch học bù' });
  await expect(dialog).toBeVisible();
  for (const width of [1440, 1024, 820, 768, 390, 375]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(dialog.getByRole('tablist')).toHaveCount(0);
    await expect(page.getByTestId('moved-sessions-list')).toBeInViewport();
    await expect(page.getByTestId('apply-proposal-btn')).toBeInViewport();
    await expect(card.locator('p')).toBeHidden();
    await expect.poll(() => dialog.evaluate(el => {
      const box = el.getBoundingClientRect();
      return Math.abs(box.left + box.width / 2 - window.innerWidth / 2);
    })).toBeLessThan(10);
    expect(await dialog.locator('.p-dialog-content').evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    if (process.env['SHOTS']) await page.screenshot({ path: `${process.env['SHOTS']}/draft-${width}.png` });
  }
  await card.getByText('Vì sao lịch thay đổi?').click();
  await expect(card.locator('p')).toBeVisible();
  await expect(page.getByTestId('apply-proposal-btn')).toBeInViewport();
  await dialog.getByRole('button', { name: 'Để sau' }).click();
  await page.getByTestId('open-management-dialog-btn').click();
  await expect(page.getByRole('tab', { name: 'Lịch học' })).toBeVisible();
  await page.keyboard.press('Escape');
  await page.getByTestId('floating-draft-review-btn').click();
  await expect(dialog).toBeVisible();
});

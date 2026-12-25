import { Page, expect, test } from '@playwright/test';

const roadmap = {
  id: 'docker', title: 'Docker căn bản', status: 'ACTIVE', target_date: '2027-02-20', is_dormant: true, idle_days: 12,
  reset_ritual_count: 0, weekly_reschedule_budget: 3, weekly_reschedule_remaining: 3,
};
const task = {
  id: 'long', task_id: 'long', title: 'Viết Dockerfile đầu tiên', roadmap_id: 'docker', roadmap_title: roadmap.title,
  milestone_id: 'm1', status: 'TODO', is_overdue: false, estimated_minutes: 60, scheduled_date: '2027-01-10',
  scheduled_start: '2027-01-10T12:00:00Z', scheduled_end: '2027-01-10T13:00:00Z',
  predecessor_ids: [], reschedule_count: 0, learning_resources: [],
};
const moved = [{ task_id: 'long', title: task.title, old_start: '2027-01-10T19:00:00', new_start: '2027-01-08T19:00:00', reason: '' }];
const draft = (extra: object) => ({
  id: 'draft', roadmap_id: 'docker', status: 'DRAFT', is_valid: true, tasks: [task], dependencies: [], violations: [],
  schedule_blocks: [], diff_summary: { is_reschedule: true, unchanged_tasks_count: 28, moved_tasks: moved, ...extra },
});

async function mockApi(page: Page, handlers: Record<string, (body: unknown) => { status?: number; json?: unknown; sse?: string }>) {
  let current: object | null = null;
  await page.route('**/api/v1/**', route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const handler = handlers[path];
    if (handler) {
      const result = handler(request.method() === 'POST' ? request.postDataJSON() : null);
      if (result.sse) return route.fulfill({ status: 200, contentType: 'text/event-stream', body: result.sse });
      return route.fulfill({ status: result.status ?? 200, json: result.json });
    }
    switch (path) {
      case '/api/v1/auth/me':
      case '/api/v1/users/profile':
        return route.fulfill({ json: { id: 'learner', full_name: 'Người học', role: 'LEARNER', tier: 'FREE', timezone: 'Asia/Ho_Chi_Minh' } });
      case '/api/v1/roadmaps': return route.fulfill({ json: [roadmap] });
      case '/api/v1/tasks': return route.fulfill({ json: [task] });
      case '/api/v1/roadmaps/docker':
        return route.fulfill({ json: { ...roadmap, milestones: [{ id: 'm1', sequence_order: 1, title: 'Nền tảng', status: 'APPROVED' }],
          scheduled_tasks: [task], official_schedule: { id: 'o', total_sessions: 29, total_planned_minutes: 1740 }, current_draft_proposal: current } });
      case '/api/v1/roadmaps/docker/proposals/current':
        return route.fulfill(current ? { json: current } : { status: 404, json: { code: 'NOT_FOUND', message: 'x' } });
      default: return route.fulfill({ json: [] });
    }
  });
  return { setDraft: (value: object) => { current = value; } };
}

async function checkWidths(page: Page, name: string) {
  for (const width of [375, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    const content = page.locator('.p-dialog-content').last();
    expect(await content.evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
    if (process.env['SHOTS']) await page.screenshot({ path: `${process.env['SHOTS']}/${name}-${width}.png` });
  }
}

test('thử nhịp học khác rồi xem kết quả trước khi áp dụng', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  const bodies: unknown[] = [];
  const api = await mockApi(page, {
    '/api/v1/roadmaps/docker/what-if-simulations': body => {
      bodies.push(body);
      const result = draft({ what_if: {
        daily_minutes: 90, target_date: null, current_end_date: '2027-02-10', projected_end_date: '2027-01-31',
        end_date_shift_days: -10, days_before_target: 20, unscheduled_count: 0, study_days_count: 20, fits_current_availability: false,
      } });
      api.setDraft(result);
      return { status: 201, json: result };
    },
  });
  await page.goto('/roadmaps/docker');
  await page.getByLabel('Tùy chọn lộ trình').click();
  await page.getByTestId('open-what-if-btn').click();
  await page.getByLabel('Số phút học mỗi ngày').fill('90');
  await checkWidths(page, 'what-if-form');
  await page.getByTestId('what-if-submit').click();
  await expect(page.getByRole('dialog', { name: 'Kết quả thử nhịp học' })).toBeVisible();
  await expect(page.getByTestId('what-if-result')).toContainText('Sớm hơn lịch hiện tại 10 ngày');
  await expect(page.getByTestId('what-if-availability-note')).toBeVisible();
  await expect(page.getByTestId('apply-proposal-btn')).toBeInViewport();
  await expect(page.getByTestId('apply-proposal-btn')).toBeDisabled();
  expect(bodies).toEqual([{ daily_minutes: 90, target_date: null, replace_existing_draft: false }]);
  await checkWidths(page, 'what-if-result');
});

test('bắt đầu lại lộ trình bị gián đoạn bằng kế hoạch nhẹ', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  const bodies: unknown[] = [];
  const api = await mockApi(page, {
    '/api/v1/roadmaps/docker/reset-ritual-jobs': body => {
      bodies.push(body);
      return { status: 202, json: { job_id: 'job', stream_url: '/api/v1/roadmaps/jobs/job/stream' } };
    },
    '/api/v1/roadmaps/jobs/job/stream': () => {
      api.setDraft(draft({ reset: {
        plan_title: 'Trở lại từng bước', rationale: 'Tuần đầu nhẹ để bạn lấy lại nhịp.', idle_days: 12, light_daily_minutes: 30,
        light_days: 7, first_week_minutes: 120, deferred_milestones: [], target_date: null, projected_end_date: '2027-02-15',
        unscheduled_count: 0, next_session_start: '2027-01-08T19:00:00',
      } }));
      return { sse: `id: 1\nevent: completed\ndata: ${JSON.stringify({ stage: 'COMPLETED', progress: 100, proposal_id: 'draft' })}\n\n` };
    },
  });
  await page.goto('/roadmaps/docker');
  await expect(page.getByTestId('dormant-notice')).toContainText('12 ngày');
  if (process.env['SHOTS']) await page.screenshot({ path: `${process.env['SHOTS']}/dormant-1280.png` });
  await page.getByTestId('open-reset-ritual-btn').click();
  await page.getByText('Bận việc hoặc việc trường').click();
  await checkWidths(page, 'reset-form');
  await page.getByTestId('reset-submit').click();
  await expect(page.getByRole('dialog', { name: 'Xem lại kế hoạch học lại' })).toBeVisible();
  await expect(page.getByTestId('reset-result')).toContainText('Trở lại từng bước');
  expect(bodies).toEqual([{ strategy: 'LIGHT_REBOOT', disruption_category: 'LEGITIMATE_WORK_SCHOOL', target_date: null }]);
  await checkWidths(page, 'reset-result');
});

test('chia nhiệm vụ dài thành bước nhỏ từ gợi ý AI', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  const saved: unknown[] = [];
  await mockApi(page, {
    '/api/v1/tasks/long/micro-step-suggestions': () => ({ json: {
      steps: [{ title: 'Đọc ví dụ mẫu', description: null, estimated_minutes: 15 }, { title: 'Viết bản đầu tiên', description: null, estimated_minutes: 25 }],
      rationale: 'Bắt đầu bằng phần dễ nhất.', remaining_minutes: 20,
    } }),
    '/api/v1/tasks/long/micro-steps': body => {
      saved.push(body);
      return { status: 201, json: { steps: [{ ...task, id: 's1' }, { ...task, id: 's2' }], original_task: task } };
    },
  });
  await page.goto('/tasks');
  await page.getByText(task.title).first().click();
  await page.getByTestId('inspector-split-btn').click();
  await page.getByTestId('micro-steps-suggest').click();
  await expect(page.getByTestId('micro-steps-rationale')).toContainText('phần dễ nhất');
  expect(saved).toEqual([]);
  await checkWidths(page, 'micro-steps');
  await page.getByTestId('micro-steps-submit').click();
  await expect(page.getByTestId('micro-steps-dialog').getByRole('dialog')).toHaveCount(0);
  expect(saved).toHaveLength(1);
});

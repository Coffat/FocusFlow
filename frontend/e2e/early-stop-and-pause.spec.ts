import { test, expect, APIRequestContext, Page } from '@playwright/test';
import { buildUniformEveningWeeklySchedule } from './helpers/availability.helper';
import { E2E_CSRF_HEADERS, registerUserWithOtp } from './helpers/otp-auth.helper';

const BACKEND_API_URL = process.env['BACKEND_API_URL'] || 'http://127.0.0.1:3000/api/v1';

function isoDate(offsetDays = 0): string {
  const now = new Date();
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offsetDays);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

async function seedLearnerWithRoadmap(
  page: Page,
  request: APIRequestContext
): Promise<{ roadmapId: string; taskId: string }> {
  const suffix = `${Date.now()}.${Math.floor(Math.random() * 100000)}`;
  const reg = await registerUserWithOtp(request, {
    fullName: 'E2E Early Stop',
    email: `e2e.earlystop.${suffix}@focusflow.vn`,
    password: 'Password123!',
    backendApiUrl: BACKEND_API_URL,
  });
  expect(reg.ok(), await reg.text()).toBeTruthy();

  const availability = await request.put(`${BACKEND_API_URL}/availabilities/me`, {
    headers: E2E_CSRF_HEADERS,
    data: {
      mode: 'MODE_A',
      calendar_integration_mode: 'NONE',
      min_session_minutes: 30,
      weekly_schedule: buildUniformEveningWeeklySchedule(),
    },
  });
  expect(availability.ok(), await availability.text()).toBeTruthy();

  const created = await request.post(`${BACKEND_API_URL}/roadmaps`, {
    headers: E2E_CSRF_HEADERS,
    data: {
      title: `Early stop ${suffix}`,
      description: 'Kiểm chứng dừng sớm và tạm dừng lộ trình',
      prior_knowledge_level: 'BEGINNER',
      start_date: isoDate(),
      target_date: isoDate(21),
    },
  });
  expect(created.status(), await created.text()).toBe(201);
  const { id: roadmapId } = (await created.json()) as { id: string };

  const task = (title: string, start: string, end: string) => ({
    milestone_sequence_order: 1,
    title,
    description: title,
    task_type: 'PRACTICE',
    estimated_minutes: 60,
    scheduled_date: isoDate(),
    scheduled_start: new Date(`${isoDate()}T${start}:00`).toISOString(),
    scheduled_end: new Date(`${isoDate()}T${end}:00`).toISOString(),
  });
  const proposal = await request.post(`${BACKEND_API_URL}/roadmaps/${roadmapId}/proposals/manual`, {
    headers: E2E_CSRF_HEADERS,
    data: {
      milestones: [
        { sequence_order: 1, title: 'Cột mốc 1', description: 'M1', estimated_effort_minutes: 120 },
      ],
      tasks: [task('Bài học A', '19:00', '20:00'), task('Bài học B', '20:00', '21:00')],
      dependencies: [],
    },
  });
  expect(proposal.status(), await proposal.text()).toBe(201);
  const { id: proposalId } = (await proposal.json()) as { id: string };
  const applied = await request.post(
    `${BACKEND_API_URL}/roadmaps/${roadmapId}/proposals/${proposalId}/apply`,
    {
      headers: E2E_CSRF_HEADERS,
      data: { confirm_soft_overflow: true, confirm_warnings: true, confirm_partial_schedule: true },
    }
  );
  expect(applied.status(), await applied.text()).toBe(200);

  const tasks = (await (await request.get(`${BACKEND_API_URL}/tasks`)).json()) as Array<{
    id: string;
    title: string;
  }>;
  const taskId = tasks.find((t) => t.title === 'Bài học A')!.id;
  await page.context().addCookies((await request.storageState()).cookies);
  return { roadmapId, taskId };
}

async function startSession(request: APIRequestContext, taskId: string): Promise<void> {
  const res = await request.post(`${BACKEND_API_URL}/sessions/start`, {
    headers: E2E_CSRF_HEADERS,
    data: { task_ids: [taskId], session_mode: 'STANDARD', planned_minutes: 25 },
  });
  expect(res.status(), await res.text()).toBe(201);
}

async function pauseFromDetail(page: Page, roadmapId: string): Promise<number> {
  await page.goto(`/roadmaps/${roadmapId}`, { waitUntil: 'networkidle' });
  const pauseBtn = page.getByTestId('detail-pause-roadmap-btn');
  await page.locator('summary[aria-label="Tùy chọn lộ trình"]').click();
  await pauseBtn.click();
  const response = page.waitForResponse((r) => r.url().endsWith(`/${roadmapId}/pause`));
  await page.getByTestId('hub-pause-confirm-btn').click();
  return (await response).status();
}

test('Dừng sớm phải có ghi chú, sau đó tạm dừng được lộ trình', async ({ page, request }) => {
  const { roadmapId, taskId } = await seedLearnerWithRoadmap(page, request);
  await startSession(request, taskId);

  expect(await pauseFromDetail(page, roadmapId)).toBe(409);
  await expect(page.getByTestId('hub-pause-error-banner')).toContainText('phiên học');

  await page.goto('/workspace', { waitUntil: 'networkidle' });
  await page.getByTestId('open-early-stop-btn').click();
  const submit = page.getByTestId('submit-finalize-btn');
  await expect(submit).toBeDisabled();
  await page.getByTestId('confirm-early-stop-checkbox').check();
  await expect(submit).toBeDisabled();
  await expect(page.getByTestId('takeaway-requirement')).toContainText('30 ký tự');
  await page
    .getByTestId('finalize-takeaway-textarea')
    .fill('Đã hiểu vì sao phải ghi chú trước khi kết thúc phiên học.');
  await expect(submit).toBeEnabled();
  await submit.click();
  await expect(page.getByTestId('session-finalized-banner')).toBeVisible();

  expect(await pauseFromDetail(page, roadmapId)).toBe(200);
});

test('Dừng sớm được khi nhiệm vụ đã tick hoàn thành trong phiên', async ({ page, request }) => {
  const { taskId } = await seedLearnerWithRoadmap(page, request);
  await startSession(request, taskId);
  const done = await request.post(`${BACKEND_API_URL}/tasks/${taskId}/complete`, {
    headers: E2E_CSRF_HEADERS,
  });
  expect(done.ok(), await done.text()).toBeTruthy();

  await page.goto('/workspace', { waitUntil: 'networkidle' });
  await page.getByTestId('open-early-stop-btn').click();
  await page.getByTestId('confirm-early-stop-checkbox').check();
  await page
    .getByTestId('finalize-takeaway-textarea')
    .fill('Đã hiểu cách kết thúc phiên học khi nhiệm vụ đã được đánh dấu xong.');
  const response = page.waitForResponse((r) => r.url().endsWith('/finalize'));
  await page.getByTestId('submit-finalize-btn').click();
  const res = await response;
  expect(res.status(), await res.text()).toBe(200);
  await expect(page.getByTestId('session-finalized-banner')).toBeVisible();
});

test('Thoát phiên không ghi chú thì phiên chưa kết thúc và mở lại được', async ({ page, request }) => {
  const { taskId } = await seedLearnerWithRoadmap(page, request);
  await startSession(request, taskId);

  await page.goto('/workspace', { waitUntil: 'networkidle' });
  await page.getByTestId('open-early-stop-btn').click();
  await page.getByTestId('exit-session-btn').click();
  await expect(page).toHaveURL(/\/dashboard/);

  const active = await request.get(`${BACKEND_API_URL}/sessions/active`);
  expect(((await active.json()) as { status: string }).status).toBe('IN_PROGRESS');
  await page.goto('/workspace', { waitUntil: 'networkidle' });
  await expect(page.getByTestId('open-early-stop-btn')).toBeVisible();
});

import { buildUniformEveningWeeklySchedule } from './helpers/availability.helper';
import { test, expect, Page, APIRequestContext } from '@playwright/test';
import { E2E_CSRF_HEADERS, registerUserWithOtp } from './helpers/otp-auth.helper';

const BACKEND_API_URL = process.env['BACKEND_API_URL'] || 'http://127.0.0.1:3000/api/v1';

interface ApiRoadmapRecord {
  id: string;
  title: string;
  status: string;
}

interface ApiDashboardSummaryRecord {
  active_roadmaps?: Array<{
    id: string;
    title: string;
  }>;
}


/**
 * Registers a fresh isolated learner via the real backend API, configures valid
 * availability so scheduling prerequisites pass, and transfers the real HttpOnly
 * session cookies into the Playwright browser context.
 */
async function registerAndSetupLearner(
  page: Page,
  request: APIRequestContext,
  tag: string
): Promise<{ email: string }> {
  const uniqueSuffix = `${Date.now()}.${Math.floor(Math.random() * 100000)}`;
  const email = `e2e.sync.${tag}.${uniqueSuffix}@focusflow.vn`;
  const password = 'Password123!';

  const regRes = await registerUserWithOtp(request, {
    fullName: `E2E Sync Learner ${tag}`,
    email,
    password,
    backendApiUrl: BACKEND_API_URL,
  });
  expect(regRes.ok(), `Register failed (${regRes.status()}): ${await regRes.text()}`).toBeTruthy();

  const availRes = await request.put(`${BACKEND_API_URL}/availabilities/me`, {
    headers: E2E_CSRF_HEADERS,
    data: {
      mode: 'MODE_A',
      calendar_integration_mode: 'NONE',
      min_session_minutes: 30,
      weekly_schedule: buildUniformEveningWeeklySchedule(),
    },
  });
  expect(
    availRes.ok(),
    `Availability setup failed (${availRes.status()}): ${await availRes.text()}`
  ).toBeTruthy();

  const storageState = await request.storageState();
  await page.context().addCookies(storageState.cookies);

  return { email };
}

async function fetchBackendRoadmaps(request: APIRequestContext): Promise<ApiRoadmapRecord[]> {
  const res = await request.get(`${BACKEND_API_URL}/roadmaps`);
  expect(res.ok(), `GET /roadmaps failed (${res.status()})`).toBeTruthy();
  return (await res.json()) as ApiRoadmapRecord[];
}

async function fetchBackendDashboardSummary(
  request: APIRequestContext
): Promise<ApiDashboardSummaryRecord> {
  const res = await request.get(`${BACKEND_API_URL}/evaluation/dashboard-summary`);
  expect(res.ok(), `GET /evaluation/dashboard-summary failed (${res.status()})`).toBeTruthy();
  return (await res.json()) as ApiDashboardSummaryRecord;
}

/**
 * Drives the real Roadmap Wizard UI through Step 1 (real POST /roadmaps),
 * Step 3 (add manual milestone), and Step 4 (add task + save manual plan via
 * real POST /roadmaps/{id}/proposals/manual), stopping right before clicking Apply.
 */
async function createManualDraftInWizard(
  page: Page,
  roadmapTitle: string
): Promise<{ roadmapId: string }> {
  await expect(page.getByTestId('wizard-dialog-container')).toBeVisible();

  // Step 1: Fill goal title & submit to real POST /api/v1/roadmaps
  const titleInput = page.getByTestId('goal-title-textarea');
  await expect(titleInput).toBeVisible();
  await titleInput.fill(roadmapTitle);

  const createResponsePromise = page.waitForResponse(
    res =>
      res.url().includes('/api/v1/roadmaps') &&
      res.request().method() === 'POST' &&
      !res.url().includes('/proposals') &&
      !res.url().includes('/milestones')
  );
  await page.getByTestId('goal-submit-btn').click();
  const createRes = await createResponsePromise;
  expect(createRes.status(), `POST /roadmaps failed: ${await createRes.text()}`).toBe(201);
  const createdBody = (await createRes.json()) as { id: string };
  expect(createdBody.id).toBeTruthy();

  // Step 3: Navigate to Milestones step via wizard stepper & add a manual milestone
  await page.getByTestId('wizard-step-btn-3').click();
  await expect(page.getByTestId('add-milestone-btn')).toBeVisible();
  await page.getByTestId('add-milestone-btn').click();
  await expect(page.getByTestId('milestone-title-input-0')).toBeVisible();
  await page.getByTestId('milestone-title-input-0').fill('Cột mốc 1: Nền tảng & Thực hành');

  // Step 4: Navigate to Schedule Proposal step, add a task, and save manual draft
  await page.getByTestId('wizard-step-btn-4').click();

  const manualFallbackBtn = page.getByTestId('step4-manual-fallback-btn');
  const addTaskBtn = page.getByTestId('add-task-btn');
  if (await manualFallbackBtn.isVisible().catch(() => false)) {
    await manualFallbackBtn.click();
  } else {
    await expect(addTaskBtn).toBeVisible();
    await addTaskBtn.click();
  }

  await expect(page.getByTestId('schedule-tree-view')).toBeVisible();
  await page.getByTestId('view-mode-timeline-btn').click();
  await expect(page.getByTestId('proposed-task-card-0')).toBeVisible();

  const manualProposalPromise = page.waitForResponse(
    res =>
      res.url().includes(`/api/v1/roadmaps/${createdBody.id}/proposals/manual`) &&
      res.request().method() === 'POST'
  );
  await page.getByTestId('update-proposal-btn').click();
  const manualProposalRes = await manualProposalPromise;
  expect(
    manualProposalRes.status(),
    `POST /proposals/manual failed: ${await manualProposalRes.text()}`
  ).toBe(201);

  await expect(page.getByTestId('apply-proposal-btn')).toBeEnabled();

  return { roadmapId: createdBody.id };
}

test.describe('Phase 3 Cross-Page E2E — Roadmap & Dashboard Real-Backend Sync', () => {
  test('TMP mobile', async ({ page, request }) => {
    const S='/private/tmp/claude-501/s/105417955030/scratchpad/';
    await registerAndSetupLearner(page, request, 'tmpnav');
    await page.goto('/roadmaps');
    await page.getByTestId('hub-create-roadmap-btn').click();
    const { roadmapId } = await createManualDraftInWizard(page, `TMP ${Date.now()}`);
    await page.getByTestId('apply-proposal-btn').click();
    await expect(page.getByTestId('wizard-dialog-container')).toBeHidden();
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto('/dashboard');
    await page.locator('button[aria-expanded] lucide-icon[name="menu"]').click();
    await page.getByTestId('mobile-menu-availability-link').scrollIntoViewIfNeeded();
    await page.screenshot({ path: S+'v1.png' });
    await page.getByTestId('mobile-menu-availability-link').click();
    await expect(page).toHaveURL(/availability/);
    await page.goto('/roadmaps/'+roadmapId);
    await page.getByLabel('Tùy chọn lộ trình').click();
    await page.screenshot({ path: S+'v2.png' });
    await page.getByTestId('detail-pause-roadmap-btn').click();
    await expect(page.getByTestId('hub-pause-confirm-btn')).toBeVisible();
    await page.waitForTimeout(400);
    await page.screenshot({ path: S+'v3.png' });
    await page.getByTestId('hub-pause-confirm-btn').click();
    await expect(page.getByTestId('roadmap-status-badge')).toContainText('Tạm dừng');
    await page.waitForTimeout(500);
    await page.screenshot({ path: S+'v4.png' });
    await page.reload();
    await expect(page.getByTestId('roadmap-status-badge')).toContainText('Tạm dừng');
    await page.getByLabel('Tùy chọn lộ trình').click();
    await page.getByTestId('detail-resume-roadmap-btn').click();
    await expect(page.getByTestId('adaptation-modal-container').getByRole('dialog')).toBeVisible();
    const r = page.waitForResponse(x => x.url().includes('/resume'));
    await page.waitForTimeout(400);
    await page.screenshot({ path: S+'v5.png' });
    await page.getByTestId('adaptation-modal-container').getByRole('dialog').getByRole('button').last().click();
    expect((await r).ok()).toBeTruthy();
    await expect(page.getByTestId('roadmap-status-badge')).not.toContainText('Tạm dừng');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  });
});

import { expect, test } from '@playwright/test';
import type { components } from '../src/app/core/api/schema';

for (const width of [375, 1440]) {
  test(`roadmap detail renders 2-tier canvas, detail dialog, and management drawer at ${width}px`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    const id = '018f0000-0000-7000-8000-000000000001';
    const time = '2026-11-01T08:00:00Z';
    const titles = [
      'Nền tảng HTTP',
      'SQL và chỉ mục',
      'Thiết kế REST API',
      'Kiến trúc sạch',
      'Tác vụ nền',
    ];
    const milestones: components['schemas']['MilestoneResponse'][] = titles.map(
      (title, index) => ({
        title,
        id: String(index),
        sequence_order: index + 1,
        roadmap_id: id,
        status: index < 3 ? 'COMPLETED' : index === 3 ? 'IN_PROGRESS' : 'APPROVED',
        description: 'Thực hành thiết kế và triển khai các thành phần của ứng dụng Backend.',
        estimated_effort_minutes: 60,
        created_at: time,
        updated_at: time,
        prerequisite_milestone_ids: [[], ['0'], ['0'], ['1', '2'], ['3']][index],
      }),
    );
    const detail = {
      id,
      title: 'Trở thành Backend Developer',
      status: 'ACTIVE',
      milestones,
      scheduled_tasks: milestones.map((m) => ({
        task_id: m.id,
        roadmap_id: id,
        milestone_id: m.id,
        title: m.title,
        status: m.status,
        estimated_minutes: 60,
      })),
    };
    await page.route('**/api/v1/**', (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path === '/api/v1/auth/me')
        return route.fulfill({
          json: { id: 'sample', full_name: 'Người học mẫu', role: 'LEARNER', tier: 'FREE' },
        });
      if (path === '/api/v1/roadmaps') return route.fulfill({ json: [detail] });
      if (path === '/api/v1/roadmaps/' + id) return route.fulfill({ json: detail });
      return route.fulfill({ json: [] });
    });

    await page.goto('/roadmaps/' + id, { waitUntil: 'domcontentloaded' });
    const canvas = page.getByTestId('roadmap-tree-canvas');
    await expect(canvas).toBeVisible();

    const svgPaths = page.locator('[data-testid="roadmap-tree-svg"] path');
    expect(await svgPaths.count()).toBeGreaterThanOrEqual(5);
    await expect(
      page.locator('[data-testid="roadmap-tree-svg"] path.tree-edge--milestone'),
    ).toHaveCount(5);

    // Check zero horizontal overflow at both 375px and 1440px
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      width + 1,
    );
    expect(await canvas.evaluate((el) => el.getBoundingClientRect().right)).toBeLessThanOrEqual(
      width + 1,
    );

    const milestone3 = canvas.getByTestId('milestone-node-3');
    if (width >= 1024) {
      await milestone3.hover();
      await expect(page.getByTestId('roadmap-node-preview')).toBeVisible();
    }

    await canvas.screenshot({ path: testInfo.outputPath('tree.png') });

    // Click milestone-node-3 -> opens PrimeNG detail dialog showing prerequisites
    await milestone3.click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText('SQL và chỉ mục');
    await expect(dialog).toContainText('Thiết kế REST API');

    // Click child task inside dialog -> transitions to Task Detail view
    await dialog.getByTestId('dialog-milestone-task-3').click();
    await expect(page.getByTestId('dialog-task-view')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();

    // Open Management Drawer and inspect Official Schedule tab
    await page.getByTestId('open-management-drawer-btn').click();
    await expect(page.getByTestId('step-tab-4')).toBeVisible();
    await page.getByTestId('step-tab-4').click();
    await expect(page.getByTestId('official-schedule-card')).toBeVisible();
  });
}

test('initialized roadmap renders onboarding card and drawer answers without interview metadata', async ({
  page,
}, testInfo) => {
  const id = '018f0000-0000-7000-8000-000000000002';
  const title = 'IELTS 8.0';
  const detail = {
    id,
    title,
    status: 'INITIALIZED',
    milestones: [],
    scheduled_tasks: [],
    goal: {
      title,
      prior_knowledge_level: 'BEGINNER',
      clarification_context: JSON.stringify({
        schema_version: 2,
        status: 'PARTIAL',
        session_id: 'internal-id',
        synthesized_text: '',
        answers: [
          { question_text: 'Trình độ tiếng Anh hiện tại?', answer: 'Mới bắt đầu' },
          { question_text: 'Bạn có thể học bao lâu mỗi tuần?', answer: '5 – 8 giờ/tuần' },
        ],
      }),
    },
  };
  await page.route('**/api/v1/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/v1/auth/me')
      return route.fulfill({
        json: { id: 'sample', full_name: 'Người học mẫu', role: 'LEARNER', tier: 'FREE' },
      });
    if (path === '/api/v1/roadmaps') return route.fulfill({ json: [detail] });
    if (path === '/api/v1/roadmaps/' + id) return route.fulfill({ json: detail });
    return route.fulfill({ json: [] });
  });
  await page.goto('/roadmaps/' + id + '?view=official', { waitUntil: 'domcontentloaded' });

  const onboardingCard = page.getByTestId('canvas-empty-onboarding-card');
  await expect(onboardingCard).toBeVisible();
  await expect(onboardingCard).toContainText(title);

  await page.getByTestId('canvas-open-goal-btn').click();
  const panel = page.getByTestId('step-1-panel');
  await expect(panel).toContainText('5 – 8 giờ/tuần');
  await expect(panel).toContainText('Đã ghi nhận một phần');
  await expect(panel).not.toContainText(
    /schema_version|internal-id|session_id|Đã hiểu mục tiêu/,
  );
  await panel.screenshot({ path: testInfo.outputPath('initial.png') });
  await panel.getByRole('button', { name: /Thiết lập cột mốc/ }).click();
  await expect(page.getByTestId('generate-milestones-ai-btn')).toBeVisible();
});

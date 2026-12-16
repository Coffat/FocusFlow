import { expect, test } from '@playwright/test';
import type { components } from '../src/app/core/api/schema';

for (const width of [375, 1440]) {
  test(`roadmap detail selects a branch at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    const id = '018f0000-0000-7000-8000-000000000001';
    const time = '2026-11-01T08:00:00Z';
    const titles = ['Nền tảng HTTP', 'SQL và chỉ mục', 'Thiết kế REST API', 'Kiến trúc sạch', 'Tác vụ nền'];
    const milestones: components['schemas']['MilestoneResponse'][] = titles.map((title, index) => ({
      title, id: String(index), sequence_order: index + 1, roadmap_id: id,
      status: index < 3 ? 'COMPLETED' : index === 3 ? 'IN_PROGRESS' : 'APPROVED',
      description: 'Thực hành thiết kế và triển khai các thành phần của ứng dụng Backend.',
      estimated_effort_minutes: 60, created_at: time, updated_at: time,
      prerequisite_milestone_ids: [[], ['0'], ['0'], ['1', '2'], ['3']][index],
    }));
    const detail = {
      id, title: 'Trở thành Backend Developer', status: 'ACTIVE', milestones,
      scheduled_tasks: milestones.map(m => ({
        task_id: m.id, roadmap_id: id, milestone_id: m.id, title: m.title, status: m.status, estimated_minutes: 60,
      })),
    };
    await page.route('**/api/v1/**', route => {
      const path = new URL(route.request().url()).pathname;
      if (path === '/api/v1/auth/me') return route.fulfill({ json: { id: 'sample', full_name: 'Người học mẫu', role: 'LEARNER', tier: 'FREE' } });
      if (path === '/api/v1/roadmaps') return route.fulfill({ json: [detail] });
      if (path === '/api/v1/roadmaps/' + id) return route.fulfill({ json: detail });
      return route.fulfill({ json: [] });
    });
    await page.goto('/roadmaps/' + id, { waitUntil: 'domcontentloaded' });
    const tree = page.getByTestId('milestone-tree');
    await expect(tree).toBeVisible();
    await expect(tree.locator('path')).toHaveCount(5);
    await tree.getByTestId('milestone-node-3').click();
    await expect(tree.locator('aside')).toContainText('SQL và chỉ mục');
    expect(await tree.evaluate(el => el.getBoundingClientRect().right)).toBeLessThanOrEqual(width);
    expect(await tree.locator('.viewport').evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
    await tree.screenshot({ path: testInfo.outputPath('tree.png') });
    await tree.getByTestId('milestone-node-1').click();
    await tree.getByRole('button', { name: /Xem lịch học/ }).click();
    await expect(page.getByTestId('official-milestone-group-2')).toBeVisible();
  });
}

test('initialized roadmap renders answers without interview metadata', async ({ page }, testInfo) => {
  const id = '018f0000-0000-7000-8000-000000000002';
  const title = 'IELTS 8.0';
  const detail = {
    id, title, status: 'INITIALIZED', milestones: [], scheduled_tasks: [],
    goal: { title, prior_knowledge_level: 'BEGINNER', clarification_context: JSON.stringify({
      schema_version: 2, status: 'PARTIAL', session_id: 'internal-id', synthesized_text: '',
      answers: [
        { question_text: 'Trình độ tiếng Anh hiện tại?', answer: 'Mới bắt đầu' },
        { question_text: 'Bạn có thể học bao lâu mỗi tuần?', answer: '5 – 8 giờ/tuần' },
      ],
    }) },
  };
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/v1/auth/me') return route.fulfill({ json: { id: 'sample', full_name: 'Người học mẫu', role: 'LEARNER', tier: 'FREE' } });
    if (path === '/api/v1/roadmaps') return route.fulfill({ json: [detail] });
    if (path === '/api/v1/roadmaps/' + id) return route.fulfill({ json: detail });
    return route.fulfill({ json: [] });
  });
  await page.goto('/roadmaps/' + id + '?view=official', { waitUntil: 'domcontentloaded' });
  const panel = page.getByTestId('step-1-panel');
  await expect(panel).toContainText('5 – 8 giờ/tuần');
  await expect(panel).toContainText('Đã ghi nhận một phần');
  await expect(panel).not.toContainText(/schema_version|internal-id|session_id|Đã hiểu mục tiêu/);
  await panel.screenshot({ path: testInfo.outputPath('initial.png') });
  await panel.getByRole('button', { name: /Thiết lập cột mốc/ }).click();
  await expect(page.getByTestId('generate-milestones-ai-btn')).toBeVisible();
});

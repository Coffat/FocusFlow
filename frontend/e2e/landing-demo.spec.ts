import { expect, test } from '@playwright/test';

for (const width of [375, 768, 1024, 1440]) {
  test(`landing demo at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    const demo = page.locator('app-interactive-workspace');
    const button = (name: string) => demo.getByRole('button', { name, exact: true });
    await expect(button('Phát demo')).toBeVisible();
    for (const colorScheme of ['light', 'dark'] as const) {
      await page.emulateMedia({ colorScheme });
      for (const name of ['Tạo lộ trình', 'Lộ trình', 'Thời khóa biểu', 'Vào học', 'Prove Mode', 'Đánh giá']) {
        await button(name).click({ timeout: 5000 });
        await expect(demo.locator('.shell')).toHaveCSS('background-color', 'rgb(255, 255, 255)');
        const scene = demo.locator('.scene');
        await expect(scene).toBeVisible();
        expect(await scene.evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
        await demo.screenshot({ path: testInfo.outputPath(`${colorScheme}-${name}.png`), animations: 'disabled', style: 'app-floating-navbar { visibility: hidden }' });
      }
    }
    await button('Thời khóa biểu').click();
    const apply = button('Áp dụng vào lịch chính thức');
    await expect(apply).toBeDisabled();
    await demo.getByRole('checkbox').check();
    await apply.click();
    await expect(demo.getByText('Đã áp dụng lịch mới trong bản demo.')).toBeVisible();
    await demo.locator('aside').getByRole('button', { name: 'Vào học' }).click();
    await button('Bắt đầu học').click();
    await button('Kết thúc phiên').click();
    await demo.getByPlaceholder('Viết điều bạn nhớ nhất…').fill('Tách nghiệp vụ khỏi cơ sở dữ liệu bằng cổng giao tiếp.');
    await expect(demo.getByLabel('Độ khó')).toHaveValue('3');
    await expect(demo.getByLabel('Tập trung')).toHaveValue('4');
    await demo.getByLabel('Mức tự tin').selectOption('4');
    await button('Hoàn thành phiên').click();
    await button('Lộ trình').click();
    await expect(demo.getByText('80%')).toBeVisible();
  });
}

test('the visible tour advances and pauses on interaction', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  const demo = page.locator('app-interactive-workspace');
  await demo.scrollIntoViewIfNeeded();
  await expect(demo.locator('ff-demo-roadmap')).toBeVisible({ timeout: 11000 });
  await demo.getByRole('button', { name: 'SQL và chỉ mục', exact: false }).click();
  await expect(demo.getByRole('button', { name: 'Phát demo' })).toBeVisible();
});

test('create, recall and reflect on the monthly trend', async ({ page }, testInfo) => {
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  const demo = page.locator('app-interactive-workspace');
  const click = (name: string) => demo.getByRole('button', { name, exact: true }).click();
  await click('Mới bắt đầu');
  await click('Tạo khung lộ trình');
  await click('Duyệt và xem lộ trình');
  await expect(demo.locator('ff-demo-roadmap')).toBeVisible();
  await click('Prove Mode');
  await demo.getByRole('textbox').fill('Giữ quy tắc nghiệp vụ độc lập.');
  await click('Câu 2');
  await expect(demo.getByRole('textbox')).toHaveValue('');
  await click('Câu 1');
  await expect(demo.getByRole('textbox')).toHaveValue('Giữ quy tắc nghiệp vụ độc lập.');
  await click('Xem đánh giá tuần và tháng');
  await click('Xem đánh giá tháng');
  await expect(demo.getByText('675')).toBeVisible();
  await demo.screenshot({ path: testInfo.outputPath('month.png'), animations: 'disabled' });
});

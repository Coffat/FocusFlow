import { expect, test } from '@playwright/test';

for (const width of [375, 768, 1024]) {
  for (const route of ['/sign-in', '/sign-up']) {
    test(`${route} retains usable form and keyboard focus at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(route);
      const email = page.locator('input[formControlName="email"]');
      await expect(email).toBeVisible();
      await email.focus();
      await expect(email).toBeFocused();
      const password = page.locator('input[formControlName="password"]');
      // A password-reset link may precede the password in the accessible tab order.
      for (let step = 0; step < 4; step++) {
        await page.keyboard.press('Tab');
        if (await password.evaluate(element => element === document.activeElement)) break;
      }
      await expect(password).toBeFocused();
      const dimensions = await page.evaluate(() => ({
        content: document.documentElement.scrollWidth,
        viewport: document.documentElement.clientWidth
      }));
      expect(dimensions.content).toBeLessThanOrEqual(dimensions.viewport);
      await page.emulateMedia({ colorScheme: 'dark' });
      await expect(email).toBeVisible();
      await expect(page.locator('button[type="submit"]')).toBeVisible();
    });
  }
}

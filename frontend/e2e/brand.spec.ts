import { expect, test } from "@playwright/test";

test.use({ video: "on" });

for (const width of [390, 1440]) {
  test(`ContentSuite public identity and release notes at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.route("**/api/**", route => route.fulfill({ json: {} }));
    await page.route("**/api/auth/get-session**", route => route.fulfill({ json: null }));
    await page.goto("/about");
    await expect(page).toHaveTitle(/ContentSuite/);
    await expect(page.getByRole("heading", { name: "Your next creation starts here." })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Source credits' })).toHaveCount(0);
    await expect(page.getByRole('link', { name: 'Original repository', exact: true })).toHaveCount(0);
    await expect(page.locator('a[href*="discord.gg"], a[href*="apps.apple.com"]')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath("about.png"), fullPage: true });
    await page.goto("/changelog");
    await expect(page.locator('time[datetime="2026-11-26"]')).toBeVisible();
    await expect(page.getByText(/ContentSuite now uses its own identity/)).toBeVisible();
    await expect(page.locator('a[href*="discord.gg"]')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath("changelog.png"), fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  });
}

import { expect, test } from "@playwright/test";

test.use({ video: "on" });

for (const width of [390, 1440]) {
  test(`studio pages remain usable at ${width}px in both themes`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      return ["127.0.0.1", "localhost"].includes(url.hostname) ? route.continue() : route.abort();
    });
    await page.route("**/api/**", route => route.fulfill({ json: {} }));
    await page.route("**/api/auth/get-session**", route => route.fulfill({ json: null }));
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("console", message => { if (/MISSING_MESSAGE|hydration/i.test(message.text())) errors.push(message.text()); });
    for (const theme of ["light", "dark"]) {
      await page.goto("/");
      await expect(page.locator("h1")).toBeVisible();
      const current = await page.locator("html").getAttribute("class");
      if (!current?.includes(theme)) await page.getByRole("button", { name: "Switch light/dark theme" }).click();
      for (const path of ["/", "/gaming", "/sign-in", "/sign-up", "/about"]) {
        await page.goto(path);
        await expect(page.locator("h1")).toBeVisible();
        await expect(page).toHaveTitle(/ContentSuite/);
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
        await page.screenshot({ path: testInfo.outputPath(`${path.replaceAll("/", "") || "home"}-${theme}.png`), fullPage: true });
      }
    }
    expect(errors).toEqual([]);
  });
}

for (const width of [390, 1440]) {
  test(`workspace navigation and page headers at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      return ["127.0.0.1", "localhost"].includes(url.hostname) ? route.continue() : route.abort();
    });
    await page.route("**/api/**", route => route.fulfill({ json: {} }));
    await page.route("**/api/auth/get-session**", route => route.fulfill({ json: {
      session: { id: "demo-session", userId: "demo-user", expiresAt: "2099-01-01T00:00:00Z" },
      user: { id: "demo-user", name: "Demo", email: "demo@example.com", emailVerified: true },
    } }));
    await page.route("**/api/tasks/billing-summary", route => route.fulfill({ json: { monetization_enabled: false } }));
    await page.route("**/api/announcements**", route => route.fulfill({ json: { announcements: [] } }));
    await page.route("**/api/projects", route => route.fulfill({ json: { projects: [] } }));
    await page.route("**/api/fonts", route => route.fulfill({ json: { fonts: [] } }));
    await page.route("**/api/caption-templates", route => route.fulfill({ json: { templates: [] } }));
    await page.route("**/api/preferences", route => route.fulfill({ json: { fontSize: 24, fontColor: "#FFFFFF" } }));
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    for (const path of ["/projects", "/settings"]) {
      await page.goto(path);
      await expect(page.locator("h1")).toBeVisible();
      for (const theme of ["light", "dark"]) {
        const current = await page.locator("html").getAttribute("class");
        if (!current?.includes(theme)) await page.getByRole("button", { name: "Switch light/dark theme" }).filter({ visible: true }).click();
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
        await page.screenshot({ path: testInfo.outputPath(`${path.slice(1)}-${theme}.png`), fullPage: true });
      }
    }
    await page.getByRole("link", { name: "Create", exact: true }).filter({ visible: true }).click();
    await expect(page).toHaveURL(/\/$/);
    expect(errors).toEqual([]);
  });
}

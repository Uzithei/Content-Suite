import { expect, test } from "@playwright/test";

for (const width of [390, 1440]) {
  test(`current previews have no retired media at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.route("**/*", route => ["localhost", "127.0.0.1"].includes(new URL(route.request().url()).hostname) ? route.continue() : route.abort());
    await page.route("**/api/**", route => route.fulfill({ json: {} }));
    await page.route("**/api/auth/get-session**", route => route.fulfill({ json: null }));
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("console", message => { if (/MISSING_MESSAGE|hydration/i.test(message.text())) errors.push(message.text()); });
    const retired: string[] = [];
    page.on("request", request => { if (/\/(clips\/podcast|clips\/articles|tours\/|billing\/start-plan)/.test(request.url())) retired.push(request.url()); });
    for (const path of ["/", "/gaming", "/demo", "/ai-video-clipper", "/blog/podcast-to-shorts", "/blog/find-best-moments-in-video", "/blog/how-to-clip-gta-6"]) {
      await page.goto(path);
      await expect(page.locator("h1")).toBeVisible();
      await expect(page.locator("video")).toHaveCount(0);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      for (const img of await page.locator("main img").all()) {
        await img.scrollIntoViewIfNeeded();
        await expect(img).toHaveJSProperty("complete", true);
        expect(await img.evaluate(node => (node as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
      }
      await page.screenshot({ path: testInfo.outputPath(`${path.replaceAll("/", "-") || "home"}.png`), fullPage: true });
    }
    const xml = await (await page.request.get("/sitemap.xml")).text();
    expect(xml).not.toMatch(/video:content_loc|clips\/podcast|clips\/articles/);
    expect(retired).toEqual([]);
    expect(errors).toEqual([]);
  });
}

test("record the current workspace with synthetic data", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.route("**/*", route => ["localhost", "127.0.0.1"].includes(new URL(route.request().url()).hostname) ? route.continue() : route.abort());
  await page.route("**/api/**", route => route.fulfill({ json: {} }));
  await page.route("**/api/auth/get-session**", route => route.fulfill({ json: {
    session: { id: "demo-session", userId: "demo-user", expiresAt: "2099-01-01T00:00:00Z" },
    user: { id: "demo-user", name: "Demo", email: "demo@example.com", emailVerified: true },
  } }));
  await page.route("**/api/tasks/billing-summary", route => route.fulfill({ json: { monetization_enabled: false } }));
  await page.route("**/api/announcements**", route => route.fulfill({ json: { announcements: [] } }));
  await page.route("**/api/projects", route => route.fulfill({ json: { projects: [] } }));
  await page.goto("/projects");
  await expect(page.getByText("Your first project starts above.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Projects", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Switch light/dark theme" }).filter({ visible: true }).click();
  await expect(page.locator("html")).toHaveClass(/light/);
  await page.waitForTimeout(2000); // Hold the ready screen long enough to inspect in the recording.
  await page.getByLabel("Start a project", { exact: true }).fill("Friday stream highlights");
  await page.waitForTimeout(1500);
  await page.getByRole("button", { name: "Switch light/dark theme" }).filter({ visible: true }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.waitForTimeout(2000);
});

test.use({ video: { mode: "on", size: { width: 1440, height: 1000 } } });

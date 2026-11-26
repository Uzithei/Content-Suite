import { expect, test, type Page } from "@playwright/test";

test.use({ video: "on" });

async function workspace(page: Page, available = true) {
  await page.route("**/api/**", route => route.fulfill({ json: {} }));
  await page.route("**/api/auth/get-session**", route => route.fulfill({ json: {
    session: { id: "demo-session", userId: "demo-user", expiresAt: "2099-01-01T00:00:00Z" },
    user: { id: "demo-user", name: "Demo", email: "demo@example.com", emailVerified: true },
  } }));
  await page.route("**/api/fonts", route => route.fulfill({ json: { fonts: [] } }));
  await page.route("**/api/caption-templates", route => route.fulfill({ json: { templates: [] } }));
  await page.route("**/api/preferences", route => route.fulfill({ json: { preferences: { createSettings: {} } } }));
  await page.route("**/api/tasks/billing-summary", route => route.fulfill({ json: { monetization_enabled: false } }));
  await page.route(/\/api\/tasks\/?(\?.*)?$/, route => route.fulfill({ json: { tasks: [] } }));
  await page.route("**/api/announcements**", route => route.fulfill({ json: { announcements: [] } }));
  await page.route("**/api/tasks/workflows", route => route.fulfill({ json: {
    enabled: available, topic_max_chars: 120, instructions_max_chars: 500,
    workflows: [{ id: "highlights", available, customizable: true, min_source_seconds: 0, settings: [
      { key: "spoken_moments", type: "bool", default: false },
      { key: "visual_moments", type: "bool", default: false },
      { key: "moment_acceptance", type: "enum", default: "either", choices: ["either", "both"] },
    ] }],
  } }));
}

for (const width of [390, 1440]) {
  test(`gaming preset, explicit detectors, and video settings at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 1000 });
    await workspace(page);
    let submitted: Record<string, unknown> | undefined;
    await page.route("**/api/tasks/create", route => {
      submitted = route.request().postDataJSON();
      return route.fulfill({ status: 422, json: { error: "Demo request captured" } });
    });
    await page.goto("/?mode=gaming");
    await expect(page.getByRole("heading", { name: "Make something worth sharing." })).toBeVisible();
    await expect(page.getByRole("switch", { name: "Visual action" })).toBeChecked();
    await expect(page.getByRole("switch", { name: "Spoken reactions" })).toBeChecked();
    await expect(page.getByText("Full frame 9:16", { exact: true })).toBeVisible();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.screenshot({ path: testInfo.outputPath("create-dark.png"), fullPage: true });
    await page.getByRole("switch", { name: "Visual action" }).click();
    await page.getByRole("switch", { name: "Spoken reactions" }).click();
    await expect(page.getByRole("button", { name: "Find my highlights", exact: true })).toBeDisabled();
    await expect(page.getByRole("alert").filter({ hasText: "Choose at least one detector" })).toBeVisible();
    await page.getByRole("switch", { name: "Visual action" }).click();
    await page.getByLabel("YouTube video link", { exact: true }).fill("https://www.youtube.com/watch?v=demoVideo01");
    await page.getByRole("button", { name: "Find my highlights", exact: true }).click();
    await expect.poll(() => submitted).toBeDefined();
    expect(submitted).toMatchObject({ output_format: "vertical_fit", include_broll: false, cut_long_pauses: false, remove_filler_words: false, workflow_options: { advanced: { visual_moments: true } } });
    expect((submitted?.workflow_options as { advanced: object }).advanced).not.toHaveProperty("spoken_moments");
    await page.getByRole("button", { name: /Video clips Podcasts/ }).click();
    await expect(page.getByRole("button", { name: "Generate clips", exact: true })).toBeEnabled();
    await page.getByRole("button", { name: "Generate clips", exact: true }).click();
    await expect.poll(() => submitted?.output_format).toBe("vertical");
    expect(submitted).not.toHaveProperty("workflow_options");
    await page.getByRole("button", { name: /Gaming highlights Big plays/ }).click();
    await page.getByRole("button", { name: "Switch light/dark theme" }).filter({ visible: true }).click();
    await expect(page.locator("html")).toHaveClass(/light/);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: testInfo.outputPath("create-light.png"), fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.goto("/list");
    await expect(page.getByRole("heading", { name: "Projects", exact: true })).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath("projects.png"), fullPage: true });
  });
}

test("gaming cannot silently fall back when workflows are unavailable", async ({ page }) => {
  await workspace(page, false);
  await page.goto("/?mode=gaming");
  await expect(page.getByText(/Gaming detection is unavailable/)).toBeVisible();
  await page.getByLabel("YouTube video link", { exact: true }).fill("https://www.youtube.com/watch?v=demoVideo01");
  await expect(page.getByRole("button", { name: "Find my highlights", exact: true })).toBeDisabled();
});

test("public brand, gaming entry, and saved light preference", async ({ page }, testInfo) => {
  await page.route("**/api/**", route => route.fulfill({ json: {} }));
  await page.route("**/api/auth/get-session**", route => route.fulfill({ json: null }));
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Your next creation starts here." })).toBeVisible();
  await expect(page).toHaveTitle(/ContentSuite/);
  await page.screenshot({ path: testInfo.outputPath("landing.png"), fullPage: true });
  await page.getByRole("link", { name: "Clip my gameplay", exact: true }).click();
  await expect(page).toHaveURL(/\/gaming$/);
  await expect(page.getByRole("heading", { name: "You play. Make it content." })).toBeVisible();
  await expect(page.getByRole("link", { name: "Clip my gameplay", exact: true })).toHaveAttribute("href", "/sign-up?next=%2F%3Fmode%3Dgaming");
  await page.getByRole("button", { name: "Switch light/dark theme" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveClass(/light/);
  await page.screenshot({ path: testInfo.outputPath("gaming-light.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: testInfo.outputPath("gaming-mobile.png"), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

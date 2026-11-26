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
      { key: "max_clips", type: "int", default: null, min: 1, max: 10 },
      { key: "moment_directed", type: "bool", default: false },
      { key: "moment_focus_seconds", type: "int", default: null, min: 0, max: 86400 },
      { key: "moment_acceptance", type: "enum", default: "either", choices: ["either", "both"] },
    ] }],
  } }));
}

for (const width of [390, 1440]) {
  test(`specific moment validates and submits its intention at ${width}px`, async ({ page }, info) => {
    await page.setViewportSize({ width, height: 1000 });
    await workspace(page);
    const submitted: Record<string, unknown>[] = [];
    await page.route("**/api/tasks/create", route => {
      submitted.push(route.request().postDataJSON());
      return route.fulfill({ status: 422, json: { error: "Demo request captured" } });
    });
    await page.goto("/?mode=gaming");
    await page.getByRole("radio", { name: "Clip a specific moment", exact: true }).check();
    await page.getByLabel("YouTube video link", { exact: true }).fill("https://www.youtube.com/watch?v=demoVideo01&t=395s");
    await expect(page.getByLabel("When does it happen?", { exact: true })).toHaveValue("6:35");
    const generate = page.getByRole("button", { name: "Make this reel", exact: true });
    await expect(generate).toBeDisabled();
    const intent = "Keep the teammate's crash, the joke, and the laughter afterward.";
    await page.getByLabel("What do you want in this reel?", { exact: true }).fill(intent);
    await expect(page.getByText(/We’ll inspect 6:05–7:35/)).toBeVisible();
    await expect(generate).toBeEnabled();
    await page.getByLabel("When does it happen?", { exact: true }).fill("6:60");
    await expect(generate).toBeDisabled();
    await expect(page.getByRole("alert").filter({ hasText: "Use a valid timestamp" })).toBeVisible();
    await page.getByLabel("When does it happen?", { exact: true }).fill("https://youtu.be/demoVideo01?t=395");
    await page.getByLabel("What do you want in this reel?", { exact: true }).click();
    await expect(page.getByLabel("When does it happen?", { exact: true })).toHaveValue("6:35");
    await page.screenshot({ path: info.outputPath("specific-moment.png"), fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await generate.click();
    await expect.poll(() => submitted.length).toBe(1);
    expect(submitted[0]).toMatchObject({ instructions: intent,
      workflow_options: { advanced: { moment_directed: true, moment_focus_seconds: 395, max_clips: 1, spoken_moments: true, visual_moments: true } } });
    await page.getByRole("radio", { name: "Find highlights", exact: true }).check();
    await page.getByRole("button", { name: "Find my highlights", exact: true }).click();
    await expect.poll(() => submitted.length).toBe(2);
    expect((submitted[1].workflow_options as { advanced: object }).advanced).not.toHaveProperty("moment_directed");
    expect((submitted[1].workflow_options as { advanced: object }).advanced).not.toHaveProperty("moment_focus_seconds");
  });
}

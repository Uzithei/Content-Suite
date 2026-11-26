import { expect, test } from "@playwright/test";

test.use({ video: "on" });

for (const width of [390, 1280]) {
  test(`gameplay detectors and acceptance reach generation at ${width}px`, async ({ page }, testInfo) => {
    test.setTimeout(90_000);
    await page.setViewportSize({ width, height: 900 });
    await page.route("**/api/**", route => route.fulfill({ json: {} }));
    await page.route("**/api/auth/get-session**", route => route.fulfill({ json: {
      session: { id: "demo-session", userId: "demo-user", expiresAt: "2099-01-01T00:00:00Z" },
      user: { id: "demo-user", name: "Demo", email: "demo@example.com", emailVerified: true },
    } }));
    await page.route("**/api/fonts", route => route.fulfill({ json: { fonts: [] } }));
    await page.route("**/api/caption-templates", route => route.fulfill({ json: { templates: [] } }));
    await page.route("**/api/tasks/billing-summary", route => route.fulfill({ json: { monetization_enabled: false } }));
    await page.route(/\/api\/tasks\/?(\?.*)?$/, route => route.fulfill({ json: { tasks: [] } }));
    await page.route("**/api/announcements**", route => route.fulfill({ json: { announcements: [] } }));
    await page.route("**/api/tasks/workflows", route => route.fulfill({ json: {
      enabled: true, topic_max_chars: 120, instructions_max_chars: 500,
      workflows: [{ id: "highlights", available: true, customizable: true, min_source_seconds: 0, settings: [
        { key: "max_clips", type: "int", default: null, min: 1, max: 10 },
        { key: "spoken_moments", type: "bool", default: false },
        { key: "visual_moments", type: "bool", default: false },
        { key: "moment_acceptance", type: "enum", default: "either", choices: ["either", "both"] },
      ] }],
    } }));
    let submitted: Record<string, unknown> | undefined;
    await page.route("**/api/tasks/create", route => {
      submitted = route.request().postDataJSON();
      // Keep the controls on screen; no fake completed video is presented.
      return route.fulfill({ status: 422, json: { error: "Demo request captured" } });
    });
    await page.goto("/");
    await page.getByRole("button", { name: /^Settings:/ }).click();
    await page.getByRole("tab", { name: /Advanced/ }).click();
    const spoken = page.getByRole("switch", { name: "Spoken reactions" });
    const visual = page.getByRole("switch", { name: "Visual moments" });
    await expect(spoken).not.toBeChecked();
    await expect(visual).not.toBeChecked();
    await spoken.click();
    await expect(page.getByRole("combobox", { name: "Accept a moment when" })).toHaveCount(0);
    await visual.click();
    const acceptance = page.getByRole("combobox", { name: "Accept a moment when" });
    await expect(acceptance).toHaveText("Either detector finds it");
    await acceptance.click();
    await page.getByRole("option", { name: "Both detectors agree" }).click();
    await expect(acceptance).toHaveText("Both detectors agree");
    await page.screenshot({ path: testInfo.outputPath("gameplay-controls.png") });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.keyboard.press("Escape");
    await page.getByPlaceholder("Paste a YouTube, Twitch, or Kick VOD/clip link").fill("https://www.youtube.com/watch?v=dQw4w9WgXcQ");
    await page.getByRole("button", { name: "Generate clips", exact: true }).click();
    await expect.poll(() => submitted).toBeDefined();
    expect(submitted?.workflow_options).toEqual({ advanced: {
      spoken_moments: true, visual_moments: true, moment_acceptance: "both",
    } });
  });
}

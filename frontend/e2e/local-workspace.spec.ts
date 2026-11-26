import { expect, test } from "@playwright/test";
import fs from "node:fs";

test.skip(process.env.LOCAL_WORKSPACE_E2E !== "1", "Requires a running local workspace and a local database");

for (const width of [1280, 390]) {
  test(`workspace opens without login at ${width}px`, async ({ page, context }, info) => {
    await page.setViewportSize({ width, height: 900 });
    expect(await context.cookies()).toEqual([]);
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Make something worth sharing." })).toBeVisible();
    await expect(page.getByRole("button", { name: "Sign out" })).toHaveCount(0);
    await expect(page.getByText("Welcome to ContentSuite", { exact: true })).toHaveCount(0);
    await expect(page.getByText("YouTube imports · Degraded", { exact: true })).toHaveCount(0);
    for (const endpoint of ["/api/tasks", "/api/preferences", "/api/fonts", "/api/tasks/workflows"]) {
      const response = await context.request.get(endpoint);
      expect(response.status(), endpoint).toBe(200);
    }
    await page.getByRole("button", { name: /^Gaming highlights/ }).click();
    await expect(page.getByRole("switch", { name: "Spoken reactions" })).toBeVisible();
    await expect(page.getByRole("switch", { name: "Visual action" })).toBeVisible();
    await page.getByRole("button", { name: /^Settings:/ }).click();
    await expect(page.getByRole("tab", { name: /Framing/ })).toBeVisible();
    await page.screenshot({ path: info.outputPath("workspace-controls.png"), fullPage: true });
    await page.keyboard.press("Escape");
    await page.goto("/list");
    await expect(page).toHaveURL(/\/list$/);
    await expect(page.getByRole("heading", { name: "Projects", exact: true })).toBeVisible();
    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
    await expect(page.getByLabel("completion-emails")).toHaveCount(0);
    await expect(page.getByRole("button", { name: /Delete account/i })).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.goto("/sign-in");
    await expect(page.getByRole("heading", { name: "Make something worth sharing." })).toBeVisible();
    await expect(page.getByRole("button", { name: /^Video clips/ })).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect((await context.cookies()).some(cookie => cookie.name.includes("session_token"))).toBe(false);
    await page.screenshot({ path: info.outputPath("workspace-home.png"), fullPage: true });
  });
}

test("local session refuses a cross-origin browser request", async ({ request }) => {
  const response = await request.get("/api/auth/get-session", { headers: { Origin: "https://example.com" } });
  expect(response.status()).toBe(403);
  const upload = await request.post("/api/upload", { headers: { Origin: "https://example.com" } });
  expect(upload.status()).toBe(401);
});

test("uploads a local video without an auth cookie", async ({ request }) => {
  const source = process.env.LOCAL_TEST_VIDEO_PATH;
  test.skip(!source, "Set a local video path to exercise the real upload flow");
  const response = await request.post("/api/upload", {
    multipart: { video: { name: "local-workspace-test.mp4", mimeType: "video/mp4", buffer: fs.readFileSync(source!) } },
  });
  expect(response.status()).toBe(200);
  expect((await response.json()).video_path).toMatch(/^upload:\/\//);
});

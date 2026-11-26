import { defineConfig } from "@playwright/test";

const baseURL = process.env.LOCAL_WORKSPACE_TEST_URL ?? "http://localhost:3107";
if (!["localhost", "127.0.0.1", "[::1]"].includes(new URL(baseURL).hostname)) {
  throw new Error("Local workspace checks must target a loopback server");
}

export default defineConfig({
  testDir: "./e2e",
  testMatch: "local-workspace.spec.ts",
  fullyParallel: false,
  use: { baseURL, locale: "en-US", video: "on", screenshot: "only-on-failure", trace: "retain-on-failure" },
});

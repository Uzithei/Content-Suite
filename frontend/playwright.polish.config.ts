import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  testMatch: ["media-cleanup.spec.ts", "studio-refresh.spec.ts", "brand.spec.ts", "creator-projects.spec.ts", "directed-moment.spec.ts", "contentsuite.spec.ts","gameplay-moments.spec.ts", "retry-generation.spec.ts", "multi-account-publishing.spec.ts", "library-groups.spec.ts", "polish.spec.ts", "editor-studio.spec.ts", "upgrade-prompts.spec.ts", "announcements.spec.ts", "generation-status.spec.ts", "broll.spec.ts", "editor-broll.spec.ts", "editor-ai.spec.ts", "editor-recovery.spec.ts", "theme-toggle.spec.ts", "oauth-consent.spec.ts", "agents-assistants.spec.ts"],
  fullyParallel: false,
  use: {
    locale: "en-US",
    baseURL: "http://127.0.0.1:3118", screenshot: "only-on-failure", trace: "retain-on-failure",
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH },
  },
  webServer: {
    command: "pnpm exec next dev --hostname 127.0.0.1 --port 3118",
    url: "http://127.0.0.1:3118",
    reuseExistingServer: !process.env.CI,
    env: {
      NEXT_BUILD_DIR: ".next-polish", PLAYWRIGHT_TEST: "true", LOCAL_WORKSPACE: "false", NEXT_TELEMETRY_DISABLED: "1",
      NEXT_PUBLIC_SELF_HOST: "true", NEXT_PUBLIC_APP_URL: "http://127.0.0.1:3118",
      NEXT_PUBLIC_REPOSITORY_URL: "", NEXT_PUBLIC_COMMUNITY_URL: "", NEXT_PUBLIC_APP_STORE_ID: "",
      NEXT_PUBLIC_MCP_URL: "http://localhost:9100/mcp",
      BETTER_AUTH_URL: "http://127.0.0.1:3118",
      BETTER_AUTH_SECRET: "contentsuite-isolated-browser-test-secret",
      DATABASE_URL: "postgresql://unused:unused@127.0.0.1:1/unused",
    },
  },
});

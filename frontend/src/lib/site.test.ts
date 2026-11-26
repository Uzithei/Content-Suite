import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(() => { vi.unstubAllEnvs(); vi.resetModules(); });

describe("ContentSuite deployment identity", () => {
  it("keeps unconfigured services local and does not claim third-party listings", async () => {
    for (const key of ["NEXT_PUBLIC_APP_URL", "NEXT_PUBLIC_REPOSITORY_URL", "NEXT_PUBLIC_MCP_URL", "NEXT_PUBLIC_COMMUNITY_URL", "NEXT_PUBLIC_APP_STORE_ID", "NEXT_PUBLIC_COMPANY_NAME", "NEXT_PUBLIC_COMPANY_REGISTERED_ADDRESS", "NEXT_PUBLIC_COMPANY_REGISTRATION_NUMBER"]) vi.stubEnv(key, "");
    vi.resetModules();
    const site = await import("./site");
    expect(site.SITE_NAME).toBe("ContentSuite");
    expect(site.COMPANY_NAME).toBe("ContentSuite");
    expect(site.COMPANY_REGISTERED_ADDRESS).toBe("");
    expect(site.COMPANY_REGISTRATION_NUMBER).toBe("");
    expect(site.getSiteUrl()).toBe("http://localhost:3107");
    expect(site.getMcpUrl()).toBe("http://localhost:9100/mcp");
    expect(site.projectFileUrl("README.md")).toBe("/about");
    expect(site.DISCORD_COMMUNITY_URL).toBeNull();
    expect(site.appStoreRedeemUrl("DEMO")).toBe("");
  });

  it("uses configured destinations and rejects unsafe URL schemes", async () => {
    vi.stubEnv("NEXT_PUBLIC_APP_URL", "https://studio.example.com/");
    vi.stubEnv("NEXT_PUBLIC_REPOSITORY_URL", "https://example.com/team/creator/");
    vi.stubEnv("NEXT_PUBLIC_MCP_URL", "javascript:alert(1)");
    vi.stubEnv("NEXT_PUBLIC_COMMUNITY_URL", "javascript:alert(1)");
    vi.resetModules();
    const site = await import("./site");
    expect(site.getSiteUrl()).toBe("https://studio.example.com");
    expect(site.projectFileUrl("README.md")).toBe("https://example.com/team/creator/blob/main/README.md");
    expect(site.getMcpUrl()).toBe("http://localhost:9100/mcp");
    expect(site.DISCORD_COMMUNITY_URL).toBeNull();
  });
});

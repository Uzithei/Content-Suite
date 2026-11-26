import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const db = vi.hoisted(() => ({ upsert: vi.fn(), findUniqueOrThrow: vi.fn() }));
vi.mock("@/lib/prisma", () => ({ default: { user: db } }));
import { getLocalWorkspaceSession, isLocalWorkspaceEnabled, isLocalWorkspaceRequest } from "./local-workspace";

const config = {
  LOCAL_WORKSPACE: "true", SELF_HOST: "true", NEXT_PUBLIC_SELF_HOST: "true",
  NEXT_PUBLIC_APP_URL: "http://localhost:3107", DATABASE_URL: "postgresql://demo:demo@127.0.0.1:55432/demo",
  BACKEND_INTERNAL_URL: "http://127.0.0.1:8000",
};
const user = { id: "local-workspace", name: "Local workspace", email: "workspace@localhost.invalid",
  emailVerified: true, image: null, createdAt: new Date(), updatedAt: new Date() };
beforeEach(() => {
  vi.clearAllMocks();
  for (const [key, value] of Object.entries(config)) vi.stubEnv(key, value);
  vi.stubEnv("LOCAL_WORKSPACE_USER_ID", "");
  db.upsert.mockResolvedValue(user);
  db.findUniqueOrThrow.mockResolvedValue({ ...user, id: "existing-local-user" });
});
afterEach(() => vi.unstubAllEnvs());

describe("local workspace boundary", () => {
  it.each([
    ["LOCAL_WORKSPACE", ""], ["SELF_HOST", "false"], ["NEXT_PUBLIC_SELF_HOST", "false"],
    ["NEXT_PUBLIC_APP_URL", "https://example.com"], ["DATABASE_URL", "postgresql://db.example.com/demo"],
    ["BACKEND_INTERNAL_URL", "https://api.example.com"], ["DATABASE_URL", "invalid"],
  ])("does not bypass auth when %s is %s", async (key, value) => {
    vi.stubEnv(key, value);
    expect(isLocalWorkspaceEnabled()).toBe(false);
    expect(await getLocalWorkspaceSession(new Headers({ host: "localhost:3107" }))).toBeNull();
    expect(db.upsert).not.toHaveBeenCalled();
  });

  it.each([
    {}, { host: "example.com:3107" }, { host: "localhost:3108" },
    { host: "127.0.0.1.example.com:3107" }, { host: "someone@localhost:3107" },
    { host: "localhost:3107/path" },
    { host: "example.com:3107", "x-forwarded-host": "localhost:3107" },
    { host: "localhost:3107", origin: "https://example.com" },
    { host: "localhost:3107", origin: "http://localhost:9999" },
    { host: "localhost:3107", origin: "null" },
    { host: "localhost:3107", "sec-fetch-site": "cross-site" },
  ])("rejects untrusted request headers %j", async (values) => {
    const incoming = new Headers(values as Record<string, string>);
    expect(isLocalWorkspaceRequest(incoming)).toBe(false);
    expect(await getLocalWorkspaceSession(incoming)).toBeNull();
    expect(db.upsert).not.toHaveBeenCalled();
  });

  it.each(["localhost:3107", "127.0.0.1:3107", "[::1]:3107"])("opens one stable workspace on %s without cookies", async (host) => {
    const session = await getLocalWorkspaceSession(new Headers({ host, origin: `http://${host}` }));
    expect(session?.user.id).toBe("local-workspace");
    expect(session?.user.is_admin).toBe(false);
    expect(session?.session.token).toBe("");
    expect(db.upsert).toHaveBeenCalledWith(expect.objectContaining({ where: { id: "local-workspace" } }));
  });

  it("reuses an explicitly configured local owner so existing clips remain visible", async () => {
    vi.stubEnv("LOCAL_WORKSPACE_USER_ID", "existing-local-user");
    const session = await getLocalWorkspaceSession(new Headers({ host: "localhost:3107" }));
    expect(session?.user.id).toBe("existing-local-user");
    expect(db.upsert).not.toHaveBeenCalled();
    expect(db.findUniqueOrThrow).toHaveBeenCalledWith({ where: { id: "existing-local-user" } });
  });
});

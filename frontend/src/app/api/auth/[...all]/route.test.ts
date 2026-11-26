import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ enabled: vi.fn(), session: vi.fn(), get: vi.fn(), post: vi.fn() }));
vi.mock("@/lib/auth", () => ({ auth: { handler: vi.fn() } }));
vi.mock("better-auth/next-js", () => ({ toNextJsHandler: () => ({ GET: mocks.get, POST: mocks.post }) }));
vi.mock("@/server/local-workspace", () => ({ isLocalWorkspaceEnabled: mocks.enabled, getLocalWorkspaceSession: mocks.session }));
import { GET, POST } from "./route";
afterEach(() => vi.resetAllMocks());

it("leaves hosted authentication handlers intact", async () => {
  mocks.enabled.mockReturnValue(false);
  const request = new Request("https://example.com/api/auth/get-session");
  mocks.get.mockResolvedValue(Response.json(null));
  mocks.post.mockResolvedValue(Response.json({ ok: true }));
  await GET(request); await POST(request);
  expect(mocks.get).toHaveBeenCalledWith(request);
  expect(mocks.post).toHaveBeenCalledWith(request);
  expect(mocks.session).not.toHaveBeenCalled();
});

it("returns the local session without setting a credential cookie or caching it", async () => {
  mocks.enabled.mockReturnValue(true);
  mocks.session.mockResolvedValue({ user: { id: "local-workspace" } });
  const response = await GET(new Request("http://localhost:3107/api/auth/get-session"));
  expect(await response.json()).toEqual({ user: { id: "local-workspace" } });
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(response.headers.get("set-cookie")).toBeNull();
});

it("rejects invalid local sessions and account mutations", async () => {
  mocks.enabled.mockReturnValue(true);
  mocks.session.mockResolvedValue(null);
  expect((await GET(new Request("http://localhost:3107/api/auth/get-session"))).status).toBe(403);
  expect((await POST(new Request("http://localhost:3107/api/auth/delete-user", { method: "POST" }))).status).toBe(403);
  expect(mocks.post).not.toHaveBeenCalled();
});

import { afterEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ regular: vi.fn(), local: vi.fn(), enabled: vi.fn(), headers: vi.fn() }));
vi.mock("@/lib/auth", () => ({ auth: { api: { getSession: mocks.regular } } }));
vi.mock("next/headers", () => ({ headers: mocks.headers }));
vi.mock("./local-workspace", () => ({ isLocalWorkspaceEnabled: mocks.enabled, getLocalWorkspaceSession: mocks.local }));
import { getServerSession } from "./session";
afterEach(() => vi.resetAllMocks());

it("preserves ordinary authentication outside local mode", async () => {
  const incoming = new Headers({ cookie: "existing-session" });
  mocks.enabled.mockReturnValue(false);
  mocks.headers.mockResolvedValue(incoming);
  mocks.regular.mockResolvedValue({ user: { id: "signed-in-user" } });
  expect(await getServerSession()).toEqual({ user: { id: "signed-in-user" } });
  expect(mocks.regular).toHaveBeenCalledWith({ headers: incoming });
  expect(mocks.local).not.toHaveBeenCalled();
});

it("does not fall back to cookie auth after rejecting a local request", async () => {
  mocks.enabled.mockReturnValue(true);
  mocks.local.mockResolvedValue(null);
  expect(await getServerSession(new Headers({ host: "example.com" }))).toBeNull();
  expect(mocks.regular).not.toHaveBeenCalled();
});

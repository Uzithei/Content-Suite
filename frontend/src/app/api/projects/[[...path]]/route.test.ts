import { GET, POST } from "./route";
import { fetchBackend } from "@/server/backend-api";
import { getServerSession } from "@/server/session";

vi.mock("@/server/session", () => ({ getServerSession: vi.fn() }));
vi.mock("@/server/backend-api", async () => ({
  ...await vi.importActual<typeof import("@/server/backend-api")>("@/server/backend-api"), fetchBackend: vi.fn(),
}));
const context = (path: string[]) => ({ params: Promise.resolve({ path }) });
beforeEach(() => { vi.resetAllMocks(); vi.mocked(getServerSession).mockResolvedValue({ user: { id: "demo-owner" } } as never); });

it("streams backup bytes to the authenticated backend without text decoding", async () => {
  const bytes = new Uint8Array([80, 75, 0, 255, 128, 13]);
  vi.mocked(fetchBackend).mockImplementation(async (_path, options) => {
    expect(options?.duplex).toBe("half");
    expect(options?.userId).toBe("demo-owner");
    expect(new Uint8Array(await new Response(options?.body).arrayBuffer())).toEqual(bytes);
    return Response.json({ id: "restored-project" }, { status: 201 });
  });
  const response = await POST(new Request("http://localhost/api/projects/restore", {
    method: "POST", headers: { "content-length": String(bytes.length) }, body: bytes,
  }), context(["restore"]));
  expect(response.status).toBe(201);
  expect(await response.json()).toEqual({ id: "restored-project" });
});

it.each([undefined, "0", "9000000000", "invalid"])("rejects missing or excessive archive sizes (%s) before forwarding", async length => {
  const response = await POST(new Request("http://localhost/api/projects/restore", { method: "POST", headers: length ? { "content-length": length } : {}, body: "test" }), context(["restore"]));
  expect(response.status).toBe(413); expect(fetchBackend).not.toHaveBeenCalled();
});

it("requires a local session and preserves download ranges", async () => {
  vi.mocked(getServerSession).mockResolvedValueOnce(null);
  expect((await POST(new Request("http://localhost/api/projects/restore", { method: "POST" }), context(["restore"]))).status).toBe(401);
  vi.mocked(fetchBackend).mockResolvedValue(new Response("demo", { status: 206, headers: { "Content-Range": "bytes 0-3/20", "Content-Disposition": "attachment; filename=contentsuite-backup.zip" } }));
  const response = await GET(new Request("http://localhost/api/projects/demo/backups/token", { headers: { Range: "bytes=0-3" } }), context(["demo", "backups", "token"]));
  expect(response.status).toBe(206); expect(response.headers.get("content-range")).toBe("bytes 0-3/20");
  expect(fetchBackend).toHaveBeenCalledWith("/projects/demo/backups/token", expect.objectContaining({ headers: expect.objectContaining({ Range: "bytes=0-3" }) }));
});

it("preserves the raw-frame option for cutout tracing", async () => {
  vi.mocked(fetchBackend).mockResolvedValue(new Response("frame"));
  await GET(new Request("http://localhost/api/projects/demo/publications/post/thumbnail?frame_only=true"), context(["demo", "publications", "post", "thumbnail"]));
  expect(fetchBackend).toHaveBeenCalledWith("/projects/demo/publications/post/thumbnail?frame_only=true", expect.objectContaining({ userId: "demo-owner" }));
});

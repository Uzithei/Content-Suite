import { NextResponse } from "next/server";
import { createProxyResponse, fetchBackend } from "@/server/backend-api";
import { getServerSession } from "@/server/session";

async function proxy(request: Request, { params }: { params: Promise<{ path?: string[] }> }) {
  const session = await getServerSession();
  if (!session?.user?.id) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  const { path = [] } = await params;
  if (path.some(part => !/^[a-zA-Z0-9_-]+$/.test(part))) return NextResponse.json({ error: "Invalid path" }, { status: 400 });
  if (request.method === "POST" && path.length === 1 && path[0] === "restore") {
    const length = Number(request.headers.get("content-length"));
    if (!Number.isSafeInteger(length) || length <= 0 || length > 8 * 1024 ** 3 + 16 * 1024 ** 2 + 10000 * 512) {
      return NextResponse.json({ error: "Choose a ContentSuite backup ZIP up to 8 GB" }, { status: 413 });
    }
    return createProxyResponse(await fetchBackend("/projects/restore", {
      method: "POST", userId: session.user.id, signal: request.signal, duplex: "half",
      headers: { "Content-Type": "application/zip", "Content-Length": String(length) }, body: request.body, cache: "no-store",
    }));
  }
  const body = ["GET", "HEAD"].includes(request.method) ? undefined : await request.text();
  if (body && new TextEncoder().encode(body).length > 2_100_000) return NextResponse.json({ error: "Project is too large" }, { status: 413 });
  const query = new URL(request.url).search;
  return createProxyResponse(await fetchBackend(`/projects${path.length ? `/${path.join("/")}` : ""}${query}`, {
    method: request.method, userId: session.user.id, signal: request.signal,
    headers: { "Content-Type": "application/json", ...(request.headers.get("range") ? { Range: request.headers.get("range")! } : {}) }, body, cache: "no-store",
  }));
}

export { proxy as GET, proxy as POST, proxy as PUT };

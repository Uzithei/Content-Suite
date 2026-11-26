import { auth } from "@/lib/auth";
import { toNextJsHandler } from "better-auth/next-js";
import { getLocalWorkspaceSession, isLocalWorkspaceEnabled } from "@/server/local-workspace";

const handlers = toNextJsHandler(auth.handler);

export async function GET(request: Request) {
  if (!isLocalWorkspaceEnabled()) return handlers.GET(request);
  if (!new URL(request.url).pathname.endsWith("/get-session")) {
    return Response.json({ error: "Account management is disabled in the local workspace." }, { status: 403 });
  }
  const session = await getLocalWorkspaceSession(request.headers);
  return Response.json(session, { status: session ? 200 : 403, headers: { "Cache-Control": "no-store" } });
}

export async function POST(request: Request) {
  if (!isLocalWorkspaceEnabled()) return handlers.POST(request);
  return Response.json({ error: "Account management is disabled in the local workspace." }, { status: 403 });
}

import prisma from "@/lib/prisma";
import type { Session } from "@/lib/auth";

const LOOPBACK = new Set(["localhost", "127.0.0.1", "[::1]"]);

function localUrl(value: string | undefined, protocols: string[]) {
  try {
    const url = new URL(value ?? "");
    return LOOPBACK.has(url.hostname) && protocols.includes(url.protocol);
  } catch {
    return false;
  }
}

/** Explicit opt-in for a single-user app bound to loopback, never a hosted default. */
export function isLocalWorkspaceEnabled() {
  return process.env.LOCAL_WORKSPACE === "true"
    && process.env.SELF_HOST === "true"
    && process.env.NEXT_PUBLIC_SELF_HOST === "true"
    && localUrl(process.env.NEXT_PUBLIC_APP_URL, ["http:", "https:"])
    && localUrl(process.env.DATABASE_URL, ["postgresql:", "postgres:"])
    && localUrl(process.env.BACKEND_INTERNAL_URL, ["http:", "https:"]);
}

export function isLocalWorkspaceRequest(incoming: Headers) {
  if (!isLocalWorkspaceEnabled()) return false;
  const app = new URL(process.env.NEXT_PUBLIC_APP_URL!);
  const host = incoming.get("host");
  if (!host || !localUrl(`${app.protocol}//${host}`, [app.protocol])) return false;
  const requestUrl = new URL(`${app.protocol}//${host}`);
  if (requestUrl.host !== host.toLowerCase()) return false;
  if (requestUrl.port !== app.port) return false;
  if (incoming.get("sec-fetch-site") === "cross-site") return false;
  // Do not trust forwarded host headers, or allow another local website to
  // mutate the workspace through a cross-origin browser request.
  const origin = incoming.get("origin");
  return !origin || origin === requestUrl.origin;
}

export async function getLocalWorkspaceSession(incoming: Headers): Promise<Session | null> {
  if (!isLocalWorkspaceRequest(incoming)) return null;
  const existingId = process.env.LOCAL_WORKSPACE_USER_ID;
  const user = existingId
    ? await prisma.user.findUniqueOrThrow({ where: { id: existingId } })
    : await prisma.user.upsert({
      where: { id: "local-workspace" },
      update: {},
      create: {
        id: "local-workspace", name: "Local workspace", email: "workspace@localhost.invalid",
        emailVerified: true, notify_on_completion: false,
      },
    });
  const now = new Date();
  return {
    user: {
      id: user.id, name: user.name, email: user.email, emailVerified: user.emailVerified,
      image: user.image, createdAt: user.createdAt, updatedAt: user.updatedAt, is_admin: false,
    },
    // This describes the local workspace to existing UI consumers. It is not
    // a bearer credential; backend requests still require signed headers.
    session: {
      id: "local-workspace", userId: user.id, token: "", createdAt: now, updatedAt: now,
      expiresAt: new Date(now.getTime() + 86_400_000), ipAddress: null, userAgent: null,
    },
  };
}

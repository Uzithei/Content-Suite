import { headers } from "next/headers";

import { auth } from "@/lib/auth";
import { getLocalWorkspaceSession, isLocalWorkspaceEnabled } from "@/server/local-workspace";

export async function getServerSession(incoming?: Headers) {
  const requestHeaders = incoming ?? await headers();
  if (isLocalWorkspaceEnabled()) return getLocalWorkspaceSession(requestHeaders);
  return auth.api.getSession({ headers: requestHeaders });
}

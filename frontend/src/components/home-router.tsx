"use client";

import { useTranslations } from "next-intl";
import { useLocalWorkspace } from "@/components/local-workspace";
import dynamic from "next/dynamic";

import LandingPage from "@/components/landing-page";
import { useSession } from "@/lib/auth-client";
import { isLandingOnlyModeEnabled } from "@/lib/app-flags";

const HomeApp = dynamic(() => import("@/components/home-app"), {
  ssr: false,
});

export function HomeRouter() {
  const localWorkspace = useLocalWorkspace();
  const t = useTranslations("home.localWorkspace");
  const { data: session, isPending } = useSession();

  if (localWorkspace) {
    if (isPending) return <main className="grid min-h-dvh place-items-center" role="status">{t("opening")}</main>;
    if (session?.user) return <HomeApp />;
    return <main className="grid min-h-dvh place-content-center gap-4 p-6 text-center">
      <p role="alert">{t("unavailable")}</p>
      <button type="button" className="rounded-lg bg-foreground px-4 py-2 text-background" onClick={() => window.location.reload()}>{t("retry")}</button>
    </main>;
  }

  if (!isLandingOnlyModeEnabled && !isPending && session?.user) {
    return <HomeApp />;
  }

  return <LandingPage />;
}

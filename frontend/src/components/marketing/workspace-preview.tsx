import Image from "next/image";
import Link from "next/link";
import { getTranslations } from "next-intl/server";

/** Verified screenshots of the current workspace, using synthetic demo data. */
export async function WorkspacePreview({ locale }: { locale: string }) {
  const t = await getTranslations({ locale, namespace: "home.studio" });
  return <section aria-label={t("previewTitle")} className="not-prose space-y-5 rounded-2xl border bg-card p-5 sm:p-7">
    <div><h2 className="!pt-0 font-display text-2xl font-semibold">{t("previewTitle")}</h2><p className="mt-3 text-base leading-7 text-muted-foreground">{t("previewBody")}</p></div>
    <Link href="/showcase/projects-desktop.png" aria-label={t("previewTitle")}>
      <Image src="/showcase/projects-desktop.png" alt={t("previewTitle")} width={1440} height={1000} sizes="(min-width: 1024px) 1000px, 100vw" className="h-auto w-full rounded-xl border" />
    </Link>
    <Link href="/demo" className="inline-flex text-sm font-semibold underline underline-offset-4">{t("previewLink")}</Link>
  </section>;
}

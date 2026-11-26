import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { Brand } from "@/components/brand";
import { SiteFooter } from "@/components/marketing/site-footer";
import { getSiteUrl } from "@/lib/site";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("home.studio");
  return { title: t("previewTitle"), description: t("previewBody"), alternates: { canonical: `${getSiteUrl()}/demo` } };
}

export default async function DemoPage() {
  const t = await getTranslations("home.studio");
  return <div className="suite-public min-h-screen bg-background text-foreground">
    <header className="border-b px-6 py-5"><div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4"><Link href="/"><Brand /></Link><Link href="/" className="suite-button px-5 py-3">{t("start")}</Link></div></header>
    <main className="mx-auto max-w-6xl px-5 py-12 sm:px-8 sm:py-16">
      <p className="suite-kicker text-muted-foreground">ContentSuite</p>
      <h1 className="mt-5 font-display text-4xl font-semibold tracking-tight sm:text-6xl">{t("previewTitle")}</h1>
      <p className="mt-5 max-w-2xl text-lg leading-8 text-muted-foreground">{t("previewBody")}</p>
      <figure className="mt-10"><Image src="/showcase/projects-desktop.png" alt={t("previewTitle")} width={1440} height={1000} priority sizes="(min-width: 1200px) 1100px, 100vw" className="h-auto w-full rounded-2xl border shadow-sm" /><figcaption className="mt-4 text-sm text-muted-foreground">{t("previewDesktop")}</figcaption></figure>
      <div className="mt-12 grid items-start gap-10 md:grid-cols-[1fr_2fr]">
        <figure><Image src="/showcase/projects-mobile.png" alt={t("previewMobile")} width={390} height={1000} sizes="(min-width: 768px) 330px, 90vw" className="mx-auto h-auto w-full max-w-80 rounded-2xl border" /><figcaption className="mt-4 text-sm text-muted-foreground">{t("previewMobile")}</figcaption></figure>
        <figure><Image src="/blog/contentsuite-editor.png" alt={t("review")} width={1440} height={1100} sizes="(min-width: 768px) 700px, 100vw" className="h-auto w-full rounded-2xl border" /><figcaption className="mt-4 text-sm leading-7 text-muted-foreground">{t("previewEditor")}</figcaption></figure>
      </div>
    </main>
    <SiteFooter />
  </div>;
}

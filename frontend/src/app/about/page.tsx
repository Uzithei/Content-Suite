import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { StudioStoryboard } from "@/components/studio-storyboard";
import { Brand } from "@/components/brand";
import { SiteFooter } from "@/components/marketing/site-footer";
import { getSiteUrl } from "@/lib/site";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("home.studio");
  return { title: "ContentSuite", description: t("description"), alternates: { canonical: `${getSiteUrl()}/about` } };
}

export default async function AboutPage() {
  const t = await getTranslations("home.studio");
  const marketing = await getTranslations("marketing");
  return <div className="suite-public min-h-screen bg-background text-foreground">
    <header className="border-b px-6 py-5"><div className="mx-auto max-w-5xl"><Link href="/"><Brand /></Link></div></header>
    <main className="mx-auto max-w-5xl px-6 py-14">
      <p className="suite-kicker text-muted-foreground">ContentSuite</p>
      <h1 className="mt-5 max-w-3xl font-display text-4xl font-bold tracking-tight sm:text-6xl">{t("headline")}</h1>
      <p className="mt-6 max-w-2xl text-lg leading-8 text-muted-foreground">{t("description")}</p>
      <StudioStoryboard className="mt-10 max-w-2xl" />
      <div className="mt-12 grid gap-6 md:grid-cols-3">
        {[["upload", "description"], ["review", "reviewBody"], ["export", "exportBody"]].map(([title, body]) => <section key={title} className="suite-frame p-6">
          <h2 className="font-display text-xl font-semibold">{t(title)}</h2>
          <p className="mt-3 leading-7 text-muted-foreground">{t(body)}</p>
        </section>)}
      </div>
      <section aria-labelledby="source-credits" className="mt-12 border-t pt-8 text-sm leading-6 text-muted-foreground">
        <h2 id="source-credits" className="font-semibold text-foreground">Source credits</h2>
        <p className="mt-2">ContentSuite is an independently modified version based on SupoClip, not an official or endorsed release.</p>
        <p className="mt-2">
          <a href="https://github.com/FujiwaraChoki/supoclip" className="underline underline-offset-4">Original repository</a>
          {" · "}
          <a href="https://www.supoclip.com/" className="underline underline-offset-4">Official website</a>
        </p>
      </section>
      <nav aria-label="ContentSuite" className="mt-10 flex flex-wrap gap-6">
        <Link href="/" className="font-semibold underline underline-offset-4">{t("start")}</Link>
        <Link href="/changelog" className="underline underline-offset-4">{marketing("links.changelog.label")}</Link>
        <Link href="/terms" className="underline underline-offset-4">{marketing("links.terms.label")}</Link>
      </nav>
    </main>
    <SiteFooter />
  </div>;
}

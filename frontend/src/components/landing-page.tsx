"use client";

import Link from "next/link";
import Image from "next/image";
import { useTranslations } from "next-intl";
import { Download, Gamepad2, Scissors, Upload } from "lucide-react";
import { Brand } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-toggle";
import { Announcements } from "@/components/announcements";
import { useLocalWorkspace } from "@/components/local-workspace";
import { useSession } from "@/lib/auth-client";
import { FaqSection } from "@/components/landing/faq-section";
import { SiteFooter } from "@/components/marketing/site-footer";
import { StudioStoryboard } from "@/components/studio-storyboard";

export default function LandingPage({ gaming = false }: { gaming?: boolean }) {
  const t = useTranslations("home.studio");
  const home = useTranslations("home");
  const shell = useTranslations("shell");
  const marketing = useTranslations("marketing");
  const local = useLocalWorkspace();
  const { data: session } = useSession();
  const destination = gaming ? "/?mode=gaming" : "/";
  const start = local || session?.user ? destination : `/sign-up?next=${encodeURIComponent(destination)}`;

  return <div className="suite-public min-h-dvh bg-background text-foreground">
    <header className="border-b">
      <div className="mx-auto flex h-20 max-w-7xl items-center justify-between gap-3 px-5 sm:px-8">
        <Link href="/" aria-label="ContentSuite"><Brand /></Link>
        <nav aria-label={shell("search.mainNav")} className="flex items-center gap-3 text-sm sm:gap-7">
          <Link href="/gaming" className="hidden hover:underline sm:block">{t("gaming")}</Link>
          <Link href="#how-it-works" className="hidden hover:underline md:block">{marketing("nav.features")}</Link>
          <Link href="/about" className="hidden hover:underline lg:block">{t("about")}</Link>
          <ThemeToggle />
          <Link href={start} className="suite-button px-4 py-2.5">{shell("nav.create")}</Link>
        </nav>
      </div>
    </header>
    <main>
      <section className="mx-auto max-w-7xl px-5 pb-12 pt-12 sm:px-8 lg:pt-16">
        <Announcements userId={session?.user?.id} landing className="mb-6" />
        <p className="suite-kicker mb-5 flex items-center gap-3 text-muted-foreground"><span aria-hidden className="h-px w-8 bg-current" />{gaming ? t("gaming") : t("eyebrow")}</p>
        <div className="grid items-end gap-7 lg:grid-cols-[1.45fr_1fr] lg:gap-16">
          <h1 className="max-w-3xl font-display text-5xl font-semibold leading-[1.02] tracking-[-0.055em] sm:text-6xl xl:text-7xl">{t(gaming ? "gamingHeadline" : "headline")}</h1>
          <div className="pb-1">
            <p className="max-w-lg text-base leading-relaxed text-muted-foreground sm:text-lg">{t(gaming ? "gamingDescription" : "description")}</p>
            <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-3">
              <Link href={start} className="suite-button px-5 py-3.5">{t(gaming ? "gamingStart" : "start")}</Link>
              <Link href="#how-it-works" className="text-sm font-medium underline underline-offset-4">{marketing("nav.features")}</Link>
            </div>
          </div>
        </div>
        <div className="suite-preview mt-10 grid overflow-hidden rounded-3xl border lg:grid-cols-[0.8fr_1.2fr]">
          <div className="flex flex-col justify-between p-6 sm:p-9">
            <div className="flex flex-wrap items-center justify-between gap-3"><span className="suite-kicker text-muted-foreground">{t("workflow")}</span><span className="rounded-full border px-3 py-1 text-xs font-medium">ContentSuite</span></div>
            <StudioStoryboard className="mx-auto my-5 max-w-xl" />
            <div className="grid grid-cols-3 gap-2 border-t pt-5">
              {[{ Icon: Upload, label: home("upload") }, { Icon: Scissors, label: t("review") }, { Icon: Download, label: t("export") }].map(({ Icon, label }) => <span key={label} className="flex flex-col gap-2 text-sm font-medium sm:flex-row sm:items-center"><Icon aria-hidden className="size-4 shrink-0" />{label}</span>)}
            </div>
          </div>
          <figure className="flex flex-col justify-center gap-5 border-t bg-card p-5 sm:p-8 lg:border-l lg:border-t-0">
            <Link href="/demo" className="overflow-hidden rounded-xl border transition-opacity hover:opacity-90">
              <Image src="/showcase/projects-desktop.png" alt={t("previewTitle")} width={1440} height={1000} sizes="(min-width: 1024px) 650px, 100vw" className="h-auto w-full" />
            </Link>
            <figcaption><h2 className="font-display text-2xl font-semibold">{t("previewTitle")}</h2><p className="mt-2 text-sm leading-relaxed text-muted-foreground">{t("previewBody")}</p><Link href="/demo" className="mt-3 inline-block text-sm font-semibold underline underline-offset-4">{t("previewLink")}</Link></figcaption>
          </figure>
        </div>
      </section>
      <section id="how-it-works" className="mx-auto max-w-7xl scroll-mt-8 px-5 py-12 sm:px-8 lg:py-20">
        <div className="grid gap-5 border-t pt-10 md:grid-cols-2 md:items-end">
          <h2 className="max-w-xl font-display text-4xl font-semibold tracking-tight sm:text-5xl">{t("examples")}</h2>
          <p className="text-base text-muted-foreground md:text-right">{t("workflow")}</p>
        </div>
        <div className="mt-9 grid gap-4 md:grid-cols-3">
          {[{ Icon: Upload, title: "upload", body: "description" }, { Icon: Scissors, title: "review", body: "reviewBody" }, { Icon: Download, title: "export", body: "exportBody" }].map(({ Icon, title, body }) => <article key={title} className="suite-frame p-7">
            <span className="mb-7 inline-flex rounded-xl bg-brand-soft p-3"><Icon aria-hidden className="size-6" /></span><h3 className="font-display text-xl font-semibold">{t(title)}</h3><p className="mt-3 text-base leading-relaxed text-muted-foreground">{t(body)}</p>
          </article>)}
        </div>
      </section>
      {!gaming && <section className="mx-auto max-w-7xl px-5 pb-12 sm:px-8">
        <div className="flex flex-wrap items-center justify-between gap-6 rounded-3xl bg-brand px-7 py-10 text-brand-foreground sm:px-10">
          <div className="flex items-center gap-5"><Gamepad2 aria-hidden className="hidden size-12 shrink-0 sm:block" /><div><p className="suite-kicker">{t("gaming")}</p><h2 className="mt-2 font-display text-3xl font-semibold sm:text-4xl">{t("gamingHeadline")}</h2></div></div>
          <Link href="/gaming" className="rounded-xl bg-[#202720] px-5 py-3 font-semibold text-white">{t("gamingStart")}</Link>
        </div>
      </section>}
      <section id="pricing" className="border-y bg-canvas">
        <div className="mx-auto grid max-w-7xl gap-8 px-5 py-16 sm:px-8 md:grid-cols-2 md:items-center">
          <h2 className="max-w-lg font-display text-4xl font-semibold tracking-tight">{t("local")}</h2>
          <div><p className="text-base leading-relaxed text-muted-foreground">{t("localBody")}</p><Link href={start} className="suite-button mt-6 inline-flex px-6 py-3">{t("start")}</Link></div>
        </div>
      </section>
      <FaqSection gaming={gaming} />
    </main>
    <SiteFooter />
  </div>;
}

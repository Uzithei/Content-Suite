"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { Brand } from "@/components/brand";
import { PRODUCT_TERMS_URL } from "@/lib/site";

export function SiteFooter() {
  const t = useTranslations("marketing");
  const studio = useTranslations("home.studio");
  return <footer className="border-t px-6 py-12">
    <div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-8">
      <div><Link href="/"><Brand /></Link><p className="mt-3 max-w-sm text-sm leading-relaxed text-muted-foreground">{studio("description")}</p></div>
      <nav aria-label={t("footer.columns.product")} className="flex flex-wrap items-start gap-6 text-sm text-muted-foreground">
        <Link href="/about">{studio("about")}</Link><Link href="/gaming">{studio("gaming")}</Link><Link href="/faq">{t("nav.faq")}</Link><Link href="/blog">{t("nav.blog")}</Link><Link href="/changelog">{t("links.changelog.label")}</Link>
      </nav>
      <a href={PRODUCT_TERMS_URL} className="w-full text-sm text-muted-foreground underline underline-offset-4">{studio("footer")}</a>
    </div>
  </footer>;
}

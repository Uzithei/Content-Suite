import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import LandingPage from "@/components/landing-page";
import { getSiteUrl, SITE_NAME } from "@/lib/site";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("home.studio");
  return { title: `${t("gaming")} | ${SITE_NAME}`, description: t("gamingDescription"), alternates: { canonical: `${getSiteUrl()}/gaming` } };
}

export default function GamingPage() {
  return <LandingPage gaming />;
}

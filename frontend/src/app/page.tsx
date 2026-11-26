import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { HomeRouter } from "@/components/home-router";
import { getLandingFaqs } from "@/lib/landing-faq";
import { SITE_NAME, getSiteUrl } from "@/lib/site";

const siteUrl = getSiteUrl();

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("marketing");
  const studio = await getTranslations("home.studio");
  const title = `${SITE_NAME} — ${studio("headline")}`;

  return {
    title: {
      absolute: title,
    },
    description: studio("description"),
    alternates: {
      canonical: siteUrl,
    },
    keywords: [
      t("metadata.keywords.clipper"),
      t("metadata.keywords.openSource"),
      t("metadata.keywords.shorts"),
      t("metadata.keywords.longToShorts"),
      t("metadata.keywords.maker"),
    ],
    openGraph: {
      title,
      description: studio("description"),
      url: siteUrl,
      siteName: "ContentSuite",
      type: "website",
    },
    twitter: {
      card: "summary_large_image",
      title,
      description: studio("description"),
    },
  };
}

export default async function HomePage() {
  const t = await getTranslations("marketing");
  const structuredData = [
    {
      "@context": "https://schema.org",
      "@type": "Organization",
      name: "ContentSuite",
      url: siteUrl,
      logo: `${siteUrl}/brand-mark.svg`,
    },
    {
      "@context": "https://schema.org",
      "@type": "SoftwareApplication",
      name: "ContentSuite",
      applicationCategory: "MultimediaApplication",
      operatingSystem: "Web, Docker",
      url: siteUrl,
      description: t("metadata.structured.software"),
      featureList: [
        t("metadata.structured.featureDiscovery"),
        t("metadata.structured.featureCrop"),
        t("metadata.structured.featureCaptions"),
        t("metadata.structured.featureExports"),
        t("metadata.structured.featureSelfHost"),
      ],
      offers: {
        "@type": "Offer",
        price: "0",
        priceCurrency: "USD",
        category: t("metadata.structured.offerCategory"),
      },
    },
    {
      "@context": "https://schema.org",
      "@type": "WebSite",
      name: "ContentSuite",
      url: siteUrl,
      description: t("metadata.structured.website"),
    },
    {
      "@context": "https://schema.org",
      "@type": "FAQPage",
      mainEntity: getLandingFaqs(t).map((faq) => ({
        "@type": "Question",
        name: faq.question,
        acceptedAnswer: { "@type": "Answer", text: faq.answer },
      })),
    },
  ];

  return (
    <>
      {structuredData.map((entry) => (
        <script
          key={entry["@type"]}
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(entry) }}
        />
      ))}
      <HomeRouter />
    </>
  );
}

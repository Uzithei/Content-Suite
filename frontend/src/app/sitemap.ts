import type { MetadataRoute } from "next";

import { blogPosts } from "@/lib/blog-posts";
import { readChangelog } from "@/lib/changelog";
import { seoPages } from "@/lib/seo-pages";
import { getSiteUrl } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  const siteUrl = getSiteUrl();
  const latestChangelog = readChangelog()[0];
  if (!latestChangelog) {
    throw new Error("CHANGELOG.md has no dated sections");
  }
  const changelogUpdated = new Date(`${latestChangelog.date}T00:00:00.000Z`);
  const currentDate = new Date("2026-07-27T00:00:00.000Z");
  const latestBlogUpdate = new Date(Math.max(...blogPosts.map(post => new Date(`${post.updatedAt}T00:00:00.000Z`).getTime())));

  return [
    { url: `${siteUrl}/about`, changeFrequency: "monthly", priority: 0.6 },
    { url: `${siteUrl}/gaming`, changeFrequency: "monthly", priority: 0.9 },
    {
      url: siteUrl,
      lastModified: new Date("2026-10-26T00:00:00.000Z"),
      changeFrequency: "weekly",
      priority: 1,
    },
    {
      url: `${siteUrl}/demo`,
      lastModified: new Date("2026-11-26T00:00:00.000Z"),
      changeFrequency: "monthly",
      priority: 0.9,
    },
    ...seoPages.map((page) => ({
      url: `${siteUrl}/${page.slug}`,
      lastModified: new Date(`${page.updatedAt}T00:00:00.000Z`),
      changeFrequency: "monthly" as const,
      priority: 0.9,
    })),
    {
      url: `${siteUrl}/blog`,
      lastModified: latestBlogUpdate,
      changeFrequency: "weekly",
      priority: 0.8,
    },
    ...blogPosts.map((post) => ({
      url: `${siteUrl}/blog/${post.slug}`,
      images: post.image ? [`${siteUrl}${post.image.src}`] : undefined,
      lastModified: new Date(`${post.updatedAt}T00:00:00.000Z`),
      changeFrequency: "monthly" as const,
      priority: 0.8,
    })),
    {
      url: `${siteUrl}/faq`,
      lastModified: new Date("2026-11-05T00:00:00.000Z"),
      changeFrequency: "monthly",
      priority: 0.7,
    },
    {
      url: `${siteUrl}/changelog`,
      lastModified: changelogUpdated,
      changeFrequency: "weekly",
      priority: 0.5,
    },
    {
      url: `${siteUrl}/affiliate`,
      lastModified: new Date("2026-10-09T00:00:00.000Z"),
      changeFrequency: "monthly",
      priority: 0.6,
    },
    {
      url: `${siteUrl}/privacy`,
      lastModified: new Date("2026-10-05T00:00:00.000Z"),
      changeFrequency: "yearly",
      priority: 0.2,
    },
    {
      url: `${siteUrl}/terms`,
      lastModified: currentDate,
      changeFrequency: "yearly",
      priority: 0.2,
    },
  ];
}

/** Analytics must have an explicit deployment-owned script destination. */
export function tillyAnalyticsConfig(websiteId?: string, scriptUrl?: string) {
  if (!websiteId?.trim() || !scriptUrl?.trim()) return null;
  try {
    const url = new URL(scriptUrl.trim());
    if (!["http:", "https:"].includes(url.protocol)) return null;
    if (url.username || url.password) return null;
    return { websiteId: websiteId.trim(), scriptUrl: url.toString() };
  } catch {
    return null;
  }
}

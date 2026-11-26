export const SITE_NAME = "ContentSuite";
export const COMPANY_NAME = process.env.NEXT_PUBLIC_COMPANY_NAME?.trim() || SITE_NAME;
export const COMPANY_REGISTRATION_NUMBER = process.env.NEXT_PUBLIC_COMPANY_REGISTRATION_NUMBER?.trim() || "";
export const COMPANY_REGISTERED_ADDRESS = process.env.NEXT_PUBLIC_COMPANY_REGISTERED_ADDRESS?.trim() || "";
export const SUPPORT_EMAIL = process.env.NEXT_PUBLIC_SUPPORT_EMAIL?.trim() || "";
export const PRIVACY_EMAIL = process.env.NEXT_PUBLIC_PRIVACY_EMAIL?.trim() || SUPPORT_EMAIL;
export const DEFAULT_SITE_URL = "http://localhost:3107";

function httpUrl(value: string | undefined): string | null {
  if (!value?.trim()) return null;
  try {
    const url = new URL(value.trim());
    return ["http:", "https:"].includes(url.protocol) ? url.toString().replace(/\/$/, "") : null;
  } catch {
    return null;
  }
}

export const HOSTED_APP_URL = httpUrl(process.env.NEXT_PUBLIC_APP_URL) || DEFAULT_SITE_URL;
export const REPOSITORY_URL = httpUrl(process.env.NEXT_PUBLIC_REPOSITORY_URL);
export const PROJECT_URL = REPOSITORY_URL || "/about";
export const PRODUCT_TERMS_URL = "/terms";
export const DISCORD_COMMUNITY_URL = httpUrl(process.env.NEXT_PUBLIC_COMMUNITY_URL);
export const APP_STORE_ID = process.env.NEXT_PUBLIC_APP_STORE_ID?.trim() || "";
export const APP_STORE_CREATOR_OFFER_URL = httpUrl(process.env.NEXT_PUBLIC_APP_STORE_CREATOR_OFFER_URL);

/** Optional source navigation; an unpublished repository leads to product information. */
export function projectFileUrl(path: string) {
  return REPOSITORY_URL ? `${REPOSITORY_URL}/blob/main/${path}` : "/about";
}

/** Local by default; deployments explicitly configure their own MCP service. */
export function getMcpUrl() {
  return httpUrl(process.env.NEXT_PUBLIC_MCP_URL) || "http://localhost:9100/mcp";
}

export function appStoreRedeemUrl(code: string) {
  if (!/^\d+$/.test(APP_STORE_ID)) return "";
  return `https://apps.apple.com/redeem?ctx=offercodes&id=${APP_STORE_ID}&code=${encodeURIComponent(code.toUpperCase())}`;
}

export function getSiteUrl() {
  return new URL(HOSTED_APP_URL).origin;
}

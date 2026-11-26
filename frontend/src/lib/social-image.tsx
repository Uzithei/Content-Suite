import { ImageResponse } from "next/og";
import { SITE_NAME } from "@/lib/site";

/** Uses the bundled ImageResponse font; no external font request is needed. */
export async function createSocialImageResponse() {
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 64, background: "#101210", color: "#f6f7f3", fontFamily: "sans-serif" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 20, fontSize: 34, fontWeight: 700 }}>
        <svg width="64" height="64" viewBox="0 0 64 64"><rect width="64" height="64" rx="17" fill="#c6f35b" /><path d="M24 15H15v34h9M40 15h9v34h-9M28 24l12 8-12 8Z" fill="none" stroke="#18210b" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" /></svg>
        {SITE_NAME}
      </div>
      <div style={{ display: "flex", maxWidth: 950, fontSize: 82, fontWeight: 700, letterSpacing: -4, lineHeight: 1.05 }}>Your next creation starts here.</div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 26 }}>
        <span style={{ color: "#c6f35b" }}>Find the moments. Make them yours.</span>
        <span>Upload · Edit · Export</span>
      </div>
    </div>,
    { width: 1200, height: 630 },
  );
}

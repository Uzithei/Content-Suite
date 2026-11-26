import { youtubeVideoId } from "@/lib/youtube-url";
import type { ClipLength } from "@/lib/clip-duration";

/** A source timestamp, never a trim start. Reject ambiguous or malformed times. */
export function parseMomentTimestamp(raw: string): number | null {
  let value = raw.trim();
  if (youtubeVideoId(value)) {
    const url = new URL(value);
    value = url.searchParams.get("t") ?? url.searchParams.get("start") ?? new URLSearchParams(url.hash.slice(1)).get("t") ?? "";
  }
  let seconds: number;
  if (/^\d+$/.test(value)) seconds = Number(value);
  else if (/^\d+:\d{2}(?::\d{2})?$/.test(value)) {
    const parts = value.split(":").map(Number);
    if (parts.slice(1).some((part) => part >= 60)) return null;
    seconds = parts.reduce((total, part) => total * 60 + part, 0);
  } else {
    const units = /^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/.exec(value);
    if (!units || !value) return null;
    seconds = Number(units[1] ?? 0) * 3600 + Number(units[2] ?? 0) * 60 + Number(units[3] ?? 0);
  }
  return Number.isSafeInteger(seconds) && seconds >= 0 && seconds <= 86400 ? seconds : null;
}

export function momentTimestamp(seconds: number): string {
  const value = Math.floor(seconds);
  const rest = `${Math.floor(value / 60) % 60}`.padStart(2, "0") + ":" + `${value % 60}`.padStart(2, "0");
  return value >= 3600 ? `${Math.floor(value / 3600)}:${rest}` : `${Math.floor(value / 60)}:${`${value % 60}`.padStart(2, "0")}`;
}

export function momentWindow(focus: number, length: ClipLength, duration: number | null): [number, number] {
  const [before, after] = length === "long" ? [60, 90] : [30, 60];
  let start = Math.max(0, focus - before);
  if (duration !== null) start = Math.min(start, Math.max(0, duration - before - after));
  return [start, Math.min(duration ?? Infinity, start + before + after)];
}

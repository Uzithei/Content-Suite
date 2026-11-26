"use client";

import { useTranslations } from "next-intl";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { momentTimestamp, momentWindow, parseMomentTimestamp } from "@/lib/moment-input";
import { INSTRUCTIONS_MAX_CHARS } from "@/lib/workflows";
import type { ClipLength } from "@/lib/clip-duration";

export function MomentRequest({ directed, onDirectedChange, timestamp, onTimestampChange, intent, onIntentChange, length, duration, disabled }: {
  directed: boolean; onDirectedChange: (value: boolean) => void;
  timestamp: string; onTimestampChange: (value: string) => void;
  intent: string; onIntentChange: (value: string) => void;
  length: ClipLength; duration: number | null; disabled: boolean;
}) {
  const t = useTranslations("home.momentRequest");
  const focus = parseMomentTimestamp(timestamp);
  const invalid = timestamp.trim() !== "" && (focus === null || (duration !== null && focus >= duration));
  const range = focus !== null && !invalid ? momentWindow(focus, length, duration) : null;
  return <div className="space-y-4 border-b pb-4">
    <fieldset disabled={disabled} className="flex flex-wrap gap-4">
      <legend className="mb-2 text-sm font-semibold">{t("label")}</legend>
      {[false, true].map((value) => <label key={String(value)} className="flex cursor-pointer items-center gap-2 text-sm">
        <input type="radio" name="moment-mode" checked={directed === value} onChange={() => onDirectedChange(value)} className="accent-brand" />
        {t(value ? "specific" : "discover")}
      </label>)}
    </fieldset>
    {directed && <>
      <div className="space-y-1.5">
        <label htmlFor="moment-timestamp" className="text-sm font-medium">{t("timestamp")}</label>
        <Input id="moment-timestamp" value={timestamp} onChange={(event) => onTimestampChange(event.target.value)}
          onBlur={() => { if (focus !== null && !invalid) onTimestampChange(momentTimestamp(focus)); }}
          placeholder="6:35" disabled={disabled} aria-invalid={invalid || undefined} aria-describedby="moment-time-hint moment-range" />
        <p id="moment-time-hint" className="text-xs text-muted-foreground">{t("timeHint")}</p>
        {invalid && <p role="alert" className="text-sm text-destructive">{t(duration !== null && focus !== null && focus >= duration ? "outside" : "invalid")}</p>}
      </div>
      <div className="space-y-1.5">
        <label htmlFor="moment-intent" className="text-sm font-medium">{t("intent")}</label>
        <Textarea id="moment-intent" value={intent} onChange={(event) => onIntentChange(event.target.value)} rows={3}
          maxLength={INSTRUCTIONS_MAX_CHARS} placeholder={t("placeholder")} disabled={disabled} aria-describedby="moment-intent-hint" />
        <p id="moment-intent-hint" className="text-xs text-muted-foreground">{t("intentHint")}</p>
      </div>
      <p id="moment-range" aria-live="polite" className="rounded-lg bg-muted p-3 text-sm text-muted-foreground">
        {range ? t("range", { start: momentTimestamp(range[0]), end: momentTimestamp(range[1]) }) : t("rangeEmpty")}
      </p>
    </>}
  </div>;
}

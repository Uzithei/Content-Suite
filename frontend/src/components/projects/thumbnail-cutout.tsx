"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { ThumbnailCutout } from "@/lib/creator-projects";

export function ThumbnailCutoutEditor({ url, initial, apply, cancel }: {
  url: string; initial?: ThumbnailCutout | null; apply: (value: ThumbnailCutout) => void; cancel: () => void;
}) {
  const [points, setPoints] = useState<[number, number][]>(initial?.points ?? []);
  const [cursor, setCursor] = useState<[number, number]>([.5, .5]);
  const area = Math.abs(points.reduce((total, point, index) => {
    const next = points[(index+1)%points.length]; return total + point[0]*next[1] - next[0]*point[1];
  }, 0))/2;
  function add(point: [number, number]) { setCursor(point); setPoints(previous => previous.length < 40 ? [...previous, point] : previous); }
  return <section className="space-y-3 rounded-lg border bg-muted/30 p-3" aria-label="Subject cutout">
    <p className="text-sm">Click around the subject in order, then apply. Use up to 40 points. Keep the face, hair and reaction you want to emphasize.</p>
    <button type="button" aria-label="Trace subject outline. Arrow keys move the cursor; Enter adds a point."
      className="relative block w-full cursor-crosshair overflow-hidden rounded-md border focus-visible:outline-2 focus-visible:outline-ring"
      onClick={event => { if (event.detail === 0) { add(cursor); return; } const rect = event.currentTarget.getBoundingClientRect(); add([Math.max(0, Math.min(1, (event.clientX-rect.left)/rect.width)), Math.max(0, Math.min(1, (event.clientY-rect.top)/rect.height))]); }}
      onKeyDown={event => { const delta: Record<string, [number, number]> = { ArrowLeft: [-.01, 0], ArrowRight: [.01, 0], ArrowUp: [0, -.01], ArrowDown: [0, .01] }; if (delta[event.key]) { event.preventDefault(); const [x, y] = delta[event.key]; setCursor(([a, b]) => [Math.max(0, Math.min(1, a+x)), Math.max(0, Math.min(1, b+y))]); } }}>
      <svg viewBox="0 0 1280 720" className="block w-full" aria-hidden="true">
        <image href={url} width="1280" height="720" />
        <polygon points={points.map(([x, y]) => `${x*1280},${y*720}`).join(" ")} fill="rgba(249,115,22,.25)" stroke="white" strokeWidth="3" />
        {points.map(([x, y], index) => <circle key={index} cx={x*1280} cy={y*720} r="6" fill="#f97316" stroke="white" strokeWidth="2" />)}
        <path d={`M ${cursor[0]*1280-12} ${cursor[1]*720} h 24 M ${cursor[0]*1280} ${cursor[1]*720-12} v 24`} stroke="white" strokeWidth="2" />
      </svg>
    </button>
    <p className="text-xs text-muted-foreground" aria-live="polite">{points.length} / 40 points. Keyboard: focus the frame, move with arrow keys, press Enter to add a point.</p>
    <div className="flex flex-wrap gap-2">
      <Button type="button" variant="outline" disabled={!points.length} onClick={() => setPoints(points.slice(0, -1))}>Undo point</Button>
      <Button type="button" variant="outline" disabled={!points.length} onClick={() => setPoints([])}>Clear outline</Button>
      <Button type="button" disabled={points.length < 3 || area < .0005} onClick={() => apply({ x: .75, y: .55, height: .7, outline: true, ...initial, points })}>Apply cutout</Button>
      <Button type="button" variant="ghost" onClick={cancel}>Cancel tracing</Button>
    </div>
  </section>;
}

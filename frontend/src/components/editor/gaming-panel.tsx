"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { clamp, timecode, uid, type EditDocument, type EditorState, type FrameRegion, type ZoomCue } from "@/lib/editor/document";
import { insertReplay, updateRegion } from "@/lib/editor/gaming";
import { Range, Section } from "./studio-ui";

type Update = (change: (doc: EditDocument) => EditDocument, group?: string) => void;

function RegionControls({ region, label, change }: { region: FrameRegion; label: string; change: (next: FrameRegion) => void }) {
  return <div className="space-y-3">{(["width", "height", "x", "y"] as const).map(key => <Range key={key}
    label={`${label} ${key === "x" ? "left" : key === "y" ? "top" : key}`} value={region[key] * 100}
    min={key === "width" || key === "height" ? 2 : 0} max={key === "x" ? (1 - region.width) * 100 : key === "y" ? (1 - region.height) * 100 : 100}
    step={1} unit="%" onChange={value => change(updateRegion(region, key, value / 100))} />)}</div>;
}

function ZoomRow({ cue, doc, duration, update, seek }: { cue: ZoomCue; doc: EditDocument; duration: number; update: Update; seek: (time: number) => void }) {
  const others = (doc.zooms ?? []).filter(item => item.id !== cue.id);
  const before = Math.max(0, ...others.filter(item => item.end <= cue.start).map(item => item.end));
  const after = Math.min(duration, ...others.filter(item => item.start >= cue.end).map(item => item.start));
  const change = (patch: Partial<ZoomCue>) => update(current => ({ ...current, zooms: current.zooms?.map(item => item.id === cue.id ? { ...item, ...patch } : item) }), `zoom-${cue.id}`);
  return <div className="space-y-3 rounded-md border p-3">
    <div className="flex items-center justify-between gap-2"><Button size="sm" variant="ghost" onClick={() => seek(cue.start)}>Preview {timecode(cue.start)}</Button><Button size="sm" variant="ghost" aria-label={`Remove zoom at ${timecode(cue.start)}`} onClick={() => update(current => ({ ...current, zooms: current.zooms?.filter(item => item.id !== cue.id) }))}>Remove</Button></div>
    <div className="grid grid-cols-2 gap-2">{(["start", "end"] as const).map(edge => <label key={edge} className="space-y-1 text-xs">{edge === "start" ? "Zoom starts (s)" : "Zoom ends (s)"}<Input type="number" step="0.1" min={edge === "start" ? before : cue.start + .04} max={edge === "start" ? cue.end - .04 : after} value={cue[edge]} onChange={event => {
      const value = event.target.valueAsNumber;
      if (Number.isFinite(value)) change({ [edge]: clamp(value, edge === "start" ? before : cue.start + .04, edge === "start" ? cue.end - .04 : after) });
    }} /></label>)}</div>
    <Range label="Timed zoom" value={cue.zoom} min={1} max={3} step={.05} unit="×" onChange={zoom => change({ zoom })} />
    <Range label="Zoom horizontal focus" value={cue.x * 100} min={0} max={100} unit="%" onChange={value => change({ x: value / 100 })} />
    <Range label="Zoom vertical focus" value={cue.y * 100} min={0} max={100} unit="%" onChange={value => change({ y: value / 100 })} />
  </div>;
}

export function GamingPanel({ doc, asset, endpoint, time, segmentIndex, update, seek }: {
  doc: EditDocument; asset: EditorState; endpoint: string; time: number; segmentIndex: number; update: Update; seek: (time: number) => void;
}) {
  const cropVideo = useRef<HTMLVideoElement>(null);
  const [notice, setNotice] = useState("");
  const [replaySeconds, setReplaySeconds] = useState(3);
  useEffect(() => { if (cropVideo.current) cropVideo.current.currentTime = time; }, [time, doc.facecam]);
  const camera = doc.facecam;
  const setRegion = (kind: "source" | "target", region: FrameRegion) => update(current => current.facecam ? { ...current, facecam: { ...current.facecam, [kind]: region } } : current, `facecam-${kind}`);
  const segment = doc.segments[segmentIndex];
  const replayEnd = segment ? clamp(time, segment.start, segment.end) : 0;
  const replayStart = segment ? Math.max(segment.start, replayEnd - replaySeconds) : 0;
  return <>
    <Section title="Independent facecam" description="Crop the camera from your recording and place it over gameplay. Click the source image to reposition the crop.">
      <label className="flex items-center justify-between gap-3 text-sm">Show facecam<Switch checked={!!camera} onCheckedChange={enabled => update(current => ({ ...current,
        framing: enabled && current.framing.fit === "auto" ? { ...current.framing, fit: "contain" } : current.framing,
        facecam: enabled ? { source: { x: 0, y: 0, width: .25, height: .3 }, target: { x: .05, y: .05, width: .4, height: .22 } } : null }))} /></label>
      {camera && <>
        <div className="relative overflow-hidden rounded-md border bg-black" style={{ aspectRatio: `${asset.width}/${asset.height}` }} onPointerDown={event => {
          const bounds = event.currentTarget.getBoundingClientRect();
          setRegion("source", { ...camera.source, x: clamp((event.clientX - bounds.left) / bounds.width - camera.source.width / 2, 0, 1 - camera.source.width), y: clamp((event.clientY - bounds.top) / bounds.height - camera.source.height / 2, 0, 1 - camera.source.height) });
        }}>
          <video ref={cropVideo} src={`${endpoint}/media/clean.mp4`} muted playsInline preload="auto" className="pointer-events-none h-full w-full object-contain" onLoadedMetadata={() => { if (cropVideo.current) cropVideo.current.currentTime = time; }} />
          <div className="pointer-events-none absolute border-2 border-yellow-400 bg-yellow-400/10" style={{ left: `${camera.source.x * 100}%`, top: `${camera.source.y * 100}%`, width: `${camera.source.width * 100}%`, height: `${camera.source.height * 100}%` }} />
        </div>
        <RegionControls region={camera.source} label="Camera crop" change={region => setRegion("source", region)} />
        <details><summary className="cursor-pointer text-sm font-medium">Facecam position and size</summary><div className="mt-3"><RegionControls region={camera.target} label="Facecam" change={region => setRegion("target", region)} /></div></details>
      </>}
    </Section>
    <Section title="Timed zooms" description="Add a punch-in at the playhead, then set its length and focus. These follow the source footage through cuts and replays.">
      <Button variant="outline" size="sm" className="w-full" disabled={(doc.zooms?.length ?? 0) >= 32 || asset.duration < .04} onClick={() => {
        const start = clamp(time, 0, asset.duration - .04);
        const cues = doc.zooms ?? [];
        if (cues.some(cue => start >= cue.start && start < cue.end)) { setNotice("A zoom already covers this moment. Adjust it below or move the playhead."); return; }
        const end = Math.min(asset.duration, start + 2, ...cues.filter(cue => cue.start > start).map(cue => cue.start));
        if (end - start < .04) { setNotice("Move the playhead away from the next zoom."); return; }
        update(current => ({ ...current, zooms: [...(current.zooms ?? []), { id: uid(), start, end, zoom: 1.5, x: current.framing.x, y: current.framing.y }].sort((a, b) => a.start - b.start) }));
        setNotice("");
      }}>Add zoom at playhead</Button>
      {notice && <p role="status" className="text-xs text-muted-foreground">{notice}</p>}
      {doc.zooms?.map(cue => <ZoomRow key={cue.id} cue={cue} doc={doc} duration={asset.duration} update={update} seek={seek} />)}
    </Section>
    <Section title="Instant replay" description="Repeat the seconds immediately before the playhead, then continue the selected cut. Captions and audio repeat with it. Undo removes the replay.">
      <label className="space-y-1 text-xs">Replay length (seconds)<Input type="number" value={replaySeconds} min={.1} max={30} step={.5} onChange={event => { if (Number.isFinite(event.target.valueAsNumber)) setReplaySeconds(clamp(event.target.valueAsNumber, .1, 30)); }} /></label>
      <p className="text-xs text-muted-foreground">{timecode(replayStart)}–{timecode(replayEnd)} of the source</p>
      <Button variant="outline" size="sm" className="w-full" disabled={replayEnd - replayStart < .04 || doc.segments.length > 98} onClick={() => update(current => insertReplay(current, segmentIndex, replayStart, replayEnd))}>Insert replay</Button>
    </Section>
  </>;
}

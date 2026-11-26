"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { clamp, type EditDocument, type MusicBed } from "@/lib/editor/document";
import { Range, Section } from "./studio-ui";

export function MusicPanel({ doc, endpoint, update }: { doc: EditDocument; endpoint: string; update: (change: (doc: EditDocument) => EditDocument, group?: string) => void }) {
  const file = useRef<HTMLInputElement>(null);
  const uploadController = useRef<AbortController | null>(null);
  useEffect(() => () => uploadController.current?.abort(), []);
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  const music = doc.music;
  const change = (patch: Partial<MusicBed>) => update(current => current.music ? { ...current, music: { ...current.music, ...patch } } : current, "music-mix");
  async function upload(selected: File) {
    setError("");
    if (selected.size > 50 * 1024 * 1024) { setError("Choose an audio file of at most 50 MB."); return; }
    setBusy(true);
    const controller = new AbortController();
    uploadController.current = controller;
    try {
      const response = await fetch(`${endpoint}/music?name=${encodeURIComponent(selected.name.slice(-120))}`, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: selected, signal: controller.signal });
      const result = await response.json();
      if (controller.signal.aborted) return;
      if (!response.ok) throw Error(typeof result.detail === "string" ? result.detail : "Could not import this audio file.");
      update(current => ({ ...current, music: result as MusicBed }));
    } catch (failure) { if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Could not import music."); }
    finally { if (!controller.signal.aborted) { setBusy(false); if (file.current) file.current.value = ""; } }
  }
  return <Section title="Music bed" description="Import a local audio track, up to 50 MB and 10 minutes. The mix stays with this editable draft.">
    <Input ref={file} type="file" aria-label="Import music track" accept=".wav,.mp3,.flac,.ogg,.opus,.m4a,.mp4,.aac" disabled={busy} onChange={event => { const selected = event.target.files?.[0]; if (selected) void upload(selected); }} />
    {busy && <p role="status" className="text-xs text-muted-foreground">Preparing local audio…</p>}
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    {music && <>
      <div className="flex items-center justify-between gap-2"><p className="min-w-0 truncate text-sm" title={music.name}>{music.name}</p><Button variant="ghost" size="sm" onClick={() => update(current => ({ ...current, music: null }))}>Remove music</Button></div>
      <Range label="Music volume" value={music.volume * 100} min={0} max={100} unit="%" onChange={value => change({ volume: value / 100 })} />
      <label className="space-y-1 text-xs">Start music at (seconds)<Input type="number" min={0} max={music.duration - .04} step={.1} value={music.offset} onChange={event => { if (Number.isFinite(event.target.valueAsNumber)) change({ offset: clamp(event.target.valueAsNumber, 0, music.duration - .04) }); }} /></label>
      <label className="flex items-center justify-between gap-2 text-sm">Loop music<Switch checked={music.loop} onCheckedChange={loop => change({ loop })} /></label>
      <label className="flex items-center justify-between gap-2 text-sm">Lower music during speech<Switch checked={music.duck} onCheckedChange={duck => change({ duck })} /></label>
      {music.duck && <><Range label="Music level during speech" value={music.duckVolume * 100} min={0} max={100} unit="%" onChange={value => change({ duckVolume: value / 100 })} /><p className="text-xs text-muted-foreground">Follows timed transcript words, including cuts and replays. Muting the original audio also disables ducking.{!doc.words.length && " Add timed words to mark speech in this clip."}</p></>}
      <Range label="Music fade in" value={music.fadeIn} min={0} max={5} step={.1} unit="s" onChange={fadeIn => change({ fadeIn })} />
      <Range label="Music fade out" value={music.fadeOut} min={0} max={5} step={.1} unit="s" onChange={fadeOut => change({ fadeOut })} />
    </>}
  </Section>;
}

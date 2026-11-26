"use client";

import Link from "next/link";
import { speechLanguages } from "@/lib/speech-languages";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { momentTimestamp } from "@/lib/moment-input";
import { projectRequest, thumbnailTemplates, type ThumbnailTemplate, type Project, type ProjectClip, type ProjectDocument } from "@/lib/creator-projects";

type Profile = ProjectDocument["channel"];
type Preset = { id: string; name: string; profile: Profile };
type Preview = { task_id: string; clip_id: string; basis: string; revision: number; document: Record<string, unknown>; changes: { before: string; after: string; start: number }[] };
const selectClass = "h-10 rounded-md border bg-background px-3 text-sm";

export function ChannelSettings({ project, document, change, save, work }: { project: Project; document: ProjectDocument; change: (next: ProjectDocument) => void; save: () => Promise<Project | null>; work: (operation: () => Promise<void>) => Promise<void> }) {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [clips, setClips] = useState<ProjectClip[]>([]);
  const [clipId, setClipId] = useState("");
  const [alias, setAlias] = useState("");
  const [replacement, setReplacement] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => {
    let active = true;
    Promise.all([projectRequest<{ presets: Preset[] }>("/presets/all"), projectRequest<{ clips: ProjectClip[] }>(`/${project.id}/clips`)])
      .then(([saved, media]) => { if (active) { setPresets(saved.presets); setClips(media.clips); } })
      .catch(error => { if (active) setError(error.message); });
    return () => { active = false; };
  }, [project.id, project.revision]);
  function profile(patch: Partial<Profile>) { setPreview(null); change({ ...document, channel: { ...document.channel, ...patch } }); }
  async function review() {
    setError(""); setMessage(""); setPreview(null);
    if (!await save()) return;
    await work(async () => { try { setPreview(await projectRequest<Preview>(`/${project.id}/channel-preview`, "POST", { clip_id: clipId })); } catch (error) { setError((error as Error).message); } });
  }
  async function apply() {
    if (!preview) return;
    await work(async () => {
      setError("");
      try {
        const response = await fetch(`/api/tasks/${preview.task_id}/clips/${preview.clip_id}/editor`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ basis: preview.basis, revision: preview.revision, document: preview.document }) });
        const result = await response.json(); if (!response.ok) throw new Error(result.detail ?? "Could not apply corrections.");
        setPreview(null); setMessage("Corrections and style saved to the editor draft. Open the editor to review and export this version.");
      } catch (error) { setError((error as Error).message); }
    });
  }
  const clip = clips.find(clip => clip.id === clipId);
  return <div className="space-y-6"><div><h2 className="text-xl font-semibold">Your channel, consistently</h2><p className="mt-1 text-sm text-muted-foreground">Save your caption look and the names your streams use. Review glossary changes before applying them to an editable draft.</p></div>
    {error && <p role="alert" className="rounded-xl border border-destructive/40 p-4 text-sm text-destructive">{error}</p>}{message && <p role="status" className="text-sm">{message}</p>}
    <div className="flex flex-wrap items-end gap-3"><label className="grid flex-1 gap-2 text-sm">Reuse a saved channel<select className={selectClass} defaultValue="" onChange={event => { const saved = presets.find(preset => preset.id === event.target.value); if (saved) profile(saved.profile); }}><option value="">Choose a preset</option>{presets.map(preset => <option key={preset.id} value={preset.id}>{preset.name}</option>)}</select></label><Button variant="outline" disabled={!document.channel.name.trim()} onClick={() => void work(async () => {
      try { const saved = await projectRequest<Preset>("/presets/all", "POST", document.channel); setPresets(current => [...current.filter(preset => preset.id !== saved.id), saved]); setMessage("Channel preset saved for reuse in any project"); setError(""); }
      catch (error) { setError((error as Error).message); }
    })}>Save channel preset</Button></div>
    <div className="grid gap-4 sm:grid-cols-2"><label className="grid gap-2 text-sm">Channel preset name<Input maxLength={120} value={document.channel.name} onChange={event => profile({ name: event.target.value })} placeholder="My gaming channel" /></label><label className="grid gap-2 text-sm">Spoken language<select aria-label="Spoken language" className={selectClass} value={document.channel.speech_language ?? "workspace"} onChange={event => profile({ speech_language: event.target.value })}><option value="workspace">Use workspace setting</option><option value="auto">Detect automatically</option>{speechLanguages.map(([code, name]) => <option key={code} value={code}>{name.charAt(0).toUpperCase() + name.slice(1)}</option>)}</select></label><label className="grid gap-2 text-sm">Writing language<select className={selectClass} value={document.channel.language} onChange={event => profile({ language: event.target.value })}><option value="auto">Follow the clip</option><option value="English">English</option><option value="Hindi">Hindi</option><option value="Hinglish">Hinglish</option></select></label><label className="grid gap-2 text-sm">Caption look<select className={selectClass} value={document.channel.caption_template} onChange={event => profile({ caption_template: event.target.value })}>{["default", "hormozi", "mrbeast", "minimal", "tiktok", "neon", "podcast"].map(name => <option key={name} value={name}>{name}</option>)}</select></label><label className="grid gap-2 text-sm">Default cover template<select aria-label="Default cover template" className={selectClass} value={document.channel.thumbnail_template ?? "classic"} onChange={event => profile({ thumbnail_template: event.target.value as ThumbnailTemplate })}>{thumbnailTemplates.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label><label className="grid gap-2 text-sm">Brand accent<input className="h-10 w-20" type="color" value={document.channel.brand_color} onChange={event => profile({ brand_color: event.target.value })} /></label></div>
    <p className="text-xs text-muted-foreground">Save the spoken language before generating new reels. For Hindi/Hinglish streams, start with Hindi. Automatic detection follows the audio; it does not translate it. Queued jobs and retries keep their original language choice. Writing language guides post descriptions. New reels use this caption look; existing drafts change only when you apply it below.</p>
    <section className="space-y-4 rounded-xl border bg-card p-5"><h3 className="font-semibold">Names and gaming terms</h3><p className="text-sm text-muted-foreground">Add an exact mishearing and the spelling you want. Corrections keep the spoken timing and preserve the raw transcript.</p><form className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]" onSubmit={event => { event.preventDefault(); if (!alias.trim() || !replacement.trim()) return; profile({ glossary: { ...document.channel.glossary, [alias.trim()]: replacement.trim() } }); setAlias(""); setReplacement(""); }}><label className="grid gap-2 text-sm">Recognized as<Input maxLength={120} value={alias} onChange={event => setAlias(event.target.value)} placeholder="A misspelled name" /></label><label className="grid gap-2 text-sm">Replace with<Input maxLength={120} value={replacement} onChange={event => setReplacement(event.target.value)} placeholder="The correct name" /></label><Button className="self-end" disabled={!alias.trim() || !replacement.trim()}>Add correction</Button></form>
      {Object.entries(document.channel.glossary).map(([from, to]) => <div key={from} className="flex items-center justify-between gap-3 rounded-lg bg-muted/40 p-3 text-sm"><span className="break-words">{from} → <strong>{to}</strong></span><Button size="sm" variant="ghost" aria-label={`Remove correction for ${from}`} onClick={() => { const glossary = { ...document.channel.glossary }; delete glossary[from]; profile({ glossary }); }}>Remove</Button></div>)}
    </section>
    <section className="space-y-4 rounded-xl border bg-card p-5"><h3 className="font-semibold">Review and apply to a clip</h3><label className="grid gap-2 text-sm">Clip to correct<select className={selectClass} value={clipId} onChange={event => { setClipId(event.target.value); setPreview(null); }}><option value="">Choose a project clip</option>{clips.map(clip => <option key={clip.id} value={clip.id}>{clip.title || "Untitled clip"}</option>)}</select></label><div className="flex flex-wrap gap-3"><Button variant="outline" disabled={!clipId} onClick={() => void review()}>Review caption changes</Button>{clip && <Link href={`/tasks/${clip.task_id}/edit?clip=${clip.id}`} className="self-center text-sm underline">Open editor →</Link>}</div>
      {preview && <div className="space-y-3"><p className="text-sm">{preview.changes.length} text corrections. Caption style: {document.channel.caption_template}.</p>{preview.changes.map((change, index) => <p key={index} className="rounded-lg bg-muted/40 p-3 text-sm"><span className="mr-3 text-muted-foreground">{momentTimestamp(change.start)}</span>{change.before} → <strong>{change.after}</strong></p>)}<Button onClick={() => void apply()}>Apply corrections and style</Button></div>}
    </section>
  </div>;
}

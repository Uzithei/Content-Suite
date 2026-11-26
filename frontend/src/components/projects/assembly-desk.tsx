"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { projectRequest, type AssemblyDraft, type Project, type ProjectClip, type ProjectDocument } from "@/lib/creator-projects";
import { momentTimestamp } from "@/lib/moment-input";

type Job = { id: string; title: string; status: string; progress: number; error: string | null; task_id: string; clip_id: string; result?: { task_id: string; clip_id: string; chapters: { start: number; title: string }[] } };

export function AssemblyDesk({ project, document, change, save, work }: { project: Project; document: ProjectDocument; change: (next: ProjectDocument) => void; save: () => Promise<Project | null>; work: (operation: () => Promise<void>) => Promise<void> }) {
  const [clips, setClips] = useState<ProjectClip[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [error, setError] = useState("");
  const [activeId, setActiveId] = useState("");
  const [selectedClip, setSelectedClip] = useState("");
  const drafts = document.assemblies ?? [];
  const draft = drafts.find(item => item.id === activeId) ?? drafts[0];
  const refresh = useCallback(async () => {
    const [media, results] = await Promise.all([projectRequest<{ clips: ProjectClip[] }>(`/${project.id}/clips`), projectRequest<{ assemblies: Job[] }>(`/${project.id}/assemblies`)]);
    setClips(media.clips); setJobs(results.assemblies);
  }, [project.id]);
  useEffect(() => { let active = true; const load = () => { void refresh().catch(error => { if (active) setError(error.message); }); }; load(); const timer = setInterval(load, 5000); return () => { active = false; clearInterval(timer); }; }, [refresh]);
  function update(next: AssemblyDraft) { change({ ...document, assemblies: drafts.map(item => item.id === next.id ? next : item) }); }
  function addDraft() { const id = crypto.randomUUID(); change({ ...document, assemblies: [...drafts, { id, title: "Highlight video", aspect: "landscape", entries: [] }] }); setActiveId(id); }
  function addClip() {
    const clip = clips.find(item => item.id === (selectedClip || clips[0]?.id));
    if (clip && draft) update({ ...draft, entries: [...draft.entries, { clip_id: clip.id, export_id: null, title: (clip.title || `Chapter ${draft.entries.length + 1}`).slice(0, 120) }] });
  }
  function move(index: number, step: number) { if (!draft) return; const entries = [...draft.entries]; [entries[index], entries[index + step]] = [entries[index + step], entries[index]]; update({ ...draft, entries }); }
  async function assemble() {
    if (!draft) return; setError("");
    try { await work(async () => { if (!await save()) return; await projectRequest(`/${project.id}/assemblies`, "POST", { title: draft.title, aspect: draft.aspect, entries: draft.entries }); await refresh(); }); }
    catch (error) { setError((error as Error).message); }
  }
  async function cancel(job: Job) {
    try { const response = await fetch(`/api/tasks/${job.task_id}/clips/${job.clip_id}/editor/exports/${job.id}`, { method: "DELETE" }); if (!response.ok) throw new Error("Could not cancel this assembly"); await refresh(); }
    catch (error) { setError((error as Error).message); }
  }
  return <div className="space-y-6"><div><h2 className="text-xl font-semibold">Build a highlight video</h2><p className="mt-1 text-sm text-muted-foreground">Combine saved clips from different recordings. Existing captions and effects stay in the video. Arrange chapters here; edit each clip before assembly.</p></div>
    <div className="flex flex-wrap gap-3"><Button variant="outline" onClick={addDraft}>New assembly</Button>{draft && <label className="flex items-center gap-2 text-sm">Assembly draft<select className="h-10 rounded-md border bg-background px-3" value={draft.id} onChange={event => setActiveId(event.target.value)}>{drafts.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label>}</div>
    {draft && <div className="space-y-4 rounded-xl border bg-card p-5"><div className="grid gap-3 sm:grid-cols-2"><label className="grid gap-2 text-sm">Highlight video title<Input value={draft.title} maxLength={200} onChange={event => update({ ...draft, title: event.target.value })} /></label><label className="grid gap-2 text-sm">Video shape<select className="h-10 rounded-md border bg-background px-3" value={draft.aspect} onChange={event => update({ ...draft, aspect: event.target.value as AssemblyDraft["aspect"] })}><option value="landscape">Landscape · 16:9</option><option value="vertical">Vertical · 9:16</option><option value="square">Square · 1:1</option></select></label></div>
      <div className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto]"><label className="grid min-w-0 gap-2 text-sm">Add saved clip<select className="h-10 w-full min-w-0 rounded-md border bg-background px-3" value={selectedClip || clips[0]?.id || ""} onChange={event => setSelectedClip(event.target.value)}>{clips.length === 0 && <option value="">Generate a clip first</option>}{clips.map(clip => <option key={clip.id} value={clip.id}>{clip.title || clip.text.slice(0, 70) || "Untitled clip"} · {Math.round(clip.duration)}s</option>)}</select></label><Button variant="outline" disabled={!clips.length || draft.entries.length >= 20} onClick={addClip}>Add to sequence</Button></div>
      <ol className="space-y-3">{draft.entries.map((entry, index) => { const clip = clips.find(item => item.id === entry.clip_id); return <li key={`${entry.clip_id}-${index}`} className="space-y-3 rounded-lg border p-4"><label className="grid gap-1 text-sm">Chapter {index + 1}<Input value={entry.title} maxLength={120} onChange={event => update({ ...draft, entries: draft.entries.map((item, position) => position === index ? { ...item, title: event.target.value } : item) })} /></label><label className="grid gap-1 text-sm">Saved version<select className="h-10 rounded-md border bg-background px-3" value={entry.export_id ?? ""} onChange={event => update({ ...draft, entries: draft.entries.map((item, position) => position === index ? { ...item, export_id: event.target.value || null } : item) })}><option value="">Generated clip</option>{clip?.exports.map((item, version) => <option key={item.id} value={item.id}>Editor export {clip.exports.length - version}</option>)}</select></label><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" disabled={index === 0} onClick={() => move(index, -1)} aria-label={`Move chapter ${index + 1} earlier`}>↑ Earlier</Button><Button size="sm" variant="outline" disabled={index === draft.entries.length - 1} onClick={() => move(index, 1)} aria-label={`Move chapter ${index + 1} later`}>↓ Later</Button><Button size="sm" variant="ghost" onClick={() => update({ ...draft, entries: draft.entries.filter((_, position) => position !== index) })}>Remove chapter {index + 1}</Button>{clip && <Link className="self-center text-sm underline" href={`/tasks/${clip.task_id}/edit?clip=${clip.id}`}>Open clip editor</Link>}</div></li>; })}</ol>
      <p className="text-xs text-muted-foreground">2–20 clips, up to two hours. Clips fit inside the chosen frame. Prepare the first clip in the editor once before assembling. Save changes to keep your sequence.</p>
      <Button disabled={draft.entries.length < 2 || !draft.title.trim()} onClick={() => void assemble()}>Assemble video</Button>
    </div>}
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    <section className="space-y-3"><h3 className="font-semibold">Assembly jobs</h3>{jobs.map(job => <article className="space-y-3 rounded-xl border bg-card p-4" key={job.id}><h4 className="font-medium">{job.title}</h4><p className="text-sm">{job.status} · {job.progress}%</p>{job.error && <p className="text-sm text-destructive">{job.error}</p>}{["queued", "rendering"].includes(job.status) && <Button variant="outline" size="sm" onClick={() => void cancel(job)}>Cancel assembly</Button>}{job.result?.task_id && <><Link className="text-sm underline" href={`/tasks/${job.result.task_id}`}>Open assembled video</Link><p className="text-xs text-muted-foreground">Added to this project as a recording and generated clip. Save any pending edits, then reload the project to see the new source. Captions already in the inputs remain baked in.</p><label className="grid gap-2 text-sm">Chapter timestamps<textarea readOnly className="min-h-28 rounded-md border bg-background p-3" value={job.result.chapters.map(chapter => `${momentTimestamp(chapter.start)} ${chapter.title}`).join("\n")} /></label></>}</article>)}</section>
  </div>;
}

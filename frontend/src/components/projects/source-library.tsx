"use client";

import Link from "next/link";
import { useState } from "react";
import { useLocalWorkspace } from "@/components/local-workspace";
import { RecordingCapture } from "./recording-capture";
import { SourcePlayer } from "./source-player";
import { uploadVideoFile, readVideoDuration, maxVideoUploadBytes, formatUploadLimit } from "@/lib/video-upload";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type Project, type ProjectDocument, type ProjectGeneration } from "@/lib/creator-projects";

export function SourceLibrary({ projectId, document, change, generations, save, work, acceptSaved }: { projectId: string; document: ProjectDocument; change: (next: ProjectDocument) => void; generations: ProjectGeneration[]; save: (next?: ProjectDocument) => Promise<Project | null>; work: (operation: () => Promise<void>) => Promise<void>; acceptSaved: (project: Project) => void }) {
  const local = useLocalWorkspace();
  const [playing, setPlaying] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState("");
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [query, setQuery] = useState("");
  const [available, setAvailable] = useState<ProjectGeneration[] | null>(null);
  const [error, setError] = useState("");
  function addSource(sourceTitle: string, sourceUrl: string, taskId?: string) {
    const sources = document.sources.some(source => source.url === sourceUrl) ? document.sources : [...document.sources, { id: crypto.randomUUID(), title: sourceTitle, url: sourceUrl, duration: null, notes: "" }];
    change({ ...document, sources, task_ids: taskId && !document.task_ids.includes(taskId) ? [...document.task_ids, taskId] : document.task_ids });
    setTitle(""); setUrl("");
  }
  async function upload(file: File) {
    setError(""); setNotice(""); setUploading(true);
    try {
      await work(async () => {
        const duration = await readVideoDuration(file);
        const url = await uploadVideoFile(file);
        const next = { ...document, sources: document.sources.some(source => source.url === url) ? document.sources : [...document.sources, { id: crypto.randomUUID(), title: file.name.slice(0, 500), url, duration, notes: "" }] };
        change(next);
        if (await save(next)) setNotice("Recording saved. Preview it and bookmark a moment; processing starts only when you request it.");
      });
    } catch (error) { setError((error as Error).message); }
    finally { setUploading(false); }
  }
  function bookmark(sourceId: string, seconds: number) {
    const source = document.sources.find(item => item.id === sourceId)!;
    const start = Math.max(0, seconds - 10), end = Math.min(source.duration ?? seconds + 30, seconds + 30);
    if (end <= start) return;
    change({ ...document, moments: [...document.moments, { id: crypto.randomUUID(), source_id: sourceId, title: `Moment ${document.moments.length + 1}`, start, end, focus: Math.min(seconds, end - 0.01), intention: "", evidence: "", status: "unreviewed", detectors: "either" }] });
    setNotice("Bookmarked the playhead with context. Add your intention and review it in Moments.");
  }
  async function loadGenerations() {
    setError("");
    try {
      const response = await fetch("/api/tasks");
      if (!response.ok) throw new Error("Could not load existing generations.");
      const result = await response.json(); setAvailable(result.tasks ?? []);
    } catch (error) { setError((error as Error).message); }
  }
  return <div className="space-y-6">
    <div><h2 className="text-xl font-semibold">Recording library</h2><p className="mt-1 text-sm text-muted-foreground">Save a source once and reuse it for every moment. Adding a URL does not start processing.</p></div>
    <form className="grid gap-3 rounded-xl border bg-card p-5 md:grid-cols-[1fr_2fr_auto]" onSubmit={event => { event.preventDefault(); if (title.trim() && url.trim()) addSource(title.trim(), url.trim()); }}>
      <label className="text-sm">Recording name<Input className="mt-2" value={title} maxLength={500} onChange={event => setTitle(event.target.value)} placeholder="Friday gameplay" required /></label>
      <label className="text-sm">Video URL<Input className="mt-2" value={url} onChange={event => setUrl(event.target.value)} placeholder="https://www.youtube.com/watch?v=…" required type="url" /></label>
      <Button className="self-end" disabled={!title.trim() || !url.trim()}>Add recording</Button>
    </form>
    <div className="flex flex-wrap gap-3"><Button variant="outline" onClick={() => void loadGenerations()}>Reuse an existing generation</Button><label className="grid gap-2 text-sm">Upload a recording<Input type="file" accept="video/*,.mkv,.webm,.mov,.mp4" disabled={uploading} onChange={event => { const file = event.target.files?.[0]; event.target.value = ""; if (file) void upload(file); }} /><span className="text-xs text-muted-foreground">Up to {formatUploadLimit(maxVideoUploadBytes())}. Stored in this workspace.</span></label></div>
    {uploading && <p role="status">Uploading recording… Keep this page open.</p>}
    {notice && <p role="status" className="text-sm">{notice}</p>}
    {error && <p role="alert" className="text-destructive">{error}</p>}
    {available && <div className="max-h-64 space-y-2 overflow-auto rounded-xl border p-3"><p className="mb-3 text-sm text-muted-foreground">Select a generation to reuse its source and link its clips. Save the project to confirm.</p>{available.length === 0 && <p>No generations yet.</p>}{available.map(task => <div key={task.id} className="flex items-center justify-between gap-3 rounded-lg bg-muted/40 p-3"><span className="min-w-0 break-words text-sm">{task.source_title}</span><Button size="sm" variant="outline" disabled={!task.source_url || document.task_ids.includes(task.id)} onClick={() => task.source_url && addSource(task.source_title, task.source_url, task.id)}>{document.task_ids.includes(task.id) ? "Linked" : "Use recording"}</Button></div>)}</div>}
    {local && <RecordingCapture projectId={projectId} save={save} work={work} acceptSaved={acceptSaved} />}
    <Input aria-label="Search recordings" placeholder="Search recordings and notes" value={query} onChange={event => setQuery(event.target.value)} />
    {document.sources.length === 0 && <p className="rounded-xl border border-dashed p-8 text-center text-muted-foreground">Add a recording to start collecting moments.</p>}
    <div className="grid gap-4 md:grid-cols-2">{document.sources.filter(source => `${source.title} ${source.notes}`.toLowerCase().includes(query.toLowerCase())).map(source => <article key={source.id} className="space-y-3 rounded-xl border bg-card p-5"><h3 className="font-semibold">{source.title}</h3><p className="truncate text-xs text-muted-foreground">{source.url}</p><Button variant="outline" size="sm" onClick={async () => { if (playing === source.id) { setPlaying(null); return; } if (await save()) setPlaying(source.id); }}> {playing === source.id ? "Close preview" : "Preview recording"}</Button>{playing === source.id && <SourcePlayer projectId={projectId} source={source} onBookmark={seconds => bookmark(source.id, seconds)} />}<p className="text-sm">{document.moments.filter(moment => moment.source_id === source.id).length} bookmarked moments</p><label className="block text-sm">Recording notes<textarea className="mt-2 min-h-20 w-full rounded-md border bg-background p-2" value={source.notes} onChange={event => change({ ...document, sources: document.sources.map(item => item.id === source.id ? { ...item, notes: event.target.value } : item) })} /></label></article>)}</div>
    <div className="space-y-3"><h3 className="font-semibold">Linked generations</h3>{generations.length === 0 && <p className="text-sm text-muted-foreground">Reels generated from accepted moments appear here.</p>}{generations.map(task => <Link key={task.id} href={`/tasks/${task.id}`} className="flex items-center justify-between gap-3 rounded-xl border p-4"><span>{task.source_title}</span><span className="text-sm text-muted-foreground">{task.status} →</span></Link>)}</div>
  </div>;
}

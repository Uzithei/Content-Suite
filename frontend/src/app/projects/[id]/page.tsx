"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, Download, Save } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AssemblyDesk } from "@/components/projects/assembly-desk";
import { CandidateReviews } from "@/components/projects/candidate-reviews";
import { SourceLibrary } from "@/components/projects/source-library";
import { MomentReview } from "@/components/projects/moment-review";
import { PlanningBoard } from "@/components/projects/planning-board";
import { PublishingDesk } from "@/components/projects/publishing-desk";
import { PerformanceBoard } from "@/components/projects/performance-board";
import { ChannelSettings } from "@/components/projects/channel-settings";
import { downloadJson, momentGeneration, projectRequest, type Moment, type Project, type ProjectDocument, type ProjectGeneration } from "@/lib/creator-projects";

export default function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [project, setProject] = useState<Project | null>(null);
  const [draft, setDraft] = useState<ProjectDocument | null>(null);
  const [generations, setGenerations] = useState<ProjectGeneration[]>([]);
  const [tab, setTab] = useState("overview");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const busyDepth = useRef(0);
  function beginWork() { busyDepth.current += 1; setBusy(true); }
  function endWork() { busyDepth.current = Math.max(0, busyDepth.current - 1); setBusy(busyDepth.current > 0); }
  const sections = ["overview", "sources", "moments", "assembly", "planning", "channel", "publishing", "results"];
  const dirty = Boolean(draft && project && JSON.stringify(draft) !== JSON.stringify(project.document));
  const refreshGenerations = useCallback(async () => {
    const result = await projectRequest<{ tasks: ProjectGeneration[] }>(`/${id}/generations`); setGenerations(result.tasks);
  }, [id]);
  useEffect(() => {
    let active = true;
    projectRequest<Project>(`/${id}`).then(result => { if (active) { setProject(result); setDraft(result.document); } }).catch(error => { if (active) setError(error.message); });
    refreshGenerations().catch(error => { if (active) setError(error.message); });
    return () => { active = false; };
  }, [id, refreshGenerations]);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => { if (dirty) { event.preventDefault(); event.returnValue = ""; } };
    window.addEventListener("beforeunload", warn); return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  async function save(nextDocument = draft): Promise<Project | null> {
    if (!nextDocument || !project || saving.current) return null;
    saving.current = true; beginWork(); setError(""); setMessage("");
    try {
      const saved = await projectRequest<Project>(`/${id}`, "PUT", { revision: project.revision, document: nextDocument });
      setProject(saved); setDraft(saved.document); setMessage("Project saved"); await refreshGenerations(); return saved;
    } catch (error) { setError((error as Error).message); return null; }
    finally { saving.current = false; endWork(); }
  }
  async function reloadSaved() {
    if (dirty) return;
    await work(async () => {
      try { const saved = await projectRequest<Project>(`/${id}`); setProject(saved); setDraft(saved.document); await refreshGenerations(); setMessage("Project refreshed"); setError(""); }
      catch (error) { setError((error as Error).message); }
    });
  }
  async function generate(moment: Moment, reviewOnly = false) {
    const saved = dirty ? await save() : project;
    if (!saved) return;
    const source = saved.document.sources.find(source => source.id === moment.source_id);
    if (!source) return;
    beginWork(); setError(""); setMessage("");
    try {
      const request = momentGeneration(source, reviewOnly ? { ...moment, status: "accepted" } : moment, saved);
      const payload = reviewOnly ? { ...request, workflow_options: { advanced: { ...request.workflow_options.advanced, review_candidates: true } } } : request;
      const response = await fetch("/api/tasks/create", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : result.detail?.message ?? result.error ?? "Unable to create this reel");
      const updated = await projectRequest<Project>(`/${id}`); setProject(updated); setDraft(updated.document);
      await refreshGenerations(); setMessage(reviewOnly ? "Analysis queued. Watch its progress below; nothing renders until you approve a cut." : "Reel queued. Open it in Sources → Linked generations to watch progress.");
    } catch (error) { setError((error as Error).message); }
    finally { endWork(); }
  }
  async function backupMedia() {
    const saved = await save();
    if (!saved) return;
    beginWork(); setError(""); setMessage("Preparing a backup of your saved project and media…");
    try {
      const result = await projectRequest<{ token: string; bytes: number; files: number }>(`/${id}/backups`, "POST");
      const link = window.document.createElement("a");
      link.href = `/api/projects/${id}/backups/${result.token}`;
      link.download = "contentsuite-backup.zip"; link.click();
      setMessage(`Backup ready: ${result.files} media files. The download is starting; keep the ZIP to restore on another local workspace.`);
    } catch (error) { setError(error instanceof Error ? error.message : "Unable to back up this project"); }
    finally { endWork(); }
  }
  async function work(operation: () => Promise<void>) {
    beginWork();
    try { await operation(); }
    finally { endWork(); }
  }
  if (!draft || !project) return <main className="p-8">{error ? <p role="alert">{error}</p> : <p role="status">Loading project…</p>}<Link href="/projects" className="mt-4 block underline">Back to projects</Link></main>;
  return <main className="mx-auto w-full max-w-6xl space-y-6 p-5 md:p-10">
    <Link href="/projects" className="inline-flex items-center gap-2 text-sm text-muted-foreground"><ArrowLeft className="size-4" />All projects</Link>
    <header className="flex flex-wrap items-start justify-between gap-4"><div className="min-w-0"><h1 className="break-words font-display text-3xl font-semibold">{draft.title}</h1><p className="mt-2 text-sm text-muted-foreground">{draft.sources.length} {draft.sources.length === 1 ? "recording" : "recordings"} · {draft.moments.filter(moment => moment.status === "accepted").length} accepted · {draft.task_ids.length} {draft.task_ids.length === 1 ? "generation" : "generations"}</p></div><div className="flex flex-wrap gap-2"><Button variant="outline" disabled={dirty || busy} onClick={() => void reloadSaved()}>Refresh project</Button><Button variant="outline" onClick={() => downloadJson({ format: "contentsuite-project", version: 1, document: draft }, "contentsuite-project.json")}><Download className="size-4" />Export metadata</Button><Button variant="outline" disabled={busy} onClick={() => void backupMedia()}><Download className="size-4" />Back up media</Button><Button onClick={() => void save()} disabled={busy || !dirty}><Save className="size-4" />{busy ? "Working…" : "Save changes"}</Button></div></header>
    <p role="status" aria-live="polite" className="text-sm text-muted-foreground">{dirty ? "Unsaved changes" : message || "All changes saved"}</p>
    {project.warnings?.map(warning => <p key={warning} className="rounded-xl border border-amber-500/40 bg-amber-500/5 p-4 text-sm">{warning}</p>)}
    {error && <div role="alert" className="rounded-xl border border-destructive/40 bg-destructive/5 p-4 text-sm text-destructive">{error}<p className="mt-2">Your edits are still here. Export metadata to keep a copy before reloading.</p></div>}
    <label className="grid gap-2 text-sm sm:hidden">Project section<select className="h-11 rounded-lg border bg-card px-3" value={tab} disabled={busy} onChange={event => setTab(event.target.value)}>{sections.map(section => <option key={section} value={section}>{section[0].toUpperCase() + section.slice(1)}</option>)}</select></label>
    <nav aria-label="Project sections" className="hidden gap-1 overflow-x-auto border-b sm:flex">{sections.map(item => <button key={item} disabled={busy} aria-current={tab === item ? "page" : undefined} onClick={() => setTab(item)} className={`shrink-0 border-b-2 px-4 py-3 text-sm font-medium capitalize ${tab === item ? "border-brand text-brand" : "border-transparent text-muted-foreground hover:text-foreground"}`}>{item[0].toUpperCase() + item.slice(1)}</button>)}</nav>
    <fieldset disabled={busy} className="min-w-0 border-0 p-0">
      {tab === "overview" && <div className="space-y-6"><div className="grid gap-4 md:grid-cols-3">{[{ title: "1. Bring your recordings", text: "Save sources and reuse existing generations.", target: "sources" }, { title: "2. Review the moments", text: "Bookmark the setup and payoff, then choose what to make.", target: "moments" }, { title: "3. Plan the next upload", text: "Keep your idea, outline, and shot list in one place.", target: "planning" }].map(step => <button key={step.target} onClick={() => setTab(step.target)} className="space-y-3 rounded-xl border bg-card p-5 text-left hover:border-brand"><h2 className="font-semibold">{step.title}</h2><p className="text-sm text-muted-foreground">{step.text}</p></button>)}</div><label className="grid gap-2 text-sm">Project name<Input value={draft.title} maxLength={200} onChange={event => setDraft({ ...draft, title: event.target.value })} /></label><label className="grid gap-2 text-sm">Project brief<textarea value={draft.notes} maxLength={20000} onChange={event => setDraft({ ...draft, notes: event.target.value })} className="min-h-48 rounded-xl border bg-card p-4" placeholder="Audience, tone, recurring jokes, what to keep, what to leave out…" /></label><p className="text-xs text-muted-foreground">Export metadata for a small planning-only copy. Back up media to include imported recordings, captured source sections, clips, editor drafts, music, and saved exports in one ZIP (up to 8 GB). Online videos remain URL references with their locally available sections; backups do not download whole streams. Restore creates a separate project.</p></div>}
      {tab === "sources" && <SourceLibrary projectId={id} document={draft} change={setDraft} generations={generations} save={save} work={work} acceptSaved={saved => { setProject(saved); setDraft(saved.document); }} />}
      {tab === "moments" && <div className="space-y-8"><MomentReview projectId={id} document={draft} change={setDraft} generate={generate} busy={busy} /><CandidateReviews projectId={id} work={work} /></div>}
      {tab === "assembly" && <AssemblyDesk project={project} document={draft} change={setDraft} save={save} work={work} />}
      {tab === "planning" && <PlanningBoard document={draft} change={setDraft} />}
      {tab === "channel" && <ChannelSettings project={project} document={draft} change={setDraft} save={save} work={work} />}
      {tab === "publishing" && <PublishingDesk project={project} document={draft} change={setDraft} save={save} work={work} />}
      {tab === "results" && <PerformanceBoard project={project} document={draft} change={setDraft} save={save} work={work} acceptSaved={saved => { setProject(saved); setDraft(saved.document); }} />}
    </fieldset>
  </main>;
}

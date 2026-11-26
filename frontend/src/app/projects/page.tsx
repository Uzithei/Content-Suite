"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, FolderOpen, Plus, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { projectRequest, type Project, type ProjectSummary } from "@/lib/creator-projects";

export default function ProjectsPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [title, setTitle] = useState("");
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const upload = useRef<HTMLInputElement>(null);
  const archive = useRef<HTMLInputElement>(null);
  const [restoring, setRestoring] = useState(false);
  useEffect(() => {
    let active = true;
    projectRequest<{ projects: ProjectSummary[] }>().then(result => { if (active) setProjects(result.projects); })
      .catch(error => { if (active) setError(error.message); }).finally(() => { if (active) setLoaded(true); });
    return () => { active = false; };
  }, []);
  async function create(document: unknown) {
    setBusy(true); setError("");
    try { const project = await projectRequest<Project>("", "POST", document); router.push(`/projects/${project.id}`); }
    catch (error) { setError(error instanceof Error ? error.message : "Unable to create project"); }
    finally { setBusy(false); }
  }
  return <main className="mx-auto w-full max-w-6xl space-y-8 p-5 md:p-10">
    <header className="suite-page-heading flex flex-wrap items-start gap-3"><div className="w-full"><p className="suite-kicker text-muted-foreground">CREATOR WORKSPACE</p><h1 className="mt-2 font-display text-4xl font-semibold">Your projects</h1><p className="mt-2 max-w-xl text-muted-foreground">Keep recordings, moments, edits, and publishing plans together. Pick up where you left off.</p></div>
      <Button variant="outline" disabled={busy || !loaded} onClick={() => archive.current?.click()}><Upload className="size-4" />Restore backup</Button>
      <input type="file" accept="application/zip,.zip" ref={archive} className="hidden" aria-label="Restore project backup" onChange={async event => {
        const file = event.target.files?.[0]; event.target.value = ""; if (!file) return;
        setBusy(true); setRestoring(true); setError("");
        try {
          if (file.size > 8 * 1024 ** 3 + 16 * 1024 ** 2 + 10000 * 512) throw new Error("Choose a ContentSuite backup ZIP up to 8 GB.");
          const response = await fetch("/api/projects/restore", { method: "POST", headers: { "Content-Type": "application/zip" }, body: file });
          const result = await response.json();
          if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : result.error ?? "Unable to restore this backup");
          router.push(`/projects/${result.id}`);
        } catch (error) { setError(error instanceof Error ? error.message : "Invalid backup"); }
        finally { setBusy(false); setRestoring(false); }
      }} />
      <Button variant="outline" disabled={busy} onClick={() => upload.current?.click()}><Upload className="size-4" />Import project</Button>
      <input type="file" accept="application/json,.json" ref={upload} className="hidden" aria-label="Import project metadata" onChange={async event => {
        const file = event.target.files?.[0]; event.target.value = ""; if (!file) return;
        try {
          if (file.size > 2_000_000) throw new Error("Project metadata must be smaller than 2 MB.");
          const backup = JSON.parse(await file.text());
          if (backup.format !== "contentsuite-project" || backup.version !== 1) throw new Error("This is not a supported ContentSuite project.");
          await create(backup.document);
        } catch (error) { setError(error instanceof Error ? error.message : "Invalid project file"); }
      }} />
    </header>
    {restoring && <p role="status" aria-live="polite">Receiving and restoring your backup… This creates a separate project and can take a few minutes for large recordings. Keep this page open.</p>}
    {error && <p role="alert" className="rounded-xl border border-destructive/40 bg-destructive/5 p-4 text-destructive">{error}</p>}
    <form onSubmit={event => { event.preventDefault(); if (title.trim()) void create({ title: title.trim() }); }} className="flex flex-wrap gap-3 rounded-2xl border border-foreground/15 bg-card p-6 shadow-sm">
      <label className="min-w-48 flex-1"><span className="mb-2 block text-sm font-medium">Start a project</span><Input value={title} maxLength={200} onChange={event => setTitle(event.target.value)} placeholder="Friday stream highlights" /></label>
      <Button disabled={busy || !title.trim()} className="self-end"><Plus className="size-4" />Create project</Button>
    </form>
    <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-semibold">Continue creating</h2><Input className="max-w-xs" aria-label="Search projects" placeholder="Search projects" value={search} onChange={event => setSearch(event.target.value)} /></div>
    {!loaded ? <p role="status">Loading projects…</p> : projects.length === 0 ? <div className="rounded-2xl border border-dashed p-12 text-center"><FolderOpen className="mx-auto mb-3 size-10 text-muted-foreground" /><p>Your first project starts above.</p><p className="mt-2 text-sm text-muted-foreground">Existing reels are still in <Link className="underline" href="/list">Generations</Link>.</p></div> : <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {projects.filter(project => project.title.toLowerCase().includes(search.toLowerCase())).map(project => <Link key={project.id} href={`/projects/${project.id}`} className="group rounded-2xl border bg-card p-6 transition hover:border-brand focus-visible:outline-2 focus-visible:outline-brand"><FolderOpen className="mb-6 size-6 text-brand" /><h3 className="break-words text-xl font-semibold">{project.title}</h3><p className="mt-2 text-sm text-muted-foreground">{project.source_count} recordings · {project.moment_count} moments</p><div className="mt-6 flex items-center justify-between text-sm text-muted-foreground"><span>{new Date(project.updated_at).toLocaleDateString()}</span><ArrowRight className="size-4 group-hover:text-brand" /></div></Link>)}
    </div>}
  </main>;
}

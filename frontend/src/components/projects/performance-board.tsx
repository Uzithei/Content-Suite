"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { projectRequest, type Project, type ProjectDocument, type Publication } from "@/lib/creator-projects";

const fields = ["views", "likes", "comments", "average_watch_seconds"] as const;
const labels = { views: "Views", likes: "Likes", comments: "Comments", average_watch_seconds: "Average watch (seconds)" };

export function PerformanceBoard({ project, document, change, save, acceptSaved, work }: { project: Project; document: ProjectDocument; change: (next: ProjectDocument) => void; save: () => Promise<Project | null>; acceptSaved: (project: Project) => void; work: (operation: () => Promise<void>) => Promise<void> }) {
  const upload = useRef<HTMLInputElement>(null);
  const [error, setError] = useState("");
  const [importing, setImporting] = useState(false);
  const [message, setMessage] = useState("");
  function update(post: Publication, patch: Partial<Publication>) { change({ ...document, publications: document.publications.map(item => item.id === post.id ? { ...post, ...patch } : item) }); }
  function exportTemplate() {
    const cell = (value: unknown) => { let text = String(value ?? ""); if (/^[=+@-]/.test(text)) text = `'${text}`; return `"${text.replaceAll('"', '""')}"`; };
    const rows = [["publication_id", "title", "platform", ...fields], ...document.publications.map(post => [post.id, post.title, post.platform, ...fields.map(field => post[field])])];
    const url = URL.createObjectURL(new Blob([rows.map(row => row.map(cell).join(",")).join("\r\n")], { type: "text/csv;charset=utf-8" }));
    const link = window.document.createElement("a"); link.href = url; link.download = "publication-results.csv"; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <div className="space-y-6"><div><h2 className="text-xl font-semibold">Learn from what you publish</h2><p className="mt-1 text-sm text-muted-foreground">Enter numbers from your platform analytics or import a CSV. Compare posts over the same time window; these results describe performance, not what caused it.</p></div>
    <div className="flex flex-wrap gap-3"><Button variant="outline" disabled={!document.publications.length} onClick={exportTemplate}>Export results / CSV template</Button><Button variant="outline" disabled={importing || !document.publications.length} onClick={() => upload.current?.click()}>{importing ? "Importing…" : "Import results CSV"}</Button></div>
    <input type="file" accept=".csv,text/csv" className="hidden" ref={upload} aria-label="Results CSV" onChange={async event => {
      const file = event.target.files?.[0]; event.target.value = ""; if (!file) return;
      setError(""); setMessage(""); setImporting(true);
      try {
        if (file.size > 500000) throw new Error("Import a CSV smaller than 500 KB.");
        const csv_text = await file.text(); const saved = await save(); if (!saved) return;
        await work(async () => {
          const result = await projectRequest<Project>(`/${project.id}/metrics-import`, "POST", { revision: saved.revision, csv_text }); acceptSaved(result); setMessage("Results imported and saved");
        });
      } catch (error) { setError((error as Error).message); }
      finally { setImporting(false); }
    }} />
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}{message && <p role="status" className="text-sm">{message}</p>}
    {document.publications.length === 0 ? <p className="rounded-xl border border-dashed p-8 text-center text-muted-foreground">Create an upload in Publishing to track its results.</p> : <>
      <div className="overflow-x-auto rounded-xl border"><table className="w-full min-w-[640px] text-left text-sm"><thead className="bg-muted/40"><tr>{["Upload", "Opening / version", "Views", "Likes + comments / views", "Avg. watch"].map(label => <th key={label} className="p-4 font-medium">{label}</th>)}</tr></thead><tbody>{[...document.publications].sort((a, b) => (b.views ?? -1) - (a.views ?? -1)).map(post => <tr key={post.id} className="border-t"><td className="p-4"><p className="font-medium">{post.title}</p><p className="mt-1 text-xs text-muted-foreground">{post.platform}</p></td><td className="max-w-60 p-4">{post.opening || "—"}<p className="mt-1 text-xs text-muted-foreground">{post.variant}</p></td><td className="p-4">{post.views?.toLocaleString() ?? "—"}</td><td className="p-4">{post.views && post.likes !== null && post.comments !== null ? `${((post.likes + post.comments) / post.views * 100).toFixed(1)}%` : "—"}</td><td className="p-4">{post.average_watch_seconds === null ? "—" : `${post.average_watch_seconds}s`}</td></tr>)}</tbody></table></div>
      {document.publications.map(post => <details key={post.id} className="rounded-xl border bg-card p-5"><summary className="cursor-pointer font-medium">Record results: {post.title}</summary><div className="mt-4 space-y-4"><div className="grid gap-3 sm:grid-cols-2"><label className="grid gap-2 text-sm">Opening hook<Input value={post.opening} maxLength={500} onChange={event => update(post, { opening: event.target.value })} /></label><label className="grid gap-2 text-sm">Version / experiment label<Input value={post.variant} maxLength={120} onChange={event => update(post, { variant: event.target.value })} placeholder="Short setup, no title overlay" /></label></div><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{fields.map(field => <label key={field} className="grid gap-2 text-sm">{labels[field]}<Input type="number" min={0} step={field === "average_watch_seconds" ? 0.1 : 1} value={post[field] ?? ""} onChange={event => update(post, { [field]: event.target.value === "" ? null : Number(event.target.value) })} /></label>)}</div></div></details>)}
    </>}
  </div>;
}

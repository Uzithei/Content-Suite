"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { projectRequest } from "@/lib/creator-projects";

type Health = { checks: { ffmpeg: boolean; captions: boolean; whisper_cached: boolean; whisper_model: string; speech_language: string; inference_busy: boolean }; models: { purpose: string; model: string; ready: boolean; message: string }[]; worker_ready: boolean; tasks: Record<string, number>; storage: { free_bytes: number; total_bytes: number; categories: { label: string; bytes: number; files: number }[]; reclaimable_bytes: number; reclaimable_files: number } };
const bytes = (size: number) => size >= 1024 ** 3 ? `${(size / 1024 ** 3).toFixed(1)} GB` : `${(size / 1024 ** 2).toFixed(1)} MB`;

export function WorkspaceHealth() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function refresh() { setBusy(true); setError(""); try { setHealth(await projectRequest<Health>("/workspace/status")); } catch (error) { setError((error as Error).message); } finally { setBusy(false); } }
  useEffect(() => { void refresh(); }, []);
  async function clean() {
    setBusy(true); setError("");
    try { const result = await projectRequest<{ freed_bytes: number; removed_files: number }>("/workspace/cleanup-packages", "POST"); setMessage(`Removed ${result.removed_files} temporary files (${bytes(result.freed_bytes)}).`); await refresh(); }
    catch (error) { setError((error as Error).message); }
    finally { setBusy(false); }
  }
  return <section className="space-y-4 rounded-xl border bg-card p-5"><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-semibold">Local workspace health</h2><Button variant="outline" size="sm" disabled={busy} onClick={() => void refresh()}>{busy ? "Checking…" : "Check readiness"}</Button></div><p className="text-sm text-muted-foreground">Checks your installed tools and local worker without loading model weights. Processing stays on this computer.</p>
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}{message && <p role="status" className="text-sm">{message}</p>}
    {health && <><ul className="space-y-2 text-sm">{[["Video worker", health.worker_ready], ["Video tools", health.checks.ffmpeg], ["Caption renderer", health.checks.captions], [`Whisper ${health.checks.whisper_model} weights`, health.checks.whisper_cached]].map(([name, ready]) => <li className="flex justify-between gap-3" key={String(name)}><span>{name}</span><span className={ready ? "text-emerald-600 dark:text-emerald-400" : "text-amber-600 dark:text-amber-400"}>{ready ? "Ready" : "Needs attention"}</span></li>)}</ul>
      <div className="space-y-3 rounded-lg border p-3">{health.models.map(model => <div key={model.purpose}><p className="text-sm font-medium">{model.purpose} · {model.ready ? "Ready" : "Needs attention"}</p><p className="break-all text-xs text-muted-foreground">{model.model}</p><p className="text-xs text-muted-foreground">{model.message}</p></div>)}</div>
      <p className="text-sm">Speech language: {health.checks.speech_language} · Local inference: {health.checks.inference_busy ? "busy" : "available"}</p><p className="text-sm">{health.tasks.queued ?? 0} queued · {health.tasks.processing ?? 0} processing · {health.tasks.error ?? 0} failed generations</p>
      {(!health.worker_ready || !health.checks.captions || !health.checks.whisper_cached) && <p className="text-xs text-muted-foreground">Start the local worker if it is unavailable. Captions need an FFmpeg build with libass. Whisper downloads missing weights on its first transcription.</p>}
      <div className="space-y-2 border-t pt-4"><h3 className="font-medium">Storage</h3><p className="text-sm">{bytes(health.storage.free_bytes)} free of {bytes(health.storage.total_bytes)}</p><ul className="space-y-1 text-sm text-muted-foreground">{health.storage.categories.map(category => <li key={category.label} className="flex justify-between gap-3"><span>{category.label}</span><span>{bytes(category.bytes)}</span></li>)}</ul><p className="pt-2 text-xs text-muted-foreground">Temporary publishing files and backup ZIPs older than seven days: {health.storage.reclaimable_files} ({bytes(health.storage.reclaimable_bytes)}). Original recordings, clips, and editor sessions are kept.</p><Button variant="outline" size="sm" disabled={busy || health.storage.reclaimable_files === 0} onClick={() => void clean()}>Remove expired packages and backups</Button></div>
    </>}
  </section>;
}

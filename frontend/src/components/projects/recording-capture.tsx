"use client";

import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { projectRequest, type Project } from "@/lib/creator-projects";

type Folder = { id: string; label: string };
type RecordingFile = { name: string; bytes: number; ready: boolean; imported: boolean };

export function RecordingCapture({ projectId, save, work, acceptSaved }: { projectId: string; save: () => Promise<Project | null>; work: (action: () => Promise<void>) => Promise<void>; acceptSaved: (project: Project) => void }) {
  const [folders, setFolders] = useState<Folder[]>([]);
  const [selected, setSelected] = useState("");
  const [files, setFiles] = useState<RecordingFile[]>([]);
  const [path, setPath] = useState("");
  const [label, setLabel] = useState("OBS recordings");
  const [watch, setWatch] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [scanning, setScanning] = useState(false);
  const refreshFolders = useCallback(async () => { const result = await projectRequest<{ folders: Folder[] }>(`/${projectId}/folders`); setFolders(result.folders); }, [projectId]);
  const scan = useCallback(async (folderId: string) => {
    if (!folderId) return; setScanning(true);
    try { const result = await projectRequest<{ files: RecordingFile[] }>(`/${projectId}/folders/${folderId}/scan`); setFiles(result.files); setError(""); }
    catch (error) { setError((error as Error).message); }
    finally { setScanning(false); }
  }, [projectId]);
  useEffect(() => { void refreshFolders().catch(error => setError(error.message)); }, [refreshFolders]);
  useEffect(() => { setFiles([]); if (selected) void scan(selected); }, [selected, scan]);
  useEffect(() => { if (!watch || !selected) return; const timer = setInterval(() => void scan(selected), 15000); return () => clearInterval(timer); }, [watch, selected, scan]);
  async function connect() {
    setError("");
    try { const folder = await projectRequest<Folder>(`/${projectId}/folders`, "POST", { path, label }); await refreshFolders(); setSelected(folder.id); setPath(""); }
    catch (error) { setError((error as Error).message); }
  }
  async function importFiles(names: string[]) {
    setError(""); setMessage("");
    try { await work(async () => {
      if (!await save()) return;
      let completed = 0;
      for (const name of names) {
        setMessage(`Importing ${completed + 1} of ${names.length}…`);
        const project = await projectRequest<Project>(`/${projectId}/folders/${selected}/import`, "POST", { name });
        acceptSaved(project); completed += 1;
      }
      setMessage(`Imported ${completed} ${completed === 1 ? "recording" : "recordings"}. Originals remain in their folder.`); await scan(selected);
    }); } catch (error) { setError((error as Error).message); setMessage("Completed imports are saved. Scan again to retry the remaining recordings."); }
  }
  async function disconnect() {
    try { await projectRequest(`/${projectId}/folders/${selected}/disconnect`, "POST"); setSelected(""); setWatch(false); await refreshFolders(); }
    catch (error) { setError((error as Error).message); }
  }
  const ready = files.filter(file => file.ready && !file.imported);
  return <details className="space-y-4 rounded-xl border bg-card p-5"><summary className="cursor-pointer font-semibold">Import from a recording folder</summary><p className="text-sm text-muted-foreground">Connect a local OBS or recording folder. Finished files are copied into this workspace; originals stay untouched. Only the chosen folder is scanned.</p>
    <form className="grid gap-3 sm:grid-cols-2" onSubmit={event => { event.preventDefault(); void connect(); }}><label className="grid gap-2 text-sm">Folder label<Input required maxLength={120} value={label} onChange={event => setLabel(event.target.value)} /></label><label className="grid gap-2 text-sm">Local recording folder<Input required value={path} maxLength={2000} placeholder="/path/to/recordings" onChange={event => setPath(event.target.value)} autoComplete="off" /></label><Button className="justify-self-start" variant="outline" disabled={!label.trim() || !path.trim()}>Connect folder</Button></form>
    {folders.length > 0 && <div className="space-y-3"><label className="grid gap-2 text-sm">Connected recording folder<select className="h-10 rounded-md border bg-background px-3" value={selected} onChange={event => setSelected(event.target.value)}><option value="">Choose a folder</option>{folders.map(folder => <option key={folder.id} value={folder.id}>{folder.label}</option>)}</select></label>{selected && <><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" disabled={scanning} onClick={() => void scan(selected)}>{scanning ? "Scanning…" : "Scan recordings"}</Button><Button size="sm" variant="outline" onClick={() => void disconnect()}>Disconnect folder</Button></div><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={watch} onChange={event => setWatch(event.target.checked)} />Refresh the list every 15 seconds while this page is open</label><p className="text-xs text-muted-foreground">A file must be unchanged for one minute before import. Up to 500 recent recordings are shown.</p><div className="max-h-80 space-y-2 overflow-auto">{files.map(file => <div key={file.name} className="flex items-center justify-between gap-3 rounded-lg border p-3"><div className="min-w-0"><p className="break-words text-sm">{file.name}</p><p className="text-xs text-muted-foreground">{(file.bytes / 1024 ** 2).toFixed(1)} MB · {file.imported ? "Imported" : file.ready ? "Ready" : "Waiting for recording to finish"}</p></div><Button size="sm" variant="outline" disabled={!file.ready || file.imported} onClick={() => void importFiles([file.name])}>Import</Button></div>)}</div><Button disabled={ready.length === 0} onClick={() => void importFiles(ready.slice(0, 10).map(file => file.name))}>Import ready recordings{ready.length > 10 ? " (next 10)" : ""}</Button></>}</div>}
    {message && <p role="status" className="text-sm">{message}</p>}{error && <p role="alert" className="text-sm text-destructive">{error}</p>}
  </details>;
}

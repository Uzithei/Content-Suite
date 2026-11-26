"use client";

import { useState } from "react";
import { Check, Film, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { momentTimestamp as formatMomentTimestamp, parseMomentTimestamp } from "@/lib/moment-input";
import { type Moment, type ProjectDocument } from "@/lib/creator-projects";

import { SourcePlayer } from "./source-player";

const selectClass = "h-10 rounded-md border bg-background px-3 text-sm";

export function MomentReview({ projectId, document, change, generate, busy }: { projectId: string; document: ProjectDocument; change: (next: ProjectDocument) => void; generate: (moment: Moment, reviewOnly?: boolean) => Promise<void>; busy: boolean }) {
  const [preview, setPreview] = useState<string | null>(null);
  const [sourceId, setSourceId] = useState("");
  const [title, setTitle] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [intent, setIntent] = useState("");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(document.moments.length === 0);
  function update(moment: Moment, patch: Partial<Moment>) { change({ ...document, moments: document.moments.map(item => item.id === moment.id ? { ...moment, ...patch } : item) }); }
  function add() {
    const from = parseMomentTimestamp(start), to = parseMomentTimestamp(end);
    const source = document.sources.find(item => item.id === (sourceId || document.sources[0]?.id));
    if (!source || from === null || to === null || to <= from || (source.duration !== null && to > source.duration)) { setError("Choose a recording and enter a valid start and end, such as 6:25 and 6:55."); return; }
    change({ ...document, moments: [...document.moments, { id: crypto.randomUUID(), source_id: source.id, title: title.trim(), start: from, end: to, focus: from, intention: intent, evidence: "", status: "unreviewed", detectors: "either" }] });
    setTitle(""); setStart(""); setEnd(""); setIntent(""); setError(""); setAdding(false);
  }
  return <div className="space-y-6">
    <div><h2 className="text-xl font-semibold">Find the story in your stream</h2><p className="mt-1 text-sm text-muted-foreground">Bookmark the setup and payoff. Review the source, describe your intention, then accept a moment to make a reel.</p></div>
    {document.sources.length > 0 && <Button variant="outline" aria-expanded={adding} onClick={() => setAdding(!adding)}>{adding ? "Close bookmark form" : "Add a moment"}</Button>}
    {document.sources.length === 0 ? <p className="rounded-xl border border-dashed p-8">Add a recording in Sources first.</p> : adding && <form className="space-y-4 rounded-xl border bg-card p-5" onSubmit={event => { event.preventDefault(); add(); }}>
      <div className="grid gap-3 sm:grid-cols-2"><label className="grid gap-2 text-sm">Recording<select className={selectClass} value={sourceId || document.sources[0]?.id} onChange={event => setSourceId(event.target.value)}>{document.sources.map(source => <option key={source.id} value={source.id}>{source.title}</option>)}</select></label><label className="grid gap-2 text-sm">Moment name<Input required maxLength={255} value={title} onChange={event => setTitle(event.target.value)} placeholder="The unexpected crash" /></label></div>
      <div className="grid grid-cols-2 gap-3"><label className="grid gap-2 text-sm">Moment start<Input required value={start} onChange={event => setStart(event.target.value)} placeholder="6:25" /></label><label className="grid gap-2 text-sm">Moment end<Input required value={end} onChange={event => setEnd(event.target.value)} placeholder="6:55" /></label></div>
      <label className="grid gap-2 text-sm">Reel intention<textarea value={intent} maxLength={500} onChange={event => setIntent(event.target.value)} className="min-h-20 rounded-md border bg-background p-3" placeholder="Keep the crash, the joke, and the laughter afterward." /></label>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}<Button disabled={!title.trim()}>Bookmark moment</Button>
    </form>}
    <div className="flex flex-wrap gap-3"><Input className="min-w-40 flex-1" aria-label="Search moments" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search moments, intentions, and evidence" /><select className={selectClass} aria-label="Review status" value={filter} onChange={event => setFilter(event.target.value)}>{["all", "unreviewed", "accepted", "rejected"].map(status => <option key={status} value={status}>{status[0].toUpperCase() + status.slice(1)}</option>)}</select></div>
    <div className="space-y-4">{document.moments.filter(moment => (filter === "all" || moment.status === filter) && `${moment.title} ${moment.intention} ${moment.evidence}`.toLowerCase().includes(query.toLowerCase())).map(moment => {
      const source = document.sources.find(item => item.id === moment.source_id)!;
      return <article key={moment.id} className="space-y-4 rounded-xl border bg-card p-5"><div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="font-semibold">{moment.title}</h3><p className="mt-1 text-sm text-muted-foreground">{source.title} · {formatMomentTimestamp(moment.start)}–{formatMomentTimestamp(moment.end)} · {moment.status}</p></div><Button variant="outline" size="sm" onClick={() => setPreview(preview === moment.id ? null : moment.id)}>{preview === moment.id ? "Close preview" : "Watch source"}</Button></div>
        {preview === moment.id && <SourcePlayer projectId={projectId} source={source} start={moment.start} />}
        <div className="grid gap-3 sm:grid-cols-3"><label className="grid gap-2 text-sm">Start (seconds)<Input type="number" min={0} step={1} value={moment.start} onChange={event => update(moment, { start: Number(event.target.value), focus: null })} /></label><label className="grid gap-2 text-sm">End (seconds)<Input type="number" min={1} step={1} value={moment.end} onChange={event => update(moment, { end: Number(event.target.value), focus: null })} /></label><label className="grid gap-2 text-sm">Detection<select className={selectClass} value={moment.detectors} onChange={event => update(moment, { detectors: event.target.value as Moment["detectors"] })}><option value="either">Speech or visuals</option><option value="both">Both must agree</option><option value="spoken">Speech only</option><option value="visual">Visuals only</option></select></label></div>
        <label className="grid gap-2 text-sm">Intention<textarea className="min-h-20 rounded-md border bg-background p-3" value={moment.intention} maxLength={500} onChange={event => update(moment, { intention: event.target.value })} /></label>
        <label className="grid gap-2 text-sm">Evidence / review notes<textarea className="min-h-16 rounded-md border bg-background p-3" value={moment.evidence} onChange={event => update(moment, { evidence: event.target.value })} placeholder="What happens here? What makes the moment work?" /></label>
        <p className="text-xs text-muted-foreground">AI clipping inspects the context around {formatMomentTimestamp(moment.focus ?? moment.start)} and chooses a cut. Your bookmark range is a review reference; fine-tune the final boundaries in the editor.</p>
        <div className="flex flex-wrap gap-2"><Button variant={moment.status === "accepted" ? "default" : "outline"} onClick={() => update(moment, { status: "accepted" })}><Check className="size-4" />Accept</Button><Button variant="outline" onClick={() => update(moment, { status: moment.status === "rejected" ? "unreviewed" : "rejected" })}><X className="size-4" />{moment.status === "rejected" ? "Undo rejection" : "Reject"}</Button><Button variant="outline" disabled={busy || !moment.intention.trim()} onClick={() => void generate(moment, true)}>Analyse before rendering</Button><Button disabled={busy || moment.status !== "accepted" || !moment.intention.trim()} onClick={() => void generate(moment)}><Film className="size-4" />Make reel</Button></div>
      </article>;
    })}</div>
  </div>;
}

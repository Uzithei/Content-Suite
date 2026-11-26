"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { projectRequest } from "@/lib/creator-projects";
import { momentTimestamp, parseMomentTimestamp } from "@/lib/moment-input";

type Segment = { start_time: string; end_time: string; hook_title?: string; text: string; reasoning: string };
type Review = { id: string; status: string; progress: number; message: string; approved: boolean; review: { offset: number; duration: number; segments: Segment[] } | null; transcript: { start: number; end: number; text: string }[] };

function ReviewCard({ projectId, item, refresh, work }: { projectId: string; item: Review; refresh: () => Promise<void>; work: (action: () => Promise<void>) => Promise<void> }) {
  const video = useRef<HTMLVideoElement>(null);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [cuts, setCuts] = useState(() => (item.review?.segments ?? []).map((segment, index) => ({ index, start: parseMomentTimestamp(segment.start_time) ?? 0, end: parseMomentTimestamp(segment.end_time) ?? 1, selected: true })));
  const review = item.review;
  const editable = item.status === "completed" && !item.approved;
  function seek(seconds: number) { if (video.current && review) video.current.currentTime = Math.max(0, seconds - review.offset); }
  async function render() {
    setError("");
    try {
      await work(async () => {
        await projectRequest(`/${projectId}/reviews/${item.id}/render`, "POST", { cuts: cuts.filter(cut => cut.selected).map(({ index, start, end }) => ({ index, start, end })) });
        await refresh();
      });
    } catch (error) { setError((error as Error).message); }
  }
  return <article className="space-y-4 rounded-xl border bg-card p-5">
    <div className="flex flex-wrap justify-between gap-2"><h3 className="font-semibold">{item.approved ? "Approved cuts" : "Candidate review"}</h3><Link className="text-sm underline" href={`/tasks/${item.id}`}>Open progress and outputs</Link></div>
    <p role="status" className="text-sm text-muted-foreground">{item.status} · {item.progress}% · {item.message}</p>
    {review && <>
      <p className="text-xs text-muted-foreground">Analysed {momentTimestamp(review.offset)}–{momentTimestamp(review.offset + review.duration)} of the original recording. Transcript timestamps below refer to that recording.</p>
      <video ref={video} className="max-h-96 w-full rounded-lg bg-black" controls preload="metadata" src={`/api/projects/${projectId}/reviews/${item.id}/media`} />
      {editable && <p className="text-sm">Preview the context and adjust the cut. Only selected candidates will render; the approved boundaries are reused without another selection call.</p>}
      <div className="space-y-3">{review.segments.map((segment, index) => {
        const cut = cuts[index];
        return <div key={index} className="space-y-2 rounded-lg border p-3">
          <label className="flex gap-2 text-sm font-medium"><input type="checkbox" checked={cut?.selected ?? false} disabled={!editable} onChange={event => setCuts(cuts.map(value => value.index === index ? { ...value, selected: event.target.checked } : value))} />{segment.hook_title || `Candidate ${index + 1}`}</label>
          <p className="text-sm">{segment.text}</p><p className="text-xs text-muted-foreground">{segment.reasoning}</p>
          {cut && <div className="flex flex-wrap items-end gap-3"><label className="grid gap-1 text-sm">Cut start (source seconds)<Input type="number" step="0.1" min={review.offset} max={review.offset + review.duration} value={cut.start} disabled={!editable} onChange={event => setCuts(cuts.map(value => value.index === index ? { ...value, start: Number(event.target.value) } : value))} /></label><label className="grid gap-1 text-sm">Cut end (source seconds)<Input type="number" step="0.1" min={review.offset} max={review.offset + review.duration} value={cut.end} disabled={!editable} onChange={event => setCuts(cuts.map(value => value.index === index ? { ...value, end: Number(event.target.value) } : value))} /></label><Button size="sm" variant="outline" onClick={() => seek(cut.start)}>Preview cut start</Button></div>}
        </div>;
      })}</div>
      {editable && <Button onClick={() => void render()} disabled={!cuts.some(cut => cut.selected)}>Approve selected cuts and render</Button>}
      <details><summary className="cursor-pointer text-sm font-medium">Search the analysed transcript ({item.transcript.length} passages)</summary><Input className="my-3" aria-label="Search analysed transcript" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search a joke, name, or phrase" /><div className="max-h-80 space-y-2 overflow-auto">{item.transcript.filter(cue => cue.text.toLowerCase().includes(query.toLowerCase())).map((cue, index) => <button key={index} className="block w-full rounded-md border p-3 text-left text-sm hover:bg-muted" onClick={() => seek(cue.start)}><span className="mr-2 text-brand">{momentTimestamp(cue.start)}</span>{cue.text}</button>)}{item.transcript.length === 0 && <p className="text-sm text-muted-foreground">No spoken words were detected in this section.</p>}</div></details>
    </>}
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
  </article>;
}

export function CandidateReviews({ projectId, work }: { projectId: string; work: (action: () => Promise<void>) => Promise<void> }) {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => { const result = await projectRequest<{ reviews: Review[] }>(`/${projectId}/reviews`); setReviews(result.reviews); setError(""); }, [projectId]);
  useEffect(() => {
    let active = true;
    const load = () => { if (active) void refresh().catch(error => { if (active) setError(error.message); }); };
    load(); const timer = setInterval(load, 5000);
    return () => { active = false; clearInterval(timer); };
  }, [refresh]);
  return <section className="space-y-4"><div className="flex items-center justify-between gap-3"><h2 className="text-lg font-semibold">Analysis and transcript review</h2><Button variant="outline" size="sm" onClick={() => void refresh().catch(error => setError(error.message))}>Refresh analyses</Button></div>{reviews.length === 0 && <p className="text-sm text-muted-foreground">Choose “Analyse before rendering” on a bookmarked moment. The local pipeline will inspect its context and stop for your review.</p>}{error && <p role="alert" className="text-sm text-destructive">{error}</p>}{reviews.map(item => <ReviewCard key={`${item.id}-${Boolean(item.review)}-${item.approved}`} projectId={projectId} item={item} refresh={refresh} work={work} />)}</section>;
}

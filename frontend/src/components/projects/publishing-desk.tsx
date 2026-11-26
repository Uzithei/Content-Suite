"use client";

import Link from "next/link";
import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { projectRequest, publicationVideoUrl, thumbnailTemplates, type ThumbnailTemplate, type Project, type ProjectClip, type ProjectDocument, type Publication } from "@/lib/creator-projects";

import { ThumbnailCutoutEditor } from "./thumbnail-cutout";

const selectClass = "h-10 w-full rounded-md border bg-background px-3 text-sm";

function localDate(value: string | null): string {
  if (!value) return "";
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export function PublishingDesk({ project, document, change, save, work }: {
  project: Project; document: ProjectDocument; change: (next: ProjectDocument) => void;
  save: () => Promise<Project | null>; work: (operation: () => Promise<void>) => Promise<void>;
}) {
  const [clips, setClips] = useState<ProjectClip[]>([]);
  const [title, setTitle] = useState("");
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<{ id: string; url: string } | null>(null);
  const [trace, setTrace] = useState<{ id: string; url: string; source: string } | null>(null);
  const traceUrl = useRef<string | null>(null);
  const previewUrl = useRef<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [calendar, setCalendar] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    let active = true;
    projectRequest<{ clips: ProjectClip[] }>(`/${project.id}/clips`).then(result => { if (active) setClips(result.clips); }).catch(error => { if (active) setError(error.message); });
    return () => { active = false; };
  }, [project.id, project.revision]);
  useEffect(() => () => { if (previewUrl.current) URL.revokeObjectURL(previewUrl.current); if (traceUrl.current) URL.revokeObjectURL(traceUrl.current); }, []);
  function update(post: Publication, patch: Partial<Publication>) {
    change({ ...document, publications: document.publications.map(item => item.id === post.id ? { ...post, ...patch } : item) });
  }
  const frameIdentity = (post: Publication) => JSON.stringify([post.clip_id, post.export_id, post.thumbnail.frame_seconds, post.thumbnail.layout]);
  async function savedAction(post: Publication, action: "copy" | "thumbnail" | "package" | "frame") {
    setError("");
    const saved = await save();
    if (!saved) return;
    await work(async () => {
      try {
        const path = `/${project.id}/publications/${post.id}/${action === "frame" ? "thumbnail?frame_only=true" : action}`;
        if (action === "copy") {
          const result = await projectRequest<{ description: string }>(path, "POST", {});
          change({ ...saved.document, publications: saved.document.publications.map(item => item.id === post.id ? { ...item, description: result.description } : item) });
        } else if (action === "thumbnail" || action === "frame") {
          const response = await fetch(`/api/projects${path}`);
          if (!response.ok) throw new Error((await response.json()).detail ?? "Thumbnail could not be created.");
          const url = URL.createObjectURL(await response.blob());
          if (action === "frame") {
            if (traceUrl.current) URL.revokeObjectURL(traceUrl.current);
            traceUrl.current = url; setTrace({ id: post.id, url, source: frameIdentity(post) });
          } else {
            if (previewUrl.current) URL.revokeObjectURL(previewUrl.current);
            previewUrl.current = url; setPreview({ id: post.id, url });
          }
        } else {
          await projectRequest(`/${project.id}/publications/${post.id}/preflight`, "POST", {});
          // Let the browser stream large videos to Downloads instead of holding
          // the ZIP in JavaScript memory on the same machine running inference.
          const link = window.document.createElement("a"); link.href = `/api/projects${path}`; link.download = "publishing-package.zip"; link.click();
        }
      } catch (error) { setError((error as Error).message); }
    });
  }
  const current = document.publications.find(post => post.id === selected);
  return <div className="space-y-6">
    <div className="flex flex-wrap justify-between gap-3"><div><h2 className="text-xl font-semibold">Publishing desk</h2><p className="mt-1 text-sm text-muted-foreground">Prepare your next upload. Dates are local reminders; publishing is manual.</p></div><Button variant="outline" onClick={() => setCalendar(!calendar)}>{calendar ? "Show drafts" : "Show calendar"}</Button></div>
    {error && <p role="alert" className="rounded-xl border border-destructive/40 p-4 text-sm text-destructive">{error}</p>}
    <form className="flex gap-3" onSubmit={event => { event.preventDefault(); if (!title.trim()) return; const id = crypto.randomUUID(); change({ ...document, publications: [...document.publications, { id, title: title.trim(), platform: "shorts", description: "", scheduled_at: null, status: "draft", task_id: null, clip_id: null, export_id: null, thumbnail: { frame_seconds: 0, title: "", color: document.channel.brand_color, layout: "fit", template: document.channel.thumbnail_template ?? "classic", cutout: null }, published_url: "", opening: "", variant: "", views: null, likes: null, comments: null, average_watch_seconds: null }] }); setSelected(id); setTitle(""); }}><Input aria-label="New publication title" placeholder="Give your next upload a title" value={title} maxLength={255} onChange={event => setTitle(event.target.value)} /><Button disabled={!title.trim()}>Plan upload</Button></form>
    {calendar ? <div className="space-y-3">{[...document.publications].sort((a, b) => (a.scheduled_at ?? "z").localeCompare(b.scheduled_at ?? "z")).map(post => <button key={post.id} onClick={() => { setSelected(post.id); setCalendar(false); }} className="flex w-full flex-wrap justify-between gap-3 rounded-xl border bg-card p-5 text-left"><div><p className="font-semibold">{post.title}</p><p className="mt-1 text-sm text-muted-foreground">{post.platform} · {post.status}</p></div><time className="text-sm">{post.scheduled_at ? new Date(post.scheduled_at).toLocaleString() : "Unscheduled"}</time></button>)}</div> : <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{document.publications.map(post => <button key={post.id} onClick={() => { setSelected(post.id); setPreview(null); }} className={`rounded-xl border p-4 text-left ${selected === post.id ? "border-brand bg-brand/5" : "bg-card"}`}><p className="font-semibold">{post.title}</p><p className="mt-2 text-xs text-muted-foreground">{post.platform} · {post.status} · {post.scheduled_at ? new Date(post.scheduled_at).toLocaleDateString() : "No date"}</p></button>)}</div>
      {current && <article className="space-y-5 rounded-xl border bg-card p-5">
        <div className="grid gap-3 sm:grid-cols-2"><label className="grid gap-2 text-sm">Upload title<Input value={current.title} maxLength={255} onChange={event => update(current, { title: event.target.value })} /></label><label className="grid gap-2 text-sm">Platform<select className={selectClass} value={current.platform} onChange={event => update(current, { platform: event.target.value as Publication["platform"] })}><option value="shorts">YouTube Shorts</option><option value="youtube">YouTube video</option><option value="tiktok">TikTok</option><option value="instagram">Instagram Reels</option></select></label></div>
        {current.title.length > 100 && ["youtube", "shorts"].includes(current.platform) && <p className="text-sm text-amber-600">Shorten this title to 100 characters before uploading to YouTube.</p>}
        <div className="grid gap-3 sm:grid-cols-2"><label className="grid gap-2 text-sm">Video clip<select className={selectClass} value={current.clip_id ?? ""} onChange={event => { const clip = clips.find(clip => clip.id === event.target.value); update(current, { clip_id: clip?.id ?? null, task_id: clip?.task_id ?? null, export_id: null, thumbnail: { ...current.thumbnail, cutout: null, frame_seconds: 0 } }); }}><option value="">Choose a project clip</option>{clips.map(clip => <option key={clip.id} value={clip.id}>{clip.title || "Untitled clip"} · {Math.round(clip.duration)}s</option>)}</select></label><label className="grid gap-2 text-sm">Saved video version<select className={selectClass} value={current.export_id ?? ""} onChange={event => update(current, { export_id: event.target.value || null, thumbnail: { ...current.thumbnail, cutout: null, frame_seconds: 0 } })}><option value="">Generated clip</option>{clips.find(clip => clip.id === current.clip_id)?.exports.map(item => <option key={item.id} value={item.id}>Editor export · {new Date(item.created_at).toLocaleString()}</option>)}</select></label></div>
        {current.clip_id && <Link className="inline-block text-sm underline" href={`/tasks/${current.task_id}/edit?clip=${current.clip_id}`}>Open in editor →</Link>}
        <label className="grid gap-2 text-sm">Description<textarea className="min-h-28 rounded-md border bg-background p-3" maxLength={20000} value={current.description} onChange={event => update(current, { description: event.target.value })} /></label>
        <Button variant="outline" disabled={!current.clip_id} onClick={() => void savedAction(current, "copy")}>Draft description with local AI</Button>
        <details className="rounded-lg border p-4"><summary className="cursor-pointer font-medium">Thumbnail studio</summary><div className="mt-4 space-y-4">
          {publicationVideoUrl(current) && <video key={publicationVideoUrl(current)} ref={video} controls preload="metadata" src={publicationVideoUrl(current)!} className="max-h-80 w-full rounded-lg bg-black" />}
          <p className="text-xs text-muted-foreground">Scrub to a frame, pause, then use that frame. The cover exports at 1280 × 720.</p>
          <div className="flex items-end gap-3"><label className="grid flex-1 gap-2 text-sm">Frame time (seconds)<Input type="number" min={0} step={0.1} value={current.thumbnail.frame_seconds} onChange={event => update(current, { thumbnail: { ...current.thumbnail, cutout: null, frame_seconds: Number(event.target.value) } })} /></label><Button variant="outline" onClick={() => { if (video.current) update(current, { thumbnail: { ...current.thumbnail, cutout: null, frame_seconds: Math.round(video.current.currentTime * 10) / 10 } }); }}>Use paused frame</Button></div>
          <label className="grid gap-2 text-sm">Cover template<select aria-label="Cover template" className={selectClass} value={current.thumbnail.template ?? "classic"} onChange={event => update(current, { thumbnail: { ...current.thumbnail, template: event.target.value as ThumbnailTemplate } })}>{thumbnailTemplates.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
          <label className="grid gap-2 text-sm">Thumbnail text<Input value={current.thumbnail.title} maxLength={120} onChange={event => update(current, { thumbnail: { ...current.thumbnail, title: event.target.value } })} placeholder="A short, readable hook" /></label>
          <div className="flex gap-3"><label className="grid flex-1 gap-2 text-sm">Frame layout<select className={selectClass} value={current.thumbnail.layout} onChange={event => update(current, { thumbnail: { ...current.thumbnail, cutout: null, layout: event.target.value as "fit" | "cover" } })}><option value="fit">Keep the full frame</option><option value="cover">Crop to fill the cover</option></select></label><label className="grid gap-2 text-sm">Accent<input type="color" className="h-10 w-16" value={current.thumbnail.color} onChange={event => update(current, { thumbnail: { ...current.thumbnail, color: event.target.value } })} /></label></div>
          <div className="flex flex-wrap gap-2"><Button variant="outline" disabled={!current.clip_id} onClick={() => void savedAction(current, "frame")}>{current.thumbnail.cutout ? "Retrace subject" : "Cut out a subject"}</Button><Button variant="outline" disabled={!current.clip_id} onClick={() => void savedAction(current, "thumbnail")}>Preview thumbnail</Button></div>
          <p className="text-xs text-muted-foreground">Subject cutouts are traced by hand and saved with the design. Changing the source frame or layout clears the outline.</p>
          {trace?.id === current.id && trace.source === frameIdentity(current) && <ThumbnailCutoutEditor key={trace.url} url={trace.url} initial={current.thumbnail.cutout} cancel={() => setTrace(null)} apply={cutout => { update(current, { thumbnail: { ...current.thumbnail, cutout } }); setTrace(null); }} />}
          {current.thumbnail.cutout && <div className="space-y-3 rounded-lg border p-4"><p className="text-sm font-medium">Subject placement</p><div className="grid gap-3 sm:grid-cols-3">{([["x", "Horizontal position", 0, 1], ["y", "Vertical position", 0, 1], ["height", "Subject size", .1, .95]] as const).map(([key, label, min, max]) => <label key={key} className="grid gap-2 text-sm">{label}<input type="range" min={min} max={max} step={.01} value={current.thumbnail.cutout![key]} onChange={event => update(current, { thumbnail: { ...current.thumbnail, cutout: { ...current.thumbnail.cutout!, [key]: Number(event.target.value) } } })} /></label>)}</div><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={current.thumbnail.cutout.outline} onChange={event => update(current, { thumbnail: { ...current.thumbnail, cutout: { ...current.thumbnail.cutout!, outline: event.target.checked } } })} />Brand-color outline</label><Button variant="outline" size="sm" onClick={() => update(current, { thumbnail: { ...current.thumbnail, cutout: null } })}>Remove cutout</Button></div>}
          {preview?.id === current.id && <div className="space-y-2"><Image unoptimized width={1280} height={720} src={preview.url} alt={`Thumbnail preview for ${current.title}`} className="w-full rounded-lg" /><a href={preview.url} download="thumbnail.jpg" className="text-sm underline">Download thumbnail</a><p className="text-xs text-muted-foreground">Preview reflects the last saved settings. Preview again after changing the frame or text.</p></div>}
        </div></details>
        <div className="grid gap-3 sm:grid-cols-2"><label className="grid gap-2 text-sm">Planned publish time (your timezone)<Input type="datetime-local" value={localDate(current.scheduled_at)} onChange={event => update(current, { scheduled_at: event.target.value ? new Date(event.target.value).toISOString() : null })} /></label><label className="grid gap-2 text-sm">Publication status<select className={selectClass} value={current.status} onChange={event => update(current, { status: event.target.value as Publication["status"] })}><option value="draft">Draft</option><option value="ready">Ready to upload</option><option value="published">Published manually</option></select></label></div>
        <label className="grid gap-2 text-sm">Published video URL<Input type="url" value={current.published_url} onChange={event => update(current, { published_url: event.target.value })} placeholder="Paste the link after uploading" /></label>
        <Button disabled={!current.clip_id} onClick={() => void savedAction(current, "package")}>Download publishing package</Button><p className="text-xs text-muted-foreground">Saves this project, then packages the selected video version, cover, title, description, and transcript. Edited exports with timed words also include an SRT file. Nothing is uploaded automatically.</p>
      </article>}
    </>}
    {document.publications.length === 0 && <p className="rounded-xl border border-dashed p-8 text-center text-muted-foreground">Plan an upload, then choose a clip from your linked generations.</p>}
  </div>;
}

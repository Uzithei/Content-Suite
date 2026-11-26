export type Recording = { id: string; title: string; url: string; duration: number | null; notes: string };
export type Moment = {
  id: string; source_id: string; title: string; start: number; end: number; focus: number | null;
  intention: string; evidence: string; status: "unreviewed" | "accepted" | "rejected";
  detectors: "spoken" | "visual" | "either" | "both";
};
export type Idea = { id: string; title: string; stage: "idea" | "planned" | "recorded" | "editing" | "ready" | "published"; outline: string; shot_list: string };
export type ThumbnailTemplate = "classic" | "split" | "headline" | "minimal";
export type ThumbnailCutout = { points: [number, number][]; x: number; y: number; height: number; outline: boolean };
export const thumbnailTemplates: [ThumbnailTemplate, string][] = [["classic", "Classic hook"], ["split", "Split reaction"], ["headline", "Top headline"], ["minimal", "Minimal caption"]];
export type Publication = {
  id: string; title: string; platform: "youtube" | "shorts" | "tiktok" | "instagram"; description: string;
  scheduled_at: string | null; status: "draft" | "ready" | "published";
  task_id: string | null; clip_id: string | null; published_url: string; opening: string; variant: string;
  export_id: string | null;
  thumbnail: { frame_seconds: number; title: string; color: string; layout: "cover" | "fit"; template?: ThumbnailTemplate; cutout?: ThumbnailCutout | null };
  views: number | null; likes: number | null; comments: number | null; average_watch_seconds: number | null;
};
export type AssemblyDraft = { id: string; title: string; aspect: "landscape" | "vertical" | "square"; entries: { clip_id: string; export_id: string | null; title: string }[] };
export type ProjectDocument = {
  version: 1; title: string; notes: string; sources: Recording[]; moments: Moment[]; ideas: Idea[];
  publications: Publication[]; assemblies?: AssemblyDraft[]; task_ids: string[];
  channel: { name: string; language: string; speech_language?: string; glossary: Record<string, string>; caption_template: string; brand_color: string; thumbnail_template?: ThumbnailTemplate };
};
export type Project = { id: string; revision: number; document: ProjectDocument; updated_at: string; created_at: string; warnings?: string[] };
export type ProjectSummary = { id: string; revision: number; title: string; updated_at: string; source_count: number; moment_count: number };
export type ProjectGeneration = { id: string; status: string; source_title: string; source_url?: string; source_type?: string };
export type ProjectClip = { id: string; task_id: string; title: string | null; text: string; duration: number; start_time: string; end_time: string; reasoning: string; exports: { id: string; created_at: string }[] };

export function publicationVideoUrl(post: Publication): string | null {
  if (!post.task_id || !post.clip_id) return null;
  const base = `/api/tasks/${post.task_id}/clips/${post.clip_id}`;
  return post.export_id ? `${base}/editor/exports/${post.export_id}/file` : `${base}/file`;
}

export async function projectRequest<T>(path = "", method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(`/api/projects${path}`, {
    method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body),
  });
  const result = await response.json();
  if (!response.ok) {
    const detail = result.detail ?? result.error;
    throw new Error(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map(item => item.msg).join("; ") : "Unable to save project");
  }
  return result;
}

export function downloadJson(value: unknown, filename: string) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url; link.download = filename; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function momentGeneration(source: Recording, moment: Moment, project: Project) {
  if (moment.status !== "accepted") throw new Error("Accept this moment before generating a reel.");
  if (!moment.intention.trim()) throw new Error("Describe the reel you want before generating.");
  const focus = Math.round(moment.focus ?? moment.start);
  if (focus > 86400) throw new Error("Clipping currently supports timestamps up to 24 hours.");
  return {
    project_id: project.id,
    source: { url: source.url, title: source.title },
    instructions: moment.intention,
    caption_template: project.document.channel.caption_template,
    output_format: "vertical_fit", add_subtitles: true, include_broll: false,
    cut_long_pauses: false, remove_filler_words: false, clip_length: "auto",
    workflow_options: { advanced: {
      moment_directed: true, moment_focus_seconds: focus, max_clips: 1,
      spoken_moments: moment.detectors !== "visual", visual_moments: moment.detectors !== "spoken",
      moment_acceptance: moment.detectors === "both" ? "both" : "either",
    } },
  };
}

export function sourcePlaybackUrl(source: Recording, seconds: number): string {
  try {
    const url = new URL(source.url);
    if (["youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"].includes(url.hostname)) {
      url.searchParams.set("t", String(Math.floor(seconds))); return url.toString();
    }
    if (["https:", "http:"].includes(url.protocol)) { url.hash = `t=${seconds}`; return url.toString(); }
  } catch { /* relative uploads are handled by the media route */ }
  return source.url.startsWith("/uploads/") ? `${source.url}#t=${seconds}` : "#";
}

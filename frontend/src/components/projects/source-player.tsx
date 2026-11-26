"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { youtubeVideoId } from "@/lib/youtube-url";
import { sourcePlaybackUrl, type Recording } from "@/lib/creator-projects";
import { momentTimestamp } from "@/lib/moment-input";

export function SourcePlayer({ projectId, source, start = 0, onBookmark }: { projectId: string; source: Recording; start?: number; onBookmark?: (seconds: number) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [error, setError] = useState("");
  const youtube = youtubeVideoId(source.url);
  const local = source.url.startsWith("upload://") || source.url.startsWith("/uploads/");
  if (!youtube && !local) return <a className="text-sm underline" href={sourcePlaybackUrl(source, start)} target="_blank" rel="noreferrer">Open recording at {momentTimestamp(start)}</a>;
  return <div className="space-y-2">
    {youtube ? <iframe key={`${source.id}-${start}`} className="aspect-video w-full rounded-lg border" title={`Recording: ${source.title}`} src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(youtube)}?start=${Math.floor(start)}`} allow="fullscreen; picture-in-picture" allowFullScreen /> : <video ref={video} key={`${source.id}-${start}`} className="max-h-96 w-full rounded-lg bg-black" controls preload="metadata" src={`/api/projects/${projectId}/sources/${source.id}/media#t=${start}`} onError={() => setError("Recording unavailable. Save the project first, or re-upload the source if it was removed.")} />}
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    {local && onBookmark && <Button type="button" variant="outline" size="sm" onClick={() => onBookmark(video.current?.currentTime ?? start)}>Bookmark playhead</Button>}
    {youtube && onBookmark && <p className="text-xs text-muted-foreground">Use the player’s timestamp when adding a moment in the Moments tab.</p>}
  </div>;
}

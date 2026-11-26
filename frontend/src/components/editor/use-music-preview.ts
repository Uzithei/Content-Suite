"use client";

import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
import { outputTime, type EditDocument } from "@/lib/editor/document";
import { musicGain, musicTime } from "@/lib/editor/music";

export function useMusicPreview(doc: EditDocument, hasAudio: boolean, segmentIndex: number, videoRef: RefObject<HTMLVideoElement | null>) {
  const musicRef = useRef<HTMLAudioElement>(null), failed = useRef(false);
  const [error, setError] = useState(false);
  const fail = useCallback(() => { failed.current = true; setError(true); }, []);
  const ready = useCallback(() => { failed.current = false; setError(false); }, []);
  const playFailed = useCallback((failure: unknown) => {
    // Seeking, replacing a track or pausing can cancel an in-flight play.
    if (failure instanceof DOMException && failure.name === "AbortError") return;
    fail();
  }, [fail]);
  const start = useCallback(async () => {
    const player = musicRef.current, video = videoRef.current;
    if (!doc.music || !player || !video) return;
    ready();
    const time = outputTime(doc, segmentIndex, video.currentTime), position = musicTime(doc, time);
    if (position === null) return;
    player.currentTime = position;
    player.volume = musicGain(doc, time, hasAudio);
    await player.play().catch(playFailed);
  }, [doc, hasAudio, segmentIndex, videoRef, ready, playFailed]);
  useEffect(() => {
    let frame: number;
    const sync = () => {
      const player = musicRef.current, video = videoRef.current;
      if (player && video) {
        const time = outputTime(doc, Math.min(segmentIndex, doc.segments.length - 1), video.currentTime);
        const position = musicTime(doc, time);
        if (position === null || video.paused || video.readyState < 2) player.pause();
        if (position !== null && player.readyState >= 1) {
          if (Math.abs(player.currentTime - position) > (video.paused ? .04 : .15)) player.currentTime = position;
          player.volume = musicGain(doc, time, hasAudio);
          player.playbackRate = video.playbackRate;
          if (!video.paused && video.readyState >= 2 && player.paused && !failed.current) void player.play().catch(playFailed);
        }
      }
      frame = requestAnimationFrame(sync);
    };
    frame = requestAnimationFrame(sync);
    return () => cancelAnimationFrame(frame);
  }, [doc, segmentIndex, hasAudio, videoRef, playFailed]);
  useEffect(() => {
    const player = musicRef.current;
    return () => player?.pause();
  }, []);
  return { musicRef, start, error, fail, ready };
}

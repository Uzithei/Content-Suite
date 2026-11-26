"""Bounded, direct-only media acquisition for local timestamp requests."""

import copy
import hashlib
import json
import math
import os
import signal
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .config import get_config
from .media.ffmpeg import ffprobe_duration, select_audio_stream_index
from .youtube_source import TimeMap, TimeSpan, parse_clock, save_time_map


def is_directed_source(path: Path | None) -> bool:
    return path is not None and Path(path).parent.parent == Path(get_config().temp_dir) / "directed-sources"


def run_section_command(command: list[str]) -> None:
    """Bound the whole downloader tree, including yt-dlp's ffmpeg child."""
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=600)
    except BaseException:
        # Killing only yt-dlp can leave ffmpeg holding the pipes open forever.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.communicate()
        raise
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, command, output=stdout, stderr=stderr)


def materialize_moment_source(url: str, source: Path | None, start: float, end: float,
                              quality: str | None = None, *, focus_seconds: int | None = None) -> Path:
    """Never fall back to a full download. Cached/uploaded sources are cut locally."""
    config = get_config()
    identity = [url, start, end, quality, "directed-v1", focus_seconds,
                getattr(config, "whisper_model", None), getattr(config, "transcription_language", None)]
    if source:
        stat = source.stat()
        identity.extend([stat.st_size, stat.st_mtime_ns])
    key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    directory = Path(config.temp_dir) / "directed-sources" / key
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "source.mp4"
    if target.exists():
        return target
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        output = Path(scratch) / "source.mp4"
        if source:
            audio = select_audio_stream_index(source)
            command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                       "-ss", str(start), "-i", str(source), "-t", str(end - start),
                       "-map", "0:v:0"]
            if audio is not None:
                command += ["-map", f"0:a:{audio}"]
            command += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                        "-c:a", "aac", "-movflags", "+faststart", str(output)]
        else:
            height = quality or 1080
            command = [sys.executable, "-m", "yt_dlp", "--ignore-config", "--proxy", "",
                       "--no-playlist", "--retries", "2", "--fragment-retries", "2",
                       "--socket-timeout", "30", "--download-sections", f"*{start}-{end}",
                       "--downloader-args", "ffmpeg_i:-rw_timeout 30000000",
                       "--force-keyframes-at-cuts", "--merge-output-format", "mp4",
                       "-f", f"bv*[height<={height}]+ba/b[height<={height}]",
                       "-o", str(output)]
            node = shutil.which("node")
            if node:
                command += ["--js-runtimes", f"node:{node}"]
            command += ["--", url]
        try:
            run_section_command(command)
            measured = ffprobe_duration(output)
            if not measured or not math.isfinite(measured) or abs(measured - (end - start)) > 1.0:
                raise ValueError("The downloaded section does not match the requested time window.")
        except (subprocess.SubprocessError, OSError) as exc:
            raise ValueError("Could not retrieve the requested section. Retry or upload the video; no full-video or paid fallback was used.") from exc
        output.replace(target)
    save_time_map(target, TimeMap((TimeSpan(start, start + measured, 0),)))
    return target


def source_timed_segments(segments: list[dict], offset: float) -> list[dict]:
    """Plans/checkpoints use excerpt time; rendered clips expose original source time."""
    from .media.timeline import seconds_to_mmss

    result = copy.deepcopy(segments)
    for segment in result:
        for key in ("start_time", "end_time", "hook_start_time", "hook_end_time"):
            value = parse_clock(segment.get(key))
            if value is not None:
                segment[key] = seconds_to_mmss(value + offset)
        for key in ("source_ranges", "keep_ranges"):
            if segment.get(key):
                segment[key] = [[start + offset, end + offset] for start, end in segment[key]]
        detection = (segment.get("workflow_meta") or {}).get("moment_detection")
        if detection:
            if detection.get("focus_seconds") is not None:
                detection["focus_seconds"] += offset
            for evidence in detection.get("evidence", []):
                evidence["at"] += offset
    return result

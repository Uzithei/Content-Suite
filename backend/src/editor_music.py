"""Bounded local music assets and deterministic speech-aware mixing."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import uuid
import wave

from .editor_document import EditDocument, MusicBed, mapped_words

MAX_MUSIC_BYTES = 50 * 1024 * 1024
MAX_MUSIC_SECONDS = 600
DEMUXERS = {".wav": "wav", ".mp3": "mp3", ".flac": "flac", ".ogg": "ogg", ".opus": "ogg", ".m4a": "mov", ".mp4": "mov", ".aac": "aac"}


def music_enabled() -> bool:
    from .config import get_config
    config = get_config()
    return config.local_only and config.media_storage == "local"


def music_path(directory: Path, track: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{64}", track):
        raise ValueError("Invalid music reference")
    folder = directory / "music"
    path = folder / f"{track}.wav"
    if folder.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError("This music track is unavailable. Import it again.")
    return path


def validate_music(directory: Path, document: EditDocument) -> Path | None:
    if not document.music:
        return None
    if not music_enabled():
        raise ValueError("Imported music is available in the local workspace")
    path = music_path(directory, document.music.track)
    try:
        with wave.open(str(path), "rb") as audio:
            duration = audio.getnframes() / audio.getframerate()
            if audio.getnchannels() != 2 or audio.getsampwidth() != 2 or audio.getframerate() != 48000:
                raise ValueError("Music must be imported again")
    except (wave.Error, EOFError) as exc:
        raise ValueError("Music must be imported again") from exc
    if abs(duration - document.music.duration) > 1 / 48000 or document.music.offset >= duration - .039:
        raise ValueError("The music duration changed. Import it again.")
    return path


def import_music(source: Path, directory: Path, name: str) -> dict:
    """Decode supported audio only, disallow network protocols and retain no upload path."""
    demuxer = DEMUXERS.get(Path(name).suffix.lower())
    if not demuxer:
        raise ValueError("Choose a WAV, MP3, FLAC, Ogg, M4A or AAC file")
    folder = directory / "music"
    if folder.is_symlink():
        raise ValueError("Music storage is unavailable")
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / f".import-{uuid.uuid4().hex}.wav"
    try:
        probe = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-f", demuxer, "-select_streams", "a:0", "-show_entries", "format=duration:stream=codec_type,duration,channels", "-of", "json", str(source)], capture_output=True, check=True, timeout=30)
        info = json.loads(probe.stdout)
        if not info.get("streams"):
            raise ValueError("The selected file has no audio track")
        duration = float(info.get("format", {}).get("duration") or info["streams"][0].get("duration") or 0)
        if not math.isfinite(duration) or not .04 <= duration <= MAX_MUSIC_SECONDS:
            raise ValueError("Choose a music track between 0.04 seconds and 10 minutes")
        stereo = ["-af", "pan=stereo|c0=c0|c1=c0"] if info["streams"][0].get("channels") == 1 else []
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file,pipe", "-f", demuxer, "-i", str(source), "-map", "0:a:0", "-vn", "-sn", "-dn", "-t", "600", *stereo, "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", "-threads", "1", str(temporary)], check=True, capture_output=True, timeout=90)
        with wave.open(str(temporary), "rb") as audio:
            duration = audio.getnframes() / audio.getframerate()
        if duration < .04:
            raise ValueError("The selected track is too short")
        with temporary.open("rb") as content:
            track = hashlib.file_digest(content, "sha256").hexdigest()
        target = folder / f"{track}.wav"
        if target.is_symlink():
            raise ValueError("Music storage is unavailable")
        if not target.exists():
            temporary.replace(target)
        return MusicBed(track=track, name=Path(name).name[:120] or "Music", duration=duration).model_dump()
    except (subprocess.SubprocessError, json.JSONDecodeError, wave.Error, OSError) as exc:
        raise ValueError("Could not read this audio file. Try a WAV or MP3 file.") from exc
    finally:
        temporary.unlink(missing_ok=True)


def speech_intervals(document: EditDocument, has_audio: bool = True) -> list[tuple[float, float]]:
    if not document.music or not document.music.duck or document.muted or document.volume == 0 or not has_audio:
        return []
    intervals: list[tuple[float, float]] = []
    for word in sorted(mapped_words(document), key=lambda word: word["start"]):
        start, end = word["start"], word["end"]
        if intervals and start - intervals[-1][1] <= .3:
            intervals[-1] = (intervals[-1][0], max(intervals[-1][1], end))
        else:
            intervals.append((start, end))
    return intervals


def music_filters(document: EditDocument, directory: Path, job_id: str, input_index: int, has_audio: bool, total: float, audio_channels: int = 2) -> tuple[list[str], Path]:
    from .clip_editor import _escape_filter_path
    music = document.music
    assert music is not None
    commands = directory / f"music-duck-{job_id}.txt"
    lines = []
    for start, end in speech_intervals(document, has_audio):
        attack = max(0, start - .08)
        expression = str(music.duckVolume) if start == attack else f"max({music.duckVolume},1-(t-{attack})/{start-attack}*{1-music.duckVolume})"
        lines.append(f"{attack:.8f} volume@duck volume '{expression}';")
        lines.append(f"{end:.8f} volume@duck volume 'min(1,{music.duckVolume}+(t-{end})/0.2*{1-music.duckVolume})';")
    commands.write_text("\n".join(lines))
    first_sample = math.ceil(music.offset * 48000 - 1e-7)
    samples = round(music.duration * 48000) - first_sample
    remaining = samples / 48000
    length = total if music.loop else min(total, remaining)
    filters = f"[{input_index}:a]atrim=start_sample={first_sample},asetpts=PTS-STARTPTS"
    if music.loop:
        filters += f",aloop=loop=-1:size={samples}"
    filters += f",atrim=duration={length}"
    if lines:
        filters += f",asendcmd=f={_escape_filter_path(commands)},volume@duck=1:eval=frame"
    filters += f",volume={music.volume}"
    if music.fadeIn:
        filters += f",afade=t=in:d={min(music.fadeIn, length)}"
    if music.fadeOut:
        fade = min(music.fadeOut, length)
        filters += f",afade=t=out:st={length-fade}:d={fade}"
    filters += ",apad[music]"
    if has_audio:
        # Keep stereo music stereo. Explicit mono duplication matches Web Audio
        # playback instead of FFmpeg's default attenuating remix matrix.
        stereo = ",pan=stereo|c0=c0|c1=c0" if audio_channels == 1 else ""
        return [filters, f"[audio]volume={0 if document.muted else document.volume}{stereo}[sourceaudio]", "[sourceaudio][music]amix=inputs=2:duration=longest:normalize=0[outa]"], commands
    return [filters, "[music]anull[outa]"], commands

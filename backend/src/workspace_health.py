"""Read local readiness and bounded storage statistics without loading models."""
import asyncio
import fcntl
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import httpx

from .local_ai import resolve_local_model


CATEGORIES = {"uploads": "Original recordings", "clips": "Generated clips", "editor": "Editor media", "directed-sources": "Analysed sections", "speech-sources": "Project transcription media", "youtube-cache": "Video cache", "publishing": "Temporary publishing files", "project-archives": "Project backup files", "project-restores": "Restored project media"}
PACKAGE_TTL = 7 * 86400


def stale_packages(directory: Path):
    root = directory / "publishing"
    if root.is_symlink() or not root.is_dir():
        return []
    cutoff = time.time() - PACKAGE_TTL
    return [path for path in root.iterdir() if not path.is_symlink() and path.is_file()
            and re.fullmatch(r"tmp[a-zA-Z0-9_]+\.(zip|jpg)", path.name) and path.stat().st_mtime < cutoff]



def stale_backups(directory: Path):
    root = directory / "project-archives"
    if root.is_symlink() or not root.is_dir():
        return []
    cutoff = time.time() - PACKAGE_TTL
    result = []
    for parent, folders, files in os.walk(root, followlinks=False):
        folders[:] = [name for name in folders if not (Path(parent) / name).is_symlink()]
        relative = Path(parent).relative_to(root).parts
        if len(relative) != 2 or not re.fullmatch(r"[a-f0-9]{64}", relative[0]) or not re.fullmatch(r"[a-f0-9-]{36}", relative[1]):
            continue
        for name in files:
            path = Path(parent) / name
            if re.fullmatch(r"[a-f0-9]{32}\.zip", name) and not path.is_symlink() and path.is_file() and path.stat().st_mtime < cutoff:
                result.append(path)
    return result


def storage_status(directory: Path):
    disk = directory
    while not disk.exists() and disk != disk.parent:
        disk = disk.parent
    usage = shutil.disk_usage(disk)
    categories = []
    for name, label in CATEGORIES.items():
        root = directory / name
        total = count = 0
        if root.is_dir() and not root.is_symlink():
            for parent, dirs, files in os.walk(root, followlinks=False):
                dirs[:] = [child for child in dirs if not (Path(parent) / child).is_symlink()]
                for name in files:
                    path = Path(parent) / name
                    try:
                        if not path.is_symlink():
                            total += path.stat().st_size; count += 1
                    except FileNotFoundError:
                        pass
        categories.append({"label": label, "bytes": total, "files": count})
    stale = stale_packages(directory) + stale_backups(directory)
    return {"free_bytes": usage.free, "total_bytes": usage.total, "categories": categories,
            "reclaimable_bytes": sum(path.stat().st_size for path in stale), "reclaimable_files": len(stale)}


def cleanup_packages(directory: Path):
    freed = count = 0
    for path in stale_packages(directory) + stale_backups(directory):
        try:
            size = path.stat().st_size
            path.unlink()
            freed += size; count += 1
        except FileNotFoundError:
            pass
    return {"freed_bytes": freed, "removed_files": count}


def local_checks(config):
    directory = Path(config.temp_dir)
    ffmpeg = shutil.which("ffmpeg")
    captions = False
    if ffmpeg:
        result = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=10)
        captions = bool(re.search(r"\bass\s+V->V", result.stdout))
    # Whisper uses XDG_CACHE_HOME/whisper and aliases turbo to large-v3-turbo.
    whisper_name = "large-v3-turbo" if config.whisper_model == "turbo" else config.whisper_model
    weights = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "whisper" / f"{whisper_name}.pt"
    busy = False
    lease = directory / ".moment-inference.lock"
    if lease.exists():
        with lease.open("a") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(handle, fcntl.LOCK_UN)
            except BlockingIOError:
                busy = True
    return {"ffmpeg": bool(ffmpeg), "captions": captions, "whisper_cached": weights.is_file(), "whisper_model": config.whisper_model, "speech_language": config.transcription_language or "auto", "inference_busy": busy}


async def model_checks(config):
    results = []
    for label, spec in [("Selection", config.llm), ("Reranking", config.rerank_llm), ("Editor planning", os.getenv("AI_EDIT_MODEL") or config.llm)]:
        try:
            model, endpoint = resolve_local_model(config, spec)
            async with httpx.AsyncClient(base_url=endpoint, trust_env=False, timeout=5) as client:
                response = await client.post("/api/show", json={"model": model})
                response.raise_for_status()
                remote = bool(response.json().get("remote_host") or response.json().get("remote_model"))
            results.append({"purpose": label, "model": model, "ready": not remote, "message": "Cloud model is disabled" if remote else "Installed locally"})
        except (ValueError, httpx.HTTPError):
            results.append({"purpose": label, "model": spec, "ready": False, "message": "Start Ollama, check the local model configuration, and install its weights"})
    return results


async def workspace_status(config):
    from arq.constants import health_check_key_suffix
    from .workers.job_queue import JobQueue, DEFAULT_QUEUE_NAME
    checks, storage, models = await asyncio.gather(asyncio.to_thread(local_checks, config), asyncio.to_thread(storage_status, Path(config.temp_dir)), model_checks(config))
    worker = False
    try:
        async with asyncio.timeout(3):
            worker = bool(await (await JobQueue.get_pool()).get(DEFAULT_QUEUE_NAME + health_check_key_suffix))
    except Exception:
        pass
    return {"checks": checks, "storage": storage, "models": models, "worker_ready": worker}

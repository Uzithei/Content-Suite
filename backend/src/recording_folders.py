"""Opt-in native folder imports. Originals are read-only and never moved."""
import hashlib
import os
import shutil
import time
from pathlib import Path

from .media_storage import VIDEO_SUFFIXES

STABLE_SECONDS = 60
MAX_LISTED_FILES = 500


def recording_folder(value: str) -> Path:
    raw = Path(value).expanduser()
    if not raw.is_absolute() or raw.is_symlink():
        raise ValueError("Choose an absolute local folder path without a symlink")
    path = raw.resolve(strict=True)
    if not path.is_dir():
        raise ValueError("Choose a recording folder")
    if any(part.casefold() in {"cloudstorage", "mobile documents", "google drive"} or part.casefold().startswith(("googledrive-", "dropbox", "onedrive")) for part in path.parts):
        raise ValueError("Choose a local recording folder outside cloud-sync accounts")
    return path


def recording_file(folder: Path, name: str) -> Path:
    if not name or name != Path(name).name or '\\' in name:
        raise ValueError("Choose a file from the selected recording folder")
    path = folder / name
    if path.is_symlink() or not path.is_file() or path.suffix.lower() not in VIDEO_SUFFIXES:
        raise ValueError("This recording is unavailable or unsupported")
    return path


def fingerprint(path: Path) -> str:
    stat = path.stat()
    return f"{stat.st_size}:{stat.st_mtime_ns}"


def scan_folder(folder: Path, imported: dict) -> list[dict]:
    files = []
    # One directory only; never recurse into unrelated folders or symlinks.
    for path in folder.iterdir():
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in VIDEO_SUFFIXES:
            continue
        stat = path.stat()
        files.append({"name": path.name, "bytes": stat.st_size, "modified": stat.st_mtime,
                      "ready": stat.st_size > 0 and time.time() - stat.st_mtime >= STABLE_SECONDS,
                      "imported": imported.get(path.name) == fingerprint(path)})
    return sorted(files, key=lambda item: item["modified"], reverse=True)[:MAX_LISTED_FILES]


def copy_recording(source: Path, destination: Path, max_bytes: int) -> tuple[str, int]:
    """Hash while copying, then reject recordings that changed during the copy."""
    initial = source.stat()
    if initial.st_size <= 0 or initial.st_size > max_bytes:
        raise ValueError("This recording is empty or exceeds the workspace upload limit")
    if time.time() - initial.st_mtime < STABLE_SECONDS:
        raise ValueError("Wait until the recording has been unchanged for one minute")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(destination.parent).free < initial.st_size + 128 * 1024**2:
        raise ValueError("There is not enough free disk space to import this recording")
    digest, size = hashlib.sha256(), 0
    created = False
    try:
        # Refuse a symlink swapped in after the directory was listed.
        descriptor = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as reader, destination.open("xb") as writer:
            created = True
            opened = os.fstat(reader.fileno())
            if (opened.st_ino, opened.st_mtime_ns, opened.st_size) != (initial.st_ino, initial.st_mtime_ns, initial.st_size):
                raise ValueError("The recording changed; scan the folder again")
            while chunk := reader.read(1024 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise ValueError("Recording exceeds the workspace upload limit")
                digest.update(chunk); writer.write(chunk)
            writer.flush(); os.fsync(writer.fileno())
            final = os.fstat(reader.fileno())
            if size != initial.st_size or (final.st_mtime_ns, final.st_size) != (initial.st_mtime_ns, initial.st_size):
                raise ValueError("The recording is still changing; wait until recording finishes")
        return digest.hexdigest(), size
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise

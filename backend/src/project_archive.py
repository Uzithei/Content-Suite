"""Bounded, verified local archive I/O for portable creator projects.

Database snapshots and reference remapping live above this module. This layer
only carries explicitly selected regular files and JSON, never a directory tree.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

MAX_ARCHIVE_BYTES = 8 * 1024**3
MAX_MANIFEST_BYTES = 16 * 1024**2
MAX_FILES = 10000
CHUNK_BYTES = 1024**2
MEDIA_KEY = re.compile(r"^media/[0-9]{8}$")
DIGEST = re.compile(r"^[a-f0-9]{64}$")


class ArchiveError(ValueError):
    """A safe, actionable archive error that can be shown in the local UI."""


@dataclass(frozen=True)
class FileSnapshot:
    path: Path
    size: int
    modified: int
    inode: int
    device: int

    @classmethod
    def read(cls, path: Path):
        path = Path(path)
        details = path.lstat()
        if not stat.S_ISREG(details.st_mode):
            raise ArchiveError("A backup file is missing or is not a regular file")
        return cls(path, details.st_size, details.st_mtime_ns, details.st_ino, details.st_dev)

    def matches(self, details):
        return (stat.S_ISREG(details.st_mode) and details.st_size == self.size
                and details.st_mtime_ns == self.modified and details.st_ino == self.inode
                and details.st_dev == self.device)


class ArchiveFiles:
    """Capture file identity at snapshot time; abort if bytes change while writing."""

    def __init__(self):
        self.files: dict[str, FileSnapshot] = {}
        self.paths: dict[Path, str] = {}
        self.total_bytes = 0

    def add(self, path: Path) -> str:
        path = Path(path).absolute()
        if path in self.paths:
            return self.paths[path]
        try:
            snapshot = FileSnapshot.read(path)
        except OSError:
            raise ArchiveError("A required backup file is missing. Restore the media before backing up.") from None
        if len(self.files) >= MAX_FILES or self.total_bytes + snapshot.size > MAX_ARCHIVE_BYTES:
            raise ArchiveError("This project exceeds the 8 GB local backup limit")
        key = f"media/{len(self.files):08d}"
        self.files[key], self.paths[path] = snapshot, key
        self.total_bytes += snapshot.size
        return key

    def write(self, destination: Path, content: dict, *, progress: Callable[[int, int], None] | None = None) -> None:
        """Write to a fresh path atomically. Remove partial archives on every failure."""
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            raise ArchiveError("The backup destination already exists")
        if shutil.disk_usage(destination.parent).free < self.total_bytes + MAX_MANIFEST_BYTES + 128 * 1024**2:
            raise ArchiveError("Not enough free disk space to build this backup")
        handle, name = tempfile.mkstemp(prefix=".backup-", suffix=".partial", dir=destination.parent)
        os.close(handle)
        temporary = Path(name)
        copied = 0
        descriptors = {}
        try:
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
                for key, snapshot in self.files.items():
                    descriptor = os.open(snapshot.path, os.O_RDONLY | os.O_NOFOLLOW)
                    with os.fdopen(descriptor, "rb") as source:
                        if not snapshot.matches(os.fstat(source.fileno())):
                            raise ArchiveError("Project media changed during backup. Wait for edits to finish and retry.")
                        digest = hashlib.sha256()
                        remaining = snapshot.size
                        with archive.open(key, "w", force_zip64=True) as output:
                            while remaining:
                                chunk = source.read(min(CHUNK_BYTES, remaining))
                                if not chunk:
                                    raise ArchiveError("Project media changed during backup. Please retry.")
                                output.write(chunk)
                                digest.update(chunk)
                                remaining -= len(chunk)
                                copied += len(chunk)
                                if progress:
                                    progress(copied, self.total_bytes)
                            if source.read(1) or not snapshot.matches(os.fstat(source.fileno())):
                                raise ArchiveError("Project media changed during backup. Please retry.")
                        # A rename while reading must not silently package an old
                        # render with a newer database snapshot.
                        if FileSnapshot.read(snapshot.path) != snapshot:
                            raise ArchiveError("Project media changed during backup. Please retry.")
                        descriptors[key] = {"bytes": snapshot.size, "sha256": digest.hexdigest()}
                manifest = json.dumps({"format": "contentsuite-backup", "version": 1,
                                       "content": content, "files": descriptors},
                                      ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
                if len(manifest) > MAX_MANIFEST_BYTES:
                    raise ArchiveError("Project metadata exceeds the backup limit")
                archive.writestr("manifest.json", manifest)
            if temporary.stat().st_size > MAX_ARCHIVE_BYTES + MAX_MANIFEST_BYTES + MAX_FILES * 512:
                raise ArchiveError("This project exceeds the local backup limit")
            # link does not overwrite another process's destination.
            os.link(temporary, destination)
        except OSError:
            raise ArchiveError("Could not write the backup. Check that media exists and disk space is available.") from None
        finally:
            temporary.unlink(missing_ok=True)


def _invalid_constant(_value):
    raise ValueError("Non-finite number")


def read_manifest(archive: zipfile.ZipFile) -> dict:
    entries = archive.infolist()
    names = [entry.filename for entry in entries]
    if len(entries) > MAX_FILES + 1 or len(names) != len(set(names)) or "manifest.json" not in names:
        raise ArchiveError("The backup has duplicate, missing, or too many entries")
    for entry in entries:
        mode = (entry.external_attr >> 16) & 0o170000
        if (entry.filename != "manifest.json" and not MEDIA_KEY.fullmatch(entry.filename)) or mode not in {0, stat.S_IFREG}:
            raise ArchiveError("The backup contains an unsupported file entry")
        if entry.flag_bits & 1 or entry.compress_type != zipfile.ZIP_STORED:
            raise ArchiveError("Use an unmodified ContentSuite backup ZIP")
    info = archive.getinfo("manifest.json")
    if info.file_size > MAX_MANIFEST_BYTES:
        raise ArchiveError("The backup manifest is too large")
    try:
        manifest = json.loads(archive.read(info), parse_constant=_invalid_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise ArchiveError("The backup manifest is invalid") from None
    if (not isinstance(manifest, dict) or set(manifest) != {"format", "version", "content", "files"}
            or manifest["format"] != "contentsuite-backup" or type(manifest["version"]) is not int
            or manifest["version"] != 1 or not isinstance(manifest["content"], dict)
            or not isinstance(manifest["files"], dict)):
        raise ArchiveError("This is not a supported ContentSuite backup")
    files = manifest["files"]
    if set(files) != set(names) - {"manifest.json"}:
        raise ArchiveError("The backup file list does not match its contents")
    total = 0
    for key, metadata in files.items():
        if (not isinstance(metadata, dict) or set(metadata) != {"bytes", "sha256"}
                or type(metadata["bytes"]) is not int or metadata["bytes"] < 0
                or not isinstance(metadata["sha256"], str) or not DIGEST.fullmatch(metadata["sha256"])
                or archive.getinfo(key).file_size != metadata["bytes"]):
            raise ArchiveError("The backup contains invalid file metadata")
        total += metadata["bytes"]
    if total > MAX_ARCHIVE_BYTES:
        raise ArchiveError("The backup exceeds the 8 GB local restore limit")
    return manifest


def unpack_archive(source: Path, directory: Path, validate: Callable[[dict, set[str]], object]) -> object:
    """Validate the complete manifest before writing only verified media to staging.

    The caller owns a fresh temporary directory and removes it on failure. No
    archive filename is used as an arbitrary filesystem destination.
    """
    if source.stat().st_size > MAX_ARCHIVE_BYTES + MAX_MANIFEST_BYTES + MAX_FILES * 512:
        raise ArchiveError("The backup exceeds the 8 GB local restore limit")
    try:
        with zipfile.ZipFile(source) as archive:
            manifest = read_manifest(archive)
            result = validate(manifest["content"], set(manifest["files"]))
            total = sum(item["bytes"] for item in manifest["files"].values())
            if shutil.disk_usage(directory).free < total + 128 * 1024**2:
                raise ArchiveError("Not enough free disk space to restore this backup")
            target = directory / "media"
            target.mkdir(exist_ok=False)
            for key, metadata in manifest["files"].items():
                digest = hashlib.sha256()
                remaining = metadata["bytes"]
                with archive.open(key) as original, (target / key.split("/")[1]).open("xb") as output:
                    while remaining:
                        chunk = original.read(min(CHUNK_BYTES, remaining))
                        if not chunk:
                            raise ArchiveError("The backup contains an incomplete file")
                        output.write(chunk)
                        digest.update(chunk)
                        remaining -= len(chunk)
                    if original.read(1) or digest.hexdigest() != metadata["sha256"]:
                        raise ArchiveError("The backup contains a damaged file; nothing has been restored")
            return result
    except (zipfile.BadZipFile, NotImplementedError, EOFError):
        raise ArchiveError("The backup ZIP is damaged or unsupported") from None

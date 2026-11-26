"""Persisted project speech settings and isolated transcription working files."""

import copy
import errno
import fcntl
import functools
import hashlib
import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .config import get_config, scoped_config
from .speech_languages import SPEECH_LANGUAGES, validate_speech_language


def resolve_project_speech(channel: dict, config) -> str | None:
    choice = validate_speech_language(channel.get("speech_language", "workspace"))
    if not config.local_only or config.transcription_provider != "whisper":
        if choice != "workspace":
            raise ValueError("Project speech languages require local Whisper transcription")
        return None
    resolved = config.transcription_language if choice == "workspace" else choice
    resolved = (resolved or "").lower().replace("-", "_").split("_")[0]
    if resolved == "auto":
        resolved = ""
    if resolved and resolved not in SPEECH_LANGUAGES:
        raise ValueError("The workspace speech language is not supported by Whisper")
    _validate_model_language(config, resolved)
    return resolved


def _validate_model_language(config, language):
    if config.whisper_model.endswith(".en") and language not in {"", "en"}:
        raise ValueError("The selected Whisper model recognizes English only. Choose a multilingual model for this speech language.")


@contextmanager
def task_speech_scope(config, task: dict):
    language = task.get("transcription_language")
    if not isinstance(language, str):
        yield config
        return
    # A queued local project must never silently move to a paid provider.
    if not config.local_only or config.transcription_provider != "whisper":
        raise ValueError("This project generation requires local Whisper transcription")
    if language and language not in SPEECH_LANGUAGES:
        raise ValueError("This generation has an unsupported speech language")
    _validate_model_language(config, language)
    resolved = copy.copy(config)
    resolved.transcription_language = language
    resolved.project_speech_snapshot = True
    with scoped_config(resolved):
        yield resolved


def with_task_speech(method):
    """Keep original-source edits on the language captured by their generation."""
    @functools.wraps(method)
    async def wrapped(self, task_id, *args, **kwargs):
        task = await self.task_repo.get_task_by_id(self.db, task_id) or {}
        with task_speech_scope(self.config, task) as config:
            service = copy.copy(self)
            service.config = config
            return await method(service, task_id, *args, **kwargs)
    return wrapped


def speech_cache_identity(config) -> str:
    if not getattr(config, "project_speech_snapshot", False):
        return ""
    return f"|project-speech-v1|{config.transcription_provider}|{config.whisper_model}|{config.transcription_language}"


def is_speech_source(path: Path | None) -> bool:
    return path is not None and Path(path).resolve().parent.parent == Path(get_config().temp_dir).resolve() / "speech-sources"


def isolate_speech_source(path: Path) -> Path:
    """Do not write project ASR sidecars beside a shared recording.

    A hard link shares unchanged video bytes, while normalization replaces only
    this working name atomically. Cross-filesystem imports use a bounded copy.
    Different language/model choices always receive different sidecar locations.
    """
    from .directed_source import is_directed_source
    from .youtube_source import load_time_map, save_time_map

    config = get_config()
    identity = speech_cache_identity(config)
    path = Path(path)
    from .project_backup import restored_source
    if not identity or is_speech_source(path) or is_directed_source(path) or restored_source({"restored_source": str(path)}):
        return path
    source = path.resolve(strict=True)
    stat = source.stat()
    fingerprint = hashlib.sha256(f"{source}|{stat.st_size}|{stat.st_mtime_ns}{identity}".encode()).hexdigest()
    directory = Path(config.temp_dir) / "speech-sources" / fingerprint
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"source{source.suffix}"
    with (directory / ".prepare.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if target.is_file():
            return target
        # Copy only the time mapping, never a transcript from another language.
        timeline = load_time_map(source)
        if timeline is not None:
            save_time_map(target, timeline)
        try:
            os.link(source, target)
        except OSError as exc:
            if exc.errno != errno.EXDEV:
                raise
            if shutil.disk_usage(directory).free < stat.st_size + 32 * 1024 * 1024:
                raise ValueError("Not enough disk space to prepare this recording's speech language") from None
            handle, name = tempfile.mkstemp(prefix=".copy-", dir=directory)
            temporary = Path(name)
            try:
                with os.fdopen(handle, "wb") as output, source.open("rb") as original:
                    shutil.copyfileobj(original, output, length=1024 * 1024)
                os.replace(temporary, target)
            finally:
                temporary.unlink(missing_ok=True)
    return target

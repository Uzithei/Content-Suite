"""Portable project snapshots and restoration into fresh, owner-scoped records."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import Field, JsonValue, field_validator, model_validator
from sqlalchemy import text

from .config import get_config
from .creator_projects import DocumentModel, Identifier, ProjectDocument, Recording
from .editor_document import BRollFootage, EditDocument, editor_dir
from .editor_state import editor_key
from .project_archive import ArchiveError, ArchiveFiles, FileSnapshot
from .repositories import creator_project_repository as projects

Blob = Annotated[str, Field(pattern=r"^media/[0-9]{8}$")]
SIDE_SUFFIXES = (".source_map.json", ".transcript_cache.json", ".timeline.json")
TASK_FIELDS = frozenset({"font_family", "font_size", "font_color", "caption_template", "include_broll", "processing_mode", "source_duration_seconds", "workflow", "workflow_options", "workflow_plan"})
CLIP_FIELDS = frozenset({"start_time", "end_time", "duration", "text", "relevance_score", "reasoning", "clip_order", "virality_score", "hook_score", "engagement_score", "value_score", "shareability_score", "hook_type", "hook_title", "workflow_role", "part_number", "workflow_meta"})
SOURCE_SETTINGS = frozenset({"clip_length", "output_format", "add_subtitles", "cut_long_pauses", "pause_threshold_ms", "remove_filler_words", "filtered_words", "transcription_language", "chapters"})
ASSET_FIELDS = frozenset({"status", "width", "height", "fps", "duration", "hasAudio", "waveform", "expectedDuration", "hasLayout", "landscapeRecommended"})
CHECKPOINT_FIELDS = frozenset({"transcript", "transcript_data", "analysis", "candidates", "segments", "workflow_final", "review", "review_approved", "review_cuts", "completed_positions"})


def _only(values, keys):
    return {key: value for key, value in values.items() if key in keys}


def _no_paths(value):
    """Sidecars contain timing/layout data, never authority to read another file."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"path", "file_path", "video_path", "review_media", "directory", "local_path"}:
                raise ValueError("Portable metadata cannot contain filesystem references")
            _no_paths(item)
    elif isinstance(value, list):
        for item in value:
            _no_paths(item)
    return value


class BackupMedia(DocumentModel):
    file: Blob
    extension: Literal[".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".m4a", ".mp3", ".wav", ".aac", ".ogg", ".flac"]
    sidecars: dict[Literal[".source_map.json", ".transcript_cache.json", ".timeline.json"], dict[str, JsonValue]] = Field(default_factory=dict)

    @field_validator("sidecars")
    @classmethod
    def no_paths(cls, value):
        return _no_paths(value)


class BackupUpload(DocumentModel):
    reference: str = Field(pattern=r"^upload://[^/\\]{1,255}$")
    media: BackupMedia


class BackupExport(DocumentModel):
    id: Identifier
    file: Blob
    document: EditDocument


class BackupSession(DocumentModel):
    asset: dict[str, JsonValue]
    draft: EditDocument
    original: EditDocument
    revision: int = Field(ge=0)
    clean: Blob
    layout: Blob | None = None
    thumbnails: Blob
    music: dict[Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")], Blob] = Field(default_factory=dict, max_length=100)
    exports: list[BackupExport] = Field(default_factory=list, max_length=1000)
    draft_backup: dict[str, JsonValue] | None = None

    @model_validator(mode="after")
    def consistent(self):
        if set(self.asset) - ASSET_FIELDS or self.asset.get("status") != "ready":
            raise ValueError("Only prepared editor assets can be restored")
        duration = self.asset.get("duration")
        if not isinstance(duration, (float, int)) or isinstance(duration, bool) or not 0 < duration <= 7200:
            raise ValueError("Invalid editor duration")
        if any(type(self.asset.get(key)) is not int or not 0 < self.asset[key] <= 8192 for key in ("width", "height")):
            raise ValueError("Invalid editor dimensions")
        if type(self.asset.get("hasAudio")) is not bool:
            raise ValueError("Invalid editor audio metadata")
        if bool(self.asset.get("hasLayout")) != bool(self.layout):
            raise ValueError("Editor layout media is missing")
        documents = [self.draft, self.original, *(item.document for item in self.exports)]
        if self.draft_backup:
            if set(self.draft_backup) - {"document", "revision", "duration", "savedAt"}:
                raise ValueError("Invalid retained editor draft")
            documents.append(EditDocument.model_validate(self.draft_backup.get("document")))
        for document in documents:
            # Retained rebuild drafts can describe the previous media duration.
            if document is not documents[-1] or not self.draft_backup:
                document.validate_duration(float(duration))
            if document.music and document.music.track not in self.music:
                raise ValueError("An editor music track is missing")
        if len({item.id for item in self.exports}) != len(self.exports):
            raise ValueError("Duplicate editor exports")
        return self


class BackupClip(DocumentModel):
    id: Identifier
    attributes: dict[str, JsonValue]
    media: BackupMedia
    session: BackupSession | None = None

    @field_validator("attributes")
    @classmethod
    def known_attributes(cls, value):
        if set(value) - CLIP_FIELDS or not {"start_time", "end_time", "duration", "relevance_score", "clip_order"} <= set(value):
            raise ValueError("Invalid clip attributes")
        if type(value["duration"]) not in {int, float} or not 0 < value["duration"] <= 7200:
            raise ValueError("Invalid clip duration")
        if type(value["clip_order"]) is not int or not 0 <= value["clip_order"] <= 10000:
            raise ValueError("Invalid clip order")
        if type(value["relevance_score"]) not in {int, float}:
            raise ValueError("Invalid clip score")
        from .youtube_source import parse_clock
        for key in ("start_time", "end_time"):
            if not isinstance(value[key], str) or len(value[key]) > 20 or parse_clock(value[key]) is None:
                raise ValueError("Invalid clip timestamp")
        for key, limit in {"hook_title": 200, "hook_type": 50, "workflow_role": 20}.items():
            if value.get(key) is not None and (not isinstance(value[key], str) or len(value[key]) > limit):
                raise ValueError("Invalid clip metadata")
        return _no_paths(value)


class BackupGeneration(DocumentModel):
    id: Identifier
    status: Literal["completed", "error", "cancelled"]
    source: Recording
    source_type: Literal["youtube", "video_url", "twitch", "kick"]
    attributes: dict[str, JsonValue]
    settings: dict[str, JsonValue] = Field(default_factory=dict)
    clips: list[BackupClip] = Field(default_factory=list, max_length=1000)
    working_media: BackupMedia | None = None
    checkpoint: dict[str, JsonValue] = Field(default_factory=dict)
    review_media: BackupMedia | None = None

    @model_validator(mode="after")
    def known_attributes(self):
        if set(self.attributes) - TASK_FIELDS or set(self.settings) - SOURCE_SETTINGS or set(self.checkpoint) - CHECKPOINT_FIELDS:
            raise ValueError("Invalid generation attributes")
        _no_paths(self.attributes); _no_paths(self.settings); _no_paths(self.checkpoint)
        for key, choices in {"processing_mode": {"fast", "balanced", "quality"}, "workflow": {"highlights", "series", "topic", "recap", "trailer"}}.items():
            if key in self.attributes and (not isinstance(self.attributes[key], str) or self.attributes[key] not in choices):
                raise ValueError("Invalid generation mode")
        if self.settings.get("transcription_language") is not None:
            from .speech_languages import SPEECH_LANGUAGES
            if not isinstance(self.settings["transcription_language"], str) or self.settings["transcription_language"] not in {*SPEECH_LANGUAGES, ""}:
                raise ValueError("Invalid saved speech language")
        if self.checkpoint.get("review") and self.review_media is None:
            raise ValueError("Reviewed moments need their analysed media")
        chapters = self.settings.get("chapters")
        if chapters is not None:
            if not isinstance(chapters, list) or len(chapters) > 1000:
                raise ValueError("Invalid chapter list")
            previous = -1
            for chapter in chapters:
                if (not isinstance(chapter, dict) or set(chapter) != {"start", "title"}
                        or type(chapter["start"]) not in {int, float}
                        or not previous < chapter["start"] <= 7200 or chapter["start"] < 0
                        or not isinstance(chapter["title"], str) or not 0 < len(chapter["title"]) <= 255):
                    raise ValueError("Invalid chapter timestamp or title")
                previous = chapter["start"]
        return self


class BackupFootage(DocumentModel):
    footage: BRollFootage
    file: Blob


class ProjectBackup(DocumentModel):
    project: ProjectDocument
    uploads: list[BackupUpload] = Field(default_factory=list, max_length=1250)
    generations: list[BackupGeneration] = Field(default_factory=list, max_length=1000)
    footage: list[BackupFootage] = Field(default_factory=list, max_length=1000)

    @model_validator(mode="after")
    def references(self):
        tasks = {task.id: task for task in self.generations}
        if len(tasks) != len(self.generations) or set(tasks) != set(self.project.task_ids):
            raise ValueError("The backup is missing a project generation")
        clips = {clip.id: (task.id, clip) for task in self.generations for clip in task.clips}
        if len(clips) != sum(len(task.clips) for task in self.generations):
            raise ValueError("Duplicate backup clip identifiers")
        exports = {export.id: clip.id for _, clip in clips.values() if clip.session for export in clip.session.exports}
        if len(exports) != sum(len(clip.session.exports) for _, clip in clips.values() if clip.session):
            raise ValueError("Duplicate backup export identifiers")
        uploads = {upload.reference for upload in self.uploads}
        if len(uploads) != len(self.uploads):
            raise ValueError("Duplicate original recordings")
        for source in [*self.project.sources, *(task.source for task in self.generations)]:
            reference = "upload://" + source.url.removeprefix("/uploads/") if source.url.startswith("/uploads/") else source.url
            if reference.startswith("upload://") and reference not in uploads:
                raise ValueError("A local recording is missing from the backup")
        for post in self.project.publications:
            if post.clip_id and (post.clip_id not in clips or clips[post.clip_id][0] != post.task_id):
                raise ValueError("A publication references a missing clip")
            if post.export_id and exports.get(post.export_id) != post.clip_id:
                raise ValueError("A publication references a missing export")
        for sequence in self.project.assemblies:
            for entry in sequence.entries:
                if entry.clip_id not in clips or (entry.export_id and exports.get(entry.export_id) != entry.clip_id):
                    raise ValueError("An assembly references a missing version")
        for task in self.generations:
            if task.source_type != "video_url" and not task.working_media and any(clip.session is None for clip in task.clips):
                raise ValueError("A clip is missing its offline editor source")
        return self


def validate_backup(content: dict, files: set[str]) -> ProjectBackup:
    backup = ProjectBackup.model_validate(content)
    referenced = set()
    # Only structured asset references, not arbitrary user notes, name files.
    for upload in backup.uploads: referenced.add(upload.media.file)
    for task in backup.generations:
        for media in (task.working_media, task.review_media):
            if media: referenced.add(media.file)
        for clip in task.clips:
            referenced.add(clip.media.file)
            if clip.session:
                session = clip.session
                referenced.update([session.clean, session.thumbnails, *session.music.values(), *(export.file for export in session.exports)])
                if session.layout: referenced.add(session.layout)
    referenced.update(item.file for item in backup.footage)
    if referenced != files:
        raise ArchiveError("The backup contains missing or unreferenced media")
    required_footage = set()
    for task in backup.generations:
        for clip in task.clips:
            if clip.session:
                session = clip.session
                docs = [session.draft, session.original, *(export.document for export in session.exports)]
                if session.draft_backup: docs.append(EditDocument.model_validate(session.draft_backup["document"]))
                required_footage.update(overlay.footage.key for document in docs for overlay in document.broll)
    if required_footage != {item.footage.key for item in backup.footage}:
        raise ArchiveError("The backup is missing editor stock footage")
    return backup


class SnapshotFiles(ArchiveFiles):
    def __init__(self, config):
        super().__init__()
        self.roots = [Path(config.temp_dir).resolve(), Path(config.output_dir).resolve()]

    def add(self, path: Path) -> str:
        path = Path(path)
        resolved = path.resolve()
        if path.is_symlink() or not any(resolved.is_relative_to(root) for root in self.roots):
            raise ArchiveError("A project file is outside this workspace's managed media")
        return super().add(path)

    def freeze(self, directory: Path):
        """Hold immutable inode references before releasing database read locks."""
        import errno
        directory.mkdir(parents=True, exist_ok=False)
        for key, snapshot in self.files.items():
            if FileSnapshot.read(snapshot.path) != snapshot:
                raise ArchiveError("Project media changed while taking the snapshot; retry the backup")
            target = directory / key.split("/")[1]
            try:
                os.link(snapshot.path, target, follow_symlinks=False)
            except OSError as exc:
                if exc.errno != errno.EXDEV: raise
                shutil.copyfile(snapshot.path, target)
            if FileSnapshot.read(snapshot.path) != snapshot:
                raise ArchiveError("Project media changed while taking the snapshot; retry the backup")
            self.files[key] = FileSnapshot.read(target)

    def media(self, path: Path) -> BackupMedia:
        path = Path(path)
        key = self.add(path)
        sidecars = {}
        for suffix in SIDE_SUFFIXES:
            candidate = path.with_suffix(suffix)
            if candidate.exists():
                if candidate.is_symlink() or candidate.stat().st_size > 8 * 1024**2:
                    raise ArchiveError("A media timing file is invalid or too large")
                sidecars[suffix] = json.loads(candidate.read_text())
        return BackupMedia(file=key, extension=path.suffix.lower(), sidecars=sidecars)


async def snapshot_project(db, owner: str, project_id: str) -> tuple[ProjectBackup, SnapshotFiles]:
    """Read one consistent DB snapshot; never download missing media for a backup."""
    from .project_sources import owned_recording_path
    from .services.task_service import TaskService
    from .task_speech import task_speech_scope
    from .workflows.contracts import WorkflowOptions, WorkflowSpec
    config = get_config()
    if not config.local_only or config.media_storage != "local":
        raise ArchiveError("Project backups require the local workspace")
    # Call with a fresh session. File copying happens after this transaction closes.
    await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
    project = await projects.get_project(db, owner, project_id)
    if project.get("warnings"):
        raise ArchiveError("Resolve the project's missing media references before backing up")
    document = ProjectDocument.model_validate(project["document"])
    files = SnapshotFiles(config)
    task_rows = (await db.execute(text("""SELECT t.*, s.title AS source_title, s.url AS source_url, s.type AS source_type
        FROM tasks t JOIN sources s ON s.id = t.source_id WHERE t.user_id = :owner AND t.id = ANY(:ids) FOR SHARE OF t NOWAIT"""), {"owner": owner, "ids": document.task_ids})).mappings().all()
    if any(row["status"] not in {"completed", "error", "cancelled"} for row in task_rows):
        raise ArchiveError("Wait for project generations to finish before creating a backup")
    busy = (await db.execute(text("""SELECT count(*) FROM editor_sessions s LEFT JOIN editor_jobs j ON j.session_id = s.id
        WHERE s.task_id = ANY(:ids) AND (s.asset->>'status' = 'preparing' OR j.status IN ('queued', 'rendering'))"""), {"ids": document.task_ids})).scalar_one()
    if busy:
        raise ArchiveError("Wait for editor preparation and exports to finish before backing up")
    uploads = {}
    for url in [*(source.url for source in document.sources), *(row["source_url"] for row in task_rows)]:
        reference = "upload://" + url.removeprefix("/uploads/") if url.startswith("/uploads/") else url
        if reference.startswith("upload://") and reference not in uploads:
            uploads[reference] = BackupUpload(reference=reference, media=files.media(await owned_recording_path(db, owner, reference)))
    generations, footage = [], {}
    for row in task_rows:
        metadata = row["source_metadata"] or {}
        task = BackupGeneration(id=row["id"], status=row["status"], source_type=row["source_type"],
            source=Recording(id=row["source_id"], title=row["source_title"], url=row["source_url"]),
            attributes=_only(dict(row), TASK_FIELDS), settings=_only(metadata, SOURCE_SETTINGS))
        source = metadata.get("restored_source")
        if not source:
            spec = WorkflowSpec(row["workflow"], WorkflowOptions.from_json(row["workflow_options"]), metadata.get("clip_length") or "auto")
            with task_speech_scope(config, {"transcription_language": metadata.get("transcription_language")}):
                key = TaskService._build_cache_key(row["source_url"], row["source_type"], row["processing_mode"])
                key = TaskService._build_moment_cache_key(key, spec, get_config())
            source = (await db.execute(text("SELECT video_path FROM processing_cache WHERE cache_key = :key"), {"key": key})).scalar_one_or_none()
        if source and Path(source).is_file(): task.working_media = files.media(Path(source))
        checkpoint = (await db.execute(text("SELECT payload FROM task_processing_checkpoints WHERE task_id = :task"), {"task": row["id"]})).scalar_one_or_none() or {}
        task.checkpoint = _only(checkpoint, CHECKPOINT_FIELDS)
        if checkpoint.get("review_media"):
            task.review_media = files.media(Path(checkpoint["review_media"]))
        clips = (await db.execute(text("SELECT * FROM generated_clips WHERE task_id = :task ORDER BY clip_order"), {"task": row["id"]})).mappings().all()
        for clip in clips:
            item = BackupClip(id=clip["id"], attributes=_only(dict(clip), CLIP_FIELDS), media=files.media(Path(clip["file_path"])))
            session = (await db.execute(text("SELECT * FROM editor_sessions WHERE task_id = :task AND clip_id = :clip AND filename = :filename FOR SHARE NOWAIT"), {"task": row["id"], "clip": clip["id"], "filename": clip["filename"]})).mappings().first()
            if session and session["draft"]:
                if session["asset"].get("status") != "ready":
                    raise ArchiveError("An editor draft needs its media prepared before it can be backed up")
                directory = editor_dir(config.temp_dir, row["id"], clip["id"], clip["filename"])
                exports = (await db.execute(text("SELECT id, request FROM editor_jobs WHERE session_id = :session AND kind = 'export' AND status = 'completed' ORDER BY created_at"), {"session": session["id"]})).mappings().all()
                docs = [session["draft"], session["original"], *(export["request"]["document"] for export in exports)]
                if session.get("draft_backup"): docs.append(session["draft_backup"]["document"])
                music = {}
                for raw in docs:
                    edit = EditDocument.model_validate(raw)
                    if edit.music:
                        from .editor_music import music_path
                        music[edit.music.track] = files.add(music_path(directory, edit.music.track))
                    for overlay in edit.broll:
                        from .broll import broll_file_path
                        stock = overlay.footage
                        footage[stock.key] = BackupFootage(footage=stock, file=files.add(broll_file_path({"pexels_id": stock.id, "width": stock.width, "height": stock.height})))
                item.session = BackupSession(asset=_only(session["asset"], ASSET_FIELDS), draft=session["draft"], original=session["original"], revision=session["draft_revision"],
                    clean=files.add(directory / "clean.mp4"), thumbnails=files.add(directory / "thumbnails.jpg"),
                    layout=files.add(directory / "layout.mp4") if session["asset"].get("hasLayout") else None,
                    music=music, draft_backup=session.get("draft_backup"),
                    exports=[BackupExport(id=export["id"], document=export["request"]["document"], file=files.add(directory / f"export-{export['id']}.mp4")) for export in exports])
            elif not task.working_media and row["source_type"] != "video_url":
                raise ArchiveError("A clip has no offline editor source. Prepare it in the editor before backing up.")
            task.clips.append(item)
        generations.append(task)
    backup = ProjectBackup(project=document, uploads=list(uploads.values()), generations=generations, footage=list(footage.values()))
    # Validate mutations made while assembling nested objects as well.
    backup = validate_backup(backup.model_dump(mode="json"), set(files.files))
    return backup, files


def restored_source(task: dict) -> Path | None:
    """Only server-created restore locations can act as an offline source."""
    value = task.get("restored_source")
    if not isinstance(value, str): return None
    path = Path(value)
    root = Path(get_config().temp_dir).resolve() / "project-restores"
    from .directed_source import is_directed_source
    if path.is_symlink() or not (path.resolve().is_relative_to(root) or is_directed_source(path)) or not path.is_file():
        return None
    return path


def _probe(path: Path, extension: str, *, video: bool = False) -> dict:
    import subprocess
    formats = {".mp4": "mov", ".mov": "mov", ".m4a": "mov", ".m4v": "mov", ".mkv": "matroska", ".webm": "matroska", ".avi": "avi", ".mp3": "mp3", ".wav": "wav", ".aac": "aac", ".ogg": "ogg", ".flac": "flac"}
    try:
        result = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-f", formats[extension],
            "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", str(path)], capture_output=True, text=True, check=True, timeout=20)
        data = json.loads(result.stdout)
        duration = float(data["format"]["duration"])
        if not 0 < duration <= 604800 or not data.get("streams"):
            raise ValueError()
        if video and not any(stream.get("codec_type") == "video" for stream in data["streams"]):
            raise ValueError()
        return {"duration": duration, "streams": data["streams"]}
    except (subprocess.SubprocessError, ValueError, KeyError):
        raise ArchiveError("A backup media file is damaged or has an unsupported format") from None


def validate_media(backup: ProjectBackup, stage: Path) -> None:
    """Probe without network protocols before any database records are created."""
    from PIL import Image
    import wave
    inspected = {}
    def probe(key, extension, video=False):
        identity = (key, extension, video)
        if identity not in inspected:
            inspected[identity] = _probe(stage / key, extension, video=video)
        return inspected[identity]
    for upload in backup.uploads: probe(upload.media.file, upload.media.extension, True)
    for task in backup.generations:
        for media in (task.working_media, task.review_media):
            if media: probe(media.file, media.extension)
        for clip in task.clips:
            probe(clip.media.file, clip.media.extension, True)
            if not clip.session: continue
            session = clip.session
            actual = probe(session.clean, ".mp4", True)
            video = next(stream for stream in actual["streams"] if stream["codec_type"] == "video")
            if (abs(actual["duration"] - float(session.asset["duration"])) > .25
                    or video["width"] != session.asset.get("width") or video["height"] != session.asset.get("height")):
                raise ArchiveError("An editor's media does not match its saved draft")
            if session.layout and abs(probe(session.layout, ".mp4", True)["duration"] - actual["duration"]) > .25:
                raise ArchiveError("An editor layout does not match its source")
            for export in session.exports: probe(export.file, ".mp4", True)
            try:
                with Image.open(stage / session.thumbnails) as image:
                    if image.format != "JPEG" or image.width * image.height > 20_000_000:
                        raise ArchiveError("An editor thumbnail sheet is invalid")
                    image.verify()
            except (OSError, Image.DecompressionBombError):
                raise ArchiveError("An editor thumbnail sheet is damaged") from None
            music_durations = {}
            for track, key in session.music.items():
                with (stage / key).open("rb") as handle:
                    if hashlib.file_digest(handle, "sha256").hexdigest() != track:
                        raise ArchiveError("A music track does not match its saved identity")
                try:
                    with wave.open(str(stage / key), "rb") as audio:
                        if audio.getnchannels() != 2 or audio.getframerate() != 48000 or audio.getsampwidth() != 2 or not 0 < audio.getnframes() <= 600 * 48000:
                            raise ArchiveError("A music track has an unsupported format")
                        music_durations[track] = audio.getnframes() / audio.getframerate()
                except (wave.Error, EOFError):
                    raise ArchiveError("A music track is damaged") from None
            documents = [session.draft, session.original, *(item.document for item in session.exports)]
            if session.draft_backup:
                documents.append(EditDocument.model_validate(session.draft_backup["document"]))
            for document in documents:
                if document.music and abs(document.music.duration - music_durations[document.music.track]) > .05:
                    raise ArchiveError("A music track does not match its saved duration")
    for footage in backup.footage: probe(footage.file, ".mp4", True)


def _install(stage: Path, key: str, destination: Path, created: list[Path]):
    destination.parent.mkdir(parents=True, exist_ok=True)
    os.link(stage / key, destination)
    created.append(destination)


def _install_media(stage: Path, media: BackupMedia, destination: Path, created: list[Path]):
    _install(stage, media.file, destination, created)
    for suffix, data in media.sidecars.items():
        path = destination.with_suffix(suffix)
        with path.open("x") as output:
            json.dump(data, output, allow_nan=False)
        created.append(path)


async def _insert(db, table: str, values: dict, json_columns=()):
    # All identifiers come from constants or schema-checked attribute allowlists.
    columns = list(values)
    parameters = {key: json.dumps(value, allow_nan=False) if key in json_columns and value is not None else value for key, value in values.items()}
    expressions = [f"CAST(:{key} AS JSONB)" if key in json_columns else f":{key}" for key in columns]
    await db.execute(text(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(expressions)})"), parameters)


async def restore_project(db, owner: str, backup: ProjectBackup, stage: Path):
    """Install new file names and rows together. Existing projects are never edited."""
    import asyncio
    from .local_volume import volume_id
    from .repositories.task_checkpoint_repository import workflow_checkpoint_key
    from .task_speech import task_speech_scope
    from .utils.async_helpers import run_in_thread

    config = get_config()
    if not config.local_only or config.media_storage != "local":
        raise ArchiveError("Project restoration requires the local workspace")
    await run_in_thread(validate_media, backup, stage)
    project_id = str(uuid4())
    root = Path(config.temp_dir) / "project-restores" / project_id
    tasks = {task.id: str(uuid4()) for task in backup.generations}
    clips = {clip.id: str(uuid4()) for task in backup.generations for clip in task.clips}
    exports = {export.id: uuid4().hex for task in backup.generations for clip in task.clips if clip.session for export in clip.session.exports}
    upload_urls, created, directories = {}, [], [root]
    commit_started = False
    try:
        for upload in backup.uploads:
            name = f"{uuid4().hex}{upload.media.extension}"
            url = f"upload://{name}"
            path = Path(config.temp_dir) / "uploads" / name
            await run_in_thread(_install_media, stage, upload.media, path, created)
            upload_urls[upload.reference] = url
            # Restored recordings get their own immutable names; they do not
            # replace or repair an existing upload with the same content hash.
            await _insert(db, "media_upload_sessions", {"id": str(uuid4()), "user_id": owner, "size": path.stat().st_size,
                "state": "completed", "video_path": url, "staging_volume": volume_id(config.temp_dir)})
        def source_url(url):
            reference = "upload://" + url.removeprefix("/uploads/") if url.startswith("/uploads/") else url
            return upload_urls.get(reference, url)
        for task in backup.generations:
            task_id, source_id = tasks[task.id], str(uuid4())
            url = source_url(task.source.url)
            metadata = copy.deepcopy(task.settings)
            metadata.update(url=url, type=task.source_type)
            if metadata.get("chapters") and task.clips:
                metadata["restored_assembly"] = True
            if task.working_media:
                path = root / "sources" / f"{task_id}{task.working_media.extension}"
                await run_in_thread(_install_media, stage, task.working_media, path, created)
                metadata["restored_source"] = str(path)
            checkpoint = copy.deepcopy(task.checkpoint)
            if task.review_media:
                directory = Path(config.temp_dir) / "directed-sources" / uuid4().hex
                directories.append(directory)
                path = directory / f"source{task.review_media.extension}"
                await run_in_thread(_install_media, stage, task.review_media, path, created)
                checkpoint["review_media"] = str(path)
                metadata["restored_source"] = str(path)
            await _insert(db, "sources", {"id": source_id, "type": task.source_type, "title": task.source.title, "url": url})
            await _insert(db, "tasks", {"id": task_id, "user_id": owner, "source_id": source_id, "status": task.status,
                "progress": 100 if task.status == "completed" else 0, "progress_message": "Restored from a project backup",
                "generated_clips_ids": [clips[clip.id] for clip in task.clips], "source_metadata": metadata, **task.attributes},
                {"source_metadata", "workflow_options", "workflow_plan"})
            if checkpoint:
                with task_speech_scope(config, {"transcription_language": metadata.get("transcription_language")}):
                    from .workflows.contracts import WorkflowOptions, WorkflowSpec
                    spec = WorkflowSpec(task.attributes.get("workflow", "highlights"), WorkflowOptions.from_json(task.attributes.get("workflow_options")), metadata.get("clip_length") or "auto")
                    key = workflow_checkpoint_key(url, task.source_type, task.attributes.get("processing_mode", "fast"), spec.clip_length, get_config(), spec)
                await _insert(db, "task_processing_checkpoints", {"task_id": task_id, "input_key": key, "payload": checkpoint}, {"payload"})
            for clip in task.clips:
                clip_id = clips[clip.id]
                path = root / "clips" / f"{clip_id}{clip.media.extension}"
                await run_in_thread(_install_media, stage, clip.media, path, created)
                await _insert(db, "generated_clips", {"id": clip_id, "task_id": task_id, "filename": path.name, "file_path": str(path), **clip.attributes}, {"workflow_meta"})
                if not clip.session: continue
                session = clip.session
                directory = editor_dir(config.temp_dir, task_id, clip_id, path.name)
                directories.append(directory)
                for name, key in [("clean.mp4", session.clean), ("thumbnails.jpg", session.thumbnails), ("layout.mp4", session.layout)]:
                    if key: await run_in_thread(_install, stage, key, directory / name, created)
                for track, key in session.music.items():
                    await run_in_thread(_install, stage, key, directory / "music" / f"{track}.wav", created)
                version = uuid4().hex
                (directory / ".media-version").write_text(version)
                if session.layout:
                    (directory / "layout.json").write_text(json.dumps({"landscapeRecommended": bool(session.asset.get("landscapeRecommended"))}))
                session_id = editor_key(task_id, clip_id, path.name)
                await _insert(db, "editor_sessions", {"id": session_id, "task_id": task_id, "clip_id": clip_id, "filename": path.name,
                    "asset": {**session.asset, "mediaVersion": version}, "draft": session.draft.model_dump(), "draft_revision": session.revision,
                    "original": session.original.model_dump(), "draft_backup": session.draft_backup}, {"asset", "draft", "original", "draft_backup"})
                for export in session.exports:
                    export_id = exports[export.id]
                    await run_in_thread(_install, stage, export.file, directory / f"export-{export_id}.mp4", created)
                    await _insert(db, "editor_jobs", {"id": export_id, "session_id": session_id, "kind": "export", "status": "completed", "progress": 100,
                        "request": {"document": export.document.model_dump()}, "result": {}}, {"request", "result"})
        for item in backup.footage:
            from .broll import broll_file_path
            footage = item.footage
            target = broll_file_path({"pexels_id": footage.id, "width": footage.width, "height": footage.height})
            if target.exists():
                def digest(path):
                    with path.open("rb") as handle: return hashlib.file_digest(handle, "sha256").hexdigest()
                if target.is_symlink() or await run_in_thread(digest, target) != await run_in_thread(digest, stage / item.file):
                    raise ArchiveError("Existing stock footage differs from this backup; it was not overwritten")
            else:
                await run_in_thread(_install, stage, item.file, target, created)
        document = backup.project.model_copy(deep=True)
        document.title = (document.title[:189] + " (restored)")[:200]
        document.task_ids = [tasks[task] for task in document.task_ids]
        for source in document.sources: source.url = source_url(source.url)
        for post in document.publications:
            if post.task_id: post.task_id = tasks[post.task_id]
            if post.clip_id: post.clip_id = clips[post.clip_id]
            if post.export_id: post.export_id = exports[post.export_id]
        for sequence in document.assemblies:
            for entry in sequence.entries:
                entry.clip_id = clips[entry.clip_id]
                if entry.export_id: entry.export_id = exports[entry.export_id]
        await projects.validate_task_access(db, owner, document)
        await _insert(db, "creator_projects", {"id": project_id, "user_id": owner, "document": document.model_dump(mode="json")}, {"document"})
        commit_started = True
        operation = asyncio.create_task(db.commit())
        try:
            await asyncio.shield(operation)
        except asyncio.CancelledError:
            while not operation.done():
                try: await asyncio.shield(operation)
                except asyncio.CancelledError: continue
            operation.result()
            raise
        return await projects.get_project(db, owner, project_id)
    except BaseException:
        await db.rollback()
        if not commit_started:
            for path in reversed(created): path.unlink(missing_ok=True)
            for directory in reversed(directories): shutil.rmtree(directory, ignore_errors=True)
        # A lost connection during COMMIT has an ambiguous outcome. Retain its
        # fresh media instead of risking records pointing at deleted files.
        raise

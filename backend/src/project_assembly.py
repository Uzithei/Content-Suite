"""Sequential, memory-bounded assembly of saved local video versions."""
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import Field
from sqlalchemy import text

from .creator_projects import DocumentModel, AssemblyEntry, ProjectDocument, Recording
from .editor_document import editor_dir, run_render
from .media.ffmpeg import ffprobe_duration
from .media.timeline import seconds_to_mmss
from .media_storage import media_work


class AssemblyRequest(DocumentModel):
    title: str = Field(min_length=1, max_length=200)
    aspect: Literal["landscape", "vertical", "square"] = "landscape"
    entries: list[AssemblyEntry] = Field(min_length=2, max_length=20)


async def assembly_inputs(db, owner, task_ids, request: AssemblyRequest):
    """Only owned project clips and immutable completed exports are admissible."""
    from .config import get_config
    entries = []
    for entry in request.entries:
        clip = (await db.execute(text("""SELECT c.* FROM generated_clips c JOIN tasks t ON t.id = c.task_id
            WHERE c.id = :clip AND t.user_id = :owner AND t.id = ANY(:tasks)"""),
            {"clip": entry.clip_id, "owner": owner, "tasks": task_ids})).mappings().first()
        if not clip:
            raise ValueError("A selected clip is missing or outside this project")
        path = Path(clip["file_path"])
        transcript = clip["text"] or ""
        if entry.export_id:
            export = (await db.execute(text("""SELECT j.request FROM editor_jobs j JOIN editor_sessions s ON s.id = j.session_id
                WHERE j.id = :export AND s.clip_id = :clip AND s.task_id = :task AND s.filename = :filename
                AND j.kind = 'export' AND j.status = 'completed'"""),
                {"export": entry.export_id, "clip": clip["id"], "task": clip["task_id"], "filename": clip["filename"]})).scalar_one_or_none()
            if export is None:
                raise ValueError("A selected export is no longer available")
            path = editor_dir(get_config().temp_dir, clip["task_id"], clip["id"], clip["filename"]) / f"export-{entry.export_id}.mp4"
            from .editor_document import EditDocument, mapped_words
            transcript = " ".join(word["text"] for word in mapped_words(EditDocument.model_validate(export["document"])))
        if path.is_symlink() or not path.is_file():
            raise ValueError("A selected video is not available on this computer")
        entries.append({**entry.model_dump(), "task_id": clip["task_id"], "filename": clip["filename"], "path": str(path), "text": transcript})
    return entries


def render_assembly(entries: list[dict], aspect: str, directory: Path, job_id: str, *, should_cancel=lambda: False, on_progress=lambda value: None):
    width, height = {"landscape": (1920, 1080), "vertical": (1080, 1920), "square": (1080, 1080)}[aspect]
    durations = [ffprobe_duration(Path(entry["path"])) for entry in entries]
    if any(duration <= 0 or not math.isfinite(duration) for duration in durations) or sum(durations) > 7200:
        raise ValueError("Choose playable clips totalling at most two hours")
    # Normalize one input at a time; twenty simultaneous decoders are costly on a laptop.
    estimated = sum(Path(entry["path"]).stat().st_size for entry in entries) * 3 + int(sum(durations) * 2_000_000)
    if shutil.disk_usage(directory).free < estimated:
        raise ValueError("Free more disk space before assembling this video")
    chapters, cursor = [], 0.0
    for index, (entry, duration) in enumerate(zip(entries, durations)):
        probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", entry["path"]], capture_output=True, text=True, check=True, timeout=30)
        command = ["ffmpeg", "-nostdin", "-y", "-i", entry["path"]]
        has_audio = bool(probe.stdout.strip())
        if not has_audio:
            command += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        command += ["-map", "0:v:0", "-map", "0:a:0" if has_audio else "1:a:0", "-t", str(duration),
            "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p",
            "-af", "aresample=48000,apad", "-ac", "2", "-c:v", "libx264", "-threads", "2", "-preset", "fast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(directory / f"part-{index}.mp4")]
        run_render(command, directory, job_id, duration, should_cancel=should_cancel,
                   on_progress=lambda value, index=index: on_progress(int((index + value / 100) / len(entries) * 90)))
        chapters.append({"start": round(cursor, 3), "title": entry["title"]})
        cursor += ffprobe_duration(directory / f"part-{index}.mp4")
    manifest = directory / "parts.txt"
    manifest.write_text("\n".join(f"file 'part-{index}.mp4'" for index in range(len(entries))))
    output = directory / "assembly.mp4"
    run_render(["ffmpeg", "-nostdin", "-y", "-f", "concat", "-safe", "1", "-i", str(manifest), "-c", "copy", "-movflags", "+faststart", str(output)], directory, job_id, cursor, should_cancel=should_cancel, on_progress=lambda value: on_progress(90 + value // 10))
    return output, chapters, ffprobe_duration(output)


def file_digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


@media_work
async def assemble_project(ctx, task_id: str, clip_id: str, filename: str, job_id: str):
    from .config import get_config
    from .database import AsyncSessionLocal
    from .editor_state import get_store
    from .media.upload_ingest import local_upload_path
    from .repositories.creator_project_repository import get_project
    from .repositories.upload_repository import claim_stored_upload
    from .services.editor_service import claim_job, tracked_render, release_job
    from .utils.async_helpers import run_in_thread
    import asyncio
    import logging
    cfg = get_config(); store = get_store()
    job = await claim_job(task_id, clip_id, filename, job_id)
    if job is None:
        return
    new_task = str(uuid5(NAMESPACE_URL, f"assembly-task:{job_id}"))
    new_clip = str(uuid5(NAMESPACE_URL, f"assembly-clip:{job_id}"))
    new_source = str(uuid5(NAMESPACE_URL, f"assembly-source:{job_id}"))
    try:
        if not cfg.local_only or cfg.media_storage != "local":
            raise ValueError("Assembly requires local media storage")
        request = job["request"]
        spec = AssemblyRequest.model_validate(request["assembly"])
        async with AsyncSessionLocal() as db:
            project = await get_project(db, request["owner"], request["project_id"])
            existing = (await db.execute(text("SELECT source_metadata FROM tasks WHERE id = :id AND user_id = :owner"), {"id": new_task, "owner": request["owner"]})).scalar_one_or_none()
            if existing:
                await db.close()
                await store.finish_job(job_id, job["claim"], "completed", result={"task_id": new_task, "clip_id": new_clip, "chapters": existing["chapters"]})
                return
            entries = await assembly_inputs(db, request["owner"], project["document"]["task_ids"], spec)
            if input_versions(entries) != request["versions"]:
                raise ValueError("A selected version changed while this assembly was queued")
        directory = editor_dir(cfg.temp_dir, task_id, clip_id, filename)
        directory.mkdir(parents=True, exist_ok=True)
        async with tracked_render(job) as render:
            with tempfile.TemporaryDirectory(prefix="assembly_", dir=directory) as working:
                output, chapters, duration = await run_in_thread(render_assembly, entries, spec.aspect, Path(working), job_id, should_cancel=render.stop.is_set, on_progress=render.report)
                if render.stop.is_set():
                    raise InterruptedError()
                reference = f"upload://assembly-{job_id}.mp4"
                original = local_upload_path(reference); original.parent.mkdir(parents=True, exist_ok=True)
                await run_in_thread(shutil.copy2, output, original)
                digest = await run_in_thread(file_digest, original)
                async with AsyncSessionLocal() as db:
                    reference, _ = await claim_stored_upload(db, request["owner"], original.stat().st_size, digest, reference, f"assembly:{job_id}", cfg)
                clip_path = Path(cfg.temp_dir) / "clips" / f"assembly-{job_id}.mp4"
                clip_path.parent.mkdir(parents=True, exist_ok=True)
                await run_in_thread(shutil.copy2, output, clip_path)
                # The existing editor export history also lists combine jobs.
                # Its download must resolve to the same completed output.
                export_path = directory / f"export-{job_id}.mp4"
                export_path.unlink(missing_ok=True)
                try:
                    os.link(clip_path, export_path)
                except OSError:
                    await run_in_thread(shutil.copy2, clip_path, export_path)
                # Retry after a crash uses deterministic identifiers. The project,
                # task, source and clip become visible in a single transaction.
                async with AsyncSessionLocal() as db:
                    current = await get_project(db, request["owner"], request["project_id"], lock=True)
                    latest = await assembly_inputs(db, request["owner"], current["document"]["task_ids"], spec)
                    if input_versions(latest) != request["versions"]:
                        raise ValueError("A selected version changed while assembling")
                    document = ProjectDocument.model_validate(current["document"])
                    metadata = {"url": reference, "source_type": "video_url", "output_format": "original", "add_subtitles": False, "clip_length": "auto", "chapters": chapters, "assembly": spec.model_dump()}
                    await db.execute(text("INSERT INTO sources (id,type,title,url) VALUES (:id,'video_url',:title,:url)"), {"id": new_source, "title": spec.title, "url": reference})
                    await db.execute(text("""INSERT INTO tasks (id,user_id,source_id,status,progress,progress_message,source_duration_seconds,source_metadata,generated_clips_ids)
                        VALUES (:id,:owner,:source,'completed',100,'Assembly complete',:duration,CAST(:metadata AS JSONB),ARRAY[:clip]::VARCHAR(36)[])"""),
                        {"id": new_task, "owner": request["owner"], "source": new_source, "duration": math.ceil(duration), "metadata": json.dumps(metadata), "clip": new_clip})
                    await db.execute(text("""INSERT INTO generated_clips (id,task_id,filename,file_path,start_time,end_time,duration,text,relevance_score,reasoning,clip_order,hook_title,workflow_meta)
                        VALUES (:id,:task,:filename,:path,'00:00',:end,:duration,:text,0,'Assembled from selected saved versions',1,:title,CAST(:workflow_meta AS JSONB))"""),
                        {"id": new_clip, "task": new_task, "filename": clip_path.name, "path": str(clip_path), "end": seconds_to_mmss(duration), "duration": duration, "text": " ".join(entry["text"] for entry in entries), "title": spec.title, "workflow_meta": json.dumps({"burn_hook_title": False})})
                    document.task_ids.append(new_task)
                    document.sources.append(Recording(id=new_source, title=spec.title, url=reference, duration=duration, notes="Assembled from saved video versions. Existing captions and effects are baked into this source."))
                    document = ProjectDocument.model_validate(document.model_dump())
                    await db.execute(text("UPDATE creator_projects SET document = CAST(:document AS JSONB), revision = revision + 1, updated_at = NOW() WHERE id = :id"), {"id": request["project_id"], "document": document.model_dump_json()})
                    await db.commit()
        await store.finish_job(job_id, job["claim"], "completed", result={"task_id": new_task, "clip_id": new_clip, "chapters": chapters})
    except asyncio.CancelledError:
        await release_job(job)
        raise
    except InterruptedError:
        await store.finish_job(job_id, job["claim"], "cancelled")
    except Exception:
        logging.getLogger(__name__).exception("Project assembly failed")
        await store.finish_job(job_id, job["claim"], "failed", error="Could not assemble these clips. Check available disk space and that every selected version is still available.")


def input_versions(entries: list[dict]) -> list[dict]:
    return [{"clip_id": entry["clip_id"], "filename": entry["filename"], "size": Path(entry["path"]).stat().st_size, "modified": Path(entry["path"]).stat().st_mtime_ns} for entry in entries]

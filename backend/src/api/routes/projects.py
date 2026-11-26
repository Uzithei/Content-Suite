"""Local-first creator projects. Every operation is scoped to the signed owner."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ...auth_headers import get_authenticated_user_id
from ...config import get_config
from ...creator_projects import ChannelProfile, ProjectDocument, portable_document
from ...project_reviews import ReviewApproval
from ...project_assembly import AssemblyRequest
from ...database import get_db
from ...repositories import creator_project_repository as projects

router = APIRouter(prefix="/projects", tags=["projects"])


def owner(request: Request) -> str:
    return get_authenticated_user_id(request, get_config())


async def translate(operation):
    try:
        return await operation
    except projects.ProjectNotFound:
        raise HTTPException(404, "Project not found")
    except projects.ProjectConflict:
        raise HTTPException(409, "This project changed in another tab. Reload before saving; your edits have not been applied.")
    except ValueError:
        raise HTTPException(422, "A linked generation or clip is missing or unavailable")


class SaveProject(BaseModel):
    revision: int = Field(ge=1)
    document: ProjectDocument


class AttachGeneration(BaseModel):
    task_id: str = Field(min_length=1, max_length=80)


class MetricsImport(BaseModel):
    revision: int = Field(ge=1)
    csv_text: str = Field(min_length=1, max_length=500000)


class CaptionReview(BaseModel):
    clip_id: str = Field(min_length=1, max_length=80)


@router.get("")
async def list_projects(request: Request, db: AsyncSession = Depends(get_db)):
    return {"projects": await projects.list_projects(db, owner(request))}


@router.post("", status_code=201)
async def create_project(body: ProjectDocument, request: Request, db: AsyncSession = Depends(get_db)):
    return await translate(projects.create_project(db, owner(request), body))


@router.get("/presets/all")
async def channel_presets(request: Request, db: AsyncSession = Depends(get_db)):
    rows = await db.execute(text("SELECT id, name, profile FROM creator_channel_presets WHERE user_id = :owner ORDER BY name"), {"owner": owner(request)})
    return {"presets": [dict(row) for row in rows.mappings()]}


@router.post("/presets/all")
async def save_channel_preset(body: ChannelProfile, request: Request, db: AsyncSession = Depends(get_db)):
    from uuid import uuid4
    if not body.name.strip():
        raise HTTPException(422, "Give this channel preset a name")
    result = await db.execute(text("""INSERT INTO creator_channel_presets (id, user_id, name, profile)
        VALUES (:id, :owner, :name, CAST(:profile AS JSONB))
        ON CONFLICT (user_id, name) DO UPDATE SET profile = EXCLUDED.profile, updated_at = NOW()
        RETURNING id, name, profile"""), {"id": str(uuid4()), "owner": owner(request), "name": body.name.strip(), "profile": body.model_dump_json()})
    preset = dict(result.mappings().one()); await db.commit()
    return preset


@router.get("/{project_id}")
async def get_project(project_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    return await translate(projects.get_project(db, owner(request), project_id))


@router.put("/{project_id}")
async def save_project(project_id: str, body: SaveProject, request: Request, db: AsyncSession = Depends(get_db)):
    return await translate(projects.save_project(db, owner(request), project_id, body.revision, body.document))


@router.post("/{project_id}/metrics-import")
async def import_metrics(project_id: str, body: MetricsImport, request: Request, db: AsyncSession = Depends(get_db)):
    import csv
    from ...project_metrics import import_results
    user_id = owner(request)
    current = await translate(projects.get_project(db, user_id, project_id))
    try:
        document = import_results(ProjectDocument.model_validate(current["document"]), body.csv_text)
    except (ValueError, csv.Error) as exc:
        raise HTTPException(422, str(exc)) from None
    return await translate(projects.save_project(db, user_id, project_id, body.revision, document))


@router.post("/{project_id}/generations")
async def attach_generation(project_id: str, body: AttachGeneration, request: Request, db: AsyncSession = Depends(get_db)):
    return await translate(projects.attach_generation(db, owner(request), project_id, body.task_id))


@router.get("/{project_id}/export")
async def export_project(project_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    result = await translate(projects.get_project(db, owner(request), project_id))
    return portable_document(ProjectDocument.model_validate(result["document"]))


@router.get("/{project_id}/generations")
async def project_generations(project_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    ids = project["document"].get("task_ids", [])
    if not ids:
        return {"tasks": []}
    rows = await db.execute(text("""
        SELECT t.id, t.status, t.progress, s.title AS source_title,
               s.url AS source_url, s.type AS source_type, t.created_at
        FROM tasks t LEFT JOIN sources s ON s.id = t.source_id
        WHERE t.user_id = :owner AND t.id = ANY(:ids) ORDER BY t.created_at DESC
    """), {"owner": user_id, "ids": ids})
    return {"tasks": [dict(row) for row in rows.mappings()]}


@router.get("/{project_id}/clips")
async def project_clips(project_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    ids = project["document"].get("task_ids", [])
    if not ids:
        return {"clips": []}
    rows = await db.execute(text("""SELECT c.id, c.task_id, c.hook_title AS title,
        c.text, c.duration, c.start_time, c.end_time, c.reasoning,
        COALESCE((SELECT jsonb_agg(jsonb_build_object('id', j.id, 'created_at', j.created_at) ORDER BY j.created_at DESC)
          FROM editor_jobs j JOIN editor_sessions s ON s.id = j.session_id
          WHERE s.task_id = c.task_id AND s.clip_id = c.id AND s.filename = c.filename
          AND j.kind = 'export' AND j.status = 'completed'), '[]'::jsonb) AS exports
        FROM generated_clips c JOIN tasks t ON t.id = c.task_id
        WHERE t.user_id = :owner AND t.id = ANY(:ids)
        ORDER BY t.created_at DESC, c.clip_order ASC"""), {"owner": user_id, "ids": ids})
    return {"clips": [dict(row) for row in rows.mappings()]}


@router.post("/{project_id}/channel-preview")
async def preview_channel(project_id: str, body: CaptionReview, request: Request, db: AsyncSession = Depends(get_db)):
    from ...channel_captions import apply_channel
    from ...editor_document import EditDocument
    from ...editor_state import open_session
    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    document = ProjectDocument.model_validate(project["document"])
    clip = (await db.execute(text("""SELECT c.* FROM generated_clips c JOIN tasks t ON t.id = c.task_id
        WHERE c.id = :clip AND t.user_id = :owner AND t.id = ANY(:tasks)"""), {"clip": body.clip_id, "owner": user_id, "tasks": document.task_ids})).mappings().first()
    if clip is None:
        raise HTTPException(404, "Clip not found in this project")
    await db.close()
    session = await open_session(get_config().temp_dir, clip["task_id"], dict(clip))
    state = await session.state()
    if state.get("status") != "ready":
        raise HTTPException(409, "Open this clip in the editor first and wait for its transcript to prepare.")
    try:
        corrected, changes = apply_channel(EditDocument.model_validate(state["draft"]["document"]), document.channel)
        corrected.validate_duration(state["duration"])
    except ValueError:
        raise HTTPException(422, "A correction does not fit the caption limits. Shorten the replacement and try again.") from None
    return {"task_id": clip["task_id"], "clip_id": clip["id"], "basis": clip["filename"], "revision": state["draft"]["revision"], "document": corrected.model_dump(), "changes": changes}


async def publication_media(project_id, publication_id, request, db):
    from pathlib import Path
    from ...creator_projects import ProjectDocument
    from ...editor_document import editor_dir
    from ...media_storage import is_s3

    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    document = ProjectDocument.model_validate(project["document"])
    post = next((post for post in document.publications if post.id == publication_id), None)
    if post is None:
        raise HTTPException(404, "Publication not found")
    if not post.task_id or not post.clip_id:
        raise HTTPException(422, "Choose a clip and save the project first")
    clip = (await db.execute(text("""SELECT c.*, t.source_metadata->'chapters' AS chapters FROM generated_clips c JOIN tasks t ON t.id = c.task_id
        WHERE c.id = :clip AND t.id = :task AND t.user_id = :owner"""), {"clip": post.clip_id, "task": post.task_id, "owner": user_id})).mappings().first()
    if clip is None:
        raise HTTPException(404, "Clip not found")
    config = get_config()
    if config.media_storage != "local" or is_s3(clip["file_path"]):
        raise HTTPException(422, "Local publishing packages require media stored in this workspace")
    video = Path(clip["file_path"])
    edit_document = None
    if post.export_id:
        job = (await db.execute(text("""SELECT j.request FROM editor_jobs j JOIN editor_sessions s ON s.id = j.session_id
            WHERE j.id = :export AND s.task_id = :task AND s.clip_id = :clip AND s.filename = :filename
            AND j.kind = 'export' AND j.status = 'completed'"""), {"export": post.export_id, "task": post.task_id, "clip": post.clip_id, "filename": clip["filename"]})).mappings().first()
        if job is None:
            raise HTTPException(409, "The selected export is no longer available. Choose another version.")
        video = editor_dir(config.temp_dir, post.task_id, post.clip_id, clip["filename"]) / f"export-{post.export_id}.mp4"
        edit_document = job["request"].get("document")
    if not video.is_file():
        raise HTTPException(404, "The selected video is missing. Re-export it from the editor.")
    await db.close()
    return post, {**dict(clip), "_channel": document.channel.model_dump()}, video, edit_document


@router.post("/{project_id}/publications/{publication_id}/copy")
async def publication_copy(project_id: str, publication_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    from ...local_ai import generate_local_json
    from ...services.social_caption_service import CAPTION_PROMPT, CaptionDraft

    post, clip, _, edit_document = await publication_media(project_id, publication_id, request, db)
    transcript = clip.get("text") or ""
    if edit_document:
        from ...editor_document import EditDocument, mapped_words
        transcript = " ".join(word["text"] for word in mapped_words(EditDocument.model_validate(edit_document)))
    if not transcript.strip():
        raise HTTPException(422, "This clip has no transcript. Write the description yourself.")
    try:
        result = await generate_local_json(get_config(), CaptionDraft,
            CAPTION_PROMPT + " Use writing_language when it is not auto. Return the caption inside a JSON object.",
            {"platform": post.platform, "headline": post.title, "transcript": transcript[:16000], "writing_language": clip["_channel"]["language"]})
    except Exception:
        raise HTTPException(503, "Local drafting is busy or unavailable. Check Ollama, or write the description yourself.") from None
    return {"description": result.caption.strip()}


@router.post("/{project_id}/publications/{publication_id}/preflight")
async def publication_preflight(project_id: str, publication_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    import shutil
    from pathlib import Path
    from ...publishing_package import validate_thumbnail_time
    from ...utils.async_helpers import run_in_thread
    post, _, video, _ = await publication_media(project_id, publication_id, request, db)
    try:
        await run_in_thread(validate_thumbnail_time, video, post)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except Exception:
        raise HTTPException(422, "Could not read this video. Preview the selected version before packaging.") from None
    size = video.stat().st_size
    if size > 2 * 1024**3:
        raise HTTPException(422, "This video exceeds the 2 GB package limit. Download the video separately.")
    if shutil.disk_usage(Path(get_config().temp_dir)).free < size + 32 * 1024**2:
        raise HTTPException(422, "There is not enough free disk space for the package.")
    return {"ready": True, "video_bytes": size}


@router.get("/{project_id}/publications/{publication_id}/thumbnail")
async def publication_thumbnail(project_id: str, publication_id: str, request: Request, db: AsyncSession = Depends(get_db, scope="function"), frame_only: bool = False):
    import tempfile
    from pathlib import Path
    from fastapi.responses import FileResponse
    from starlette.background import BackgroundTask
    from ...publishing_package import render_thumbnail
    from ...utils.async_helpers import run_in_thread

    post, _, video, _ = await publication_media(project_id, publication_id, request, db)
    directory = Path(get_config().temp_dir) / "publishing"
    directory.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=directory, suffix=".jpg", delete=False)
    target = Path(handle.name); handle.close()
    try:
        await run_in_thread(render_thumbnail, video, post, target, frame_only=frame_only)
    except Exception:
        target.unlink(missing_ok=True)
        raise HTTPException(422, "Could not render that frame. Choose a time inside the selected video.") from None
    return FileResponse(target, media_type="image/jpeg", filename="thumbnail.jpg", headers={"Cache-Control": "private, no-store"}, background=BackgroundTask(target.unlink, missing_ok=True))


@router.get("/{project_id}/publications/{publication_id}/package")
async def publication_package(project_id: str, publication_id: str, request: Request, db: AsyncSession = Depends(get_db, scope="function")):
    from pathlib import Path
    from fastapi.responses import FileResponse
    from starlette.background import BackgroundTask
    from ...publishing_package import build_package
    from ...utils.async_helpers import run_in_thread

    post, clip, video, edit_document = await publication_media(project_id, publication_id, request, db)
    try:
        output = await run_in_thread(build_package, video, post, Path(get_config().temp_dir) / "publishing", transcript=clip.get("text") or "", edit_document=edit_document, chapters=clip.get("chapters") if not post.export_id else None)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except Exception:
        raise HTTPException(422, "Could not package this video. Check free space and preview the thumbnail before retrying.") from None
    return FileResponse(output, media_type="application/zip", filename="publishing-package.zip", headers={"Cache-Control": "private, no-store"}, background=BackgroundTask(output.unlink, missing_ok=True))


@router.get("/{project_id}/sources/{source_id}/media")
async def source_media(project_id: str, source_id: str, request: Request, db: AsyncSession = Depends(get_db, scope="function")):
    from fastapi.responses import FileResponse
    from ...project_sources import owned_recording_path
    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    source = next((item for item in project["document"]["sources"] if item["id"] == source_id), None)
    if not source:
        raise HTTPException(404, "Recording not found")
    if get_config().media_storage != "local":
        raise HTTPException(422, "Recording playback requires local media storage")
    try:
        path = await owned_recording_path(db, user_id, source["url"])
    except (ValueError, FileNotFoundError):
        raise HTTPException(404, "This recording is unavailable. Upload it to this workspace again.") from None
    return FileResponse(path, headers={"Cache-Control": "private, no-store"})


@router.get("/{project_id}/reviews")
async def project_reviews(project_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    from ...project_reviews import transcript_cues, visible_review
    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    rows = await db.execute(text("""SELECT t.id, t.status, t.progress, t.progress_message, s.url AS source_url,
        c.payload FROM tasks t LEFT JOIN sources s ON s.id = t.source_id
        LEFT JOIN task_processing_checkpoints c ON c.task_id = t.id
        WHERE t.user_id = :owner AND t.id = ANY(:ids)
        AND t.workflow_options->'advanced'->>'review_candidates' = 'true'
        ORDER BY t.created_at DESC LIMIT 50"""), {"owner": user_id, "ids": project["document"]["task_ids"]})
    return {"reviews": [{"id": row.id, "status": row.status, "progress": row.progress, "message": row.progress_message,
        "source_url": row.source_url, "review": visible_review(row.payload or {}),
        "approved": bool((row.payload or {}).get("review_approved")), "transcript": transcript_cues(row.payload or {})} for row in rows]}


async def owned_review(project_id, task_id, request, db):
    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    if task_id not in project["document"]["task_ids"]:
        raise HTTPException(404, "Review not found")
    result = (await db.execute(text("""SELECT t.status, c.payload FROM tasks t
        JOIN task_processing_checkpoints c ON c.task_id = t.id
        WHERE t.id = :task AND t.user_id = :owner
        AND t.workflow_options->'advanced'->>'review_candidates' = 'true'"""), {"task": task_id, "owner": user_id})).mappings().first()
    if not result or not result["payload"].get("review"):
        raise HTTPException(409, "Analysis is not ready yet")
    return result


@router.get("/{project_id}/reviews/{task_id}/media")
async def review_media(project_id: str, task_id: str, request: Request, db: AsyncSession = Depends(get_db, scope="function")):
    from pathlib import Path
    from fastapi.responses import FileResponse
    from ...directed_source import is_directed_source
    result = await owned_review(project_id, task_id, request, db)
    path = Path(result["payload"].get("review_media", ""))
    if not get_config().local_only or not is_directed_source(path) or path.is_symlink() or not path.is_file():
        raise HTTPException(404, "Review media is unavailable; analyse the section again")
    return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "private, no-store"})


@router.post("/{project_id}/reviews/{task_id}/render")
async def render_review(project_id: str, task_id: str, body: ReviewApproval, request: Request, db: AsyncSession = Depends(get_db)):
    import json
    from ...project_reviews import approved_segments
    from ...repositories.task_run_guard import task_run_guard, TaskRunBusy
    from .tasks import resume_task
    if not get_config().local_only:
        raise HTTPException(422, "Candidate review requires the local workspace")
    try:
        async with task_run_guard(db, task_id):
            result = await owned_review(project_id, task_id, request, db)
            payload = result["payload"]
            if result["status"] != "completed":
                raise HTTPException(409, "Wait for analysis to finish before approving cuts")
            if not payload.get("review_approved"):
                try:
                    segments = approved_segments(payload, body)
                except ValueError as exc:
                    raise HTTPException(422, str(exc)) from None
                await db.execute(text("""UPDATE task_processing_checkpoints
                    SET payload = payload || CAST(:patch AS JSONB), updated_at = NOW() WHERE task_id = :task"""),
                    {"task": task_id, "patch": json.dumps({"segments": segments, "review_approved": True, "review_cuts": body.model_dump()})})
                await db.commit()
            elif payload.get("review_cuts") != body.model_dump():
                raise HTTPException(409, "These cuts were already approved. Adjust the rendered clip in the editor.")
    except TaskRunBusy:
        raise HTTPException(409, "Analysis is still finishing. Try again in a moment.") from None
    # Reuse queue admission, ownership, cancellation reset and retry recovery.
    return await resume_task(task_id, request, db)


@router.post("/{project_id}/assemblies", status_code=202)
async def create_assembly(project_id: str, body: AssemblyRequest, request: Request, db: AsyncSession = Depends(get_db)):
    from ...project_assembly import assembly_inputs, input_versions
    from ...editor_state import open_session, get_store, reap_jobs, new_job_id, render_job_id
    from ...workers.job_queue import JobQueue
    cfg = get_config()
    if not cfg.local_only or cfg.media_storage != "local":
        raise HTTPException(422, "Assembly requires the local workspace")
    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    try:
        inputs = await assembly_inputs(db, user_id, project["document"]["task_ids"], body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    await db.close()
    anchor = inputs[0]
    session = await open_session(cfg.temp_dir, anchor["task_id"], {"id": anchor["clip_id"], "filename": anchor["filename"]})
    if (await session.state())["status"] != "ready":
        raise HTTPException(409, "Open the first clip in the editor and let it prepare, then assemble your video.")
    await reap_jobs(session.key)
    job_id = new_job_id()
    if not await get_store().create_job(session.key, job_id, "combine", {"assembly": body.model_dump(), "versions": input_versions(inputs), "owner": user_id, "project_id": project_id}):
        raise HTTPException(429, "Wait for the first clip’s existing export to finish")
    try:
        await JobQueue.enqueue_job("assemble_project", anchor["task_id"], anchor["clip_id"], anchor["filename"], job_id, _job_id=render_job_id(job_id))
    except Exception:
        await get_store().fail_job(job_id, "The rendering worker is unavailable", expected="queued")
        raise HTTPException(503, "The rendering worker is unavailable") from None
    return {"id": job_id}


@router.get("/{project_id}/assemblies")
async def project_assemblies(project_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    user_id = owner(request)
    project = await translate(projects.get_project(db, user_id, project_id))
    rows = await db.execute(text("""SELECT j.id, j.status, j.progress, j.error, j.result,
        j.request->'assembly'->>'title' AS title, s.task_id, s.clip_id
        FROM editor_jobs j JOIN editor_sessions s ON s.id = j.session_id JOIN tasks t ON t.id = s.task_id
        WHERE t.user_id = :owner AND j.request->>'project_id' = :project AND j.request ? 'assembly'
        ORDER BY j.created_at DESC LIMIT 50"""), {"owner": user_id, "project": project_id})
    assemblies = [dict(row) for row in rows.mappings()]
    # Restored outputs retain chapters but not old queue identities or claims.
    # Present them beside live assembly history as completed local outputs.
    restored = await db.execute(text("""SELECT t.id, s.title, t.source_metadata->'chapters' AS chapters,
        (SELECT c.id FROM generated_clips c WHERE c.task_id=t.id ORDER BY c.clip_order LIMIT 1) AS clip_id
        FROM tasks t JOIN sources s ON s.id=t.source_id
        WHERE t.user_id=:owner AND t.id=ANY(:ids) AND t.source_metadata->>'restored_assembly'='true'
        ORDER BY t.created_at DESC LIMIT 50"""), {"owner": user_id, "ids": project["document"]["task_ids"]})
    for row in restored.mappings():
        if row["clip_id"]:
            assemblies.append({"id": f"restored-{row['id']}", "title": row["title"], "status": "completed", "progress": 100,
                "error": None, "task_id": row["id"], "clip_id": row["clip_id"],
                "result": {"task_id": row["id"], "clip_id": row["clip_id"], "chapters": row["chapters"]}})
    return {"assemblies": assemblies}


@router.get("/workspace/status")
async def local_workspace_status(request: Request, db: AsyncSession = Depends(get_db)):
    from ...workspace_health import workspace_status
    user_id = owner(request)
    cfg = get_config()
    if not cfg.local_only:
        raise HTTPException(404, "Local workspace tools are unavailable")
    counts = await db.execute(text("SELECT status, COUNT(*) AS count FROM tasks WHERE user_id = :owner GROUP BY status"), {"owner": user_id})
    tasks = {row.status: row.count for row in counts}
    await db.close()
    return {**await workspace_status(cfg), "tasks": tasks}


@router.post("/workspace/cleanup-packages")
async def cleanup_workspace_packages(request: Request):
    from pathlib import Path
    from ...workspace_health import cleanup_packages
    from ...utils.async_helpers import run_in_thread
    owner(request)
    cfg = get_config()
    if not cfg.local_only:
        raise HTTPException(404, "Local workspace tools are unavailable")
    return await run_in_thread(cleanup_packages, Path(cfg.temp_dir))


class ConnectRecordingFolder(BaseModel):
    path: str = Field(min_length=1, max_length=2000)
    label: str = Field(min_length=1, max_length=120)


class ImportRecording(BaseModel):
    name: str = Field(min_length=1, max_length=500)


def require_native_capture():
    cfg = get_config()
    if not cfg.local_only or cfg.media_storage != "local":
        raise HTTPException(404, "Recording-folder imports require the local workspace")
    return cfg


@router.get("/{project_id}/folders")
async def recording_folders(project_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    require_native_capture()
    user_id = owner(request)
    await translate(projects.get_project(db, user_id, project_id))
    rows = await db.execute(text("SELECT id, label FROM creator_recording_folders WHERE project_id = :project AND user_id = :owner ORDER BY created_at"), {"project": project_id, "owner": user_id})
    return {"folders": [dict(row) for row in rows.mappings()]}


@router.post("/{project_id}/folders")
async def connect_recording_folder(project_id: str, body: ConnectRecordingFolder, request: Request, db: AsyncSession = Depends(get_db)):
    from uuid import uuid4
    from ...recording_folders import recording_folder
    require_native_capture()
    user_id = owner(request)
    await translate(projects.get_project(db, user_id, project_id))
    try:
        folder = recording_folder(body.path)
    except (ValueError, OSError):
        raise HTTPException(422, "Choose an accessible local recording folder outside cloud-sync accounts, without symlinks.") from None
    row = (await db.execute(text("""INSERT INTO creator_recording_folders (id, project_id, user_id, label, local_path)
        VALUES (:id,:project,:owner,:label,:path) ON CONFLICT(project_id,local_path) DO UPDATE SET label = EXCLUDED.label
        RETURNING id,label"""), {"id": str(uuid4()), "project": project_id, "owner": user_id, "label": body.label, "path": str(folder)})).mappings().one()
    await db.commit()
    return dict(row)


async def owned_folder(db, user_id, project_id, folder_id, *, lock=False):
    row = (await db.execute(text("SELECT * FROM creator_recording_folders WHERE id = :id AND user_id = :owner AND project_id = :project" + (" FOR UPDATE" if lock else "")), {"id": folder_id, "owner": user_id, "project": project_id})).mappings().first()
    if row is None:
        raise HTTPException(404, "Recording folder not found")
    return dict(row)


@router.get("/{project_id}/folders/{folder_id}/scan")
async def scan_recording_folder(project_id: str, folder_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    from ...recording_folders import recording_folder, scan_folder
    from ...utils.async_helpers import run_in_thread
    require_native_capture()
    folder = await owned_folder(db, owner(request), project_id, folder_id)
    await db.close()
    try:
        files = await run_in_thread(scan_folder, recording_folder(folder["local_path"]), folder["imported"])
    except (ValueError, OSError):
        raise HTTPException(422, "This recording folder is unavailable. Reconnect it after mounting the disk.") from None
    return {"files": files}


@router.post("/{project_id}/folders/{folder_id}/disconnect")
async def disconnect_recording_folder(project_id: str, folder_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    require_native_capture()
    user_id = owner(request)
    await owned_folder(db, user_id, project_id, folder_id)
    await db.execute(text("DELETE FROM creator_recording_folders WHERE id = :id AND user_id = :owner"), {"id": folder_id, "owner": user_id})
    await db.commit()
    return {"disconnected": True}


@router.post("/{project_id}/folders/{folder_id}/import")
async def import_folder_recording(project_id: str, folder_id: str, body: ImportRecording, request: Request, db: AsyncSession = Depends(get_db)):
    import json
    import subprocess
    from uuid import uuid4
    from ...creator_projects import Recording
    from ...media.upload_ingest import local_upload_path
    from ...media.ffmpeg import ffprobe_duration, ffprobe_video_size
    from ...recording_folders import recording_folder, recording_file, fingerprint, copy_recording
    from ...repositories.upload_repository import claim_stored_upload
    from ...utils.async_helpers import run_in_thread
    cfg = require_native_capture()
    user_id = owner(request)
    folder = await owned_folder(db, user_id, project_id, folder_id)
    await db.close()
    destination = None
    registered = False
    copied = False
    try:
        source = recording_file(recording_folder(folder["local_path"]), body.name)
        identity = fingerprint(source)
        reference = f"upload://{uuid4()}{source.suffix.lower()}"
        destination = local_upload_path(reference)
        digest, size = await run_in_thread(copy_recording, source, destination, cfg.max_video_upload_bytes)
        copied = True
        await run_in_thread(ffprobe_video_size, destination)
        duration = await run_in_thread(ffprobe_duration, destination)
        if duration <= 0:
            raise ValueError("The recording does not contain playable media")
        reference, _ = await claim_stored_upload(db, user_id, size, digest, reference, f"recording:{folder_id}:{digest}", cfg)
        registered = True
        current_folder = await owned_folder(db, user_id, project_id, folder_id, lock=True)
        project = await translate(projects.get_project(db, user_id, project_id, lock=True))
        document = ProjectDocument.model_validate(project["document"])
        if not any(recording.url == reference for recording in document.sources):
            document.sources.append(Recording(id=str(uuid4()), title=body.name, url=reference, duration=duration))
        imported = {**current_folder["imported"], body.name: identity}
        await db.execute(text("UPDATE creator_recording_folders SET imported = CAST(:imported AS JSONB) WHERE id = :id"), {"imported": json.dumps(imported), "id": folder_id})
        return await translate(projects.save_project(db, user_id, project_id, project["revision"], ProjectDocument.model_validate(document.model_dump())))
    except HTTPException:
        raise
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        raise HTTPException(422, "Could not import this recording. Wait until recording finishes, check the upload limit and free disk space, then scan again.") from None
    finally:
        if destination is not None and copied and not registered:
            destination.unlink(missing_ok=True)


def backup_directory(user_id: str, project_id: str):
    import hashlib
    from pathlib import Path
    return Path(get_config().temp_dir) / "project-archives" / hashlib.sha256(user_id.encode()).hexdigest() / project_id


@router.post("/{project_id}/backups")
async def build_project_backup(project_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    from uuid import uuid4
    from ...media_storage import media_work
    from ...project_archive import ArchiveError
    from ...project_backup import snapshot_project
    from ...utils.async_helpers import run_in_thread
    from sqlalchemy.exc import DBAPIError
    user_id = owner(request)
    output = None
    try:
        @media_work
        async def build():
            nonlocal output
            import tempfile
            from pathlib import Path
            backup, files = await snapshot_project(db, user_id, project_id)
            token = uuid4().hex
            output = backup_directory(user_id, project_id) / f"{token}.zip"
            output.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="snapshot-", dir=output.parent) as temporary:
                await run_in_thread(files.freeze, Path(temporary) / "media")
                await db.close()
                await run_in_thread(files.write, output, backup.model_dump(mode="json"))
            return {"token": token, "bytes": output.stat().st_size, "files": len(files.files)}
        return await build()
    except projects.ProjectNotFound:
        raise HTTPException(404, "Project not found") from None
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) in {"55P03", "40001", "40P01"}:
            raise HTTPException(409, "Project media is being edited. Wait for the edit to finish, then retry the backup.") from None
        raise
    except ArchiveError as exc:
        raise HTTPException(422, str(exc)) from None
    except (ValueError, FileNotFoundError):
        raise HTTPException(422, "Some project media or metadata cannot be backed up. Check missing recordings and prepare saved drafts in the editor.") from None
    except BaseException:
        if output: output.unlink(missing_ok=True)
        raise


@router.get("/{project_id}/backups/{token}")
async def download_project_backup(project_id: str, token: str, request: Request, db: AsyncSession = Depends(get_db, scope="function")):
    import re
    from fastapi.responses import FileResponse
    user_id = owner(request)
    if not get_config().local_only or not re.fullmatch(r"[a-f0-9]{32}", token):
        raise HTTPException(404, "Backup not found")
    await translate(projects.get_project(db, user_id, project_id))
    path = backup_directory(user_id, project_id) / f"{token}.zip"
    if path.is_symlink() or not path.is_file():
        raise HTTPException(404, "Backup expired; create a new one")
    return FileResponse(path, media_type="application/zip", filename="contentsuite-backup.zip", headers={"Cache-Control": "private, no-store"})


@router.post("/restore", status_code=201)
async def restore_project_backup(request: Request, db: AsyncSession = Depends(get_db)):
    import shutil
    import tempfile
    from pathlib import Path
    import aiofiles
    from ...media_storage import media_work
    from ...project_archive import ArchiveError, MAX_ARCHIVE_BYTES, MAX_MANIFEST_BYTES, MAX_FILES, unpack_archive
    from ...project_backup import restore_project, validate_backup
    from ...utils.async_helpers import run_in_thread
    user_id, config = owner(request), get_config()
    if not config.local_only or config.media_storage != "local":
        raise HTTPException(404, "Restoration requires the local workspace")
    maximum = MAX_ARCHIVE_BYTES + MAX_MANIFEST_BYTES + MAX_FILES * 512
    try: length = int(request.headers.get("content-length", "0"))
    except ValueError: length = 0
    if not 0 < length <= maximum:
        raise HTTPException(413, "Choose a ContentSuite backup ZIP up to 8 GB")
    directory = Path(config.temp_dir) / "project-archives"
    directory.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(directory).free < length * 2 + 128 * 1024**2:
        raise HTTPException(422, "Not enough free disk space to receive and unpack this backup")
    @media_work
    async def restore():
        with tempfile.TemporaryDirectory(prefix="restore-", dir=directory) as temporary:
            stage = Path(temporary)
            archive, received = stage / "upload.zip", 0
            async with aiofiles.open(archive, "xb") as output:
                async for chunk in request.stream():
                    received += len(chunk)
                    if received > length: raise ArchiveError("The backup upload exceeded its declared size")
                    await output.write(chunk)
            if received != length: raise ArchiveError("The backup upload was incomplete")
            backup = await run_in_thread(unpack_archive, archive, stage, validate_backup)
            return await restore_project(db, user_id, backup, stage)
    try:
        return await restore()
    except ArchiveError as exc:
        raise HTTPException(422, str(exc)) from None
    except (ValueError, OSError):
        raise HTTPException(422, "The backup contains invalid or unsupported project data. Check disk space and use an unmodified ContentSuite backup.") from None

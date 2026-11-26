"""Owned project storage with optimistic revisions; writes never silently merge."""

from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..creator_projects import ProjectDocument


class ProjectNotFound(Exception):
    pass


class ProjectConflict(Exception):
    pass


async def validate_task_access(db: AsyncSession, owner: str, document: ProjectDocument):
    if document.task_ids:
        rows = await db.execute(text("SELECT id FROM tasks WHERE user_id = :owner AND id = ANY(:ids)"), {"owner": owner, "ids": document.task_ids})
        if set(rows.scalars()) != set(document.task_ids):
            raise ValueError("A linked generation is missing or unavailable")
    for assembly in document.assemblies:
        for entry in assembly.entries:
            found = (await db.execute(text("SELECT task_id FROM generated_clips WHERE id = :clip AND task_id = ANY(:tasks)"), {"clip": entry.clip_id, "tasks": document.task_ids})).scalar_one_or_none()
            if found is None:
                raise ValueError("An assembly clip is missing or outside the project")
            if entry.export_id:
                found = (await db.execute(text("""SELECT j.id FROM editor_jobs j JOIN editor_sessions s ON s.id = j.session_id
                    JOIN generated_clips c ON c.id = s.clip_id AND c.filename = s.filename
                    WHERE j.id = :export AND s.clip_id = :clip AND j.kind = 'export' AND j.status = 'completed'"""), {"export": entry.export_id, "clip": entry.clip_id})).scalar_one_or_none()
                if found is None:
                    raise ValueError("An assembly export is missing or unavailable")
    for post in document.publications:
        if post.clip_id:
            row = await db.execute(text("SELECT id FROM generated_clips WHERE id = :clip AND task_id = :task"), {"clip": post.clip_id, "task": post.task_id})
            if row.scalar_one_or_none() is None:
                raise ValueError("A publication clip is missing or unavailable")
        if post.export_id:
            row = await db.execute(text("""SELECT j.id FROM editor_jobs j
                JOIN editor_sessions s ON s.id = j.session_id
                JOIN generated_clips c ON c.id = s.clip_id AND c.filename = s.filename
                WHERE j.id = :export AND j.kind = 'export' AND j.status = 'completed'
                AND s.task_id = :task AND s.clip_id = :clip"""), {"export": post.export_id, "task": post.task_id, "clip": post.clip_id})
            if row.scalar_one_or_none() is None:
                raise ValueError("A selected editor export is missing or unavailable")


async def list_projects(db: AsyncSession, owner: str):
    rows = await db.execute(text("""
        SELECT id, revision, document->>'title' AS title, updated_at,
               jsonb_array_length(document->'sources') AS source_count,
               jsonb_array_length(document->'moments') AS moment_count
        FROM creator_projects WHERE user_id = :owner ORDER BY updated_at DESC
    """), {"owner": owner})
    return [dict(row) for row in rows.mappings()]


async def get_project(db: AsyncSession, owner: str, project_id: str, *, lock: bool = False):
    row = (await db.execute(text("SELECT id, revision, document, created_at, updated_at FROM creator_projects WHERE id = :id AND user_id = :owner" + (" FOR UPDATE" if lock else "")), {"id": project_id, "owner": owner})).mappings().first()
    if row is None:
        raise ProjectNotFound()
    result = dict(row)
    document = result["document"]
    ids = document.get("task_ids", [])
    if not ids:
        return result
    # Generations can be removed independently of their project. Keep notes and
    # results editable, but require a deliberate new media selection for a post
    # whose clip/export disappeared. Never silently publish a different version.
    owned = set((await db.execute(text("SELECT id FROM tasks WHERE user_id = :owner AND id = ANY(:ids)"), {"owner": owner, "ids": ids})).scalars())
    posts = document.get("publications", [])
    assembly_entries = [entry for assembly in document.get("assemblies", []) for entry in assembly["entries"]]
    clip_ids = [post["clip_id"] for post in posts if post.get("clip_id")] + [entry["clip_id"] for entry in assembly_entries]
    valid_clips = {}
    if clip_ids:
        clips = await db.execute(text("SELECT id, task_id FROM generated_clips WHERE id = ANY(:clips) AND task_id = ANY(:tasks)"), {"clips": clip_ids, "tasks": list(owned)})
        valid_clips = {clip.id: clip.task_id for clip in clips}
    export_ids = [post["export_id"] for post in posts if post.get("export_id")] + [entry["export_id"] for entry in assembly_entries if entry.get("export_id")]
    valid_exports = {}
    if export_ids:
        exports = await db.execute(text("""SELECT j.id, s.clip_id FROM editor_jobs j
            JOIN editor_sessions s ON s.id = j.session_id
            JOIN generated_clips c ON c.id = s.clip_id AND c.filename = s.filename
            WHERE j.id = ANY(:exports) AND s.task_id = ANY(:tasks)
            AND j.kind = 'export' AND j.status = 'completed'"""), {"exports": export_ids, "tasks": list(owned)})
        valid_exports = {export.id: export.clip_id for export in exports}
    missing = len(set(ids) - owned)
    document["task_ids"] = [task for task in ids if task in owned]
    for assembly in document.get("assemblies", []):
        retained = [entry for entry in assembly["entries"] if entry["clip_id"] in valid_clips and (not entry.get("export_id") or valid_exports.get(entry["export_id"]) == entry["clip_id"])]
        missing += len(assembly["entries"]) - len(retained)
        assembly["entries"] = retained
    for post in posts:
        invalid = (post.get("task_id") and post["task_id"] not in owned) or (post.get("clip_id") and valid_clips.get(post["clip_id"]) != post.get("task_id")) or (post.get("export_id") and valid_exports.get(post["export_id"]) != post.get("clip_id"))
        if invalid:
            missing += 1
            post.update(task_id=None, clip_id=None, export_id=None)
            if post.get("status") == "ready":
                post["status"] = "draft"
    if missing:
        result["warnings"] = ["Some linked media was removed. Notes and results are preserved; choose a new clip for affected uploads."]
    return result


async def create_project(db: AsyncSession, owner: str, document: ProjectDocument):
    await validate_task_access(db, owner, document)
    project_id = str(uuid4())
    await db.execute(text("INSERT INTO creator_projects (id, user_id, document) VALUES (:id, :owner, CAST(:document AS JSONB))"), {"id": project_id, "owner": owner, "document": document.model_dump_json()})
    await db.commit()
    return await get_project(db, owner, project_id)


async def save_project(db: AsyncSession, owner: str, project_id: str, revision: int, document: ProjectDocument):
    current = await get_project(db, owner, project_id, lock=True)
    if current["revision"] != revision:
        raise ProjectConflict()
    await validate_task_access(db, owner, document)
    await db.execute(text("UPDATE creator_projects SET document = CAST(:document AS JSONB), revision = revision + 1, updated_at = NOW() WHERE id = :id AND user_id = :owner"), {"id": project_id, "owner": owner, "document": document.model_dump_json()})
    await db.commit()
    return await get_project(db, owner, project_id)


async def attach_generation(db: AsyncSession, owner: str, project_id: str, task_id: str):
    current = await get_project(db, owner, project_id, lock=True)
    document = ProjectDocument.model_validate(current["document"])
    if task_id in document.task_ids:
        return current
    document.task_ids.append(task_id)
    # Validate again because list mutation does not run Pydantic validation.
    document = ProjectDocument.model_validate(document.model_dump())
    return await save_project(db, owner, project_id, current["revision"], document)

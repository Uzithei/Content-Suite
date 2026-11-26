import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.creator_projects import ProjectDocument
from src.repositories import creator_project_repository as projects
from tests.fixtures.factories import create_source, create_task, create_user


@pytest.mark.asyncio
async def test_project_roundtrip_is_owner_scoped(db_session):
    owner = await create_user(db_session)
    other = await create_user(db_session)
    project = await projects.create_project(db_session, owner["id"], ProjectDocument(title="Demo"))
    assert (await projects.get_project(db_session, owner["id"], project["id"]))["document"]["title"] == "Demo"
    assert await projects.list_projects(db_session, other["id"]) == []
    with pytest.raises(projects.ProjectNotFound):
        await projects.get_project(db_session, other["id"], project["id"])


@pytest.mark.asyncio
async def test_concurrent_edits_require_reload(db_session, initialized_database):
    owner = await create_user(db_session)
    project = await projects.create_project(db_session, owner["id"], ProjectDocument(title="Original"))
    await db_session.rollback()
    sessions = async_sessionmaker(initialized_database, expire_on_commit=False)

    async def edit(title):
        async with sessions() as db:
            try:
                return await projects.save_project(db, owner["id"], project["id"], 1, ProjectDocument(title=title))
            except projects.ProjectConflict:
                return "conflict"

    results = await asyncio.gather(edit("First"), edit("Second"))
    assert sum(result == "conflict" for result in results) == 1
    saved = await projects.get_project(db_session, owner["id"], project["id"])
    assert saved["revision"] == 2
    assert saved["document"]["title"] in {"First", "Second"}


@pytest.mark.asyncio
async def test_generations_cannot_be_linked_across_owners(db_session):
    owner = await create_user(db_session)
    other = await create_user(db_session)
    source = await create_source(db_session)
    task = await create_task(db_session, user_id=other["id"], source_id=source["id"])
    project = await projects.create_project(db_session, owner["id"], ProjectDocument(title="Private"))
    with pytest.raises(ValueError):
        await projects.attach_generation(db_session, owner["id"], project["id"], task["id"])
    await db_session.rollback()
    result = await projects.get_project(db_session, owner["id"], project["id"])
    assert result["document"]["task_ids"] == []
    assert result["revision"] == 1


@pytest.mark.asyncio
async def test_generation_attach_does_not_erase_notes(db_session):
    owner = await create_user(db_session)
    source = await create_source(db_session)
    task = await create_task(db_session, user_id=owner["id"], source_id=source["id"])
    project = await projects.create_project(db_session, owner["id"], ProjectDocument(title="Stream", notes="Keep the setup"))
    attached = await projects.attach_generation(db_session, owner["id"], project["id"], task["id"])
    assert attached["document"]["notes"] == "Keep the setup"
    assert attached["document"]["task_ids"] == [task["id"]]


@pytest.mark.asyncio
async def test_removed_generations_do_not_trap_project_edits(db_session):
    owner = await create_user(db_session)
    source = await create_source(db_session)
    task = await create_task(db_session, user_id=owner["id"], source_id=source["id"])
    project = await projects.create_project(db_session, owner["id"], ProjectDocument(
        title="Stream", notes="Keep this brief", task_ids=[task["id"]],
        publications=[{"id": "post", "title": "Planned upload", "task_id": task["id"], "views": 12}],
    ))
    await db_session.execute(text("DELETE FROM tasks WHERE id = :id"), {"id": task["id"]})
    await db_session.commit()
    loaded = await projects.get_project(db_session, owner["id"], project["id"])
    assert loaded["warnings"]
    assert loaded["document"]["task_ids"] == []
    post = loaded["document"]["publications"][0]
    assert post["task_id"] is None and post["views"] == 12
    updated = ProjectDocument.model_validate(loaded["document"])
    updated.notes = "Still editable"
    saved = await projects.save_project(db_session, owner["id"], project["id"], loaded["revision"], updated)
    assert saved["document"]["notes"] == "Still editable"


@pytest.mark.asyncio
async def test_assembly_draft_cannot_reference_another_owners_clip(db_session):
    from tests.fixtures.factories import create_clip
    owner = await create_user(db_session)
    other = await create_user(db_session)
    source = await create_source(db_session)
    task = await create_task(db_session, user_id=other['id'], source_id=source['id'])
    clip = await create_clip(db_session, task_id=task['id'])
    with pytest.raises(ValueError, match='assembly clip'):
        await projects.create_project(db_session, owner['id'], ProjectDocument(title='Private', assemblies=[{'id':'sequence', 'title':'Sequence', 'entries':[{'clip_id':clip['id'], 'title':'Chapter'}]}]))


@pytest.mark.asyncio
async def test_deleted_assembly_input_is_removed_without_losing_sequence_notes(db_session):
    from tests.fixtures.factories import create_clip
    owner = await create_user(db_session)
    source = await create_source(db_session)
    task = await create_task(db_session, user_id=owner['id'], source_id=source['id'])
    clip = await create_clip(db_session, task_id=task['id'])
    project = await projects.create_project(db_session, owner['id'], ProjectDocument(title='Highlights', task_ids=[task['id']], assemblies=[{'id':'sequence', 'title':'The final story', 'entries':[{'clip_id':clip['id'], 'title':'Chapter'}]}]))
    await db_session.execute(text('DELETE FROM generated_clips WHERE id = :id'), {'id':clip['id']}); await db_session.commit()
    loaded = await projects.get_project(db_session, owner['id'], project['id'])
    assert loaded['document']['assemblies'][0]['title'] == 'The final story'
    assert loaded['document']['assemblies'][0]['entries'] == []
    assert loaded['warnings']
    await projects.save_project(db_session, owner['id'], project['id'], loaded['revision'], ProjectDocument.model_validate(loaded['document']))


@pytest.mark.asyncio
async def test_recording_folders_are_project_and_owner_scoped(db_session, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from src.api.routes import projects as routes
    owner = await create_user(db_session)
    other = await create_user(db_session)
    project = await projects.create_project(db_session, owner['id'], ProjectDocument(title='Capture'))
    monkeypatch.setattr(routes, 'get_config', lambda: SimpleNamespace(local_only=True, media_storage='local'))
    monkeypatch.setattr(routes, 'owner', lambda request: request.user)
    folder = await routes.connect_recording_folder(project['id'], routes.ConnectRecordingFolder(path=str(tmp_path), label='Demo recordings'), SimpleNamespace(user=owner['id']), db_session)
    assert (await routes.owned_folder(db_session, owner['id'], project['id'], folder['id']))['label'] == 'Demo recordings'
    with pytest.raises(HTTPException) as error:
        await routes.owned_folder(db_session, other['id'], project['id'], folder['id'])
    assert error.value.status_code == 404
    with pytest.raises(HTTPException):
        await routes.owned_folder(db_session, owner['id'], 'another-project', folder['id'])
    again = await routes.connect_recording_folder(project['id'], routes.ConnectRecordingFolder(path=str(tmp_path), label='Renamed folder'), SimpleNamespace(user=owner['id']), db_session)
    assert again['id'] == folder['id']

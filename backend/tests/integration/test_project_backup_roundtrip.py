"""A backup restores independent database references and renderable local media."""
import hashlib
import json
import shutil
import subprocess
import wave
from pathlib import Path
from uuid import uuid4

import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.config import Config, set_config_override
from src.creator_projects import ProjectDocument
from src.editor_document import EditDocument, editor_dir, render_document
from src.editor_state import editor_key
from src.local_volume import volume_id
from src.project_archive import ArchiveError, unpack_archive
from src.project_backup import snapshot_project, restore_project, validate_backup
from src.repositories import creator_project_repository as projects
from src.repositories.upload_repository import get_stored_upload
from tests.fixtures.factories import create_user, create_source, create_task, create_clip


@pytest.fixture
async def backup_demo(db_session, tmp_path, request):
    config = Config(); config.local_only = True; config.media_storage = "local"
    config.temp_dir = str(tmp_path / "media"); config.output_dir = str(tmp_path / "outputs")
    config.transcription_provider = "whisper"; config.transcription_language = "en"
    config.llm = "ollama:demo-model"; config.rerank_llm = config.llm
    config.ollama_base_url = "http://127.0.0.1:11434/v1"
    set_config_override(config)
    request.addfinalizer(lambda: set_config_override(None))
    root = Path(config.temp_dir); (root / "uploads").mkdir(parents=True, exist_ok=True); (root / "clips").mkdir(exist_ok=True)
    reference = f"upload://{uuid4().hex}.mp4"
    original = root / "uploads" / reference.removeprefix("upload://")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=320x180:r=12:d=4", "-f", "lavfi", "-i", "sine=frequency=330:duration=4", "-c:v", "libx264", "-threads", "2", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(original)], check=True)
    owner = await create_user(db_session)
    other = await create_user(db_session)
    source = await create_source(db_session, source_type="video_url", url=reference)
    task = await create_task(db_session, user_id=owner["id"], source_id=source["id"], source_duration_seconds=4)
    clip = await create_clip(db_session, task_id=task["id"])
    generated = root / "clips" / f"backup-demo-{uuid4().hex}.mp4"; shutil.copy2(original, generated)
    await db_session.execute(text("UPDATE generated_clips SET filename=:filename, file_path=:path, end_time='00:04', duration=4 WHERE id=:id"), {"path": str(generated), "filename": generated.name, "id": clip["id"]})
    await db_session.execute(text("INSERT INTO media_upload_sessions (id,user_id,size,state,video_path,staging_volume) VALUES (:id,:owner,:size,'completed',:reference,:volume)"), {"id": str(uuid4()), "owner": owner["id"], "size": original.stat().st_size, "volume": volume_id(config.temp_dir), "reference": reference})
    directory = editor_dir(config.temp_dir, task["id"], clip["id"], generated.name)
    (directory / "music").mkdir(parents=True)
    shutil.copy2(original, directory / "clean.mp4")
    Image.new("RGB", (1920, 90), "blue").save(directory / "thumbnails.jpg")
    music = directory / "music" / "new.wav"
    with wave.open(str(music), "wb") as output:
        output.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        output.writeframes(b"\x00\x10\x00\x10" * (48000 * 2))
    track = hashlib.sha256(music.read_bytes()).hexdigest(); music.rename(directory / "music" / f"{track}.wav")
    document = EditDocument.model_validate({"segments": [{"id": "whole", "start": 0, "end": 4}], "captions": {"enabled": False}, "framing": {"aspect": "original"}, "music": {"track": track, "name": "Demo music", "duration": 2}})
    asset = {"status": "ready", "width": 320, "height": 180, "duration": 4, "fps": 12, "hasAudio": True, "waveform": []}
    key = editor_key(task["id"], clip["id"], generated.name)
    await db_session.execute(text("INSERT INTO editor_sessions (id,task_id,clip_id,filename,asset,draft,original,draft_revision) VALUES (:id,:task,:clip,:filename,CAST(:asset AS JSONB),CAST(:document AS JSONB),CAST(:document AS JSONB),3)"), {"id": key, "task": task["id"], "clip": clip["id"], "asset": json.dumps(asset), "document": document.model_dump_json(), "filename": generated.name})
    export_id = uuid4().hex
    shutil.copy2(original, directory / f"export-{export_id}.mp4")
    await db_session.execute(text("INSERT INTO editor_jobs (id,session_id,kind,status,progress,request) VALUES (:id,:session,'export','completed',100,CAST(:request AS JSONB))"), {"id": export_id, "session": key, "request": json.dumps({"document": document.model_dump()})})
    await db_session.commit()
    project = await projects.create_project(db_session, owner["id"], ProjectDocument.model_validate({"title": "Portable demo", "sources": [{"id": "recording", "title": "Recording", "url": reference}], "task_ids": [task["id"]], "channel": {"speech_language": "en"}, "publications": [{"id": "post", "title": "Demo post", "task_id": task["id"], "clip_id": clip["id"], "export_id": export_id, "status": "ready"}], "assemblies": [{"id": "sequence", "title": "Highlights", "entries": [{"clip_id": clip["id"], "export_id": export_id, "title": "Reaction"}]}]}))
    await db_session.rollback()
    yield {"config": config, "root": root, "reference": reference, "owner": owner["id"], "other": other["id"], "task": task["id"], "clip": clip["id"], "export": export_id, "project": project, "document": document}
    set_config_override(None)


async def snapshot(sessions, demo):
    async with sessions() as db:
        return await snapshot_project(db, demo["owner"], demo["project"]["id"])


@pytest.mark.asyncio
async def test_backup_restores_music_drafts_exports_and_publication_links_offline(backup_demo, initialized_database, tmp_path, monkeypatch):
    demo = backup_demo; sessions = async_sessionmaker(initialized_database, expire_on_commit=False)
    chapters = [{"start": 0, "title": "Opening"}, {"start": 2, "title": "Reaction"}]
    async with sessions() as db:
        await db.execute(text("UPDATE tasks SET source_metadata=CAST(:metadata AS JSONB) WHERE id=:id"), {"id": demo["task"], "metadata": json.dumps({"chapters": chapters})})
        await db.commit()
    backup, files = await snapshot(sessions, demo)
    output = tmp_path / "project.zip"; files.write(output, backup.model_dump(mode="json"))
    # Simulate a different computer with none of the original media available.
    for name in ("uploads", "clips", "editor"): shutil.rmtree(demo["root"] / name)
    stage = tmp_path / "unpack"; stage.mkdir()
    imported = unpack_archive(output, stage, validate_backup)
    async with sessions() as db:
        restored = await restore_project(db, demo["other"], imported, stage)
        assert restored["id"] != demo["project"]["id"]
        assert restored["document"]["channel"]["speech_language"] == "en"
        post = restored["document"]["publications"][0]
        assert post["task_id"] != demo["task"] and post["clip_id"] != demo["clip"] and post["export_id"] != demo["export"]
        assert restored["document"]["assemblies"][0]["entries"][0]["export_id"] == post["export_id"]
        from src.api.routes import projects as routes
        monkeypatch.setattr(routes, "owner", lambda request: demo["other"])
        history = await routes.project_assemblies(restored["id"], None, db)
        assert history["assemblies"][0]["result"] == {"task_id": post["task_id"], "clip_id": post["clip_id"], "chapters": chapters}
        reference = restored["document"]["sources"][0]["url"]
        assert reference != demo["reference"]
        assert (await get_stored_upload(db, reference)).user_id == demo["other"]
        row = (await db.execute(text("SELECT * FROM editor_sessions WHERE clip_id=:clip"), {"clip": post["clip_id"]})).mappings().one()
        directory = editor_dir(demo["config"].temp_dir, post["task_id"], post["clip_id"], row["filename"])
        assert EditDocument.model_validate(row["draft"]) == demo["document"]
        assert row["draft_revision"] == 3
        assert (directory / f"export-{post['export_id']}.mp4").is_file()
        assert (directory / "music" / f"{demo['document'].music.track}.wav").is_file()
        # No original paths, account records, or old editor IDs are needed to render.
        render_document(directory, "restored-demo", EditDocument.model_validate(row["draft"]), "fast")
        result = directory / "export-restored-demo.mp4"
        assert result.is_file() and result.stat().st_size > 1000
        original = await projects.get_project(db, demo["owner"], demo["project"]["id"])
        assert original["document"] == demo["project"]["document"]
        with pytest.raises(projects.ProjectNotFound):
            await projects.get_project(db, demo["owner"], restored["id"])


@pytest.mark.asyncio
async def test_snapshot_rejects_other_owners_and_active_work(backup_demo, initialized_database):
    demo = backup_demo; sessions = async_sessionmaker(initialized_database, expire_on_commit=False)
    async with sessions() as db:
        with pytest.raises(projects.ProjectNotFound):
            await snapshot_project(db, demo["other"], demo["project"]["id"])
    async with sessions() as db:
        await db.execute(text("UPDATE tasks SET status='processing' WHERE id=:id"), {"id": demo["task"]}); await db.commit()
    with pytest.raises(ArchiveError, match="generations to finish"):
        await snapshot(sessions, demo)


@pytest.mark.asyncio
async def test_restore_failure_rolls_back_records_and_new_media(backup_demo, initialized_database, tmp_path, monkeypatch):
    import src.project_backup as module
    demo = backup_demo; sessions = async_sessionmaker(initialized_database, expire_on_commit=False)
    backup, files = await snapshot(sessions, demo)
    output = tmp_path / "project.zip"; files.write(output, backup.model_dump(mode="json"))
    stage = tmp_path / "unpack"; stage.mkdir(); imported = unpack_archive(output, stage, validate_backup)
    before = {path for path in demo["root"].rglob("*") if path.is_file()}
    original_insert = module._insert
    async def fail_late(db, table, *args, **kwargs):
        if table == "creator_projects": raise ValueError("synthetic failure")
        return await original_insert(db, table, *args, **kwargs)
    monkeypatch.setattr(module, "_insert", fail_late)
    async with sessions() as db:
        with pytest.raises(ValueError, match="synthetic failure"):
            await restore_project(db, demo["other"], imported, stage)
        assert await projects.list_projects(db, demo["other"]) == []
        assert (await db.execute(text("SELECT count(*) FROM tasks WHERE user_id=:owner"), {"owner": demo["other"]})).scalar_one() == 0
    assert {path for path in demo["root"].rglob("*") if path.is_file()} == before


@pytest.mark.asyncio
async def test_restored_review_retains_checkpoint_identity_and_uses_saved_excerpt(backup_demo, initialized_database, tmp_path, monkeypatch):
    from unittest.mock import AsyncMock
    from src.project_reviews import ReviewApproval, approved_segments, saved_review_source
    from src.repositories.task_checkpoint_repository import workflow_checkpoint_key
    from src.workflows.contracts import WorkflowOptions, WorkflowSpec
    from src.youtube_source import TimeMap, TimeSpan, save_time_map
    from src.task_speech import task_speech_scope
    from src.moments import MomentOptions
    from src.services import video_service
    from src.services.video_service import VideoService
    demo = backup_demo; sessions = async_sessionmaker(initialized_database, expire_on_commit=False)
    options = {"instructions": "Keep the demo reaction", "advanced": {"spoken_moments": True, "moment_directed": True, "moment_focus_seconds": 32, "review_candidates": True}}
    source_url = "https://www.youtube.com/watch?v=demoVideo01"
    excerpt = demo["root"] / "directed-sources" / uuid4().hex / "source.mp4"
    excerpt.parent.mkdir(parents=True)
    shutil.copy2(demo["root"] / "uploads" / demo["reference"].removeprefix("upload://"), excerpt)
    save_time_map(excerpt, TimeMap((TimeSpan(30, 34, 0),)))
    transcript = {"words": [{"start": 0, "end": 1000, "text": "Demo"}, {"start": 1100, "end": 2100, "text": "reaction"}], "language_code": "en"}
    excerpt.with_suffix(".transcript_cache.json").write_text(json.dumps(transcript))
    checkpoint = {"transcript": "Demo reaction", "transcript_data": transcript,
                  "review": {"offset": 30, "duration": 4, "segments": [{"start_time": "00:30", "end_time": "00:34", "text": "Demo reaction", "relevance_score": 1}]}, "review_media": str(excerpt)}
    async with sessions() as db:
        source = await create_source(db, url=source_url)
        task = await create_task(db, user_id=demo["owner"], source_id=source["id"], source_duration_seconds=4)
        await db.execute(text("UPDATE tasks SET workflow_options=CAST(:options AS JSONB),source_metadata=CAST(:metadata AS JSONB) WHERE id=:id"), {"id": task["id"], "options": json.dumps(options), "metadata": json.dumps({"transcription_language": "en", "output_format": "original", "add_subtitles": False})})
        await db.execute(text("INSERT INTO task_processing_checkpoints (task_id,input_key,payload) VALUES (:id,'demo-key',CAST(:payload AS JSONB))"), {"id": task["id"], "payload": json.dumps(checkpoint)})
        project = await projects.get_project(db, demo["owner"], demo["project"]["id"])
        document = ProjectDocument.model_validate(project["document"]); document.task_ids.append(task["id"])
        await projects.save_project(db, demo["owner"], project["id"], project["revision"], document)
    backup, files = await snapshot(sessions, demo)
    output = tmp_path / "review.zip"; files.write(output, backup.model_dump(mode="json"))
    excerpt.unlink()
    stage = tmp_path / "review-stage"; stage.mkdir(); imported = unpack_archive(output, stage, validate_backup)
    async with sessions() as db:
        restored = await restore_project(db, demo["other"], imported, stage)
        restored_task = restored["document"]["task_ids"][-1]
        row = (await db.execute(text("SELECT input_key,payload FROM task_processing_checkpoints WHERE task_id=:id"), {"id": restored_task})).mappings().one()
        spec = WorkflowSpec("highlights", WorkflowOptions.from_json(options), "auto")
        with task_speech_scope(demo["config"], {"transcription_language": "en"}) as config:
            assert row["input_key"] == workflow_checkpoint_key(source_url, "youtube", "fast", "auto", config, spec)
            path, _ = saved_review_source(row["payload"], MomentOptions.from_spec(spec))
            assert path != excerpt and path.exists()
            payload = row["payload"]
            approval = ReviewApproval(cuts=[{"index": 0, "start": 30, "end": 34}])
            payload.update(segments=approved_segments(payload, approval), review_approved=True, review_cuts=approval.model_dump())
            for name in ("async_get_youtube_video_info", "detect_moments"):
                monkeypatch.setattr(video_service, name, AsyncMock(side_effect=AssertionError("Saved review must not fetch or analyse again")))
            monkeypatch.setattr(VideoService, "download_video", AsyncMock(side_effect=AssertionError("No download")))
            monkeypatch.setattr(VideoService, "generate_transcript", AsyncMock(side_effect=AssertionError("No retranscription")))
            result = await VideoService.process_video_complete.__wrapped__(url=source_url, source_type="youtube", task_id=restored_task,
                processing_mode="fast", workflow_spec=spec, checkpoint=payload, output_format="original", add_subtitles=False)
            assert Path(result["video_path"]) == path
            assert result["transcript"] == "Demo reaction"

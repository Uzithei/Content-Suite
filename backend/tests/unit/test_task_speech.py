import asyncio
import errno
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.config import get_config, set_config_override
from src.creator_projects import ChannelProfile
from src.task_speech import (
    isolate_speech_source, is_speech_source, resolve_project_speech,
    speech_cache_identity, task_speech_scope, with_task_speech,
)
from src.youtube_source import TimeMap, TimeSpan, load_time_map, save_time_map


@pytest.fixture
def config(tmp_path):
    value = SimpleNamespace(local_only=True, transcription_provider="whisper", transcription_language="hi",
                            whisper_model="turbo", temp_dir=str(tmp_path))
    set_config_override(value)
    yield value
    set_config_override(None)


def test_profile_and_workspace_resolution(config):
    assert ChannelProfile().speech_language == "workspace"
    assert resolve_project_speech({}, config) == "hi"
    assert resolve_project_speech({"speech_language": "auto"}, config) == ""
    assert resolve_project_speech({"speech_language": "en"}, config) == "en"
    config.transcription_language = "en_us"
    assert resolve_project_speech({}, config) == "en"
    with pytest.raises(ValueError):
        ChannelProfile(speech_language="invented")
    config.transcription_provider = "assemblyai"
    assert resolve_project_speech({}, config) is None
    with pytest.raises(ValueError, match="local Whisper"):
        resolve_project_speech({"speech_language": "en"}, config)
    with pytest.raises(ValueError, match="local Whisper"):
        with task_speech_scope(config, {"transcription_language": "en"}):
            pass


@pytest.mark.asyncio
async def test_parallel_jobs_and_threads_do_not_leak_language(config):
    ready = asyncio.Event()
    count = 0
    async def job(language):
        nonlocal count
        with task_speech_scope(config, {"transcription_language": language}) as scoped:
            count += 1
            if count == 2:
                ready.set()
            await ready.wait()
            assert scoped is not config
            assert await asyncio.to_thread(lambda: get_config().transcription_language) == language
            return speech_cache_identity(get_config())
    identities = await asyncio.gather(job("en"), job(""))
    assert identities[0] != identities[1]
    assert get_config() is config
    assert config.transcription_language == "hi"
    with pytest.raises(RuntimeError):
        with task_speech_scope(config, {"transcription_language": "en"}):
            raise RuntimeError("interrupted")
    assert get_config() is config


def test_files_and_sidecars_are_isolated_without_copying_original_bytes(config, tmp_path):
    source = tmp_path / "recording.mp4"
    source.write_bytes(b"original")
    source.with_suffix(".transcript_cache.json").write_text('{"text":"old workspace transcript"}')
    save_time_map(source, TimeMap((TimeSpan(30, 50, 0),)))
    paths = []
    for language in ("en", "hi", ""):
        with task_speech_scope(config, {"transcription_language": language}):
            working = isolate_speech_source(source)
            assert working.stat().st_ino == source.stat().st_ino
            assert is_speech_source(working)
            assert not working.with_suffix(".transcript_cache.json").exists()
            assert load_time_map(working) == load_time_map(source)
            working.with_suffix(".transcript_cache.json").write_text(json.dumps({"language": language}))
            assert isolate_speech_source(source) == working
            assert isolate_speech_source(working) == working
            paths.append(working)
    assert len(set(paths)) == 3
    # Source normalization publishes by rename, so the original inode survives.
    replacement = paths[0].with_suffix(".new")
    replacement.write_bytes(b"normalized")
    replacement.replace(paths[0])
    assert source.read_bytes() == b"original"
    assert paths[1].read_bytes() == b"original"
    assert json.loads(source.with_suffix(".transcript_cache.json").read_text())["text"] == "old workspace transcript"


def test_cross_device_copy_and_directed_sources(config, tmp_path, monkeypatch):
    source = tmp_path / "recording.mp4"
    source.write_bytes(b"original")
    monkeypatch.setattr("src.task_speech.os.link", lambda *_: (_ for _ in ()).throw(OSError(errno.EXDEV, "different device")))
    with task_speech_scope(config, {"transcription_language": "en"}):
        working = isolate_speech_source(source)
        assert working.read_bytes() == source.read_bytes()
        assert working.stat().st_ino != source.stat().st_ino
        assert not list(working.parent.glob(".copy-*"))
        directed = tmp_path / "directed-sources" / "demo" / "source.mp4"
        assert isolate_speech_source(directed) == directed
    assert isolate_speech_source(source) == source


@pytest.mark.asyncio
async def test_legacy_edits_read_persisted_choice_without_mutating_service(config):
    class Service:
        @with_task_speech
        async def edit(self, task_id):
            assert self.config is get_config()
            return self.config.transcription_language
    service = Service()
    service.config, service.db = config, object()
    service.task_repo = SimpleNamespace(get_task_by_id=AsyncMock(return_value={"transcription_language": "en"}))
    assert await service.edit("demo-task") == "en"
    assert service.config is config
    assert get_config().transcription_language == "hi"
    # A later workspace change does not change a resumed job.
    config.transcription_language = "fr"
    assert await service.edit("demo-task") == "en"


def test_analysis_cache_identity_includes_language_and_model(config):
    from src.services.task_service import TaskService
    legacy = TaskService._build_cache_key("upload://demo.mp4", "video_url", "fast")
    keys = []
    for language in ("hi", "en", ""):
        with task_speech_scope(config, {"transcription_language": language}):
            keys.append(TaskService._build_cache_key("upload://demo.mp4", "video_url", "fast"))
    assert len(set([legacy, *keys])) == 4
    config.whisper_model = "base"
    with task_speech_scope(config, {"transcription_language": "hi"}):
        assert TaskService._build_cache_key("upload://demo.mp4", "video_url", "fast") not in keys


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_processing_uses_saved_language_and_restores_context(config, monkeypatch, fail):
    from tests.unit.test_task_service import build_task_service
    service = build_task_service()
    service.config.local_only = True
    service.config.transcription_provider = "whisper"
    service.config.transcription_language = "hi"
    service.config.monetization_enabled = False
    service.task_repo.get_task_by_id.return_value = {"status": "queued", "transcription_language": "en"}
    result = service.video_service.process_video_complete.return_value
    async def pipeline(**kwargs):
        assert get_config().transcription_language == "en"
        assert await asyncio.to_thread(lambda: get_config().transcription_language) == "en"
        if fail:
            raise RuntimeError("demo failure")
        return result
    service.video_service.process_video_complete.side_effect = pipeline
    monkeypatch.setattr(service, "_cleanup_source_video", lambda *args: None)
    if fail:
        with pytest.raises(RuntimeError, match="demo failure"):
            await service.process_task("demo-task", "upload://demo.mp4", "video_url")
    else:
        await service.process_task("demo-task", "upload://demo.mp4", "video_url")
        assert service.clip_repo.create_clip.await_count == 1
    assert service.config.transcription_language == "hi"
    assert get_config() is config


def test_english_only_weights_do_not_silently_ignore_a_language(config):
    config.whisper_model = "base.en"
    assert resolve_project_speech({"speech_language": "en"}, config) == "en"
    with pytest.raises(ValueError, match="English only"):
        resolve_project_speech({"speech_language": "hi"}, config)
    with pytest.raises(ValueError, match="English only"):
        with task_speech_scope(config, {"transcription_language": "hi"}):
            pass

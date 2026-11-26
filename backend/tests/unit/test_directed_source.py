import copy
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src import directed_source
from src.moments import MomentOptions, moment_window, validate_directed_request
from src.youtube_source import TimeMap, TimeSpan, load_time_map, localize_segment


@pytest.mark.parametrize("focus,duration,length,expected", [
    (395, 36000, "auto", (365, 455)), (0, 36000, "short", (0, 90)),
    (395, 36000, "long", (335, 485)), (395, 410, "auto", (320, 410)),
    (5, 20, "auto", (0, 20)),
])
def test_window(focus, duration, length, expected):
    assert moment_window(focus, duration, length) == expected


@pytest.mark.parametrize("focus,duration", [(10, 10), (-1, 10), (0, 0), (1, float("nan"))])
def test_invalid_timestamp(focus, duration):
    with pytest.raises(ValueError, match="inside"):
        moment_window(focus, duration)


def test_directed_requires_description_timestamp_and_detector():
    for options, intent in [(MomentOptions(directed=True), "a joke"),
                            (MomentOptions(spoken=True, directed=True), "a joke"),
                            (MomentOptions(spoken=True, directed=True, focus_seconds=0), " ")]:
        with pytest.raises(ValueError):
            validate_directed_request(options, intent)
    validate_directed_request(MomentOptions(spoken=True, directed=True, focus_seconds=0), "a joke")


def test_original_times_round_trip_without_mutating_checkpoint():
    plan = [{"start_time": "00:20", "end_time": "00:45", "source_ranges": [[20, 45]],
             "keep_ranges": [[20, 45]], "workflow_meta": {"moment_detection": {
                 "focus_seconds": 30, "evidence": [{"at": 30, "reason": "a joke"}]}}}]
    before = copy.deepcopy(plan)
    shifted = directed_source.source_timed_segments(plan, 365)
    assert shifted[0]["source_ranges"] == [[385, 410]]
    assert shifted[0]["workflow_meta"]["moment_detection"]["evidence"][0]["at"] == 395
    assert shifted[0]["workflow_meta"]["moment_detection"]["focus_seconds"] == 395
    assert localize_segment(shifted[0], TimeMap((TimeSpan(365, 455, 0),)))["source_ranges"] == [(20, 45)]
    assert plan == before


def test_direct_download_never_uses_full_or_paid_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(directed_source, "get_config", lambda: SimpleNamespace(temp_dir=tmp_path))
    commands = []
    def fail(command, **kwargs):
        commands.append(command)
        raise subprocess.CalledProcessError(1, command)
    monkeypatch.setattr(directed_source, "run_section_command", fail)
    with pytest.raises(ValueError, match="no full-video or paid fallback"):
        directed_source.materialize_moment_source("https://youtu.be/demoVideo01", None, 365, 455)
    assert len(commands) == 1
    command = commands[0]
    assert command[command.index("--download-sections") + 1] == "*365-455"
    assert "--force-keyframes-at-cuts" in command and "--ignore-config" in command
    assert command[command.index("--proxy") + 1] == ""
    assert not list(tmp_path.rglob("source.mp4"))


def test_download_timeout_terminates_ffmpeg_child_tree(monkeypatch):
    from unittest.mock import MagicMock
    process = MagicMock(pid=12345)
    process.communicate.side_effect = [subprocess.TimeoutExpired("downloader", 600), (b"", b"")]
    monkeypatch.setattr(directed_source.subprocess, "Popen", lambda *args, **kwargs: process)
    killed = []
    monkeypatch.setattr(directed_source.os, "killpg", lambda pid, sig: killed.append(pid))
    with pytest.raises(subprocess.TimeoutExpired):
        directed_source.run_section_command(["downloader"])
    assert killed == [12345]
    assert process.communicate.call_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("source_type", ["youtube", "video_url"])
async def test_pipeline_bounds_before_asr_and_restores_source_times_on_retry(monkeypatch, tmp_path, source_type):
    from src.services import video_service as pipeline
    from src.services import moment_service
    from src.workflows.options import parse_workflow_request

    full = tmp_path / "full.mp4"
    excerpt = tmp_path / "excerpt.mp4"
    full.touch()
    excerpt.touch()
    config = SimpleNamespace(max_video_duration=5400, youtube_download_max_bytes=2000000000,
                             transcription_provider="whisper", max_clips=3, fast_mode_max_clips=3)
    monkeypatch.setattr(pipeline, "get_config", lambda: config)
    monkeypatch.setattr(moment_service, "validate_moment_config", lambda _: None)
    monkeypatch.setattr(pipeline, "async_get_youtube_video_info", AsyncMock(return_value={"duration": 36000}))
    monkeypatch.setattr(pipeline, "cached_full_media", lambda *args: full)
    monkeypatch.setattr(pipeline, "materialize_stored_upload", AsyncMock(return_value=full))
    monkeypatch.setattr(pipeline, "upload_needs_remote_copy", AsyncMock(return_value=False))
    monkeypatch.setattr(pipeline.VideoService, "prepare_source", AsyncMock(side_effect=lambda path: path))
    monkeypatch.setattr(pipeline.VideoService, "_get_file_duration", lambda path: 90 if path == excerpt else 36000)
    extracts = []
    def extract(url, source, start, end, quality, **kwargs):
        extracts.append((source, start, end))
        return excerpt
    monkeypatch.setattr(pipeline, "materialize_moment_source", extract)
    async def asr(path, **kwargs):
        assert path == excerpt and kwargs["focus_seconds"] == 30
        return "A grounded joke."
    transcribe = AsyncMock(side_effect=asr)
    monkeypatch.setattr(pipeline.VideoService, "generate_transcript", transcribe)
    monkeypatch.setattr(pipeline, "load_cached_transcript_data", lambda _: {"words": [{"text": "joke", "start": 30000, "end": 31000}]})
    segments = [{"start_time": "00:20", "end_time": "00:45", "source_ranges": [[20, 45]], "keep_ranges": [[20, 45]]}]
    async def detect(path, data, duration, options, length, limit, *args):
        assert path == excerpt and duration == 90 and options.focus_seconds == 30 and limit == 1
        return SimpleNamespace(summary="Requested moment", key_topics=[]), copy.deepcopy(segments)
    monkeypatch.setattr(pipeline, "detect_moments", detect)
    monkeypatch.setattr(pipeline.VideoService, "_drop_static_segments", lambda path, plan, **kwargs: plan)
    spec = parse_workflow_request({"instructions": "Keep the joke", "workflow_options": {"advanced": {
        "spoken_moments": True, "moment_directed": True, "moment_focus_seconds": 395}}}, "short")
    checkpoint = {}
    async def save(patch):
        checkpoint.update(copy.deepcopy(patch))
    url = "https://youtu.be/demoVideo01" if source_type == "youtube" else "upload://demo.mp4"
    for _ in range(2):
        result = await pipeline.VideoService.process_video_complete.__wrapped__(url, source_type, workflow_spec=spec,
            clip_length="short", checkpoint=checkpoint, checkpoint_callback=save)
        assert result["segments_to_render"][0]["source_ranges"] == [[385, 410]]
        assert checkpoint["segments"][0]["source_ranges"] == [[20, 45]]
        assert load_time_map(excerpt).to_local(395) == 30
    transcribe.assert_awaited_once()
    assert extracts == [(full, 365, 455)] * 2


def test_local_extraction_selects_audio_and_writes_mapping(monkeypatch, tmp_path):
    monkeypatch.setattr(directed_source, "get_config", lambda: SimpleNamespace(temp_dir=tmp_path))
    monkeypatch.setattr(directed_source, "select_audio_stream_index", lambda _: 1)
    monkeypatch.setattr(directed_source, "ffprobe_duration", lambda _: 90)
    original = tmp_path / "original.mp4"
    original.touch()
    commands = []
    def run(command, **kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"media")
    monkeypatch.setattr(directed_source, "run_section_command", run)
    target = directed_source.materialize_moment_source("upload://demo.mp4", original, 365, 455)
    assert "0:a:1" in commands[0]
    assert load_time_map(target).to_original(30) == 395
    assert directed_source.materialize_moment_source("upload://demo.mp4", original, 365, 455) == target
    assert len(commands) == 1


def test_excerpt_transcript_cache_is_separate_from_full_source_and_other_lengths():
    from src.services.task_service import TaskService
    from src.workflows.options import parse_workflow_request

    config = SimpleNamespace(transcription_provider="whisper", whisper_model="turbo", transcription_language="hi")
    request = {"instructions": "Keep the joke", "workflow_options": {"advanced": {
        "spoken_moments": True, "moment_directed": True, "moment_focus_seconds": 395}}}
    short = parse_workflow_request(request, "short")
    long = parse_workflow_request(request, "long")
    assert len({"full", TaskService._build_moment_cache_key("full", short, config),
                TaskService._build_moment_cache_key("full", long, config)}) == 3


@pytest.mark.asyncio
async def test_editor_missing_excerpt_only_fetches_clip_section(monkeypatch, tmp_path):
    from src.services import editor_service, moment_service
    monkeypatch.setattr(moment_service, "validate_moment_config", lambda _: None)
    commands = []
    def materialize(url, source, start, end, quality):
        commands.append((source, start, end))
        return tmp_path / "excerpt.mp4"
    monkeypatch.setattr(directed_source, "materialize_moment_source", materialize)
    service = SimpleNamespace(config=object(), video_service=SimpleNamespace(download_video=AsyncMock()))
    await editor_service._download_editor_source(service, "demo-task", {
        "source_type": "youtube", "source_url": "https://youtu.be/demoVideo01",
        "workflow_options": {"advanced": {"moment_directed": True}},
    }, [(385, 410)], None)
    assert commands == [(None, 385, 410)]
    service.video_service.download_video.assert_not_awaited()

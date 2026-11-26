"""Acceptance, local-only inference, retries, and preserved silent gameplay."""

import copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.moments import Moment, MomentOptions, accepted_moments, clip_bounds
from src.services import moment_service as service
from src.workflows.contracts import WorkflowOptions, WorkflowSpec
from src.workflows.options import parse_workflow_request


def moment(at, detector, score=85):
    return Moment(at, score, detector, "A supported event", "A surprising turn")


@pytest.mark.parametrize("spoken,visual,rule,expected", [
    (False, False, "either", []),
    (True, False, "either", [{"spoken"}]),
    (False, True, "either", [{"visual"}]),
    (True, True, "either", [{"spoken", "visual"}]),
    (True, True, "both", [{"spoken", "visual"}]),
    (True, False, "both", [{"spoken"}]),
])
def test_enabled_detectors_and_acceptance(spoken, visual, rule, expected):
    groups = accepted_moments([moment(20, "spoken")], [moment(24, "visual")], MomentOptions(spoken, visual, rule))
    assert [{m.detector for m in group} for group in groups] == expected


def test_overlapping_padded_clips_do_not_mean_detectors_agree():
    assert clip_bounds(20, 100, 50)[1] > clip_bounds(40, 100, 50)[0]
    assert accepted_moments([moment(20, "spoken")], [moment(40, "visual")], MomentOptions(True, True, "both")) == []


def test_groups_do_not_chain_distant_events():
    groups = accepted_moments([moment(20, "spoken", 99), moment(34, "spoken", 80)],
                              [moment(27, "visual", 90)], MomentOptions(True, True))
    assert len(groups) == 2


def test_nearby_same_detector_evidence_does_not_hide_an_agreeing_event():
    groups = accepted_moments([moment(0, "spoken", 99), moment(4, "spoken", 98)],
                              [moment(11, "visual", 90)], MomentOptions(True, True, "both"))
    assert len(groups) == 1
    assert {m.at for m in groups[0]} == {4, 11}


@pytest.mark.parametrize("at,duration,length,expected", [(1, 100, 30, (0, 30)), (99, 100, 30, (70, 100)), (10, 20, 30, (0, 20))])
def test_clip_bounds_keep_context_inside_source(at, duration, length, expected):
    assert clip_bounds(at, duration, length) == expected


def test_settings_round_trip_and_isolate_plan_fingerprints():
    legacy = parse_workflow_request({}, "auto")
    spec = parse_workflow_request({"workflow_options": {"advanced": {
        "spoken_moments": True, "visual_moments": True, "moment_acceptance": "both",
    }}}, "auto")
    restored = WorkflowSpec("highlights", WorkflowOptions.from_json(spec.options.to_json()).for_workflow("highlights"), "auto")
    assert MomentOptions.from_spec(restored) == MomentOptions(True, True, "both")
    assert spec.fingerprint() == restored.fingerprint() != legacy.fingerprint()
    assert not spec.legacy and legacy.legacy


def config(**overrides):
    values = dict(llm="ollama:local-vision", resolve_ollama_base_url=lambda: "http://127.0.0.1:11434/v1",
                  self_host=True, media_storage="local", transcription_provider="whisper", youtube_download_provider="yt_dlp",
                  youtube_proxy_url="", apify_api_token=None, rapidapi_youtube_api_key=None,
                  youtube_metadata_provider="yt_dlp", resolve_youtube_data_api_key=lambda: None)
    return SimpleNamespace(**{**values, **overrides})


@pytest.mark.parametrize("overrides", [
    {"llm": "openai:hosted"}, {"llm": "ollama:model-cloud"},
    {"resolve_ollama_base_url": lambda: "https://example.com/v1"},
    {"resolve_ollama_base_url": lambda: "http://localhost.example.com/v1"},
    {"transcription_provider": "assemblyai"}, {"apify_api_token": "synthetic-token"},
    {"youtube_proxy_url": "http://example.com"}, {"media_storage": "s3"},
])
def test_hosted_or_paid_routes_are_rejected(overrides):
    with pytest.raises(ValueError):
        service.validate_moment_config(config(**overrides))


def test_local_config_is_accepted():
    service.validate_moment_config(config())


def transcript():
    return {"words": [{"text": "Wow!", "start": 20000, "end": 21000},
                      {"text": "That was unbelievable!", "start": 21000, "end": 23000}]}


@pytest.fixture
def local(monkeypatch):
    from src.media import moment_detection
    monkeypatch.setattr(service, "get_config", config)
    class Client:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, path, **kwargs):
            assert path in {"/api/show", "/api/generate"}
            return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"capabilities": ["vision"]})
    monkeypatch.setattr(service.httpx, "AsyncClient", lambda **kwargs: Client())
    monkeypatch.setattr(moment_detection, "motion_samples", lambda *args: [(20, 10)])
    monkeypatch.setattr(moment_detection, "visual_proposals", lambda *args: [20])
    monkeypatch.setattr(moment_detection, "moment_frames", lambda *args: (["synthetic-image"], [20]))
    async def ask(client, model, schema, instruction, content, images=None):
        if schema is service.SpokenResult:
            return service.SpokenResult(moments=[service.SpokenEvidence(unit_id=1, reaction="surprise", quote="Wow!",
                score=90, reason="Spontaneous surprise", title="Unexpected turn", opening_hook="What a landing")])
        assert "units" not in content  # Visual acceptance is independent.
        return service.VisualResult(scene_type="gameplay", event_visible=True, accepted=True, frame_index=0, score=85, reason="Vehicle lands upside down", title="Unexpected landing")
    mocked = AsyncMock(side_effect=ask)
    monkeypatch.setattr(service, "_ask", mocked)
    return mocked


async def run(options, checkpoint=None, data=None):
    checkpoint = checkpoint if checkpoint is not None else {}
    async def save(patch):
        checkpoint.update(copy.deepcopy(patch))
    return await service.detect_moments(Path("demo.mp4"), transcript() if data is None else data,
        120, options, "short", 3, checkpoint, save)


@pytest.mark.asyncio
async def test_directed_rejects_nearby_reaction_that_does_not_match_request(local):
    with pytest.raises(ValueError, match="No supported moment"):
        await run(MomentOptions(spoken=True, directed=True, focus_seconds=20))
    assert local.await_args.args[4]["directed_request"] is True


@pytest.mark.parametrize("schema", [service.SpokenResult, service.VisualResult])
def test_directed_schema_requires_an_explicit_match_decision_after_evidence(schema):
    response = service.evidence_response_schema(schema, True)
    evidence = response.get("$defs", {}).get("SpokenEvidence", response)
    assert "matches_request" in evidence["required"]
    assert "default" not in evidence["properties"]["matches_request"]
    assert list(evidence["properties"])[-1] == "matches_request"


async def test_both_evidence_persist_and_retry_reuses_completed_calls(local):
    checkpoint = {}
    _, segments = await run(MomentOptions(True, True, "both"), checkpoint)
    assert len(segments) == 1
    assert {m["detector"] for m in segments[0]["workflow_meta"]["moment_detection"]["evidence"]} == {"spoken", "visual"}
    assert segments[0]["keep_ranges"] == segments[0]["source_ranges"]
    assert segments[0]["planned"] is True
    first_calls = local.await_count
    _, retried = await run(MomentOptions(True, True, "both"), checkpoint)
    assert retried == segments and local.await_count == first_calls


async def test_visual_only_accepts_silent_video_without_speech_calls(local):
    _, segments = await run(MomentOptions(False, True), data={})
    assert segments[0]["text"] == ""
    assert local.await_count == 1
    assert local.call_args.args[2] is service.VisualResult


async def test_no_accepted_evidence_has_no_arbitrary_fallback(local):
    local.return_value = service.SpokenResult(moments=[])
    local.side_effect = None
    with pytest.raises(ValueError, match="No moments matched"):
        await run(MomentOptions(True, False))


async def test_fabricated_quote_is_rejected(local):
    local.return_value = service.SpokenResult(moments=[service.SpokenEvidence(unit_id=1, reaction="surprise",
        quote="This quote does not exist", score=99, reason="Invented", title="Invented")])
    local.side_effect = None
    with pytest.raises(ValueError, match="No moments matched"):
        await run(MomentOptions(True, False))


async def test_acceptance_change_invalidates_detection_checkpoint(local):
    checkpoint = {}
    await run(MomentOptions(True, True, "either"), checkpoint)
    count = local.await_count
    await run(MomentOptions(True, True, "both"), checkpoint)
    assert local.await_count > count


def test_visual_sampling_is_bounded_and_spread_across_source():
    from src.media.moment_detection import visual_proposals
    samples = [(second, 100 if second < 60 else 1) for second in range(0, 3600, 2)]
    selected = visual_proposals(samples, 3600, 48)
    assert 0 < len(selected) <= 48
    assert max(selected) > 3500
    assert any(1700 < second < 1900 for second in selected)


def test_spoken_windows_have_overlap_and_keep_all_units():
    data = {"words": [{"text": f"word{n}", "start": n * 1000, "end": (n + 1) * 1000} for n in range(700)]}
    windows = service.spoken_windows(data)
    assert len(windows) > 1
    for before, after in zip(windows, windows[1:]):
        assert before[-1]["id"] == after[0]["id"]
    assert "word699" in windows[-1][-1]["text"]


@pytest.mark.parametrize("subtitles", [False, True])
async def test_visual_pipeline_skips_asr_for_silent_source_and_keeps_planned_ranges(monkeypatch, tmp_path, subtitles):
    from src.services import video_service as video
    path = tmp_path / "silent.mp4"
    path.touch()
    cfg = config(temp_dir=str(tmp_path), max_video_duration=5400, max_clips=3, fast_mode_max_clips=3)
    monkeypatch.setattr(service, "get_config", lambda: cfg)
    monkeypatch.setattr(service, "check_installed_model", AsyncMock())
    monkeypatch.setattr(video, "get_config", lambda: cfg)
    monkeypatch.setattr(video, "materialize_stored_upload", AsyncMock(return_value=path))
    monkeypatch.setattr(video, "upload_needs_remote_copy", AsyncMock(return_value=False))
    monkeypatch.setattr(video.VideoService, "prepare_source", AsyncMock(return_value=path))
    monkeypatch.setattr(video.VideoService, "_get_file_duration", lambda _: 120)
    monkeypatch.setattr(video, "load_cached_transcript_data", lambda _: None)
    transcribe = AsyncMock(side_effect=AssertionError("ASR must not run"))
    analyze = AsyncMock(side_effect=AssertionError("Ordinary highlights must not run"))
    monkeypatch.setattr(video.VideoService, "generate_transcript", transcribe)
    monkeypatch.setattr(video.VideoService, "analyze_transcript", analyze)
    async def threaded(function, *args, **kwargs):
        if function == video.VideoService._drop_static_segments:
            return args[1]
        return None
    monkeypatch.setattr(video, "run_in_thread", threaded)
    segments = [{"planned": True, "start_time": "00:10", "end_time": "00:35",
                 "source_ranges": [[10, 35]], "keep_ranges": [[10, 35]], "text": ""}]
    detector = AsyncMock(return_value=(SimpleNamespace(summary="Visual event", key_topics=[], most_relevant_segments=segments), segments))
    monkeypatch.setattr(video, "detect_moments", detector)
    spec = WorkflowSpec("highlights", WorkflowOptions(advanced={"visual_moments": True}), "short")
    result = await video.VideoService.process_video_complete("upload://silent.mp4", "video_url",
        add_subtitles=subtitles, workflow_spec=spec, clip_length="short")
    assert result["segments_to_render"] == segments
    assert result["transcript"] == ""
    detector.assert_awaited_once()
    transcribe.assert_not_awaited()
    analyze.assert_not_awaited()


async def test_local_lease_releases_after_cancel(tmp_path):
    import asyncio
    cfg = config(temp_dir=str(tmp_path))
    entered = asyncio.Event()
    async def hold():
        async with service.moment_lease(cfg):
            entered.set()
            await asyncio.sleep(60)
    holder = asyncio.create_task(hold())
    await entered.wait()
    holder.cancel()
    with pytest.raises(asyncio.CancelledError):
        await holder
    async with asyncio.timeout(1):
        async with service.moment_lease(cfg):
            pass


async def test_visual_failure_does_not_silently_accept_speech_instead(local):
    original = local.side_effect
    async def fail_visual(*args, **kwargs):
        if args[2] is service.VisualResult:
            raise ValueError("Vision failed")
        return await original(*args, **kwargs)
    local.side_effect = fail_visual
    with pytest.raises(ValueError, match="Vision failed"):
        await run(MomentOptions(True, True, "either"))


@pytest.mark.parametrize("info", [{"remote_model": "hosted", "capabilities": ["vision"]}, {"capabilities": ["completion"]}])
async def test_preflight_rejects_cloud_alias_or_missing_vision(info):
    client = SimpleNamespace(post=AsyncMock(return_value=SimpleNamespace(raise_for_status=lambda: None, json=lambda: info)))
    with pytest.raises(ValueError):
        await service.check_installed_model(client, "local-alias", True)
    client.post.assert_awaited_once_with("/api/show", json={"model": "local-alias"})


def test_hosted_workflow_schema_does_not_offer_local_only_controls(monkeypatch):
    from src.workflows import options
    monkeypatch.setattr(options, "get_config", lambda: SimpleNamespace(self_host=False))
    info = options.workflows_info(frozenset({"highlights"}))
    keys = {setting["key"] for setting in info["workflows"][0]["settings"]}
    assert "max_clips" in keys
    assert not keys & {"spoken_moments", "visual_moments", "moment_acceptance"}


async def test_exact_quote_with_wrong_unit_is_grounded_at_actual_word_time(local):
    quote = "He joined a reality show before the sequel!"
    data = {"words": [{"text": "Here is the setup.", "start": 5000, "end": 7000},
                      {"text": quote, "start": 50000, "end": 53000}]}
    local.side_effect = None
    local.return_value = service.SpokenResult(moments=[service.SpokenEvidence(
        unit_id=1, reaction="funny_reaction", quote=quote, score=85,
        reason="A teasing comparison", title="A surprising comparison")])
    _, segments = await service.detect_moments(Path("demo.mp4"), data, 120, MomentOptions(True, False),
                                               "short", 1, {}, AsyncMock())
    assert segments[0]["source_ranges"][0][0] <= 50 <= segments[0]["source_ranges"][0][1]
    assert segments[0]["workflow_meta"]["moment_detection"]["evidence"][0]["at"] == 50


async def test_menu_image_is_not_accepted_as_a_visual_event(local):
    local.side_effect = None
    local.return_value = service.VisualResult(scene_type="gameplay", event_visible=True, accepted=True, frame_index=0, score=100,
        reason="An amusing picture", title="An encounter").model_copy(update={"scene_type": "menu", "event_visible": False})
    with pytest.raises(ValueError, match="No moments matched"):
        await run(MomentOptions(False, True))


def test_timestamp_focus_cannot_be_overridden_by_unrelated_visual_confidence():
    options = MomentOptions(True, True, "either", focus_seconds=50)
    groups = accepted_moments([moment(50, "spoken", 85)], [moment(81, "visual", 100)], options)
    assert len(groups) == 1
    assert groups[0][0].at == 50


def test_ambiguous_repeated_quote_does_not_jump_to_another_unit():
    data = {"words": [{"text": "Setup.", "start": 0, "end": 1000},
                      {"text": "Wow!", "start": 20000, "end": 21000},
                      {"text": "Wow!", "start": 50000, "end": 51000}]}
    item = service.SpokenEvidence(unit_id=1, reaction="surprise", quote="Wow!", score=90, reason="Surprise", title="Wow")
    assert service.grounded_quote_time(item, service.spoken_windows(data)[0], data["words"]) is None


def test_quote_across_units_is_grounded_without_inventing_words():
    data = {"words": [{"text": "Wait!", "start": 20000, "end": 21000},
                      {"text": "That landed!", "start": 21000, "end": 23000}]}
    item = service.SpokenEvidence(unit_id=1, reaction="surprise", quote="Wait! That landed!", score=90, reason="Surprise", title="Landing")
    assert service.grounded_quote_time(item, service.spoken_windows(data)[0], data["words"]) == 20


async def test_focus_has_no_unrelated_fallback_and_checks_source_bounds(local):
    with pytest.raises(ValueError, match="No supported moment matched"):
        await run(MomentOptions(True, True, focus_seconds=80))
    with pytest.raises(ValueError, match="inside the source"):
        await run(MomentOptions(True, False, focus_seconds=120))


def test_focus_round_trip_preserves_zero():
    spec = parse_workflow_request({"workflow_options": {"advanced": {
        "spoken_moments": True, "moment_focus_seconds": 0,
    }}}, "short")
    assert MomentOptions.from_spec(spec).focus_seconds == 0


@pytest.mark.parametrize("text,expected", [("HDR CALIBRATION Continue Back", True),
    ("Max Brightness 600 Black Levels 50 Paper White 50", True),
    ("UI TEXT SIZE Medium", True), ("Mission started Health 100 Ammo 50", False)])
def test_settings_screen_ocr_gate(monkeypatch, text, expected):
    import base64
    from src.media import moment_detection as media
    monkeypatch.setattr(media.shutil, "which", lambda _: "tesseract")
    monkeypatch.setattr(media.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout=text.encode()))
    _, encoded = media.cv2.imencode(".png", media.np.zeros((10, 10, 3), dtype=media.np.uint8))
    assert media.settings_screen(base64.b64encode(encoded.tobytes()).decode()) is expected


def test_focused_quote_anchors_inside_the_supported_dialogue_not_its_long_setup():
    words = [{"text": "Long setup", "start": 39000, "end": 41000},
             {"text": "and a joke!", "start": 49900, "end": 53000}]
    units = [{"id": 1, "at": 39, "end": 53, "text": "Long setup and a joke!"}]
    item = service.SpokenEvidence(unit_id=1, reaction="funny_reaction", quote="Long setup and a joke!",
                                  score=85, reason="A punchline", title="The joke")
    assert service.grounded_quote_time(item, units, words, focus_seconds=50) == 49.9
    # A requested timestamp outside the quote must not move the evidence there.
    assert service.grounded_quote_time(item, units, words, focus_seconds=80) == 39


@pytest.mark.parametrize("hook_mode,expected", [("off", None), ("brief", "What a landing")])
async def test_gameplay_keeps_the_clip_name_separate_from_optional_opening_hook(local, hook_mode, expected):
    from src.media.render_ranges import burned_hook_title
    _, segments = await run(MomentOptions(spoken=True, hook_mode=hook_mode))
    assert segments[0]["hook_title"] == "Unexpected turn"
    assert burned_hook_title(segments[0]) == expected


def test_overlong_hook_is_omitted_and_explicit_title_opt_out_is_preserved():
    from src.moments import short_opening_hook
    from src.media.render_ranges import burned_hook_title
    assert short_opening_hook("One two three four five six seven") == ""
    assert short_opening_hook("One " + "x" * 50) == ""
    assert short_opening_hook("  A   close call  ") == "A close call"
    assert burned_hook_title({"hook_title": "Library title", "workflow_meta": {
        "opening_hook": "A close call", "burn_hook_title": False}}) is None
    assert burned_hook_title({"hook_title": "Legacy title"}) == "Legacy title"

"""Focused ASR must preserve the source timeline and captions outside its window."""
import copy

from src.media import transcription


def segment(start, end, text):
    return {"start": start, "end": end, "text": text,
            "words": [{"word": text, "start": start, "end": end, "probability": 0.9}]}


def test_repair_replaces_bad_region_and_offsets_new_words_without_mutating_inputs():
    original = {"language": "en", "text": "before repeated after", "segments": [
        segment(2.0, 3.0, "before"), segment(48.0, 51.0, "repeated"), segment(70.0, 71.0, "after"),
    ]}
    replacement = {"segments": [segment(9.5, 12.0, "What a surprise!")]}
    snapshot = copy.deepcopy((original, replacement))
    repaired = transcription.replace_whisper_region(original, replacement, 40.0, 65.0)
    cached = transcription._whisper_result_to_transcript_data(repaired)
    assert [(w["text"], w["start"], w["end"]) for w in cached["words"]] == [
        ("before", 2000, 3000), ("What a surprise!", 49500, 52000), ("after", 70000, 71000),
    ]
    assert "repeated" not in repaired["text"]
    assert (original, replacement) == snapshot


def test_repair_preserves_outside_words_from_segments_crossing_window_edges():
    original = {"segments": [{"start": 35.0, "end": 70.0, "text": "outside bad ending",
        "words": [segment(35.0, 36.0, "outside")["words"][0],
                  segment(45.0, 46.0, "bad")["words"][0],
                  segment(69.0, 70.0, "ending")["words"][0]]}]}
    repaired = transcription.replace_whisper_region(original, {"segments": [segment(10.0, 11.0, "Wow!")]}, 40.0, 65.0)
    assert [(w["word"], w["start"]) for s in repaired["segments"] for w in s["words"]] == [
        ("outside", 35.0), ("Wow!", 50.0), ("ending", 69.0),
    ]


def test_whisper_focus_rechecks_audio_and_writes_source_timed_caption_cache(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from unittest.mock import Mock
    import json

    video = tmp_path / "demo.mp4"
    video.touch()
    model = Mock()
    model.transcribe.side_effect = [
        {"language": "en", "text": "bad", "segments": [segment(48.0, 51.0, "bad")]},
        {"language": "en", "text": "Wow!", "segments": [segment(10.0, 11.0, "Wow!")]},
    ]
    monkeypatch.setattr(transcription, "_get_whisper_model", lambda _: model)
    monkeypatch.setattr(transcription, "_prepare_audio_for_transcription", lambda path: path)
    monkeypatch.setattr(transcription, "select_audio_stream_index", lambda _: 1)
    def extract(command, **kwargs):
        assert command[command.index("-ss") + 1] == "40.0"
        assert command[command.index("-map") + 1] == "0:a:1"
        from pathlib import Path
        Path(command[-1]).touch()
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(transcription, "run_ffmpeg_command", extract)
    monkeypatch.setattr(transcription, "get_config", lambda: SimpleNamespace(
        transcription_provider="whisper", whisper_model="turbo", transcription_language="en_us"))
    transcription.get_video_transcript(video, focus_seconds=50)
    cached = json.loads(video.with_suffix(".transcript_cache.json").read_text())
    assert [(w["text"], w["start"]) for w in cached["words"]] == [("Wow!", 50000)]
    assert model.transcribe.call_args.kwargs["condition_on_previous_text"] is False

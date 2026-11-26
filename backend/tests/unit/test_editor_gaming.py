import json
import shutil
import subprocess

import pytest

from src.editor_document import EditDocument, render_document
from src.editor_gaming import framed_ranges, rebased_zooms


def draft(**changes):
    return EditDocument.model_validate({
        "segments": [{"id": "main", "start": 0, "end": 3}],
        "framing": {"aspect": "original", "fit": "cover"},
        "captions": {"enabled": False},
        "zooms": [{"id": "punch", "start": .5, "end": 1.5, "zoom": 3}],
        **changes,
    })


@pytest.mark.parametrize("change", [
    {"facecam": {"source": {"x": .9, "width": .5}, "target": {}}},
    {"facecam": {"source": {"width": 0}, "target": {}}},
    {"zooms": [{"id": "bad", "start": 0, "end": 4}]},
    {"zooms": [{"id": "bad", "start": 1, "end": 0}]},
    {"zooms": [{"id": "bad", "start": 0, "end": 1, "zoom": float("nan")}]},
    {"zooms": [{"id": "one", "start": 0, "end": 1}, {"id": "two", "start": .5, "end": 2}]},
    {"zooms": [{"id": "same", "start": 0, "end": 1}, {"id": "same", "start": 1, "end": 2}]},
])
def test_invalid_gaming_edits_are_rejected(change):
    with pytest.raises(ValueError):
        draft(**change).validate_duration(3)


def test_zoom_ranges_follow_reordered_cuts_and_repeat_without_mutating_draft():
    doc = draft(segments=[{"id": "late", "start": 1, "end": 2}, {"id": "replay", "start": .5, "end": 1.5}])
    before = doc.model_dump_json()
    assert [(a, b, frame.zoom) for a, b, frame in framed_ranges(doc)] == [(1, 1.5, 3), (1.5, 2, 1), (.5, 1.5, 3)]
    assert [(cue["start"], cue["end"]) for cue in rebased_zooms(doc, 5)] == [(5, 5.5), (6, 7)]
    assert doc.model_dump_json() == before


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg required")
@pytest.mark.parametrize("audio", [True, False])
def test_render_replays_zoom_keeps_facecam_independent_and_preserves_audio(tmp_path, audio):
    command = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
               "color=c=blue:s=320x180:r=30:d=3,drawbox=x=0:y=0:w=80:h=60:color=red:t=fill,drawbox=x=130:y=80:w=40:h=40:color=lime:t=fill"]
    if audio:
        command += ["-f", "lavfi", "-i", "sine=f=440:r=48000:d=3"]
    command += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(tmp_path / "clean.mp4")]
    subprocess.run(command, check=True, capture_output=True)
    doc = draft(segments=[{"id": "main", "start": 0, "end": 2}, {"id": "replay", "start": .5, "end": 1.5}, {"id": "tail", "start": 2, "end": 3}],
                facecam={"source": {"x": 0, "y": 0, "width": .25, "height": .3}, "target": {"x": .65, "y": .05, "width": .3, "height": .3}})
    render_document(tmp_path, "gaming-demo", doc, "reels")
    output = tmp_path / "export-gaming-demo.mp4"
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(output)]))
    assert float(probe["format"]["duration"]) == pytest.approx(4, abs=.07)
    assert any(stream["codec_type"] == "audio" for stream in probe["streams"]) == audio
    for second, zoomed in [(.25, False), (.75, True), (1.75, False), (2.25, True), (3.5, False)]:
        pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(second), "-i", str(output), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        def pixel(x, y):
            offset = (y * 320 + x) * 3
            return pixels[offset:offset + 3]
        camera = pixel(255, 35)
        assert camera[0] > 220 and camera[2] < 30
        gameplay = pixel(120, 110)
        assert gameplay[1 if zoomed else 2] > 220
        assert gameplay[2 if zoomed else 1] < 30

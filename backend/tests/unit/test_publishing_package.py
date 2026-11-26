import json
import shutil
import subprocess
import zipfile

import pytest
from PIL import Image

from src.creator_projects import Publication
from src.publishing_package import build_package, render_thumbnail, subtitles


@pytest.fixture
def video(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg required")
    path = tmp_path / "demo.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=12:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-y", str(path)], check=True)
    return path


def test_package_contains_selected_video_copy_and_rendered_thumbnail(video, tmp_path):
    post = Publication(id="demo-post", title="Unexpected crash", description="The setup and the reaction.", thumbnail={"frame_seconds": 0.5, "title": "THAT WENT WRONG", "color": "#f97316"})
    output = build_package(video, post, tmp_path / "packages", transcript="A real demo transcript")
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {"video.mp4", "thumbnail.jpg", "title.txt", "description.txt", "transcript.txt", "publication.json", "README.txt"}
        assert archive.read("video.mp4") == video.read_bytes()
        assert archive.read("title.txt").decode() == post.title
        metadata = json.loads(archive.read("publication.json"))
        assert metadata["video_version"] == "generated clip"
        assert "id" not in metadata and "file_path" not in metadata
        with Image.open(archive.open("thumbnail.jpg")) as image:
            assert image.size == (1280, 720)
            assert image.getbbox() is not None


def test_thumbnail_outside_video_fails_clearly(video, tmp_path):
    with pytest.raises(ValueError, match="inside the clip"):
        render_thumbnail(video, Publication(id="post", title="Demo", thumbnail={"frame_seconds": 20}), tmp_path / "invalid.jpg")


def test_srt_uses_edited_order_and_timings():
    result = subtitles({"segments": [{"id": "second", "start": 10, "end": 12}, {"id": "first", "start": 0, "end": 2}], "words": [{"id": "a", "start": 0.5, "end": 1, "text": "Setup"}, {"id": "b", "start": 10.2, "end": 10.8, "text": "Payoff"}]})
    assert result.index("Payoff") < result.index("Setup")
    assert "00:00:00,200 --> 00:00:00,800" in result
    assert "00:00:02,500 --> 00:00:03,000" in result


def test_package_preflight_checks_duration(video):
    from src.publishing_package import validate_thumbnail_time
    with pytest.raises(ValueError, match="inside the clip"):
        validate_thumbnail_time(video, Publication(id="post", title="Demo", thumbnail={"frame_seconds": 2}))


def test_long_unbroken_title_wraps_without_overflow():
    from pathlib import Path
    from PIL import ImageDraw, ImageFont
    from src.publishing_package import title_lines
    draw = ImageDraw.Draw(Image.new("RGB", (1280, 720)))
    font = ImageFont.truetype(str(Path(__file__).parents[2] / "fonts" / "TikTokSans-Bold.ttf"), 60)
    text = "W" * 120
    lines = title_lines(text, draw, font)
    assert "".join(lines) == text
    assert all(draw.textlength(line, font=font) <= 1140 for line in lines)


def test_cutout_moves_only_the_traced_subject_and_retains_source_coordinates():
    from PIL import ImageDraw
    from src.creator_projects import Thumbnail
    from src.publishing_package import compose_thumbnail
    frame = Image.new("RGB", (1280, 720), "blue")
    ImageDraw.Draw(frame).rectangle((128, 144, 384, 432), fill="red")
    spec = Thumbnail(template="split", cutout={"points": [[.1, .2], [.3, .2], [.3, .6], [.1, .6]], "x": .75, "y": .5, "height": .6, "outline": False})
    raw = compose_thumbnail(frame, spec, frame_only=True)
    rendered = compose_thumbnail(frame, spec)
    assert raw.getpixel((960, 360)) == (0, 0, 255)
    assert rendered.getpixel((960, 360)) == (255, 0, 0)
    assert rendered.getpixel((1210, 360)) == (0, 0, 255)
    assert rendered.getpixel((50, 50))[2] < 50


@pytest.mark.parametrize("template", ["classic", "split", "headline", "minimal"])
def test_templates_render_complete_design_into_package(video, tmp_path, template):
    post = Publication(id="demo", title="Demo", thumbnail={"title": "WAIT FOR THE REACTION", "template": template, "cutout": {"points": [[.6, .1], [.8, .1], [.8, .5], [.6, .5]]}})
    output = build_package(video, post, tmp_path / "packages")
    with zipfile.ZipFile(output) as archive:
        assert json.loads(archive.read("publication.json"))["thumbnail"] == post.thumbnail.model_dump(mode="json")
        with Image.open(archive.open("thumbnail.jpg")) as image:
            assert image.size == (1280, 720)


@pytest.mark.parametrize("points", [[[0, 0], [.5, .5], [1, 1]], [[0, 0], [2, 0], [0, 1]], [[0, 0], [1, 1]]])
def test_cutout_rejects_invalid_or_empty_shapes(points):
    with pytest.raises(ValueError):
        Publication(id="demo", title="Demo", thumbnail={"cutout": {"points": points}})

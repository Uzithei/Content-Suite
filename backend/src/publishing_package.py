"""Create local thumbnail and publishing files from already-owned media.

This module never uploads, schedules a platform action, or contacts an account.
"""

import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

from .creator_projects import Publication, Thumbnail
from .editor_document import EditDocument, mapped_words


def validate_thumbnail_time(video: Path, post: Publication) -> None:
    from .media.ffmpeg import ffprobe_duration
    if post.thumbnail.frame_seconds >= ffprobe_duration(video):
        raise ValueError("Choose a thumbnail time inside the clip.")


def title_lines(title: str, draw, font, width: int = 1140) -> list[str]:
    """Wrap words, including an unbroken handle or a script without spaces."""
    lines, line = [], ""
    for word in title.split():
        candidate = f"{line} {word}".strip()
        if draw.textlength(candidate, font=font) <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
        line = ""
        for character in word:
            if line and draw.textlength(line + character, font=font) > width:
                lines.append(line)
                line = ""
            line += character
    if line:
        lines.append(line)
    return lines


def compose_thumbnail(frame: Image.Image, spec: Thumbnail, *, frame_only: bool = False) -> Image.Image:
    """One coordinate space for the trace surface, saved design and packaged cover."""
    base = Image.new("RGB", (1280, 720), "#151515")
    picture = ImageOps.fit(frame.convert("RGB"), base.size) if spec.layout == "cover" else ImageOps.contain(frame.convert("RGB"), base.size)
    base.paste(picture, ((1280-picture.width)//2, (720-picture.height)//2))
    if frame_only:
        return base
    subject_source = base.copy()
    overlay = Image.new("RGBA", base.size)
    shade = ImageDraw.Draw(overlay)
    template = spec.template
    title = spec.title.strip()
    if template == "split":
        shade.rectangle((0, 0, 620, 720), fill=(12, 15, 23, 245))
        for x in range(620, 900):
            shade.line([(x, 0), (x, 720)], fill=(12, 15, 23, int(245 * (900-x)/280)))
    elif title and template == "headline":
        for y in range(420):
            shade.line([(0, y), (1280, y)], fill=(0, 0, 0, int(230 * (420-y)/420)))
    elif title:
        for y in range(280, 720):
            shade.line([(0, y), (1280, y)], fill=(0, 0, 0, int(230 * (y-280)/440)))
    base = Image.alpha_composite(base.convert("RGBA"), overlay)
    if spec.cutout:
        cutout = spec.cutout
        mask = Image.new("L", base.size)
        ImageDraw.Draw(mask).polygon([(round(x*1279), round(y*719)) for x, y in cutout.points], fill=255)
        bounds = mask.getbbox()
        if bounds:
            subject = subject_source.convert("RGBA"); subject.putalpha(mask)
            subject = subject.crop(bounds)
            ratio = min(720 * cutout.height / subject.height, 1180 / subject.width)
            subject = subject.resize((max(1, round(subject.width*ratio)), max(1, round(subject.height*ratio))), Image.Resampling.LANCZOS)
            # Padding keeps outline and shadow inside the image at edge placements.
            layer = Image.new("RGBA", (subject.width+32, subject.height+32))
            alpha = Image.new("L", layer.size); alpha.paste(subject.getchannel("A"), (16, 16))
            shadow = Image.new("RGBA", layer.size, (0, 0, 0, 0)); shadow.putalpha(alpha.filter(ImageFilter.GaussianBlur(7)))
            layer.alpha_composite(shadow)
            if cutout.outline:
                border = Image.new("RGBA", layer.size, spec.color)
                border.putalpha(alpha.filter(ImageFilter.MaxFilter(13)))
                layer.alpha_composite(border)
            layer.alpha_composite(subject, (16, 16))
            x = round(max(0, min(1280-layer.width, cutout.x*1280-layer.width/2)))
            y = round(max(0, min(720-layer.height, cutout.y*720-layer.height/2)))
            base.alpha_composite(layer, (x, y))
    if title:
        draw = ImageDraw.Draw(base)
        width = 530 if template == "split" else 1100
        max_lines = 6 if template == "split" else 3
        font_path = Path(__file__).resolve().parent.parent / "fonts" / "TikTokSans-Bold.ttf"
        for size in range(54 if template == "minimal" else 86, 21, -2):
            font = ImageFont.truetype(str(font_path), size)
            lines = title_lines(title, draw, font, width)
            if len(lines) <= max_lines and all(draw.textlength(line, font=font) <= width for line in lines):
                break
        height = len(lines) * (size+12)
        x, y = (68, max(65, (720-height)//2)) if template == "split" else (88, 60 if template == "headline" else 660-height)
        draw.rounded_rectangle((x-30, y, x-18, y+height), radius=6, fill=spec.color)
        for line in lines:
            draw.text((x, y), line, font=font, fill="white", stroke_width=2, stroke_fill="black")
            y += size+12
    return base.convert("RGB")


def render_thumbnail(video: Path, post: Publication, destination: Path, *, frame_only: bool = False) -> None:
    """Extract a frame and compose an editable-spec thumbnail without an AI call."""
    with tempfile.TemporaryDirectory(dir=destination.parent) as working:
        frame = Path(working) / "frame.png"
        command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-ss", str(post.thumbnail.frame_seconds), "-i", str(video), "-frames:v", "1", "-vf", "scale=1280:720:force_original_aspect_ratio=decrease", "-y", str(frame)]
        subprocess.run(command, check=True, capture_output=True, timeout=60)
        if not frame.exists():
            raise ValueError("Choose a thumbnail time inside the clip.")
        with Image.open(frame) as original:
            base = compose_thumbnail(original, post.thumbnail, frame_only=frame_only)
        base.save(destination, "JPEG", quality=92, optimize=True)


def _srt_time(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    seconds, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def subtitles(document: dict | None) -> str | None:
    if not document:
        return None
    words = mapped_words(EditDocument.model_validate(document))
    cues = []
    group = []
    for word in words:
        if group and (len(group) == 4 or word["start"] - group[-1]["end"] > 0.5):
            cues.append(group); group = []
        group.append(word)
    if group:
        cues.append(group)
    return "\n\n".join(f"{index}\n{_srt_time(group[0]['start'])} --> {_srt_time(group[-1]['end'])}\n{' '.join(word['text'] for word in group)}" for index, group in enumerate(cues, 1)) + "\n" if cues else None


def build_package(video: Path, post: Publication, directory: Path, *, transcript: str = "", edit_document: dict | None = None, chapters: list[dict] | None = None) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    size = video.stat().st_size
    if size > 2 * 1024**3:
        raise ValueError("This video exceeds the 2 GB package limit. Download the video separately.")
    if shutil.disk_usage(directory).free < size + 32 * 1024**2:
        raise ValueError("There is not enough free disk space for the package.")
    handle = tempfile.NamedTemporaryFile(dir=directory, suffix=".zip", delete=False)
    output = Path(handle.name); handle.close()
    try:
        with tempfile.TemporaryDirectory(dir=directory) as working:
            thumbnail = Path(working) / "thumbnail.jpg"
            render_thumbnail(video, post, thumbnail)
            with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
                archive.write(video, "video.mp4")
                archive.write(thumbnail, "thumbnail.jpg")
                if chapters:
                    from .media.timeline import seconds_to_mmss
                    archive.writestr("chapters.txt", "\n".join(f"{seconds_to_mmss(item['start'])} {item['title']}" for item in chapters))
                archive.writestr("title.txt", post.title)
                archive.writestr("description.txt", post.description)
                if edit_document:
                    transcript = " ".join(word["text"] for word in mapped_words(EditDocument.model_validate(edit_document)))
                archive.writestr("transcript.txt", transcript)
                srt = subtitles(edit_document)
                if srt:
                    archive.writestr("captions.srt", srt)
                archive.writestr("publication.json", json.dumps({
                    "title": post.title, "description": post.description, "platform": post.platform,
                    "planned_at": post.scheduled_at.isoformat() if post.scheduled_at else None,
                    "opening": post.opening, "variant": post.variant,
                    "video_version": "editor export" if post.export_id else "generated clip",
                    "published_url": post.published_url,
                    "thumbnail": post.thumbnail.model_dump(mode="json"),
                }, ensure_ascii=False, indent=2))
                archive.writestr("README.txt", "Local publishing package\n\nUpload video.mp4 yourself, then paste the title and description.\nThe planned date is a reminder; this package does not schedule or upload anything.\nthumbnail.jpg is a landscape cover; platform thumbnail controls vary.\nThe video is the selected saved version. Unsaved editor changes are not included.\nCaptions.srt is included when the selected editor export has timed words.\n")
        return output
    except BaseException:
        output.unlink(missing_ok=True)
        raise

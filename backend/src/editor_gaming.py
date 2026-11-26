"""Source-timed gaming composition shared by all background editor exports."""

from __future__ import annotations

from typing import TYPE_CHECKING
import uuid

if TYPE_CHECKING:
    from .editor_document import EditDocument, FrameRegion, Framing


def geometry(frame: Framing, sw: int, sh: int, width: int, height: int) -> str:
    scale = (max if frame.fit == "cover" else min)(width / sw, height / sh) * frame.zoom
    rw, rh = max(2, round(sw * scale / 2) * 2), max(2, round(sh * scale / 2) * 2)
    cw, ch = min(width, rw), min(height, rh)
    return (f"scale={rw}:{rh},crop={cw}:{ch}:{(rw - cw) * frame.x}:{(rh - ch) * frame.y},"
            f"pad={width}:{height}:{(width - cw) * frame.x}:{(height - ch) * frame.y}:black,setsar=1")


def pixel_region(region: FrameRegion, width: int, height: int) -> tuple[int, int, int, int]:
    # Even coordinates match yuv420p, and are also used by the browser preview.
    w, h = max(2, int(region.width * width / 2) * 2), max(2, int(region.height * height / 2) * 2)
    x, y = int(region.x * width / 2) * 2, int(region.y * height / 2) * 2
    return min(x, width - w), min(y, height - h), w, h


def framed_ranges(document: EditDocument):
    """Split only render instructions; the editable cuts and caption IDs stay intact."""
    for segment in document.segments:
        boundaries = sorted({segment.start, segment.end, *(
            point for cue in document.zooms for point in (cue.start, cue.end)
            if segment.start < point < segment.end
        )})
        for start, end in zip(boundaries, boundaries[1:]):
            midpoint = (start + end) / 2
            cue = next((cue for cue in document.zooms if cue.start <= midpoint < cue.end), None)
            framing = document.framing.model_copy(update={"zoom": cue.zoom, "x": cue.x, "y": cue.y}) if cue else document.framing
            yield start, end, framing


def rebased_zooms(document: EditDocument, cursor: float = 0) -> list[dict]:
    """Retain each occurrence when cuts become a combined clip's new source."""
    result = []
    for segment in document.segments:
        for cue in document.zooms:
            start, end = max(segment.start, cue.start), min(segment.end, cue.end)
            if end - start >= .04 - 1e-9:
                result.append({**cue.model_dump(), "id": uuid.uuid4().hex,
                               "start": cursor + start - segment.start, "end": cursor + end - segment.start})
        cursor += segment.end - segment.start
    return result


def gaming_graph(document: EditDocument, sw: int, sh: int, width: int, height: int, audio: bool) -> list[str]:
    filters, joins = [], []
    pieces = list(framed_ranges(document))
    for index, (start, end, frame) in enumerate(pieces):
        trim = f"[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS"
        framed = geometry(frame, sw, sh, width, height)
        if document.facecam:
            sx, sy, cw, ch = pixel_region(document.facecam.source, sw, sh)
            tx, ty, tw, th = pixel_region(document.facecam.target, width, height)
            filters += [
                f"{trim},split=2[game{index}][cam{index}]",
                f"[game{index}]{framed}[base{index}]",
                f"[cam{index}]crop={cw}:{ch}:{sx}:{sy},scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},setsar=1[face{index}]",
                f"[base{index}][face{index}]overlay={tx}:{ty}:shortest=1[v{index}]",
            ]
        else:
            filters.append(f"{trim},{framed}[v{index}]")
        joins.append(f"[v{index}]")
        if audio:
            filters.append(f"[0:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS[a{index}]")
            joins.append(f"[a{index}]")
    filters.append("".join(joins) + f"concat=n={len(pieces)}:v=1:a={int(audio)}[video]" + ("[audio]" if audio else ""))
    return filters

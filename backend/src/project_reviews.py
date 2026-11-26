"""Source-time review boundaries and transcript evidence, separate from rendering."""
import copy

from pydantic import Field, model_validator

from .creator_projects import DocumentModel
from .directed_source import source_timed_segments
from .media.timeline import seconds_to_mmss


class ReviewedCut(DocumentModel):
    index: int = Field(ge=0, le=19)
    start: float = Field(ge=0)
    end: float = Field(gt=0)

    @model_validator(mode="after")
    def valid_bounds(self):
        if not 1 <= self.end - self.start <= 150:
            raise ValueError("A reviewed cut must last between 1 and 150 seconds")
        return self


class ReviewApproval(DocumentModel):
    cuts: list[ReviewedCut] = Field(min_length=1, max_length=10)


def transcript_cues(payload: dict) -> list[dict]:
    offset = (payload.get("review") or {}).get("offset", 0)
    words = (payload.get("transcript_data") or {}).get("words") or []
    cues, group = [], []
    for word in words:
        if group and (len(group) >= 12 or (word["start"] - group[-1]["end"]) > 800):
            cues.append(group); group = []
        group.append(word)
    if group:
        cues.append(group)
    return [{"start": group[0]["start"] / 1000 + offset, "end": group[-1]["end"] / 1000 + offset, "text": " ".join(word["text"] for word in group)} for group in cues]


def approved_segments(payload: dict, approval: ReviewApproval) -> list[dict]:
    review = payload["review"]
    offset, duration = review["offset"], review["duration"]
    if len({cut.index for cut in approval.cuts}) != len(approval.cuts):
        raise ValueError("Select each candidate only once")
    segments = []
    for cut in approval.cuts:
        if cut.index >= len(review["segments"]) or cut.start < offset or cut.end > offset + duration:
            raise ValueError("Keep the cut inside the analysed section")
        segment = copy.deepcopy(review["segments"][cut.index])
        segment.update(start_time=seconds_to_mmss(cut.start), end_time=seconds_to_mmss(cut.end),
                       keep_ranges=[[cut.start, cut.end]], source_ranges=[[cut.start, cut.end]],
                       output_offsets=[0.0], range_groups=[0], max_seconds=cut.end-cut.start,
                       planned=True, opening_reviewed=True)
        for key in ("hook_start_time", "hook_end_time"):
            segment.pop(key, None)
        words = (payload.get("transcript_data") or {}).get("words") or []
        segment["text"] = " ".join(word["text"] for word in words if cut.start <= word["start"]/1000 + offset < cut.end)
        segments.append(segment)
    return source_timed_segments(segments, -offset)


def visible_review(payload: dict) -> dict | None:
    review = payload.get("review")
    if not review:
        return None
    if payload.get("review_approved") and payload.get("review_cuts"):
        review = {**review, "segments": source_timed_segments(approved_segments(payload, ReviewApproval.model_validate(payload["review_cuts"])), review["offset"])}
    return review


def saved_review_source(payload: dict, options):
    """Reuse the exact analysed excerpt when approving or restoring a review."""
    from pathlib import Path
    from .config import get_config
    from .directed_source import is_directed_source
    from .youtube_source import load_time_map
    review = payload.get("review")
    if not get_config().local_only or not options.directed or not review or not payload.get("review_media"):
        return None
    path = Path(payload["review_media"])
    if path.is_symlink() or not is_directed_source(path) or not path.is_file():
        return None
    offset, duration = float(review["offset"]), float(review["duration"])
    timeline = load_time_map(path)
    if not timeline or len(timeline.spans) != 1:
        raise ValueError("The reviewed section is missing its original timestamps")
    span = timeline.spans[0]
    if (abs(span.original_start - offset) > .05 or abs(span.original_end - offset - duration) > .5
            or not offset <= options.focus_seconds < offset + duration):
        raise ValueError("The reviewed section does not match this moment")
    return path, (offset, offset + duration)

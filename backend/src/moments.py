"""Evidence and acceptance rules for opt-in gameplay highlights.

Event times, rather than padded clip overlap, decide whether detectors agree.
This module has no model, media, or network dependencies.
"""

from dataclasses import dataclass
import math
from typing import Any

MOMENT_VERSION = "moments-v6"
MATCH_SECONDS = 8.0


@dataclass(frozen=True)
class MomentOptions:
    spoken: bool = False
    visual: bool = False
    acceptance: str = "either"
    focus_seconds: int | None = None
    hook_mode: str = "off"
    directed: bool = False

    @property
    def enabled(self) -> bool:
        return self.spoken or self.visual

    @classmethod
    def from_spec(cls, spec: Any) -> "MomentOptions":
        if spec is None or spec.workflow != "highlights":
            return cls()
        values = spec.options.advanced
        return cls(
            values.get("spoken_moments") is True,
            values.get("visual_moments") is True,
            "both" if values.get("moment_acceptance") == "both" else "either",
            values.get("moment_focus_seconds") if type(values.get("moment_focus_seconds")) is int else None,
            "brief" if values.get("moment_hook") == "brief" else "off",
            values.get("moment_directed") is True,
        )


def moment_window(focus: int, duration: float, clip_length: str = "auto") -> tuple[float, float]:
    """Bound analysis around a source timestamp, with room for setup and payoff."""
    if not math.isfinite(duration) or not 0 <= focus < duration:
        raise ValueError("Choose a timestamp inside the video.")
    before, after = (60, 90) if clip_length == "long" else (30, 60)
    start = min(max(0, focus - before), max(0, duration - before - after))
    return float(start), min(duration, float(start + before + after))


def validate_directed_request(options: MomentOptions, instructions: str) -> None:
    if options.directed and (not options.enabled or options.focus_seconds is None or not instructions.strip()):
        raise ValueError("Clipping a specific moment needs a timestamp, a description, and at least one enabled detector.")


@dataclass(frozen=True)
class Moment:
    at: float
    score: int
    detector: str
    reason: str
    title: str
    opening_hook: str = ""


def short_opening_hook(value: str) -> str:
    """Omit an overlong suggestion rather than truncating it into a false hook."""
    text = " ".join(value.split())
    return text if len(text) <= 48 and len(text.split()) <= 6 else ""


def accepted_moments(spoken: list[Moment], visual: list[Moment], options: MomentOptions) -> list[list[Moment]]:
    """Return ranked evidence groups; never replace an empty result with a guess."""
    selected = (spoken if options.spoken else []) + (visual if options.visual else [])
    selected = [m for m in selected if math.isfinite(m.at) and m.at >= 0 and 0 <= m.score <= 100]
    if options.focus_seconds is not None:
        selected = [m for m in selected if abs(m.at - options.focus_seconds) <= MATCH_SECONDS]
    groups: list[list[Moment]] = []
    selected.sort(key=lambda m: (abs(m.at - options.focus_seconds) if options.focus_seconds is not None else 0,
                                 -m.score, m.at, m.detector))
    used: set[tuple[str, float]] = set()
    for moment in selected:
        identity = (moment.detector, moment.at)
        if identity in used:
            continue
        used.add(identity)
        partner = next((other for other in selected if other.detector != moment.detector
                        and (other.detector, other.at) not in used and abs(other.at - moment.at) <= MATCH_SECONDS), None)
        if partner is not None:
            used.add((partner.detector, partner.at))
        groups.append([moment, partner] if partner else [moment])
    if options.spoken and options.visual and options.acceptance == "both":
        groups = [g for g in groups if {m.detector for m in g} == {"spoken", "visual"}]
    return groups


def clip_bounds(at: float, duration: float, length: float) -> tuple[float, float]:
    """Keep setup before a reaction and its aftermath, including silent action."""
    length = min(duration, length)
    start = min(max(0.0, at - length * 0.4), max(0.0, duration - length))
    return round(start, 3), round(start + length, 3)

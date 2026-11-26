"""Portable creator project documents, validated independently of storage and UI.

Media and generation jobs remain in their existing stores. A project owns intent,
source references, review decisions and planning, never machine-specific paths.
"""

import json
import unicodedata
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Identifier = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")]
Text = Annotated[str, Field(max_length=20000)]


def normalize_glossary_term(text: str) -> str:
    characters = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(char if unicodedata.category(char)[0] in "LMN" else " " for char in characters).split())


class DocumentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Recording(DocumentModel):
    id: Identifier
    title: str = Field(min_length=1, max_length=500)
    url: str = Field(max_length=2000)
    duration: float | None = Field(default=None, gt=0, le=604800)
    notes: Text = ""

    @field_validator("url")
    @classmethod
    def safe_url(cls, value: str) -> str:
        value = value.strip()
        # Imported sources are references only. Existing source validation runs
        # again before a generation is created or any media is downloaded.
        if value.startswith("/uploads/") and ".." not in value:
            return value
        if value.startswith("upload://") and ".." not in value and "\\" not in value and len(value) > 9:
            return value
        url = urlsplit(value)
        if url.scheme not in {"https", "http"} or not url.hostname or url.username or url.password:
            raise ValueError("Use a video URL or an existing uploaded recording")
        return value


class Moment(DocumentModel):
    id: Identifier
    source_id: Identifier
    title: str = Field(min_length=1, max_length=255)
    start: float = Field(ge=0, le=604800)
    end: float = Field(gt=0, le=604800)
    focus: float | None = Field(default=None, ge=0, le=86400)
    intention: str = Field(default="", max_length=500)
    evidence: Text = ""
    status: Literal["unreviewed", "accepted", "rejected"] = "unreviewed"
    detectors: Literal["spoken", "visual", "either", "both"] = "either"

    @model_validator(mode="after")
    def valid_range(self):
        if self.end <= self.start:
            raise ValueError("Moment end must follow its start")
        if self.focus is not None and not self.start <= self.focus < self.end:
            raise ValueError("Focus must be inside the moment")
        return self


class Idea(DocumentModel):
    id: Identifier
    title: str = Field(min_length=1, max_length=255)
    stage: Literal["idea", "planned", "recorded", "editing", "ready", "published"] = "idea"
    outline: Text = ""
    shot_list: Text = ""


class AssemblyEntry(DocumentModel):
    clip_id: Identifier
    export_id: Identifier | None = None
    title: str = Field(min_length=1, max_length=120)


class AssemblyDraft(DocumentModel):
    id: Identifier
    title: str = Field(min_length=1, max_length=200)
    aspect: Literal["landscape", "vertical", "square"] = "landscape"
    entries: list[AssemblyEntry] = Field(default_factory=list, max_length=20)


ThumbnailTemplate = Literal["classic", "split", "headline", "minimal"]
UnitCoordinate = Annotated[float, Field(ge=0, le=1)]


class ThumbnailCutout(DocumentModel):
    points: list[tuple[UnitCoordinate, UnitCoordinate]] = Field(min_length=3, max_length=40)
    x: UnitCoordinate = .75
    y: UnitCoordinate = .55
    height: float = Field(default=.7, ge=.1, le=.95)
    outline: bool = True

    @field_validator("points")
    @classmethod
    def visible_shape(cls, points):
        area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))) / 2
        if area < .0005:
            raise ValueError("Trace a subject with at least three distinct corners")
        return points


class ChannelProfile(DocumentModel):
    name: str = Field(default="", max_length=120)
    language: str = Field(default="auto", max_length=20)
    speech_language: str = "workspace"
    glossary: dict[Annotated[str, Field(min_length=1, max_length=120)], Annotated[str, Field(min_length=1, max_length=120)]] = Field(default_factory=dict, max_length=200)
    caption_template: str = "default"
    brand_color: str = Field(default="#f97316", pattern=r"^#[a-fA-F0-9]{6}$")
    thumbnail_template: ThumbnailTemplate = "classic"


    @field_validator("speech_language")
    @classmethod
    def supported_speech_language(cls, value):
        from .speech_languages import validate_speech_language
        return validate_speech_language(value)

    @field_validator("glossary")
    @classmethod
    def unambiguous_terms(cls, values):
        seen = set()
        for alias, replacement in values.items():
            key = normalize_glossary_term(alias)
            if not key or not replacement.strip() or key in seen:
                raise ValueError("Glossary terms must be nonempty and distinct regardless of capitalization or punctuation")
            seen.add(key)
        return values

    @field_validator("caption_template")
    @classmethod
    def known_template(cls, value):
        from .caption_templates import CAPTION_TEMPLATES
        if value not in CAPTION_TEMPLATES:
            raise ValueError("Unknown caption template")
        return value


class Thumbnail(DocumentModel):
    frame_seconds: float = Field(default=0, ge=0, le=604800)
    title: str = Field(default="", max_length=120)
    color: str = Field(default="#f97316", pattern=r"^#[a-fA-F0-9]{6}$")
    layout: Literal["cover", "fit"] = "fit"
    template: ThumbnailTemplate = "classic"
    cutout: ThumbnailCutout | None = None


class Publication(DocumentModel):
    id: Identifier
    title: str = Field(min_length=1, max_length=255)
    platform: Literal["youtube", "shorts", "tiktok", "instagram"] = "shorts"
    description: Text = ""
    scheduled_at: datetime | None = None
    status: Literal["draft", "ready", "published"] = "draft"
    task_id: Identifier | None = None
    clip_id: Identifier | None = None
    export_id: Identifier | None = None
    thumbnail: Thumbnail = Field(default_factory=Thumbnail)
    published_url: str = Field(default="", max_length=2000)
    opening: str = Field(default="", max_length=500)
    variant: str = Field(default="", max_length=120)
    views: int | None = Field(default=None, ge=0)
    likes: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    average_watch_seconds: float | None = Field(default=None, ge=0)

    @field_validator("scheduled_at")
    @classmethod
    def timezone_required(cls, value):
        if value is not None and value.tzinfo is None:
            raise ValueError("Schedule needs a timezone")
        return value

    @model_validator(mode="after")
    def valid_publication(self):
        if self.export_id and not self.clip_id:
            raise ValueError("An export needs a clip reference")
        if self.published_url:
            url = urlsplit(self.published_url)
            if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
                raise ValueError("Use a public HTTP video URL")
        if self.status == "ready" and not self.clip_id:
            raise ValueError("Choose a clip before marking the publication ready")
        if self.status == "published" and not self.published_url:
            raise ValueError("Add the published URL before marking it published")
        return self


class ProjectDocument(DocumentModel):
    version: Literal[1] = 1
    title: str = Field(min_length=1, max_length=200)
    notes: Text = ""
    sources: list[Recording] = Field(default_factory=list, max_length=250)
    moments: list[Moment] = Field(default_factory=list, max_length=2000)
    ideas: list[Idea] = Field(default_factory=list, max_length=500)
    assemblies: list[AssemblyDraft] = Field(default_factory=list, max_length=50)
    publications: list[Publication] = Field(default_factory=list, max_length=1000)
    task_ids: list[Identifier] = Field(default_factory=list, max_length=1000)
    channel: ChannelProfile = Field(default_factory=ChannelProfile)

    @model_validator(mode="after")
    def valid_references(self):
        if not self.title.strip():
            raise ValueError("Project needs a title")
        for collection in (self.sources, self.moments, self.ideas, self.publications, self.assemblies):
            if len({item.id for item in collection}) != len(collection):
                raise ValueError("Duplicate item identifiers")
        if len(set(self.task_ids)) != len(self.task_ids):
            raise ValueError("Duplicate generation references")
        sources = {source.id: source for source in self.sources}
        for moment in self.moments:
            if moment.source_id not in sources:
                raise ValueError("Moment references a missing recording")
            duration = sources[moment.source_id].duration
            if duration is not None and moment.end > duration:
                raise ValueError("Moment extends beyond its recording")
        for post in self.publications:
            if post.task_id and post.task_id not in self.task_ids:
                raise ValueError("Publication references a generation outside the project")
            if post.clip_id and not post.task_id:
                raise ValueError("A clip reference needs a generation")
        if len(self.model_dump_json().encode()) > 2_000_000:
            raise ValueError("Project exceeds the 2 MB metadata limit")
        return self


def portable_document(document: ProjectDocument) -> dict:
    """Metadata backup: no owner/session credentials or machine-local paths."""
    return {"format": "contentsuite-project", "version": 1, "document": json.loads(document.model_dump_json())}

import pytest
from pydantic import ValidationError

from src.creator_projects import ProjectDocument, portable_document


def document(**patch):
    return ProjectDocument.model_validate({
        "title": "Demo stream", "sources": [{"id": "recording", "title": "Demo", "url": "https://example.com/video.mp4", "duration": 120}],
        "moments": [{"id": "moment", "source_id": "recording", "title": "Reaction", "start": 30, "end": 60, "focus": 45}], **patch,
    })


@pytest.mark.parametrize("patch", [
    {"title": "   "},
    {"sources": []},
    {"moments": [{"id": "m", "source_id": "recording", "title": "Test", "start": 60, "end": 30}]},
    {"moments": [{"id": "m", "source_id": "recording", "title": "Test", "start": 60, "end": 121}]},
    {"moments": [{"id": "m", "source_id": "recording", "title": "Test", "start": 30, "end": 60, "focus": 61}]},
    {"task_ids": ["task", "task"]},
    {"channel": {"caption_template": "invented"}},
    {"publications": [{"id": "post", "title": "Post", "task_id": "missing"}]},
    {"publications": [{"id": "post", "title": "Post", "scheduled_at": "2026-01-01T10:00:00"}]},
])
def test_reject_invalid_document(patch):
    with pytest.raises(ValidationError):
        document(**patch)


@pytest.mark.parametrize("url", ["javascript:alert(1)", "file:///private/file.mp4", "https://user:secret@example.com/a", "upload://../secret.mp4"])
def test_disallow_credentials_and_local_paths(url):
    with pytest.raises(ValidationError):
        document(sources=[{"id": "recording", "title": "Test", "url": url}])


def test_round_trip_backup_preserves_review_without_owner_credentials():
    original = document(channel={"glossary": {"misspelled": "Correct"}})
    exported = portable_document(original)
    assert ProjectDocument.model_validate(exported["document"]) == original
    assert set(exported) == {"format", "version", "document"}
    assert "user_id" not in exported["document"]


def test_upload_references_and_real_caption_presets():
    result = document(sources=[{"id": "recording", "title": "Demo", "url": "upload://demo.mp4"}], channel={"caption_template": "hormozi"})
    assert result.channel.caption_template == "hormozi"

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src import project_sources


@pytest.mark.asyncio
async def test_source_media_checks_owner_before_resolving_disk(monkeypatch):
    monkeypatch.setattr(project_sources, "get_stored_upload", AsyncMock(return_value=SimpleNamespace(user_id="other")))
    monkeypatch.setattr(project_sources, "local_upload_path", lambda path: pytest.fail("must not resolve another owner's file"))
    with pytest.raises(ValueError):
        await project_sources.owned_recording_path(None, "owner", "upload://demo.mp4")


@pytest.mark.asyncio
async def test_source_media_rejects_symlink(monkeypatch, tmp_path):
    target = tmp_path / "private.mp4"; target.write_bytes(b"demo")
    alias = tmp_path / "upload.mp4"; alias.symlink_to(target)
    monkeypatch.setattr(project_sources, "get_stored_upload", AsyncMock(return_value=SimpleNamespace(user_id="owner")))
    monkeypatch.setattr(project_sources, "local_upload_path", lambda path: alias)
    with pytest.raises(FileNotFoundError):
        await project_sources.owned_recording_path(None, "owner", "upload://demo.mp4")

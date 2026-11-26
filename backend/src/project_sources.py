"""Resolve a recording only after checking its stored upload ownership."""
from pathlib import Path

from .media.upload_ingest import local_upload_path
from .repositories.upload_repository import get_stored_upload


async def owned_recording_path(db, owner: str, url: str) -> Path:
    # Legacy /uploads names must still correspond to a completed owned upload.
    reference = "upload://" + url.removeprefix("/uploads/") if url.startswith("/uploads/") else url
    stored = await get_stored_upload(db, reference)
    if stored is None or stored.user_id != owner:
        raise ValueError("This recording is missing or belongs to another workspace")
    path = local_upload_path(reference)
    # Never serve a symlink even if a stale database row points at it.
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError("The recording is no longer available on this computer")
    return path

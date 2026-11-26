from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.project_archive import ArchiveError
from src.project_backup import ProjectBackup, SnapshotFiles, validate_backup


def backup():
    return {
        "project": {"title": "Demo", "task_ids": ["task"], "publications": [{"id": "post", "title": "Post", "task_id": "task", "clip_id": "clip", "export_id": "export", "status": "ready"}]},
        "generations": [{"id": "task", "status": "completed", "source": {"id": "source", "title": "Demo", "url": "https://example.com/demo.mp4"}, "source_type": "youtube", "attributes": {}, "clips": [{"id": "clip", "attributes": {"start_time": "00:00", "end_time": "00:04", "duration": 4, "relevance_score": .9, "clip_order": 0}, "media": {"file": "media/00000000", "extension": ".mp4"}, "session": {"asset": {"status": "ready", "duration": 4, "width": 320, "height": 180, "hasAudio": True}, "draft": {"segments": [{"id": "whole", "start": 0, "end": 4}]}, "original": {"segments": [{"id": "whole", "start": 0, "end": 4}]}, "revision": 2, "clean": "media/00000001", "thumbnails": "media/00000002", "exports": [{"id": "export", "file": "media/00000003", "document": {"segments": [{"id": "whole", "start": 0, "end": 4}]}}]}}]}],
    }


def test_structured_backup_rejects_missing_or_extra_media():
    content = backup(); keys = {f"media/{index:08d}" for index in range(4)}
    assert validate_backup(content, keys).project.title == "Demo"
    for files in (keys - {"media/00000002"}, keys | {"media/00000009"}):
        with pytest.raises(ArchiveError): validate_backup(content, files)


@pytest.mark.parametrize("change", ["missing-task", "missing-clip", "wrong-export", "extra-db-column", "foreign-path", "missing-music", "wrong-layout", "review-without-media"])
def test_inconsistent_references_and_machine_paths_are_rejected(change):
    content = backup(); task = content["generations"][0]; clip = task["clips"][0]
    if change == "missing-task": content["generations"] = []
    elif change == "missing-clip": task["clips"] = []
    elif change == "wrong-export": content["project"]["publications"][0]["export_id"] = "other-export"
    elif change == "extra-db-column": task["attributes"]["user_id"] = "other-owner"
    elif change == "foreign-path": clip["media"]["sidecars"] = {".source_map.json": {"path": "/private/demo.mp4"}}
    elif change == "missing-music": clip["session"]["draft"]["music"] = {"track": "a" * 64, "name": "Demo", "duration": 2}
    elif change == "wrong-layout": clip["session"]["asset"]["hasLayout"] = True
    elif change == "review-without-media": task["checkpoint"] = {"review": {"offset": 0, "duration": 4, "segments": []}}
    with pytest.raises(ValueError): ProjectBackup.model_validate(content)


def test_snapshot_freezes_original_inodes_before_later_edits(tmp_path):
    config = SimpleNamespace(temp_dir=str(tmp_path), output_dir=str(tmp_path / "outputs"))
    source = tmp_path / "source.mp4"; source.write_bytes(b"original")
    files = SnapshotFiles(config); key = files.add(source); files.freeze(tmp_path / "frozen")
    replacement = tmp_path / "new.mp4"; replacement.write_bytes(b"new edit"); replacement.replace(source)
    assert files.files[key].path.read_bytes() == b"original"
    files.write(tmp_path / "backup.zip", {"title": "Demo"})
    assert source.read_bytes() == b"new edit"


def test_snapshot_rejects_unmanaged_files_and_links(tmp_path):
    root = tmp_path / "managed"; root.mkdir()
    config = SimpleNamespace(temp_dir=str(root), output_dir=str(root / "outputs"))
    private = tmp_path / "outside.mp4"; private.write_bytes(b"outside")
    link = root / "link.mp4"; link.symlink_to(private)
    for path in (private, link):
        with pytest.raises(ArchiveError): SnapshotFiles(config).add(path)


@pytest.mark.parametrize("chapters", [{"start": 0}, [{"start": True, "title": "Demo"}], [{"start": 2, "title": "Later"}, {"start": 1, "title": "Earlier"}], [{"start": 0, "title": []}]])
def test_backup_rejects_malformed_chapters(chapters):
    content = backup(); content["generations"][0]["settings"] = {"chapters": chapters}
    with pytest.raises(ValueError, match="chapter"):
        ProjectBackup.model_validate(content)


@pytest.mark.parametrize("damage", ["invalid-wave", "wrong-duration", "invalid-image"])
def test_backup_checks_media_before_restoring(tmp_path, monkeypatch, damage):
    import hashlib
    import wave
    from PIL import Image
    import src.project_backup as module
    content = backup(); session = content["generations"][0]["clips"][0]["session"]
    folder = tmp_path / "media"; folder.mkdir()
    thumbnail = folder / "00000002"
    Image.new("RGB", (32, 18), "blue").save(thumbnail, "JPEG")
    if damage == "invalid-image": thumbnail.write_bytes(b"invalid image")
    music = folder / "00000004"
    with wave.open(str(music), "wb") as audio:
        audio.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\0" * 48000 * 4)
    if damage == "invalid-wave": music.write_bytes(b"invalid wave")
    track = hashlib.sha256(music.read_bytes()).hexdigest()
    session["music"] = {track: "media/00000004"}
    session["draft"]["music"] = {"track": track, "name": "Demo", "duration": 2}
    monkeypatch.setattr(module, "_probe", lambda *args, **kwargs: {"duration": 4, "streams": [{"codec_type": "video", "width": 320, "height": 180}]})
    with pytest.raises(ArchiveError):
        module.validate_media(ProjectBackup.model_validate(content), tmp_path)

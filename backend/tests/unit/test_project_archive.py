import hashlib
import json
import os
import stat
import zipfile
from pathlib import Path

import pytest

from src.project_archive import ArchiveError, ArchiveFiles, unpack_archive


def manifest(data=b"demo"):
    return {"format": "contentsuite-backup", "version": 1, "content": {"title": "Demo"},
            "files": {"media/00000000": {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}}}


def write_zip(path, data=b"demo", meta=None, extra=None):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("manifest.json", json.dumps(meta or manifest(data)))
        archive.writestr("media/00000000", data)
        if extra:
            archive.writestr(*extra)


def validate(content, files):
    assert content == {"title": "Demo"}
    assert files == {"media/00000000"}
    return content


def test_round_trip_streams_exact_bytes_and_deduplicates_paths(tmp_path):
    original = tmp_path / "source.mp4"
    original.write_bytes(b"synthetic video" * 200000)
    selection = ArchiveFiles()
    key = selection.add(original)
    assert selection.add(original) == key
    assert len(selection.files) == 1
    output = tmp_path / "backup.zip"
    progress = []
    selection.write(output, {"title": "Demo"}, progress=lambda done, total: progress.append((done, total)))
    directory = tmp_path / "restore"
    directory.mkdir()
    assert unpack_archive(output, directory, validate) == {"title": "Demo"}
    assert (directory / key).read_bytes() == original.read_bytes()
    assert len(progress) >= 2 and progress[-1] == (original.stat().st_size,) * 2
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {"manifest.json", key}
        assert str(tmp_path) not in archive.read("manifest.json").decode()


@pytest.mark.parametrize("change", ["replace", "append", "unlink", "symlink"])
def test_changed_source_aborts_and_removes_partial_output(tmp_path, change):
    source = tmp_path / "source.mp4"; source.write_bytes(b"original")
    selection = ArchiveFiles(); selection.add(source)
    if change == "replace":
        other = tmp_path / "other.mp4"; other.write_bytes(b"original"); other.replace(source)
    elif change == "append":
        source.write_bytes(b"changed")
    elif change == "unlink":
        source.unlink()
    else:
        source.unlink(); source.symlink_to(tmp_path / "missing")
    with pytest.raises(ArchiveError):
        selection.write(tmp_path / "backup.zip", {"title": "Demo"})
    assert not (tmp_path / "backup.zip").exists()
    assert not list(tmp_path.glob(".backup-*"))


def test_change_during_write_and_existing_destination_are_not_overwritten(tmp_path):
    source = tmp_path / "source.mp4"; source.write_bytes(b"original")
    selection = ArchiveFiles(); selection.add(source)
    with pytest.raises(ArchiveError):
        selection.write(tmp_path / "backup.zip", {}, progress=lambda *_: source.write_bytes(b"changed"))
    output = tmp_path / "backup.zip"; output.write_bytes(b"keep")
    with pytest.raises(ArchiveError, match="already exists"):
        selection.write(output, {})
    assert output.read_bytes() == b"keep"


@pytest.mark.parametrize("entry", ["../escape", "/absolute", "media/../../escape", "unknown", "media/00000000"])
def test_invalid_archive_entries_are_rejected_before_writes(tmp_path, entry):
    output = tmp_path / "backup.zip"
    write_zip(output, extra=(entry, b"bad"))
    stage = tmp_path / "stage"; stage.mkdir()
    with pytest.raises(ArchiveError):
        unpack_archive(output, stage, validate)
    assert list(stage.iterdir()) == []


def test_symlink_entry_and_digest_mismatch_are_rejected(tmp_path):
    output = tmp_path / "backup.zip"
    link = zipfile.ZipInfo("media/00000001"); link.external_attr = (stat.S_IFLNK | 0o777) << 16
    write_zip(output, extra=(link, b"/private"))
    stage = tmp_path / "stage"; stage.mkdir()
    with pytest.raises(ArchiveError, match="unsupported file"):
        unpack_archive(output, stage, validate)
    write_zip(output, data=b"bad!", meta=manifest(b"demo"))
    with pytest.raises(ArchiveError, match="damaged file"):
        unpack_archive(output, stage, validate)


def test_manifest_is_validated_before_extraction_and_limits_are_enforced(tmp_path, monkeypatch):
    output = tmp_path / "backup.zip"; write_zip(output)
    stage = tmp_path / "stage"; stage.mkdir()
    def reject(*args):
        raise ArchiveError("Invalid project references")
    with pytest.raises(ArchiveError, match="references"):
        unpack_archive(output, stage, reject)
    assert list(stage.iterdir()) == []
    monkeypatch.setattr("src.project_archive.MAX_ARCHIVE_BYTES", 3)
    with pytest.raises(ArchiveError, match="limit"):
        unpack_archive(output, stage, validate)
    source = tmp_path / "source.mp4"; source.write_bytes(b"large")
    with pytest.raises(ArchiveError, match="limit"):
        ArchiveFiles().add(source)


def test_file_change_after_open_does_not_package_stale_inode(tmp_path):
    source = tmp_path / "source.mp4"; source.write_bytes(b"original")
    selection = ArchiveFiles(); selection.add(source)
    def replace(*args):
        other = tmp_path / "new.mp4"; other.write_bytes(b"replacement"); os.replace(other, source)
    with pytest.raises(ArchiveError, match="changed"):
        selection.write(tmp_path / "backup.zip", {}, progress=replace)
    assert not (tmp_path / "backup.zip").exists()

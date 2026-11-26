import os
import time

import pytest

from src.recording_folders import copy_recording, fingerprint, recording_file, recording_folder, scan_folder


def test_only_stable_video_files_are_offered_and_imports_are_remembered(tmp_path):
    ready = tmp_path / 'complete.mp4'; ready.write_bytes(b'video'); os.utime(ready, (time.time() - 120,) * 2)
    growing = tmp_path / 'recording.mkv'; growing.write_bytes(b'live')
    (tmp_path / 'notes.txt').write_text('notes')
    (tmp_path / 'linked.mp4').symlink_to(ready)
    results = scan_folder(tmp_path, {'complete.mp4': fingerprint(ready)})
    assert len(results) == 2
    assert next(row for row in results if row['name'] == 'complete.mp4')['imported']
    assert not next(row for row in results if row['name'] == 'recording.mkv')['ready']


def test_copy_preserves_original_and_rejects_growing_or_oversized_file(tmp_path):
    source = tmp_path / 'demo.mp4'; source.write_bytes(b'video')
    destination = tmp_path / 'stored.mp4'
    with pytest.raises(ValueError, match='one minute'):
        copy_recording(source, destination, 100)
    assert not destination.exists()
    os.utime(source, (time.time() - 120,) * 2)
    with pytest.raises(ValueError, match='upload limit'):
        copy_recording(source, destination, 2)
    digest, size = copy_recording(source, destination, 100)
    assert len(digest) == 64 and size == 5
    assert source.read_bytes() == destination.read_bytes() == b'video'


def test_cannot_escape_or_follow_symlinks(tmp_path):
    source = tmp_path / 'demo.mp4'; source.write_bytes(b'demo')
    alias = tmp_path / 'linked.mp4'; alias.symlink_to(source)
    for name in ['../demo.mp4', 'sub/demo.mp4', 'linked.mp4', 'sub\\demo.mp4']:
        with pytest.raises(ValueError): recording_file(tmp_path, name)
    alias_folder = tmp_path / 'link'; alias_folder.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError): recording_folder(str(alias_folder))
    cloud = tmp_path / 'CloudStorage' / 'recordings'; cloud.mkdir(parents=True)
    with pytest.raises(ValueError, match='cloud-sync'): recording_folder(str(cloud))


def test_copy_never_removes_an_existing_destination(tmp_path):
    source = tmp_path / 'demo.mp4'; source.write_bytes(b'demo'); os.utime(source, (time.time() - 120,) * 2)
    with pytest.raises(FileExistsError):
        copy_recording(source, source, 100)
    assert source.read_bytes() == b'demo'

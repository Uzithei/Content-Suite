import os
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from src import workspace_health


def test_cleanup_only_removes_old_generated_packages(tmp_path):
    directory = tmp_path / 'publishing'; directory.mkdir()
    old = directory / 'tmpabcdef.zip'; old.write_bytes(b'old')
    recent = directory / 'tmpcurrent.jpg'; recent.write_bytes(b'new')
    named = directory / 'keep-my-package.zip'; named.write_bytes(b'keep')
    target = tmp_path / 'outside.zip'; target.write_bytes(b'outside')
    alias = directory / 'tmpalias.zip'; alias.symlink_to(target)
    for path in (old, named, target):
        os.utime(path, (time.time() - 9 * 86400,) * 2)
    result = workspace_health.cleanup_packages(tmp_path)
    assert result == {'removed_files': 1, 'freed_bytes': 3}
    assert not old.exists()
    assert recent.exists() and named.exists() and target.exists() and alias.is_symlink()


def test_storage_does_not_follow_external_links(tmp_path):
    source = tmp_path / 'uploads'; source.mkdir()
    (source / 'demo.mp4').write_bytes(b'1234')
    external = tmp_path / 'external'; external.mkdir(); (external / 'secret').write_bytes(b'1234567890')
    (source / 'linked').symlink_to(external, target_is_directory=True)
    status = workspace_health.storage_status(tmp_path)
    category = next(item for item in status['categories'] if item['label'] == 'Original recordings')
    assert category['bytes'] == 4 and category['files'] == 1


@pytest.mark.asyncio
async def test_diagnostics_never_contacts_hosted_model(monkeypatch):
    monkeypatch.delenv('AI_EDIT_MODEL', raising=False)
    settings = SimpleNamespace(llm='openai:example', rerank_llm='openai:example', resolve_ollama_base_url=lambda: 'https://example.com')
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: pytest.fail('must not contact a hosted provider'))
    results = await workspace_health.model_checks(settings)
    assert all(not result['ready'] for result in results)


def test_cleanup_only_removes_expired_generated_backup_archives(tmp_path):
    directory = tmp_path / "project-archives" / ("a" * 64) / "00000000-0000-4000-8000-000000000000"
    directory.mkdir(parents=True)
    old = directory / (("b" * 32) + ".zip"); old.write_bytes(b"old backup")
    current = directory / (("c" * 32) + ".zip"); current.write_bytes(b"current")
    custom = directory / "keep.zip"; custom.write_bytes(b"keep")
    restored = tmp_path / "project-restores" / "demo.mp4"; restored.parent.mkdir(); restored.write_bytes(b"media")
    for path in (old, custom, restored): os.utime(path, (time.time() - 9 * 86400,) * 2)
    assert workspace_health.storage_status(tmp_path)["reclaimable_files"] == 1
    assert workspace_health.cleanup_packages(tmp_path) == {"removed_files": 1, "freed_bytes": 10}
    assert current.exists() and custom.exists() and restored.exists()

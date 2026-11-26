import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from src.local_ai import generate_local_json, local_resource_lease, resolve_local_model
from src.services.social_caption_service import CaptionDraft, generate_social_caption


def config(tmp_path, **patch):
    return SimpleNamespace(llm="ollama:demo-model", temp_dir=str(tmp_path), local_only=True,
                           resolve_ollama_base_url=lambda: "http://127.0.0.1:11434/v1", **patch)


@pytest.mark.parametrize("model,url", [
    ("anthropic:demo", "http://localhost:11434"),
    ("ollama:demo-cloud", "http://localhost:11434"),
    ("ollama:demo", "https://example.com"),
    ("ollama:demo", "http://user:secret@localhost:11434"),
])
def test_local_resolution_rejects_hosted_and_credential_urls(tmp_path, model, url):
    settings = config(tmp_path)
    settings.llm = model
    settings.resolve_ollama_base_url = lambda: url
    with pytest.raises(ValueError):
        resolve_local_model(settings)


async def test_caption_uses_local_model_without_api_key(monkeypatch, tmp_path):
    calls = []
    def handler(request):
        calls.append(request)
        if request.url.path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion"]})
        return httpx.Response(200, json={"message": {"content": '{"caption":"The crash nobody saw coming."}'}})
    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    result = await generate_social_caption("", {"text": "The car crashed and everyone laughed."}, "youtube", config=config(tmp_path))
    assert result == "The crash nobody saw coming."
    assert [request.url.path for request in calls] == ["/api/show", "/api/chat"]
    payload = json.loads(calls[1].content)
    assert payload["model"] == "demo-model"
    assert payload["think"] is False
    assert not calls[1].headers.get("authorization")


async def test_disguised_cloud_model_is_rejected_before_content_is_sent(monkeypatch, tmp_path):
    seen = []
    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"remote_host": "https://example.com"})
    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    with pytest.raises(ValueError, match="Cloud models"):
        await generate_local_json(config(tmp_path), CaptionDraft, "Draft", {"transcript": "private source text"})
    assert seen == [{"model": "demo-model"}]


async def test_resource_lease_serializes_and_releases_on_cancellation(tmp_path):
    settings = config(tmp_path)
    entered = asyncio.Event()
    async def wait_for_resource():
        async with local_resource_lease(settings):
            entered.set()
    async with local_resource_lease(settings):
        waiting = asyncio.create_task(wait_for_resource())
        await asyncio.sleep(0.02)
        assert not entered.is_set()
        waiting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiting
    await asyncio.wait_for(wait_for_resource(), timeout=1)
    assert entered.is_set()


async def test_local_workspace_never_uses_hosted_caption_fallback(tmp_path):
    settings = config(tmp_path)
    settings.llm = "anthropic:demo"
    with pytest.raises(ValueError, match="requires an Ollama"):
        await generate_social_caption("test-key", {"text": "Demo"}, "youtube", config=settings)

"""Local inference shared by project tools and gameplay processing.

Reject hosted endpoints and remote Ollama models before sending source content.
The file lease coordinates processes sharing the local media directory.
"""

import asyncio
import ipaddress
import json
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx


def resolve_local_model(config, model_spec: str | None = None) -> tuple[str, str]:
    spec = model_spec if model_spec is not None else config.llm
    name = spec.removeprefix("ollama:")
    endpoint = urlsplit(config.resolve_ollama_base_url())
    try:
        loopback = ipaddress.ip_address(endpoint.hostname or "").is_loopback
    except ValueError:
        loopback = endpoint.hostname in {"localhost", "host.docker.internal"}
    if (not spec.startswith("ollama:") or not name or "cloud" in name.lower()
            or not loopback or endpoint.scheme not in {"http", "https"}
            or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment):
        raise ValueError("Local AI requires installed Ollama weights and a local OLLAMA_BASE_URL.")
    return name, f"{endpoint.scheme}://{endpoint.netloc}"


@asynccontextmanager
async def local_resource_lease(config, should_cancel=None):
    import fcntl

    directory = Path(config.temp_dir)
    directory.mkdir(parents=True, exist_ok=True)
    # Retain the existing lock name so an older worker and a newer API agree.
    with (directory / ".moment-inference.lock").open("a") as handle:
        while True:
            if should_cancel and await should_cancel():
                raise asyncio.CancelledError()
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(0.25)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


async def generate_local_json(config, schema, instruction: str, content: dict, *, model_spec: str | None = None):
    model, base = resolve_local_model(config, model_spec)
    prompt = json.dumps(content, ensure_ascii=False)
    if len(prompt) > 32000:
        raise ValueError("Choose a smaller transcript section for local AI.")
    async with asyncio.timeout(360), local_resource_lease(config):
        async with httpx.AsyncClient(base_url=base, timeout=180, trust_env=False) as client:
            info = await client.post("/api/show", json={"model": model})
            info.raise_for_status()
            if info.json().get("remote_host") or info.json().get("remote_model"):
                raise ValueError("Cloud models are disabled for local project tools.")
            response = await client.post("/api/chat", json={
                "model": model, "stream": False, "think": False, "keep_alive": "1m",
                "format": schema.model_json_schema(),
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 2048},
                "messages": [{"role": "system", "content": instruction}, {"role": "user", "content": prompt}],
            })
            response.raise_for_status()
            result = response.json()
            if result.get("done_reason") == "length":
                raise ValueError("The local model's response was incomplete. Try a shorter request.")
            return schema.model_validate_json(result["message"]["content"])

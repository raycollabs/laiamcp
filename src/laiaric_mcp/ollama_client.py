"""One call to the Ollama chat API."""
from __future__ import annotations

import json

import httpx

from .config import Settings


class OllamaUnavailable(RuntimeError):
    """Ollama does not answer, or the model is not installed."""


async def chat(settings: Settings, schema: dict, text: str) -> str:
    """Send the documented input format and return the raw model text."""
    body = {
        "model": settings.model,
        "stream": False,
        "options": {"temperature": 0},
        "messages": [{"role": "user", "content": json.dumps({"schema": schema, "text": text})}],
    }
    url = f"{settings.ollama_host}/api/chat"
    try:
        async with httpx.AsyncClient(timeout=settings.timeout_s) as client:
            resp = await client.post(url, json=body)
    except httpx.ConnectError as e:
        raise OllamaUnavailable(
            f"cannot connect to Ollama at {settings.ollama_host}. Start it with 'ollama serve', "
            "or set OLLAMA_HOST."
        ) from e
    except httpx.TimeoutException as e:
        raise OllamaUnavailable(
            f"Ollama did not answer in {settings.timeout_s:.0f}s. Set LAIARIC_TIMEOUT to a larger value."
        ) from e

    if resp.status_code == 404:
        raise OllamaUnavailable(
            f"model '{settings.model}' is not installed. Run: ollama pull {settings.model}"
        )
    if resp.status_code >= 400:
        raise OllamaUnavailable(f"Ollama returned HTTP {resp.status_code}: {resp.text[:300]}")
    return resp.json()["message"]["content"]


async def installed_models(settings: Settings) -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(f"{settings.ollama_host}/api/tags")
            resp.raise_for_status()
    except httpx.HTTPError as e:
        raise OllamaUnavailable(
            f"cannot connect to Ollama at {settings.ollama_host}. Start it with 'ollama serve'."
        ) from e
    return [m["name"] for m in resp.json().get("models", [])]

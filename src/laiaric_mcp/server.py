"""MCP stdio server with the tools `extract` and `health`."""
from __future__ import annotations

import time
from typing import Any

from mcp.server.mcpserver import MCPServer

from . import envelope, ollama_client, schema_check
from .config import load_settings

server = MCPServer(
    name="laiaric",
    title="laiaric-open text to JSON",
    instructions=(
        "Use `extract` to turn unstructured text (tickets, logs, specs, emails) into JSON that "
        "follows a JSON Schema. The model copies values from the text. A value that is not in "
        "the text is null. It runs locally in Ollama."
    ),
    website_url="https://huggingface.co/xeditai/laiaric-open",
)


@server.tool()
async def extract(text: str, schema: dict[str, Any]) -> dict[str, Any]:
    """Extract structured JSON from text with the local laiaric-open model.

    Args:
        text: The source text, such as a bug ticket, a log excerpt or a spec.
        schema: A JSON Schema of type object, or a map of field name to field schema,
            for example {"service": {"type": "string"}, "error_code": {"type": "string"}}.

    Returns:
        data: one value for each schema property (null if the text does not contain it).
        missing: properties that the model did not return.
        notes: the model's short reason or evidence for a field, when it gives one.
        audit: model name, duration and input size.
    """
    settings = load_settings()
    norm = schema_check.normalize_schema(schema)
    text = schema_check.check_text(text)

    t0 = time.perf_counter()
    raw = await ollama_client.chat(settings, norm, text)
    result = envelope.parse(raw, norm)
    return {
        "data": result.data,
        "missing": result.missing,
        "notes": result.notes,
        "audit": {
            "model": settings.model,
            "duration_ms": round((time.perf_counter() - t0) * 1000),
            "text_chars": len(text),
            "fields": len(norm["properties"]),
        },
    }


@server.tool()
async def health() -> dict[str, Any]:
    """Check that Ollama runs and that the laiaric-open model is installed."""
    settings = load_settings()
    models = await ollama_client.installed_models(settings)
    wanted = settings.model if ":" in settings.model else settings.model + ":latest"
    ok = wanted in models
    return {
        "ollama_host": settings.ollama_host,
        "model": settings.model,
        "model_installed": ok,
        "hint": None if ok else f"Run: ollama pull {settings.model}",
    }


def main() -> None:
    server.run("stdio")

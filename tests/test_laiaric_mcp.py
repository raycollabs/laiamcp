"""Tests for laiaric-mcp. The live test runs only when Ollama has the model."""
import asyncio

import httpx
import pytest

from laiaric_mcp import envelope, ollama_client, schema_check, server
from laiaric_mcp.config import Settings, load_settings

TRIAGE_LOG = (
    "2026-11-30T02:14:07Z payments-api ERROR E_DB_POOL_EXHAUSTED: could not acquire connection "
    "within 30000ms (pool size 20, active 20, waiting 143). Upstream: checkout-web retries x3."
)


class TestSchemaCheck:
    def test_rejects_non_object_schema(self):
        with pytest.raises(schema_check.SchemaError, match="object"):
            schema_check.normalize_schema({"type": "string"})

    def test_accepts_property_map(self):
        out = schema_check.normalize_schema({"service": {"type": "string"}})
        assert out["type"] == "object"
        assert "service" in out["properties"]
        assert out["required"] == ["service"]

    def test_rejects_oversize_text(self):
        with pytest.raises(schema_check.SchemaError, match="limit"):
            schema_check.check_text("x" * (schema_check.MAX_TEXT_CHARS + 1))


class TestEnvelope:
    SCHEMA = {"type": "object", "properties": {"service": {}, "region": {}}}

    def test_flattens_fields_envelope(self):
        raw = '{"fields": {"service": {"value": "payments-api", "reason": "first token"}, "region": {"value": null}}}'
        r = envelope.parse(raw, self.SCHEMA)
        assert r.data == {"service": "payments-api", "region": None}
        assert r.missing == []
        assert r.notes == {"service": "first token"}

    def test_reports_missing_keys(self):
        r = envelope.parse('{"fields": {"service": {"value": "payments-api"}}}', self.SCHEMA)
        assert r.missing == ["region"]
        assert r.data["region"] is None

    def test_rejects_invalid_json(self):
        with pytest.raises(envelope.EnvelopeError) as exc:
            envelope.parse("not json", self.SCHEMA)
        assert exc.value.raw == "not json"


class TestOllamaClient:
    def test_unreachable_host_message(self):
        s = Settings(ollama_host="http://127.0.0.1:9", model="xeditai/laiaric-open", timeout_s=5)
        with pytest.raises(ollama_client.OllamaUnavailable, match="ollama serve"):
            asyncio.run(ollama_client.chat(s, {"type": "object", "properties": {"a": {}}}, "text"))


class TestServer:
    def test_tools_are_registered(self):
        tools = asyncio.run(server.server.list_tools())
        names = {t.name for t in tools}
        assert names == {"extract", "health"}
        extract = next(t for t in tools if t.name == "extract")
        assert set(extract.input_schema["required"]) == {"text", "schema"}


def _model_ready() -> bool:
    s = load_settings()
    try:
        tags = httpx.get(f"{s.ollama_host}/api/tags", timeout=3).json()
    except Exception:
        return False
    return any(m["name"].startswith(s.model) for m in tags.get("models", []))


@pytest.mark.skipif(not _model_ready(), reason="Ollama is not running or the model is not installed")
class TestLive:
    def test_live_failure_triage(self):
        out = asyncio.run(server.extract(
            text=TRIAGE_LOG,
            schema={"service": {"type": "string"}, "error_code": {"type": "string"}},
        ))
        assert out["data"]["service"] == "payments-api"
        assert out["data"]["error_code"] == "E_DB_POOL_EXHAUSTED"
        assert out["audit"]["model"] == "xeditai/laiaric-open"

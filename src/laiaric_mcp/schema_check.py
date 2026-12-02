"""Input checks that run before the model call."""
from __future__ import annotations

import json
from typing import Any

MAX_PROPERTIES = 64
MAX_TEXT_CHARS = 24_000  # About 6k tokens. The model context is 8k tokens.


class SchemaError(ValueError):
    """The caller sent a schema or text that the model cannot use."""


def normalize_schema(schema: Any) -> dict:
    """Return a JSON Schema of type object.

    Accepts a full object schema, a property map such as
    {"service": {"type": "string"}}, or a JSON string of either one.
    """
    if isinstance(schema, str):
        try:
            schema = json.loads(schema)
        except json.JSONDecodeError as e:
            raise SchemaError(f"schema is not valid JSON: {e}") from e
    if not isinstance(schema, dict) or not schema:
        raise SchemaError("schema must be a non-empty JSON object")

    if "properties" in schema or schema.get("type") is not None:
        if schema.get("type", "object") != "object":
            raise SchemaError("schema must be an object schema (type: object) with properties")
        props = schema.get("properties")
        if not isinstance(props, dict) or not props:
            raise SchemaError("schema.properties must be a non-empty object")
        out = dict(schema)
        out["type"] = "object"
    else:
        # A bare property map.
        if not all(isinstance(v, dict) for v in schema.values()):
            raise SchemaError(
                "schema must be a JSON Schema object, or a map of field name to field schema"
            )
        out = {"type": "object", "properties": schema}

    if len(out["properties"]) > MAX_PROPERTIES:
        raise SchemaError(f"schema has {len(out['properties'])} properties; the limit is {MAX_PROPERTIES}")
    out.setdefault("required", list(out["properties"]))
    return out


def check_text(text: Any) -> str:
    if not isinstance(text, str) or not text.strip():
        raise SchemaError("text must be a non-empty string")
    if len(text) > MAX_TEXT_CHARS:
        raise SchemaError(
            f"text has {len(text)} characters; the limit is {MAX_TEXT_CHARS}. Split the text into parts."
        )
    return text

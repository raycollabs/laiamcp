"""Parse the model output and turn it into a flat result."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


class EnvelopeError(ValueError):
    """The model output is not usable JSON."""

    def __init__(self, message: str, raw: str):
        super().__init__(message)
        self.raw = raw


@dataclass
class Extraction:
    data: dict[str, Any]
    missing: list[str] = field(default_factory=list)
    unexpected: list[str] = field(default_factory=list)
    notes: dict[str, str] = field(default_factory=dict)


def _strip_fence(raw: str) -> str:
    s = raw.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else ""
        if s.rstrip().endswith("```"):
            s = s.rstrip()[:-3]
    return s.strip()


def parse(raw: str, schema: dict) -> Extraction:
    """Convert {"fields": {k: {"value": v, ...}}} (or a flat object) to Extraction."""
    try:
        obj = json.loads(_strip_fence(raw))
    except json.JSONDecodeError as e:
        raise EnvelopeError(f"model output is not valid JSON: {e}", raw) from e
    if not isinstance(obj, dict):
        raise EnvelopeError("model output is not a JSON object", raw)

    fields = obj.get("fields") if isinstance(obj.get("fields"), dict) else obj
    keys = list(schema["properties"])
    data: dict[str, Any] = {}
    notes: dict[str, str] = {}
    for k in keys:
        if k not in fields:
            data[k] = None
            continue
        item = fields[k]
        if isinstance(item, dict) and "value" in item:
            data[k] = item["value"]
            note = item.get("evidence") or item.get("reason")
            if isinstance(note, str) and note:
                notes[k] = note
        else:
            data[k] = item
    return Extraction(
        data=data,
        missing=[k for k in keys if k not in fields],
        unexpected=[k for k in fields if k not in schema["properties"]],
        notes=notes,
    )

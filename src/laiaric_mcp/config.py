"""Runtime settings. The environment is the only source."""
from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_HOST = "http://localhost:11434"
DEFAULT_MODEL = "xeditai/laiaric-open"
DEFAULT_TIMEOUT_S = 120.0


@dataclass(frozen=True)
class Settings:
    ollama_host: str
    model: str
    timeout_s: float


def load_settings() -> Settings:
    host = os.environ.get("OLLAMA_HOST", DEFAULT_HOST).strip() or DEFAULT_HOST
    # Ollama itself accepts OLLAMA_HOST without a scheme, such as "0.0.0.0:11434".
    if "://" not in host:
        host = "http://" + host
    try:
        timeout = float(os.environ.get("LAIARIC_TIMEOUT", DEFAULT_TIMEOUT_S))
    except ValueError:
        timeout = DEFAULT_TIMEOUT_S
    return Settings(
        ollama_host=host.rstrip("/"),
        model=os.environ.get("LAIARIC_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
        timeout_s=timeout if timeout > 0 else DEFAULT_TIMEOUT_S,
    )

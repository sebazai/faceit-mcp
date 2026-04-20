"""Runtime configuration for the FACEIT MCP server."""

from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass


BASE_URL = "https://open.faceit.com/data/v4"


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    base_url: str = BASE_URL
    timeout_seconds: float = 30.0


def load_settings() -> Settings:
    return Settings(
        api_key=os.environ.get("FACEIT_API_KEY") or None,
        base_url=os.environ.get("FACEIT_API_BASE_URL", BASE_URL),
        timeout_seconds=float(os.environ.get("FACEIT_API_TIMEOUT", "30")),
    )

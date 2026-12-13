"""Gemini configuration from backend environment only (never exposed to React)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Load w_backend/.env if present (does not override already-set process env).
try:
    from dotenv import load_dotenv

    _env_path = Path(__file__).resolve().parents[2] / ".env"
    if _env_path.is_file():
        load_dotenv(_env_path, override=False)
except ImportError:
    pass


@dataclass(frozen=True)
class GeminiSettings:
    api_key: str | None
    model: str
    timeout_seconds: float
    max_requests_per_minute: int
    enabled: bool


def get_gemini_settings() -> GeminiSettings:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if api_key is not None:
        api_key = api_key.strip() or None
    model = (os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash").strip()
    timeout = float(os.environ.get("GEMINI_TIMEOUT_SECONDS") or "20")
    rpm = int(os.environ.get("GEMINI_MAX_REQUESTS_PER_MINUTE") or "30")
    return GeminiSettings(
        api_key=api_key,
        model=model,
        timeout_seconds=max(3.0, timeout),
        max_requests_per_minute=max(1, rpm),
        enabled=api_key is not None,
    )

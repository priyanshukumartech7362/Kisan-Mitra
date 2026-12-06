"""Central configuration for Kisan_mitra (Kisan Mitra)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List

APP_NAME = "Kisan_mitra"
UI_DISPLAY_NAME = "Kisan Mitra"
PROMPT_VERSION = os.getenv("KISAN_PROMPT_VERSION", "v1.0.0")

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = Path(os.getenv("KISAN_CACHE_DIR", str(BASE_DIR / ".kisan_cache")))

# Models & Providers (kept in config / env vars, never hard-coded in callers)
PRIMARY_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "gemini-3.1-flash-lite")
FALLBACK_PROVIDER = os.getenv("FALLBACK_PROVIDER", "gemini")  # gemini | groq | openrouter
GROQ_MODEL = os.getenv("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "google/gemma-3-27b-it:free")

# Weather & Safety Thresholds (must be validated by KVK/agronomist before field use)
RAIN_THRESHOLD = int(os.getenv("RAIN_THRESHOLD", "60"))
WIND_THRESHOLD = int(os.getenv("WIND_THRESHOLD", "15"))
WEATHER_TIMEOUT_SEC = float(os.getenv("WEATHER_TIMEOUT_SEC", "8"))
LLM_TIMEOUT_SEC = float(os.getenv("LLM_TIMEOUT_SEC", "20"))

# Image preprocessing
MAX_IMAGE_SIDE = int(os.getenv("MAX_IMAGE_SIDE", "1024"))
JPEG_QUALITY = int(os.getenv("JPEG_QUALITY", "85"))

# Languages: Hindi and English enabled by default; Marathi & Punjabi via config only
ALL_LANGUAGES: Dict[str, Dict[str, str]] = {
    "hi": {"name": "Hindi", "native_name": "हिन्दी", "script": "devanagari", "tts_lang": "hi", "speech_bcp47": "hi-IN"},
    "en": {"name": "English", "native_name": "English", "script": "latin", "tts_lang": "en", "speech_bcp47": "en-IN"},
    "mr": {"name": "Marathi", "native_name": "मराठी", "script": "devanagari", "tts_lang": "mr", "speech_bcp47": "mr-IN"},
    "pa": {"name": "Punjabi", "native_name": "ਪੰਜਾਬੀ", "script": "gurmukhi", "tts_lang": "pa", "speech_bcp47": "pa-IN"},
}

DEFAULT_LANGUAGE_CODES: List[str] = ["hi", "en"]


def get_enabled_languages() -> List[str]:
    """Return enabled language codes. Marathi/Punjabi require explicit config."""
    raw = os.getenv("KISAN_LANGUAGES", "")
    if raw.strip():
        codes = [c.strip().lower() for c in raw.split(",") if c.strip().lower() in ALL_LANGUAGES]
        if codes:
            return codes
    if os.getenv("ENABLE_EXTRA_LANGUAGES", "").lower() in {"1", "true", "yes"}:
        return ["hi", "en", "mr", "pa"]
    return list(DEFAULT_LANGUAGE_CODES)


def get_secret(key: str, default: str = "") -> str:
    """Read secret from environment variables first, then st.secrets if available."""
    env_val = os.getenv(key, "").strip()
    if env_val:
        return env_val
    try:
        import streamlit as st  # type: ignore

        if hasattr(st, "secrets") and key in st.secrets:
            val = str(st.secrets[key]).strip()
            if val:
                return val
    except Exception:
        pass
    return default

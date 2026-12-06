"""Disk cache keyed by sha256(image_bytes) + language + district + PROMPT_VERSION."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional

from src.config import CACHE_DIR, DATA_DIR, PROMPT_VERSION

DEMO_CACHE_DIR = DATA_DIR / "demo_cache"


def make_cache_key(
    image_bytes: bytes,
    language: str,
    district: str,
    prompt_version: str = PROMPT_VERSION,
) -> str:
    """Compute deterministic cache key."""
    img_hash = hashlib.sha256(image_bytes).hexdigest()
    raw = f"{img_hash}:{language.strip().lower()}:{district.strip().lower()}:{prompt_version}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get_cached_result(
    key: str,
    cache_dir: Path = CACHE_DIR,
) -> Optional[Dict[str, Any]]:
    """Load cached pipeline result if present and valid JSON."""
    candidates = [cache_dir / f"{key}.json"]
    if cache_dir == CACHE_DIR:
        candidates.append(DEMO_CACHE_DIR / f"{key}.json")

    for path in candidates:
        if not path.exists():
            continue
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and "reason_json" in data and "flags" in data:
                return data
        except Exception:
            continue
    return None


def save_cached_result(
    key: str,
    result: Dict[str, Any],
    cache_dir: Path = CACHE_DIR,
) -> Path:
    """Persist pipeline result to disk cache."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{key}.json"
    with path.open("w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    return path

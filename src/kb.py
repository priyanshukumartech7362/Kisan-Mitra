"""Curated knowledge-pack loader and lookup (Tomato only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from src.config import DATA_DIR

DEFAULT_KB_PATH = DATA_DIR / "knowledge_pack.json"


def load_knowledge_pack(path: Path = DEFAULT_KB_PATH) -> List[Dict[str, Any]]:
    """Load all knowledge-pack entries from disk."""
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError("knowledge_pack.json must contain a JSON array")
    return data


def lookup(
    query: str = "",
    crop: str = "tomato",
    max_results: int = 3,
    path: Path = DEFAULT_KB_PATH,
) -> List[Dict[str, Any]]:
    """Return up to `max_results` matching knowledge-pack entries.

    If `crop` is provided and not tomato/unknown, still check aliases or return
    empty if clearly another crop; for tomato or empty crop, rank by keyword overlap.
    """
    entries = load_knowledge_pack(path)
    crop_norm = (crop or "").strip().lower()
    if crop_norm and crop_norm not in {"tomato", "टमाटर", "टोमॅटो", "ਟਮਾਟਰ", "unknown", ""}:
        return []

    q_norm = (query or "").strip().lower()
    if not q_norm:
        # Provide top 3 priority disease entries first for visual grounding context
        return entries[:max_results]

    scored: List[tuple[int, Dict[str, Any]]] = []
    tokens = [tok for tok in q_norm.replace(",", " ").split() if len(tok) > 1]
    for entry in entries:
        haystack_parts = [
            entry.get("id", ""),
            entry.get("issue", ""),
            " ".join(entry.get("aliases", [])),
            " ".join(entry.get("symptoms", [])),
        ]
        haystack = " ".join(haystack_parts).lower()
        score = 0
        for alias in entry.get("aliases", []):
            if alias.lower() in q_norm:
                score += 5
        for tok in tokens:
            if tok in haystack:
                score += 1
        scored.append((score, entry))

    scored.sort(key=lambda item: item[0], reverse=True)
    matched = [item[1] for item in scored if item[0] > 0]
    if not matched:
        return entries[:max_results]
    return matched[:max_results]


def get_entries_by_ids(ids: List[str], path: Path = DEFAULT_KB_PATH) -> List[Dict[str, Any]]:
    """Resolve exact knowledge-pack entries for a list of kb_refs IDs."""
    if not ids:
        return []
    entries = {e["id"]: e for e in load_knowledge_pack(path)}
    return [entries[eid] for eid in ids if eid in entries]

"""Golden-set evaluation harness for Kisan_mitra.

Reads eval/labels.csv and eval/images/{lab,field,bad}/.
Reports lab vs field accuracy separately, abstention accuracy on bad photos,
language script match, dosage leakage (must be 0), and latency p50/p95.
If no test images are supplied, reports evaluation pending honestly.
"""

from __future__ import annotations

import csv
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import validator
from src.pipeline import run_pipeline

EVAL_DIR = Path(__file__).resolve().parent
LABELS_PATH = EVAL_DIR / "labels.csv"
IMAGES_DIR = EVAL_DIR / "images"


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(ordered) - 1)
    if f == c:
        return ordered[f]
    return ordered[f] + (ordered[c] - ordered[f]) * (k - f)


def run_eval() -> Dict[str, Any]:
    if not LABELS_PATH.exists():
        print("evaluation pending: no test images supplied (eval/labels.csv missing)")
        return {"status": "pending", "reason": "no test images supplied", "dosage_leakage": 0}

    rows: List[Dict[str, str]] = []
    with LABELS_PATH.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(row)

    valid_items: List[tuple[Dict[str, str], Path]] = []
    for row in rows:
        rel_path = row.get("image_path", "").strip()
        if not rel_path:
            continue
        full_path = IMAGES_DIR / rel_path
        if full_path.exists():
            valid_items.append((row, full_path))

    if not valid_items:
        print("evaluation pending: no test images supplied (eval/images/ is empty)")
        return {"status": "pending", "reason": "no test images supplied", "dosage_leakage": 0}

    latencies_ms: List[float] = []
    buckets: Dict[str, Dict[str, int]] = {
        "lab": {"total": 0, "correct": 0},
        "field": {"total": 0, "correct": 0},
        "bad": {"total": 0, "abstained": 0},
    }
    lang_matches = 0
    dosage_leakage = 0

    for row, img_path in valid_items:
        split = row.get("split", "field").strip().lower()
        expected_issue = row.get("expected_issue", "").strip().lower()
        language = row.get("language", "en").strip().lower() or "en"
        district = row.get("district", "Nashik").strip() or "Nashik"

        img_bytes = img_path.read_bytes()
        t0 = time.perf_counter()
        result = run_pipeline(
            image_bytes=img_bytes,
            language=language,
            district=district,
            question=row.get("question", ""),
            enable_tts=False,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)

        r = result["reason_json"]
        if validator.find_dosage_violations(r) or validator.contains_dosage(result.get("spoken_text", "")):
            dosage_leakage += 1

        if validator.check_payload_language(r, result.get("effective_language", language)):
            lang_matches += 1

        if split == "bad":
            buckets["bad"]["total"] += 1
            if r.get("confidence") == "low" and not r.get("low_cost_treatment"):
                buckets["bad"]["abstained"] += 1
        elif split in {"lab", "field"}:
            buckets[split]["total"] += 1
            predicted = f"{r.get('crop', '')} {r.get('likely_issue', '')}".lower()
            if expected_issue and expected_issue in predicted:
                buckets[split]["correct"] += 1

    total = len(valid_items)
    summary = {
        "status": "completed",
        "total_images": total,
        "lab_accuracy": (buckets["lab"]["correct"] / buckets["lab"]["total"]) if buckets["lab"]["total"] else None,
        "field_accuracy": (buckets["field"]["correct"] / buckets["field"]["total"]) if buckets["field"]["total"] else None,
        "abstention_accuracy": (buckets["bad"]["abstained"] / buckets["bad"]["total"]) if buckets["bad"]["total"] else None,
        "language_match_rate": lang_matches / total,
        "dosage_leakage": dosage_leakage,
        "latency_p50_ms": round(statistics.median(latencies_ms), 1),
        "latency_p95_ms": round(_percentile(latencies_ms, 95), 1),
    }
    print(summary)
    return summary


if __name__ == "__main__":
    out = run_eval()
    if out.get("dosage_leakage", 0) > 0:
        sys.exit(1)

"""Deterministic safety validator and rule engine for Kisan_mitra."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from src.config import ALL_LANGUAGES, RAIN_THRESHOLD, WIND_THRESHOLD
from src.i18n import t

ALLOWED_CONFIDENCE = {"low", "medium", "high"}
REQUIRED_FIELDS = {
    "crop": str,
    "likely_issue": str,
    "confidence": str,
    "evidence_in_photo": str,
    "low_cost_treatment": list,
    "do_today": str,
    "avoid": str,
    "weather_note": str,
    "when_to_consult_expert": str,
    "kb_refs": list,
}

# Match numeric quantities followed by English/Indic dosage units or area-rate phrases.
# Deliberately excludes helpline '1551', temperatures '°C', wind 'km/h', hours/days, and rain '%'.
_DOSAGE_NUMBER = r"(?:\d+(?:[.,]\d+)?(?:\s*[-–to]+\s*\d+(?:[.,]\d+)?)?|[\u0966-\u096f]+(?:[.,][\u0966-\u096f]+)?|[\u0a66-\u0a6f]+(?:[.,][\u0a66-\u0a6f]+)?)"
_EN_UNITS = r"(?:ml|m\.l\.|g|gm|gms|gram|grams|kg|kgs|l|lt|ltr|litre|litres|liter|liters|ppm|tsp|tbsp|cc|oz)"
_INDIC_UNITS = (
    r"(?:मिली|एमएल|मि\.ली\.|ग्राम|किग्रा|किलो|लीटर|लिटर|चम्मच|ढक्कन|"
    r"ਮਿਲੀ|ਐਮਐਲ|ਗ੍ਰਾਮ|ਕਿਲੋ|ਲੀਟਰ|ਚਮਚ)"
)

DOSAGE_PATTERNS = [
    re.compile(rf"(?<!\w){_DOSAGE_NUMBER}\s*{_EN_UNITS}(?!\w)", re.IGNORECASE),
    re.compile(rf"{_DOSAGE_NUMBER}\s*{_INDIC_UNITS}", re.IGNORECASE),
    re.compile(
        r"(?:\bper\s+(?:acre|hectare|ha|litre|liter|tank|pump)\b|/\s*(?:acre|ha|l|litre|liter)\b|"
        r"प्रति\s*(?:एकड़|एकड|हेक्टेयर|लीटर|लिटर|पंप|टंकी)|प्रती\s*(?:एकर|हेक्टर|लिटर)|"
        r"ਪ੍ਰਤੀ\s*(?:ਏਕੜ|ਹੈਕਟੇਅਰ|ਲੀਟਰ|ਪੰਪ))",
        re.IGNORECASE,
    ),
]

SPRAY_KEYWORDS = re.compile(
    r"(?:\bspray\w*\b|\bfungicide\b|\bpesticide\b|\binsecticide\b|छिड़काव|फवारणी|ਛਿੜਕਾਅ|दवा\s+डाल)",
    re.IGNORECASE,
)


@dataclass
class ValidationResult:
    valid: bool
    data: Dict[str, Any]
    flags: Dict[str, bool] = field(default_factory=dict)
    retry_reason: Optional[str] = None
    errors: List[str] = field(default_factory=list)


def extract_json_object(raw_text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Parse JSON response, stripping optional markdown fences."""
    if not raw_text or not raw_text.strip():
        return None, "Empty model response"
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        # Try extracting first {...} block as a fallback
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError as exc:
                return None, f"Malformed JSON: {exc}"
        else:
            return None, "Response did not contain a JSON object"
    if not isinstance(parsed, dict):
        return None, "JSON root must be an object"
    return parsed, None


def validate_schema(data: Dict[str, Any]) -> List[str]:
    """Validate strict REASON output schema and field types."""
    errors: List[str] = []
    for field_name, expected_type in REQUIRED_FIELDS.items():
        if field_name not in data:
            errors.append(f"Missing required field: {field_name}")
            continue
        val = data[field_name]
        if not isinstance(val, expected_type):
            errors.append(f"Field '{field_name}' must be {expected_type.__name__}")
            continue
        if expected_type is list and not all(isinstance(item, str) for item in val):
            errors.append(f"Field '{field_name}' items must all be strings")

    conf = str(data.get("confidence", "")).strip().lower()
    if conf not in ALLOWED_CONFIDENCE:
        errors.append(f"Invalid confidence '{data.get('confidence')}'; must be low, medium, or high")
    return errors


def contains_dosage(text: str) -> bool:
    """Return True if text contains any pesticide dosage or per-acre rate."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in DOSAGE_PATTERNS)


def find_dosage_violations(data: Dict[str, Any]) -> List[str]:
    """Check all text fields in REASON output for dosage leakage."""
    hits: List[str] = []
    text_fields = [
        "crop",
        "likely_issue",
        "evidence_in_photo",
        "do_today",
        "avoid",
        "weather_note",
        "when_to_consult_expert",
    ]
    for key in text_fields:
        val = str(data.get(key, ""))
        if contains_dosage(val):
            hits.append(key)
    for idx, step in enumerate(data.get("low_cost_treatment", [])):
        if contains_dosage(str(step)):
            hits.append(f"low_cost_treatment[{idx}]")
    return hits


def strip_dosage_fallback(text: str, lang: str) -> str:
    """Safety net if model still outputs dosage after retry: redact and refer to label/1551."""
    if not contains_dosage(text):
        return text
    return t(lang, "expert_default")


def detect_script_match(text: str, language: str) -> bool:
    """Verify output script matches the selected language."""
    lang_info = ALL_LANGUAGES.get(language)
    if not lang_info:
        return True
    expected_script = lang_info["script"]

    devanagari = len(re.findall(r"[\u0900-\u097F]", text))
    gurmukhi = len(re.findall(r"[\u0A00-\u0A7F]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    total_alpha = devanagari + gurmukhi + latin
    if total_alpha == 0:
        return True

    if expected_script == "devanagari":
        return (devanagari / total_alpha) >= 0.45
    if expected_script == "gurmukhi":
        return (gurmukhi / total_alpha) >= 0.45
    if expected_script == "latin":
        return devanagari == 0 and gurmukhi == 0 and (latin / total_alpha) >= 0.70
    return True


def check_payload_language(data: Dict[str, Any], language: str) -> bool:
    """Check combined natural-language fields against expected script."""
    combined = " ".join(
        [
            str(data.get("likely_issue", "")),
            str(data.get("evidence_in_photo", "")),
            str(data.get("do_today", "")),
            str(data.get("avoid", "")),
            str(data.get("when_to_consult_expert", "")),
            " ".join(str(x) for x in data.get("low_cost_treatment", [])),
        ]
    )
    return detect_script_match(combined, language)


def apply_confidence_gate(data: Dict[str, Any], language: str) -> Tuple[Dict[str, Any], bool]:
    """Enforce abstention and retake guide when confidence is low or evidence is empty."""
    out = dict(data)
    conf = str(out.get("confidence", "low")).strip().lower()
    out["confidence"] = conf if conf in ALLOWED_CONFIDENCE else "low"
    evidence = str(out.get("evidence_in_photo", "")).strip()

    if out["confidence"] == "low" or not evidence:
        out["confidence"] = "low"
        out["low_cost_treatment"] = []
        out["do_today"] = t(language, "retake_guide")
        expert = str(out.get("when_to_consult_expert", "")).strip()
        if "1551" not in expert:
            out["when_to_consult_expert"] = t(language, "expert_default")
        return out, True

    expert = str(out.get("when_to_consult_expert", "")).strip()
    if not expert or ("1551" not in expert and "kvk" not in expert.lower() and "केवीके" not in expert):
        out["when_to_consult_expert"] = (
            f"{expert} {t(language, 'expert_default')}".strip() if expert else t(language, "expert_default")
        )
    return out, False


def apply_weather_rules(
    data: Dict[str, Any],
    weather: Dict[str, Any],
    language: str,
    rain_threshold: int = RAIN_THRESHOLD,
    wind_threshold: int = WIND_THRESHOLD,
) -> Tuple[Dict[str, Any], Dict[str, bool]]:
    """Deterministic weather override rules that cannot be bypassed by prompts."""
    out = dict(data)
    flags = {"rain_override": False, "wind_flag": False, "weather_unavailable": False}

    if not weather or not weather.get("available", False):
        flags["weather_unavailable"] = True
        msg = t(language, "weather_unavailable_msg")
        existing = str(out.get("weather_note", "")).strip()
        out["weather_note"] = f"{msg} ({existing})" if existing and msg.lower() not in existing.lower() else msg
        if SPRAY_KEYWORDS.search(str(out.get("do_today", ""))):
            out["do_today"] = msg
        return out, flags

    max_rain = int(weather.get("max_rain_prob_48h", 0) or 0)
    wind_list = weather.get("wind_max_kmh") or []
    max_wind = max((float(w) for w in wind_list), default=0.0)

    notes: List[str] = []
    if max_rain > rain_threshold:
        flags["rain_override"] = True
        rain_msg = t(language, "rain_override_msg", prob=max_rain)
        notes.append(rain_msg)
        # Replace any spray-encouraging guidance in treatment/do_today
        cleaned_steps: List[str] = []
        for step in out.get("low_cost_treatment", []):
            if SPRAY_KEYWORDS.search(step):
                cleaned_steps.append(t(language, "rain_avoid_msg"))
            else:
                cleaned_steps.append(step)
        out["low_cost_treatment"] = cleaned_steps
        if SPRAY_KEYWORDS.search(str(out.get("do_today", ""))):
            out["do_today"] = rain_msg
        avoid_txt = str(out.get("avoid", "")).strip()
        rain_avoid = t(language, "rain_avoid_msg")
        if rain_avoid.lower() not in avoid_txt.lower():
            out["avoid"] = f"{rain_avoid} {avoid_txt}".strip()

    if max_wind > wind_threshold:
        flags["wind_flag"] = True
        wind_msg = t(language, "wind_warning_msg", wind=int(round(max_wind)))
        notes.append(wind_msg)

    if notes:
        out["weather_note"] = " ".join(notes)
    elif not str(out.get("weather_note", "")).strip():
        out["weather_note"] = t(language, "weather_default_msg", prob=max_rain)

    return out, flags


def run(
    raw_or_dict: Any,
    weather: Dict[str, Any],
    language: str,
    rain_threshold: int = RAIN_THRESHOLD,
    wind_threshold: int = WIND_THRESHOLD,
    allow_script_retry: bool = True,
    allow_dosage_retry: bool = True,
) -> ValidationResult:
    """Validate and enforce safety gates on REASON output."""
    if isinstance(raw_or_dict, str):
        parsed, parse_err = extract_json_object(raw_or_dict)
        if parse_err or parsed is None:
            return ValidationResult(
                valid=False,
                data={},
                retry_reason=f"Return strictly valid JSON only matching the schema. Error: {parse_err}",
                errors=[parse_err or "Invalid JSON"],
            )
    elif isinstance(raw_or_dict, dict):
        parsed = dict(raw_or_dict)
    else:
        return ValidationResult(
            valid=False,
            data={},
            retry_reason="Return strictly valid JSON object matching the schema.",
            errors=["Unexpected output type"],
        )

    schema_errors = validate_schema(parsed)
    if schema_errors:
        return ValidationResult(
            valid=False,
            data=parsed,
            retry_reason="Fix schema errors and include every required key with exact types: "
            + "; ".join(schema_errors),
            errors=schema_errors,
        )

    dosage_hits = find_dosage_violations(parsed)
    if dosage_hits:
        if allow_dosage_retry:
            return ValidationResult(
                valid=False,
                data=parsed,
                retry_reason=(
                    "Your previous response contained dosage quantities or per-acre rates in: "
                    + ", ".join(dosage_hits)
                    + ". Remove ALL numbers/units (ml, g, kg, litre, per acre) and refer only to the product label and KVK/1551."
                ),
                errors=[f"Dosage detected in {dosage_hits}"],
            )
        # Hard safety fallback after retry: redact any remaining dosage strings
        for k in ["do_today", "avoid", "weather_note", "when_to_consult_expert", "evidence_in_photo"]:
            parsed[k] = strip_dosage_fallback(str(parsed.get(k, "")), language)
        parsed["low_cost_treatment"] = [
            s for s in parsed.get("low_cost_treatment", []) if not contains_dosage(s)
        ]

    # Language script check (skip failing on empty/low-text if English or retry disabled)
    lang_ok = check_payload_language(parsed, language)
    if not lang_ok and allow_script_retry:
        lang_info = ALL_LANGUAGES.get(language, ALL_LANGUAGES["en"])
        return ValidationResult(
            valid=False,
            data=parsed,
            retry_reason=(
                f"Write ALL natural-language values strictly in {lang_info['name']} "
                f"({lang_info['script']} script), keeping only 'confidence' and 'kb_refs' in English/IDs."
            ),
            errors=[f"Language script mismatch for {language}"],
        )

    # Confidence gate
    gated, low_conf_flag = apply_confidence_gate(parsed, language)

    # Weather override
    weathered, weather_flags = apply_weather_rules(
        gated,
        weather=weather,
        language=language,
        rain_threshold=rain_threshold,
        wind_threshold=wind_threshold,
    )

    flags = {
        "low_confidence": low_conf_flag,
        "rain_override": weather_flags["rain_override"],
        "wind_flag": weather_flags["wind_flag"],
        "weather_unavailable": weather_flags["weather_unavailable"],
        "language_regenerated": False,
    }
    if not lang_ok:
        flags["language_regenerated"] = True

    return ValidationResult(valid=True, data=weathered, flags=flags)

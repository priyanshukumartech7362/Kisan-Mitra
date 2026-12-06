"""Prompts for Kisan_mitra REASON and SPEAK stages."""

from __future__ import annotations

import json
from typing import Any, Dict, List

SCHEMA_DESCRIPTION = """{
  "crop": "string (identified crop in {language_name}, or 'unknown')",
  "likely_issue": "string (disease, pest, deficiency, healthy, or 'inconclusive' in {language_name})",
  "confidence": "low | medium | high",
  "evidence_in_photo": "string (what is visibly seen in the photo in {language_name})",
  "low_cost_treatment": ["string (cultural, organic, or low-cost step in {language_name})"],
  "do_today": "string (one concrete action for today in {language_name})",
  "avoid": "string (one mistake to avoid in {language_name})",
  "weather_note": "string (summary strictly from provided weather data in {language_name})",
  "when_to_consult_expert": "string (trigger conditions and KVK / Kisan Call Centre 1551 guidance in {language_name})",
  "kb_refs": ["string (matching id from provided knowledge_pack entries, or empty list)"]
}"""


def build_reason_prompt(
    language_name: str,
    script_label: str,
    question: str,
    weather_summary: Dict[str, Any],
    kb_entries: List[Dict[str, Any]],
    corrective_note: str = "",
) -> str:
    """Build the refined REASON prompt following advisory-prompts guidelines."""
    kb_block = json.dumps(kb_entries, ensure_ascii=False, indent=2) if kb_entries else "[]"
    weather_block = json.dumps(weather_summary, ensure_ascii=False)
    question_text = question.strip() if question and question.strip() else "None provided."

    prompt = f"""You are an agricultural advisory assistant for small farmers in India.
Respond with valid JSON ONLY matching the exact schema below. Do not include markdown fences or extra commentary.
Write ALL natural-language text values in {language_name} ({script_label} script), using simple, short sentences that a smallholder farmer can easily follow.
Note: "confidence" must remain strictly one of the lowercase English literals "low", "medium", or "high", and "kb_refs" must contain exact string IDs from the provided knowledge pack entries.

Follow these steps carefully:
1. First, describe ONLY what you can actually observe in the photo inside "evidence_in_photo" (leaf color, spots, rings, curling, pests, blur, lighting, or absence of a plant).
2. Only after describing the visual evidence, identify the "crop" (any crop, vegetable, fruit, grain, or plant leaf visible) and "likely_issue".
3. Set "confidence" honestly:
   - If the photo is blurry, too dark, too far away, shows no plant leaf, or you are unsure of the symptoms, you MUST set "confidence" to "low", explain what photo would help in "do_today", and leave "low_cost_treatment" as an empty list [].
   - Do NOT reject a clear plant leaf just because it is not Tomato; diagnose any visible crop leaf honestly using visual evidence.
4. Prefer cultural, sanitation, and low-cost preventive steps first.
5. NEVER output pesticide brand names, chemical product names, dosages, ml/g/kg/litre quantities, mixing ratios, spray concentrations, mandi prices, or government scheme rules.
   - If chemical control might ever be considered, state ONLY that the farmer should read the product label and consult the nearest Krishi Vigyan Kendra (KVK) or call Kisan Call Centre 1551.
6. Use ONLY the weather forecast JSON provided below for "weather_note"; never guess or invent weather.
7. If the crop is Tomato and matches any provided knowledge pack entries, echo their "id" strings in "kb_refs"; for other crops, return "kb_refs": [].

Farmer question: {question_text}
Provided 48-72h weather forecast JSON: {weather_block}
Provided knowledge pack entries: {kb_block}

Required JSON schema:
{SCHEMA_DESCRIPTION.replace("{language_name}", language_name)}"""

    if corrective_note:
        prompt += f"\n\nIMPORTANT CORRECTION FROM PREVIOUS ATTEMPT:\n{corrective_note}"

    return prompt


def build_speak_prompt(
    language_name: str,
    script_label: str,
    validated_json: Dict[str, Any],
    corrective_note: str = "",
) -> str:
    """Build the SPEAK rewrite prompt for concise, friendly voice output."""
    payload = json.dumps(validated_json, ensure_ascii=False)
    prompt = f"""Rewrite the validated crop advice JSON below as a warm, spoken voice message in {language_name} ({script_label} script).
Rules:
- Exactly 2 to 3 short, clear sentences.
- Friendly, respectful tone for a small farmer.
- No bullet lists, no markdown, no English technical jargon (unless the selected language is English), and no dosage numbers.
- Order: (1) what appears to be wrong or unclear, (2) what to do today, (3) any weather warning or expert check.
- Do NOT add any new facts, chemicals, dosages, prices, or claims that are not in the validated JSON.

Validated JSON:
{payload}"""

    if corrective_note:
        prompt += f"\n\nCORRECTION REQUIRED:\n{corrective_note}"

    return prompt

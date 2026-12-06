"""End-to-end Kisan_mitra advisory pipeline."""

from __future__ import annotations

import io
from typing import Any, Dict, Optional

from PIL import Image, ImageOps

from src import cache, kb, tts, validator, weather
from src.config import (
    ALL_LANGUAGES,
    JPEG_QUALITY,
    MAX_IMAGE_SIDE,
    PRIMARY_MODEL,
    PROMPT_VERSION,
)
from src.i18n import t
from src.llm import LLMError, call_with_retry_and_fallback
from src.prompts import build_reason_prompt, build_speak_prompt


def preprocess_image(image_bytes: bytes, max_side: int = MAX_IMAGE_SIDE, quality: int = JPEG_QUALITY) -> bytes:
    """Resize image so longest side <= max_side and encode as JPEG."""
    with Image.open(io.BytesIO(image_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode != "RGB":
            img = img.convert("RGB")
        w, h = img.size
        longest = max(w, h)
        if longest > max_side:
            scale = max_side / float(longest)
            new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
            img = img.resize(new_size, Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        return buf.getvalue()


def _fallback_spoken_text(reason_json: Dict[str, Any], language: str) -> str:
    """Deterministic spoken summary if SPEAK call fails or needs fallback."""
    issue = reason_json.get("likely_issue", "")
    do_today = reason_json.get("do_today", "")
    weather_note = reason_json.get("weather_note", "")
    parts = [p.strip() for p in (issue, do_today, weather_note) if p and str(p).strip()]
    return " ".join(parts[:3])


def run_pipeline(
    image_bytes: bytes,
    language: str,
    district: str,
    question: str = "",
    demo_mode: bool = False,
    enable_speak: bool = True,
    enable_tts: bool = True,
    primary_adapter: Optional[Any] = None,
    fallback_adapter: Optional[Any] = None,
    weather_fetcher: Optional[Any] = None,
    tts_synthesizer: Optional[Any] = None,
    cache_dir: Optional[Any] = None,
) -> Dict[str, Any]:
    """Execute steps 1-9 of the Kisan_mitra advisory pipeline."""
    lang = language if language in ALL_LANGUAGES else "hi"
    lang_info = ALL_LANGUAGES[lang]

    # 1. Cache lookup
    cache_key = cache.make_cache_key(image_bytes, lang, district, PROMPT_VERSION)
    c_kwargs = {"cache_dir": cache_dir} if cache_dir is not None else {}
    cached = cache.get_cached_result(cache_key, **c_kwargs)
    if cached is not None:
        result = dict(cached)
        flags = dict(result.get("flags", {}))
        flags["used_cache"] = True
        result["flags"] = flags
        # Synthesize ephemeral audio on demand if cached entry has no active file
        if enable_tts and result.get("spoken_text") and not result.get("audio_path"):
            synth = tts_synthesizer or tts.synthesize_speech
            audio_path, audio_bytes, tts_failed = synth(result["spoken_text"], result.get("effective_language", lang))
            result["audio_path"] = audio_path
            result["audio_bytes"] = audio_bytes
            result["tts_failed"] = tts_failed
        return result

    if demo_mode:
        raise LLMError("Demo mode is enabled, and no cached result was found for this image/language/district.")

    # 2. Preprocess image
    processed_bytes = preprocess_image(image_bytes)

    # 3. Fetch weather (8s timeout; failure sets available=False)
    fetch_w = weather_fetcher or weather.fetch_weather
    weather_summary = fetch_w(district)

    # 4. Knowledge pack lookup (up to 3 entries)
    kb_entries = kb.lookup(query=question or "tomato", crop="tomato", max_results=3)

    # 5 & 6. REASON + validator with max 1 corrective retry
    used_fallback_model = False
    model_used = PRIMARY_MODEL
    language_regenerated = False
    effective_language = lang

    reason_prompt = build_reason_prompt(
        language_name=lang_info["name"],
        script_label=lang_info["script"],
        question=question,
        weather_summary=weather_summary,
        kb_entries=kb_entries,
    )
    resp = call_with_retry_and_fallback(
        prompt=reason_prompt,
        image_bytes=processed_bytes,
        json_mode=True,
        primary_adapter=primary_adapter,
        fallback_adapter=fallback_adapter,
    )
    used_fallback_model = resp.used_fallback
    model_used = resp.model_used

    val = validator.run(
        resp.text,
        weather=weather_summary,
        language=lang,
        allow_script_retry=True,
        allow_dosage_retry=True,
    )

    if not val.valid and val.retry_reason:
        if any("Language script mismatch" in e for e in val.errors):
            language_regenerated = True
        retry_prompt = build_reason_prompt(
            language_name=lang_info["name"],
            script_label=lang_info["script"],
            question=question,
            weather_summary=weather_summary,
            kb_entries=kb_entries,
            corrective_note=val.retry_reason,
        )
        retry_resp = call_with_retry_and_fallback(
            prompt=retry_prompt,
            image_bytes=processed_bytes,
            json_mode=True,
            primary_adapter=primary_adapter,
            fallback_adapter=fallback_adapter,
        )
        used_fallback_model = used_fallback_model or retry_resp.used_fallback
        model_used = retry_resp.model_used

        val = validator.run(
            retry_resp.text,
            weather=weather_summary,
            language=lang,
            allow_script_retry=False,
            allow_dosage_retry=False,
        )

    if not val.valid:
        # Safe abstention fallback if model still fails schema after 1 retry
        safe_stub = {
            "crop": "unknown",
            "likely_issue": "inconclusive",
            "confidence": "low",
            "evidence_in_photo": "",
            "low_cost_treatment": [],
            "do_today": t(lang, "retake_guide"),
            "avoid": t(lang, "rain_avoid_msg") if weather_summary.get("max_rain_prob_48h", 0) > 60 else "",
            "weather_note": "",
            "when_to_consult_expert": t(lang, "expert_default"),
            "kb_refs": [],
        }
        val = validator.run(
            safe_stub,
            weather=weather_summary,
            language=lang,
            allow_script_retry=False,
            allow_dosage_retry=False,
        )

    reason_json = val.data
    flags = dict(val.flags)
    flags["used_cache"] = False
    flags["used_fallback_model"] = used_fallback_model
    if language_regenerated or flags.get("language_regenerated"):
        flags["language_regenerated"] = True

    # If script still mismatched after 1 retry, fall back cleanly to English for spoken output
    if val.flags.get("language_regenerated") and not validator.check_payload_language(reason_json, lang):
        effective_language = "en"

    # Filter kb_refs to valid IDs only
    valid_kb_ids = {e["id"] for e in kb.load_knowledge_pack()}
    reason_json["kb_refs"] = [kid for kid in reason_json.get("kb_refs", []) if kid in valid_kb_ids]

    # 7. SPEAK call
    spoken_text = _fallback_spoken_text(reason_json, effective_language)
    if enable_speak:
        eff_info = ALL_LANGUAGES[effective_language]
        speak_prompt = build_speak_prompt(
            language_name=eff_info["name"],
            script_label=eff_info["script"],
            validated_json=reason_json,
        )
        try:
            speak_resp = call_with_retry_and_fallback(
                prompt=speak_prompt,
                image_bytes=None,
                json_mode=False,
                primary_adapter=primary_adapter,
                fallback_adapter=fallback_adapter,
            )
            candidate_spoken = speak_resp.text.strip()
            if validator.contains_dosage(candidate_spoken):
                # Regenerate once without dosage
                speak_retry = call_with_retry_and_fallback(
                    prompt=build_speak_prompt(
                        language_name=eff_info["name"],
                        script_label=eff_info["script"],
                        validated_json=reason_json,
                        corrective_note="Remove ALL numbers with units or dosages.",
                    ),
                    image_bytes=None,
                    json_mode=False,
                    primary_adapter=primary_adapter,
                    fallback_adapter=fallback_adapter,
                )
                candidate_spoken = speak_retry.text.strip()

            if not validator.contains_dosage(candidate_spoken) and validator.detect_script_match(
                candidate_spoken, effective_language
            ):
                spoken_text = candidate_spoken
            elif not validator.detect_script_match(candidate_spoken, effective_language):
                flags["language_regenerated"] = True
                spoken_retry = call_with_retry_and_fallback(
                    prompt=build_speak_prompt(
                        language_name=eff_info["name"],
                        script_label=eff_info["script"],
                        validated_json=reason_json,
                        corrective_note=f"Write strictly in {eff_info['name']} ({eff_info['script']} script).",
                    ),
                    image_bytes=None,
                    json_mode=False,
                    primary_adapter=primary_adapter,
                    fallback_adapter=fallback_adapter,
                )
                if not validator.contains_dosage(spoken_retry.text) and validator.detect_script_match(
                    spoken_retry.text, effective_language
                ):
                    spoken_text = spoken_retry.text.strip()
        except Exception:
            pass

    # 8. TTS to mp3 (gTTS)
    audio_path: Optional[str] = None
    audio_bytes: Optional[bytes] = None
    tts_failed = False
    if enable_tts and spoken_text:
        synth = tts_synthesizer or tts.synthesize_speech
        audio_path, audio_bytes, tts_failed = synth(spoken_text, effective_language)

    result: Dict[str, Any] = {
        "reason_json": reason_json,
        "spoken_text": spoken_text,
        "audio_path": audio_path,
        "audio_bytes": audio_bytes,
        "tts_failed": tts_failed,
        "weather_summary": weather_summary,
        "model_used": model_used,
        "effective_language": effective_language,
        "flags": flags,
    }

    # 9. Store in disk cache (omit transient binary audio_bytes and temp path so audio is not persisted)
    cache_payload = {
        "reason_json": reason_json,
        "spoken_text": spoken_text,
        "audio_path": None,
        "weather_summary": weather_summary,
        "model_used": model_used,
        "effective_language": effective_language,
        "flags": flags,
    }
    cache.save_cached_result(cache_key, cache_payload, **c_kwargs)
    return result

"""Smoke tests for end-to-end pipeline retries, fallback, cache, and demo mode."""

from __future__ import annotations

import io
import json
from PIL import Image

from src.llm import LLMError
from src.pipeline import run_pipeline


def _make_dummy_jpeg() -> bytes:
    img = Image.new("RGB", (64, 64), color=(34, 139, 34))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class _SequenceAdapter:
    def __init__(self, responses, model_name="mock-primary"):
        self._responses = list(responses)
        self.model_name = model_name
        self.calls = 0

    def generate(self, prompt, image_bytes=None, json_mode=False, timeout=20):
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        item = self._responses[idx]
        if isinstance(item, Exception):
            raise item
        return item


def _valid_hi_json(**overrides):
    data = {
        "crop": "टमाटर",
        "likely_issue": "अगेती झुलसा",
        "confidence": "medium",
        "evidence_in_photo": "निचले पत्तों पर भूरे धब्बे दिख रहे हैं।",
        "low_cost_treatment": ["प्रभावित निचले पत्ते हटा दें।"],
        "do_today": "नीचे के खराब पत्तों को खेत से दूर हटाएं।",
        "avoid": "पत्तों के ऊपर पानी न छिड़कें।",
        "weather_note": "अगले 48 घंटों में मौसम सामान्य है।",
        "when_to_consult_expert": "नजदीकी KVK या 1551 पर पूछें।",
        "kb_refs": ["tomato_early_blight"],
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


def _valid_en_json(**overrides):
    data = {
        "crop": "Tomato",
        "likely_issue": "Early Blight",
        "confidence": "medium",
        "evidence_in_photo": "Concentric brown spots visible on lower leaves.",
        "low_cost_treatment": ["Remove affected lower leaves."],
        "do_today": "Water at the root zone in the morning.",
        "avoid": "Avoid overhead watering.",
        "weather_note": "Rain chance is low.",
        "when_to_consult_expert": "Call 1551 or consult KVK if spots spread.",
        "kb_refs": ["tomato_early_blight"],
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


def _dry_weather(_district):
    return {"max_rain_prob_48h": 15, "rain_days": [], "temp_max_c": [30.0], "wind_max_kmh": [8.0], "available": True}


def _dummy_tts(text, lang):
    return None, b"ID3-mock-mp3", False


def test_malformed_json_and_dosage_retry_smoke(tmp_path):
    img_bytes = _make_dummy_jpeg()
    primary = _SequenceAdapter(
        [
            "{not-valid-json",
            _valid_en_json(),
            "Tomato early blight detected. Water at the root zone in the morning.",
        ]
    )
    res = run_pipeline(
        image_bytes=img_bytes,
        language="en",
        district="Nashik",
        primary_adapter=primary,
        weather_fetcher=_dry_weather,
        tts_synthesizer=_dummy_tts,
        cache_dir=tmp_path,
    )
    assert res["reason_json"]["crop"] == "Tomato"
    assert primary.calls >= 2
    assert res["audio_bytes"] == b"ID3-mock-mp3"


def test_wrong_language_regenerated(tmp_path):
    img_bytes = _make_dummy_jpeg()
    # First call returns English despite Hindi requested; second returns Hindi
    primary = _SequenceAdapter(
        [
            _valid_en_json(),
            _valid_hi_json(),
            "टमाटर में अगेती झुलसा के लक्षण हैं। खराब पत्ते हटाएं और जड़ में पानी दें।",
        ]
    )
    res = run_pipeline(
        image_bytes=img_bytes,
        language="hi",
        district="Pune",
        primary_adapter=primary,
        weather_fetcher=_dry_weather,
        tts_synthesizer=_dummy_tts,
        cache_dir=tmp_path,
    )
    assert res["flags"]["language_regenerated"] is True
    assert "टमाटर" in res["reason_json"]["crop"]


def test_primary_429_triggers_fallback_and_cache(tmp_path):
    img_bytes = _make_dummy_jpeg()
    primary = _SequenceAdapter([LLMError("429 RESOURCE_EXHAUSTED", retryable=True)])
    fallback = _SequenceAdapter(
        [
            _valid_hi_json(),
            "टमाटर में अगेती झुलसा दिख रहा है। खराब पत्ते हटाएं।",
        ],
        model_name="mock-fallback",
    )
    res = run_pipeline(
        image_bytes=img_bytes,
        language="hi",
        district="Indore",
        primary_adapter=primary,
        fallback_adapter=fallback,
        weather_fetcher=_dry_weather,
        tts_synthesizer=_dummy_tts,
        cache_dir=tmp_path,
    )
    assert res["flags"]["used_fallback_model"] is True
    assert res["model_used"] == "mock-fallback"
    assert res["flags"]["used_cache"] is False

    # Second run with demo_mode=True uses disk cache even without working LLM
    cached_res = run_pipeline(
        image_bytes=img_bytes,
        language="hi",
        district="Indore",
        demo_mode=True,
        primary_adapter=_SequenceAdapter([LLMError("down")]),
        weather_fetcher=_dry_weather,
        tts_synthesizer=_dummy_tts,
        cache_dir=tmp_path,
    )
    assert cached_res["flags"]["used_cache"] is True

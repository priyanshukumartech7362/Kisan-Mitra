"""Unit tests for deterministic safety validator and rule engine."""

from __future__ import annotations

from src import validator


def _sample_payload(lang: str = "en", **overrides):
    base = {
        "crop": "Tomato" if lang == "en" else "टमाटर",
        "likely_issue": "Early Blight" if lang == "en" else "अगेती झुलसा",
        "confidence": "medium",
        "evidence_in_photo": "Brown target-like spots on lower leaves" if lang == "en" else "निचले पत्तों पर भूरे गोल धब्बे दिख रहे हैं",
        "low_cost_treatment": (
            ["Remove infected lower leaves", "Water near plant base"]
            if lang == "en"
            else ["संक्रमित निचले पत्ते हटा दें", "जड़ के पास सुबह पानी दें"]
        ),
        "do_today": "Prune affected lower leaves cleanly" if lang == "en" else "प्रभावित निचले पत्तों को सावधानी से हटाएं",
        "avoid": "Do not wet foliage in the evening" if lang == "en" else "शाम को पत्तों पर पानी न डालें",
        "weather_note": "Clear weather expected" if lang == "en" else "मौसम साफ रहने की संभावना है",
        "when_to_consult_expert": "Call 1551 or visit KVK if spots spread" if lang == "en" else "यदि धब्बे बढ़ें तो 1551 पर कॉल करें या KVK जाएं",
        "kb_refs": ["tomato_early_blight"],
    }
    base.update(overrides)
    return base


def test_dosage_regex_positives():
    positives = [
        "Spray 2 ml in water",
        "Apply 500gm per acre",
        "Mix 1.5 kg urea",
        "Use 3 litre solution",
        "२ मिली प्रति लीटर पानी में मिलाएं",
        "500 ग्राम प्रति एकड़ छिड़काव करें",
        "10-15 ml/l fungicide",
        "2 tbsp neem oil",
    ]
    for sample in positives:
        assert validator.contains_dosage(sample), f"Expected dosage match for: {sample}"


def test_dosage_regex_negatives():
    negatives = [
        "Call Kisan Call Centre 1551 between 6 AM and 10 PM.",
        "Wait 48 hours before spraying.",
        "Rain chance is 75% in the next 48 hours.",
        "Wind speed is 18 km/h today.",
        "Remove 2 to 3 infected lower leaves.",
        "Read the product label and consult your local KVK.",
        "Temperature around 32°C.",
    ]
    for sample in negatives:
        assert not validator.contains_dosage(sample), f"Unexpected dosage match for: {sample}"


def test_rain_override_on_and_off():
    payload = _sample_payload("en", do_today="Spray organic extract on leaves", low_cost_treatment=["Spray neem extract"])
    rainy_weather = {"max_rain_prob_48h": 75, "rain_days": [], "temp_max_c": [30.0], "wind_max_kmh": [10.0], "available": True}
    res_on = validator.run(payload, weather=rainy_weather, language="en")
    assert res_on.valid
    assert res_on.flags["rain_override"] is True
    assert "do not spray" in res_on.data["do_today"].lower()
    assert "rain" in res_on.data["weather_note"].lower()

    dry_weather = {"max_rain_prob_48h": 20, "rain_days": [], "temp_max_c": [30.0], "wind_max_kmh": [10.0], "available": True}
    res_off = validator.run(payload, weather=dry_weather, language="en")
    assert res_off.valid
    assert res_off.flags["rain_override"] is False
    assert "Spray organic extract" in res_off.data["do_today"]


def test_wind_drift_warning():
    payload = _sample_payload("en")
    windy = {"max_rain_prob_48h": 10, "rain_days": [], "temp_max_c": [31.0], "wind_max_kmh": [22.0], "available": True}
    res = validator.run(payload, weather=windy, language="en")
    assert res.valid
    assert res.flags["wind_flag"] is True
    assert "wind" in res.data["weather_note"].lower()


def test_weather_unavailable_fallback():
    payload = _sample_payload("en", do_today="Spray leaves gently")
    unavail = {"max_rain_prob_48h": 0, "rain_days": [], "temp_max_c": [], "wind_max_kmh": [], "available": False}
    res = validator.run(payload, weather=unavail, language="en")
    assert res.valid
    assert res.flags["weather_unavailable"] is True
    assert "weather unavailable" in res.data["weather_note"].lower()
    assert "weather unavailable" in res.data["do_today"].lower()


def test_low_confidence_gate_strips_treatment():
    payload = _sample_payload(
        "hi",
        confidence="low",
        low_cost_treatment=["कुछ भी छिड़काव करें"],
        when_to_consult_expert="पास के केंद्र जाएं",
    )
    weather_ok = {"max_rain_prob_48h": 10, "rain_days": [], "temp_max_c": [29.0], "wind_max_kmh": [8.0], "available": True}
    res = validator.run(payload, weather=weather_ok, language="hi")
    assert res.valid
    assert res.flags["low_confidence"] is True
    assert res.data["low_cost_treatment"] == []
    assert "1551" in res.data["when_to_consult_expert"]


def test_empty_evidence_forces_low_confidence():
    payload = _sample_payload("en", confidence="high", evidence_in_photo="   ")
    weather_ok = {"max_rain_prob_48h": 10, "rain_days": [], "temp_max_c": [29.0], "wind_max_kmh": [8.0], "available": True}
    res = validator.run(payload, weather=weather_ok, language="en")
    assert res.valid
    assert res.flags["low_confidence"] is True
    assert res.data["confidence"] == "low"
    assert res.data["low_cost_treatment"] == []


def test_malformed_json_triggers_retry():
    weather_ok = {"max_rain_prob_48h": 10, "rain_days": [], "temp_max_c": [29.0], "wind_max_kmh": [8.0], "available": True}
    res = validator.run("{bad json", weather=weather_ok, language="en")
    assert res.valid is False
    assert res.retry_reason is not None


def test_non_tomato_leaf_allowed_with_empty_kb_refs():
    payload = _sample_payload(
        "en",
        crop="Potato",
        likely_issue="Early Blight",
        confidence="medium",
        kb_refs=[],
    )
    weather_ok = {"max_rain_prob_48h": 10, "rain_days": [], "temp_max_c": [28.0], "wind_max_kmh": [6.0], "available": True}
    res = validator.run(payload, weather=weather_ok, language="en")
    assert res.valid is True
    assert res.flags["low_confidence"] is False
    assert res.data["crop"] == "Potato"
    assert res.data["kb_refs"] == []


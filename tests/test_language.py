"""Unit tests for Indic script detection and language validation."""

from __future__ import annotations

from src import validator


def test_hindi_devanagari_match():
    text = "टमाटर के पत्तों पर अगेती झुलसा के लक्षण दिख रहे हैं। प्रभावित पत्ते हटा दें।"
    assert validator.detect_script_match(text, "hi") is True
    assert validator.detect_script_match(text, "en") is False


def test_english_latin_match():
    text = "Tomato leaves show dark concentric spots consistent with early blight."
    assert validator.detect_script_match(text, "en") is True
    assert validator.detect_script_match(text, "hi") is False


def test_punjabi_gurmukhi_match():
    text = "ਟਮਾਟਰ ਦੇ ਪੱਤਿਆਂ ਉੱਤੇ ਧੱਬੇ ਦਿਖਾਈ ਦੇ ਰਹੇ ਹਨ। ਪ੍ਰਭਾਵਿਤ ਪੱਤੇ ਹਟਾ ਦਿਓ।"
    assert validator.detect_script_match(text, "pa") is True
    assert validator.detect_script_match(text, "hi") is False


def test_marathi_devanagari_match():
    text = "टोमॅटोच्या पानांवर काळे ठिपके दिसत आहेत. खराब पाने काढून टाका."
    assert validator.detect_script_match(text, "mr") is True
    assert validator.detect_script_match(text, "en") is False

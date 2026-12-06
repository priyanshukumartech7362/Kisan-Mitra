"""Open-Meteo weather client and district loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from src.config import DATA_DIR, WEATHER_TIMEOUT_SEC

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def load_districts(path: Path = DATA_DIR / "districts.json") -> List[Dict[str, Any]]:
    """Load configured districts with lat/long coordinates."""
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_district_coords(district_name: str, path: Path = DATA_DIR / "districts.json") -> Optional[Dict[str, Any]]:
    """Find a district record by case-insensitive name or id."""
    needle = (district_name or "").strip().lower()
    for d in load_districts(path):
        if d.get("name", "").lower() == needle or d.get("id", "").lower() == needle:
            return d
    return None


def _unavailable_summary() -> Dict[str, Any]:
    return {
        "max_rain_prob_48h": 0,
        "rain_days": [],
        "temp_max_c": [],
        "wind_max_kmh": [],
        "available": False,
    }


def fetch_weather(
    district_name: str,
    timeout: float = WEATHER_TIMEOUT_SEC,
    session: Optional[Any] = None,
) -> Dict[str, Any]:
    """Fetch 48-72h weather summary for a district from Open-Meteo.

    Contract:
      {max_rain_prob_48h: int, rain_days: [...], temp_max_c: [...], wind_max_kmh: [...], available: bool}
    """
    district = get_district_coords(district_name)
    if not district:
        return _unavailable_summary()

    params = {
        "latitude": district["latitude"],
        "longitude": district["longitude"],
        "hourly": "precipitation_probability",
        "daily": "precipitation_probability_max,temperature_2m_max,wind_speed_10m_max",
        "timezone": "Asia/Kolkata",
        "forecast_days": 3,
    }

    http = session or requests
    try:
        resp = http.get(OPEN_METEO_URL, params=params, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
    except Exception:
        return _unavailable_summary()

    try:
        hourly_probs = payload.get("hourly", {}).get("precipitation_probability") or []
        daily = payload.get("daily", {})
        daily_dates = daily.get("time") or []
        daily_rain = daily.get("precipitation_probability_max") or []
        daily_temp = daily.get("temperature_2m_max") or []
        daily_wind = daily.get("wind_speed_10m_max") or []

        next_48_probs = [int(p) for p in hourly_probs[:48] if p is not None]
        if not next_48_probs and daily_rain:
            next_48_probs = [int(p) for p in daily_rain[:2] if p is not None]

        max_rain_48h = max(next_48_probs) if next_48_probs else 0

        rain_days: List[Dict[str, Any]] = []
        for idx, day_str in enumerate(daily_dates[:3]):
            prob = int(daily_rain[idx]) if idx < len(daily_rain) and daily_rain[idx] is not None else 0
            rain_days.append({"date": day_str, "rain_prob": prob})

        temp_max_c = [float(t) for t in daily_temp[:3] if t is not None]
        wind_max_kmh = [float(w) for w in daily_wind[:3] if w is not None]

        return {
            "max_rain_prob_48h": int(max_rain_48h),
            "rain_days": rain_days,
            "temp_max_c": temp_max_c,
            "wind_max_kmh": wind_max_kmh,
            "available": True,
        }
    except Exception:
        return _unavailable_summary()

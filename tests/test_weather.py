"""Unit tests for Open-Meteo weather client and failure handling."""

from __future__ import annotations

from src import weather


class _MockResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class _MockSession:
    def __init__(self, response=None, exc=None):
        self._response = response
        self._exc = exc
        self.called_timeout = None

    def get(self, url, params=None, timeout=None):
        self.called_timeout = timeout
        if self._exc:
            raise self._exc
        return self._response


def test_districts_loaded():
    districts = weather.load_districts()
    names = {d["name"] for d in districts}
    assert len(districts) == 8
    for expected in {"Nashik", "Ludhiana", "Pune", "Karnal", "Indore", "Jaipur", "Nagpur", "Amritsar"}:
        assert expected in names


def test_fetch_weather_success():
    mock_payload = {
        "hourly": {"precipitation_probability": [10, 20, 75, 40] + [15] * 44},
        "daily": {
            "time": ["2026-12-06", "2026-12-07", "2026-12-08"],
            "precipitation_probability_max": [75, 40, 20],
            "temperature_2m_max": [30.2, 29.5, 31.0],
            "wind_speed_10m_max": [12.0, 18.5, 9.0],
        },
    }
    sess = _MockSession(response=_MockResponse(mock_payload))
    res = weather.fetch_weather("Nashik", timeout=8, session=sess)
    assert sess.called_timeout == 8
    assert res["available"] is True
    assert res["max_rain_prob_48h"] == 75
    assert len(res["rain_days"]) == 3
    assert res["wind_max_kmh"] == [12.0, 18.5, 9.0]


def test_fetch_weather_timeout_or_error_sets_unavailable():
    sess = _MockSession(exc=TimeoutError("timed out"))
    res = weather.fetch_weather("Nashik", timeout=8, session=sess)
    assert res["available"] is False
    assert res["max_rain_prob_48h"] == 0
    assert res["rain_days"] == []


def test_fetch_weather_unknown_district():
    res = weather.fetch_weather("Atlantis")
    assert res["available"] is False

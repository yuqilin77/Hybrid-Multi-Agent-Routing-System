from datetime import date

import requests

from tools import weather
from tools.calendar_store import add_event, list_events


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def test_calendar_normalizes_date_and_time():
    result = add_event("Dinner", "2026-09-24T19:00")
    assert result["time"] == "2026-09-24 19:00"
    assert "on Thu Sep 24 at 7:00 PM" in result["summary"]


def test_calendar_date_without_time():
    result = add_event("Trip", "2026-09-25")
    assert result["time"] == "2026-09-25"
    assert "on Fri Sep 25 " in result["summary"]


def test_calendar_keeps_unparseable_time_as_given():
    result = add_event("Call mom", "tonight at 9")
    assert result["time"] == "tonight at 9"
    assert list_events()[0]["time"] == "tonight at 9"


def test_calendar_saves_and_reads_back():
    add_event("Dinner", "7pm")
    add_event("Gym", "6am")
    events = list_events()
    assert [e["event"] for e in events] == ["Dinner", "Gym"]
    assert events[1]["id"] == events[0]["id"] + 1


def test_weather_success(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        if url == weather.GEOCODE_URL:
            return FakeResponse({"results": [{
                "name": "Seattle", "latitude": 47.6, "longitude": -122.3,
                "admin1": "Washington", "country_code": "US",
            }]})
        return FakeResponse({"current": {"temperature_2m": 55.0, "weather_code": 61}})

    monkeypatch.setattr(weather.requests, "get", fake_get)
    result = weather.get_weather("Seattle")
    assert result["ok"]
    assert result["location"] == "Seattle, Washington (US)"
    assert result["condition"] == "Light rain"
    assert result["temperature_f"] == 55.0


TODAY = date(2026, 9, 23)


def test_resolve_day():
    assert weather.resolve_day("today", TODAY) == TODAY
    assert weather.resolve_day(None, TODAY) == TODAY
    assert weather.resolve_day("tomorrow", TODAY) == date(2026, 9, 24)
    assert weather.resolve_day("2026-09-25", TODAY) == date(2026, 9, 25)
    assert weather.resolve_day("next week sometime", TODAY) is None


def test_weather_on_a_date_uses_daily_forecast(monkeypatch):
    seen = {}

    def fake_get(url, params=None, timeout=None):
        if url == weather.GEOCODE_URL:
            return FakeResponse({"results": [{
                "name": "Seattle", "latitude": 47.6, "longitude": -122.3,
            }]})
        seen.update(params)
        return FakeResponse({"daily": {
            "weather_code": [63],
            "temperature_2m_max": [58.0],
            "temperature_2m_min": [47.0],
        }})

    monkeypatch.setattr(weather.requests, "get", fake_get)
    result = weather.get_weather("Seattle", "2026-09-25", today=TODAY)
    assert seen["start_date"] == seen["end_date"] == "2026-09-25"
    assert result["condition"] == "Rain"
    assert "high 58.0" in result["summary"]


def test_weather_date_out_of_range(monkeypatch):
    monkeypatch.setattr(weather.requests, "get", lambda *a, **k: FakeResponse(
        {"results": [{"name": "Seattle", "latitude": 47.6, "longitude": -122.3}]}))
    result = weather.get_weather("Seattle", "2026-12-25", today=TODAY)
    assert not result["ok"]
    assert "No forecast" in result["summary"]


def test_weather_unknown_location(monkeypatch):
    monkeypatch.setattr(weather.requests, "get",
                        lambda *a, **k: FakeResponse({"results": []}))
    result = weather.get_weather("Nowhereville")
    assert not result["ok"]
    assert "Could not find" in result["summary"]


def test_weather_service_down(monkeypatch):
    def fail(*a, **k):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(weather.requests, "get", fail)
    result = weather.get_weather("Seattle")
    assert not result["ok"]
    assert "unavailable" in result["summary"]

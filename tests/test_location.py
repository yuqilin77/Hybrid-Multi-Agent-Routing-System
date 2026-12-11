import requests

from tools import location


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def fresh(monkeypatch, home=None):
    monkeypatch.setattr(location, "_city", None)
    if home:
        monkeypatch.setenv("HOME_CITY", home)
    else:
        monkeypatch.delenv("HOME_CITY", raising=False)


def test_home_city_env_wins(monkeypatch):
    fresh(monkeypatch, home="Boston")
    monkeypatch.setattr(location, "city_from_ip", lambda: "Sammamish")
    assert location.home_city() == "Boston"


def test_home_city_from_ip_and_cached(monkeypatch):
    fresh(monkeypatch)
    calls = []

    def fake_get(url, timeout=None):
        calls.append(url)
        return FakeResponse({"city": "Sammamish"})

    monkeypatch.setattr(location.requests, "get", fake_get)
    assert location.home_city() == "Sammamish"
    assert location.home_city() == "Sammamish"
    assert len(calls) == 1


def test_home_city_falls_back_when_lookup_fails(monkeypatch):
    fresh(monkeypatch)

    def fail(*a, **k):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(location.requests, "get", fail)
    assert location.home_city() == "Bellevue"

import os

import requests

IP_LOOKUP_URL = "https://ipinfo.io/json"
FALLBACK_CITY = "Bellevue"

_city = None


def city_from_ip():
    """City of this machine's public IP, or None. Only approximate."""
    try:
        r = requests.get(IP_LOOKUP_URL, timeout=5)
        r.raise_for_status()
        return r.json().get("city") or None
    except (requests.RequestException, ValueError):
        return None


def home_city():
    """City used when a request doesn't name one: HOME_CITY, else the IP's city, else Bellevue."""
    global _city
    if _city is None:
        _city = os.getenv("HOME_CITY") or city_from_ip() or FALLBACK_CITY
    return _city

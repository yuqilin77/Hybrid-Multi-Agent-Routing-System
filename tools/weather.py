from datetime import date, timedelta

import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 8
FORECAST_DAYS = 16  # how far ahead Open-Meteo forecasts

WMO = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Rime fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Dense drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow",
    80: "Rain showers", 81: "Rain showers", 82: "Violent rain showers",
    85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail",
}


def geocode(location):
    r = requests.get(GEOCODE_URL, params={
        "name": location, "count": 1, "language": "en", "format": "json",
    }, timeout=TIMEOUT)
    r.raise_for_status()
    results = r.json().get("results") or []
    if not results:
        return None
    top = results[0]
    label = top["name"]
    if top.get("admin1"):
        label += f", {top['admin1']}"
    if top.get("country_code"):
        label += f" ({top['country_code']})"
    return top["latitude"], top["longitude"], label


def forecast(lat, lon, **params):
    r = requests.get(FORECAST_URL, params={
        "latitude": lat, "longitude": lon,
        "temperature_unit": "fahrenheit", "timezone": "auto", **params,
    }, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def resolve_day(text, today):
    """Turn the router's date into a date object, or None if it can't be read."""
    text = (text or "today").strip().lower()
    if text in ("today", "now"):
        return today
    if text == "tomorrow":
        return today + timedelta(days=1)
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def get_weather(location, day="today", today=None):
    today = today or date.today()
    try:
        geo = geocode(location)
        if geo is None:
            return {"ok": False, "location": location, "date": day,
                    "summary": f"Could not find '{location}'."}
        lat, lon, resolved = geo

        target = resolve_day(day, today)
        last = today + timedelta(days=FORECAST_DAYS - 1)
        if target is not None and not (today <= target <= last):
            return {"ok": False, "location": resolved, "date": day,
                    "summary": f"No forecast for {target}; only the next {FORECAST_DAYS} days are available."}

        if target is None or target == today:
            current = forecast(lat, lon, current="temperature_2m,weather_code")["current"]
            condition = WMO.get(current["weather_code"], "Unknown")
            temp = current["temperature_2m"]
            summary = f"{resolved} now: {condition}, {temp}°F."
        else:
            d = target.isoformat()
            daily = forecast(lat, lon, start_date=d, end_date=d,
                             daily="weather_code,temperature_2m_max,temperature_2m_min")["daily"]
            condition = WMO.get(daily["weather_code"][0], "Unknown")
            temp = daily["temperature_2m_max"][0]
            low = daily["temperature_2m_min"][0]
            summary = f"{resolved} on {target:%a %b %d}: {condition}, high {temp}°F, low {low}°F."

        return {"ok": True, "location": resolved, "date": day,
                "temperature_f": temp, "condition": condition, "summary": summary}
    except (requests.RequestException, KeyError, IndexError) as e:
        return {"ok": False, "location": location, "date": day,
                "summary": f"Weather service unavailable: {e}"}

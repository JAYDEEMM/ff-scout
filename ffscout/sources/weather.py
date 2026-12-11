from datetime import datetime, timedelta

import requests


def fetch_forecast(lat: float, lon: float) -> dict:
    r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=30, params={
        "latitude": lat, "longitude": lon,
        "hourly": "wind_speed_10m,precipitation,snowfall,temperature_2m",
        "wind_speed_unit": "mph", "temperature_unit": "fahrenheit", "timezone": "UTC", "forecast_days": 16})
    r.raise_for_status()
    return r.json()


def at_kickoff(forecast: dict, kickoff_utc: str) -> dict | str:
    k = datetime.fromisoformat(kickoff_utc).replace(tzinfo=None) + timedelta(minutes=30)
    key = k.replace(minute=0, second=0).strftime("%Y-%m-%dT%H:00")
    h = forecast["hourly"]
    if key not in h["time"]:
        return "unavailable"
    i = h["time"].index(key)
    return {"wind_mph": h["wind_speed_10m"][i], "precip_mm": h["precipitation"][i],
            "snow_cm": h["snowfall"][i], "temp_f": h["temperature_2m"][i]}

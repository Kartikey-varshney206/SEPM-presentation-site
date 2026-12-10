"""Weather sources: live Open-Meteo forecasts, or synthetic demo data."""
import json
import math
from datetime import timedelta
from urllib.parse import urlencode
from urllib.request import urlopen

FORECAST = "https://api.open-meteo.com/v1/forecast"
MARINE = "https://marine-api.open-meteo.com/v1/marine"
KEYS = ("wind_speed_10m", "wind_gusts_10m", "visibility", "wave_height")


class LiveWeather:
    def __init__(self):
        self.cache = {}

    def _get(self, url, lat, lon, fields, **extra):
        query = urlencode(dict(latitude=lat, longitude=lon, hourly=fields,
                               forecast_days=7, timezone="UTC", **extra))
        with urlopen(f"{url}?{query}", timeout=20) as response:
            hourly = json.load(response)["hourly"]
        return {t: {k: v[i] for k, v in hourly.items() if k != "time"}
                for i, t in enumerate(hourly["time"])}

    def at(self, lat, lon, when):
        if (lat, lon) not in self.cache:
            air = self._get(FORECAST, lat, lon, ",".join(KEYS[:3]),
                            wind_speed_unit="kn")
            sea = self._get(MARINE, lat, lon, "wave_height")
            self.cache[lat, lon] = {t: {**v, **sea.get(t, {})}
                                    for t, v in air.items()}
        return self.cache[lat, lon].get(when.strftime("%Y-%m-%dT%H:00"), {})


class DemoWeather:
    """Synthetic storm that peaks 30 h after `start`. Not a real forecast."""
    def __init__(self, start):
        self.peak = start + timedelta(hours=30)

    def at(self, lat, lon, when):
        hours = (when - self.peak).total_seconds() / 3600
        storm = math.exp(-(hours / 18) ** 2)
        return {"wind_speed_10m": 12 + 35 * storm,
                "wind_gusts_10m": 16 + 45 * storm,
                "visibility": 20000 - 18500 * storm,
                "wave_height": 1.2 + 4.5 * storm}

"""Open-Meteo hourly forecasts, batched by location and cached."""

import logging
from concurrent.futures import ThreadPoolExecutor

import requests
from django.conf import settings
from django.core.cache import cache

from planner.exceptions import UpstreamError

from .base import Forecast

logger = logging.getLogger(__name__)

CACHE_SECONDS = 15 * 60
BATCH_SIZE = 100
HORIZONS = (72, 168, 384)  # fixed lengths, so that nearby requests share cache entries
HOURLY = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"


class OpenMeteoProvider:
    def forecasts(self, locations, hours):
        """Map each (lat, lon) to a Forecast covering at least `hours` from now."""
        horizon = next((h for h in HORIZONS if h >= hours + 2), HORIZONS[-1])
        keys = {f"weather:{horizon}:{lat:.3f}:{lon:.3f}": (lat, lon) for lat, lon in locations}
        found = cache.get_many(keys)
        missing = [key for key in keys if key not in found]
        batches = [missing[i : i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
        if batches:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = pool.map(
                    lambda batch: self._fetch([keys[key] for key in batch], horizon), batches
                )
                fresh = {
                    key: forecast
                    for batch, forecasts in zip(batches, results)
                    for key, forecast in zip(batch, forecasts)
                }
            cache.set_many(fresh, CACHE_SECONDS)
            found.update(fresh)
        return {keys[key]: forecast for key, forecast in found.items()}

    @staticmethod
    def _fetch(locations, horizon):
        params = {
            "latitude": ",".join(f"{lat:.3f}" for lat, _ in locations),
            "longitude": ",".join(f"{lon:.3f}" for _, lon in locations),
            "hourly": HOURLY,
            "forecast_hours": horizon,
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timeformat": "unixtime",
            "timezone": "GMT",
        }
        if settings.OPEN_METEO_API_KEY:
            params["apikey"] = settings.OPEN_METEO_API_KEY
        headers = {"X-Proxy-Token": settings.OPEN_METEO_PROXY_TOKEN}
        try:
            response = requests.get(
                settings.OPEN_METEO_URL, params=params, headers=headers, timeout=20
            )
        except requests.RequestException as exc:
            logger.warning("Open-Meteo request failed: %s", type(exc).__name__)
            raise UpstreamError("The weather service could not be reached. Try again.") from None
        if response.status_code == 429:
            daily = "daily" in response.text.lower()
            logger.warning("Open-Meteo rate limit reached (daily: %s)", daily)
            wait = "tomorrow" if daily else "in a few minutes"
            raise UpstreamError(f"The weather service's free limit was reached. Try again {wait}.")
        if not response.ok:
            logger.warning("Open-Meteo returned %s: %s", response.status_code, response.text[:200])
            raise UpstreamError("The weather service returned an error. Try again.")
        data = response.json()
        results = data if isinstance(data, list) else [data]
        if len(results) != len(locations):
            raise UpstreamError("The weather service returned an incomplete forecast.")
        return [parse_forecast(result["hourly"]) for result in results]


def parse_forecast(hourly):
    """Open-Meteo stamps gusts and sums at the end of their hour; shift them to its start.

    It also reports convective showers apart from rain. Both fall on the road, so add them.
    """
    rain = [
        None if steady is None or showers is None else steady + showers
        for steady, showers in zip(hourly["rain"], hourly["showers"])
    ]
    return Forecast(
        start=hourly["time"][0],
        wind=tuple(hourly["wind_speed_10m"]),
        gust=tuple(hourly["wind_gusts_10m"][1:]),
        rain=tuple(rain[1:]),
        snow=tuple(hourly["snowfall"][1:]),
    )

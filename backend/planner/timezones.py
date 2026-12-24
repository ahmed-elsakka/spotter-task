from functools import lru_cache
from zoneinfo import ZoneInfo

from timezonefinder import TimezoneFinder


@lru_cache(maxsize=1)
def _finder():
    return TimezoneFinder()


@lru_cache(maxsize=10_000)
def timezone_at(lat, lon):
    return ZoneInfo(_finder().timezone_at(lat=lat, lng=lon) or "UTC")

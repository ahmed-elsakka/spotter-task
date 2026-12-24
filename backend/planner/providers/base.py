from dataclasses import dataclass

import numpy as np

from planner.geometry import METERS_PER_MILE, cumulative_miles, position_at
from planner.risk import Weather

HOUR = 3600


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float
    country: str = ""  # two-letter code, or empty when unknown


@dataclass
class ProviderRoute:
    """A route as returned by a routing provider, before any weather is applied."""

    points: np.ndarray  # (n, 2) of lat, lon
    length_m: float
    duration_s: float
    progress_m: np.ndarray  # increasing distance knots
    progress_s: np.ndarray  # travel time at each knot
    via: str = ""

    def __post_init__(self):
        self.miles = cumulative_miles(self.points, self.length_miles)

    @property
    def length_miles(self):
        return self.length_m / METERS_PER_MILE

    def seconds_at(self, mile):
        return float(np.interp(mile * METERS_PER_MILE, self.progress_m, self.progress_s))

    def position_at(self, mile):
        return position_at(self.points, self.miles, mile)


@dataclass(frozen=True)
class Forecast:
    """Hourly forecast at one location.

    Index i of `wind` is the instant start + i hours. Index i of `gust`, `rain` and `snow` covers
    the hour that begins at start + i hours.
    """

    start: int  # unix seconds, on the hour
    wind: tuple
    gust: tuple
    rain: tuple
    snow: tuple

    def at(self, timestamp):
        """Weather at a moment, or None if it is outside the forecast or data is missing."""
        offset = (timestamp - self.start) / HOUR
        i = int(offset // 1)
        if i < 0 or i >= len(self.rain) or i + 1 >= len(self.wind):
            return None
        values = (self.wind[i], self.wind[i + 1], self.gust[i], self.rain[i], self.snow[i])
        if any(value is None for value in values):
            return None
        wind = self.wind[i] + (self.wind[i + 1] - self.wind[i]) * (offset - i)
        return Weather(wind, self.gust[i], self.rain[i], self.snow[i])

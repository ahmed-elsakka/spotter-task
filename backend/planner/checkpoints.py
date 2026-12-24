"""Turn a provider route into checkpoints with ETAs, weather and risk."""

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from .geometry import slice_line
from .risk import Assessment, Weather

# Checkpoints are snapped to this grid (about 2 miles) for weather lookups, so that routes
# sharing a road also share forecasts.
WEATHER_GRID_DEGREES = 0.05


@dataclass
class Checkpoint:
    """A sampled point and the stretch of road it stands for (halfway to each neighbour)."""

    mile: float
    start_mile: float
    end_mile: float
    lat: float
    lon: float
    eta: datetime
    weather: Weather = None
    assessment: Assessment = None

    @property
    def miles(self):
        return self.end_mile - self.start_mile

    @property
    def weather_location(self):
        def snap(value):
            return round(round(value / WEATHER_GRID_DEGREES) * WEATHER_GRID_DEGREES, 3)

        return snap(self.lat), snap(self.lon)


@dataclass
class RouteResult:
    id: str
    route: object
    checkpoints: list

    def miles_at(self, risk):
        return sum(c.miles for c in self.checkpoints if c.assessment.risk == risk)

    @property
    def worst_risk(self):
        return max(c.assessment.risk for c in self.checkpoints)

    @property
    def average_risk(self):
        """Mean risk level from 0 (Low) to 4 (No Travel), weighted by miles."""
        weighted = sum(c.assessment.risk * c.miles for c in self.checkpoints)
        return weighted / sum(c.miles for c in self.checkpoints)

    def segments(self):
        """The route line cut where the risk level can change."""
        for c in self.checkpoints:
            points = slice_line(self.route.points, self.route.miles, c.start_mile, c.end_mile)
            yield c.assessment.risk, points


def sample_miles(total_miles, interval):
    """0, interval, 2 x interval, ... and always the destination."""
    miles = list(np.arange(0, total_miles, interval, dtype=float))
    # A last gap under a tenth of the interval would only duplicate the destination.
    if len(miles) > 1 and total_miles - miles[-1] < interval * 0.1:
        miles.pop()
    return [*miles, float(total_miles)]


def build_checkpoints(route, departure, interval):
    miles = sample_miles(route.length_miles, interval)
    borders = [0.0, *((a + b) / 2 for a, b in zip(miles, miles[1:])), miles[-1]]
    checkpoints = []
    for i, mile in enumerate(miles):
        lat, lon = route.position_at(mile)
        checkpoints.append(
            Checkpoint(
                mile=mile,
                start_mile=borders[i],
                end_mile=borders[i + 1],
                lat=float(lat),
                lon=float(lon),
                eta=departure + timedelta(seconds=route.seconds_at(mile)),
            )
        )
    return checkpoints

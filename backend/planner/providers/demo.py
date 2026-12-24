"""Synthetic routes and weather for running without API keys. The UI labels this as demo data."""

import time

import numpy as np

from planner.geometry import METERS_PER_MILE, cumulative_miles, haversine

from .base import HOUR, Forecast, Place, ProviderRoute

CITIES = [
    Place("Atlanta, GA", 33.749, -84.388),
    Place("Boise, ID", 43.615, -116.202),
    Place("Chicago, IL", 41.878, -87.630),
    Place("Dallas, TX", 32.777, -96.797),
    Place("Denver, CO", 39.739, -104.990),
    Place("Kansas City, MO", 39.100, -94.578),
    Place("Los Angeles, CA", 34.052, -118.244),
    Place("Memphis, TN", 35.150, -90.049),
    Place("Minneapolis, MN", 44.978, -93.265),
    Place("Nashville, TN", 36.163, -86.781),
    Place("New York, NY", 40.713, -74.006),
    Place("Omaha, NE", 41.257, -95.935),
    Place("Phoenix, AZ", 33.448, -112.074),
    Place("Salt Lake City, UT", 40.761, -111.891),
    Place("Seattle, WA", 47.606, -122.332),
    Place("St. Louis, MO", 38.627, -90.199),
]

# (sideways bulge as a share of trip length, average mph, name)
SHAPES = [
    (0.02, 60, "northern corridor"),
    (-0.12, 58, "southern corridor"),
    (0.16, 56, "far north"),
]

# (lat, lon, eastward degrees per hour, radius in degrees, peak) for each weather system
STORMS = {
    "wind": [(41.5, -101.0, 0.16, 2.6, 34.0), (36.0, -90.0, 0.10, 2.2, 18.0)],
    "rain": [(38.0, -95.0, 0.14, 2.0, 0.55), (34.5, -88.0, 0.12, 1.8, 0.9)],
    "snow": [(42.3, -99.0, 0.15, 1.9, 2.4), (41.0, -110.0, 0.12, 1.6, 1.6)],
}


class DemoProvider:
    def search_places(self, query):
        words = query.lower().replace(",", " ").split()
        return [c for c in CITIES if all(word in c.label.lower() for word in words)][:6]

    def place_at(self, lat, lon):
        def miles_away(city):
            return haversine((lat, lon), (city.lat, city.lon))

        nearest = min(CITIES, key=miles_away)
        if miles_away(nearest) > 400:
            return None
        return Place(f"Near {nearest.label}", lat, lon)

    def routes(self, origin, destination, departure, load_lb, via=None, alternatives=0):
        return [self._route(origin, destination, *shape) for shape in SHAPES]

    @staticmethod
    def _route(origin, destination, bulge, mph, via):
        origin, destination = np.array(origin, float), np.array(destination, float)
        t = np.linspace(0, 1, 400)
        direct = destination - origin
        normal = np.array([abs(direct[1]), -direct[0] * np.sign(direct[1] or 1)])
        wobble = 0.006 * np.sin(t * 23 + bulge * 50) * np.sin(np.pi * t)
        shape = bulge * np.sin(np.pi * t) ** 0.8 + wobble
        points = origin + t[:, None] * direct + shape[:, None] * normal
        meters = cumulative_miles(points)[-1] * METERS_PER_MILE * 1.08
        duration = meters / METERS_PER_MILE / mph * HOUR
        # Slower near both cities, so that ETAs are not a constant speed.
        progress = np.linspace(0, 1, 41)
        pace = 1 + 0.5 * (np.exp(-progress * 25) + np.exp((progress - 1) * 25))
        seconds = np.concatenate([[0], np.cumsum((pace[1:] + pace[:-1]) / 2)])
        return ProviderRoute(
            points, meters, duration, progress * meters, seconds / seconds[-1] * duration, via
        )

    def forecasts(self, locations, hours):
        start = int(time.time() // HOUR * HOUR)
        clock = np.arange(hours + 3)
        return {place: self._forecast(place, start, clock) for place in locations}

    @staticmethod
    def _forecast(place, start, clock):
        def field(name):
            total = np.zeros(len(clock))
            for lat, lon, drift, radius, peak in STORMS[name]:
                dx = (place[1] - lon - drift * clock) * np.cos(np.radians(lat))
                total += peak * np.exp(-((place[0] - lat) ** 2 + dx**2) / (2 * radius**2))
            return total

        ripple = np.sin(place[0] * 1.7 + clock / 9) * np.cos(place[1] * 1.3)
        wind = 10 + 3 * ripple + field("wind")
        return Forecast(
            start=start,
            wind=tuple(np.round(wind, 1).tolist()),
            gust=tuple(np.round(wind * 1.35, 1).tolist()),
            rain=tuple(np.round(field("rain"), 3).tolist()),
            snow=tuple(np.round(field("snow"), 2).tolist()),
        )

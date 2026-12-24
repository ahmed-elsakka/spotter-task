"""Synthetic routes and weather for running without API keys. The UI labels this as demo data."""

import time

import numpy as np

from planner.geometry import METERS_PER_MILE, cumulative_miles, haversine

from .base import HOUR, Forecast, Place, ProviderRoute

CITIES = [
    Place("Atlanta, GA", 33.749, -84.388, "US"),
    Place("Boise, ID", 43.615, -116.202, "US"),
    Place("Chicago, IL", 41.878, -87.630, "US"),
    Place("Dallas, TX", 32.777, -96.797, "US"),
    Place("Denver, CO", 39.739, -104.990, "US"),
    Place("Kansas City, MO", 39.100, -94.578, "US"),
    Place("Los Angeles, CA", 34.052, -118.244, "US"),
    Place("Memphis, TN", 35.150, -90.049, "US"),
    Place("Minneapolis, MN", 44.978, -93.265, "US"),
    Place("Nashville, TN", 36.163, -86.781, "US"),
    Place("New York, NY", 40.713, -74.006, "US"),
    Place("Omaha, NE", 41.257, -95.935, "US"),
    Place("Phoenix, AZ", 33.448, -112.074, "US"),
    Place("Salt Lake City, UT", 40.761, -111.891, "US"),
    Place("Seattle, WA", 47.606, -122.332, "US"),
    Place("St. Louis, MO", 38.627, -90.199, "US"),
    Place("Berlin, Germany", 52.520, 13.405, "DE"),
    Place("Istanbul, Turkey", 41.008, 28.978, "TR"),
    Place("Johannesburg, South Africa", -26.204, 28.047, "ZA"),
    Place("London, United Kingdom", 51.507, -0.128, "GB"),
    Place("Madrid, Spain", 40.417, -3.704, "ES"),
    Place("Melbourne, Australia", -37.814, 144.963, "AU"),
    Place("Mexico City, Mexico", 19.433, -99.133, "MX"),
    Place("Mumbai, India", 19.076, 72.878, "IN"),
    Place("New Delhi, India", 28.614, 77.209, "IN"),
    Place("Paris, France", 48.857, 2.352, "FR"),
    Place("Sao Paulo, Brazil", -23.551, -46.633, "BR"),
    Place("Sydney, Australia", -33.869, 151.209, "AU"),
    Place("Tokyo, Japan", 35.677, 139.650, "JP"),
    Place("Toronto, Canada", 43.653, -79.383, "CA"),
]

# (sideways bulge as a share of trip length, average mph, name)
SHAPES = [
    (0.02, 60, "northern corridor"),
    (-0.12, 58, "southern corridor"),
    (0.16, 56, "far north"),
]

# (lat, lon, eastward degrees per hour, radius in degrees, peak) for each weather system.
# The pattern repeats around the world, so that demo trips anywhere meet some weather.
STORM_SPACING = (20, 45)  # degrees of latitude and longitude
STORMS = {
    "wind": [(41.5, -101.0, 0.16, 2.6, 34.0), (36.0, -90.0, 0.10, 2.2, 18.0)],
    "rain": [(38.0, -95.0, 0.14, 2.0, 0.55), (34.5, -88.0, 0.12, 1.8, 0.9)],
    "snow": [(42.3, -99.0, 0.15, 1.9, 2.4), (41.0, -110.0, 0.12, 1.6, 1.6)],
}


def wrap(offset, period):
    """The offset to the nearest repeat of a pattern."""
    return (offset + period / 2) % period - period / 2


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
        return Place(f"Near {nearest.label}", lat, lon, nearest.country)

    def routes(self, origin, destination, departure, load_lb, country, via=None, alternatives=0):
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
                dy = wrap(place[0] - lat, STORM_SPACING[0])
                dx = wrap(place[1] - lon - drift * clock, STORM_SPACING[1])
                dx = dx * np.cos(np.radians(place[0]))
                total += peak * np.exp(-(dy**2 + dx**2) / (2 * radius**2))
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

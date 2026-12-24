"""TomTom Search (geocoding) and Routing (truck routes with alternatives)."""

import logging
from collections import defaultdict
from urllib.parse import quote

import numpy as np
import requests
from django.conf import settings

from planner.exceptions import NotConfigured, PlanningError, UpstreamError
from planner.geometry import cumulative_miles

from .base import Place, ProviderRoute

logger = logging.getLogger(__name__)

BASE_URL = "https://api.tomtom.com"
KG_PER_LB = 0.45359237
EMPTY_TRUCK_LB = 35_000
LEGAL_GROSS_LB = 80_000

# A standard US 53 ft tractor-trailer, in meters.
TRUCK = {
    "travelMode": "truck",
    "vehicleCommercial": "true",
    "vehicleLength": 22.0,
    "vehicleWidth": 2.6,
    "vehicleHeight": 4.11,
}
NO_ROUTE_CODES = {"NO_ROUTE_FOUND", "MAP_MATCHING_FAILURE"}


class TomTomProvider:
    def search_places(self, query):
        data = self._get(
            f"/search/2/search/{quote(query, safe='')}.json",
            {
                "typeahead": "true",
                "limit": 6,
                "countrySet": "US",
                "idxSet": "Geo,PAD,Addr,Str",
            },
        )
        return [
            Place(
                label=result["address"]["freeformAddress"],
                lat=result["position"]["lat"],
                lon=result["position"]["lon"],
            )
            for result in data.get("results", [])
            if result.get("address", {}).get("freeformAddress")
        ]

    def place_at(self, lat, lon):
        """Name a point picked on the map, or None if it is not near a US address or road."""
        data = self._get(f"/search/2/reverseGeocode/{lat:.6f},{lon:.6f}.json", {})
        address = next((item["address"] for item in data.get("addresses", [])), {})
        if address.get("countryCode") != "US":
            return None
        return Place(address.get("freeformAddress") or f"{lat:.4f}, {lon:.4f}", lat, lon)

    def routes(self, origin, destination, departure, load_lb, via=None, alternatives=0):
        """Truck routes between two (lat, lon) points.

        `via` is an optional (lat, lon, radius_m) area to pass through without stopping.
        """
        stops = [f"{origin[0]:.6f},{origin[1]:.6f}", f"{destination[0]:.6f},{destination[1]:.6f}"]
        if via:
            stops.insert(1, f"circle({via[0]:.5f},{via[1]:.5f},{int(via[2])})")
        gross_lb = min(load_lb + EMPTY_TRUCK_LB, LEGAL_GROSS_LB)
        data = self._get(
            f"/routing/1/calculateRoute/{':'.join(stops)}/json",
            {
                **TRUCK,
                "vehicleWeight": round(gross_lb * KG_PER_LB),
                "departAt": departure.isoformat(timespec="seconds"),
                "maxAlternatives": alternatives,
                "routeType": "fastest",
                "traffic": "true",
                "extendedRouteRepresentation": ["distance", "travelTime"],
                "sectionType": "importantRoadStretch",
            },
        )
        return [self._parse_route(route) for route in data.get("routes", [])]

    @staticmethod
    def _parse_route(route):
        summary = route["summary"]
        length, duration = summary["lengthInMeters"], summary["travelTimeInSeconds"]
        points = np.array(
            [(p["latitude"], p["longitude"]) for leg in route["legs"] for p in leg["points"]]
        )
        knots = {0: 0, length: duration}
        for step in route.get("progress", []):
            if "distanceInMeters" in step and "travelTimeInSeconds" in step:
                knots[step["distanceInMeters"]] = step["travelTimeInSeconds"]
        meters = sorted(knots)
        return ProviderRoute(
            points=points,
            length_m=length,
            duration_s=duration,
            progress_m=np.array(meters, float),
            progress_s=np.array([knots[m] for m in meters], float),
            via=main_roads(route.get("sections", []), points),
        )

    @staticmethod
    def _get(path, params):
        if not settings.TOMTOM_API_KEY:
            raise NotConfigured(
                "TOMTOM_API_KEY is not set. Add it to backend/.env, or set DATA_MODE=demo."
            )
        try:
            response = requests.get(
                BASE_URL + path, params={**params, "key": settings.TOMTOM_API_KEY}, timeout=30
            )
        except requests.RequestException as exc:
            # The exception text contains the URL, and so the key: log only its type.
            logger.warning("TomTom request failed: %s", type(exc).__name__)
            raise UpstreamError("The routing service could not be reached. Try again.") from None
        if response.ok:
            return response.json()

        code = _error_code(response)
        logger.warning("TomTom returned %s %s", response.status_code, code)
        if code in NO_ROUTE_CODES:
            raise PlanningError("No truck route was found between these places.")
        if response.status_code == 403:
            raise UpstreamError("TomTom rejected the API key, or its daily limit was reached.")
        if response.status_code == 429:
            raise UpstreamError("The routing service is busy. Wait a few seconds and try again.")
        raise UpstreamError("The routing service returned an error. Try again.")


def _error_code(response):
    try:
        return response.json().get("detailedError", {}).get("code", "")
    except (ValueError, AttributeError):
        return ""


def main_roads(sections, points, limit=2):
    """The numbered roads that carry most of the route, in travel order: "I-80, I-76"."""
    miles_along = cumulative_miles(points)
    miles, first_seen = defaultdict(float), {}
    for section in sections:
        numbers = section.get("roadNumbers") or []
        if section.get("sectionType") != "IMPORTANT_ROAD_STRETCH" or not numbers:
            continue
        road, start, end = numbers[0]["text"], section["startPointIndex"], section["endPointIndex"]
        miles[road] += miles_along[end] - miles_along[start]
        first_seen[road] = min(start, first_seen.get(road, start))
    longest = sorted(miles, key=miles.get, reverse=True)[:limit]
    return ", ".join(sorted(longest, key=first_seen.get))

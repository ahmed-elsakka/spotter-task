"""Get up to three meaningfully different truck routes."""

from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .exceptions import PlanningError, UpstreamError
from .geometry import METERS_PER_MILE, MILES_PER_DEGREE, haversine, overlap

WANTED = 3
SAME_ROUTE_OVERLAP = 0.9
MAX_DETOUR = 1.5  # times the fastest duration


def find_routes(provider, origin, destination, departure, load_lb):
    candidates = provider.routes(origin, destination, departure, load_lb, alternatives=5)
    if not candidates:
        raise PlanningError("No truck route was found between these places.")
    chosen = pick_distinct(candidates)
    if len(chosen) < WANTED:
        chosen = pick_distinct(
            chosen
            + _routes_via_detours(provider, chosen[0], origin, destination, departure, load_lb)
        )
    return chosen


def pick_distinct(candidates):
    """The fastest routes, skipping any that mostly repeat one already chosen."""
    candidates = sorted(candidates, key=lambda route: route.duration_s)
    limit = candidates[0].duration_s * MAX_DETOUR
    chosen = []
    for route in candidates:
        if route.duration_s > limit:
            break
        if all(overlap(route.points, other.points) < SAME_ROUTE_OVERLAP for other in chosen):
            chosen.append(route)
        if len(chosen) == WANTED:
            break
    return chosen


def _routes_via_detours(provider, fastest, *trip):
    """Ask for a route through an area on each side of the fastest route's midpoint."""

    def request(area):
        try:
            return provider.routes(*trip, via=area)
        except (PlanningError, UpstreamError):
            return []  # e.g. the area is at sea; the routes already found are still useful

    with ThreadPoolExecutor(max_workers=2) as pool:
        return [route for found in pool.map(request, detour_areas(fastest)) for route in found]


def detour_areas(route):
    start, end = route.points[0], route.points[-1]
    middle = route.position_at(route.length_miles / 2)
    direct_miles = float(haversine(start, end))
    offset = float(np.clip(direct_miles * 0.15, 4, 120))
    scale = np.array([MILES_PER_DEGREE, MILES_PER_DEGREE * np.cos(np.radians(middle[0]))])
    direction = (end - start) * scale
    length = np.linalg.norm(direction)
    if length == 0:
        return []
    sideways = np.array([-direction[1], direction[0]]) / length * offset / scale
    radius_m = offset * 0.35 * METERS_PER_MILE
    return [(*(middle + sign * sideways), radius_m) for sign in (1, -1)]

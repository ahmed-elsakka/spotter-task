"""Distance and polyline helpers. Points are (lat, lon) rows; distances are miles."""

import numpy as np

EARTH_RADIUS_MILES = 3958.7613
MILES_PER_DEGREE = 69.0
METERS_PER_MILE = 1609.344


def haversine(a, b):
    a, b = np.radians(np.asarray(a, float)), np.radians(np.asarray(b, float))
    dlat, dlon = b[..., 0] - a[..., 0], b[..., 1] - a[..., 1]
    h = np.sin(dlat / 2) ** 2 + np.cos(a[..., 0]) * np.cos(b[..., 0]) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def cumulative_miles(points, total_miles=None):
    """Distance from the start to each point, scaled to the provider's total when given."""
    miles = np.concatenate([[0.0], np.cumsum(haversine(points[:-1], points[1:]))])
    if total_miles and miles[-1] > 0:
        miles *= total_miles / miles[-1]
    return miles


def position_at(points, miles, mile):
    return np.stack(
        [np.interp(mile, miles, points[:, 0]), np.interp(mile, miles, points[:, 1])], axis=-1
    )


def slice_line(points, miles, start, end):
    inside = points[(miles > start) & (miles < end)]
    ends = position_at(points, miles, np.array([start, end]))
    return np.vstack([ends[:1], inside, ends[1:]])


def simplify(points, tolerance_miles=0.05):
    """Douglas-Peucker. Endpoints are always kept."""
    if len(points) < 3:
        return points
    scale = MILES_PER_DEGREE * np.array([1.0, np.cos(np.radians(points[:, 0].mean()))])
    xy = points * scale
    keep = np.zeros(len(points), bool)
    keep[[0, -1]] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        if last - first < 2:
            continue
        distances = _distance_to_segment(xy[first + 1 : last], xy[first], xy[last])
        farthest = int(distances.argmax())
        if distances[farthest] > tolerance_miles:
            split = first + 1 + farthest
            keep[split] = True
            stack += [(first, split), (split, last)]
    return points[keep]


def _distance_to_segment(points, start, end):
    line = end - start
    length_squared = float(line @ line)
    if length_squared == 0:
        return np.linalg.norm(points - start, axis=1)
    t = np.clip((points - start) @ line / length_squared, 0, 1)
    return np.linalg.norm(points - (start + t[:, None] * line), axis=1)


def resample(points, step_miles):
    miles = cumulative_miles(points)
    count = max(2, int(np.ceil(miles[-1] / step_miles)) + 1)
    return position_at(points, miles, np.linspace(0, miles[-1], count))


def distance_to_points(queries, targets):
    """Miles from each query point to its nearest target (flat-earth approximation)."""
    mid_lat = np.radians(targets[:, 0].mean())
    scale = MILES_PER_DEGREE * np.array([1.0, np.cos(mid_lat)])
    queries, targets = queries * scale, targets * scale
    nearest = np.empty(len(queries))
    for i in range(0, len(queries), 500):
        delta = queries[i : i + 500, None, :] - targets[None, :, :]
        nearest[i : i + 500] = np.sqrt((delta**2).sum(axis=2).min(axis=1))
    return nearest


def overlap(a, b, within_miles=2.0):
    """Share of route a that runs along route b, from 0 to 1."""
    distances = distance_to_points(resample(a, 3), resample(b, 1))
    return float((distances <= within_miles).mean())

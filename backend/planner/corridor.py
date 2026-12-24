"""The forecast grid behind the heatmap: every node within reach of a route, for 0-48 hours."""

import numpy as np

from .exceptions import UpstreamError
from .geometry import MILES_PER_DEGREE, cumulative_miles, distance_to_points, resample

HOURS = 48
MAX_NODES = 180


def corridor_width(paths):
    """Half-width in miles, wider for longer trips."""
    longest = max(cumulative_miles(path)[-1] for path in paths)
    return float(np.clip(longest * 0.04, 12, 45))


def build_grid(paths, max_nodes=MAX_NODES):
    """The finest regular grid that covers the corridor with at most `max_nodes` nodes."""
    half_width = corridor_width(paths)
    line = np.vstack([resample(path, 4) for path in paths])
    spacing = 5.0
    while True:
        # Interpolation at the edge of the corridor also needs the nodes just outside it.
        reach = half_width + spacing * 0.8
        d_lat = spacing / MILES_PER_DEGREE
        d_lon = d_lat / np.cos(np.radians(line[:, 0].mean()))
        margin = reach / spacing * np.array([d_lat, d_lon])
        lat0, lon0 = line.min(axis=0) - margin
        rows, cols = np.ceil((line.max(axis=0) + margin - (lat0, lon0)) / (d_lat, d_lon)) + 1
        rows, cols = int(rows), int(cols)
        if rows * cols <= max_nodes * 40:
            lat, lon = np.meshgrid(
                lat0 + d_lat * np.arange(rows), lon0 + d_lon * np.arange(cols), indexing="ij"
            )
            nodes = np.column_stack([lat.ravel(), lon.ravel()])
            index = np.flatnonzero(distance_to_points(nodes, line) <= reach)
            if len(index) <= max_nodes:
                break
        spacing *= 1.15
    return {
        "lat0": float(lat0),
        "lon0": float(lon0),
        "d_lat": float(d_lat),
        "d_lon": float(d_lon),
        "rows": rows,
        "cols": cols,
        "half_width_miles": half_width,
        "index": index.tolist(),
    }, [(round(float(a), 3), round(float(b), 3)) for a, b in nodes[index]]


def corridor_forecast(paths, provider):
    grid, nodes = build_grid(paths)
    forecasts = provider.forecasts(nodes, HOURS)
    ordered = [forecasts[node] for node in nodes]
    # A cached batch may start an hour earlier than a fresh one: align them all to the latest.
    start = max(forecast.start for forecast in ordered)
    count = HOURS + 1

    def series(name):
        rows = []
        for forecast in ordered:
            skip = (start - forecast.start) // 3600
            values = getattr(forecast, name)[skip : skip + count]
            if len(values) < count or None in values:
                raise UpstreamError("The weather service returned an incomplete forecast.")
            rows.append(values)
        return rows

    return {
        "grid": grid,
        "start": start,
        "hours": count,
        "wind": series("wind"),
        "rain": series("rain"),
        "snow": series("snow"),
    }

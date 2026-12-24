from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from planner.checkpoints import RouteResult, build_checkpoints, sample_miles
from planner.geometry import METERS_PER_MILE, overlap, simplify
from planner.providers.base import ProviderRoute
from planner.risk import Assessment, Risk

DEPARTURE = datetime(2026, 1, 15, 12, tzinfo=timezone.utc)


def make_route(miles=100, hours=2, progress=None):
    points = np.column_stack([np.full(50, 40.0), np.linspace(-100, -98, 50)])
    meters = miles * METERS_PER_MILE
    knots = progress or [(0, 0), (1, 1)]
    return ProviderRoute(
        points,
        meters,
        hours * 3600,
        np.array([share * meters for share, _ in knots]),
        np.array([share * hours * 3600 for _, share in knots]),
    )


@pytest.mark.parametrize(
    "total, interval, expected",
    [
        (100, 25, [0, 25, 50, 75, 100]),
        (110, 50, [0, 50, 100, 110]),
        (101, 25, [0, 25, 50, 75, 101]),
        (7, 10, [0, 7]),
    ],
)
def test_sample_miles(total, interval, expected):
    assert sample_miles(total, interval) == expected


def test_eta_follows_route_progress_not_average_speed():
    slow_start = make_route(progress=[(0, 0), (0.5, 0.75), (1, 1)])
    checkpoints = build_checkpoints(slow_start, DEPARTURE, 50)
    assert [c.eta - DEPARTURE for c in checkpoints] == [
        timedelta(0),
        timedelta(minutes=90),
        timedelta(hours=2),
    ]


def test_checkpoint_stretches_cover_the_route_once():
    checkpoints = build_checkpoints(make_route(110), DEPARTURE, 25)
    assert checkpoints[0].start_mile == 0
    assert checkpoints[-1].end_mile == pytest.approx(110)
    for a, b in zip(checkpoints, checkpoints[1:]):
        assert a.end_mile == b.start_mile


def test_average_risk_is_weighted_by_miles():
    route = make_route(100)
    checkpoints = build_checkpoints(route, DEPARTURE, 50)  # stretches of 25, 50 and 25 miles
    for checkpoint, risk in zip(checkpoints, [Risk.LOW, Risk.SEVERE, Risk.LOW]):
        checkpoint.assessment = Assessment(risk, (), False)
    result = RouteResult("A", route, checkpoints)
    assert result.miles_at(Risk.SEVERE) == pytest.approx(50)
    assert result.average_risk == pytest.approx(1.5)


def test_simplify_keeps_corners_and_drops_straight_points():
    line = np.array([(40, -100), (40, -99.5), (40, -99), (41, -99)], float)
    assert simplify(line).tolist() == [[40, -100], [40, -99], [41, -99]]


def test_overlap():
    a = make_route().points
    assert overlap(a, a) == 1
    assert overlap(a, a + [1, 0]) == 0

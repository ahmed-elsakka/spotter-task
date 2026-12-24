from unittest.mock import Mock

from planner.exceptions import PlanningError
from planner.route_options import detour_areas, find_routes, pick_distinct

from .test_checkpoints import make_route


def shifted(degrees, hours=2):
    route = make_route(hours=hours)
    route.points = route.points + [degrees, 0]
    return route


def test_near_duplicates_and_long_detours_are_dropped():
    fast, copy, other, too_slow = shifted(0), shifted(0.001, 2.1), shifted(1, 2.5), shifted(2, 9)
    assert pick_distinct([too_slow, other, copy, fast]) == [fast, other]


def test_detours_fill_missing_options_on_both_sides():
    north, south = shifted(1, 2.4), shifted(-1, 2.5)
    provider = Mock()
    provider.routes.side_effect = lambda *trip, via=None, alternatives=0: (
        [shifted(0)] if via is None else [north if via[0] > 40 else south]
    )
    assert find_routes(provider, None, None, None, 0, "US")[1:] == [north, south]


def test_failed_detours_keep_the_routes_already_found():
    provider = Mock()
    provider.routes.side_effect = [[shifted(0)], PlanningError(), PlanningError()]
    assert len(find_routes(provider, None, None, None, 0, "US")) == 1


def test_detour_areas_are_on_opposite_sides():
    first, second = detour_areas(make_route())
    assert (first[0] - 40) * (second[0] - 40) < 0

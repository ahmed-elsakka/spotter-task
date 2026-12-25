from types import SimpleNamespace

from planner.recommendation import recommend
from planner.risk import Risk


def result(route_id, hours, **miles):
    """A route described by its miles at each risk level."""
    by_risk = {Risk[name.upper()]: value for name, value in miles.items()}
    total = sum(by_risk.values())
    return SimpleNamespace(
        id=route_id,
        route=SimpleNamespace(duration_s=hours * 3600),
        miles_at=lambda risk: by_risk.get(risk, 0),
        worst_risk=max(by_risk),
        average_risk=sum(risk * value for risk, value in by_risk.items()) / total,
    )


def order(*results):
    return [r.id for r in recommend(results).ranked]


def test_fewest_severe_miles_beats_everything_below_it():
    a = result("A", 5, low=90, severe=10)
    b = result("B", 9, moderate=20, high=100)
    assert order(a, b) == ["B", "A"]


def test_then_fewest_high_miles():
    assert order(result("A", 5, low=80, high=20), result("B", 6, moderate=95, high=5)) == ["B", "A"]


def test_then_lowest_average_risk():
    a = result("A", 5, low=50, moderate=50)
    b = result("B", 6, low=80, moderate=20)
    assert order(a, b) == ["B", "A"]


def test_then_shortest_travel_time():
    recommendation = recommend([result("A", 6, low=100), result("B", 5, low=90)])
    assert recommendation.ranked[0].id == "B"
    assert "travel time" in recommendation.reasons[0]


def test_no_travel_ranks_below_any_open_route():
    a = result("A", 5, low=99, no_travel=1)
    b = result("B", 9, severe=100)
    recommendation = recommend([a, b])
    assert recommendation.ranked[0].id == "B"
    assert recommendation.can_travel


def test_do_not_depart_when_every_route_is_closed():
    recommendation = recommend(
        [result("A", 5, low=50, no_travel=50), result("B", 9, low=90, no_travel=10)]
    )
    assert recommendation.ranked[0].id == "B"
    assert not recommendation.can_travel
    assert "Do not depart" in recommendation.headline


def test_explains_the_deciding_criterion_and_the_time_cost():
    a = result("A", 5, low=80, severe=20)
    b = result("B", 5.5, low=100)
    assert recommend([a, b]).reasons == [
        "Fewer Severe miles than Route A: 0 mi against 20 mi.",
        "It takes 30 min longer than Route A, the fastest.",
    ]


def test_single_route():
    assert recommend([result("A", 5, low=10)]).reasons == []


def test_numbers_match_the_rounding_on_the_route_cards():
    a = result("A", 5, low=87.5, high=12.5)
    b = result("B", 5, low=60, high=40)
    assert recommend([a, b]).reasons[0] == "Fewer High miles than Route B: 13 mi against 40 mi."


def test_average_risk_is_explained_with_level_names():
    calm = result("A", 6, low=90, moderate=10)
    unsettled = result("B", 5, low=20, moderate=80)
    slightly_calmer = result("C", 7, low=95, moderate=5)
    assert recommend([calm, unsettled]).reasons[0] == (
        "Lower average risk than Route B: Low against Moderate."
    )
    assert recommend([calm, slightly_calmer]).reasons[0] == (
        "Lower average risk than Route A, although both are Low."
    )

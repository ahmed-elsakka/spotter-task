"""Rank routes by the brief's order of preference and explain the choice in words."""

from dataclasses import dataclass

from .risk import Risk


@dataclass(frozen=True)
class Recommendation:
    ranked: list  # RouteResult, best first
    can_travel: bool
    headline: str
    reasons: list


def whole(value):
    """Round halves up, as the frontend does. Python's round() would turn 12.5 into 12."""
    return int(value + 0.5)


def whole_minutes(seconds):
    return whole(whole(seconds) / 60)


def ranking_key(result):
    """Lower is better, compared left to right.

    No Travel miles come first because no other advantage can justify them. Values are rounded so
    that a difference nobody would notice cannot outrank the next criterion.
    """
    return (
        whole(result.miles_at(Risk.NO_TRAVEL)),
        whole(result.miles_at(Risk.SEVERE)),
        whole(result.miles_at(Risk.HIGH)),
        round(result.average_risk, 2),
        whole_minutes(result.route.duration_s),
    )


CRITERIA = (
    ("No Travel miles", lambda value: f"{value:,} mi"),
    ("Severe miles", lambda value: f"{value:,} mi"),
    ("High miles", lambda value: f"{value:,} mi"),
    ("average risk", lambda value: Risk.nearest(value).label),
    ("travel time", lambda value: format_minutes(value)),
)


def recommend(results):
    ranked = sorted(results, key=ranking_key)
    best = ranked[0]
    can_travel = best.worst_risk < Risk.NO_TRAVEL
    if can_travel:
        headline = f"Take Route {best.id}"
    else:
        headline = "Do not depart: every route has No Travel conditions"
    return Recommendation(ranked, can_travel, headline, _reasons(ranked, can_travel))


def _reasons(ranked, can_travel):
    best = ranked[0]
    reasons = []
    if not can_travel:
        reasons.append(
            f"Route {best.id} is the least affected, but still has "
            f"{_miles(best.miles_at(Risk.NO_TRAVEL))} of No Travel. "
            "Try a later departure or a lighter load."
        )
    if len(ranked) > 1:
        reasons.append(_comparison(best, ranked[1]))

    fastest = min(ranked, key=lambda result: result.route.duration_s)
    extra = whole_minutes(best.route.duration_s) - whole_minutes(fastest.route.duration_s)
    if extra > 0:
        reasons.append(
            f"It takes {format_minutes(extra)} longer than Route {fastest.id}, the fastest."
        )
    elif can_travel and len(ranked) > 1:
        reasons.append("It is also the fastest route.")
    return reasons


def _comparison(best, runner_up):
    """Name the first criterion that separates the best route from the next one."""
    for (name, show), ours, theirs in zip(CRITERIA, ranking_key(best), ranking_key(runner_up)):
        if ours != theirs:
            if show(ours) == show(theirs):  # averages can differ within one level
                return f"Lower {name} than Route {runner_up.id}, although both are {show(ours)}."
            word = "Shorter" if name == "travel time" else "Fewer" if "miles" in name else "Lower"
            return f"{word} {name} than Route {runner_up.id}: {show(ours)} against {show(theirs)}."
    return f"Route {runner_up.id} scores the same on every criterion."


def _miles(value):
    return f"{max(1, whole(value)):,} mi"


def format_minutes(minutes):
    hours, minutes = divmod(int(minutes), 60)
    if not hours:
        return f"{minutes} min"
    return f"{hours} h {minutes} min" if minutes else f"{hours} h"

"""The risk and load rules from the brief. Everything that classifies weather lives here."""

from dataclasses import dataclass
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def key(self):
        return self.name.lower()

    @property
    def label(self):
        return self.name.replace("_", " ").title()

    @classmethod
    def nearest(cls, average):
        """The level closest to an average. Halfway counts as the higher level."""
        return cls(int(average + 0.5))


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    gust_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass(frozen=True)
class Assessment:
    risk: Risk
    drivers: tuple  # conditions that produced the overall risk
    raised_by_load: bool


# Lower bound of Moderate, High, Severe and No Travel. A value on a shared edge takes the
# higher level, except that rain and snow are No Travel only strictly above the last bound.
WIND_MPH = (25.0, 35.0, 45.0, 55.0)
RAIN_IN_HR = (0.10, 0.25, 0.50, 1.00)
SNOW_IN_HR = (0.5, 1.0, 2.0, 3.0)

HEAVY_LOAD_LB = 30_000
VERY_HEAVY_LOAD_LB = 40_000


def wind_thresholds(load_lb):
    """Wind bounds after the load rules.

    >30,000 lb turns 45-54 mph into No Travel; >40,000 lb also turns 35-44 mph into Severe.
    """
    moderate, high, severe, no_travel = WIND_MPH
    if load_lb > HEAVY_LOAD_LB:
        no_travel = severe
    if load_lb > VERY_HEAVY_LOAD_LB:
        severe = high
    return (moderate, high, severe, no_travel)


def classify_wind(mph, load_lb=0):
    return Risk(sum(mph >= bound for bound in wind_thresholds(load_lb)))


def classify_precipitation(rate, bounds):
    *lower_bounds, no_travel = bounds
    if rate > no_travel:
        return Risk.NO_TRAVEL
    return Risk(sum(rate >= bound for bound in lower_bounds))


def assess(weather, load_lb):
    by_condition = {
        "wind": classify_wind(weather.wind_mph, load_lb),
        "rain": classify_precipitation(weather.rain_in_hr, RAIN_IN_HR),
        "snow": classify_precipitation(weather.snow_in_hr, SNOW_IN_HR),
    }
    risk = max(by_condition.values())
    drivers = tuple(name for name, level in by_condition.items() if level == risk) if risk else ()
    without_load = max(classify_wind(weather.wind_mph), by_condition["rain"], by_condition["snow"])
    return Assessment(risk=risk, drivers=drivers, raised_by_load=risk > without_load)


def rules_for(load_lb):
    """Effective thresholds, sent to the frontend so the heatmap never re-implements the rules."""
    return {
        "wind": list(wind_thresholds(load_lb)),
        "rain": list(RAIN_IN_HR),
        "snow": list(SNOW_IN_HR),
    }

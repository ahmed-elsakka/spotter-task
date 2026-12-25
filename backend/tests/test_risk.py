import pytest

from planner.risk import (
    RAIN_IN_HR,
    SNOW_IN_HR,
    Risk,
    Weather,
    assess,
    classify_precipitation,
    classify_wind,
)

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Risk


@pytest.mark.parametrize(
    "mph, expected",
    [
        (0, LOW),
        (24.9, LOW),
        (25, MODERATE),
        (34.5, MODERATE),
        (35, HIGH),
        (44.9, HIGH),
        (45, SEVERE),
        (54.9, SEVERE),
        (55, NO_TRAVEL),
    ],
)
def test_wind(mph, expected):
    assert classify_wind(mph) == expected


@pytest.mark.parametrize(
    "mph, load_lb, expected",
    [
        (34.9, 45_000, MODERATE),
        (35, 40_000, HIGH),
        (35, 40_001, SEVERE),
        (44.9, 40_001, SEVERE),
        (45, 30_000, SEVERE),
        (45, 30_001, NO_TRAVEL),
        (45, 40_001, NO_TRAVEL),
        (55, 0, NO_TRAVEL),
    ],
)
def test_load_rules(mph, load_lb, expected):
    assert classify_wind(mph, load_lb) == expected


@pytest.mark.parametrize(
    "rate, expected",
    [
        (0.09, LOW),
        (0.10, MODERATE),
        (0.25, HIGH),
        (0.50, SEVERE),
        (1.00, SEVERE),
        (1.01, NO_TRAVEL),
    ],
)
def test_rain(rate, expected):
    assert classify_precipitation(rate, RAIN_IN_HR) == expected


@pytest.mark.parametrize(
    "rate, expected",
    [(0.49, LOW), (0.5, MODERATE), (1, HIGH), (2, SEVERE), (3, SEVERE), (3.1, NO_TRAVEL)],
)
def test_snow(rate, expected):
    assert classify_precipitation(rate, SNOW_IN_HR) == expected


def test_overall_risk_is_the_worst_condition():
    result = assess(Weather(wind_mph=26, gust_mph=70, rain_in_hr=0.3, snow_in_hr=1.5), 10_000)
    assert result.risk == HIGH
    assert result.drivers == ("rain", "snow")
    assert not result.raised_by_load


def test_raised_by_load_only_when_load_changes_the_overall_risk():
    windy = Weather(wind_mph=40, gust_mph=50, rain_in_hr=0, snow_in_hr=0)
    windy_and_snowy = Weather(wind_mph=40, gust_mph=50, rain_in_hr=0, snow_in_hr=2.5)
    assert assess(windy, 45_000).raised_by_load
    assert not assess(windy_and_snowy, 45_000).raised_by_load


@pytest.mark.parametrize(
    "average, label",
    [
        (0, "Low"),
        (0.49, "Low"),
        (0.5, "Moderate"),
        (1.5, "High"),
        (2.6, "Severe"),
        (4, "No Travel"),
    ],
)
def test_average_is_shown_as_the_nearest_level(average, label):
    assert Risk.nearest(average).label == label

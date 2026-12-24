from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest
import requests

from planner.exceptions import PlanningError, UpstreamError
from planner.providers.base import Forecast
from planner.providers.open_meteo import OpenMeteoProvider, parse_forecast
from planner.providers.tomtom import TomTomProvider

HOURLY = {
    "time": [3600, 7200, 10800],
    "wind_speed_10m": [10, 20, 30],
    "wind_gusts_10m": [11, 22, 33],
    "rain": [0.9, 0.1, 0.2],
    "showers": [0.9, 0.05, 0.0],
    "snowfall": [9, 1, 2],
}


def response(status=200, body=None):
    fake = Mock(status_code=status, ok=status < 400, text=str(body))
    fake.json.return_value = body
    return fake


def test_forecast_uses_the_hour_that_contains_the_eta():
    forecast = parse_forecast(HOURLY)
    weather = forecast.at(3600 + 1800)  # 01:30
    assert weather.wind_mph == 15  # halfway between the 01:00 and 02:00 instants
    assert weather.gust_mph == 22  # 01:00-02:00 is stamped 02:00 by Open-Meteo
    assert weather.rain_in_hr == pytest.approx(0.15)  # rain plus showers
    assert weather.snow_in_hr == 1


def test_forecast_outside_range_or_with_gaps_is_none_not_low_risk():
    forecast = parse_forecast(HOURLY)
    assert forecast.at(0) is None
    assert forecast.at(10800) is None
    gap = Forecast(0, (1, None), (1,), (0,), (0,))
    assert gap.at(10) is None


@patch("planner.providers.open_meteo.requests.get")
def test_open_meteo_caches_by_location(get):
    get.return_value = response(body=[{"hourly": HOURLY}, {"hourly": HOURLY}])
    places = [(40.0, -100.0), (41.0, -100.0)]
    assert set(OpenMeteoProvider().forecasts(places, 10)) == set(places)
    OpenMeteoProvider().forecasts(places, 10)
    assert get.call_count == 1
    assert get.call_args.kwargs["params"]["wind_speed_unit"] == "mph"
    assert get.call_args.kwargs["params"]["precipitation_unit"] == "inch"


@patch("planner.providers.open_meteo.requests.get")
def test_open_meteo_daily_limit_is_explained(get):
    get.return_value = response(429, {"reason": "Daily API request limit exceeded."})
    with pytest.raises(UpstreamError, match="tomorrow"):
        OpenMeteoProvider().forecasts([(40.0, -100.0)], 10)


TOMTOM_ROUTE = {
    "summary": {"lengthInMeters": 1000, "travelTimeInSeconds": 100},
    "legs": [
        {
            "points": [
                {"latitude": 40.0, "longitude": -100.0},
                {"latitude": 40.0, "longitude": -99.9},
                {"latitude": 40.0, "longitude": -99.8},
            ]
        }
    ],
    "progress": [
        {"pointIndex": 0, "travelTimeInSeconds": 0, "distanceInMeters": 0},
        {"pointIndex": 1, "travelTimeInSeconds": 70, "distanceInMeters": 500},
        {"pointIndex": 2, "travelTimeInSeconds": 100, "distanceInMeters": 1000},
    ],
    "sections": [
        {
            "sectionType": "IMPORTANT_ROAD_STRETCH",
            "startPointIndex": 0,
            "endPointIndex": 2,
            "roadNumbers": [{"text": "I-80"}],
        }
    ],
}


def tomtom_routes(load_lb=45_000, country="US", **kwargs):
    return TomTomProvider().routes(
        (40.0, -100.0),
        (40.0, -99.8),
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        load_lb,
        country,
        **kwargs,
    )


@pytest.fixture
def api_key(settings):
    settings.TOMTOM_API_KEY = "secret-key"


@patch("planner.providers.tomtom.requests.get")
def test_tomtom_route(get, api_key):
    get.return_value = response(body={"routes": [TOMTOM_ROUTE]})
    [route] = tomtom_routes(via=(41, -100, 5000), alternatives=2)
    assert route.via == "I-80"
    assert route.seconds_at(route.length_miles / 2) == pytest.approx(70)
    url, params = get.call_args.args[0], get.call_args.kwargs["params"]
    assert "circle(41.00000,-100.00000,5000)" in url
    assert params["travelMode"] == "truck"
    assert params["vehicleWeight"] == 36287  # the 80,000 lb limit


@patch("planner.providers.tomtom.requests.get")
def test_tomtom_no_route(get, api_key):
    get.return_value = response(400, {"detailedError": {"code": "NO_ROUTE_FOUND"}})
    with pytest.raises(PlanningError, match="No truck route"):
        tomtom_routes()


@patch("planner.providers.tomtom.requests.get")
def test_tomtom_failure_never_exposes_the_key(get, api_key, caplog):
    get.side_effect = requests.ConnectionError("https://api.tomtom.com/?key=secret-key")
    with pytest.raises(UpstreamError) as error:
        tomtom_routes()
    assert "secret-key" not in str(error.value) + caplog.text


@pytest.mark.parametrize(
    "country, load_lb, length, weight",
    [
        ("US", 10_000, 22.0, 20_412),
        ("MX", 80_000, 22.0, 36_287),
        ("DE", 10_000, 16.5, 19_536),
        ("", 80_000, 16.5, 40_000),
    ],
)
@patch("planner.providers.tomtom.requests.get")
def test_truck_size_follows_the_country(get, api_key, country, load_lb, length, weight):
    get.return_value = response(body={"routes": [TOMTOM_ROUTE]})
    tomtom_routes(load_lb, country)
    params = get.call_args.kwargs["params"]
    assert (params["vehicleLength"], params["vehicleWeight"]) == (length, weight)


@pytest.mark.parametrize(
    "address, label",
    [
        ({"countryCode": "US", "country": "United States", "freeformAddress": "Omaha"}, "Omaha"),
        ({"countryCode": "FR", "country": "France", "freeformAddress": "Paris"}, "Paris, France"),
        ({"countryCode": "BR"}, "41.2000, -96.0000"),
    ],
)
@patch("planner.providers.tomtom.requests.get")
def test_tomtom_place_at(get, api_key, address, label):
    get.return_value = response(body={"addresses": [{"address": address}]})
    place = TomTomProvider().place_at(41.2, -96.0)
    assert (place.label, place.lat, place.lon) == (label, 41.2, -96.0)
    assert place.country == address["countryCode"]


@patch("planner.providers.tomtom.requests.get")
def test_tomtom_place_at_sea(get, api_key):
    get.return_value = response(body={"addresses": []})
    assert TomTomProvider().place_at(30, -40) is None

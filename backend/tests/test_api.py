from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from rest_framework.test import APIClient

from planner import service
from planner.corridor import MAX_NODES, build_grid

CHICAGO = {"label": "Chicago, IL", "lat": 41.878, "lon": -87.63, "country": "US"}
DENVER = {"label": "Denver, CO", "lat": 39.739, "lon": -104.99}


def post_plan(**changes):
    tomorrow = datetime.now(timezone.utc) + timedelta(days=1)
    trip = {
        "origin": CHICAGO,
        "destination": DENVER,
        "departure": tomorrow.strftime("%Y-%m-%dT%H:%M"),
        "load_lb": 42_000,
        "interval_miles": 25,
    }
    return APIClient().post("/api/plans", trip | changes, format="json")


def test_plan():
    response = post_plan()
    plan = response.json()
    assert response.status_code == 200, plan
    assert [route["rank"] for route in plan["routes"]] == [1, 2, 3]
    assert plan["recommendation"]["route_id"] == plan["routes"][0]["id"]
    assert plan["rules"]["wind"] == [25, 35, 35, 45]
    for route in plan["routes"]:
        assert sum(route["miles_by_risk"].values()) == pytest.approx(route["distance_miles"], abs=1)
        assert len(route["segments"]) == len(route["checkpoints"])
        for a, b in zip(route["segments"], route["segments"][1:]):
            assert a["coordinates"][-1] == b["coordinates"][0]


def test_departure_is_local_time_at_the_origin():
    plan = post_plan().json()
    assert plan["timezone"] == "America/Chicago"
    offset = datetime.now(service.timezone_at(CHICAGO["lat"], CHICAGO["lon"])).utcoffset()
    sent = datetime.now(timezone.utc) + timedelta(days=1)
    received = datetime.fromisoformat(plan["departure"])
    assert abs(received - (sent - offset)) < timedelta(hours=1, minutes=1)


@pytest.mark.parametrize("interval, stops", [(10, 100), (25, 40), (50, 20)])
def test_interval_controls_checkpoints(interval, stops):
    shortest = min(post_plan(interval_miles=interval).json()["routes"], key=lambda r: r["id"])
    assert abs(len(shortest["checkpoints"]) - stops) <= 2


def test_long_trip_widens_the_interval_and_says_so(monkeypatch):
    monkeypatch.setattr(service, "MAX_WEATHER_LOCATIONS", 100)
    plan = post_plan(interval_miles=10).json()
    assert plan["interval_miles"] == 50
    assert "every 50 miles" in plan["notices"][0]


@pytest.mark.parametrize(
    "changes, status, message",
    [
        ({"departure": "2020-01-01T06:00"}, 422, "in the past"),
        ({"departure": "2099-01-01T06:00"}, 422, "15 days"),
        ({"departure": "soon"}, 400, "departure"),
        ({"load_lb": -1}, 400, "load_lb"),
        ({"interval_miles": 30}, 400, "interval_miles"),
        ({"destination": CHICAGO}, 422, "same place"),
        ({"origin": None}, 400, "origin"),
    ],
)
def test_bad_requests_get_a_readable_error(changes, status, message):
    response = post_plan(**changes)
    assert response.status_code == status
    assert message in response.json()["error"]


@pytest.mark.parametrize(
    "origin, destination, zone",
    [
        ((51.507, -0.128), (40.417, -3.704), "Europe/London"),
        ((-33.869, 151.209), (-37.814, 144.963), "Australia/Sydney"),
        ((-26.204, 28.047), (-33.925, 18.424), "Africa/Johannesburg"),
    ],
)
def test_trips_outside_the_us(origin, destination, zone):
    places = [{"label": "x", "lat": lat, "lon": lon} for lat, lon in (origin, destination)]
    plan = post_plan(origin=places[0], destination=places[1]).json()
    assert plan["timezone"] == zone
    assert len(plan["routes"]) == 3
    paths = [route["segments"][0]["coordinates"] for route in plan["routes"]]
    assert APIClient().post("/api/corridor", {"paths": paths}, format="json").status_code == 200


def test_very_long_trips_stay_within_the_weather_budget():
    lisbon = {"label": "Lisbon", "lat": 38.722, "lon": -9.139}
    vladivostok = {"label": "Vladivostok", "lat": 43.115, "lon": 131.886}
    plan = post_plan(origin=lisbon, destination=vladivostok).json()
    assert plan["interval_miles"] in service.WIDER_INTERVALS
    points = {(c["lat"], c["lon"]) for route in plan["routes"] for c in route["checkpoints"]}
    assert len(points) <= service.MAX_WEATHER_LOCATIONS + 10


def test_live_mode_without_a_key_says_what_to_do(settings):
    settings.DATA_MODE, settings.TOMTOM_API_KEY = "live", ""
    response = post_plan()
    assert response.status_code == 503
    assert "TOMTOM_API_KEY" in response.json()["error"]


def test_places():
    assert APIClient().get("/api/places?q=chic").json()[0]["label"] == "Chicago, IL"
    assert APIClient().get("/api/places?q=c").json() == []


def test_place_at_names_a_point_on_the_map():
    place = APIClient().get("/api/places/at?lat=41.5&lon=-87.9").json()
    assert place == {"label": "Near Chicago, IL", "lat": 41.5, "lon": -87.9, "country": "US"}


@pytest.mark.parametrize(
    "point, status", [("lat=30&lon=-40", 422), ("lat=95&lon=0", 400), ("", 400)]
)
def test_place_at_rejects_unusable_points(point, status):
    response = APIClient().get(f"/api/places/at?{point}")
    assert response.status_code == status
    assert response.json()["error"]


def test_corridor_covers_0_to_48_hours():
    path = [[CHICAGO["lon"], CHICAGO["lat"]], [DENVER["lon"], DENVER["lat"]]]
    body = APIClient().post("/api/corridor", {"paths": [path]}, format="json").json()
    assert body["hours"] == 49
    assert len(body["wind"]) == len(body["rain"]) == len(body["grid"]["index"])
    assert all(len(row) == 49 for row in body["snow"])


@pytest.mark.parametrize("end", [(41.9, -87.7), (39.7, -105.0), (34.0, -118.2)])
def test_grid_stays_within_its_budget(end):
    grid, nodes = build_grid([np.array([(41.878, -87.63), end])])
    assert 4 <= len(nodes) <= MAX_NODES
    assert max(grid["index"]) < grid["rows"] * grid["cols"]

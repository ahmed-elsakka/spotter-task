"""Plan a trip: routes, checkpoints, weather, risk and recommendation."""

from datetime import datetime, timedelta, timezone

from django.conf import settings

from .checkpoints import RouteResult, build_checkpoints
from .exceptions import PlanningError, UpstreamError
from .geometry import haversine
from .providers import routing_provider, weather_provider
from .recommendation import recommend
from .risk import assess, rules_for
from .route_options import WANTED, find_routes
from .timezones import timezone_at

FORECAST_LIMIT = timedelta(days=15)
INTERVALS = (10, 25, 50)
WIDER_INTERVALS = (100, 200)  # only for trips too long for the others
# Open-Meteo's free tier counts each location as a call and allows 600 a minute.
MAX_WEATHER_LOCATIONS = 350
MIN_TRIP_MILES = 1


def plan_trip(origin, destination, departure_local, load_lb, interval, now=None):
    now = now or datetime.now(timezone.utc)
    start, end = (origin["lat"], origin["lon"]), (destination["lat"], destination["lon"])
    if haversine(start, end) < MIN_TRIP_MILES:
        raise PlanningError("The origin and destination are the same place.")
    departure = departure_local.replace(tzinfo=timezone_at(*start)).astimezone(timezone.utc)
    _check_departure(departure, now, timezone_at(*start))

    notices = []
    found = find_routes(routing_provider(), start, end, departure, load_lb, origin["country"])
    if len(found) < WANTED:
        count = (
            "Only one practical truck route exists"
            if len(found) == 1
            else (f"Only {len(found)} clearly different truck routes exist")
        )
        notices.append(f"{count} between these places.")

    used_interval, results = _sample(found, departure, interval)
    if used_interval != interval:
        notices.append(
            f"This trip is too long to sample every {interval} miles, "
            f"so weather is sampled every {used_interval} miles."
        )
    _apply_weather(results, load_lb, now)
    recommendation = recommend(results)
    return {
        "data_mode": settings.DATA_MODE,
        "departure": departure,
        "timezone": str(timezone_at(*start)),
        "load_lb": load_lb,
        "interval_miles": used_interval,
        "rules": rules_for(load_lb),
        "notices": notices,
        "recommendation": recommendation,
    }


def _check_departure(departure, now, origin_zone):
    if departure < now - timedelta(minutes=5):
        local = now.astimezone(origin_zone).strftime("%b %d, %I:%M %p %Z")
        raise PlanningError(f"Departure is in the past. It is now {local} at the origin.")
    if departure > now + FORECAST_LIMIT:
        raise PlanningError("Weather is forecast 15 days ahead. Choose an earlier departure.")


def _sample(routes, departure, interval):
    """Build checkpoints, widening the interval if they would need too many forecasts."""
    for candidate in (i for i in (*INTERVALS, *WIDER_INTERVALS) if i >= interval):
        results = [
            RouteResult(letter, route, build_checkpoints(route, departure, candidate))
            for letter, route in zip("ABC", routes)
        ]
        if len(_weather_locations(results)) <= MAX_WEATHER_LOCATIONS:
            break
    return candidate, results


def _weather_locations(results):
    return {c.weather_location for result in results for c in result.checkpoints}


def _apply_weather(results, load_lb, now):
    last_eta = max(c.eta for result in results for c in result.checkpoints)
    if last_eta > now + FORECAST_LIMIT:
        raise PlanningError(
            "The trip ends after the 15-day weather forecast. Choose an earlier departure."
        )
    hours = int((last_eta - now).total_seconds() // 3600) + 1
    forecasts = weather_provider().forecasts(sorted(_weather_locations(results)), hours)
    for result in results:
        for checkpoint in result.checkpoints:
            # Never before the forecast starts: a departure "now" may be a few minutes old.
            moment = max(checkpoint.eta, now).timestamp()
            weather = forecasts[checkpoint.weather_location].at(moment)
            if weather is None:
                raise UpstreamError("The weather service has no data for part of this trip.")
            checkpoint.weather = weather
            checkpoint.assessment = assess(weather, load_lb)

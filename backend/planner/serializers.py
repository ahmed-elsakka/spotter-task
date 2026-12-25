from datetime import datetime

import numpy as np
from rest_framework import serializers

from .geometry import simplify
from .risk import Risk
from .service import INTERVALS
from .timezones import timezone_at

MAX_LOAD_LB = 80_000


class PointSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class PlaceSerializer(PointSerializer):
    label = serializers.CharField(max_length=200)
    country = serializers.CharField(max_length=2, allow_blank=True, default="")


class PlanRequestSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    # Wall-clock time at the origin, without an offset: "2026-01-15T06:00".
    departure = serializers.RegexField(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
    load_lb = serializers.IntegerField(min_value=0, max_value=MAX_LOAD_LB)
    interval_miles = serializers.ChoiceField(choices=INTERVALS, default=25)

    def validate_departure(self, value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            raise serializers.ValidationError("Enter a valid date and time.") from None


class CorridorRequestSerializer(serializers.Serializer):
    """Simplified route lines as [[lon, lat], ...], as the frontend holds them."""

    paths = serializers.ListField(
        child=serializers.ListField(
            child=serializers.ListField(
                child=serializers.FloatField(min_value=-180, max_value=180),
                min_length=2,
                max_length=2,
            ),
            min_length=2,
            max_length=400,
        ),
        min_length=1,
        max_length=3,
    )

    def validate_paths(self, paths):
        arrays = [np.array(path)[:, ::-1] for path in paths]
        if any(np.abs(array[:, 0]).max() > 75 for array in arrays):
            raise serializers.ValidationError("Latitude is out of range.")
        return arrays


def serialize_plan(plan):
    recommendation = plan["recommendation"]
    ranked = recommendation.ranked
    return {
        **plan,
        "departure": plan["departure"].isoformat(),
        "recommendation": {
            "route_id": ranked[0].id,
            "can_travel": recommendation.can_travel,
            "headline": recommendation.headline,
            "reasons": recommendation.reasons,
        },
        "routes": [_route(result, rank) for rank, result in enumerate(ranked, start=1)],
    }


def _route(result, rank):
    average_risk = round(result.average_risk, 2)
    return {
        "id": result.id,
        "rank": rank,
        "via": result.route.via,
        "distance_miles": round(result.route.length_miles, 1),
        "duration_s": round(result.route.duration_s),
        "worst_risk": result.worst_risk.key,
        "average_risk": average_risk,
        "average_risk_level": Risk.nearest(average_risk).key,
        "miles_by_risk": {risk.key: round(result.miles_at(risk), 1) for risk in Risk},
        "segments": [
            {"risk": risk.key, "coordinates": simplify(points)[:, ::-1].round(5).tolist()}
            for risk, points in result.segments()
        ],
        "checkpoints": [_checkpoint(c) for c in result.checkpoints],
    }


def _checkpoint(c):
    return {
        "mile": round(c.mile, 1),
        "miles_covered": round(c.miles, 1),
        "lat": round(c.lat, 5),
        "lon": round(c.lon, 5),
        "eta": c.eta.isoformat(timespec="seconds"),
        "timezone": str(timezone_at(c.lat, c.lon)),
        "risk": c.assessment.risk.key,
        "drivers": list(c.assessment.drivers),
        "raised_by_load": c.assessment.raised_by_load,
        "wind_mph": round(c.weather.wind_mph, 1),
        "gust_mph": round(c.weather.gust_mph, 1),
        "rain_in_hr": round(c.weather.rain_in_hr, 3),
        "snow_in_hr": round(c.weather.snow_in_hr, 2),
    }

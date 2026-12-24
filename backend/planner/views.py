from dataclasses import asdict
from urllib.parse import quote

from django.conf import settings
from django.core.cache import cache
from rest_framework.response import Response
from rest_framework.views import APIView

from .corridor import corridor_forecast
from .exceptions import PlanningError
from .providers import routing_provider, weather_provider
from .serializers import (
    CorridorRequestSerializer,
    PlanRequestSerializer,
    PointSerializer,
    serialize_plan,
)
from .service import plan_trip

PLACE_CACHE_SECONDS = 24 * 60 * 60


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok", "data_mode": settings.DATA_MODE})


class PlaceSearchView(APIView):
    throttle_scope = "places"

    def get(self, request):
        query = " ".join(request.query_params.get("q", "").lower().split())[:80]
        if len(query) < 2:
            return Response([])
        key = f"places:{settings.DATA_MODE}:{quote(query)}"
        places = cache.get(key)
        if places is None:
            places = [asdict(place) for place in routing_provider().search_places(query)]
            cache.set(key, places, PLACE_CACHE_SECONDS)
        return Response(places)


class PlaceAtView(APIView):
    """Name a point that was picked on the map."""

    throttle_scope = "places"

    def get(self, request):
        point = PointSerializer(data=request.query_params)
        point.is_valid(raise_exception=True)
        place = routing_provider().place_at(**point.validated_data)
        if place is None:
            raise PlanningError("Pick a point in the United States, close to a road.")
        return Response(asdict(place))


class PlanView(APIView):
    throttle_scope = "plans"

    def post(self, request):
        trip = PlanRequestSerializer(data=request.data)
        trip.is_valid(raise_exception=True)
        data = trip.validated_data
        plan = plan_trip(
            origin=data["origin"],
            destination=data["destination"],
            departure_local=data["departure"],
            load_lb=data["load_lb"],
            interval=data["interval_miles"],
        )
        return Response(serialize_plan(plan))


class CorridorView(APIView):
    throttle_scope = "corridor"

    def post(self, request):
        corridor = CorridorRequestSerializer(data=request.data)
        corridor.is_valid(raise_exception=True)
        return Response(corridor_forecast(corridor.validated_data["paths"], weather_provider()))

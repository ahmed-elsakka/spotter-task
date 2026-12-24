from django.conf import settings

from .demo import DemoProvider
from .open_meteo import OpenMeteoProvider
from .tomtom import TomTomProvider


def routing_provider():
    return DemoProvider() if settings.DATA_MODE == "demo" else TomTomProvider()


def weather_provider():
    return DemoProvider() if settings.DATA_MODE == "demo" else OpenMeteoProvider()

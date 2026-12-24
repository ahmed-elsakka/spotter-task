from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler as drf_exception_handler


class PlanningError(APIException):
    """The request is well formed but no plan can be made for it."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY


class UpstreamError(APIException):
    """A routing, geocoding or weather provider failed."""

    status_code = status.HTTP_502_BAD_GATEWAY


class NotConfigured(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE


def _first_message(detail):
    if isinstance(detail, dict):
        field, value = next(iter(detail.items()))
        message = _first_message(value)
        return message if field in ("detail", "non_field_errors") else f"{field}: {message}"
    if isinstance(detail, list):
        return next((_first_message(item) for item in detail if item), "Invalid request.")
    return str(detail)


def exception_handler(exc, context):
    """Give every error the same shape: {"error": "readable message"}."""
    response = drf_exception_handler(exc, context)
    if response is not None:
        response.data = {"error": _first_message(response.data)}
    return response

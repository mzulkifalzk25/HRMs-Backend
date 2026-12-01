"""Normalizes every DRF/Django error into {"message": "<one string>", "code": "<snake_case>"}."""

import logging
from typing import Any

from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)

GENERIC_FIELDS = {"non_field_errors", "detail"}


def _first_message(detail: Any, field: str | None = None) -> str:
    if isinstance(detail, dict):
        for key, value in detail.items():
            return _first_message(value, None if key in GENERIC_FIELDS else str(key))
        return "The request is not valid."
    if isinstance(detail, list):
        return _first_message(detail[0], field) if detail else "The request is not valid."
    text = str(detail)
    return f"{field}: {text}" if field else text


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return Response(
            {"message": "Something went wrong. Please try again.", "code": "server_error"},
            status=500,
        )

    code = getattr(exc, "default_code", None) or "error"
    if isinstance(exc, exceptions.ValidationError):
        message = _first_message(exc.detail)
        code = "validation_error"
    elif isinstance(exc, exceptions.NotAuthenticated | exceptions.AuthenticationFailed):
        message = "Your session has expired. Please sign in again."
        code = "not_authenticated"
    elif isinstance(exc, exceptions.PermissionDenied):
        message = "You do not have permission to do this."
    elif isinstance(exc, exceptions.NotFound):
        message = "The requested item was not found."
    elif isinstance(exc, exceptions.Throttled):
        message = "Too many attempts. Please wait a minute and try again."
    else:
        message = _first_message(response.data)

    response.data = {"message": message, "code": code}
    return response

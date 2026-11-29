"""The response convention for every endpoint.

Success: {"message": "...", "data": ...}. Error: {"message": "..."} (one string).
"""

from typing import Any

from rest_framework import status as http
from rest_framework.response import Response

from apps.core.exceptions import DomainError

# What a view catches around use_case.execute().
USE_CASE_ERRORS: tuple[type[Exception], ...] = (DomainError, PermissionError, ValueError)


def success_response(data: Any = None, message: str = "OK", status: int = http.HTTP_200_OK):
    return Response({"message": message, "data": data}, status=status)


def error_response(message: str, status: int) -> Response:
    return Response({"message": message}, status=status)


def use_case_error_response(exc: Exception) -> Response:
    if isinstance(exc, DomainError):
        return error_response(exc.message, exc.status_code)
    if isinstance(exc, PermissionError):
        return error_response(str(exc) or "You do not have permission to do this.", 403)
    return error_response(str(exc) or "The request is not valid.", 400)

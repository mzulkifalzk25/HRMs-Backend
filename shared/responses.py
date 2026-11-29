"""The response convention for every endpoint.

Success: {"message": "...", "data": ...}.
Error: {"message": "..."} (one string), plus an optional stable snake_case "code".
"""

from typing import Any

from rest_framework import status as http
from rest_framework.response import Response

from shared.exceptions import DomainError

# What a view catches around use_case.execute().
USE_CASE_ERRORS: tuple[type[Exception], ...] = (DomainError, PermissionError, ValueError)


def success_response(data: Any = None, message: str = "OK", status: int = http.HTTP_200_OK):
    return Response({"message": message, "data": data}, status=status)


def error_response(message: str, status: int, code: str | None = None) -> Response:
    body = {"message": message}
    if code:
        body["code"] = code
    return Response(body, status=status)


def use_case_error_response(exc: Exception) -> Response:
    if isinstance(exc, DomainError):
        return error_response(exc.message, exc.status_code, exc.code)
    if isinstance(exc, PermissionError):
        message = str(exc) or "You do not have permission to do this."
        return error_response(message, 403, "permission_denied")
    return error_response(str(exc) or "The request is not valid.", 400, "validation_error")

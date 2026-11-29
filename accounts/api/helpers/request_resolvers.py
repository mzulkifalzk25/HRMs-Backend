from django.conf import settings
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.domain.rules import SESSION_EXPIRED
from shared.responses import error_response


def get_refresh_cookie(request: Request) -> str | None:
    return request.COOKIES.get(settings.AUTH_REFRESH_COOKIE["name"]) or None


def get_refresh_cookie_or_response(request: Request) -> str | Response:
    """The raw refresh token, or a ready 401 response when the cookie is missing."""
    raw = get_refresh_cookie(request)
    if raw is None:
        return error_response(SESSION_EXPIRED, status.HTTP_401_UNAUTHORIZED, "session_expired")
    return raw

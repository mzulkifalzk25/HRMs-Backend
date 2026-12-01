"""The refresh token travels only in an httpOnly cookie scoped to the auth endpoints (D-079)."""

from django.conf import settings
from rest_framework.response import Response


def set_refresh_cookie(response: Response, raw_refresh: str) -> Response:
    cookie = settings.AUTH_REFRESH_COOKIE
    response.set_cookie(
        cookie["name"],
        raw_refresh,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        path=cookie["path"],
        secure=cookie["secure"],
        httponly=True,
        samesite=cookie["samesite"],
    )
    return response


def clear_refresh_cookie(response: Response) -> Response:
    cookie = settings.AUTH_REFRESH_COOKIE
    response.delete_cookie(cookie["name"], path=cookie["path"], samesite=cookie["samesite"])
    return response

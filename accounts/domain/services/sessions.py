"""JWT sessions (D-078, D-079): refresh tokens rotate, and the old one is blacklisted."""

from dataclasses import dataclass

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.domain.rules import SESSION_EXPIRED, can_sign_in
from accounts.models import User
from accounts.queries import find_user_by_id
from shared.exceptions import AuthenticationError


@dataclass(frozen=True)
class Session:
    access: str
    refresh: str
    user: User


def start_session(user: User) -> Session:
    refresh = RefreshToken.for_user(user)
    return Session(access=str(refresh.access_token), refresh=str(refresh), user=user)


def rotate_session(raw_refresh: str) -> Session:
    """Validates the refresh token, blacklists it and starts a new session for the same user."""
    try:
        old = RefreshToken(raw_refresh)  # verifies signature, expiry and blacklist
    except TokenError as exc:
        raise AuthenticationError(SESSION_EXPIRED, "session_expired") from exc
    user = find_user_by_id(old.get("user_id"))
    if not can_sign_in(user):
        raise AuthenticationError(SESSION_EXPIRED, "session_expired")
    old.blacklist()
    assert user is not None  # narrowed by can_sign_in
    return start_session(user)


def end_session(raw_refresh: str | None) -> None:
    """Blacklists the refresh token; an already invalid token needs nothing more."""
    if not raw_refresh:
        return
    try:
        RefreshToken(raw_refresh).blacklist()
    except TokenError:
        return


def end_all_sessions(user: User) -> None:
    """Blacklists every outstanding refresh token of the user (after a password change)."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)

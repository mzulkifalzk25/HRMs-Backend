"""Issuing and consuming one-time link tokens (invitations, password resets)."""

import secrets
from datetime import timedelta

from django.utils import timezone

from accounts.models import User, hash_token
from accounts.queries.tokens import Token, TokenModel


def new_raw_token() -> str:
    """A URL-safe random token for one-time links (only its hash is stored)."""
    return secrets.token_urlsafe(32)


def issue_token(model: TokenModel, user: User, lifetime: timedelta) -> str:
    """Creates a token and returns the raw value (sent by email, never stored).

    Earlier unused tokens of the same kind for this user stop working (only the newest link
    is valid).
    """
    now = timezone.now()
    model.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
    raw = new_raw_token()
    model.objects.create(user=user, token_hash=hash_token(raw), expires_at=now + lifetime)
    return raw


def consume_token(token: Token) -> None:
    token.used_at = timezone.now()
    token.save(update_fields=["used_at", "updated_at"])

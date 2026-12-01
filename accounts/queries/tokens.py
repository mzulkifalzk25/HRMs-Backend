"""One-time token lookups and the guard that refuses unusable tokens."""

from datetime import datetime

from accounts.models import InvitationToken, PasswordResetToken, hash_token
from shared.exceptions import DomainError

TokenModel = type[InvitationToken] | type[PasswordResetToken]
Token = InvitationToken | PasswordResetToken

INVALID_LINK = "This link is not valid. Request a new one."
EXPIRED_LINK = "This link has expired. Request a new one."
USED_LINK = "This link has already been used. Request a new one."


def find_token(model: TokenModel, raw: str, *, for_update: bool = False) -> Token | None:
    tokens = model.objects.select_related("user").filter(
        token_hash=hash_token(raw), user__is_deleted=False
    )
    if for_update:
        tokens = tokens.select_for_update()
    return tokens.first()


def token_status(token: Token | None, now: datetime) -> str:
    """`valid`, `invalid`, `expired` or `used` (C.3 validate endpoints)."""
    if token is None:
        return "invalid"
    if token.used_at is not None:
        return "used"
    if token.expires_at <= now:
        return "expired"
    return "valid"


def require_usable_token(token: Token | None, now: datetime) -> Token:
    """Guard: returns the token, or raises DomainError `token_invalid|expired|used`."""
    status = token_status(token, now)
    if status == "valid" and token is not None:
        return token
    message = {"invalid": INVALID_LINK, "expired": EXPIRED_LINK, "used": USED_LINK}[status]
    raise DomainError(message, f"token_{status}")

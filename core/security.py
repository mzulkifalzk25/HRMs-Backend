import hashlib
import secrets


def new_raw_token() -> str:
    """A URL-safe random token for one-time links (only its hash is stored)."""
    return secrets.token_urlsafe(32)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()

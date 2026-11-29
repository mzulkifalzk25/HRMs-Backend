from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from apps.accounts.domain.rules import PASSWORD_MAX_LENGTH
from apps.accounts.models import User


def check_new_password(password: str, user: User | None = None) -> None:
    """Raises ValueError with the first validator message when the password is too weak."""
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"Use at most {PASSWORD_MAX_LENGTH} characters.")
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise ValueError(exc.messages[0]) from exc


def set_new_password(user: User, password: str) -> None:
    check_new_password(password, user)
    user.set_password(password)
    user.save(update_fields=["password", "updated_at"])

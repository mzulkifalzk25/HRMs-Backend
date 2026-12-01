from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from accounts.domain.rules import PASSWORD_MAX_LENGTH
from accounts.models import User
from shared.exceptions import DomainError


def check_new_password(password: str, user: User | None = None) -> None:
    """Raises DomainError (`password_invalid`) with the first validator message."""
    if len(password) > PASSWORD_MAX_LENGTH:
        raise DomainError(f"Use at most {PASSWORD_MAX_LENGTH} characters.", "password_invalid")
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise DomainError(exc.messages[0], "password_invalid") from exc


def set_new_password(user: User, password: str) -> None:
    """The person's own password; ends the temporary-password state."""
    check_new_password(password, user)
    user.set_password(password)
    user.must_change_password = False
    user.save(update_fields=["password", "must_change_password", "updated_at"])

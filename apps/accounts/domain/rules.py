"""Account policy: constants and predicates (no HTTP, no ORM writes)."""

from apps.accounts.models import User
from apps.core.roles import ALL_ROLES

INVALID_CREDENTIALS = "Email or password is incorrect."
SESSION_EXPIRED = "Your session has expired. Please sign in again."
WRONG_CURRENT_PASSWORD = "Your current password is incorrect."
# Frontend checks the same limits (D-081, Q-AUTH-01 open); Django validators run too.
PASSWORD_MAX_LENGTH = 128


def can_sign_in(user: User | None) -> bool:
    """Only active, non-deleted accounts with an application role use the API.

    Invited (not yet activated) and deactivated accounts, and the technical superuser
    (no role, D-041), are refused with the same message as a wrong password (D-082).
    """
    return bool(user and user.is_active and not user.is_deleted and user.role in ALL_ROLES)

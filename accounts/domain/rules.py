"""Account policy: constants and predicates (no HTTP, no ORM writes)."""

from accounts.models import Role, User

ALL_ROLES: tuple[str, ...] = tuple(Role.values)
# Roles that see a reporting scope (directory, team views, approvals).
MANAGER_ROLES: tuple[str, ...] = (
    Role.MANAGER,
    Role.SENIOR_PM,
    Role.ASSOCIATE_PM,
    Role.TEAM_LEAD,
)

INVALID_CREDENTIALS = "Email or password is incorrect."
ORGANIZATION_SUSPENDED = "Your organization's access is suspended. Contact your administrator."
SESSION_EXPIRED = "Your session has expired. Please sign in again."
WRONG_CURRENT_PASSWORD = "Your current password is incorrect."
# Frontend checks the same limits (D-081, Q-AUTH-01 open); Django validators run too.
PASSWORD_MAX_LENGTH = 128


def organization_suspended(user: User | None) -> bool:
    return bool(user and user.organization is not None and not user.organization.is_active)


def can_sign_in(user: User | None) -> bool:
    """Only active, non-deleted accounts with a role, in an active organization, use the API.

    Invited (not yet activated) and deactivated accounts, and the platform superuser
    (no role, no organization, D-041), are refused like a wrong password (D-082). Accounts of a
    suspended organization are refused too; existing tokens stop working.
    """
    return bool(
        user
        and user.is_active
        and not user.is_deleted
        and user.role in ALL_ROLES
        and user.organization is not None
        and user.organization.is_active
    )


def user_status(user: User) -> str:
    """`invited` (has not signed in with their own password yet), `active`, or `inactive`
    (deactivated by HR). Someone holding an emailed temporary password is still `invited`."""
    if user.deactivated_at is not None:
        return "inactive"
    return "active" if user.is_active and not user.must_change_password else "invited"


def account_status(user: User, has_invitation: bool) -> str:
    """The login account: `active` (they chose their own password), `invited` (credentials or
    a link were sent, not used yet) or `none` (only a record, nothing sent)."""
    if user.must_change_password:
        return "invited"
    if user.has_usable_password():
        return "active"
    return "invited" if has_invitation else "none"


# While `must_change_password` is set, only these paths answer; everything else is 403.
PASSWORD_CHANGE_ALLOWED_PATHS: tuple[str, ...] = (
    "/api/v1/auth/me/",
    "/api/v1/auth/password/change/",
    "/api/v1/auth/logout/",
    "/api/v1/auth/token/refresh/",
)
PASSWORD_CHANGE_REQUIRED = "Choose your own password before you continue."

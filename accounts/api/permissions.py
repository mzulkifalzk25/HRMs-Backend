"""Role permission classes. UX guards in the frontend are not trusted; these are (D-027)."""

from rest_framework.permissions import BasePermission

from accounts.domain.rules import ALL_ROLES, MANAGER_ROLES
from accounts.models import Role


class HasRole(BasePermission):
    allowed_roles: tuple[str, ...] = ()
    message = "You do not have permission to do this."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user and user.is_authenticated and getattr(user, "role", None) in self.allowed_roles
        )


class IsSystemAdmin(BasePermission):
    """Technical administrator (Django superuser), separate from HR (D-041)."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_superuser)


class IsHRAdmin(HasRole):
    allowed_roles = (Role.HR_ADMIN,)


class IsManagerRole(HasRole):
    """Manager, Senior PM, Associate PM, Team Lead: people with a reporting scope."""

    allowed_roles = MANAGER_ROLES


class IsHROrManager(HasRole):
    allowed_roles = (Role.HR_ADMIN, *MANAGER_ROLES)


class IsAppUser(HasRole):
    """Any signed-in account with one of the six application roles (employees included)."""

    allowed_roles = ALL_ROLES

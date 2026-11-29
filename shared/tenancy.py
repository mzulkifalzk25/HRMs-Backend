"""Tenant isolation (shared database, shared schema).

Every tenant read starts from `for_org(organization)`; the organization always comes from the
signed-in user (`require_organization(request.user)`), never from client input. Objects of
another organization are therefore simply not found (404).
"""

from typing import Any

from django.db import models


class TenantQuerySet(models.QuerySet):
    def for_org(self, organization: Any) -> "TenantQuerySet":
        if organization is None:
            return self.none()
        return self.filter(organization=organization)


def require_organization(user: Any) -> Any:
    """Guard: the user's organization, or PermissionError for accounts without one."""
    organization = getattr(user, "organization", None)
    if organization is None:
        raise PermissionError("This account does not belong to an organization.")
    return organization

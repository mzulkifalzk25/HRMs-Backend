from types import SimpleNamespace

import pytest

from accounts.api.permissions import (
    IsAppUser,
    IsHRAdmin,
    IsHROrManager,
    IsManagerRole,
    IsSystemAdmin,
)
from accounts.domain.rules import ALL_ROLES


def request_as(role: str, *, authenticated=True, superuser=False):
    user = SimpleNamespace(role=role, is_authenticated=authenticated, is_superuser=superuser)
    return SimpleNamespace(user=user)


EXPECTED = {
    IsHRAdmin: {"hr_admin"},
    IsManagerRole: {"manager", "senior_pm", "associate_pm", "team_lead"},
    IsHROrManager: {"hr_admin", "manager", "senior_pm", "associate_pm", "team_lead"},
    IsAppUser: set(ALL_ROLES),
}


@pytest.mark.parametrize("permission", list(EXPECTED))
@pytest.mark.parametrize("role", [*ALL_ROLES, ""])
def test_role_permissions_allow_and_deny_each_role(permission, role):
    allowed = permission().has_permission(request_as(role), None)
    assert allowed is (role in EXPECTED[permission])


@pytest.mark.parametrize("permission", [IsHRAdmin, IsManagerRole, IsHROrManager, IsAppUser])
def test_anonymous_is_denied(permission):
    assert permission().has_permission(SimpleNamespace(user=None), None) is False
    assert permission().has_permission(request_as("hr_admin", authenticated=False), None) is False


def test_system_admin_is_the_superuser_only():
    assert IsSystemAdmin().has_permission(request_as("", superuser=True), None) is True
    assert IsSystemAdmin().has_permission(request_as("hr_admin"), None) is False

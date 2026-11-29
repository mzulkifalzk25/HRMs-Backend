"""Suspended organizations: login refused and existing tokens rejected."""

import pytest
from rest_framework.test import APIClient

from accounts.domain.rules import can_sign_in
from accounts.tests.helpers import PASSWORD, UserFactory, sign_in
from organizations.models import OrganizationStatus

pytestmark = pytest.mark.django_db
AUTH = "/api/v1/auth"


def suspend(user):
    user.organization.status = OrganizationStatus.SUSPENDED
    user.organization.save()


def test_can_sign_in_requires_an_active_organization():
    user = UserFactory()
    assert can_sign_in(user)
    suspend(user)
    assert not can_sign_in(user)


def test_login_is_refused_for_a_suspended_organization():
    user = UserFactory()
    suspend(user)
    response = APIClient().post(f"{AUTH}/login/", {"email": user.email, "password": PASSWORD})
    assert response.status_code == 403
    assert response.json()["code"] == "organization_suspended"


def test_wrong_password_in_a_suspended_organization_reveals_nothing():
    user = UserFactory()
    suspend(user)
    response = APIClient().post(f"{AUTH}/login/", {"email": user.email, "password": "wrong-one"})
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_existing_access_and_refresh_tokens_stop_working():
    client = APIClient()
    user = UserFactory()
    sign_in(client, user)
    assert client.get(f"{AUTH}/me/").status_code == 200
    suspend(user)
    me = client.get(f"{AUTH}/me/")
    assert me.status_code == 401
    assert me.json()["code"] == "not_authenticated"
    refresh = client.post(f"{AUTH}/token/refresh/")
    assert refresh.status_code == 401
    assert refresh.json()["code"] == "session_expired"


def test_reactivated_organization_can_sign_in_again():
    user = UserFactory()
    suspend(user)
    user.organization.status = OrganizationStatus.ACTIVE
    user.organization.save()
    sign_in(APIClient(), user)

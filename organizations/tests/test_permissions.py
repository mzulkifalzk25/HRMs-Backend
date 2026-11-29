"""Onboarding is for the platform superuser in Django admin only; there is no tenant API."""

import pytest
from django.urls import reverse

from accounts.tests.helpers import UserFactory
from organizations.models import Organization
from organizations.tests.test_views import ADD_URL, FORM

pytestmark = pytest.mark.django_db


def test_anonymous_is_sent_to_the_admin_login(client):
    response = client.post(reverse(ADD_URL), FORM)
    assert response.status_code == 302 and "/admin/login/" in response.url
    assert not Organization.objects.filter(slug="formbax-demo").exists()


@pytest.mark.parametrize("role", ["hr_admin", "employee"])
def test_tenant_users_cannot_onboard(client, role):
    user = UserFactory(role=role)
    client.force_login(user)
    response = client.post(reverse(ADD_URL), FORM)
    assert response.status_code == 302 and "/admin/login/" in response.url
    assert not Organization.objects.filter(slug="formbax-demo").exists()


def test_staff_without_add_permission_cannot_onboard(client):
    staff = UserFactory(role="hr_admin", is_staff=True)
    client.force_login(staff)
    response = client.post(reverse(ADD_URL), FORM)
    assert response.status_code in {302, 403}
    assert not Organization.objects.filter(slug="formbax-demo").exists()


def test_there_is_no_public_organization_api(client):
    assert client.post("/api/v1/organizations/", {}).status_code == 404

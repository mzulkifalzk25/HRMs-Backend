"""Onboarding through Django admin, end to end: org + HR → email → password → API login."""

import re

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from organizations.models import Organization

pytestmark = pytest.mark.django_db
ADD_URL = "admin:organizations_organization_add"
FORM = {
    "name": "Formbax Demo",
    "slug": "",
    "contact_email": "contact@formbax.test",
    "timezone": "Asia/Karachi",
    "hr_first_name": "Sana",
    "hr_last_name": "Demo",
    "hr_email": "sana.demo@formbax.test",
}


@pytest.fixture
def platform_admin(client):
    admin = User.objects.create_superuser("root@formbaxhr.test", "Platform-Pass-1")
    client.force_login(admin)
    return client


def test_superuser_onboards_and_hr_signs_in(
    platform_admin, mailoutbox, django_capture_on_commit_callbacks
):
    assert platform_admin.get(reverse(ADD_URL)).status_code == 200
    with django_capture_on_commit_callbacks(execute=True):
        response = platform_admin.post(reverse(ADD_URL), FORM)
    org = Organization.objects.get(slug="formbax-demo")
    assert response.status_code == 302
    assert response.url == reverse("admin:organizations_organization_change", args=[org.pk])

    assert len(mailoutbox) == 1
    mail = mailoutbox[0]
    assert mail.to == ["sana.demo@formbax.test"]
    token = re.search(r"/invite\?token=([\w-]+)", mail.body).group(1)

    api = APIClient()
    password = "Sana-Strong-Passphrase"
    assert (
        api.post(
            "/api/v1/auth/invitations/accept/", {"token": token, "password": password}
        ).status_code
        == 200
    )
    login = api.post(
        "/api/v1/auth/login/", {"email": "sana.demo@formbax.test", "password": password}
    )
    assert login.status_code == 200
    assert login.json()["data"]["user"]["role"] == "hr_admin"


def test_onboarding_errors_stay_on_the_form(platform_admin):
    Organization.objects.create(name="X", slug="formbax-demo", contact_email="x@x.test")
    response = platform_admin.post(reverse(ADD_URL), FORM)
    assert response.status_code == 200
    assert "This organization slug is already used." in response.content.decode()
    assert not User.objects.filter(email="sana.demo@formbax.test").exists()

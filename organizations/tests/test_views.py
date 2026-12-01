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
    temporary = re.search(r"Temporary password: (\S+)", mail.body).group(1)

    api = APIClient()
    login = api.post(
        "/api/v1/auth/login/", {"email": "sana.demo@formbax.test", "password": temporary}
    )
    assert login.status_code == 200
    user = login.json()["data"]["user"]
    assert user["role"] == "hr_admin" and user["must_change_password"] is True


def test_onboarding_errors_stay_on_the_form(platform_admin):
    Organization.objects.create(name="X", slug="formbax-demo", contact_email="x@x.test")
    response = platform_admin.post(reverse(ADD_URL), FORM)
    assert response.status_code == 200
    assert "This organization slug is already used." in response.content.decode()
    assert not User.objects.filter(email="sana.demo@formbax.test").exists()


# --- "HR login credentials" section on the organization change page ------------------------

CHANGE_URL = "admin:organizations_organization_change"
RESEND_URL = "admin:organizations_organization_resend_credentials"


def _onboard(client, capture):
    with capture(execute=True):
        client.post(reverse(ADD_URL), FORM)
    return Organization.objects.get(slug="formbax-demo")


def _password_in(mail) -> str:
    return re.search(r"Temporary password: (\S+)", mail.body).group(1)


def test_change_page_shows_hr_credentials_section(
    platform_admin, django_capture_on_commit_callbacks, settings
):
    org = _onboard(platform_admin, django_capture_on_commit_callbacks)
    settings.EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    page = platform_admin.get(reverse(CHANGE_URL, args=[org.pk])).content.decode()
    assert "HR login credentials" in page
    assert "sana.demo@formbax.test" in page
    assert "Temporary password, not changed yet" in page
    assert "printed in the terminal running the server" in page
    assert reverse(RESEND_URL, args=[org.pk]) in page

    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST = "smtp.example.test"
    settings.DEFAULT_FROM_EMAIL = "hr-bot@example.test"
    page = platform_admin.get(reverse(CHANGE_URL, args=[org.pk])).content.decode()
    assert "real inbox, sent from hr-bot@example.test" in page


def test_resend_emails_a_new_temporary_password(
    platform_admin, mailoutbox, django_capture_on_commit_callbacks
):
    org = _onboard(platform_admin, django_capture_on_commit_callbacks)
    first = _password_in(mailoutbox[0])
    with django_capture_on_commit_callbacks(execute=True):
        response = platform_admin.post(reverse(RESEND_URL, args=[org.pk]), follow=True)
    assert response.redirect_chain[-1][0] == reverse(CHANGE_URL, args=[org.pk])
    assert "New login credentials were emailed to 1 HR Administrator(s)" in (
        response.content.decode()
    )
    assert len(mailoutbox) == 2 and mailoutbox[1].to == ["sana.demo@formbax.test"]
    second = _password_in(mailoutbox[1])

    api = APIClient()
    old = api.post("/api/v1/auth/login/", {"email": "sana.demo@formbax.test", "password": first})
    new = api.post("/api/v1/auth/login/", {"email": "sana.demo@formbax.test", "password": second})
    assert old.status_code == 401 and new.status_code == 200


def test_resend_sends_nothing_once_hr_chose_a_password(
    platform_admin, mailoutbox, django_capture_on_commit_callbacks
):
    org = _onboard(platform_admin, django_capture_on_commit_callbacks)
    User.objects.filter(email="sana.demo@formbax.test").update(must_change_password=False)
    response = platform_admin.post(reverse(RESEND_URL, args=[org.pk]), follow=True)
    assert "Nothing sent" in response.content.decode()
    assert len(mailoutbox) == 1


def test_resend_requires_post_and_a_platform_admin(
    platform_admin, client, django_capture_on_commit_callbacks
):
    org = _onboard(platform_admin, django_capture_on_commit_callbacks)
    assert platform_admin.get(reverse(RESEND_URL, args=[org.pk])).status_code == 405
    client.logout()
    response = client.post(reverse(RESEND_URL, args=[org.pk]))
    assert response.status_code == 302 and "/admin/login/" in response.url

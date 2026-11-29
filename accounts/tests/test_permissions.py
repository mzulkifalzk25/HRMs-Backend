"""Every auth endpoint for each role (allowed) and for anonymous / role-less users (denied)."""

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.tests.helpers import PASSWORD, ROLES, UserFactory, sign_in

pytestmark = pytest.mark.django_db
AUTH = "/api/v1/auth"
PUBLIC = [
    ("post", f"{AUTH}/login/"),
    ("post", f"{AUTH}/token/refresh/"),
    ("post", f"{AUTH}/logout/"),
    ("post", f"{AUTH}/password-reset/"),
    ("post", f"{AUTH}/password-reset/validate/"),
    ("post", f"{AUTH}/password-reset/confirm/"),
    ("post", f"{AUTH}/invitations/validate/"),
    ("post", f"{AUTH}/invitations/accept/"),
]
SIGNED_IN = [("get", f"{AUTH}/me/"), ("post", f"{AUTH}/password/change/")]


@pytest.mark.parametrize("role", ROLES)
def test_every_role_can_sign_in_read_me_and_change_password(role):
    client = APIClient()
    user = UserFactory(role=role)
    sign_in(client, user)
    assert client.get(f"{AUTH}/me/").json()["data"]["role"] == role
    response = client.post(
        f"{AUTH}/password/change/",
        {"current_password": PASSWORD, "new_password": "A-brand-new-passphrase"},
    )
    assert response.status_code == 200


@pytest.mark.parametrize(("method", "url"), SIGNED_IN)
def test_signed_in_endpoints_deny_anonymous(method, url):
    response = getattr(APIClient(), method)(url)
    assert response.status_code == 401
    assert set(response.json()) == {"message", "code"}


@pytest.mark.parametrize(("method", "url"), SIGNED_IN)
def test_signed_in_endpoints_deny_accounts_without_a_role(method, url):
    """The platform superuser (no role, no organization) cannot use tenant APIs (D-041)."""
    admin = UserFactory(role="", is_superuser=True, is_staff=True, organization=None)
    client = APIClient()
    access = RefreshToken.for_user(admin).access_token
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    response = getattr(client, method)(url)
    assert response.status_code == 401
    assert set(response.json()) == {"message", "code"}


@pytest.mark.parametrize(("method", "url"), SIGNED_IN)
def test_signed_in_endpoints_deny_invalid_tokens(method, url):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
    assert getattr(client, method)(url).status_code == 401


@pytest.mark.parametrize(("method", "url"), PUBLIC)
def test_public_endpoints_never_answer_403(method, url):
    response = getattr(APIClient(), method)(url, {}, format="json")
    assert response.status_code in {200, 400, 401}
    assert "message" in response.json()


def test_superuser_cannot_sign_in_through_the_api():
    admin = UserFactory(role="", is_superuser=True, is_staff=True, organization=None)
    response = APIClient().post(f"{AUTH}/login/", {"email": admin.email, "password": PASSWORD})
    assert response.status_code == 401

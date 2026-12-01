"""Cross-tenant isolation: organization A never sees or changes organization B's users (404)."""

import uuid

import pytest
from rest_framework.test import APIClient

from accounts.tests.helpers import UserFactory, sign_in

pytestmark = pytest.mark.django_db
USERS = "/api/v1/users"


@pytest.fixture
def setup():
    client = APIClient()
    hr_a = UserFactory(role="hr_admin")
    sign_in(client, hr_a)
    user_b = UserFactory(is_active=False)  # organization B, invited (resend would apply)
    return client, hr_a, user_b


def test_list_never_includes_other_organizations(setup):
    client, hr_a, user_b = setup
    ids = {u["id"] for u in client.get(f"{USERS}/").json()["data"]["results"]}
    assert str(hr_a.id) in ids and str(user_b.id) not in ids
    searched = client.get(f"{USERS}/", {"search": user_b.email}).json()["data"]
    assert searched["count"] == 0


@pytest.mark.parametrize(
    ("method", "suffix", "payload"),
    [
        ("get", "", None),
        ("patch", "", {"first_name": "Hacked"}),
        ("post", "deactivate/", None),
        ("post", "resend-invitation/", None),
    ],
)
def test_other_organizations_users_are_not_found(setup, method, suffix, payload):
    client, _, user_b = setup
    response = getattr(client, method)(f"{USERS}/{user_b.id}/{suffix}", payload)
    assert response.status_code == 404
    assert response.json() == {
        "message": "The requested user was not found.",
        "code": "user_not_found",
    }
    user_b.refresh_from_db()
    assert user_b.first_name != "Hacked" and user_b.deactivated_at is None


def test_guessed_ids_are_not_found(setup):
    client, _, _ = setup
    assert client.get(f"{USERS}/{uuid.uuid4()}/").status_code == 404


def test_users_cannot_be_deleted(setup):
    client, hr_a, _ = setup
    other = UserFactory(organization=hr_a.organization)
    assert client.delete(f"{USERS}/{other.id}/").status_code == 405

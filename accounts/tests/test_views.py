"""End-to-end through HTTP: status codes, the response convention and the refresh cookie."""

import pytest

from accounts.tests.helpers import (
    PASSWORD,
    UserFactory,
    make_invitation,
    make_reset_token,
    sign_in,
)

pytestmark = pytest.mark.django_db
AUTH = "/api/v1/auth"
NEW_PASSWORD = "A-brand-new-passphrase"


def message_only(response):
    """Error bodies: one message string plus a stable code."""
    body = response.json()
    assert set(body) == {"message", "code"} and isinstance(body["message"], str)
    return body["message"]


class TestLogin:
    def test_returns_access_user_and_httponly_refresh_cookie(self, api_client):
        user = UserFactory(first_name="Ali", last_name="Demo")
        response = api_client.post(f"{AUTH}/login/", {"email": user.email, "password": PASSWORD})
        assert response.status_code == 200
        body = response.json()
        assert body["message"] == "Signed in."
        assert body["data"]["access"]
        assert body["data"]["user"]["email"] == user.email
        cookie = response.cookies["refresh"]
        assert cookie["httponly"] and cookie["path"] == "/api/v1/auth/"
        assert cookie["samesite"] == "Lax"
        assert "refresh" not in body["data"]

    def test_bad_credentials_are_401_with_one_message(self, api_client):
        response = api_client.post(
            f"{AUTH}/login/", {"email": "nobody@formbaxhr.test", "password": "x"}
        )
        assert response.status_code == 401
        assert message_only(response) == "Email or password is incorrect."

    def test_validation_error_is_400_with_one_message(self, api_client):
        response = api_client.post(f"{AUTH}/login/", {"email": "bad"}, format="json")
        assert response.status_code == 400
        assert message_only(response).startswith("email:")

    def test_is_throttled_after_five_attempts(self, api_client):
        payload = {"email": "nobody@formbaxhr.test", "password": "x"}
        for _ in range(5):
            api_client.post(f"{AUTH}/login/", payload)
        response = api_client.post(f"{AUTH}/login/", payload)
        assert response.status_code == 429
        message_only(response)


class TestSession:
    def test_refresh_rotates_the_cookie(self, api_client):
        user = UserFactory()
        sign_in(api_client, user)
        old = api_client.cookies["refresh"].value
        response = api_client.post(f"{AUTH}/token/refresh/")
        assert response.status_code == 200
        assert response.json()["data"]["user"]["id"] == str(user.id)
        new = response.cookies["refresh"].value
        assert new and new != old
        api_client.cookies["refresh"] = old  # replaying the rotated token fails
        replay = api_client.post(f"{AUTH}/token/refresh/")
        assert replay.status_code == 401
        message_only(replay)

    def test_refresh_without_cookie_is_401(self, api_client):
        response = api_client.post(f"{AUTH}/token/refresh/")
        assert response.status_code == 401
        assert message_only(response) == "Your session has expired. Please sign in again."

    def test_logout_blacklists_and_clears_the_cookie(self, api_client):
        sign_in(api_client, UserFactory())
        token = api_client.cookies["refresh"].value
        response = api_client.post(f"{AUTH}/logout/")
        assert response.status_code == 200
        assert response.json() == {"message": "Signed out.", "data": None}
        assert response.cookies["refresh"].value == ""
        api_client.cookies["refresh"] = token
        assert api_client.post(f"{AUTH}/token/refresh/").status_code == 401

    def test_logout_without_any_credentials_still_succeeds(self, api_client):
        assert api_client.post(f"{AUTH}/logout/").status_code == 200

    def test_me(self, api_client):
        user = UserFactory(role="manager")
        sign_in(api_client, user)
        response = api_client.get(f"{AUTH}/me/")
        assert response.status_code == 200
        assert response.json()["data"]["role"] == "manager"

    def test_me_without_token_is_401(self, api_client):
        response = api_client.get(f"{AUTH}/me/")
        assert response.status_code == 401
        message_only(response)


class TestPasswords:
    def test_change_password(self, api_client):
        user = UserFactory()
        sign_in(api_client, user)
        response = api_client.post(
            f"{AUTH}/password/change/",
            {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        )
        assert response.status_code == 200
        assert response.json()["data"]["access"]
        assert response.cookies["refresh"].value

    def test_change_password_wrong_current_is_400(self, api_client):
        sign_in(api_client, UserFactory())
        response = api_client.post(
            f"{AUTH}/password/change/",
            {"current_password": "wrong-one", "new_password": NEW_PASSWORD},
        )
        assert response.status_code == 400
        assert message_only(response) == "Your current password is incorrect."

    def test_reset_request_answers_the_same_for_unknown_emails(self, api_client):
        known = api_client.post(f"{AUTH}/password-reset/", {"email": UserFactory().email})
        unknown = api_client.post(f"{AUTH}/password-reset/", {"email": "nobody@formbaxhr.test"})
        assert known.status_code == unknown.status_code == 200
        assert known.json() == unknown.json()

    def test_reset_validate_and_confirm(self, api_client):
        user = UserFactory()
        make_reset_token(user, "tok")
        valid = api_client.post(f"{AUTH}/password-reset/validate/", {"token": "tok"})
        assert valid.json()["data"] == {"status": "valid", "email": user.email}
        bad = api_client.post(f"{AUTH}/password-reset/validate/", {"token": "nope"})
        assert bad.status_code == 200
        assert bad.json()["data"] == {"status": "invalid", "email": None}
        done = api_client.post(
            f"{AUTH}/password-reset/confirm/", {"token": "tok", "password": NEW_PASSWORD}
        )
        assert done.status_code == 200
        again = api_client.post(
            f"{AUTH}/password-reset/confirm/", {"token": "tok", "password": NEW_PASSWORD}
        )
        assert again.status_code == 400
        assert "already been used" in message_only(again)


class TestInvitations:
    def test_validate_and_accept_then_sign_in(self, api_client):
        user = UserFactory(is_active=False)
        make_invitation(user, "inv")
        check = api_client.post(f"{AUTH}/invitations/validate/", {"token": "inv"})
        assert check.json()["data"]["status"] == "valid"
        accept = api_client.post(
            f"{AUTH}/invitations/accept/", {"token": "inv", "password": NEW_PASSWORD}
        )
        assert accept.status_code == 200
        sign_in(api_client, user, NEW_PASSWORD)

    def test_accept_with_weak_password_is_400(self, api_client):
        make_invitation(UserFactory(is_active=False), "inv")
        response = api_client.post(
            f"{AUTH}/invitations/accept/", {"token": "inv", "password": "12345678"}
        )
        assert response.status_code == 400
        message_only(response)

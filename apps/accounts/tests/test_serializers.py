import pytest

from apps.accounts.api.serializers.login_write import LoginWriteSerializer
from apps.accounts.api.serializers.password_change_write import PasswordChangeWriteSerializer
from apps.accounts.api.serializers.session_read import SessionReadSerializer
from apps.accounts.api.serializers.token_read import TokenStatusReadSerializer
from apps.accounts.api.serializers.token_write import (
    TokenPasswordWriteSerializer,
    TokenWriteSerializer,
)
from apps.accounts.api.serializers.user_read import UserReadSerializer
from apps.accounts.tests.helpers import UserFactory


@pytest.mark.django_db
def test_user_read_matches_the_contract_keys():
    user = UserFactory(first_name="Ali", last_name="Demo", role="employee")
    data = UserReadSerializer(user).data
    assert set(data) == {
        "id",
        "email",
        "first_name",
        "last_name",
        "role",
        "employee_code",
        "designation",
        "department",
    }
    assert data["id"] == str(user.id)
    assert data["employee_code"] is None


@pytest.mark.django_db
def test_session_read():
    user = UserFactory()
    data = SessionReadSerializer({"access": "abc", "user": user}).data
    assert data["access"] == "abc" and data["user"]["email"] == user.email


@pytest.mark.parametrize(
    ("payload", "valid"),
    [
        ({"email": "a@formbaxhr.test", "password": "x"}, True),
        ({"email": "not-an-email", "password": "x"}, False),
        ({"email": "a@formbaxhr.test"}, False),
    ],
)
def test_login_write(payload, valid):
    assert LoginWriteSerializer(data=payload).is_valid() is valid


def test_password_and_token_writes():
    assert not PasswordChangeWriteSerializer(
        data={"current_password": "a", "new_password": "short"}
    ).is_valid()
    assert PasswordChangeWriteSerializer(
        data={"current_password": "a", "new_password": "long-enough"}
    ).is_valid()
    assert not TokenWriteSerializer(data={}).is_valid()
    assert not TokenPasswordWriteSerializer(data={"token": "t", "password": "x" * 129}).is_valid()
    assert TokenPasswordWriteSerializer(data={"token": "t", "password": "long-enough"}).is_valid()


def test_token_status_read_keeps_null_email():
    assert TokenStatusReadSerializer({"status": "invalid", "email": None}).data == {
        "status": "invalid",
        "email": None,
    }

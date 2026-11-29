from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import PasswordResetToken
from accounts.queries import (
    email_in_use,
    employee_summary,
    find_token,
    find_user_by_email,
    find_user_by_id,
    get_org_user,
    org_users,
    require_usable_token,
    token_status,
)
from accounts.tests.helpers import UserFactory, make_reset_token
from shared.exceptions import DomainError, NotFoundError

pytestmark = pytest.mark.django_db


def test_user_lookups_ignore_case_and_soft_deleted_accounts():
    user = UserFactory(email="ali.demo@formbaxhr.test")
    gone = UserFactory(email="gone@formbaxhr.test", is_deleted=True)
    assert find_user_by_email("  ALI.Demo@formbaxhr.test ") == user
    assert find_user_by_email("gone@formbaxhr.test") is None
    assert find_user_by_id(user.id) == user
    assert find_user_by_id(gone.id) is None


def test_email_in_use_with_exclusion():
    user = UserFactory(email="taken@formbaxhr.test")
    assert email_in_use("TAKEN@formbaxhr.test")
    assert not email_in_use("taken@formbaxhr.test", exclude_user_id=user.id)
    assert not email_in_use("free@formbaxhr.test")


def test_employee_summary_is_null_without_an_employee_record():
    assert employee_summary(UserFactory()) == {
        "employee_code": None,
        "designation": None,
        "department": None,
    }


def test_token_status_and_guard():
    user = UserFactory()
    now = timezone.now()
    valid = make_reset_token(user, "valid")
    expired = make_reset_token(user, "expired", expires_in=timedelta(seconds=-1))
    used = make_reset_token(user, "used", used=True)
    assert token_status(find_token(PasswordResetToken, "valid"), now) == "valid"
    assert token_status(find_token(PasswordResetToken, "expired"), now) == "expired"
    assert token_status(find_token(PasswordResetToken, "used"), now) == "used"
    assert token_status(find_token(PasswordResetToken, "nope"), now) == "invalid"
    assert require_usable_token(valid, now) == valid
    cases = [(expired, "token_expired"), (used, "token_used"), (None, "token_invalid")]
    for token, code in cases:
        with pytest.raises(DomainError) as error:
            require_usable_token(token, now)
        assert error.value.code == code


def test_tokens_of_deleted_users_are_not_found():
    user = UserFactory(is_deleted=True)
    make_reset_token(user, "secret")
    assert find_token(PasswordResetToken, "secret") is None


def test_org_users_and_get_org_user_never_cross_organizations():
    mine = UserFactory()
    theirs = UserFactory()
    assert list(org_users(mine.organization)) == [mine]
    assert get_org_user(mine.organization, mine.id) == mine
    with pytest.raises(NotFoundError):
        get_org_user(mine.organization, theirs.id)
    assert list(org_users(None)) == []

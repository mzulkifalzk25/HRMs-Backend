from datetime import timedelta

import pytest
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from apps.accounts.domain.rules import can_sign_in
from apps.accounts.domain.services.invitations import invite_user
from apps.accounts.domain.services.passwords import check_new_password, set_new_password
from apps.accounts.domain.services.sessions import (
    end_all_sessions,
    end_session,
    rotate_session,
    start_session,
)
from apps.accounts.domain.services.tokens import issue_token
from apps.accounts.models import InvitationToken, PasswordResetToken
from apps.accounts.tests.helpers import UserFactory
from apps.core.exceptions import AuthenticationError
from apps.core.security import hash_token

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("changes", "allowed"),
    [
        ({}, True),
        ({"is_active": False}, False),
        ({"is_deleted": True}, False),
        ({"role": ""}, False),
    ],
)
def test_can_sign_in(changes, allowed):
    assert can_sign_in(UserFactory.build(**changes)) is allowed
    assert can_sign_in(None) is False


def test_password_rules():
    for weak, text in [
        ("short", "too short"),
        ("84720193665", "entirely numeric"),
        ("x" * 129, "128"),
    ]:
        with pytest.raises(ValueError, match=text):
            check_new_password(weak)
    user = UserFactory()
    set_new_password(user, "A-much-better-passphrase")
    user.refresh_from_db()
    assert user.check_password("A-much-better-passphrase")


def test_issuing_a_token_stores_only_the_hash_and_retires_older_links():
    user = UserFactory()
    first = issue_token(PasswordResetToken, user, timedelta(hours=1))
    second = issue_token(PasswordResetToken, user, timedelta(hours=1))
    tokens = PasswordResetToken.objects.filter(user=user)
    assert tokens.count() == 2
    assert not tokens.filter(token_hash=first).exists()
    assert tokens.get(token_hash=hash_token(first)).used_at is not None
    assert tokens.get(token_hash=hash_token(second)).used_at is None


def test_session_rotation_blacklists_the_old_refresh_token():
    user = UserFactory()
    session = start_session(user)
    rotated = rotate_session(session.refresh)
    assert rotated.user == user and rotated.refresh != session.refresh
    with pytest.raises(AuthenticationError):
        rotate_session(session.refresh)  # reused after rotation


def test_rotation_refuses_garbage_and_deactivated_users():
    with pytest.raises(AuthenticationError):
        rotate_session("not-a-token")
    user = UserFactory()
    session = start_session(user)
    user.is_active = False
    user.save()
    with pytest.raises(AuthenticationError):
        rotate_session(session.refresh)


def test_end_session_and_end_all_sessions():
    user = UserFactory()
    one, two = start_session(user), start_session(user)
    end_session(one.refresh)
    end_session("garbage")  # ignored
    end_session(None)
    assert BlacklistedToken.objects.count() == 1
    end_all_sessions(user)
    assert BlacklistedToken.objects.count() == 2
    with pytest.raises(AuthenticationError):
        rotate_session(two.refresh)


def test_invite_user_emails_a_link(mailoutbox):
    user = UserFactory(is_active=False)
    raw = invite_user(user)
    assert InvitationToken.objects.filter(user=user, token_hash=hash_token(raw)).exists()
    assert len(mailoutbox) == 1
    assert f"/invite?token={raw}" in mailoutbox[0].body

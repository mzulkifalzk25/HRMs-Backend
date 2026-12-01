from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from accounts.domain.rules import can_sign_in, user_status
from accounts.domain.services.invitations import invite_user
from accounts.domain.services.passwords import check_new_password, set_new_password
from accounts.domain.services.sessions import (
    end_all_sessions,
    end_session,
    rotate_session,
    start_session,
)
from accounts.domain.services.tokens import issue_token
from accounts.domain.services.users import create_org_user, deactivate_user, update_org_user
from accounts.models import InvitationToken, PasswordResetToken, hash_token
from accounts.tests.helpers import PASSWORD, UserFactory
from organizations.tests.helpers import OrganizationFactory
from shared.exceptions import AuthenticationError, DomainError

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
        with pytest.raises(DomainError, match=text):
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


def test_invite_user_emails_the_login_email_and_a_link_on_commit(
    mailoutbox, django_capture_on_commit_callbacks
):
    user = UserFactory(is_active=False)
    with django_capture_on_commit_callbacks(execute=True):
        raw = invite_user(user)
        assert mailoutbox == []  # nothing is sent before the transaction commits
    assert InvitationToken.objects.filter(user=user, token_hash=hash_token(raw)).exists()
    assert len(mailoutbox) == 1
    body = mailoutbox[0].body
    assert f"/invite?token={raw}" in body
    assert f"Your login email: {user.email}" in body
    assert user.organization.name in body
    assert PASSWORD not in body


def test_user_status():
    assert user_status(UserFactory.build(is_active=True)) == "active"
    assert user_status(UserFactory.build(is_active=False)) == "invited"
    assert (
        user_status(UserFactory.build(is_active=False, deactivated_at=timezone.now())) == "inactive"
    )


def test_create_org_user_invites_and_refuses_taken_emails(django_capture_on_commit_callbacks):
    organization = OrganizationFactory()
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        user = create_org_user(
            organization,
            email="New.Hire@formbaxhr.test",
            first_name="New",
            last_name="Hire",
            role="employee",
        )
    assert len(callbacks) == 1  # the credentials email
    assert user.organization == organization and user.email == "new.hire@formbaxhr.test"
    assert user_status(user) == "invited" and user.must_change_password
    assert user.has_usable_password() and user.is_active  # the temporary password works
    with pytest.raises(DomainError) as error:
        create_org_user(
            OrganizationFactory(),
            email="new.hire@formbaxhr.test",
            first_name="X",
            last_name="Y",
            role="employee",
        )
    assert error.value.code == "email_taken"


def test_deactivate_user_ends_sessions_and_retires_invitations():
    user = UserFactory()
    session = start_session(user)
    pending = UserFactory(is_active=False)
    invite_user(pending)
    deactivate_user(user)
    deactivate_user(pending)
    assert user_status(user) == "inactive" and not user.is_active
    with pytest.raises(AuthenticationError):
        rotate_session(session.refresh)
    assert not InvitationToken.objects.filter(user=pending, used_at__isnull=True).exists()


def test_update_org_user():
    user = UserFactory(role="employee")
    update_org_user(user, {"role": "team_lead", "first_name": "Zara"})
    user.refresh_from_db()
    assert (user.role, user.first_name) == ("team_lead", "Zara")

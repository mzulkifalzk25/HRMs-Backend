from datetime import timedelta

import pytest

from apps.accounts.domain.services.sessions import start_session
from apps.accounts.models import PasswordResetToken
from apps.accounts.tests.helpers import PASSWORD, UserFactory, make_invitation, make_reset_token
from apps.accounts.use_cases.auth.login import LoginUseCase
from apps.accounts.use_cases.auth.logout import LogoutUseCase
from apps.accounts.use_cases.auth.refresh import RefreshSessionUseCase
from apps.accounts.use_cases.invitations.accept import AcceptInvitationUseCase
from apps.accounts.use_cases.invitations.validate import ValidateInvitationUseCase
from apps.accounts.use_cases.password.change import ChangePasswordUseCase
from apps.accounts.use_cases.password.confirm_reset import ConfirmPasswordResetUseCase
from apps.accounts.use_cases.password.request_reset import RequestPasswordResetUseCase
from apps.accounts.use_cases.password.validate_reset import ValidateResetTokenUseCase
from apps.accounts.use_cases.profile.get_current_user import GetCurrentUserUseCase
from apps.core.exceptions import AuthenticationError

pytestmark = pytest.mark.django_db
NEW_PASSWORD = "A-brand-new-passphrase"


class TestLogin:
    def test_success_updates_last_login(self):
        user = UserFactory()
        session = LoginUseCase().execute(user.email.upper(), PASSWORD)
        assert session.user == user and session.access and session.refresh
        user.refresh_from_db()
        assert user.last_login is not None

    @pytest.mark.parametrize("changes", [{"is_active": False}, {"is_deleted": True}, {"role": ""}])
    def test_refused_accounts_get_the_same_message(self, changes):
        user = UserFactory(**changes)
        with pytest.raises(AuthenticationError, match=r"Email or password is incorrect\."):
            LoginUseCase().execute(user.email, PASSWORD)

    def test_unknown_email_and_wrong_password_get_the_same_message(self):
        user = UserFactory()
        for email, password in [("nobody@formbaxhr.test", PASSWORD), (user.email, "wrong-one")]:
            with pytest.raises(AuthenticationError, match=r"Email or password is incorrect\."):
                LoginUseCase().execute(email, password)


def test_refresh_and_logout():
    user = UserFactory()
    session = start_session(user)
    rotated = RefreshSessionUseCase().execute(session.refresh)
    LogoutUseCase().execute(rotated.refresh)
    with pytest.raises(AuthenticationError):
        RefreshSessionUseCase().execute(rotated.refresh)
    LogoutUseCase().execute(None)  # no cookie: nothing to do


def test_get_current_user_refuses_deactivated_accounts():
    user = UserFactory()
    assert GetCurrentUserUseCase().execute(user) == user
    user.is_active = False
    with pytest.raises(AuthenticationError):
        GetCurrentUserUseCase().execute(user)


class TestChangePassword:
    def test_changes_password_and_ends_other_sessions(self):
        user = UserFactory()
        old = start_session(user)
        session = ChangePasswordUseCase().execute(user, PASSWORD, NEW_PASSWORD)
        user.refresh_from_db()
        assert user.check_password(NEW_PASSWORD)
        assert session.refresh
        with pytest.raises(AuthenticationError):
            RefreshSessionUseCase().execute(old.refresh)

    def test_wrong_current_same_and_weak_passwords(self):
        user = UserFactory()
        with pytest.raises(ValueError, match="current password is incorrect"):
            ChangePasswordUseCase().execute(user, "nope-nope", NEW_PASSWORD)
        with pytest.raises(ValueError, match="different"):
            ChangePasswordUseCase().execute(user, PASSWORD, PASSWORD)
        with pytest.raises(ValueError, match="entirely numeric"):
            ChangePasswordUseCase().execute(user, PASSWORD, "84720193665")


class TestPasswordReset:
    def test_request_sends_a_link_only_to_active_accounts(
        self, mailoutbox, django_capture_on_commit_callbacks
    ):
        user = UserFactory()
        invited = UserFactory(is_active=False)
        with django_capture_on_commit_callbacks(execute=True):
            RequestPasswordResetUseCase().execute(user.email)
            RequestPasswordResetUseCase().execute(invited.email)
            RequestPasswordResetUseCase().execute("nobody@formbaxhr.test")
        assert len(mailoutbox) == 1
        assert mailoutbox[0].to == [user.email]
        assert "/reset-password?token=" in mailoutbox[0].body
        assert PasswordResetToken.objects.filter(user=user).count() == 1

    def test_validate_reports_each_status(self):
        user = UserFactory()
        make_reset_token(user, "ok")
        make_reset_token(user, "old", expires_in=timedelta(seconds=-1))
        make_reset_token(user, "done", used=True)
        use_case = ValidateResetTokenUseCase()
        assert use_case.execute("ok") == ("valid", user.email)
        assert use_case.execute("old") == ("expired", None)
        assert use_case.execute("done") == ("used", None)
        assert use_case.execute("??") == ("invalid", None)

    def test_confirm_sets_password_uses_link_and_ends_sessions(self):
        user = UserFactory()
        session = start_session(user)
        make_reset_token(user, "ok")
        ConfirmPasswordResetUseCase().execute("ok", NEW_PASSWORD)
        user.refresh_from_db()
        assert user.check_password(NEW_PASSWORD)
        with pytest.raises(ValueError, match="already been used"):
            ConfirmPasswordResetUseCase().execute("ok", NEW_PASSWORD)
        with pytest.raises(AuthenticationError):
            RefreshSessionUseCase().execute(session.refresh)

    def test_confirm_rejects_weak_password_without_using_the_link(self):
        user = UserFactory()
        make_reset_token(user, "ok")
        with pytest.raises(ValueError):
            ConfirmPasswordResetUseCase().execute("ok", "12345678")
        assert ValidateResetTokenUseCase().execute("ok")[0] == "valid"


class TestInvitations:
    def test_accept_activates_the_account(self):
        user = UserFactory(is_active=False)
        make_invitation(user, "inv")
        assert ValidateInvitationUseCase().execute("inv") == ("valid", user.email)
        AcceptInvitationUseCase().execute("inv", NEW_PASSWORD)
        user.refresh_from_db()
        assert user.is_active and user.check_password(NEW_PASSWORD)
        assert ValidateInvitationUseCase().execute("inv") == ("used", None)
        LoginUseCase().execute(user.email, NEW_PASSWORD)

    def test_expired_invitation_is_refused(self):
        user = UserFactory(is_active=False)
        make_invitation(user, "inv", expires_in=timedelta(seconds=-1))
        with pytest.raises(ValueError, match="expired"):
            AcceptInvitationUseCase().execute("inv", NEW_PASSWORD)
        user.refresh_from_db()
        assert user.is_active is False

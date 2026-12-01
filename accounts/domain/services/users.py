"""Accounts of an organization: create (with invitation), edit, deactivate."""

from django.utils import timezone

from accounts.domain.services.credentials import send_credentials
from accounts.domain.services.invitations import retire_invitations
from accounts.domain.services.sessions import end_all_sessions
from accounts.models import User
from accounts.queries import email_in_use
from shared.exceptions import DomainError

EMAIL_TAKEN = "A user with this email already exists."


def create_org_user(
    organization,
    *,
    email: str,
    first_name: str,
    last_name: str,
    role: str,
    department=None,
    invite: bool = True,
) -> User:
    """Creates the account and emails the login email with a temporary password (on commit).

    With `invite=False` nobody is emailed: the person exists as a record without a login until
    HR creates it with `send_credentials` (employees: `POST employees/accounts/`)."""
    if email_in_use(email):
        raise DomainError(EMAIL_TAKEN, "email_taken")
    user = User.objects.create_user(
        email,
        organization=organization,
        first_name=first_name,
        last_name=last_name,
        role=role,
        department=department,
    )
    if invite:
        send_credentials(user)
    return user


def update_org_user(user: User, changes: dict) -> User:
    for field, value in changes.items():
        setattr(user, field, value)
    user.save(update_fields=[*changes, "updated_at"])
    return user


def deactivate_user(user: User) -> User:
    """Signs the person out everywhere and stops their pending invitation link."""
    user.is_active = False
    user.deactivated_at = timezone.now()
    user.save(update_fields=["is_active", "deactivated_at", "updated_at"])
    retire_invitations(user)
    end_all_sessions(user)
    return user


def reactivate_user(user: User) -> User:
    """Undo a deactivation: able to sign in again if they have a password (their own or a
    temporary one); otherwise they need credentials (`send_credentials`)."""
    user.deactivated_at = None
    user.is_active = user.has_usable_password()
    user.save(update_fields=["is_active", "deactivated_at", "updated_at"])
    return user

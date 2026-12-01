"""Invitations: HR (or onboarding) creates an account, the person sets a password (D-043).

New accounts get emailed credentials (`credentials.send_credentials`); links issued before
that change keep working until they expire. The email
is sent after the surrounding transaction commits, so a rolled-back account never gets one.
Passwords are never emailed or stored in plain text.
"""

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from accounts.domain.notifications.emails import send_invitation_email
from accounts.domain.services.tokens import issue_token
from accounts.models import InvitationToken, User


def invite_user(user: User) -> str:
    """Issues a fresh link (older ones stop working) and emails it on commit."""
    raw = issue_token(InvitationToken, user, settings.INVITATION_TOKEN_LIFETIME)
    transaction.on_commit(lambda: send_invitation_email(user, raw))
    return raw


def activate_invited_user(user: User) -> None:
    user.is_active = True
    user.save(update_fields=["is_active", "updated_at"])


def retire_invitations(user: User) -> None:
    InvitationToken.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())

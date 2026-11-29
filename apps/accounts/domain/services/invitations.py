"""Invitations: HR creates an account (employees module), the person sets a password (D-043).

`invite_user` is the entry point other apps call (domain level, cross-app allowed).
"""

from django.conf import settings

from apps.accounts.domain.notifications.emails import send_invitation_email
from apps.accounts.domain.services.tokens import issue_token
from apps.accounts.models import InvitationToken, User


def invite_user(user: User) -> str:
    raw = issue_token(InvitationToken, user, settings.INVITATION_TOKEN_LIFETIME)
    send_invitation_email(user, raw)
    return raw


def activate_invited_user(user: User) -> None:
    user.is_active = True
    user.save(update_fields=["is_active", "updated_at"])

"""Account credentials sent by email (chosen by the product owner on 2026-12-01).

Creating an account sets a random temporary password and emails the login email and that
password. The person must choose their own password at first sign-in (`must_change_password`);
until then every API call except the password change answers 403 `password_change_required`.
Only the hash is stored; the plain password exists only in memory until the email is sent after
the surrounding transaction commits (a rolled-back account never gets an email).
"""

import secrets

from django.db import transaction

from accounts.domain.notifications.emails import send_credentials_email
from accounts.domain.services.invitations import retire_invitations
from accounts.models import User

# No look-alike characters (0/O, 1/l/I), so the password can be typed from the email.
ALPHABET = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def temporary_password() -> str:
    """Three groups of four random characters, e.g. `k7Rp-Qm2x-Vb9t` (about 70 bits)."""
    groups = ["".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3)]
    return "-".join(groups)


def send_credentials(user: User) -> None:
    """Gives the person a working login now: a new temporary password (older ones and unused
    invitation links stop working), emailed on commit."""
    raw = temporary_password()
    user.set_password(raw)
    user.is_active = True
    user.must_change_password = True
    user.save(update_fields=["password", "is_active", "must_change_password", "updated_at"])
    retire_invitations(user)
    transaction.on_commit(lambda: send_credentials_email(user, raw))

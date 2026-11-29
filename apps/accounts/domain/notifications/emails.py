"""Account emails. Links point to the frontend, which posts the token back to the API."""

from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import send_mail

from apps.accounts.models import User


def _link(path: str, token: str) -> str:
    return f"{settings.FRONTEND_URL}{path}?{urlencode({'token': token})}"


def send_password_reset_email(user: User, raw_token: str) -> None:
    send_mail(
        subject="Reset your FormbaxHR password",
        message=(
            f"Hello {user.first_name},\n\n"
            f"Use this link to choose a new password:\n{_link('/reset-password', raw_token)}\n\n"
            "The link works once and expires soon. If you did not ask for it, ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


def send_invitation_email(user: User, raw_token: str) -> None:
    send_mail(
        subject="You are invited to FormbaxHR",
        message=(
            f"Hello {user.first_name},\n\n"
            "Your HR team created a FormbaxHR account for you. Set your password here:\n"
            f"{_link('/invite', raw_token)}\n\nThe link works once."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )

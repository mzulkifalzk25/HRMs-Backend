"""Account emails. Links point to the frontend, which posts the token back to the API."""

from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import send_mail

from accounts.models import User


def _link(path: str, token: str) -> str:
    return f"{settings.FRONTEND_URL}{path}?{urlencode({'token': token})}"


def _organization_name(user: User) -> str:
    return user.organization.name if user.organization else "your organization"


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
            f"An account was created for you at {_organization_name(user)} on FormbaxHR.\n"
            f"Your login email: {user.email}\n\n"
            f"Set your password here:\n{_link('/invite', raw_token)}\n\n"
            "The link works once and expires in 72 hours. Ask your HR team for a new one if it "
            "has expired."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


def send_credentials_email(user: User, temporary_password: str) -> None:
    send_mail(
        subject="Your FormbaxHR account",
        message=(
            f"Hello {user.first_name},\n\n"
            f"An account was created for you at {_organization_name(user)} on FormbaxHR.\n\n"
            f"Sign in at: {settings.FRONTEND_URL}/login\n"
            f"Login email: {user.email}\n"
            f"Temporary password: {temporary_password}\n\n"
            "You will be asked to choose your own password when you first sign in. "
            "Do not share this email; ask your HR team for new credentials if you did not "
            "expect it."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )

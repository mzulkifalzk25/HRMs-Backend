from django.contrib.auth.hashers import make_password
from django.utils import timezone

from accounts.domain.rules import INVALID_CREDENTIALS, can_sign_in
from accounts.domain.services.sessions import Session, start_session
from accounts.queries import find_user_by_email
from shared.exceptions import AuthenticationError


class LoginUseCase:
    """Email + password sign-in. One message for every failure (no account enumeration)."""

    def execute(self, email: str, password: str) -> Session:
        user = find_user_by_email(email)
        if user is None:
            make_password(password)  # same hashing cost as a real check (timing)
            raise AuthenticationError(INVALID_CREDENTIALS, "invalid_credentials")
        if not user.check_password(password) or not can_sign_in(user):
            raise AuthenticationError(INVALID_CREDENTIALS, "invalid_credentials")
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        return start_session(user)

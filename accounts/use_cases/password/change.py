from django.db import transaction

from accounts.domain.rules import WRONG_CURRENT_PASSWORD
from accounts.domain.services.passwords import set_new_password
from accounts.domain.services.sessions import Session, end_all_sessions, start_session
from accounts.models import User
from shared.exceptions import DomainError


class ChangePasswordUseCase:
    """Signed-in password change. Other sessions end; the caller gets a fresh session."""

    @transaction.atomic
    def execute(self, user: User, current_password: str, new_password: str) -> Session:
        if not user.check_password(current_password):
            raise DomainError(WRONG_CURRENT_PASSWORD, "wrong_current_password")
        if current_password == new_password:
            raise DomainError(
                "Choose a password different from the current one.", "password_unchanged"
            )
        set_new_password(user, new_password)
        end_all_sessions(user)
        return start_session(user)

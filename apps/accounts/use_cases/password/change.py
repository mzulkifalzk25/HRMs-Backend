from django.db import transaction

from apps.accounts.domain.rules import WRONG_CURRENT_PASSWORD
from apps.accounts.domain.services.passwords import set_new_password
from apps.accounts.domain.services.sessions import Session, end_all_sessions, start_session
from apps.accounts.models import User


class ChangePasswordUseCase:
    """Signed-in password change. Other sessions end; the caller gets a fresh session."""

    @transaction.atomic
    def execute(self, user: User, current_password: str, new_password: str) -> Session:
        if not user.check_password(current_password):
            raise ValueError(WRONG_CURRENT_PASSWORD)
        if current_password == new_password:
            raise ValueError("Choose a password different from the current one.")
        set_new_password(user, new_password)
        end_all_sessions(user)
        return start_session(user)

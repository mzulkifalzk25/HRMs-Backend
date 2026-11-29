from accounts.domain.rules import SESSION_EXPIRED, can_sign_in
from accounts.models import User
from shared.exceptions import AuthenticationError


class GetCurrentUserUseCase:
    def execute(self, user: User) -> User:
        if not can_sign_in(user):
            raise AuthenticationError(SESSION_EXPIRED, "session_expired")
        return user

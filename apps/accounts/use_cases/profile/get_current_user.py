from apps.accounts.domain.rules import SESSION_EXPIRED, can_sign_in
from apps.accounts.models import User
from apps.core.exceptions import AuthenticationError


class GetCurrentUserUseCase:
    def execute(self, user: User) -> User:
        if not can_sign_in(user):
            raise AuthenticationError(SESSION_EXPIRED)
        return user

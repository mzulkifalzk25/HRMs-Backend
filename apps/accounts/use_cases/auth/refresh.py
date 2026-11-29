from django.db import transaction

from apps.accounts.domain.services.sessions import Session, rotate_session


class RefreshSessionUseCase:
    """New access token from the refresh cookie; the refresh token rotates (D-079)."""

    @transaction.atomic
    def execute(self, raw_refresh: str) -> Session:
        return rotate_session(raw_refresh)

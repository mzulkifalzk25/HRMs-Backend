from apps.accounts.domain.services.sessions import end_session


class LogoutUseCase:
    """Blacklists the refresh token (D-078). Never fails: the client signs out regardless."""

    def execute(self, raw_refresh: str | None) -> None:
        end_session(raw_refresh)

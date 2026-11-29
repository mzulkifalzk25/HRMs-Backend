"""Errors raised by use cases besides ValueError (400) and PermissionError (403).

They carry a user-safe message; views turn them into {"message": ...} responses.
"""


class DomainError(Exception):
    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AuthenticationError(DomainError):
    status_code = 401


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409

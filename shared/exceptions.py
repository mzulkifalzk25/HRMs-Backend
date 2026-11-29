"""Errors raised by use cases besides ValueError (400) and PermissionError (403).

They carry a user-safe message and an optional stable snake_case `code`; views turn them into
{"message": ..., "code": ...} responses.
"""


class DomainError(Exception):
    status_code = 400
    default_code: str | None = None

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code


class AuthenticationError(DomainError):
    status_code = 401
    default_code = "not_authenticated"


class ForbiddenError(DomainError):
    status_code = 403
    default_code = "permission_denied"


class NotFoundError(DomainError):
    status_code = 404
    default_code = "not_found"


class ConflictError(DomainError):
    status_code = 409
    default_code = "conflict"

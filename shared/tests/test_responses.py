from shared.exceptions import AuthenticationError, ConflictError, DomainError, NotFoundError
from shared.responses import error_response, success_response, use_case_error_response


def test_success_and_error_shapes():
    assert success_response({"a": 1}, "Done.").data == {"message": "Done.", "data": {"a": 1}}
    assert error_response("Nope.", 400).data == {"message": "Nope."}
    assert error_response("Nope.", 400, "nope").data == {"message": "Nope.", "code": "nope"}


def test_use_case_errors_map_to_status_codes_and_codes():
    cases = [
        (ValueError("Bad input."), 400, "validation_error"),
        (PermissionError("Not yours."), 403, "permission_denied"),
        (AuthenticationError("Who are you?"), 401, "not_authenticated"),
        (NotFoundError("Gone."), 404, "not_found"),
        (ConflictError("Already decided."), 409, "conflict"),
        (DomainError("Too little balance.", "leave_insufficient_balance"), 400, None),
    ]
    for exc, status, code in cases:
        response = use_case_error_response(exc)
        assert response.status_code == status
        assert response.data == {"message": str(exc), "code": code or exc.code}

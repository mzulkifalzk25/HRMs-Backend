from apps.core.api.responses import error_response, success_response, use_case_error_response
from apps.core.exceptions import AuthenticationError, ConflictError, NotFoundError


def test_success_and_error_shapes():
    assert success_response({"a": 1}, "Done.").data == {"message": "Done.", "data": {"a": 1}}
    assert error_response("Nope.", 400).data == {"message": "Nope."}


def test_use_case_errors_map_to_status_codes():
    cases = [
        (ValueError("Bad input."), 400),
        (PermissionError("Not yours."), 403),
        (AuthenticationError("Who are you?"), 401),
        (NotFoundError("Gone."), 404),
        (ConflictError("Already decided."), 409),
    ]
    for exc, code in cases:
        response = use_case_error_response(exc)
        assert response.status_code == code
        assert response.data == {"message": str(exc)}

from rest_framework import exceptions
from rest_framework.views import APIView

from apps.core.api.exception_handler import api_exception_handler


def handle(exc):
    return api_exception_handler(exc, {"view": APIView()})


def test_validation_error_becomes_first_message_with_field():
    response = handle(exceptions.ValidationError({"email": ["Enter a valid email address."]}))
    assert response.status_code == 400
    assert response.data == {"message": "email: Enter a valid email address."}


def test_non_field_validation_error_has_no_field_prefix():
    response = handle(exceptions.ValidationError({"non_field_errors": ["Dates overlap."]}))
    assert response.data == {"message": "Dates overlap."}


def test_list_validation_error():
    assert handle(exceptions.ValidationError(["First", "Second"])).data == {"message": "First"}


def test_auth_permission_not_found_and_throttle_messages():
    assert handle(exceptions.NotAuthenticated()).status_code == 401
    assert handle(exceptions.AuthenticationFailed()).data == {
        "message": "Your session has expired. Please sign in again."
    }
    assert handle(exceptions.PermissionDenied()).data == {
        "message": "You do not have permission to do this."
    }
    assert handle(exceptions.NotFound()).data == {"message": "The requested item was not found."}
    throttled = handle(exceptions.Throttled(wait=30))
    assert throttled.status_code == 429
    assert set(throttled.data) == {"message"}


def test_unexpected_errors_are_a_generic_500():
    response = handle(RuntimeError("database exploded"))
    assert response.status_code == 500
    assert response.data == {"message": "Something went wrong. Please try again."}

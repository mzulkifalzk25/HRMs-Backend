from rest_framework.request import Request
from rest_framework.response import Response

from employees.models import Designation
from employees.queries import get_designation
from shared.exceptions import NotFoundError
from shared.responses import use_case_error_response
from shared.tenancy import require_organization


def get_designation_or_response(request: Request, designation_id) -> Designation | Response:
    try:
        return get_designation(require_organization(request.user), designation_id)
    except (NotFoundError, PermissionError) as exc:
        return use_case_error_response(exc)

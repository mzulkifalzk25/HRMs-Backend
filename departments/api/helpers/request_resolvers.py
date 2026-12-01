from rest_framework.request import Request
from rest_framework.response import Response

from departments.models import Department
from departments.queries import get_department
from shared.exceptions import NotFoundError
from shared.responses import use_case_error_response
from shared.tenancy import require_organization


def get_department_or_response(request: Request, department_id) -> Department | Response:
    """A department of the caller's organization, or a ready 404."""
    try:
        return get_department(require_organization(request.user), department_id)
    except (NotFoundError, PermissionError) as exc:
        return use_case_error_response(exc)

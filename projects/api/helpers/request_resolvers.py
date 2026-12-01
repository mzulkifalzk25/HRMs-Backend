from rest_framework.request import Request
from rest_framework.response import Response

from projects.models import Project
from projects.queries import get_project
from shared.exceptions import NotFoundError
from shared.responses import use_case_error_response
from shared.tenancy import require_organization


def get_project_or_response(request: Request, project_id) -> Project | Response:
    try:
        return get_project(require_organization(request.user), project_id)
    except (NotFoundError, PermissionError) as exc:
        return use_case_error_response(exc)

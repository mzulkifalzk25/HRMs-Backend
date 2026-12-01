from rest_framework.request import Request
from rest_framework.response import Response

from shared.exceptions import NotFoundError
from shared.responses import use_case_error_response
from shared.tenancy import require_organization
from teams.models import Team
from teams.queries import get_team


def get_team_or_response(request: Request, team_id) -> Team | Response:
    try:
        return get_team(require_organization(request.user), team_id)
    except (NotFoundError, PermissionError) as exc:
        return use_case_error_response(exc)

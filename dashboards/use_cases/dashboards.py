from django.db import transaction

from dashboards.domain.services import dashboards as service
from shared.tenancy import require_organization

BUILDERS = {
    "hr_admin": service.hr_dashboard,
    "manager": service.manager_dashboard,
    "senior_pm": service.senior_pm_dashboard,
    "associate_pm": service.review_dashboard,
    "team_lead": service.review_dashboard,
    "employee": service.employee_dashboard,
}


class DashboardUseCase:
    """Each dashboard only for its own role (J.5: 403 otherwise)."""

    @transaction.atomic
    def execute(self, actor, role: str) -> dict:
        require_organization(actor)
        if actor.role != role:
            raise PermissionError("You do not have permission to do this.")
        return BUILDERS[role](actor)

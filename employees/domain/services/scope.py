"""Who sees whom (C.1, D-044, D-085). Frontend guards are UX only; this is the enforcement.

Port of the frontend mock `scopeFor`: HR sees everyone; an Employee only themselves; the other
roles see their direct and indirect reports, plus members of the teams they lead (Team Lead) or
the teams and members of the projects where they are the Senior/Associate PM.
"""

from django.db.models import QuerySet

from accounts.domain.rules import ALL_ROLES
from accounts.models import Role
from employees.domain.rules import transitive_reports
from employees.models import Employee
from employees.queries import get_employee, manager_graph, org_employees
from employees.queries.employees import NOT_FOUND
from projects.models import Project
from shared.exceptions import NotFoundError
from shared.tenancy import require_organization
from teams.models import Team


def _team_member_ids(team_ids) -> set[str]:
    rows = Team.members.through.objects.filter(team_id__in=list(team_ids)).values_list(
        "employee_id", flat=True
    )
    return {str(i) for i in rows}


def visible_employee_ids(viewer) -> set[str] | None:
    """None = the whole organization (HR); otherwise the ids in scope, never the viewer."""
    if viewer.role == Role.HR_ADMIN:
        return None
    if viewer.role not in ALL_ROLES or viewer.role == Role.EMPLOYEE:
        return set()
    organization = require_organization(viewer)
    viewer_id = str(viewer.pk)
    scope = transitive_reports(manager_graph(organization), viewer_id)
    if viewer.role == Role.TEAM_LEAD:
        led = Team.objects.for_org(organization).filter(team_lead_id=viewer.pk)
        scope |= _team_member_ids(led.values_list("pk", flat=True))
    if viewer.role in (Role.SENIOR_PM, Role.ASSOCIATE_PM):
        field = "senior_pm_id" if viewer.role == Role.SENIOR_PM else "associate_pm_id"
        projects = Project.objects.for_org(organization).filter(**{field: viewer.pk})
        team_ids = Project.teams.through.objects.filter(project__in=projects).values_list(
            "team_id", flat=True
        )
        scope |= _team_member_ids(team_ids)
        scope |= {
            str(i)
            for i in Project.members.through.objects.filter(project__in=projects).values_list(
                "employee_id", flat=True
            )
        }
    scope.discard(viewer_id)
    return scope


def can_see(viewer, employee_id) -> bool:
    if str(employee_id) == str(viewer.pk):
        return True
    ids = visible_employee_ids(viewer)
    return ids is None or str(employee_id) in ids


def directory(viewer) -> QuerySet[Employee]:
    """Employees have no directory (403); everyone else sees their scope."""
    if viewer.role == Role.EMPLOYEE or viewer.role not in ALL_ROLES:
        raise PermissionError("You do not have permission to do this.")
    employees = org_employees(require_organization(viewer))
    ids = visible_employee_ids(viewer)
    return employees if ids is None else employees.filter(pk__in=ids)


def get_visible_employee(viewer, employee_id) -> Employee:
    """The viewer's own record or one in their scope; anything else looks missing (404)."""
    employee = get_employee(require_organization(viewer), employee_id)
    if not can_see(viewer, employee.pk):
        raise NotFoundError(NOT_FOUND, "employee_not_found")
    return employee

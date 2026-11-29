"""Who sees whom (C.1, D-085). Frontend guards are UX only; this is the enforcement."""

from django.db.models import QuerySet

from accounts.domain.rules import ALL_ROLES
from accounts.models import Role
from employees.domain.rules import transitive_reports
from employees.models import Employee
from employees.queries import get_employee, manager_graph, org_employees
from employees.queries.employees import NOT_FOUND
from shared.exceptions import NotFoundError
from shared.tenancy import require_organization


def visible_employee_ids(viewer) -> set[str] | None:
    """None = the whole organization (HR); otherwise the viewer's direct and indirect reports.

    Team and project scopes (Team Lead, Senior/Associate PM) join with the teams/projects apps.
    """
    if viewer.role == Role.HR_ADMIN:
        return None
    return transitive_reports(manager_graph(viewer.organization), str(viewer.pk))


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
    ids = visible_employee_ids(viewer)
    if str(employee.pk) != str(viewer.pk) and ids is not None and str(employee.pk) not in ids:
        raise NotFoundError(NOT_FOUND, "employee_not_found")
    return employee

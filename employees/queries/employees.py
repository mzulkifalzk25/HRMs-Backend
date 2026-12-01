"""Read-only employee access, scoped to one organization (scope rules: domain/services/scope)."""

from django.db.models import Exists, OuterRef, Prefetch, QuerySet

from accounts.models import InvitationToken
from employees.models import Employee
from shared.exceptions import DomainError, NotFoundError

NOT_FOUND = "The requested employee was not found."


def org_employees(organization) -> QuerySet[Employee]:
    return (
        Employee.objects.for_org(organization)
        .filter(user__is_deleted=False)
        .annotate(has_invitation=Exists(InvitationToken.objects.filter(user=OuterRef("user"))))
        .select_related("user", "user__department", "designation")
        .prefetch_related(
            Prefetch("managers", queryset=Employee.objects.select_related("user")),
            "teams",
            "projects",
        )
    )


def manager_graph(organization) -> dict[str, set[str]]:
    """employee id → ids of their managers, for the whole organization."""
    graph: dict[str, set[str]] = {}
    rows = Employee.managers.through.objects.filter(
        from_employee__organization=organization
    ).values_list("from_employee_id", "to_employee_id")
    for employee_id, manager_id in rows:
        graph.setdefault(str(employee_id), set()).add(str(manager_id))
    return graph


def get_employee(organization, employee_id) -> Employee:
    """Guard: an employee of this organization, or NotFoundError."""
    employee = org_employees(organization).filter(pk=employee_id).first()
    if employee is None:
        raise NotFoundError(NOT_FOUND, "employee_not_found")
    return employee


def get_assignable_employees(
    organization,
    employee_ids,
    message: str = "Choose existing, active employees.",
    code: str = "employee_invalid",
) -> list[Employee]:
    """Guard: existing, not deactivated employees of this organization (invited people count)."""
    wanted = {str(i) for i in employee_ids}
    found = list(
        org_employees(organization).filter(
            pk__in=wanted, user__deactivated_at__isnull=True, user__is_deleted=False
        )
    )
    if len(found) != len(wanted):
        raise DomainError(message, code)
    return found


def get_assignable_managers(organization, manager_ids) -> list[Employee]:
    return get_assignable_employees(
        organization, manager_ids, "Managers must be existing, active employees.", "manager_invalid"
    )


def employee_count(organization) -> int:
    return Employee.objects.for_org(organization).count()


def employee_code_in_use(organization, code: str) -> bool:
    return Employee.objects.for_org(organization).filter(employee_code=code).exists()

"""Employee records: create (with account and invitation), edit, deactivate, activate.

Account fields (names, email, role, department, status) go through the accounts domain; the
employee fields (code, phone, designation, joining date, managers, teams, projects) live here.
"""

from django.db import transaction

from accounts.domain.services.credentials import send_credentials
from accounts.domain.services.users import (
    EMAIL_TAKEN,
    create_org_user,
    deactivate_user,
    reactivate_user,
    update_org_user,
)
from accounts.queries import email_in_use
from employees.domain.rules import find_reporting_cycle, format_employee_code
from employees.models import Employee
from employees.queries import employee_code_in_use, employee_count, manager_graph
from organizations.models import Organization
from shared.exceptions import DomainError

USER_FIELDS = ("first_name", "last_name", "email", "role", "department")
EMPLOYEE_FIELDS = ("phone", "designation", "joining_date")


def next_employee_code(organization: Organization) -> str:
    """Sequential per organization. Locks the organization row so concurrent creates in the same
    organization cannot pick the same number (the unique constraint is the backstop)."""
    Organization.objects.select_for_update().filter(pk=organization.pk).first()
    number = employee_count(organization) + 1
    while employee_code_in_use(organization, format_employee_code(number)):
        number += 1
    return format_employee_code(number)


def check_managers(employee_id: str | None, managers: list[Employee]) -> None:
    """Never yourself; never a loop (names in the message)."""
    if not managers:
        return
    if employee_id and any(str(m.pk) == employee_id for m in managers):
        raise DomainError("An employee cannot report to themselves.", "manager_self")
    if employee_id is None:
        return  # a new person has no reports yet, so no loop is possible
    organization = managers[0].organization
    loop = find_reporting_cycle(
        manager_graph(organization), employee_id, [str(m.pk) for m in managers]
    )
    if loop:
        names = {
            str(pk): f"{first} {last}"
            for pk, first, last in Employee.objects.for_org(organization)
            .filter(pk__in=loop)
            .values_list("pk", "user__first_name", "user__last_name")
        }
        raise DomainError(
            f"This would create a reporting loop: {' → '.join(names[i] for i in loop)}.",
            "reporting_loop",
        )


@transaction.atomic
def create_employee(
    organization: Organization,
    *,
    managers: list[Employee],
    teams: list | None = None,
    projects: list | None = None,
    invite: bool = True,
    employee_code: str | None = None,
    **fields,
) -> Employee:
    """`invite=False` creates the record only (no email); `employee_code` keeps a code the
    organization already uses (e.g. from its HR sheet) instead of generating one."""
    user = create_org_user(
        organization,
        email=fields["email"],
        first_name=fields["first_name"],
        last_name=fields["last_name"],
        role=fields["role"],
        department=fields["department"],
        invite=invite,
    )
    employee = Employee.objects.create(
        user=user,
        organization=organization,
        employee_code=employee_code or next_employee_code(organization),
        phone=fields.get("phone") or "",
        designation=fields["designation"],
        joining_date=fields["joining_date"],
    )
    employee.managers.set(managers)
    employee.teams.set(teams or [])
    employee.projects.set(projects or [])
    return employee


def update_employee(employee: Employee, changes: dict) -> Employee:
    """Applies only the changed fields; `managers`, `teams`, `projects` replace whole lists."""
    if "email" in changes:
        changes["email"] = changes["email"].strip().lower()
        if email_in_use(changes["email"], exclude_user_id=employee.pk):
            raise DomainError(EMAIL_TAKEN, "email_taken")
    if "managers" in changes:
        check_managers(str(employee.pk), changes["managers"])
        employee.managers.set(changes.pop("managers"))
    if "teams" in changes:
        employee.teams.set(changes.pop("teams"))
    if "projects" in changes:
        employee.projects.set(changes.pop("projects"))
    user_changes = {k: v for k, v in changes.items() if k in USER_FIELDS}
    if user_changes:
        update_org_user(employee.user, user_changes)
    employee_changes = {k: v for k, v in changes.items() if k in EMPLOYEE_FIELDS}
    if "phone" in employee_changes:
        employee_changes["phone"] = employee_changes["phone"] or ""
    for field, value in employee_changes.items():
        setattr(employee, field, value)
    employee.save(update_fields=[*employee_changes, "updated_at"])
    return employee


def deactivate_employee(employee: Employee, reason: str) -> Employee:
    deactivate_user(employee.user)
    employee.deactivation_reason = reason.strip()
    employee.save(update_fields=["deactivation_reason", "updated_at"])
    return employee


def activate_employee(employee: Employee) -> Employee:
    """Active again; a person who never had a login gets credentials by email."""
    reactivate_user(employee.user)
    if not employee.user.is_active and employee.user.invitation_tokens.exists():
        send_credentials(employee.user)
    employee.deactivation_reason = ""
    employee.save(update_fields=["deactivation_reason", "updated_at"])
    return employee

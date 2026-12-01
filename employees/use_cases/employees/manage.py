"""HR writes on employee records; each one writes its audit entry in the same transaction."""

from django.db import transaction
from django.db.models import QuerySet

from accounts.domain.rules import user_status
from audit.domain.services.entries import record
from audit.models import AuditAction, AuditEntity
from employees.domain.services.employees import (
    activate_employee,
    create_employee,
    deactivate_employee,
    update_employee,
)
from employees.domain.services.history import changed, employee_label, snapshot
from employees.domain.services.scope import directory, get_visible_employee
from employees.models import Employee
from employees.queries import get_employee, org_employees
from employees.use_cases.employees.resolve import resolve_employee_fields
from shared.exceptions import ConflictError, DomainError
from shared.tenancy import require_organization

OWN_ROLE = "You cannot change your own role. Ask another HR administrator."
OWN_STATUS = "You cannot change the status of your own account. Ask another HR administrator."


class ListEmployeesUseCase:
    def execute(self, actor) -> QuerySet[Employee]:
        return directory(actor)


class GetEmployeeUseCase:
    def execute(self, actor, employee_id) -> Employee:
        return get_visible_employee(actor, employee_id)


class ListReportingLinesUseCase:
    """Everyone in the organization, inactive included (the org chart can show them)."""

    def execute(self, actor) -> QuerySet[Employee]:
        return org_employees(require_organization(actor))


class CreateEmployeeUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> Employee:
        organization = require_organization(actor)
        fields = resolve_employee_fields(organization, data)
        employee = create_employee(organization, **fields)
        employee = get_employee(organization, employee.pk)
        record(
            actor,
            AuditAction.CREATED,
            AuditEntity.EMPLOYEE,
            employee.pk,
            employee_label(employee),
            after=snapshot(employee),
        )
        return employee


class UpdateEmployeeUseCase:
    @transaction.atomic
    def execute(self, actor, employee: Employee, changes: dict) -> Employee:
        if (
            str(employee.pk) == str(actor.pk)
            and "role" in changes
            and changes["role"] != actor.role
        ):
            raise DomainError(OWN_ROLE, "cannot_change_own_role")
        organization = employee.organization
        fields = resolve_employee_fields(organization, changes)
        before = snapshot(employee)
        update_employee(employee, fields)
        employee = get_employee(organization, employee.pk)
        old, new = changed(before, snapshot(employee))
        if new:
            record(
                actor,
                AuditAction.UPDATED,
                AuditEntity.EMPLOYEE,
                employee.pk,
                employee_label(employee),
                before=old,
                after=new,
            )
        return employee


class DeactivateEmployeeUseCase:
    @transaction.atomic
    def execute(self, actor, employee: Employee, reason: str) -> Employee:
        if str(employee.pk) == str(actor.pk):
            raise DomainError(OWN_STATUS, "cannot_deactivate_self")
        if user_status(employee.user) == "inactive":
            raise ConflictError("This employee is already inactive.", "already_inactive")
        before = user_status(employee.user)
        deactivate_employee(employee, reason)
        record(
            actor,
            AuditAction.DEACTIVATED,
            AuditEntity.EMPLOYEE,
            employee.pk,
            employee_label(employee),
            before={"Status": before},
            after={"Status": "inactive"},
            reason=reason,
        )
        return get_employee(employee.organization, employee.pk)


class ActivateEmployeeUseCase:
    @transaction.atomic
    def execute(self, actor, employee: Employee) -> Employee:
        if str(employee.pk) == str(actor.pk):
            raise DomainError(OWN_STATUS, "cannot_deactivate_self")
        if user_status(employee.user) != "inactive":
            raise ConflictError("This employee is not inactive.", "not_inactive")
        activate_employee(employee)
        record(
            actor,
            AuditAction.ACTIVATED,
            AuditEntity.EMPLOYEE,
            employee.pk,
            employee_label(employee),
            before={"Status": "inactive"},
            after={"Status": user_status(employee.user)},
        )
        return get_employee(employee.organization, employee.pk)

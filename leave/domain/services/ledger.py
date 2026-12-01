"""The leave ledger: allocations, HR adjustments, deductions and reversals (D-061, D-062, D-069).

Balance-changing operations lock the employee row (`lock_employee`) so concurrent approvals and
adjustments for one person run one after another; the partial unique constraint on
(request, kind) is the backstop against a double deduction.
"""

from audit.domain.services.entries import record as audit
from audit.models import AuditAction, AuditEntity
from company_settings.domain.rules import LEAVE_TYPE_LABELS
from company_settings.queries import get_settings
from employees.models import Employee
from leave.domain.policy import REASON_MIN_LENGTH
from leave.models import LeaveLedgerEntry, LeaveType, LedgerKind
from leave.queries.balances import balance_of
from shared import clock
from shared.exceptions import DomainError


def lock_employee(employee: Employee) -> None:
    Employee.objects.select_for_update().filter(pk=employee.pk).first()


def _active(employee: Employee) -> bool:
    user = employee.user
    return user.is_active and user.deactivated_at is None and not user.is_deleted


def ensure_allocated(employee: Employee, year: int) -> None:
    """First allocation of a year for an active person = the HR default (D-062, D-097)."""
    if not _active(employee):
        return
    if LeaveLedgerEntry.objects.filter(
        employee=employee, year=year, kind=LedgerKind.ALLOCATION
    ).exists():
        return
    lock_employee(employee)
    if LeaveLedgerEntry.objects.filter(
        employee=employee, year=year, kind=LedgerKind.ALLOCATION
    ).exists():
        return
    defaults = get_settings(employee.organization).default_allocation
    now = clock.now()
    LeaveLedgerEntry.objects.bulk_create(
        LeaveLedgerEntry(
            organization=employee.organization,
            employee=employee,
            leave_type=leave_type,
            year=year,
            kind=LedgerKind.ALLOCATION,
            days=int(defaults.get(leave_type, 0)),
            reason=f"Annual allocation {year}",
            actor_name="System",
            at=now,
        )
        for leave_type in LeaveType.values
    )


def add_entry(
    employee: Employee,
    *,
    leave_type: str,
    year: int,
    kind: str,
    days: int,
    reason: str,
    actor,
    request=None,
) -> LeaveLedgerEntry:
    """Appends an entry; every change except a yearly allocation is audited (contract L)."""
    entry = LeaveLedgerEntry.objects.create(
        organization=employee.organization,
        employee=employee,
        leave_type=leave_type,
        year=year,
        kind=kind,
        days=days,
        reason=reason,
        actor=actor,
        actor_name=actor.full_name if actor else "System",
        at=clock.now(),
        request=request,
    )
    if kind != LedgerKind.ALLOCATION:
        change = -days if kind == LedgerKind.DEDUCTION else days
        audit(
            actor,
            AuditAction.ADJUSTED,
            AuditEntity.LEAVE_BALANCE,
            entry.pk,
            f"{employee.user.full_name}, {LEAVE_TYPE_LABELS[leave_type]} {year}",
            after={"Change": f"{'+' if change > 0 else ''}{change} days", "Kind": kind},
            reason=reason,
            organization=employee.organization,
        )
    return entry


def adjust_allocation(
    actor, employee: Employee, *, leave_type: str, year: int, days: int, reason: str
) -> LeaveLedgerEntry:
    """HR changes an allocation with a signed whole number of days (G3)."""
    reason = reason.strip()
    if days == 0:
        raise DomainError("Enter a whole number of days other than 0.", "days_invalid")
    if len(reason) < REASON_MIN_LENGTH:
        raise DomainError(
            f"Give a reason (at least {REASON_MIN_LENGTH} characters).", "reason_required"
        )
    ensure_allocated(employee, year)
    lock_employee(employee)
    balance = balance_of(employee, year, leave_type)
    if balance["allocated"] + days < balance["used"]:
        raise DomainError(
            f"This would leave fewer days than already used ({balance['used']}).",
            "below_used",
        )
    return add_entry(
        employee,
        leave_type=leave_type,
        year=year,
        kind=LedgerKind.ADJUSTMENT,
        days=days,
        reason=reason,
        actor=actor,
    )

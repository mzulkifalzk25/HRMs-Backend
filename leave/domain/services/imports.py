"""Leave effects of Excel imports (D-096): historical leave and opening balances.

Historical leave becomes an approved request (HR override action) with its deduction and no
notifications; it is refused when the balance does not cover it. Opening balances are ledger
adjustments "Imported opening balance (N days)".
"""

from datetime import date

from company_settings.queries import holiday_dates
from employees.models import Employee
from leave.domain import policy
from leave.domain.duration import leave_days, ranges_overlap
from leave.domain.services.ledger import add_entry, ensure_allocated, lock_employee
from leave.domain.workflow import OPEN_STATUSES
from leave.models import ApprovalAction, LeaveRequest, LedgerKind, RouteTarget
from leave.queries.balances import balance_of
from shared import clock
from shared.exceptions import DomainError


def has_overlap(employee: Employee, start: date, end: date) -> bool:
    return any(
        ranges_overlap(r.start_date, r.end_date, start, end)
        for r in LeaveRequest.objects.filter(
            employee=employee, status__in=[*OPEN_STATUSES, "approved"]
        )
    )


def working_days(employee: Employee, start: date, end: date) -> int:
    return leave_days(start, end, holiday_dates(employee.organization, start, end))


def remaining(employee: Employee, leave_type: str, year: int) -> dict:
    ensure_allocated(employee, year)
    return balance_of(employee, year, leave_type)


def import_history(
    actor, employee: Employee, *, leave_type: str, start: date, end: date, reason: str
) -> LeaveRequest:
    lock_employee(employee)
    days = working_days(employee, start, end)
    year = policy.leave_year_of(start)
    if days == 0:
        raise DomainError("These dates contain no working days.", "no_working_days")
    if has_overlap(employee, start, end):
        raise DomainError("Overlaps existing leave. Not imported.", "overlapping_leave")
    if remaining(employee, leave_type, year)["remaining"] < days:
        raise DomainError("The balance does not cover this leave.", "insufficient_balance")
    now = clock.now()
    request = LeaveRequest.objects.create(
        organization=employee.organization,
        employee=employee,
        leave_type=leave_type,
        start_date=start,
        end_date=end,
        requested_days=days,
        reason=reason,
        backdated=True,
        submitted_at=now,
        routed_to=RouteTarget.HR,
        steps=[],
        status="approved",
        version=1,
        decided_at=now,
    )
    ApprovalAction.objects.create(
        request=request,
        actor=Employee.objects.get(pk=actor.pk),
        kind="override_approve",
        comment="Imported historical leave",
        at=now,
    )
    add_entry(
        employee,
        leave_type=leave_type,
        year=year,
        kind=LedgerKind.DEDUCTION,
        days=days,
        reason=f"Approved leave {start.isoformat()} to {end.isoformat()}",
        actor=actor,
        request=request,
    )
    return request


def set_opening_balance(actor, employee: Employee, *, leave_type: str, year: int, allocated: int):
    lock_employee(employee)
    current = remaining(employee, leave_type, year)
    if allocated < current["used"]:
        raise DomainError(
            f"{current['used']} days are already used; the allocation cannot be lower.",
            "below_used",
        )
    change = allocated - current["allocated"]
    if change == 0:
        return None
    return add_entry(
        employee,
        leave_type=leave_type,
        year=year,
        kind=LedgerKind.ADJUSTMENT,
        days=change,
        reason=f"Imported opening balance ({allocated} days)",
        actor=actor,
    )

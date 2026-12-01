"""Audit display values for employee changes (contract L: labels without underscores)."""

from accounts.domain.rules import user_status
from accounts.models import Role
from employees.models import Employee

NONE = "—"


def employee_label(employee: Employee) -> str:
    return f"{employee.user.full_name} ({employee.employee_code})"


def snapshot(employee: Employee) -> dict[str, str]:
    """The audited fields as display strings."""
    user = employee.user

    def names(items) -> str:
        return ", ".join(sorted(str(i) for i in items)) or NONE

    return {
        "Name": user.full_name,
        "Email": user.email,
        "Phone": employee.phone or NONE,
        "Role": Role(user.role).label if user.role else NONE,
        "Department": user.department.name if user.department else NONE,
        "Designation": employee.designation.title if employee.designation else NONE,
        "Joining date": employee.joining_date.isoformat(),
        "Managers": names(m.user.full_name for m in employee.managers.all()),
        "Teams": names(t.name for t in employee.teams.all()),
        "Projects": names(p.name for p in employee.projects.all()),
        "Status": user_status(user),
    }


def changed(before: dict[str, str], after: dict[str, str]) -> tuple[dict, dict]:
    keys = [k for k in after if before.get(k) != after[k]]
    return {k: before.get(k, NONE) for k in keys}, {k: after[k] for k in keys}

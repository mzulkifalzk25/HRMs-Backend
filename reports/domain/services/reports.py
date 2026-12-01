"""Report data in the viewer's scope (J.1-J.4). HR sees everyone; Manager, Team Lead and
Senior/Associate PM their scope; the caller and invited people are excluded."""

from dataclasses import dataclass
from datetime import date

from rest_framework.fields import DateTimeField

from accounts.domain.rules import user_status
from accounts.models import Role
from attendance.models import AttendanceRecord
from company_settings.queries import holiday_dates
from employees.domain.services.scope import visible_employee_ids
from employees.models import Employee
from leave.domain.services.ledger import ensure_allocated
from leave.models import LeaveRequest
from leave.queries import compute_balances
from reports.domain import calc
from shared import clock
from teams.models import Team


@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    department: str | None = None
    team: str | None = None
    employee: str | None = None


def people(viewer, f: Filters) -> list[dict]:
    if viewer.role == Role.EMPLOYEE:
        raise PermissionError("You do not have permission to do this.")
    ids = visible_employee_ids(viewer)
    employees = (
        Employee.objects.for_org(viewer.organization)
        .filter(user__is_deleted=False)
        .exclude(pk=viewer.pk)
        .select_related("user", "user__department")
        .prefetch_related("teams")
    )
    if ids is not None:
        employees = employees.filter(pk__in=ids)
    if f.department:
        employees = employees.filter(user__department_id=f.department)
    if f.team:
        employees = employees.filter(teams__id=f.team)
    if f.employee:
        employees = employees.filter(pk=f.employee)
    result = []
    for e in employees.distinct():
        status = user_status(e.user)
        if status == "invited":
            continue
        department = e.user.department
        result.append(
            {
                "id": str(e.pk),
                "employee": e,
                "name": e.user.full_name,
                "role": e.user.role,
                "status": status,
                "department_id": str(department.pk) if department else None,
                "department_name": department.name if department else None,
                "team_ids": [str(t.pk) for t in e.teams.all()],
                "joining_date": e.joining_date,
            }
        )
    return sorted(result, key=lambda p: p["name"])


def _records(viewer, ids: set[str], f: Filters) -> list[dict]:
    rows = AttendanceRecord.objects.for_org(viewer.organization).filter(
        employee_id__in=ids, date__gte=f.start, date__lte=f.end
    )
    return list(
        rows.values(
            "employee_id",
            "date",
            "check_in_at",
            "check_out_at",
            "check_in_status",
            "duration_ms",
        )
    )


def _leaves(viewer, ids: set[str], f: Filters) -> list[dict]:
    rows = LeaveRequest.objects.for_org(viewer.organization).filter(
        employee_id__in=ids, end_date__gte=f.start, start_date__lte=f.end
    )
    return list(rows.values("employee_id", "leave_type", "start_date", "end_date", "status"))


def _str_ids(rows: list[dict]) -> list[dict]:
    for row in rows:
        row["employee_id"] = str(row["employee_id"])
    return rows


def attendance_report(viewer, f: Filters) -> dict:
    ps = people(viewer, f)
    ids = {p["id"] for p in ps}
    records = _str_ids(_records(viewer, ids, f))
    today = clock.local_today(viewer.organization)
    by_employee = calc.attendance_by_employee(ps, records, today)
    names = {p["id"]: p for p in ps}
    late = [
        {
            "employee_id": r["employee_id"],
            "name": names[r["employee_id"]]["name"],
            "department_name": names[r["employee_id"]]["department_name"],
            "date": r["date"],
            "check_in_at": DateTimeField().to_representation(r["check_in_at"]),
        }
        for r in records
        if r["check_in_status"] == "late" and r["check_in_at"]
    ]
    late.sort(key=lambda r: r["name"])
    late.sort(key=lambda r: r["date"], reverse=True)
    return {
        "summary": {
            "people": len(ps),
            "days_recorded": sum(1 for r in records if r["check_in_at"]),
            "late_days": sum(1 for r in records if r["check_in_status"] == "late"),
            "incomplete_days": sum(e["incomplete_days"] for e in by_employee),
            "average_worked_ms": calc.average_worked_ms(records),
        },
        "by_employee": by_employee,
        "by_day": calc.attendance_by_day(records),
        "late_arrivals": late,
    }


def leave_report(viewer, f: Filters) -> dict:
    ps = people(viewer, f)
    ids = {p["id"] for p in ps}
    leaves = _str_ids(_leaves(viewer, ids, f))
    holidays = holiday_dates(viewer.organization, f.start, f.end)
    year = f.end.year
    is_hr = viewer.role == Role.HR_ADMIN
    by_employee = []
    for p in ps:
        approved = dict.fromkeys(calc.LEAVE_TYPES, 0)
        for lv in leaves:
            if lv["employee_id"] == p["id"]:
                approved[lv["leave_type"]] += calc.approved_days_in_range(
                    lv, f.start, f.end, holidays
                )
        remaining = None
        if is_hr and p["status"] == "active":
            ensure_allocated(p["employee"], year)
            remaining = {
                b["leave_type"]: b["remaining"] for b in compute_balances(p["employee"], year)
            }
        by_employee.append(
            {
                "employee_id": p["id"],
                "name": p["name"],
                "department_name": p["department_name"],
                "approved_days": approved,
                "remaining": remaining,
            }
        )
    return {
        "by_type": calc.leave_by_type(leaves, f.start, f.end, holidays),
        "by_employee": by_employee,
    }


def employees_report(viewer, f: Filters) -> dict:
    ps = people(viewer, f)
    joiners = [
        {
            "employee_id": p["id"],
            "name": p["name"],
            "department_name": p["department_name"],
            "joining_date": p["joining_date"],
        }
        for p in ps
        if f.start <= p["joining_date"] <= f.end
    ]
    joiners.sort(key=lambda j: j["joining_date"], reverse=True)
    return {
        "total": len(ps),
        "by_department": calc.count_by(ps, lambda p: p["department_name"] or "No department"),
        "by_role": calc.count_by(ps, lambda p: Role(p["role"]).label),
        "by_status": calc.count_by(
            ps, lambda p: "Active" if p["status"] == "active" else "Inactive"
        ),
        "joiners": joiners,
    }


def departments_report(viewer, f: Filters) -> list[dict]:
    ps = [p for p in people(viewer, f) if p["status"] == "active"]
    ids = {p["id"] for p in ps}
    records = _str_ids(_records(viewer, ids, f))
    leaves = _str_ids(_leaves(viewer, ids, f))
    holidays = holiday_dates(viewer.organization, f.start, f.end)
    team_names = {str(t.pk): t.name for t in Team.objects.for_org(viewer.organization)}
    departments: dict[str, dict] = {}
    for p in ps:
        if p["department_id"] is None:
            continue
        d = departments.setdefault(
            p["department_id"],
            {"name": p["department_name"], "members": set(), "teams": {}},
        )
        d["members"].add(p["id"])
        for t in p["team_ids"]:
            d["teams"][t] = d["teams"].get(t, 0) + 1
    result = []
    for department_id, d in sorted(departments.items(), key=lambda kv: kv[1]["name"]):
        members = d["members"]
        result.append(
            {
                "department_id": department_id,
                "name": d["name"],
                "headcount": len(members),
                "teams": [
                    {"name": team_names.get(t, t), "members": c} for t, c in d["teams"].items()
                ],
                "days_recorded": sum(
                    1 for r in records if r["employee_id"] in members and r["check_in_at"]
                ),
                "late_days": sum(
                    1
                    for r in records
                    if r["employee_id"] in members and r["check_in_status"] == "late"
                ),
                "approved_leave_days": sum(
                    calc.approved_days_in_range(lv, f.start, f.end, holidays)
                    for lv in leaves
                    if lv["employee_id"] in members
                ),
            }
        )
    return result

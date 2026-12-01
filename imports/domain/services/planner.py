"""Plans every row of an import against current data; `apply` callables make the change.

A dry run collects the results only; the execution plans again (data may have changed) and runs
each `apply` in its own savepoint so one failing row does not abort the others. Port of the mock
`plan()` in `import-store.ts`.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time

from accounts.domain.rules import user_status
from attendance.domain.services.records import import_day
from company_settings.domain.rules import LEAVE_TYPE_LABELS
from departments.models import Department, DepartmentStatus
from employees.models import Designation, DesignationStatus, Employee
from employees.use_cases.employees.manage import CreateEmployeeUseCase, UpdateEmployeeUseCase
from imports.domain.rows import parse_row
from imports.models import ImportJob
from leave.domain.services import imports as leave_imports
from shared import clock

NONE = "—"


@dataclass
class Planned:
    result: dict
    apply: Callable[[], None] | None = None


def _result(row: int, action: str, key: str, messages: list[str], changes=None) -> dict:
    return {"row": row, "action": action, "key": key, "messages": messages, "changes": changes}


class Planner:
    def __init__(self, job: ImportJob, actor) -> None:
        self.job, self.actor = job, actor
        self.organization = job.organization
        self.zone = self.organization.zone
        self.today = clock.local_today(self.organization)
        employees = list(
            Employee.objects.for_org(self.organization)
            .filter(user__is_deleted=False)
            .select_related("user", "user__department", "designation")
        )
        self.by_email = {e.user.email.lower(): e for e in employees}
        self.by_code = {e.employee_code.upper(): e for e in employees}
        self.departments = list(Department.objects.for_org(self.organization))
        self.designations = list(Designation.objects.for_org(self.organization))
        self.seen: set[str] = set()
        self.pending_leave: dict[str, list[tuple[date, date]]] = {}
        self.pending_days: dict[str, int] = {}

    # ----------------------------------------------------------------------------------------

    def plan(self) -> list[Planned]:
        index = {column: i for i, column in enumerate(self.job.columns)}
        mapping = self.job.mapping or {}
        planned = []
        for i, row in enumerate(self.job.cells):
            cells = {
                key: (row[index[column]] if column in index else "")
                for key, column in mapping.items()
                if column
            }
            planned.append(self._plan_row(i + 2, cells))
        return planned

    def _plan_row(self, row_no: int, cells: dict[str, str]) -> Planned:
        values, errors = parse_row(self.job.type, cells)
        first_key = next((v for v in cells.values() if v.strip()), f"Row {row_no}")
        if values is None:
            return Planned(_result(row_no, "error", first_key, errors))
        if self.job.type == "employees":
            return self._employee(row_no, values)
        person = self.by_code.get(values["employeeCode"])
        if person is None:
            code = values["employeeCode"]
            return Planned(_result(row_no, "error", code, [f"No employee with code {code}."]))
        if self.job.type == "attendance":
            return self._attendance(row_no, values, person)
        if self.job.type == "leave_history":
            return self._leave_history(row_no, values, person)
        return self._leave_balance(row_no, values, person)

    # --- employees ------------------------------------------------------------------------

    def _employee(self, row_no: int, v: dict) -> Planned:
        email = v["email"]
        if email in self.seen:
            return Planned(
                _result(
                    row_no, "skip", email, ["Repeated in this file; only the first row is used."]
                )
            )
        self.seen.add(email)
        wanted = v["department"].lower()
        department = next(
            (
                d
                for d in self.departments
                if d.status == DepartmentStatus.ACTIVE
                and (d.name.lower() == wanted or (d.code or "").lower() == wanted)
            ),
            None,
        )
        designation = next(
            (
                d
                for d in self.designations
                if d.status == DesignationStatus.ACTIVE
                and d.title.lower() == v["designation"].lower()
            ),
            None,
        )
        errors = []
        if department is None:
            errors.append(f"Unknown or inactive department “{v['department']}”.")
        if designation is None:
            errors.append(f"Unknown or inactive designation “{v['designation']}”.")
        managers = [self.by_email.get(m) for m in v["managerEmails"]]
        if any(m is None or user_status(m.user) != "active" for m in managers):
            errors.append("Every manager email must belong to an active employee.")
        if errors:
            return Planned(_result(row_no, "error", email, errors))
        existing = self.by_email.get(email)
        if existing is not None:
            changes: dict[str, list[str]] = {}
            if existing.user.department_id != department.pk:
                old = existing.user.department.name if existing.user.department else NONE
                changes["Department"] = [old, department.name]
            if existing.designation_id != designation.pk:
                old = existing.designation.title if existing.designation else NONE
                changes["Designation"] = [old, designation.title]
            if v["phone"] and v["phone"] != (existing.phone or None):
                changes["Phone"] = [existing.phone or NONE, v["phone"]]
            if not changes:
                return Planned(_result(row_no, "skip", email, ["Already up to date."]))
            if not self.job.update_existing:
                message = (
                    "An employee with this email exists. Not changed (choose “update existing "
                    "records” to change it)."
                )
                return Planned(_result(row_no, "skip", email, [message], changes))
            update = {"department_id": department.pk, "designation_id": designation.pk}
            if v["phone"]:
                update["phone"] = v["phone"]

            def apply_update() -> None:
                UpdateEmployeeUseCase().execute(self.actor, existing, update)

            message = f"Updates {existing.user.full_name}."
            return Planned(_result(row_no, "update", email, [message], changes), apply_update)
        data = {
            "first_name": v["firstName"],
            "last_name": v["lastName"],
            "email": email,
            "phone": v["phone"],
            "role": v["role"],
            "department_id": department.pk,
            "designation_id": designation.pk,
            "joining_date": date.fromisoformat(v["joiningDate"]),
            "manager_ids": [m.pk for m in managers],
            "team_ids": [],
            "project_ids": [],
        }

        def apply_create() -> None:
            CreateEmployeeUseCase().execute(self.actor, data)

        message = "New employee; an invitation is sent."
        return Planned(_result(row_no, "create", email, [message]), apply_create)

    # --- attendance -----------------------------------------------------------------------

    def _instant(self, day: date, hhmmss: str) -> datetime:
        return datetime.combine(day, time.fromisoformat(hhmmss), tzinfo=self.zone)

    def _attendance(self, row_no: int, v: dict, person: Employee) -> Planned:
        day = date.fromisoformat(v["date"])
        key = f"{person.employee_code} · {v['date']}"
        if day >= self.today:
            return Planned(_result(row_no, "error", key, ["Only past days can be imported."]))
        if key in self.seen:
            return Planned(
                _result(row_no, "skip", key, ["Repeated in this file; only the first row is used."])
            )
        self.seen.add(key)
        if person.attendance_records.filter(date=day).exists():
            message = "A record already exists for this day. Not changed."
            return Planned(_result(row_no, "skip", key, [message]))
        check_in = self._instant(day, v["checkIn"])
        check_out = self._instant(day, v["checkOut"]) if v["checkOut"] else None
        message = (
            f"{person.user.full_name}: {v['checkIn']}–{v['checkOut'] or 'no check-out'} "
            "(Pakistan time)."
        )

        def apply() -> None:
            import_day(person, day, check_in, check_out)

        return Planned(_result(row_no, "create", key, [message]), apply)

    # --- leave ----------------------------------------------------------------------------

    def _leave_history(self, row_no: int, v: dict, person: Employee) -> Planned:
        start, end = date.fromisoformat(v["startDate"]), date.fromisoformat(v["endDate"])
        leave_type = v["leaveType"]
        key = f"{person.employee_code} · {v['startDate']}–{v['endDate']}"
        days = leave_imports.working_days(person, start, end)
        if days == 0:
            return Planned(_result(row_no, "error", key, ["These dates contain no working days."]))
        in_file = self.pending_leave.setdefault(str(person.pk), [])
        if leave_imports.has_overlap(person, start, end) or any(
            s <= end and start <= e for s, e in in_file
        ):
            return Planned(_result(row_no, "skip", key, ["Overlaps existing leave. Not imported."]))
        balance_key = f"{person.pk}|{leave_type}|{start.year}"
        used = self.pending_days.get(balance_key, 0)
        left = leave_imports.remaining(person, leave_type, start.year)["remaining"] - used
        label = LEAVE_TYPE_LABELS[leave_type]
        if days > left:
            message = f"Needs {days} {label} days; only {left} remain."
            return Planned(_result(row_no, "error", key, [message]))
        in_file.append((start, end))
        self.pending_days[balance_key] = used + days

        def apply() -> None:
            leave_imports.import_history(
                self.actor,
                person,
                leave_type=leave_type,
                start=start,
                end=end,
                reason=v["reason"],
            )

        message = f"{person.user.full_name}: {label}, {days} working days, approved, deducted."
        return Planned(_result(row_no, "create", key, [message]), apply)

    def _leave_balance(self, row_no: int, v: dict, person: Employee) -> Planned:
        leave_type, year, allocated = v["leaveType"], v["year"], v["allocated"]
        key = f"{person.employee_code} · {LEAVE_TYPE_LABELS[leave_type]} {year}"
        if key in self.seen:
            return Planned(
                _result(row_no, "skip", key, ["Repeated in this file; only the first row is used."])
            )
        self.seen.add(key)
        current = leave_imports.remaining(person, leave_type, year)
        if current["allocated"] == allocated:
            return Planned(_result(row_no, "skip", key, ["Already this value."]))
        if allocated < current["used"]:
            message = f"{current['used']} days are already used; the allocation cannot be lower."
            return Planned(_result(row_no, "error", key, [message]))
        changes = {"Allocated": [str(current["allocated"]), str(allocated)]}
        if not self.job.update_existing:
            message = "Changes an existing balance. Not changed (choose “update existing records”)."
            return Planned(_result(row_no, "skip", key, [message], changes))

        def apply() -> None:
            leave_imports.set_opening_balance(
                self.actor, person, leave_type=leave_type, year=year, allocated=allocated
            )

        message = f"{person.user.full_name}: allocation {current['allocated']} → {allocated}."
        return Planned(_result(row_no, "update", key, [message], changes), apply)

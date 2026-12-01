"""`POST employees/import/`: create employee records from HR's own sheet in one step.

Records are created **without** login accounts (no invitation emails); HR creates accounts later
for whoever they choose with `POST employees/accounts/`. A dry run plans everything and changes
nothing. On execution each row runs in its own savepoint, so one bad row does not stop the rest.
"""

import uuid
from datetime import date

from django.db import IntegrityError, transaction

from accounts.queries import email_in_use
from audit.domain.services.entries import record
from audit.models import AuditAction, AuditEntity
from departments.models import Department, DepartmentStatus
from departments.queries import get_assignable_department
from employees.domain.rules import NAME_MAX_LENGTH, PHONE_PATTERN
from employees.domain.services.employees import create_employee, deactivate_employee
from employees.domain.services.history import employee_label, snapshot
from employees.models import Designation, DesignationStatus, Employee
from imports.domain import records as sheet
from imports.domain.rows import EMAIL, is_valid_date, parse_role
from imports.domain.workbook import read_workbook
from shared.exceptions import DomainError
from shared.responses import USE_CASE_ERRORS


def _row(row: int, action: str, key: str, messages: list[str]) -> dict:
    return {"row": row, "action": action, "key": key, "messages": messages, "changes": None}


class RecordImport:
    def __init__(self, actor, *, file_name: str, data: bytes, default_department_id=None):
        self.actor = actor
        self.organization = actor.organization
        headers, self.cells = read_workbook(file_name, data)
        self.file_name = file_name
        self.columns = sheet.find_columns(headers)
        missing = [f for f in sheet.REQUIRED if f not in self.columns]
        if missing:
            names = ", ".join(f"“{sheet.LABELS[f]}”" for f in missing)
            raise DomainError(f"The file has no {names} column.", "columns_missing")
        self.default_department = (
            get_assignable_department(self.organization, default_department_id)
            if default_department_id
            else None
        )
        employees = Employee.objects.for_org(self.organization).select_related("user")
        self.emails = {e.user.email.lower() for e in employees}
        self.codes = {e.employee_code.upper() for e in employees}
        self.designations = {
            sheet.designation_key(d.title): d
            for d in Designation.objects.for_org(self.organization).order_by("created_at")
        }
        self.departments = list(
            Department.objects.for_org(self.organization).filter(status=DepartmentStatus.ACTIVE)
        )
        self.new_designations: set[str] = set()

    def _cell(self, row: list[str], field: str) -> str:
        index = self.columns.get(field)
        return row[index].strip() if index is not None and index < len(row) else ""

    # ----------------------------------------------------------------------------------------

    def _plan(self, row_no: int, row: list[str]):
        """(result, fields for create_employee or None, status text)."""
        name = " ".join(self._cell(row, "full_name").split())
        email = self._cell(row, "email").lower()
        key = email or name or f"Row {row_no}"
        if not name:
            return _row(row_no, "error", key, ["Full Name is missing."]), None, ""
        first, last = sheet.split_name(name)
        errors = []
        if len(first) > NAME_MAX_LENGTH or len(last) > NAME_MAX_LENGTH:
            errors.append(f"Names can have at most {NAME_MAX_LENGTH} characters each.")
        if not email:
            errors.append("Email is missing. Add the work email to import this person.")
        elif not EMAIL.match(email):
            errors.append(f"“{email}” is not a valid email.")
        elif email in self.emails:
            return _row(row_no, "skip", key, ["Already in FormbaxHR. Not changed."]), None, ""
        elif email_in_use(email):
            errors.append("This email belongs to an account of another organization.")
        joining = self._cell(row, "joining_date")[:10]
        if not joining:
            errors.append("Joining date is missing.")
        elif not is_valid_date(joining):
            errors.append("Joining date must be a date (YYYY-MM-DD).")
        code = sheet.clean_code(self._cell(row, "employee_code"))
        if code and code.upper() in self.codes:
            errors.append(f"Employee code {code} is already used.")
        if len(code) > 20:
            errors.append("Employee code can have at most 20 characters.")
        title = " ".join(self._cell(row, "designation").split())
        if not title:
            errors.append("Designation is missing.")
        elif len(title) > 80:
            errors.append("Designation can have at most 80 characters.")
        role_text = self._cell(row, "role")
        role = parse_role(role_text) if role_text else "employee"
        if role is None:
            errors.append(f"Unknown role “{role_text}”.")
        department = self.default_department
        department_text = self._cell(row, "department")
        if department_text:
            wanted = department_text.lower()
            department = next(
                (
                    d
                    for d in self.departments
                    if d.name.lower() == wanted or (d.code or "").lower() == wanted
                ),
                None,
            )
            if department is None:
                errors.append(f"Unknown or inactive department “{department_text}”.")
        phone = self._cell(row, "phone")
        if phone and not PHONE_PATTERN.match(phone):
            phone = ""  # not a usable number; the record is still created
        if errors:
            return _row(row_no, "error", key, errors), None, ""
        if email in self.emails:
            return _row(row_no, "skip", key, ["Repeated in this file."]), None, ""
        self.emails.add(email)
        if code:
            self.codes.add(code.upper())
        messages = [f"New employee {name}; no account yet."]
        designation_key = sheet.designation_key(title)
        existing = self.designations.get(designation_key)
        if existing is None and designation_key not in self.new_designations:
            self.new_designations.add(designation_key)
            messages.append(f"Creates the designation “{title}”.")
        elif existing is not None and existing.status != DesignationStatus.ACTIVE:
            messages.append(f"The designation “{existing.title}” is inactive.")
        status = self._cell(row, "status")
        if status.lower() not in sheet.ACTIVE_STATUSES:
            messages.append(f"Status “{status}”: imported as inactive.")
        fields = {
            "email": email,
            "first_name": first,
            "last_name": last,
            "role": role,
            "department": department,
            "designation_title": title,
            "joining_date": date.fromisoformat(joining),
            "phone": phone,
            "employee_code": code or None,
        }
        return _row(row_no, "create", key, messages), fields, status

    def _designation(self, title: str) -> Designation:
        key = sheet.designation_key(title)
        found = self.designations.get(key)
        if found is None:
            found = Designation.objects.create(organization=self.organization, title=title)
            self.designations[key] = found
        return found

    def _apply(self, fields: dict, status: str) -> None:
        title = fields.pop("designation_title")
        employee = create_employee(
            self.organization,
            managers=[],
            invite=False,
            designation=self._designation(title),
            **fields,
        )
        if status.lower() not in sheet.ACTIVE_STATUSES:
            deactivate_employee(employee, f"Imported with status “{status}”")
        record(
            self.actor,
            AuditAction.CREATED,
            AuditEntity.EMPLOYEE,
            employee.pk,
            employee_label(employee),
            after=snapshot(employee),
            reason="Imported from an HR sheet",
        )

    def run(self, *, dry_run: bool) -> dict:
        rows = []
        created = 0
        for i, row in enumerate(self.cells):
            if not any(cell.strip() for cell in row):
                continue
            result, fields, status = self._plan(i + 2, row)
            if fields is not None and not dry_run:
                try:
                    with transaction.atomic():
                        self._apply(fields, status)
                    created += 1
                except IntegrityError:
                    result = {**result, "action": "error", "messages": ["Could not be imported."]}
                except USE_CASE_ERRORS as exc:
                    message = getattr(exc, "message", None) or str(exc)
                    result = {**result, "action": "error", "messages": [message]}
            rows.append(result)
        summary = {a: sum(1 for r in rows if r["action"] == a) for a in ("create", "skip", "error")}
        summary["designations_created"] = len(self.new_designations)
        if not dry_run:
            record(
                self.actor,
                AuditAction.IMPORTED,
                AuditEntity.IMPORT,
                uuid.uuid4(),
                f"Employee records: {self.file_name}",
                after={
                    "Created": str(created),
                    "Skipped": str(summary["skip"]),
                    "Errors": str(summary["error"]),
                    "Designations created": str(len(self.new_designations)),
                },
            )
        return {"dry_run": dry_run, "summary": summary, "rows": rows}

"""Row parsing per import type (D-096). Port of the frontend `lib/row-parsing.ts`: mapped text
cells → typed values or row errors. Lookups against existing data happen in the planner."""

import re
from datetime import date

from accounts.models import Role
from company_settings.domain.rules import LEAVE_TYPE_LABELS, LEAVE_TYPES

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$")
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def is_valid_date(value: str) -> bool:
    if not DATE.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _norm(value: str) -> str:
    return re.sub(r"[^a-z]", "", value.strip().lower())


def parse_leave_type(value: str) -> str | None:
    n = _norm(value)
    if n in ("sick", "medical"):
        return "medical_sick"
    return next((t for t in LEAVE_TYPES if _norm(t) == n or _norm(LEAVE_TYPE_LABELS[t]) == n), None)


def parse_role(value: str) -> str | None:
    n = _norm(value)
    return next((r for r, label in Role.choices if _norm(r) == n or _norm(label) == n), None)


def _seconds(t: str) -> str:
    return f"{t}:00" if len(t) == 5 else t


def parse_row(import_type: str, cells: dict[str, str]) -> tuple[dict | None, list[str]]:
    """(values, []) or (None, errors)."""
    errors: list[str] = []

    def need(key: str, label: str) -> str:
        value = (cells.get(key) or "").strip()
        if not value:
            errors.append(f"{label} is missing.")
        return value

    def opt(key: str) -> str:
        return (cells.get(key) or "").strip()

    values: dict = {}
    if import_type == "employees":
        email = need("email", "Work email").lower()
        if email and not EMAIL.match(email):
            errors.append(f"“{email}” is not a valid email.")
        role_text = need("role", "Role")
        role = parse_role(role_text) if role_text else None
        if role_text and not role:
            errors.append(f"Unknown role “{role_text}”.")
        joining = need("joiningDate", "Joining date")
        if joining and not is_valid_date(joining):
            errors.append("Joining date must be YYYY-MM-DD.")
        values = {
            "firstName": need("firstName", "First name"),
            "lastName": need("lastName", "Last name"),
            "email": email,
            "role": role,
            "department": need("department", "Department"),
            "designation": need("designation", "Designation"),
            "joiningDate": joining,
            "phone": opt("phone") or None,
            "managerEmails": [
                m.strip().lower() for m in opt("managerEmails").split(";") if m.strip()
            ],
        }
    elif import_type == "attendance":
        day = need("date", "Date")
        if day and not is_valid_date(day):
            errors.append("Date must be YYYY-MM-DD.")
        check_in = need("checkIn", "Check-in")
        if check_in and not TIME.match(check_in):
            errors.append("Check-in must be HH:MM or HH:MM:SS.")
        check_out = opt("checkOut")
        if check_out and not TIME.match(check_out):
            errors.append("Check-out must be HH:MM or HH:MM:SS.")
        if (
            check_in
            and check_out
            and TIME.match(check_in)
            and TIME.match(check_out)
            and _seconds(check_out) <= _seconds(check_in)
        ):
            errors.append("Check-out must be after check-in.")
        values = {
            "employeeCode": need("employeeCode", "Employee code").upper(),
            "date": day,
            "checkIn": _seconds(check_in) if check_in else None,
            "checkOut": _seconds(check_out) if check_out else None,
        }
    else:
        type_text = need("leaveType", "Leave type")
        leave_type = parse_leave_type(type_text) if type_text else None
        if type_text and not leave_type:
            errors.append(f"Unknown leave type “{type_text}”.")
        values = {
            "employeeCode": need("employeeCode", "Employee code").upper(),
            "leaveType": leave_type,
        }
        if import_type == "leave_history":
            start, end = need("startDate", "Start date"), need("endDate", "End date")
            ok = is_valid_date(start) and is_valid_date(end)
            if (start or end) and not ok:
                errors.append("Dates must be YYYY-MM-DD.")
            elif ok and end < start:
                errors.append("End date is before the start date.")
            elif ok and start[:4] != end[:4]:
                errors.append("Leave must stay within one leave year.")
            values |= {
                "startDate": start,
                "endDate": end,
                "reason": opt("reason") or "Imported leave record",
            }
        else:
            year_text, allocated_text = (
                need("year", "Leave year"),
                need("allocated", "Allocated days"),
            )
            year = int(year_text) if year_text.isdigit() else None
            allocated = int(allocated_text) if allocated_text.isdigit() else None
            if year is None or not 2000 <= year <= 2100:
                errors.append("Leave year must be a year such as 2026.")
            if allocated is None or not 0 <= allocated <= 365:
                errors.append("Allocated days must be a whole number from 0 to 365.")
            values |= {"year": year, "allocated": allocated}
    return (None, errors) if errors else (values, [])

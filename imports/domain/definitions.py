"""Import types, fields, limits and mapping checks (D-071, provisional D-096, Q-IMP-01 to 05).
Port of the frontend `lib/import-definitions.ts`; mapping keys are the camelCase field keys."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    required: bool


_CODE = Field("employeeCode", "Employee code", True)
_LEAVE_TYPE = Field("leaveType", "Leave type", True)

FIELDS: dict[str, tuple[Field, ...]] = {
    "employees": (
        Field("firstName", "First name", True),
        Field("lastName", "Last name", True),
        Field("email", "Work email", True),
        Field("role", "Role", True),
        Field("department", "Department", True),
        Field("designation", "Designation", True),
        Field("joiningDate", "Joining date", True),
        Field("phone", "Phone", False),
        Field("managerEmails", "Manager emails", False),
    ),
    "attendance": (
        _CODE,
        Field("date", "Date", True),
        Field("checkIn", "Check-in", True),
        Field("checkOut", "Check-out", False),
    ),
    "leave_history": (
        _CODE,
        _LEAVE_TYPE,
        Field("startDate", "Start date", True),
        Field("endDate", "End date", True),
        Field("reason", "Reason", False),
    ),
    "leave_balances": (
        _CODE,
        _LEAVE_TYPE,
        Field("year", "Leave year", True),
        Field("allocated", "Allocated days", True),
    ),
}

UPDATE_ALLOWED = {
    "employees": True,
    "attendance": False,
    "leave_history": False,
    "leave_balances": True,
}

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 5000
PREVIEW_ROWS = 10
EXTENSIONS = (".xlsx", ".xls")


def mapping_problems(import_type: str, mapping: dict) -> dict[str, str]:
    """Required fields must be mapped and a column may feed only one field."""
    problems: dict[str, str] = {}
    seen: dict[str, str] = {}
    for field in FIELDS[import_type]:
        column = mapping.get(field.key) or None
        if not column:
            if field.required:
                problems[field.key] = "Required: choose a column."
            continue
        if column in seen:
            problems[field.key] = f"“{column}” is already used for {seen[column]}."
        else:
            seen[column] = field.label
    return problems


def label_of(import_type: str, key: str) -> str:
    return next((f.label for f in FIELDS[import_type] if f.key == key), key)

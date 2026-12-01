"""Reading an HR "employee record" sheet as it is kept by HR (no column mapping step).

Columns are found by their header (case, spaces and punctuation ignored). Only the columns below
are read; everything else, including national ID numbers, documents, addresses and bank details,
is ignored and never stored (D-084).
"""

import re

COLUMNS: dict[str, tuple[str, ...]] = {
    "full_name": ("fullname", "name", "employeename"),
    "email": ("assignedemail", "email", "workemail", "officialemail", "emailaddress"),
    "employee_code": ("empid", "employeeid", "employeecode", "empcode", "code", "empno"),
    "designation": ("designation", "jobtitle", "title", "position"),
    "joining_date": ("joiningdate", "dateofjoining", "doj", "joined", "joindate"),
    "status": ("status",),
    "department": ("department", "dept"),
    "role": ("role",),
    "phone": ("phone", "mobile", "phoneno", "mobileno", "contactno", "cellno"),
}
REQUIRED = ("full_name", "email", "designation", "joining_date")
LABELS = {
    "full_name": "Full Name",
    "email": "Email",
    "designation": "Designation",
    "joining_date": "Joining date",
}
ACTIVE_STATUSES = {"", "active"}


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def find_columns(headers: list[str]) -> dict[str, int]:
    """field → column index for the recognised headers (first match wins)."""
    found: dict[str, int] = {}
    for index, header in enumerate(headers):
        key = normalize(header)
        for field, aliases in COLUMNS.items():
            if field not in found and key in aliases:
                found[field] = index
                break
    return found


def split_name(full_name: str) -> tuple[str, str]:
    """First word = first name, the rest = last name (may be empty for one-word names)."""
    parts = full_name.split()
    return (parts[0], " ".join(parts[1:])) if parts else ("", "")


def designation_key(title: str) -> str:
    """ "Jr.Backend Developer" and "Jr. backend developer" are the same designation."""
    return normalize(title)


def clean_code(value: str) -> str:
    value = value.strip()
    return value[:-2] if value.endswith(".0") and value[:-2].isdigit() else value

"""Settings policy (contract K, provisional D-097): defaults, limits, labels."""

import re

# The leave categories and their default yearly allocation (D-060). `leave.models.LeaveType`
# uses the same values.
LEAVE_TYPES: tuple[str, ...] = ("medical_sick", "casual", "annual")
LEAVE_TYPE_LABELS = {"medical_sick": "Medical/Sick", "casual": "Casual", "annual": "Annual"}
DEFAULT_ALLOCATION = {"medical_sick": 7, "casual": 7, "annual": 7}
ALLOCATION_MAX_DAYS = 365

COMPANY_NAME_MIN = 2
COMPANY_NAME_MAX = 120
LEGAL_NAME_MAX = 160
ADDRESS_MAX = 300
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9 -]{6,18}$")
HOLIDAY_NAME_MIN = 2
HOLIDAY_NAME_MAX = 80

HOLIDAY_TAKEN = "There is already a holiday on this date."

COMPANY_LABELS = {
    "company_name": "Company name",
    "legal_name": "Legal name",
    "contact_email": "Contact email",
    "phone": "Phone",
    "address": "Address",
}

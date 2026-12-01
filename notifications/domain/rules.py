"""Notification and announcement policy (contract H, D-093, D-094). In-app only, no email."""

# Only these may be muted; muted types are not created for that person (H.2).
MUTABLE_TYPES: tuple[str, ...] = ("attendance_reminder", "announcement")

TITLE_MIN = 3
TITLE_MAX = 120
BODY_MIN = 5
BODY_MAX = 2000

AUDIENCE_EMPTY = "Choose at least one."
AUDIENCE_INVALID = "Choose active departments or teams."
EXPIRY_PAST = "The expiry date cannot be in the past."
NOT_MUTABLE = "Only attendance reminders and announcements can be muted."


def leave_link(request_id) -> str:
    return f"/leave/requests/{request_id}"


ATTENDANCE_LINK = "/attendance"
CORRECTIONS_LINK = "/attendance/corrections"


def announcement_link(announcement_id) -> str:
    return f"/announcements#{announcement_id}"


def is_announcement_active(*, archived: bool, expires_on, today) -> bool:
    """Shown until archived, and through its expiry date (inclusive) when it has one."""
    return not archived and (expires_on is None or today <= expires_on)


def audience_label(kind: str, names: list[str]) -> str:
    if kind == "everyone":
        return "Everyone"
    prefix = "Departments" if kind == "departments" else "Teams"
    return f"{prefix}: {', '.join(names)}"

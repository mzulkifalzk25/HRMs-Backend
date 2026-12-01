"""Attendance policy (F.1; D2, D-050, D-051, D-086, D-100). Pure functions, no ORM.

Times are wall-clock times in the organization's zone (default Asia/Karachi), never the server's.
Classification keeps millisecond precision: 09:15:00.000 is on time, 09:15:00.001 is Late-In.
Late-In and early check-out are tracking only (no payroll effect, D-053). Values are fixed in code
until the attendance policy becomes editable (Q-SET-01).
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

OFFICIAL_CHECK_IN = time(9, 0)
GRACE = timedelta(minutes=15)
OFFICIAL_CHECK_OUT = time(18, 0)
CHECK_OUT_ALLOWANCE = timedelta(minutes=15)  # from 17:45 no early-departure flag
REASON_MIN_LENGTH = 5

EARLY, ON_TIME, LATE = "early", "on_time", "late"
WITHIN_WINDOW, BEFORE_WINDOW = "within_window", "before_window"

MS = timedelta(milliseconds=1)


def _ms_of(t: time) -> int:
    return ((t.hour * 60 + t.minute) * 60 + t.second) * 1000 + t.microsecond // 1000


def ms_since_midnight(instant: datetime, zone: ZoneInfo) -> int:
    return _ms_of(instant.astimezone(zone).time())


def late_threshold_ms() -> int:
    return _ms_of(OFFICIAL_CHECK_IN) + GRACE // MS


def check_out_window_start_ms() -> int:
    return _ms_of(OFFICIAL_CHECK_OUT) - CHECK_OUT_ALLOWANCE // MS


def classify_check_in(instant: datetime, zone: ZoneInfo) -> str:
    ms = ms_since_midnight(instant, zone)
    if ms < _ms_of(OFFICIAL_CHECK_IN):
        return EARLY
    return ON_TIME if ms <= late_threshold_ms() else LATE


def classify_check_out(instant: datetime, zone: ZoneInfo) -> str:
    """`before_window` is reported neutrally; its policy is open (Q-ATT-01)."""
    return (
        WITHIN_WINDOW
        if ms_since_midnight(instant, zone) >= check_out_window_start_ms()
        else (BEFORE_WINDOW)
    )


def duration_ms(check_in: datetime | None, check_out: datetime | None) -> int | None:
    """Exact worked time, never rounded, no break deduction; None while open."""
    if check_in is None or check_out is None:
        return None
    if check_out < check_in:
        raise ValueError("Check-out is before check-in.")
    return (check_out - check_in) // MS


def overtime_ms(check_out: datetime | None, zone: ZoneInfo) -> int | None:
    """Time after the official 18:00 check-out on that day; tracking only (D-100)."""
    if check_out is None:
        return None
    return max(0, ms_since_midnight(check_out, zone) - _ms_of(OFFICIAL_CHECK_OUT))


def attendance_date(instant: datetime, zone: ZoneInfo) -> date:
    return instant.astimezone(zone).date()


def display_time(instant: datetime | None, zone: ZoneInfo) -> str:
    """Audit display, e.g. "9:20:00 AM"; "none" when empty."""
    if instant is None:
        return "none"
    local = instant.astimezone(zone)
    hour = local.hour % 12 or 12
    suffix = "AM" if local.hour < 12 else "PM"
    return f"{hour}:{local.minute:02d}:{local.second:02d} {suffix}"

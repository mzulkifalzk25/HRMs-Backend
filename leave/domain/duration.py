"""Leave duration (D-088): Monday-Friday only, company holidays excluded, whole days.
Port of the frontend `lib/duration.ts`."""

from collections.abc import Iterable
from datetime import date, timedelta

WORKING_WEEKDAYS = frozenset({0, 1, 2, 3, 4})  # Monday-Friday (Python weekday numbers)


def is_leave_working_day(day: date, holidays: Iterable[date] = ()) -> bool:
    return day.weekday() in WORKING_WEEKDAYS and day not in set(holidays)


def leave_dates(start: date, end: date, holidays: Iterable[date] = ()) -> list[date]:
    """Every counted day between two dates (inclusive); empty when end is before start."""
    skip = set(holidays)
    days = []
    current = start
    while current <= end:
        if current.weekday() in WORKING_WEEKDAYS and current not in skip:
            days.append(current)
        current += timedelta(days=1)
    return days


def leave_days(start: date, end: date, holidays: Iterable[date] = ()) -> int:
    return len(leave_dates(start, end, holidays))


def ranges_overlap(a_start: date, a_end: date, b_start: date, b_end: date) -> bool:
    return a_start <= b_end and b_start <= a_end

"""Report aggregation (J). Pure port of the frontend `lib/report-calc.ts`: works on stored
classifications and durations, so no attendance policy is duplicated here."""

from collections.abc import Callable, Iterable, Sequence
from datetime import date

from leave.domain.duration import leave_dates
from leave.domain.workflow import OPEN_STATUSES

LEAVE_TYPES = ("medical_sick", "casual", "annual")


def attendance_by_employee(people: Sequence[dict], records: Sequence[dict], today: date):
    rows = []
    for p in people:
        mine = [r for r in records if r["employee_id"] == p["id"] and r["check_in_at"]]
        rows.append(
            {
                "employee_id": p["id"],
                "name": p["name"],
                "department_name": p["department_name"],
                "days_present": len(mine),
                "late_days": sum(1 for r in mine if r["check_in_status"] == "late"),
                "incomplete_days": sum(
                    1 for r in mine if not r["check_out_at"] and r["date"] < today
                ),
                "worked_ms": sum(r["duration_ms"] or 0 for r in mine),
            }
        )
    return rows


def attendance_by_day(records: Iterable[dict]) -> list[dict]:
    days: dict[date, dict] = {}
    for r in records:
        if not r["check_in_at"]:
            continue
        day = days.setdefault(r["date"], {"date": r["date"], "present": 0, "late": 0})
        day["present"] += 1
        if r["check_in_status"] == "late":
            day["late"] += 1
    return [days[d] for d in sorted(days)]


def average_worked_ms(records: Iterable[dict]) -> int:
    done = [r["duration_ms"] for r in records if r["duration_ms"] is not None]
    return round(sum(done) / len(done)) if done else 0


def approved_days_in_range(leave: dict, start: date, end: date, holidays=()) -> int:
    """Approved working days (Mon-Fri minus holidays) of a request inside [start, end]."""
    if leave["status"] != "approved":
        return 0
    return sum(
        1
        for d in leave_dates(leave["start_date"], leave["end_date"], holidays)
        if start <= d <= end
    )


def leave_by_type(leaves: Sequence[dict], start: date, end: date, holidays=()) -> list[dict]:
    result = []
    for leave_type in LEAVE_TYPES:
        of = [lv for lv in leaves if lv["leave_type"] == leave_type]
        result.append(
            {
                "leave_type": leave_type,
                "approved_days": sum(approved_days_in_range(lv, start, end, holidays) for lv in of),
                "pending": sum(1 for lv in of if lv["status"] in OPEN_STATUSES),
                "declined": sum(1 for lv in of if lv["status"] == "declined"),
                "cancelled": sum(1 for lv in of if lv["status"] == "cancelled"),
            }
        )
    return result


def count_by(items: Iterable, label: Callable) -> list[dict]:
    counts: dict[str, int] = {}
    for item in items:
        key = label(item)
        counts[key] = counts.get(key, 0) + 1
    return sorted(
        ({"label": k, "count": v} for k, v in counts.items()),
        key=lambda row: (-row["count"], row["label"]),
    )

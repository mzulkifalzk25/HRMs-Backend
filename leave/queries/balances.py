"""Balances from the ledger (D-060 to D-062). Port of `lib/balance.ts`."""

from django.db.models import QuerySet

from leave.models import LeaveLedgerEntry, LeaveType


def ledger_entries(employee, year: int) -> QuerySet[LeaveLedgerEntry]:
    return LeaveLedgerEntry.objects.filter(employee=employee, year=year).select_related("request")


def compute_balances(employee, year: int) -> list[dict]:
    """[{leave_type, allocated, used, remaining}] for the three types, in contract order."""
    totals = {t: {"allocated": 0, "used": 0} for t in LeaveType.values}
    for leave_type, kind, days in ledger_entries(employee, year).values_list(
        "leave_type", "kind", "days"
    ):
        if kind in ("allocation", "adjustment"):
            totals[leave_type]["allocated"] += days
        elif kind == "deduction":
            totals[leave_type]["used"] += days
        else:
            totals[leave_type]["used"] -= days
    return [
        {
            "leave_type": t,
            "allocated": v["allocated"],
            "used": v["used"],
            "remaining": v["allocated"] - v["used"],
        }
        for t, v in totals.items()
    ]


def balance_of(employee, year: int, leave_type: str) -> dict:
    return next(b for b in compute_balances(employee, year) if b["leave_type"] == leave_type)

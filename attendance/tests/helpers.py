from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from shared import clock

KARACHI = ZoneInfo("Asia/Karachi")


def at(day: date, hh: int, mm: int = 0, ss: int = 0, ms: int = 0) -> datetime:
    """An aware instant at Karachi wall-clock time."""
    return datetime.combine(day, time(hh, mm, ss, ms * 1000), tzinfo=KARACHI)


def freeze(monkeypatch, instant: datetime) -> None:
    monkeypatch.setattr(clock, "now", lambda: instant)

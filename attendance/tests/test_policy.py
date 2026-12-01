from datetime import UTC, date
from zoneinfo import ZoneInfo

import pytest

from attendance.domain import policy
from attendance.tests.helpers import KARACHI, at

DAY = date(2026, 11, 25)


@pytest.mark.parametrize(
    ("parts", "expected"),
    [
        ((8, 59, 59, 999), "early"),
        ((9, 0, 0, 0), "on_time"),
        ((9, 15, 0, 0), "on_time"),
        ((9, 15, 0, 1), "late"),
        ((9, 20, 0, 0), "late"),
    ],
)
@pytest.mark.parametrize("server_zone", ["UTC", "America/Los_Angeles", "Asia/Karachi"])
def test_check_in_boundaries_do_not_depend_on_the_instant_zone(parts, expected, server_zone):
    instant = at(DAY, *parts).astimezone(ZoneInfo(server_zone))
    assert policy.classify_check_in(instant, KARACHI) == expected


@pytest.mark.parametrize(
    ("parts", "expected"),
    [((17, 44, 59, 999), "before_window"), ((17, 45, 0, 0), "within_window")],
)
def test_check_out_window(parts, expected):
    instant = at(DAY, *parts).astimezone(UTC)
    assert policy.classify_check_out(instant, KARACHI) == expected


def test_duration_overtime_and_date():
    check_in, check_out = at(DAY, 9, 20), at(DAY, 18, 2, 41)
    assert policy.duration_ms(check_in, check_out) == 31361000
    assert policy.overtime_ms(check_out, KARACHI) == 161000
    assert policy.overtime_ms(at(DAY, 17, 0), KARACHI) == 0
    assert policy.duration_ms(check_in, None) is None
    late_night = at(DAY, 0, 30).astimezone(UTC)  # 19:30 UTC the day before
    assert policy.attendance_date(late_night, KARACHI) == DAY
    assert policy.display_time(at(DAY, 9, 20), KARACHI) == "9:20:00 AM"
    assert policy.display_time(at(DAY, 18, 5), KARACHI) == "6:05:00 PM"

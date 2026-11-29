"""Organization policy: defaults and simple predicates."""

from zoneinfo import available_timezones

DEFAULT_TIMEZONE = "Asia/Karachi"  # D-050


def is_valid_timezone(name: str) -> bool:
    return name in available_timezones()

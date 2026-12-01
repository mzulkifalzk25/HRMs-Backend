"""Employee policy: field rules, codes and the reporting-hierarchy checks (pure functions)."""

import re
from collections.abc import Iterable, Mapping

NAME_MAX_LENGTH = 50
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9 -]{6,18}$")
DEACTIVATION_REASON_MIN_LENGTH = 5  # provisional D-084, Q-ORG-03
DESIGNATION_TITLE_MIN_LENGTH = 2
DESIGNATION_TITLE_MAX_LENGTH = 80

# Employee code format is open (Q-ORG-01); one place to change it.
CODE_PREFIX = "EMP-"


def format_employee_code(number: int) -> str:
    return f"{CODE_PREFIX}{number:04d}"


ManagersOf = Mapping[str, Iterable[str]]


def find_reporting_cycle(
    managers_of: ManagersOf, employee_id: str, new_manager_ids: Iterable[str]
) -> list[str] | None:
    """The loop created by giving `employee_id` these managers, as ids from the employee back to
    themselves (e.g. [A, B, A]), or None. Several managers per person are allowed."""
    for start in new_manager_ids:
        stack = [(start, [employee_id, start])]
        seen: set[str] = set()
        while stack:
            node, path = stack.pop()
            if node == employee_id:
                return path
            if node in seen:
                continue
            seen.add(node)
            stack.extend((manager, [*path, manager]) for manager in managers_of.get(node, ()))
    return None


def transitive_reports(managers_of: ManagersOf, root_id: str) -> set[str]:
    """Everyone who reports to `root_id` directly or indirectly (the manager's scope, D-085)."""
    reports_of: dict[str, set[str]] = {}
    for employee, managers in managers_of.items():
        for manager in managers:
            reports_of.setdefault(manager, set()).add(employee)
    found: set[str] = set()
    pending = [root_id]
    while pending:
        for report in reports_of.get(pending.pop(), ()):
            if report not in found and report != root_id:
                found.add(report)
                pending.append(report)
    return found

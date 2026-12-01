"""Department policy: defaults, field rules and messages."""

import re

# Seeded for every new organization. "Office Staff" covers support staff (for example kitchen and
# cleaning) who may have no project, team or computer work; attendance and leave apply to them too.
DEFAULT_DEPARTMENTS: tuple[str, ...] = (
    "Frontend",
    "Backend",
    "Project Management",
    "Management",
    "Office Staff",
)

NAME_MIN_LENGTH = 2
NAME_MAX_LENGTH = 80
CODE_MAX_LENGTH = 12
CODE_PATTERN = re.compile(r"^[A-Za-z0-9-]*$")

NAME_TAKEN = "A department with this name already exists."
CODE_TAKEN = "A department with this code already exists."
IN_USE = "People still belong to this department. Move them first, or deactivate it instead."


def normalize_code(code: str | None) -> str | None:
    """Uppercase; an empty code means no code."""
    code = (code or "").strip()
    return code.upper() or None

"""Project policy: field rules and messages."""

import re

NAME_MIN_LENGTH = 2
NAME_MAX_LENGTH = 120
CODE_MIN_LENGTH = 2
CODE_MAX_LENGTH = 12
CODE_PATTERN = re.compile(r"^[A-Za-z0-9-]+$")

CODE_TAKEN = "A project with this code already exists."
SENIOR_PM_INVALID = "The Senior PM must be an active employee with the Senior Project Manager role."
ASSOCIATE_PM_INVALID = (
    "The Associate PM must be an active employee with the Associate Project Manager role."
)
PROJECTS_INVALID = "Choose active projects."
